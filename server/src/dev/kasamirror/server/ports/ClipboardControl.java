// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the clipboard arm: read the phone's clipboard text (op 0) or put `utf8` on it (op 1), numbered `id`. */
public interface ClipboardControl {
    void request(int id, int op, byte[] utf8);
}
