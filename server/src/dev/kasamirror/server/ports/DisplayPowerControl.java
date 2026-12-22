// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** What the control arm may ask of the display-power arm: the PC darkens the phone's physical screen while the mirroring goes on, or gives the light back (FIZIKSEL-EKRAN-01). */
public interface DisplayPowerControl {
    /**
     * @param id the PC's number for this request, repeated in the answer
     * @param op 0 read the state, 1 darken the physical screen, 2 give the light back
     */
    void request(int id, int op);

    /** The connection ends: a screen this arm darkened is given back. */
    void shutdown();
}
