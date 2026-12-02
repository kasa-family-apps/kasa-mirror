// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.video;

import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;

/**
 * What the video arm writes to the PC (big endian):
 *   type 1 (size)   : u32 width, u32 height, u32 rotation
 *   type 2 (packet) : i64 pts in microseconds, u32 length, payload (Annex B H.264)
 * (the audio arm adds types 3 to 6 on the same connection, see audio.AudioWire; both hold WireLock for a whole message)
 */
final class StreamWriter {
    private static final int MSG_SIZE = 1;
    private static final int MSG_PACKET = 2;

    private StreamWriter() {
    }

    static void size(DataOutputStream out, int width, int height, int rotation) throws IOException {
        synchronized (WireLock.LOCK) {
            out.writeByte(MSG_SIZE);
            out.writeInt(width);
            out.writeInt(height);
            out.writeInt(rotation);
            out.flush();
        }
    }

    static void packet(DataOutputStream out, long ptsUs, byte[] data, int length) throws IOException {
        synchronized (WireLock.LOCK) {
            out.writeByte(MSG_PACKET);
            out.writeLong(ptsUs);
            out.writeInt(length);
            out.write(data, 0, length);
            out.flush();
        }
    }
}
