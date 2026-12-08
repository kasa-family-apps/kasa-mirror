// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the tree arm: the PC wants the controls of the screen, numbered `id`. */
public interface TreeControl {
    void request(int id);
}
