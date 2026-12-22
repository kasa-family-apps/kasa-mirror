// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server;

import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Build;

import dev.kasamirror.server.apps.AppsArm;
import dev.kasamirror.server.audio.AudioArm;
import dev.kasamirror.server.awake.KeepActiveArm;
import dev.kasamirror.server.awake.ScreenTimeoutArm;
import dev.kasamirror.server.display.DisplayPowerArm;
import dev.kasamirror.server.clipboard.ClipboardArm;
import dev.kasamirror.server.control.ControlArm;
import dev.kasamirror.server.platform.SystemContext;
import dev.kasamirror.server.ports.Idle;
import dev.kasamirror.server.ports.Options;
import dev.kasamirror.server.rotation.RotationArm;
import dev.kasamirror.server.screenshot.ScreenshotArm;
import dev.kasamirror.server.security.Security;
import dev.kasamirror.server.tree.TreeArm;
import dev.kasamirror.server.video.VideoArm;

import java.io.BufferedOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * KASA Mirror phone-side server: the brain. It runs on the phone through app_process and only
 * coordinates the arms, in this order:
 *
 *   1. security : read the session token, accept only a client that proves it knows it
 *   2. control  : start listening for touch, key and text messages from the PC
 *                 (when the PC asks through control: rotation reads and writes the two rotation settings, screenshot makes one
 *                 full-size picture, awake reads the screen timeout and, as keep-active, signals that the phone is in use (no setting is changed), clipboard reads or writes the clipboard text, tree lists the controls of the screen, apps lists the launchable apps; each does nothing until asked)
 *   3. audio    : on the PC's request, capture the phone's sound output on its own thread (never needed for the video)
 *   4. video    : capture the display and stream H.264 until the PC leaves (video=0: no picture, the session only serves control until the PC leaves
 *                 or has said nothing for a minute, so no program is left on the phone)
 *
 * Android's hidden APIs are reached only through the platform package, and the arms share nothing but
 * the ports package (options and the current display size).
 *
 * Wire format (big endian): handshake and proofs, see security.Handshake; then 64 bytes device name
 * (utf-8, zero padded); after that video messages (video.StreamWriter) go to the PC and control messages
 * (control.ControlArm) come back.
 */
public final class Server {
    private static final long PICTURELESS_QUIET_LIMIT_MS = 60_000;

    private Server() {
    }

    public static void main(String[] args) {
        try {
            run(Options.parse(args));
        } catch (Throwable t) {
            t.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }

    private static void run(Options opt) throws Exception {
        byte[] token = Security.readToken();
        SystemContext.shell();
        try (LocalServerSocket server = new LocalServerSocket(opt.socketName)) {
            System.out.println("KM_READY " + opt.socketName);
            System.out.flush();
            LocalSocket authenticated = Security.acceptAuthenticated(server, token, opt.socketName);
            if (authenticated == null) {
                return;
            }
            try (LocalSocket client = authenticated) {
                DataOutputStream out = new DataOutputStream(
                        new BufferedOutputStream(client.getOutputStream(), 1 << 16));
                writeDeviceName(out);
                AudioArm audio = new AudioArm(out);
                DisplayPowerArm power = new DisplayPowerArm(out);
                Thread control = ControlArm.start(client, opt.displayId, audio, new RotationArm(out), new ScreenshotArm(out, opt.displayId),
                        new ScreenTimeoutArm(out), new ClipboardArm(out), new TreeArm(out), new AppsArm(out), power, new KeepActiveArm(out, opt.displayId));
                try {
                    if (opt.video) {
                        VideoArm.stream(opt, out);
                    } else {
                        holdWithoutPicture(control);
                    }
                } finally {
                    audio.shutdown();
                    power.shutdown();
                }
            }
        }
    }

    /** A session without a picture lives while the control connection does, and ends when the PC has been silent for a minute (the PC speaks at least every 15 seconds). */
    private static void holdWithoutPicture(Thread control) throws InterruptedException {
        while (control.isAlive()) {
            control.join(2000);
            if (Idle.quietMs() > PICTURELESS_QUIET_LIMIT_MS) {
                System.out.println("KM_IDLE_END");
                System.out.flush();
                return;
            }
        }
    }

    /** Sent once the PC has proven it knows the session token. */
    private static void writeDeviceName(DataOutputStream out) throws IOException {
        byte[] name = new byte[64];
        byte[] model = Build.MODEL.getBytes(StandardCharsets.UTF_8);
        System.arraycopy(model, 0, name, 0, Math.min(model.length, name.length));
        out.write(name);
        out.flush();
    }
}
