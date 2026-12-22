// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.os.IBinder;
import android.os.SystemClock;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.reflect.Method;

/**
 * The phone's power service, the one part of it keep-active needs: "someone used the phone just now" (the call the system's own input path makes, hidden API through reflection, so
 * the screen's inactivity timer starts again) and, to choose how often to make it, how long the screen stays on without that. Nothing here changes a setting, holds a wake lock or wakes
 * a screen: a call made while the screen is off does not turn it on, and the power button always wins.
 */
public final class PowerAccess {
    private static final int USER_ACTIVITY_EVENT_OTHER = 0;
    private static final long DUMP_LIMIT_MS = 3000;

    private static Object power;
    private static Method userActivity;
    private static boolean withDisplay;
    private static Object windows;
    private static Method keyguardLocked;

    private PowerAccess() {
    }

    private static Object service(String name, String stub) throws Exception {
        IBinder binder = (IBinder) Class.forName("android.os.ServiceManager").getMethod("getService", String.class).invoke(null, name);
        if (binder == null) {
            throw new IllegalStateException("no " + name + " service");
        }
        return Class.forName(stub).getMethod("asInterface", IBinder.class).invoke(null, binder);
    }

    /** One "user activity" signal for this display. @return false when the phone has no such call or refused it */
    public static synchronized boolean poke(int displayId) {
        try {
            if (userActivity == null) {
                Object found = service("power", "android.os.IPowerManager$Stub");
                Method chosen = null;
                for (Method m : found.getClass().getMethods()) {
                    if (m.getName().equals("userActivity") && (chosen == null || m.getParameterTypes().length > chosen.getParameterTypes().length)) {
                        chosen = m;
                    }
                }
                if (chosen == null) {
                    return false;
                }
                power = found;
                userActivity = chosen;
                withDisplay = chosen.getParameterTypes().length == 4;                  // Android 12 and later name the display first
            }
            long now = SystemClock.uptimeMillis();
            if (withDisplay) {
                userActivity.invoke(power, displayId, now, USER_ACTIVITY_EVENT_OTHER, 0);
            } else {
                userActivity.invoke(power, now, USER_ACTIVITY_EVENT_OTHER, 0);
            }
            return true;
        } catch (Throwable t) {
            System.err.println("KM_KEEP_ACTIVE " + (t.getCause() != null ? t.getCause() : t));
            return false;
        }
    }

    /** 1 the lock screen is showing, 0 it is not, -1 this phone does not say. The lock screen has a timeout of its own, so a change of this answer asks for a new look at the timeout. */
    public static synchronized int keyguardShowing() {
        try {
            if (keyguardLocked == null) {
                windows = service("window", "android.view.IWindowManager$Stub");
                keyguardLocked = windows.getClass().getMethod("isKeyguardLocked");
            }
            return ((Boolean) keyguardLocked.invoke(windows)) ? 1 : 0;
        } catch (Throwable t) {
            return -1;
        }
    }

    /**
     * How long the screen stays on without any activity right now, in milliseconds, as the system itself works it out (the setting, the lock screen's own limit, an app's limit, a
     * device policy): the "Screen off timeout" line of the power service's report, the form every Android based on AOSP gives. -1 when this phone's report has no such line.
     */
    public static int screenOffTimeoutMs() {
        final boolean[] done = new boolean[1];
        try {
            Process process = new ProcessBuilder("dumpsys", "power").redirectErrorStream(true).start();
            Thread guard = new Thread(() -> {
                try {
                    Thread.sleep(DUMP_LIMIT_MS);
                } catch (InterruptedException e) {
                    return;
                }
                if (!done[0]) {
                    process.destroy();
                }
            }, "power-report-limit");
            guard.setDaemon(true);
            guard.start();
            try (BufferedReader in = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
                String line;
                while ((line = in.readLine()) != null) {
                    int at = line.indexOf("Screen off timeout:");
                    if (at >= 0) {
                        return number(line.substring(at + "Screen off timeout:".length()));
                    }
                }
            } finally {
                done[0] = true;
                guard.interrupt();
                process.destroy();
            }
        } catch (Throwable t) {
            // no report: the answer below
        }
        return -1;
    }

    private static int number(String text) {
        String digits = text.trim().split("\\s+")[0];
        try {
            long value = Long.parseLong(digits);
            return value > 0 && value < Integer.MAX_VALUE ? (int) value : -1;
        } catch (NumberFormatException e) {
            return -1;
        }
    }
}
