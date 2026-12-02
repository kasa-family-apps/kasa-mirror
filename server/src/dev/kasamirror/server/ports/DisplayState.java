// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** Current logical size, rotation and density of a display. */
public final class DisplayState {
    public int width;
    public int height;
    public int rotation;
    public int densityDpi;
    public int layerStack;       // which set of windows the system compositor draws on this display

    public boolean sameSize(DisplayState o) {
        return o != null && width == o.width && height == o.height;
    }
}
