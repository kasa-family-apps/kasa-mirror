// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.content.Context;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.view.Surface;

import dev.kasamirror.server.ports.DisplayState;
import dev.kasamirror.server.ports.Mirror;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/** Reading a display's size and mirroring it into a surface (hidden Android APIs, through reflection). */
public final class DisplayAccess {
    private static DisplayManager displayManager;

    private DisplayAccess() {
    }

    private static synchronized DisplayManager displayManager() throws Exception {
        if (displayManager == null) {
            Constructor<DisplayManager> c = DisplayManager.class.getDeclaredConstructor(Context.class);
            c.setAccessible(true);
            displayManager = c.newInstance(SystemContext.shell());
        }
        return displayManager;
    }

    public static DisplayState state(int displayId) throws Exception {
        Class<?> g = Class.forName("android.hardware.display.DisplayManagerGlobal");
        Object global = g.getMethod("getInstance").invoke(null);
        Object info = g.getMethod("getDisplayInfo", int.class).invoke(global, displayId);
        if (info == null) {
            throw new IllegalStateException("No display " + displayId);
        }
        Class<?> c = info.getClass();
        DisplayState s = new DisplayState();
        s.width = c.getField("logicalWidth").getInt(info);
        s.height = c.getField("logicalHeight").getInt(info);
        s.rotation = c.getField("rotation").getInt(info);
        s.densityDpi = c.getField("logicalDensityDpi").getInt(info);
        try {
            s.layerStack = c.getField("layerStack").getInt(info);     // only the compositor path needs it
        } catch (NoSuchFieldException e) {
            s.layerStack = 0;
        }
        return s;
    }

    /**
     * Mirrors the display into the given surface. Where the system offers a virtual display that mirrors another display
     * (Android 12 and later) that is used, exactly as before; where it does not (Android 10 and 11) the compositor's
     * display API is used instead. The choice is made by asking the system what it has, not by its version number.
     */
    public static Mirror mirror(String name, int w, int h, DisplayState state, int displayId, Surface surface) throws Exception {
        Method m = null;
        try {
            m = DisplayManager.class.getMethod(
                    "createVirtualDisplay", String.class, int.class, int.class, int.class, Surface.class);
        } catch (NoSuchMethodException e) {
            if (!SurfaceControlMirror.available() || displayId != 0) {
                throw e;
            }
        }
        if (m == null) {
            return SurfaceControlMirror.start(name, w, h, state, surface);
        }
        final VirtualDisplay display = (VirtualDisplay) m.invoke(displayManager(), name, w, h, displayId, surface);
        return new Mirror() {
            @Override
            public void release() {
                display.release();
            }
        };
    }
}
