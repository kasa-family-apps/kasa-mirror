// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the keep-active arm: one "the phone is in use" signal, answered with how long the screen stays on without it. */
public interface KeepActiveControl {
    /** @param id the PC's number for this request, repeated in the answer */
    void request(int id);
}
