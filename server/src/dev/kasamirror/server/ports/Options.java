// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.ports;

/** Command line options passed as key=value pairs. Shared by the brain and the arms through this port. */
public final class Options {
    public String socketName = "kasamirror";
    public int maxSize = 0;          // 0 = native resolution
    public int bitRate = 16_000_000;
    public int maxFps = 60;
    public int bitrateMode = -1;     // -1 = the encoder's own default; otherwise BITRATE_MODE_* (0 CQ, 1 VBR, 2 CBR), used only when the encoder supports it
    public int displayId = 0;
    public boolean video = true;     // false: a session without a picture (only the control connection, for keeping a screen on while the phone is not mirrored)

    public static Options parse(String[] args) {
        Options o = new Options();
        for (String a : args) {
            int eq = a.indexOf('=');
            if (eq < 0) {
                continue;
            }
            String k = a.substring(0, eq);
            String v = a.substring(eq + 1);
            switch (k) {
                case "socket":
                    o.socketName = v;
                    break;
                case "max_size":
                    o.maxSize = Integer.parseInt(v);
                    break;
                case "bit_rate":
                    o.bitRate = Integer.parseInt(v);
                    break;
                case "max_fps":
                    o.maxFps = Integer.parseInt(v);
                    break;
                case "bitrate_mode":
                    o.bitrateMode = Integer.parseInt(v);
                    break;
                case "display_id":
                    o.displayId = Integer.parseInt(v);
                    break;
                case "video":
                    o.video = !v.equals("0");
                    break;
                default:
                    break;
            }
        }
        return o;
    }
}
