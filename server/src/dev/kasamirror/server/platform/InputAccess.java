// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.view.InputEvent;

import java.lang.reflect.Method;

/** Injecting touch and key events into the system (hidden input manager API, through reflection). */
public final class InputAccess {
    private static Object inputService;
    private static Method injectMethod;

    private InputAccess() {
    }

    private static synchronized void init() throws Exception {
        if (injectMethod != null) {
            return;
        }
        Exception last = null;
        for (String name : new String[]{"android.hardware.input.InputManagerGlobal",
                "android.hardware.input.InputManager"}) {
            try {
                Class<?> c = Class.forName(name);
                Object instance = c.getMethod("getInstance").invoke(null);
                Method best = null;
                for (Method m : c.getMethods()) {
                    Class<?>[] p = m.getParameterTypes();
                    if (m.getName().equals("injectInputEvent") && p.length >= 2 && p.length <= 3
                            && p[0] == InputEvent.class && p[1] == int.class
                            && (best == null || p.length < best.getParameterTypes().length)) {
                        best = m;
                    }
                }
                if (best != null) {
                    inputService = instance;
                    injectMethod = best;
                    return;
                }
            } catch (Exception e) {
                last = e;
            }
        }
        throw new IllegalStateException("No input injection API", last);
    }

    /** Injects an input event asynchronously. */
    public static boolean inject(InputEvent event) throws Exception {
        init();
        Object result;
        if (injectMethod.getParameterTypes().length == 3) {
            result = injectMethod.invoke(inputService, event, 0, -1);
        } else {
            result = injectMethod.invoke(inputService, event, 0);
        }
        return !(result instanceof Boolean) || (Boolean) result;
    }
}
