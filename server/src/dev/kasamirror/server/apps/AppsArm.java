// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.apps;

import dev.kasamirror.server.platform.AppsAccess;
import dev.kasamirror.server.ports.AppsControl;
import dev.kasamirror.server.ports.WireLock;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * Control centre of the apps arm: the launcher's apps when the PC asks, nothing otherwise. Answer to the PC (big endian):
 * type 12, u32 request, u8 status (0 done, 2 failed), u32 length, utf-8 JSON array.
 */
public final class AppsArm implements AppsControl {
    private static final int MSG_APPS = 12;
    private static final int DONE = 0, FAILED = 2;

    private final DataOutputStream out;

    public AppsArm(DataOutputStream out) {
        this.out = out;
    }

    @Override
    public void request(final int id) {
        Thread thread = new Thread(new Runnable() {
            @Override
            public void run() {
                answer(id);
            }
        }, "apps");
        thread.setDaemon(true);
        thread.start();
    }

    private void answer(int id) {
        byte[] body = new byte[0];
        int status = FAILED;
        try {
            JSONArray list = new JSONArray();
            for (String[] app : AppsAccess.launchable()) {
                list.put(new JSONObject().put("name", app[0]).put("package", app[1]).put("activity", app[2]));
            }
            body = list.toString().getBytes(StandardCharsets.UTF_8);
            status = DONE;
        } catch (Throwable t) {
            System.err.println("KM_APPS " + t.getClass().getSimpleName());
        }
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_APPS);
                out.writeInt(id);
                out.writeByte(status);
                out.writeInt(body.length);
                out.write(body);
                out.flush();
            }
        } catch (IOException e) {
            // the PC went away
        }
    }
}
