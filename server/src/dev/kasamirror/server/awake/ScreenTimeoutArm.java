// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.awake;

import dev.kasamirror.server.platform.PhoneIdentity;
import dev.kasamirror.server.platform.SystemSettings;
import dev.kasamirror.server.ports.ScreenTimeoutControl;
import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

/**
 * Control centre of the screen-timeout arm: reads and sets the one setting "screen_off_timeout" for the PC, and nothing else of
 * the phone's settings. When the PC names the value it saw, the write happens only if the timeout is still that value. What the
 * program owes the phone, and when it is given back, is decided on the PC.
 *
 * Answer to the PC (big endian): type 9, u32 request, u8 status (0 done, 1 the value had changed, 2 failed or refused),
 * i32 the timeout now (-1 unknown), u8 length and the phone's serial number.
 */
public final class ScreenTimeoutArm implements ScreenTimeoutControl {
    private static final int MSG_TIMEOUT = 9;
    private static final int DONE = 0, CHANGED = 1, FAILED = 2;
    private static final String KEY = "screen_off_timeout";

    private final DataOutputStream out;
    private final ExecutorService worker = Executors.newSingleThreadExecutor(new ThreadFactory() {
        @Override
        public Thread newThread(Runnable work) {
            Thread thread = new Thread(work, "screen-timeout");
            thread.setDaemon(true);
            return thread;
        }
    });

    public ScreenTimeoutArm(DataOutputStream out) {
        this.out = out;
    }

    @Override
    public void request(final int id, final int op, final int value, final int expected) {
        worker.execute(new Runnable() {
            @Override
            public void run() {
                answer(id, op, value, expected);
            }
        });
    }

    private void answer(int id, int op, int value, int expected) {
        int status = DONE;
        int now = -1;
        try {
            if (op == 1) {
                if (value <= 0) {
                    status = FAILED;
                } else if (expected >= 0 && current() != expected) {
                    status = CHANGED;
                } else {
                    SystemSettings.put(KEY, Integer.toString(value));
                }
            } else if (op != 0) {
                status = FAILED;
            }
        } catch (Throwable t) {
            status = FAILED;
            System.err.println("KM_TIMEOUT " + (t.getCause() != null ? t.getCause() : t));
        }
        try {
            now = current();
        } catch (Throwable t) {
            status = FAILED;
            System.err.println("KM_TIMEOUT " + (t.getCause() != null ? t.getCause() : t));
        }
        byte[] serial = PhoneIdentity.serial().getBytes(StandardCharsets.UTF_8);
        int length = Math.min(serial.length, 255);
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_TIMEOUT);
                out.writeInt(id);
                out.writeByte(status);
                out.writeInt(now);
                out.writeByte(length);
                out.write(serial, 0, length);
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }

    /** The timeout in milliseconds, -1 when the phone has none or says something else than a number. */
    private static int current() throws Exception {
        String value = SystemSettings.read(KEY).value;
        try {
            return value == null ? -1 : Integer.parseInt(value.trim());
        } catch (NumberFormatException e) {
            return -1;
        }
    }
}
