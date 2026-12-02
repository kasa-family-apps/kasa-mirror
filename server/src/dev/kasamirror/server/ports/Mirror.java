// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** A running copy of a display's picture into a surface; release() stops it. */
public interface Mirror {
    void release();
}
