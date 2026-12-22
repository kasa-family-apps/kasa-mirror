// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.awake;

import dev.kasamirror.server.platform.PowerAccess;
import dev.kasamirror.server.platform.SystemSettings;
import dev.kasamirror.server.ports.KeepActiveControl;
import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

/**
 * Control centre of the keep-active arm: each request from the PC is one "the phone is in use" signal to the power service. The arm keeps no timer, holds no wake lock and changes no
 * setting: signals come only while the PC asks for them, so they stop at once when the connection ends, whatever ended it. The answer says how long the screen now stays on without
 * a signal, so the PC can choose its interval (about a third of it); the lock screen and apps have limits of their own, so the figure is looked up again when the setting or the lock
 * screen changes, and anyway every half minute.
 *
 * Answer to the PC (big endian): type 14, u32 request, u8 status (0 signalled, 2 failed or not possible on this phone), i32 the screen's timeout in milliseconds (-1 not known).
 */
public final class KeepActiveArm implements KeepActiveControl {
    private static final int MSG_KEEP_ACTIVE = 14;
    private static final int DONE = 0, FAILED = 2;
    private static final long LOOK_AGAIN_MS = 30_000;

    private final DataOutputStream out;
    private final int displayId;
    private final ExecutorService worker = Executors.newSingleThreadExecutor(new ThreadFactory() {
        @Override
        public Thread newThread(Runnable work) {
            Thread thread = new Thread(work, "keep-active");
            thread.setDaemon(true);
            return thread;
        }
    });

    private int timeout = -1;
    private long lookedAt = -1;
    private int seenSetting = -2;
    private int seenKeyguard = -2;

    public KeepActiveArm(DataOutputStream out, int displayId) {
        this.out = out;
        this.displayId = displayId;
    }

    @Override
    public void request(final int id) {
        worker.execute(new Runnable() {
            @Override
            public void run() {
                answer(id);
            }
        });
    }

    private void answer(int id) {
        boolean signalled = PowerAccess.poke(displayId);
        int limit = signalled ? limit() : -1;
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_KEEP_ACTIVE);
                out.writeInt(id);
                out.writeByte(signalled ? DONE : FAILED);
                out.writeInt(limit);
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }

    /** How long the screen stays on without activity, as of now (cached while neither the setting nor the lock screen changed). */
    private int limit() {
        int setting = setting();
        int keyguard = PowerAccess.keyguardShowing();
        long now = System.nanoTime() / 1_000_000L;
        if (lookedAt < 0 || setting != seenSetting || keyguard != seenKeyguard || now - lookedAt > LOOK_AGAIN_MS) {
            timeout = PowerAccess.screenOffTimeoutMs();
            lookedAt = now;
            seenSetting = setting;
            seenKeyguard = keyguard;
        }
        return timeout;
    }

    private static int setting() {
        try {
            String value = SystemSettings.read("screen_off_timeout").value;
            return value == null ? -1 : Integer.parseInt(value.trim());
        } catch (Throwable t) {
            return -1;
        }
    }
}
