// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.audio;

import android.media.AudioRecord;

import dev.kasamirror.server.platform.AudioAccess;
import dev.kasamirror.server.ports.AudioSwitch;

import java.io.DataOutputStream;

/**
 * Control centre of the audio arm: while the PC asks for it, captures what the phone is playing and sends it as 20 ms chunks
 * of PCM (and, during a recording with sound, as AAC). It runs on its own thread: a failure here is reported to the PC as
 * a state message and never touches the video. The microphone is not used.
 */
public final class AudioArm implements AudioSwitch {
    private final AudioWire wire;
    private Thread thread;
    private volatile boolean running;
    private volatile boolean aac;

    public AudioArm(DataOutputStream out) {
        this.wire = new AudioWire(out);
    }

    @Override
    public synchronized void set(boolean capture, boolean aacWanted) {
        aac = aacWanted;
        if (capture && thread == null) {
            running = true;
            thread = new Thread(this::run, "audio");
            thread.setDaemon(true);
            thread.start();
        } else if (!capture && thread != null) {
            stopThread();
        }
    }

    /** The connection ends: release the capture so the phone's own speaker is free again. */
    public synchronized void shutdown() {
        stopThread();
    }

    private void stopThread() {
        running = false;
        Thread t = thread;
        thread = null;
        if (t != null) {
            try {
                t.join(1500);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void run() {
        AudioRecord record = null;
        AacEncoder encoder = null;
        boolean failed = false;
        try {
            try {
                record = AudioAccess.openOutputCapture();
                record.startRecording();
                AudioAccess.settle();                                // (only does anything when the capture needed the shell's activity)
            } catch (Throwable t) {
                System.err.println("KM_AUDIO cannot capture: " + t);
                wire.state(2, 1);
                failed = true;
                return;
            }
            wire.state(1, 0);
            byte[] buf = new byte[AudioWireFormat.CHUNK_BYTES];
            long next = -1;                                          // pts of the next chunk (microseconds, same clock as the video)
            boolean encoderBroken = false;
            while (running) {
                int n = record.read(buf, 0, buf.length);
                if (n <= 0) {
                    System.err.println("KM_AUDIO read returned " + n);
                    wire.state(2, 2);
                    failed = true;
                    return;
                }
                long now = System.nanoTime() / 1000;
                long dur = AudioWireFormat.durationUs(n);
                if (next < 0 || now - (next + dur) > 200_000) {
                    next = now - dur;                                 // first chunk, or the thread stalled: line up with the clock again
                }
                wire.pcm(next, buf, n);
                if (aac && encoder == null && !encoderBroken) {
                    try {
                        encoder = new AacEncoder(AudioWireFormat.SAMPLE_RATE, AudioWireFormat.CHANNELS);
                    } catch (Throwable t) {
                        System.err.println("KM_AUDIO no AAC encoder: " + t);
                        encoderBroken = true;
                        wire.state(1, 3);
                    }
                } else if (!aac && encoder != null) {
                    encoder.close();
                    encoder = null;
                }
                if (encoder != null) {
                    try {
                        encoder.encode(buf, n, next, wire);
                    } catch (java.io.IOException e) {
                        throw e;                                      // the connection is gone
                    } catch (Throwable t) {
                        System.err.println("KM_AUDIO AAC failed: " + t);
                        encoder.close();
                        encoder = null;
                        encoderBroken = true;
                        wire.state(1, 3);
                    }
                }
                next += dur;
            }
        } catch (Throwable t) {
            System.err.println("KM_AUDIO stopped: " + t);
        } finally {
            if (encoder != null) {
                encoder.close();
            }
            if (record != null) {
                try {
                    record.stop();
                } catch (Throwable ignored) {
                    // not recording any more
                }
                record.release();
            }
            if (!failed) {
                try {
                    wire.state(0, 0);
                } catch (Throwable ignored) {
                    // the connection is gone
                }
            }
        }
    }
}
