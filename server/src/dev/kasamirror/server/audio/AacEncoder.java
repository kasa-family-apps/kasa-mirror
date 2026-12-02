// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.audio;

import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;

import java.io.IOException;
import java.nio.ByteBuffer;

/** The phone's own AAC-LC encoder (a system codec), used only while a recording with sound runs. */
final class AacEncoder {
    private final MediaCodec codec;
    private final MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
    private byte[] scratch = new byte[4096];
    /** The encoder's own start-up delay in samples: the first decoded samples of its stream are silence from this priming, so the sound
     *  decoded from frame k belongs to the moment of input sample (1024 k - delay). Taken from the encoder's output format when it says;
     *  AAC-LC encoders of the system are 2048 (measured on the Galaxy S22: the recording's sound ran 43 ms late without it). */
    private long delayUs = 2048L * 1_000_000L / AudioWireFormat.SAMPLE_RATE;

    AacEncoder(int sampleRate, int channels) throws IOException {
        MediaFormat format = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_AAC, sampleRate, channels);
        format.setInteger(MediaFormat.KEY_AAC_PROFILE, MediaCodecInfo.CodecProfileLevel.AACObjectLC);
        format.setInteger(MediaFormat.KEY_BIT_RATE, 128_000);
        format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 16384);
        codec = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_AUDIO_AAC);
        codec.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
        codec.start();
    }

    /** Feeds one chunk of PCM and sends whatever AAC frames are ready. */
    void encode(byte[] pcm, int length, long ptsUs, AudioWire wire) throws IOException {
        int offset = 0;
        while (offset < length) {
            int index = codec.dequeueInputBuffer(20_000);
            if (index < 0) {
                drain(wire);                                    // the encoder is full: send what it has, then try again
                index = codec.dequeueInputBuffer(20_000);
                if (index < 0) {
                    return;                                     // still full: this chunk is dropped from the recording only
                }
            }
            ByteBuffer in = codec.getInputBuffer(index);
            in.clear();
            int n = Math.min(in.remaining(), length - offset);
            in.put(pcm, offset, n);
            codec.queueInputBuffer(index, 0, n, ptsUs + (long) offset * 1_000_000L / (AudioWireFormat.BYTES_PER_SECOND), 0);
            offset += n;
        }
        drain(wire);
    }

    private void drain(AudioWire wire) throws IOException {
        while (true) {
            int index = codec.dequeueOutputBuffer(info, 0);
            if (index == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                MediaFormat f = codec.getOutputFormat();
                if (f.containsKey("encoder-delay")) {            // MediaFormat.KEY_ENCODER_DELAY
                    delayUs = (long) f.getInteger("encoder-delay") * 1_000_000L / AudioWireFormat.SAMPLE_RATE;
                }
                System.err.println("KM_AUDIO aac encoder delay " + delayUs + " us" + (f.containsKey("encoder-delay") ? "" : " (assumed)"));
                continue;
            }
            if (index < 0) {
                return;                                          // nothing ready: nothing to send
            }
            ByteBuffer out = codec.getOutputBuffer(index);
            if (info.size > 0 && out != null) {
                if (scratch.length < info.size) {
                    scratch = new byte[info.size];
                }
                out.position(info.offset);
                out.limit(info.offset + info.size);
                out.get(scratch, 0, info.size);
                if ((info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0) {
                    wire.config(scratch, info.size);
                } else {
                    wire.aac(info.presentationTimeUs - delayUs, scratch, info.size);   // the time of the sound in the frame, not of its input
                }
            }
            codec.releaseOutputBuffer(index, false);
        }
    }

    void close() {
        try {
            codec.stop();
        } catch (Throwable ignored) {
            // already stopped or in an error state
        }
        codec.release();
    }
}
