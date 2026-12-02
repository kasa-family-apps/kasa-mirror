// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.security;

import android.net.Credentials;
import android.net.LocalSocket;
import android.os.Process;

import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * A connection has to prove that it knows the token before it gets a single byte of video or can send
 * any input:
 *
 *   server -> PC : "KMV2", 16 random bytes (nonce)
 *   PC -> server : HMAC-SHA256(token, 'C' + nonce + socket name)
 *   server -> PC : 1 (accepted) + HMAC-SHA256(token, 'S' + nonce + socket name)   or   0 (refused)
 *
 * The token itself never crosses the connection, and the PC checks the server's proof too, so neither
 * side can be impersonated. As an extra check the peer must run as the same Android user as this server
 * (the shell user adb uses): ordinary apps are turned away before any data is exchanged.
 */
final class Handshake {
    private static final byte[] MAGIC = "KMV2".getBytes(StandardCharsets.US_ASCII);
    private static final int TIMEOUT_MS = 5_000;

    private Handshake() {
    }

    static boolean run(LocalSocket socket, byte[] token, String socketName) throws Exception {
        Credentials peer = socket.getPeerCredentials();
        if (peer.getUid() != Process.myUid()) {
            System.err.println("KM_REJECT peer uid " + peer.getUid() + " is not " + Process.myUid());
            return false;
        }
        socket.setSoTimeout(TIMEOUT_MS);
        OutputStream out = socket.getOutputStream();
        InputStream in = socket.getInputStream();

        byte[] nonce = new byte[16];
        new SecureRandom().nextBytes(nonce);
        out.write(MAGIC);
        out.write(nonce);
        out.flush();

        byte[] reply = new byte[32];
        int got = 0;
        while (got < reply.length) {
            int n = in.read(reply, got, reply.length - got);
            if (n < 0) {
                return false;
            }
            got += n;
        }
        // constant time comparison, so the answer does not leak how many bytes were right
        if (!MessageDigest.isEqual(reply, proof(token, 'C', nonce, socketName))) {
            out.write(0);
            out.flush();
            return false;
        }
        out.write(1);
        out.write(proof(token, 'S', nonce, socketName));
        out.flush();
        socket.setSoTimeout(0);
        System.err.println("KM_AUTH ok, peer uid " + peer.getUid());
        return true;
    }

    private static byte[] proof(byte[] token, char side, byte[] nonce, String socketName) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(token, "HmacSHA256"));
        mac.update((byte) side);
        mac.update(nonce);
        mac.update(socketName.getBytes(StandardCharsets.UTF_8));
        return mac.doFinal();
    }
}
