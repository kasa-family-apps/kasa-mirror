// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.app.UiAutomation;
import android.os.HandlerThread;
import android.os.Looper;
import android.view.accessibility.AccessibilityNodeInfo;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/**
 * The same door Android's own "uiautomator" tool uses, opened for one question and closed again (hidden constructors, through reflection). It is opened so that
 * the user's accessibility services keep running, and it changes nothing on the phone.
 */
public final class UiTreeAccess {
    private static final int DONT_SUPPRESS_ACCESSIBILITY_SERVICES = 1;

    private UiTreeAccess() {
    }

    public interface Reader {
        void read(AccessibilityNodeInfo root) throws Exception;
    }

    /** Hands the root of the window in front to `reader`; false when Android gives none. */
    public static boolean withRoot(Reader reader) throws Exception {
        HandlerThread thread = new HandlerThread("ui-tree");
        thread.start();
        Object automation = null;
        try {
            Class<?> connection = Class.forName("android.app.UiAutomationConnection");
            Constructor<?> c = UiAutomation.class.getDeclaredConstructor(Looper.class, Class.forName("android.app.IUiAutomationConnection"));
            c.setAccessible(true);
            Constructor<?> cc = connection.getDeclaredConstructor();
            cc.setAccessible(true);
            automation = c.newInstance(thread.getLooper(), cc.newInstance());
            Method connect = UiAutomation.class.getDeclaredMethod("connect", int.class);
            connect.setAccessible(true);
            connect.invoke(automation, DONT_SUPPRESS_ACCESSIBILITY_SERVICES);
            AccessibilityNodeInfo root = null;
            for (int i = 0; i < 15 && root == null; i++) {
                root = ((UiAutomation) automation).getRootInActiveWindow();
                if (root == null) {
                    Thread.sleep(100);
                }
            }
            if (root == null) {
                return false;
            }
            reader.read(root);
            return true;
        } finally {
            if (automation != null) {
                try {
                    Method disconnect = UiAutomation.class.getDeclaredMethod("disconnect");
                    disconnect.setAccessible(true);
                    disconnect.invoke(automation);
                } catch (Exception e) {
                    // never connected
                }
            }
            thread.quit();
        }
    }
}
