// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import java.lang.reflect.Constructor;

/** Putting text on the phone's clipboard (hidden constructor, through reflection). */
public final class ClipboardAccess {
    private static ClipboardManager clipboard;

    private ClipboardAccess() {
    }

    public static synchronized void setText(String text) throws Exception {
        if (clipboard == null) {
            Constructor<ClipboardManager> c = ClipboardManager.class.getDeclaredConstructor(Context.class, Handler.class);
            c.setAccessible(true);
            clipboard = c.newInstance(SystemContext.shell(), new Handler(Looper.getMainLooper()));
        }
        clipboard.setPrimaryClip(ClipData.newPlainText("kasamirror", text));
    }
}
