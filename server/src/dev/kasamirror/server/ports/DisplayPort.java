// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/**
 * The one place where the video arm tells the control arm how big the display is right now, so touch
 * coordinates can be mapped without either arm knowing about the other.
 */
public final class DisplayPort {
    private static volatile DisplayState latest;

    private DisplayPort() {
    }

    public static void publish(DisplayState state) {
        latest = state;
    }

    public static DisplayState latest() {
        return latest;
    }
}
