// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.security;

import android.net.LocalServerSocket;
import android.net.LocalSocket;

import java.io.IOException;

/**
 * Control centre of the security arm: keeps everything except the PC that started this server out.
 * The session token comes from TokenReader, each connection is checked by Handshake.
 */
public final class Security {
    private static final int MAX_FAILED = 20;

    private Security() {
    }

    /** The session secret the PC sent on standard input. */
    public static byte[] readToken() throws IOException {
        return TokenReader.read();
    }

    /** Waits for a client that knows the token. Returns null after too many refused attempts. */
    public static LocalSocket acceptAuthenticated(LocalServerSocket server, byte[] token, String socketName)
            throws IOException {
        int refused = 0;
        while (refused < MAX_FAILED) {
            LocalSocket candidate = server.accept();
            boolean accepted = false;
            try {
                accepted = Handshake.run(candidate, token, socketName);
            } catch (Exception e) {
                System.err.println("KM_REJECT handshake failed: " + e.getClass().getSimpleName());
            }
            if (accepted) {
                return candidate;
            }
            refused++;
            System.err.println("KM_REJECT #" + refused);
            try {
                candidate.close();
            } catch (IOException ignored) {
                // already closed
            }
        }
        System.err.println("KM_LOCKED too many refused connections, server exits");
        return null;
    }
}
