// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the screenshot arm: the PC wants one full-size picture of the screen, numbered `id`. */
public interface ScreenshotControl {
    void request(int id);
}
