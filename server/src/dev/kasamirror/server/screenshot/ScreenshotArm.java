// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.screenshot;

import dev.kasamirror.server.platform.ScreenPicture;
import dev.kasamirror.server.ports.ScreenshotControl;
import dev.kasamirror.server.ports.WireLock;

import java.io.DataOutputStream;
import java.io.IOException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

/**
 * Control centre of the screenshot arm: takes one full-size picture of the mirrored display when the PC asks, and nothing
 * otherwise. Answer to the PC (big endian): type 8, u32 request, u8 status (0 done, 2 failed), u32 length, PNG bytes.
 */
public final class ScreenshotArm implements ScreenshotControl {
    private static final int MSG_SCREENSHOT = 8;
    private static final int DONE = 0, FAILED = 2;

    private final DataOutputStream out;
    private final int displayId;
    /** A thread of its own, started with the first request: touches, keys and video never wait for a picture to be made. */
    private final ExecutorService worker = Executors.newSingleThreadExecutor(new ThreadFactory() {
        @Override
        public Thread newThread(Runnable work) {
            Thread thread = new Thread(work, "screenshot");
            thread.setDaemon(true);
            return thread;
        }
    });

    public ScreenshotArm(DataOutputStream out, int displayId) {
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
        byte[] png = new byte[0];
        int status = DONE;
        try {
            png = ScreenPicture.png(displayId);
        } catch (Throwable t) {
            status = FAILED;
            System.err.println("KM_PICTURE " + (t.getCause() != null ? t.getCause() : t));
        }
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_SCREENSHOT);
                out.writeInt(id);
                out.writeByte(status);
                out.writeInt(png.length);
                out.write(png);
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }
}
