// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.rotation;

import dev.kasamirror.server.platform.SystemSettings;
import dev.kasamirror.server.ports.DisplayCheck;
import dev.kasamirror.server.ports.RotationControl;
import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

/**
 * Control centre of the rotation arm: reads and writes the two rotation settings for the PC and nothing else of the phone's
 * settings. A write happens only if the row still has the revision number the PC saw, so a change someone else made in between is
 * never overwritten. Which values belong to this program and when they are given back is decided on the PC.
 *
 * Answer to the PC (big endian): type 7, u32 request, u8 status (0 done, 1 the row had changed, 2 failed or refused), then for
 * each of the two rows u8 value (0..3, 254 no such row, 255 unknown) and i64 revision (-1: no such row).
 */
public final class RotationArm implements RotationControl {
    private static final int MSG_ROTATION = 7;
    private static final int DONE = 0, CHANGED = 1, FAILED = 2;
    private static final int NO_ROW = 254, UNKNOWN = 255;
    private static final String[] KEYS = {"accelerometer_rotation", "user_rotation"};
    private static final int[] HIGHEST = {1, 3};
    private static final long SETTLE_NANOS = 400_000_000L;

    private final DataOutputStream out;
    /** One thread of its own: touches and keys never wait for the settings, and requests are answered in their order. */
    private final ExecutorService worker = Executors.newSingleThreadExecutor(new ThreadFactory() {
        @Override
        public Thread newThread(Runnable work) {
            Thread thread = new Thread(work, "rotation");
            thread.setDaemon(true);
            return thread;
        }
    });

    public RotationArm(DataOutputStream out) {
        this.out = out;
    }

    @Override
    public void request(final int id, final int op, final int key, final int value, final long expected) {
        worker.execute(new Runnable() {
            @Override
            public void run() {
                answer(id, op, key, value, expected);
            }
        });
    }

    private void answer(int id, int op, int key, int value, long expected) {
        int status = DONE;
        SystemSettings.Row[] rows = null;
        try {
            if (op == 1) {
                if (key < 0 || key >= KEYS.length || value < 0 || value > HIGHEST[key]) {
                    status = FAILED;
                } else if (SystemSettings.read(KEYS[key]).revision != expected) {
                    status = CHANGED;
                } else {
                    long automatic = key == 1 ? SystemSettings.read(KEYS[0]).revision : -1;
                    SystemSettings.put(KEYS[key], Integer.toString(value));
                    DisplayCheck.soon();
                    if (key == 1) {
                        awaitResave(automatic);
                    }
                }
            } else if (op != 0) {
                status = FAILED;
            }
        } catch (Throwable t) {
            status = FAILED;
            System.err.println("KM_ROTATION " + (t.getCause() != null ? t.getCause() : t));    // (a call made through reflection carries the real reason inside)
        }
        try {
            rows = new SystemSettings.Row[]{SystemSettings.read(KEYS[0]), SystemSettings.read(KEYS[1])};
        } catch (Throwable t) {
            status = FAILED;
            System.err.println("KM_ROTATION " + t);
        }
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_ROTATION);
                out.writeInt(id);
                out.writeByte(status);
                for (int i = 0; i < KEYS.length; i++) {
                    out.writeByte(rows == null ? UNKNOWN : code(rows[i], HIGHEST[i]));
                    out.writeLong(rows == null ? -1 : rows[i].revision);
                }
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }

    /**
     * Writing the angle can make the system save the automatic-rotation row again on its own, a moment later (same value, new
     * revision number; seen about a tenth of a second after the write on a real S22 Ultra). The answer to the PC waits for that,
     * so that the rows it reports are the settled ones; the turn of the picture itself does not wait.
     */
    private static void awaitResave(long revision) throws Exception {
        long end = System.nanoTime() + SETTLE_NANOS;
        while (end - System.nanoTime() > 0 && SystemSettings.read(KEYS[0]).revision == revision) {
            Thread.sleep(20);
        }
    }

    private static int code(SystemSettings.Row row, int highest) {
        if (row.revision < 0) {
            return NO_ROW;
        }
        for (int v = 0; v <= highest; v++) {
            if (Integer.toString(v).equals(row.value)) {
                return v;
            }
        }
        return UNKNOWN;
    }
}
