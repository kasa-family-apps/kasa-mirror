// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.clipboard;

import dev.kasamirror.server.platform.ClipboardAccess;
import dev.kasamirror.server.ports.ClipboardControl;
import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * Control centre of the clipboard arm: reads or writes the phone's clipboard text (op 0, 1) or says when it was last written (op 2) when the PC asks, and nothing otherwise (no listener, nothing is
 * watched, nothing is logged). Answer to the PC (big endian): type 10, u32 request, u8 status (0 done, 1 no text there, 2 failed), u32 length, utf-8 bytes.
 */
public final class ClipboardArm implements ClipboardControl {
    private static final int MSG_CLIPBOARD = 10;
    private static final int DONE = 0, NO_TEXT = 1, FAILED = 2;
    private static final int LIMIT = 256 * 1024;

    private final DataOutputStream out;

    public ClipboardArm(DataOutputStream out) {
        this.out = out;
    }

    @Override
    public void request(int id, int op, byte[] utf8) {
        byte[] answer = new byte[0];
        int status = DONE;
        try {
            if (op == 1) {
                ClipboardAccess.setText(new String(utf8, StandardCharsets.UTF_8));
            } else if (op == 2) {
                answer = Long.toString(ClipboardAccess.stamp()).getBytes(StandardCharsets.US_ASCII);
            } else {
                CharSequence text = ClipboardAccess.getText();
                if (text == null || text.length() == 0) {
                    status = NO_TEXT;
                } else {
                    answer = text.toString().getBytes(StandardCharsets.UTF_8);
                    if (answer.length > LIMIT) {
                        answer = new byte[0];
                        status = FAILED;
                    }
                }
            }
        } catch (Throwable t) {
            status = FAILED;
            System.err.println("KM_CLIPBOARD " + t.getClass().getSimpleName());
        }
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_CLIPBOARD);
                out.writeInt(id);
                out.writeByte(status);
                out.writeInt(answer.length);
                out.write(answer);
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }
}
