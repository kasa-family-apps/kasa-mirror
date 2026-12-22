// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.display;

import dev.kasamirror.server.platform.DisplayPower;
import dev.kasamirror.server.ports.DisplayPowerControl;

import java.io.DataOutputStream;
import java.io.IOException;

/**
 * Control centre of the display-power arm (FIZIKSEL-EKRAN-01): darkens the phone's physical screen on the PC's word and gives the light back, and remembers only whether IT darkened it, so a
 * screen it did not touch is never switched. When the connection ends, or the process is stopped, a screen this arm darkened is given back.
 *
 * Answer to the PC (big endian): type 13, u32 request, u8 status (0 done, 1 not supported on this phone, 2 failed), u8 state (0 dark, 1 lit, 2 not known).
 */
public final class DisplayPowerArm implements DisplayPowerControl {
    private static final int MSG_DISPLAY = 13;
    private static final int DONE = 0, UNSUPPORTED = 1, FAILED = 2;
    private static final int DARK = 0, LIT = 1, UNKNOWN = 2;

    private final DataOutputStream out;
    private boolean dark;

    public DisplayPowerArm(DataOutputStream out) {
        this.out = out;
        Runtime.getRuntime().addShutdownHook(new Thread(this::shutdown, "display-power-restore"));      // (the process is stopped: the light comes back)
    }

    @Override
    public synchronized void request(int id, int op) {
        int status = DONE;
        if (!DisplayPower.supported()) {
            status = UNSUPPORTED;
        } else if (op == 1) {
            status = DisplayPower.set(DisplayPower.MODE_OFF) ? DONE : FAILED;
            if (status == DONE) {
                dark = true;
            }
        } else if (op == 2) {
            if (dark) {                                                // only a screen this arm darkened is lit again: a screen that is off for another reason stays as it is
                status = DisplayPower.set(DisplayPower.MODE_NORMAL) ? DONE : FAILED;
                if (status == DONE) {
                    dark = false;
                }
            }
        } else if (op != 0) {
            status = FAILED;
        }
        answer(id, status, status == UNSUPPORTED ? UNKNOWN : (dark ? DARK : LIT));
    }

    @Override
    public synchronized void shutdown() {
        if (dark) {
            DisplayPower.set(DisplayPower.MODE_NORMAL);
            dark = false;
        }
    }

    private void answer(int id, int status, int state) {
        try {
            synchronized (out) {
                out.writeByte(MSG_DISPLAY);
                out.writeInt(id);
                out.writeByte(status);
                out.writeByte(state);
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }
}
