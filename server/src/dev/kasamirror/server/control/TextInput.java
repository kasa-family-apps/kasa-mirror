// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.control;

import android.view.InputDevice;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;

import dev.kasamirror.server.platform.ClipboardAccess;

import java.nio.charset.StandardCharsets;

/** Typing text on the phone: short plain ASCII key by key, anything else through the clipboard. */
final class TextInput {
    private static final int KEYCODE_PASTE = 279;
    private static final int MAX_KEY_TEXT = 12;

    private final InputInjector injector;

    TextInput(InputInjector injector) {
        this.injector = injector;
    }

    void type(byte[] utf8) {
        String text = new String(utf8, StandardCharsets.UTF_8);
        if (text.isEmpty()) {
            return;
        }
        if (text.length() <= MAX_KEY_TEXT && isAscii(text)) {
            KeyEvent[] events = KeyCharacterMap.load(KeyCharacterMap.VIRTUAL_KEYBOARD).getEvents(text.toCharArray());
            if (events != null) {
                for (KeyEvent e : events) {
                    injector.inject(e);
                }
                return;
            }
        }
        try {
            ClipboardAccess.setText(text);
            injector.key(0, KEYCODE_PASTE, 0);
            injector.key(1, KEYCODE_PASTE, 0);
        } catch (Throwable t) {
            injector.report("clipboard", t);
        }
    }

    private static boolean isAscii(String s) {
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < 32 || c > 126) {
                return false;
            }
        }
        return true;
    }
}
