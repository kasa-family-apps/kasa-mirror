// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/**
 * The PC asks for a fresh key frame (a recording must start on one, and a static screen would otherwise wait for the next scheduled one).
 * The control arm sets the request, the video arm answers it; neither knows the other.
 */
public final class KeyFrames {
    private static volatile boolean requested;

    private KeyFrames() {
    }

    public static void request() {
        requested = true;
    }

    /** True once per request. */
    public static boolean take() {
        if (!requested) {
            return false;
        }
        requested = false;
        return true;
    }
}
