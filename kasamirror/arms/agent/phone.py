# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The phones, through the connections that already exist (the phone's own link): list, state, a quick view of the live picture, a full-size screenshot, taps,
swipes and holds, safe keys and text. Positions are NORMALIZED (0..1 of the phone's screen) because the picture shown on this computer is scaled and changes size by itself.
A person using that phone pauses the agent on it; the stop switch lifts a finger that is down."""
from __future__ import annotations

import threading

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication, QImage

from . import guards, pictures
from ...host import agent_wire as wire
from .registry import command

KEYS = {"HOME": 3, "BACK": 4, "CALL": 5, "ENDCALL": 6, "DPAD_UP": 19, "DPAD_DOWN": 20, "DPAD_LEFT": 21, "DPAD_RIGHT": 22, "DPAD_CENTER": 23, "VOLUME_UP": 24, "VOLUME_DOWN": 25,
        "POWER": 26, "CAMERA": 27, "TAB": 61, "SPACE": 62, "ENTER": 66, "DEL": 67, "MENU": 82, "SEARCH": 84, "PAGE_UP": 92, "PAGE_DOWN": 93, "ESCAPE": 111, "FORWARD_DEL": 112,
        "MOVE_HOME": 122, "MOVE_END": 123, "MEDIA_PLAY_PAUSE": 85, "MEDIA_NEXT": 87, "MEDIA_PREVIOUS": 88, "MUTE": 164, "APP_SWITCH": 187, "WAKEUP": 224, "SLEEP": 223, "NOTIFICATION": 83}
MAX_TEXT = 5000


def _link(call, serial: str):
    return call.phone(str(serial))


def _frame(link) -> tuple[int, int]:
    w, h = link.native_size
    if not w or not h:
        raise KeyError("no_picture_yet")
    return int(w), int(h)


@command("phone.list", "read", "The phones that are mirrored in the program now.")
def phone_list(call, a):
    return {"phones": [{"serial": s, "name": call.host.title_of(s), "running": link.is_running, "native": list(link.native_size)} for s, link in call.host.phones().items()]}


@command("phone.devices", "read", "Every phone the program sees (cable or Wi-Fi), whether it is ready and whether it is mirrored.")
def phone_devices(call, a):
    shown = call.host.phones()
    return {"devices": [{"serial": d.serial, "name": d.title, "state": d.state, "ready": d.online and not d.unsupported, "transport": d.transport, "mirroring": d.serial in shown}
                        for d in call.host.devices()]}


@command("phone.open", "ui", "Start mirroring a phone (a serial of phone.devices); then ask phone.state until it shows a picture size.", {"serial": "string"})
def phone_open(call, a):
    serial = str(a["serial"])
    device = next((d for d in call.host.devices() if d.serial == serial), None)
    if device is None:
        raise KeyError("no_such_phone")
    if not device.online or device.unsupported:
        raise PermissionError("not_ready")
    guards.deferred(lambda: call.host.open_device(device))
    return {"dispatched": True}


@command("phone.close", "ui", "Stop mirroring a phone.", {"serial": "string"})
def phone_close(call, a):
    serial = str(a["serial"])
    _link(call, serial)
    _check_input(call, serial)
    guards.deferred(lambda: call.host.close_device(serial))
    return {"dispatched": True}


@command("phone.state", "read", "State of one phone.", {"serial": "string"})
def phone_state(call, a):
    link = _link(call, a["serial"])
    return {"running": link.is_running, "native": list(link.native_size), "rotation": link.rotation, "human_paused_s": round(guards.phone_paused(a["serial"]), 2)}


@command("phone.view", "phone_view", "A fast picture of the phone's live picture as it is shown now (scaled; costs the phone nothing), for your own inspection (it is not kept).", {"serial": "string", "max_side": "integer?", "format": "string?"}, gui=False)
def phone_view(call, a):
    serial = a["serial"]
    expected = pictures.session(call, serial)
    link = expected[0]
    side = int(a.get("max_side", 960) or 960)

    def shown():
        pictures.session(call, serial, expected)
        surface = call.host.phone_surface(serial)
        if surface is None or not surface.isVisible() or not link.video_metrics()["live"]:
            return None
        image = surface.thumbnail(side, cached=False)
        return image if link.video_metrics()["live"] else None

    img = call.s.bridge.call(shown, 5)
    if img is None or img.isNull():
        pictures.session(call, serial, expected)
        png = link.screenshot()
        img = pictures.scaled(QImage.fromData(png), side) if png else None
    pictures.session(call, serial, expected)
    if img is None or img.isNull():
        raise KeyError("no_picture_yet")
    return pictures.save(call, img, "phone", str(a.get("format", "jpg")), 80)


@command("phone.screenshot", "phone_view", "The phone's screen at full size (slow: a second or more), for your own inspection (it is not kept). When the person asks for a screenshot, use phone.region.", {"serial": "string"}, gui=False)
def phone_screenshot(call, a):
    expected = pictures.session(call, a["serial"])
    png = expected[0].screenshot()
    image = QImage.fromData(png) if png else QImage()
    pictures.session(call, a["serial"], expected)
    if image.isNull():
        raise KeyError("no_picture")
    return pictures.save(call, image, "phone_full", "png", 100)


def _check_input(call, serial: str) -> None:
    left = guards.phone_paused(serial)
    if left:
        raise PermissionError(f"{wire.PAUSED}:{left:.1f}")


def _gesture(call, serial: str, pts: list, total_ms: int) -> threading.Event:
    """Finger down at the first point, moves, up at the last (on the main thread, timed by the event loop). The stop switch lifts it."""
    link = call.host.phones()[serial]
    w, h = _frame(link)
    pix = [(int(min(max(x, 0.0), 1.0) * (w - 1)), int(min(max(y, 0.0), 1.0) * (h - 1))) for x, y in pts]
    done = threading.Event()
    epoch = call.s.stopped_epoch
    state = {"i": 0}
    steps = max(1, len(pix) - 1)

    def send(action, p):
        link.send_touch(action, p[0], p[1], w, h)

    def step():
        if call.s.stopped_epoch != epoch or guards.phone_paused(serial):           # the stop switch or a person: let go and end
            if call.s.pressed.get(serial):
                send(1, pix[min(state["i"], len(pix) - 1)])
                call.s.pressed[serial] = False
            done.set()
            return
        i = state["i"]
        with guards.Mark():
            if i == 0:
                call.s.pressed[serial] = True
                send(0, pix[0])
            elif i < len(pix) - 1:
                send(2, pix[i])
            else:
                send(1, pix[-1])
                call.s.pressed[serial] = False
                done.set()
                return
        state["i"] += 1
        QTimer.singleShot(max(5, total_ms // steps), step)
    step()
    return done


def _run(call, serial, pts, ms, label):
    _check_input(call, serial)
    done = call.s.bridge.call(lambda: _gesture(call, serial, pts, ms), 5)
    return {label: True, "completed": done.wait(ms / 1000 + 3)}


@command("phone.tap", "phone_input", "Tap the phone's screen at a normalized position.", {"serial": "string", "x": "number", "y": "number"}, gui=False)
def tap(call, a):
    _link(call, a["serial"])
    return _run(call, a["serial"], [(a["x"], a["y"])] * 2, 60, "tap")


@command("phone.swipe", "phone_input", "Swipe between two normalized positions.", {"serial": "string", "x1": "number", "y1": "number", "x2": "number", "y2": "number", "ms": "integer?"}, gui=False)
def swipe(call, a):
    _link(call, a["serial"])
    n = 8
    pts = [(a["x1"] + (a["x2"] - a["x1"]) * i / n, a["y1"] + (a["y2"] - a["y1"]) * i / n) for i in range(n + 1)]
    return _run(call, a["serial"], pts, int(a.get("ms", 300)), "swipe")


@command("phone.hold", "phone_input", "Press and hold a normalized position (the stop switch lifts the finger).", {"serial": "string", "x": "number", "y": "number", "ms": "integer?"}, gui=False)
def hold(call, a):
    _link(call, a["serial"])
    ms = min(int(a.get("ms", 800)), 10000)
    return _run(call, a["serial"], [(a["x"], a["y"])] * 40, ms, "hold")


@command("phone.key", "phone_input", "Press a phone key by name (HOME, BACK, APP_SWITCH, POWER, VOLUME_UP, ENTER, ...) or by Android key code.", {"serial": "string", "key": "string"})
def phone_key(call, a):
    link = _link(call, a["serial"])
    raw = str(a["key"]).upper()
    code = KEYS.get(raw)
    if code is None and raw.isdigit() and 0 < int(raw) < 400:
        code = int(raw)
    if code is None:
        raise PermissionError(wire.REFUSED)
    _check_input(call, a["serial"])
    with guards.Mark():
        link.tap_key(code)
    return {"key": raw}


@command("phone.scroll", "phone_input", "Scroll the phone's screen like a mouse wheel at a normalized position (negative vertical: down).", {"serial": "string", "x": "number", "y": "number", "vertical": "number", "horizontal": "number?"})
def phone_scroll(call, a):
    link = _link(call, a["serial"])
    w, h = _frame(link)
    _check_input(call, a["serial"])
    with guards.Mark():
        link.send_scroll(int(float(a["x"]) * (w - 1)), int(float(a["y"]) * (h - 1)), w, h, float(a.get("horizontal", 0) or 0), float(a["vertical"]))
    return {"scrolled": True}


@command("phone.region", "ui", "Take a screenshot of the whole screen or of a part of it (x, y, w, h as 0..1 of the picture), the same as the person's own screenshot: it is copied "
         "saved where the person set it up (the answer holds the file). The person's clipboard is left alone unless copy is true (set it only when they asked for it).", {"serial": "string", "x": "number?", "y": "number?", "w": "number?", "h": "number?", "copy": "boolean?"}, gui=False)
def phone_region(call, a):
    serial = a["serial"]
    expected = pictures.session(call, serial)
    area = None
    if all(a.get(k) is not None for k in ("x", "y", "w", "h")):
        x, y, w, h = (float(a[k]) for k in ("x", "y", "w", "h"))
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1):
            raise PermissionError(wire.REFUSED)
        area = (x, y, min(w, 1 - x), min(h, 1 - y))
    def begin():
        pictures.session(call, serial, expected)
        before = call.host.capture_last(serial)[0]
        call.host.capture_area(serial, area, bool(a.get("copy")))
        return before

    before = call.s.bridge.call(begin, 10)
    import time
    end = time.time() + 12
    while time.time() < end:
        n, path = call.host.capture_last(serial)
        pictures.session(call, serial, expected)
        if n > before:
            return {"path": path, "area": area, "saved": bool(path)}
        time.sleep(0.1)
    raise TimeoutError("timeout")


@command("phone.text", "phone_input", f"Type text into the phone (at most {MAX_TEXT} characters).", {"serial": "string", "text": "string"})
def phone_text(call, a):
    link = _link(call, a["serial"])
    text = str(a["text"])
    if len(text) > MAX_TEXT:
        raise PermissionError(wire.REFUSED)
    _check_input(call, a["serial"])
    with guards.Mark():
        link.send_text(text)
    return {"typed": len(text)}


@command("phone.clipboard", "phone_view", "Read the text on the phone's clipboard. Only with copy_to_pc true is it also put on the person's own clipboard (when they asked).", {"serial": "string", "copy_to_pc": "boolean?"}, gui=False)
def phone_clipboard(call, a):
    text = _link(call, a["serial"]).clipboard_text()
    if text is None:
        raise KeyError("no_answer_from_phone")
    copied = False
    if a.get("copy_to_pc") and text:
        call.s.bridge.call(lambda: QGuiApplication.clipboard().setText(text), 5)
        copied = True
    return {"text": text, "copied_to_pc": copied}


@command("phone.set_clipboard", "phone_input", "Put text on the phone's clipboard: give text, or from_pc true to send the person's clipboard text (when they asked).", {"serial": "string", "text": "string?", "from_pc": "boolean?"}, gui=False)
def phone_set_clipboard(call, a):
    link = _link(call, a["serial"])
    text = call.s.bridge.call(lambda: QGuiApplication.clipboard().text(), 5) if a.get("from_pc") else str(a.get("text") or "")
    if not text or len(text.encode("utf-8")) > 256 * 1024:
        raise PermissionError(wire.REFUSED)
    _check_input(call, a["serial"])
    if not link.set_clipboard_text(text):
        raise KeyError("no_answer_from_phone")
    return {"set": len(text)}


def lift_all(shared, host) -> None:
    """Every finger an agent still holds down is lifted (the stop switch)."""
    for serial, on in list(shared.pressed.items()):
        if on:
            link = host.phones().get(serial)
            if link is not None:
                link.send_touch(1, 0, 0, 1, 1)
            shared.pressed[serial] = False

