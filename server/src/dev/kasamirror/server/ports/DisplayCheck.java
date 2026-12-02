// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/**
 * "The display is about to change": for a moment the video arm looks at the display's size and rotation much more often than it
 * otherwise does. The rotation arm says so after it wrote a rotation setting; neither knows the other.
 */
public final class DisplayCheck {
    private static final long FOR_NANOS = 1_500_000_000L;
    private static volatile long until = System.nanoTime();

    private DisplayCheck() {
    }

    public static void soon() {
        until = System.nanoTime() + FOR_NANOS;
    }

    public static boolean hurried() {
        return until - System.nanoTime() > 0;
    }
}
