// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.security;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

/**
 * The PC creates a random 32 byte token for each session and sends it on the server's standard input
 * (not on the command line, where other programs could read it).
 */
final class TokenReader {
    private static final int TOKEN_BYTES = 32;
    private static final int TOKEN_WAIT_MS = 10_000;

    private TokenReader() {
    }

    /** First line of standard input, 64 hex digits. */
    static byte[] read() throws IOException {
        final String[] line = new String[1];
        Thread reader = new Thread(() -> {
            try {
                line[0] = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8)).readLine();
            } catch (IOException ignored) {
                // no token arrives
            }
        }, "token");
        reader.setDaemon(true);
        reader.start();
        try {
            reader.join(TOKEN_WAIT_MS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        String hex = line[0] == null ? "" : line[0].trim();
        if (hex.length() != TOKEN_BYTES * 2) {
            throw new SecurityException("KM_NO_TOKEN: the PC did not send a session token");
        }
        byte[] token = new byte[TOKEN_BYTES];
        for (int i = 0; i < TOKEN_BYTES; i++) {
            int hi = Character.digit(hex.charAt(2 * i), 16);
            int lo = Character.digit(hex.charAt(2 * i + 1), 16);
            if (hi < 0 || lo < 0) {
                throw new SecurityException("KM_BAD_TOKEN");
            }
            token[i] = (byte) (hi << 4 | lo);
        }
        return token;
    }
}
