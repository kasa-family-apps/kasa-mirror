// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.tree;

import android.graphics.Rect;
import android.view.accessibility.AccessibilityNodeInfo;

import dev.kasamirror.server.platform.UiTreeAccess;
import dev.kasamirror.server.ports.TreeControl;
import dev.kasamirror.server.ports.WireLock;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

/**
 * Control centre of the tree arm: the visible controls of the window in front (kind, text, description, id, place, what can be done), when the PC asks and
 * nothing otherwise. The text of a password field is never read. Answer to the PC (big endian): type 11, u32 request, u8 status (0 done, 2 not to be had),
 * u32 length, utf-8 JSON array.
 */
public final class TreeArm implements TreeControl {
    private static final int MSG_TREE = 11;
    private static final int DONE = 0, FAILED = 2;
    private static final int MAX_NODES = 600, MAX_TEXT = 300, MAX_DEPTH = 60;

    private final DataOutputStream out;
    private final ExecutorService worker = Executors.newSingleThreadExecutor(new ThreadFactory() {
        @Override
        public Thread newThread(Runnable work) {
            Thread thread = new Thread(work, "tree");
            thread.setDaemon(true);
            return thread;
        }
    });

    public TreeArm(DataOutputStream out) {
        this.out = out;
    }

    @Override
    public void request(final int id) {
        worker.execute(new Runnable() {
            @Override
            public void run() {
                answer(id);
            }
        });
    }

    private void answer(int id) {
        byte[] body = new byte[0];
        int status = FAILED;
        try {
            final JSONArray nodes = new JSONArray();
            if (UiTreeAccess.withRoot(new UiTreeAccess.Reader() {
                @Override
                public void read(AccessibilityNodeInfo root) throws Exception {
                    walk(root, nodes, 0);
                }
            })) {
                body = nodes.toString().getBytes(StandardCharsets.UTF_8);
                status = DONE;
            }
        } catch (Throwable t) {
            System.err.println("KM_TREE " + (t.getCause() != null ? t.getCause() : t).getClass().getSimpleName());
        }
        try {
            synchronized (WireLock.LOCK) {
                out.writeByte(MSG_TREE);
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

    private static void walk(AccessibilityNodeInfo node, JSONArray nodes, int depth) throws JSONException {
        if (node == null || nodes.length() >= MAX_NODES || depth > MAX_DEPTH) {
            return;
        }
        if (node.isVisibleToUser()) {
            String text = node.isPassword() ? "" : cut(node.getText());
            String description = node.isPassword() ? "" : cut(node.getContentDescription());
            String name = node.getViewIdResourceName();
            StringBuilder can = new StringBuilder();
            if (node.isClickable()) can.append("click ");
            if (node.isLongClickable()) can.append("long_click ");
            if (node.isScrollable()) can.append("scroll ");
            if (node.isEditable()) can.append("edit ");
            if (node.isCheckable()) can.append(node.isChecked() ? "checked " : "unchecked ");
            if (node.isFocused()) can.append("focused ");
            if (node.isSelected()) can.append("selected ");
            if (!node.isEnabled()) can.append("disabled ");
            if (node.isPassword()) can.append("password ");
            if (text.length() > 0 || description.length() > 0 || can.length() > 0) {
                Rect r = new Rect();
                node.getBoundsInScreen(r);
                JSONObject o = new JSONObject();
                CharSequence kind = node.getClassName();
                String k = kind == null ? "" : kind.toString();
                o.put("kind", k.substring(k.lastIndexOf('.') + 1));
                if (text.length() > 0) o.put("text", text);
                if (description.length() > 0) o.put("description", description);
                if (name != null) o.put("id", name.substring(name.indexOf('/') + 1));
                if (can.length() > 0) o.put("state", can.toString().trim());
                o.put("bounds", new JSONArray().put(r.left).put(r.top).put(r.right).put(r.bottom));
                nodes.put(o);
            }
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            walk(node.getChild(i), nodes, depth + 1);
        }
    }

    private static String cut(CharSequence s) {
        if (s == null) {
            return "";
        }
        return s.length() > MAX_TEXT ? s.subSequence(0, MAX_TEXT).toString() : s.toString();
    }
}
