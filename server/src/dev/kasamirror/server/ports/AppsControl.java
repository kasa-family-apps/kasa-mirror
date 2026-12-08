// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the apps arm: the PC wants the launchable apps, numbered `id`. */
public interface AppsControl {
    void request(int id);
}
