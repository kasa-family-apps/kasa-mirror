// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;

import java.lang.reflect.Constructor;

/** The phone's clipboard text, read and written (hidden constructor, through reflection). */
public final class ClipboardAccess {
    private static ClipboardManager clipboard;

    private ClipboardAccess() {
    }

    public static synchronized void setText(String text) throws Exception {
        manager().setPrimaryClip(ClipData.newPlainText("kasamirror", text));
    }

    /** The text on the clipboard, or null (nothing, or not text: a picture or file is never opened). */
    public static synchronized CharSequence getText() throws Exception {
        ClipData clip = manager().getPrimaryClip();
        return clip == null || clip.getItemCount() == 0 ? null : clip.getItemAt(0).getText();
    }

    /** When something was last put on the clipboard (it changes even when the same text is copied again); 0 when it holds nothing. */
    public static synchronized long stamp() throws Exception {
        android.content.ClipDescription description = manager().getPrimaryClipDescription();
        return description == null ? 0 : description.getTimestamp();
    }

    private static ClipboardManager manager() throws Exception {
        if (clipboard == null) {
            Constructor<ClipboardManager> c = ClipboardManager.class.getDeclaredConstructor(Context.class, Handler.class);
            c.setAccessible(true);
            clipboard = c.newInstance(SystemContext.shell(), new Handler(Looper.getMainLooper()));
        }
        return clipboard;
    }
}
