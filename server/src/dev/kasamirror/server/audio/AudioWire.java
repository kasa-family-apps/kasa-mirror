// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.audio;

import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;

/**
 * What the audio arm writes to the PC (big endian), on the same connection as the video:
 *   type 3 (state)  : u8 state (0 stopped, 1 running, 2 unavailable), u8 reason (0 none, 1 cannot capture, 2 capture failed, 3 AAC encoder failed)
 *   type 4 (pcm)    : i64 pts in microseconds, u32 length, 16-bit little-endian stereo samples at 48000 Hz
 *   type 5 (aac)    : i64 pts in microseconds, u32 length, one raw AAC-LC frame
 *   type 6 (config) : u32 length, the AAC AudioSpecificConfig
 */
final class AudioWire {
    private static final int MSG_STATE = 3;
    private static final int MSG_PCM = 4;
    private static final int MSG_AAC = 5;
    private static final int MSG_CONFIG = 6;

    private final DataOutputStream out;

    AudioWire(DataOutputStream out) {
        this.out = out;
    }

    void state(int state, int reason) throws IOException {
        synchronized (WireLock.LOCK) {
            out.writeByte(MSG_STATE);
            out.writeByte(state);
            out.writeByte(reason);
            out.flush();
        }
    }

    void pcm(long ptsUs, byte[] data, int length) throws IOException {
        packet(MSG_PCM, ptsUs, data, length);
    }

    void aac(long ptsUs, byte[] data, int length) throws IOException {
        packet(MSG_AAC, ptsUs, data, length);
    }

    void config(byte[] data, int length) throws IOException {
        synchronized (WireLock.LOCK) {
            out.writeByte(MSG_CONFIG);
            out.writeInt(length);
            out.write(data, 0, length);
            out.flush();
        }
    }

    private void packet(int type, long ptsUs, byte[] data, int length) throws IOException {
        synchronized (WireLock.LOCK) {
            out.writeByte(type);
            out.writeLong(ptsUs);
            out.writeInt(length);
            out.write(data, 0, length);
            out.flush();
        }
    }
}
