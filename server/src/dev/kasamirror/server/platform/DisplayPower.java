// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.os.IBinder;

import java.lang.reflect.Method;

/**
 * The power state of the phone's own (internal) display, through the compositor's hidden API (reflection, as the rest of the platform package). Switching the physical panel off does not
 * stop the display from being composed, so the picture that goes to the PC and the touches that come from it go on. Where the system offers no way to reach the display (the token, or the
 * call itself), {@link #supported()} is false and nothing is attempted. The power button of the phone always wins: Android sets the power state again by itself when it is pressed.
 */
public final class DisplayPower {
    public static final int MODE_OFF = 0;
    public static final int MODE_NORMAL = 2;

    private static IBinder token;
    private static Method setMode;

    private DisplayPower() {
    }

    private static synchronized boolean prepare() {
        if (token != null && setMode != null) {
            return true;
        }
        try {
            Class<?> control = Class.forName("android.view.SurfaceControl");
            Method set = control.getMethod("setDisplayPowerMode", IBinder.class, int.class);
            IBinder found = findToken(control);
            if (found == null) {
                return false;
            }
            token = found;
            setMode = set;
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    /** The internal display's token: the newest way first, each older one only when the newer one is not there. */
    private static IBinder findToken(Class<?> control) {
        try {                                                          // Android 10 and later with the display ids in SurfaceControl
            Method ids = control.getMethod("getPhysicalDisplayIds");
            long[] all = (long[]) ids.invoke(null);
            if (all != null && all.length > 0) {
                return (IBinder) control.getMethod("getPhysicalDisplayToken", long.class).invoke(null, all[0]);
            }
        } catch (Throwable ignored) {
            // not here: the next way
        }
        try {
            return (IBinder) control.getMethod("getInternalDisplayToken").invoke(null);
        } catch (Throwable ignored) {
            // not here: the next way
        }
        try {
            return (IBinder) control.getMethod("getBuiltInDisplay", int.class).invoke(null, 0);
        } catch (Throwable ignored) {
            return null;
        }
    }

    public static boolean supported() {
        return prepare();
    }

    /** @return true when the call was made without an error */
    public static synchronized boolean set(int mode) {
        if (!prepare()) {
            return false;
        }
        try {
            setMode.invoke(null, token, mode);
            return true;
        } catch (Throwable t) {
            System.err.println("KM_DISPLAY_POWER " + (t.getCause() != null ? t.getCause() : t));
            return false;
        }
    }
}
