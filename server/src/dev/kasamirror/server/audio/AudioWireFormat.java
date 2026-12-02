// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.audio;

/** The one format the audio arm sends: 48 kHz, two channels, 16-bit samples. */
final class AudioWireFormat {
    static final int SAMPLE_RATE = 48000;
    static final int CHANNELS = 2;
    static final int BYTES_PER_SECOND = SAMPLE_RATE * CHANNELS * 2;
    static final int CHUNK_BYTES = SAMPLE_RATE / 50 * CHANNELS * 2;       // 20 ms

    private AudioWireFormat() {
    }

    static long durationUs(int bytes) {
        return (long) bytes * 1_000_000L / BYTES_PER_SECOND;
    }
}
