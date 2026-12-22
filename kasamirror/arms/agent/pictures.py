# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Pictures an agent takes to LOOK at the program or a phone: one of the program's windows (taken inside the program, so a window behind others or minimized is still complete)
or a phone's screen. They are for inspection only and are not kept:

  * an agent with a lasting connection (the MCP server) gets the picture in the answer itself, straight from memory: no file is written;
  * a single console command can only be handed a file. It goes to the program's own picture folder, never lasts longer than KEEP_SECONDS, goes as soon as the agent that took it
    says it has finished (another agent's pictures stay), and whatever a program that was stopped unexpectedly left is removed at the next start.

What the person asked for is something else and is never touched here: screenshots, region screenshots (phone.region) and recordings are saved by the capture arm where the person
set it, and stay until the person asks for them to be removed. Only files in this one folder that carry the names made here are ever deleted."""
from __future__ import annotations

import base64
import re
import threading
import time
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

from ...host import userdata
from .registry import command

KEEP_SECONDS = 300
SWEEP_SECONDS = 10                                  # how often old files are looked for; one is removed this much BEFORE its time is up
INLINE_LIMIT = 1_500_000                            # bytes of a picture sent in an answer; a bigger one is sent as a JPEG (and smaller, if it still is too big)
OWN_NAME = re.compile(r"(phone|phone_full|w\d+)_\d{10,}\.(jpg|png)")
MIME = {"JPEG": "image/jpeg", "PNG": "image/png"}

_owners: dict[str, object] = {}                     # file name -> the agent that took it
_lock = threading.Lock()


def out_dir() -> Path:
    base = userdata.data_dir() / "agent-pictures"          # (a Store copy: its own data folder, where the path given to the agent is the real one; Windows quietly moves what it writes anywhere else in AppData)
    base.mkdir(parents=True, exist_ok=True)
    return base


def _remove(which) -> None:
    """Delete the inspection files `which(path)` says yes to; a file that cannot be deleted now is tried again by a later sweep."""
    for f in out_dir().glob("*"):
        try:
            if OWN_NAME.fullmatch(f.name) and f.is_file() and which(f):
                f.unlink()
                with _lock:
                    _owners.pop(f.name, None)
        except OSError:
            pass


def clean() -> None:
    """All of them: the program starts (what an earlier run left) or ends."""
    _remove(lambda f: True)


def forget(owner) -> None:
    """This agent has finished: its pictures go, nobody else's."""
    with _lock:
        mine = {name for name, who in _owners.items() if who == owner}
    if mine:
        _remove(lambda f: f.name in mine)


def expire() -> None:
    now = time.time()
    _remove(lambda f: now - f.stat().st_mtime >= KEEP_SECONDS - SWEEP_SECONDS)


def _encode(img: QImage, fmt: str, quality: int) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, fmt, quality if fmt == "JPEG" else -1)
    return bytes(buf.data())


def save(call, img: QImage, name: str, fmt: str, quality: int) -> dict:
    """Hand a picture to the agent of `call`: in the answer when it can take it there, else as a short-lived file."""
    fmt = "JPEG" if fmt.lower() in ("jpg", "jpeg") else "PNG"
    data = _encode(img, fmt, quality)
    out = {}
    if call.inline:
        if len(data) > INLINE_LIMIT:
            fmt = "JPEG"
            data = _encode(img, fmt, 90)
            while len(data) > INLINE_LIMIT and min(img.width(), img.height()) > 200:
                img = scaled(img, int(max(img.width(), img.height()) * 0.75))
                data = _encode(img, fmt, 90)
        out["image"] = {"data": base64.b64encode(data).decode("ascii"), "mime": MIME[fmt]}
    else:
        path = out_dir() / f"{name}_{time.time_ns() // 1000}.{'jpg' if fmt == 'JPEG' else 'png'}"
        with _lock:
            _owners[path.name] = call.who
        path.write_bytes(data)
        out["path"] = str(path)
    out.update(bytes=len(data), width=img.width(), height=img.height(), format=fmt.lower())
    return out


def scaled(img: QImage, max_side: int) -> QImage:
    if max_side and max(img.width(), img.height()) > max_side:
        return img.scaled(max_side, max_side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return img


def session(call, serial, expected=None, *, preview=False):
    """Recheck the link as well as the stream: a resolution change reuses the link."""
    link = call.phone(serial)
    token = link.video_session
    if token is None or not link.is_running or (expected and (expected[0] is not link or expected[1] is not token)):
        raise KeyError("no_picture_yet")
    if preview and not link.video_metrics()["live"]:
        raise KeyError("no_picture_yet")
    return link, token


@command("window.picture", "read", "A picture of one window, for your own inspection (it is not kept).",
         {"window": "string", "max_side": "integer?", "format": "string?"})
def window_picture(call, a):
    w = call.window(a["window"])
    call.touch(w)
    visible = {}
    for serial in call.host.phones():
        surface = call.host.phone_surface(serial)
        if surface is not None and surface.window() is w and surface.isVisible():
            visible[serial] = session(call, serial, preview=True)
    img = scaled(w.grab().toImage(), int(a.get("max_side", 0) or 0))
    for serial, expected in visible.items():
        session(call, serial, expected, preview=True)
    out = save(call, img, a["window"], str(a.get("format", "png")), 85)
    out["minimized"] = w.isMinimized()
    return out
