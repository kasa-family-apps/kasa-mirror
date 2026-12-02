// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** Video and audio messages go out over the same connection: whoever writes holds this lock for one whole message. */
public final class WireLock {
    public static final Object LOCK = new Object();

    private WireLock() {
    }
}
