// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the rotation arm: the PC reads or changes the phone's two rotation settings. */
public interface RotationControl {
    /**
     * @param id       the PC's number for this request, repeated in the answer
     * @param op       0 read, 1 write
     * @param key      0 automatic rotation, 1 the angle
     * @param value    the value to write
     * @param expected the revision number the row must still have for the write to happen (-1: the row does not exist)
     */
    void request(int id, int op, int key, int value, long expected);
}
