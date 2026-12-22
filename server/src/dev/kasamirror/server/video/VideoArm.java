// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.video;

import android.media.MediaCodec;
import android.media.MediaFormat;
import android.os.Bundle;
import android.view.Surface;

import dev.kasamirror.server.platform.DisplayAccess;
import dev.kasamirror.server.ports.DisplayCheck;
import dev.kasamirror.server.ports.DisplayPort;
import dev.kasamirror.server.ports.DisplayState;
import dev.kasamirror.server.ports.KeyFrames;
import dev.kasamirror.server.ports.Mirror;
import dev.kasamirror.server.ports.Options;
import dev.kasamirror.server.ports.SizeRequest;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;

/**
 * Control centre of the video arm: captures a display, encodes it as H.264 and writes the packets
 * to the PC. The encoder settings live in EncoderConfig, the wire format in StreamWriter.
 */
public final class VideoArm {
    private static final int POLL_MS = 250;
    private static final int HURRIED_POLL_MS = 20;       // for a moment after the PC turned the phone (ports.DisplayCheck)

    private VideoArm() {
    }

    /** Streams until the client goes away, restarting the capture when the display size or the asked picture size changes. */
    public static void stream(Options opt, DataOutputStream out) throws Exception {
        while (true) {
            DisplayState state = DisplayAccess.state(opt.displayId);
            if (!captureOnce(opt, state, out)) {
                return;
            }
        }
    }

    /** Returns true when the capture must restart (size changed), false when the client left. */
    private static boolean captureOnce(Options opt, DisplayState state, DataOutputStream out) throws Exception {
        DisplayPort.publish(state);
        MediaCodec codec = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC);
        EncoderConfig.checkBitrateMode(opt, codec);
        int[] size = EncoderConfig.size(opt, state, codec);
        MediaFormat format = EncoderConfig.format(opt, size);

        Mirror display = null;
        Surface surface = null;
        try {
            int step = 0;
            boolean plain = false;
            while (true) {
                try {
                    codec.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
                    break;
                } catch (Exception e) {
                    System.err.println("KM_SIZE configure failed at " + size[0] + "x" + size[1] + ": " + e);
                    if (step >= EncoderConfig.steps()) {
                        throw e;
                    }
                    codec.release();
                    codec = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_VIDEO_AVC);
                    if (!plain) {
                        plain = true;                                  // same size, only the plain settings
                    } else {
                        plain = false;
                        size = EncoderConfig.fallbackSize(opt, state, step++);
                    }
                    format = EncoderConfig.format(opt, size, plain);
                }
            }
            surface = codec.createInputSurface();
            codec.start();
            display = DisplayAccess.mirror("kasamirror", size[0], size[1], state, opt.displayId, surface);

            StreamWriter.size(out, size[0], size[1], state.rotation);

            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            int shownRotation = state.rotation;
            long lastPoll = System.nanoTime();
            byte[] buf = new byte[1 << 16];
            while (true) {
                boolean hurried = DisplayCheck.hurried();
                int index = codec.dequeueOutputBuffer(info, hurried ? 10_000L : 100_000L);
                if (KeyFrames.take()) {
                    Bundle sync = new Bundle();
                    sync.putInt(MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME, 0);
                    codec.setParameters(sync);
                }
                int asked = SizeRequest.take();
                boolean resize = asked >= 0 && asked != opt.maxSize;
                if (index >= 0) {
                    ByteBuffer data = codec.getOutputBuffer(index);
                    if (info.size > 0 && data != null) {
                        data.position(info.offset);
                        data.limit(info.offset + info.size);
                        if (buf.length < info.size) {
                            buf = new byte[info.size];
                        }
                        data.get(buf, 0, info.size);
                        StreamWriter.packet(out, info.presentationTimeUs, buf, info.size);
                    }
                    codec.releaseOutputBuffer(index, false);
                }
                if (resize) {
                    opt.maxSize = asked;                    // the same connection, a new capture: sound, control and a darkened screen go on
                    return true;
                }
                long now = System.nanoTime();
                if ((now - lastPoll) / 1_000_000L >= (hurried ? HURRIED_POLL_MS : POLL_MS)) {
                    lastPoll = now;
                    DisplayState current = DisplayAccess.state(opt.displayId);
                    DisplayPort.publish(current);
                    if (!current.sameSize(state)) {
                        return true;
                    }
                    if (current.rotation != shownRotation) {
                        // turned 180 degrees: same size, but the PC needs the new rotation
                        shownRotation = current.rotation;
                        StreamWriter.size(out, size[0], size[1], shownRotation);
                    }
                }
            }
        } catch (IOException e) {
            return false;
        } finally {
            if (display != null) {
                display.release();
            }
            if (surface != null) {
                surface.release();
            }
            try {
                codec.stop();
            } catch (Exception ignored) {
                // codec may already be in an error state
            }
            codec.release();
        }
    }
}
