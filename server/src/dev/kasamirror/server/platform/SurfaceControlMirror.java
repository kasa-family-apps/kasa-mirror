// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.graphics.Rect;
import android.os.IBinder;
import android.view.Surface;

import dev.kasamirror.server.ports.DisplayState;
import dev.kasamirror.server.ports.Mirror;

import java.lang.reflect.Method;

/**
 * Mirrors a display through the system compositor's display API (hidden android.view.SurfaceControl, through reflection).
 * This is the way for Android 10 and 11, which have no DisplayManager.createVirtualDisplay(..., displayIdToMirror, ...).
 * The display is never created "secure": windows that Android protects (FLAG_SECURE) stay blank, as on every other path.
 */
final class SurfaceControlMirror implements Mirror {
    private final Class<?> control;
    private final IBinder token;

    private SurfaceControlMirror(Class<?> control, IBinder token) {
        this.control = control;
        this.token = token;
    }

    static boolean available() {
        try {
            Class<?> c = Class.forName("android.view.SurfaceControl");
            c.getMethod("createDisplay", String.class, boolean.class);
            c.getMethod("setDisplaySurface", IBinder.class, Surface.class);
            return true;
        } catch (Throwable t) {
            return false;
        }
    }

    static Mirror start(String name, int w, int h, DisplayState state, Surface surface) throws Exception {
        Class<?> c = Class.forName("android.view.SurfaceControl");
        IBinder token = (IBinder) c.getMethod("createDisplay", String.class, boolean.class).invoke(null, name, false);
        Method open = c.getMethod("openTransaction");
        Method close = c.getMethod("closeTransaction");
        open.invoke(null);
        try {
            c.getMethod("setDisplaySurface", IBinder.class, Surface.class).invoke(null, token, surface);
            c.getMethod("setDisplayProjection", IBinder.class, int.class, Rect.class, Rect.class)
                    .invoke(null, token, 0, new Rect(0, 0, state.width, state.height), new Rect(0, 0, w, h));
            c.getMethod("setDisplayLayerStack", IBinder.class, int.class).invoke(null, token, state.layerStack);
        } finally {
            close.invoke(null);
        }
        return new SurfaceControlMirror(c, token);
    }

    @Override
    public void release() {
        try {
            control.getMethod("destroyDisplay", IBinder.class).invoke(null, token);
        } catch (Throwable ignored) {
            // the display goes away with the process anyway
        }
    }
}
