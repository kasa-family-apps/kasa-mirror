// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.control;

import android.net.LocalSocket;

import dev.kasamirror.server.ports.AppsControl;
import dev.kasamirror.server.ports.AudioSwitch;
import dev.kasamirror.server.ports.ClipboardControl;
import dev.kasamirror.server.ports.KeyFrames;
import dev.kasamirror.server.ports.RotationControl;
import dev.kasamirror.server.ports.ScreenTimeoutControl;
import dev.kasamirror.server.ports.ScreenshotControl;
import dev.kasamirror.server.ports.TreeControl;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;

/**
 * Control centre of the control arm: reads messages from the PC until it disconnects and hands each
 * one to the part that does the work (big endian):
 *   1 touch  : u8 action, i32 x, i32 y, i32 frameW, i32 frameH
 *   2 key    : u8 action (0 down, 1 up), i32 keycode, i32 meta
 *   3 text   : i32 length, utf-8 bytes
 *   4 scroll : i32 x, i32 y, i32 frameW, i32 frameH, f32 horizontal, f32 vertical
 *   5 audio  : u8 capture (0/1), u8 aac (0/1)   -> handed to the audio switch
 *   6 key frame : (no payload) the next picture is a key frame
 *   7 rotation  : u32 request, u8 op, u8 key, u8 value, i64 expected revision -> handed to the rotation control
 *   8 screenshot: u32 request                          -> handed to the screenshot control
 *   9 timeout   : u32 request, u8 op, i32 value, i32 expected -> handed to the screen-timeout control
 *  10 clipboard : u32 request, u8 op, i32 length, utf-8 bytes  -> handed to the clipboard control
 *  11 tree      : u32 request                                   -> handed to the tree control
 *  12 apps      : u32 request                                   -> handed to the apps control
 */
public final class ControlArm {
    private ControlArm() {
    }

    /** Starts listening on a background thread. */
    public static void start(LocalSocket client, int displayId, AudioSwitch audio, RotationControl rotation, ScreenshotControl screenshot,
                             ScreenTimeoutControl timeout, ClipboardControl clipboard, TreeControl tree, AppsControl apps) {
        InputInjector injector = new InputInjector(displayId);
        TextInput text = new TextInput(injector);
        Thread thread = new Thread(() -> loop(client, injector, text, audio, rotation, screenshot, timeout, clipboard, tree, apps), "control");
        thread.setDaemon(true);
        thread.start();
    }

    private static void loop(LocalSocket client, InputInjector injector, TextInput text, AudioSwitch audio, RotationControl rotation,
                             ScreenshotControl screenshot, ScreenTimeoutControl timeout, ClipboardControl clipboard,
                             TreeControl tree, AppsControl apps) {
        try {
            DataInputStream in = new DataInputStream(new BufferedInputStream(client.getInputStream()));
            while (true) {
                switch (in.readUnsignedByte()) {
                    case 1: {
                        int action = in.readUnsignedByte();
                        int x = in.readInt();
                        int y = in.readInt();
                        injector.touch(action, x, y, in.readInt(), in.readInt());
                        break;
                    }
                    case 2: {
                        int action = in.readUnsignedByte();
                        int code = in.readInt();
                        injector.key(action, code, in.readInt());
                        break;
                    }
                    case 3: {
                        byte[] bytes = new byte[Math.min(in.readInt(), 1 << 20)];
                        in.readFully(bytes);
                        text.type(bytes);
                        break;
                    }
                    case 4: {
                        int x = in.readInt();
                        int y = in.readInt();
                        int w = in.readInt();
                        int h = in.readInt();
                        injector.scroll(x, y, w, h, in.readFloat(), in.readFloat());
                        break;
                    }
                    case 6:
                        KeyFrames.request();
                        break;
                    case 5: {
                        boolean capture = in.readUnsignedByte() != 0;
                        audio.set(capture, in.readUnsignedByte() != 0);
                        break;
                    }
                    case 7: {
                        int id = in.readInt();
                        int op = in.readUnsignedByte();
                        int key = in.readUnsignedByte();
                        int value = in.readUnsignedByte();
                        rotation.request(id, op, key, value, in.readLong());
                        break;
                    }
                    case 8:
                        screenshot.request(in.readInt());
                        break;
                    case 9: {
                        int id = in.readInt();
                        int op = in.readUnsignedByte();
                        int value = in.readInt();
                        timeout.request(id, op, value, in.readInt());
                        break;
                    }
                    case 10: {
                        int id = in.readInt();
                        int op = in.readUnsignedByte();
                        int length = in.readInt();
                        if (length < 0 || length > 1 << 20) {
                            return;
                        }
                        byte[] bytes = new byte[length];
                        in.readFully(bytes);
                        clipboard.request(id, op, bytes);
                        break;
                    }
                    case 11:
                        tree.request(in.readInt());
                        break;
                    case 12:
                        apps.request(in.readInt());
                        break;
                    default:
                        return;
                }
            }
        } catch (IOException e) {
            // the PC went away
        }
    }
}
