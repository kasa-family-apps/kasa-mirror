// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the screen-timeout arm: the PC reads or sets the phone's screen timeout. */
public interface ScreenTimeoutControl {
    /**
     * @param id       the PC's number for this request, repeated in the answer
     * @param op       0 read, 1 write
     * @param value    the timeout to write, in milliseconds
     * @param expected the write happens only if the timeout is still this (-1: whatever it is)
     */
    void request(int id, int op, int value, int expected);
}
