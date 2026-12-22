// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** When the PC last said anything over the control connection. A session without a picture ends by itself when the PC has been silent for long. */
public final class Idle {
    private static volatile long last = System.nanoTime();

    private Idle() {
    }

    public static void heard() {
        last = System.nanoTime();
    }

    public static long quietMs() {
        return (System.nanoTime() - last) / 1_000_000L;
    }
}
