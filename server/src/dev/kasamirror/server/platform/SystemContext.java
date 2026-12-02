// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.app.Application;
import android.content.Context;
import android.os.Looper;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

/** The shell-identity Context every other platform class needs. */
public final class SystemContext {
    private static Context context;

    private SystemContext() {
    }

    public static synchronized Context shell() throws Exception {
        if (context == null) {
            Looper.prepareMainLooper();
            Class<?> at = Class.forName("android.app.ActivityThread");
            Object thread = at.getMethod("systemMain").invoke(null);
            Context system = (Context) at.getMethod("getSystemContext").invoke(thread);
            context = new ShellContext(system);
            takeShellIdentity(at, thread, context);
        }
        return context;
    }

    /**
     * Services that look at "which package is calling" (audio capture, for one) ask the process's application. A process started
     * by adb has none, so it would be called "android", which the system refuses for the shell user. The shell context
     * becomes that application, so such calls come from com.android.shell, the package this user really is.
     */
    private static void takeShellIdentity(Class<?> activityThread, Object thread, Context shell) {
        try {
            Application app = new Application();
            Method attach = Application.class.getDeclaredMethod("attach", Context.class);
            attach.setAccessible(true);
            attach.invoke(app, shell);
            Field initial = activityThread.getDeclaredField("mInitialApplication");
            initial.setAccessible(true);
            initial.set(thread, app);
        } catch (Throwable t) {
            System.err.println("KM_IDENTITY not set: " + t);
        }
    }
}
