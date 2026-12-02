// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.control;

import android.os.SystemClock;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.MotionEvent;

import dev.kasamirror.server.platform.InputAccess;
import dev.kasamirror.server.ports.DisplayPort;
import dev.kasamirror.server.ports.DisplayState;

/** Turns touch, scroll and key messages into input events on the phone. */
final class InputInjector {
    static final int TOUCH_DOWN = 0;
    static final int TOUCH_UP = 1;

    private final int displayId;
    private final MotionEvent.PointerProperties[] fingerProps = {new MotionEvent.PointerProperties()};
    private final MotionEvent.PointerProperties[] mouseProps = {new MotionEvent.PointerProperties()};
    private final MotionEvent.PointerCoords[] coords = {new MotionEvent.PointerCoords()};
    private long downTime;
    private boolean reportedFailure;
    private int logged;

    InputInjector(int displayId) {
        this.displayId = displayId;
        fingerProps[0].id = 0;
        fingerProps[0].toolType = MotionEvent.TOOL_TYPE_FINGER;
        mouseProps[0].id = 0;
        mouseProps[0].toolType = MotionEvent.TOOL_TYPE_MOUSE;
        coords[0].size = 1f;
    }

    /** Maps a point on the encoded frame (frameW x frameH) to display coordinates. */
    private float[] toDisplay(int x, int y, int frameW, int frameH) {
        DisplayState s = DisplayPort.latest();
        if (s == null || frameW <= 0 || frameH <= 0) {
            return new float[]{x, y};
        }
        return new float[]{x * (float) s.width / frameW, y * (float) s.height / frameH};
    }

    void touch(int action, int x, int y, int frameW, int frameH) {
        float[] p = toDisplay(x, y, frameW, frameH);
        int motion;
        switch (action) {
            case TOUCH_DOWN:
                motion = MotionEvent.ACTION_DOWN;
                downTime = SystemClock.uptimeMillis();
                break;
            case TOUCH_UP:
                motion = MotionEvent.ACTION_UP;
                break;
            default:
                motion = MotionEvent.ACTION_MOVE;
                break;
        }
        coords[0].x = p[0];
        coords[0].y = p[1];
        coords[0].pressure = action == TOUCH_UP ? 0f : 1f;
        long now = SystemClock.uptimeMillis();
        MotionEvent e = MotionEvent.obtain(downTime, now, motion, 1, fingerProps, coords, 0, 0,
                1f, 1f, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, 0);
        inject(e);
        e.recycle();
    }

    void scroll(int x, int y, int frameW, int frameH, float h, float v) {
        float[] p = toDisplay(x, y, frameW, frameH);
        coords[0].x = p[0];
        coords[0].y = p[1];
        coords[0].pressure = 1f;
        coords[0].setAxisValue(MotionEvent.AXIS_HSCROLL, h);
        coords[0].setAxisValue(MotionEvent.AXIS_VSCROLL, v);
        long now = SystemClock.uptimeMillis();
        MotionEvent e = MotionEvent.obtain(now, now, MotionEvent.ACTION_SCROLL, 1, mouseProps, coords, 0, 0,
                1f, 1f, 0, 0, InputDevice.SOURCE_MOUSE, 0);
        inject(e);
        e.recycle();
        coords[0].setAxisValue(MotionEvent.AXIS_HSCROLL, 0f);
        coords[0].setAxisValue(MotionEvent.AXIS_VSCROLL, 0f);
    }

    void key(int action, int keyCode, int meta) {
        long now = SystemClock.uptimeMillis();
        KeyEvent e = new KeyEvent(now, now, action == 0 ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, keyCode, 0,
                meta, KeyCharacterMap.VIRTUAL_KEYBOARD, 0, 0, InputDevice.SOURCE_KEYBOARD);
        inject(e);
    }

    void inject(InputEvent e) {
        try {
            if (displayId != 0) {
                InputEvent.class.getMethod("setDisplayId", int.class).invoke(e, displayId);
            }
            boolean accepted = InputAccess.inject(e);
            if (!accepted || logged < 4) {
                logged++;
                System.err.println("KM_INJ " + e + " accepted=" + accepted);
            }
        } catch (Throwable t) {
            report("inject", t);
        }
    }

    void report(String what, Throwable t) {
        if (!reportedFailure) {
            reportedFailure = true;
            System.err.println("KM_ERR " + what + ": " + t);
            t.printStackTrace();
        }
    }
}
