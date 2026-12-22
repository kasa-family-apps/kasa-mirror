// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the screen-timeout arm: the PC reads the phone's screen timeout (a write is refused). */
public interface ScreenTimeoutControl {
    /**
     * @param id       the PC's number for this request, repeated in the answer
     * @param op       0 read (anything else is refused)
     * @param value    unused
     * @param expected unused
     */
    void request(int id, int op, int value, int expected);
}
