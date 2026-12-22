// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/**
 * The PC asks for another picture size (the longest side, 0 = the phone's own) without ending the connection.
 * The control arm sets the request, the video arm restarts only its capture with it; neither knows the other.
 */
public final class SizeRequest {
    private static int requested = -1;

    private SizeRequest() {
    }

    public static synchronized void request(int longestSide) {
        requested = Math.max(0, Math.min(longestSide, 16384));
    }

    /** The size asked for since the last call, or -1. */
    public static synchronized int take() {
        int size = requested;
        requested = -1;
        return size;
    }
}
