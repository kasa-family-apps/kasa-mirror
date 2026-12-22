# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The controls of the phone's screen as words, for an agent (buttons, texts, fields and where they are), asked from the phone only on demand.

Android's own protection is respected: while a window on the screen forbids capture (FLAG_SECURE: banking, password and similar screens, shown black in the picture too) the controls
are not read either, and the text of password fields is never sent. When the tree is not to be had, the picture and the coordinate commands work as before."""
from __future__ import annotations

import json
import re

from ...host import agent_wire as wire
from .registry import command

SECURE = 0x2000                       # WindowManager.LayoutParams.FLAG_SECURE


def secure_window(dump: str) -> bool:
    """True when `dumpsys window windows` shows a window on the screen that forbids capture. Flags come as a hex number or as words, by Android version."""
    for block in re.split(r"^  Window #\d+ ", dump, flags=re.M)[1:]:
        if "isOnScreen=true" not in block:
            continue
        attrs = block.split("mAttrs=", 1)[-1].split("}", 3)
        head = "}".join(attrs[:3])
        number = re.search(r"\bfl=#?([0-9a-fA-F]+)\b", head)
        if number and int(number.group(1), 16) & SECURE:
            return True
        words = re.search(r"\bfl=((?:[A-Z_]+[ \n]+)*[A-Z_]+)", head)
        if words and "SECURE" in words.group(1).split():
            return True
    return False


def screen_size(answer: str, picture: "tuple[int, int]") -> "tuple[int, int] | None":
    """The size of the phone's screen in its own pixels, the way it is held now, from `wm size` (a size the person chose counts before the panel's own). The controls are given in
    these pixels; the picture may be smaller (picture quality), so its size only says which way the phone is held."""
    found = {kind: (int(w), int(h)) for kind, w, h in re.findall(r"(Physical|Override) size: (\d+)x(\d+)", answer)}
    size = found.get("Override") or found.get("Physical")
    if not size or not all(size):
        return None
    return (max(size), min(size)) if picture[0] > picture[1] else (min(size), max(size))


def elements(text: str, width: int, height: int) -> list[dict]:
    """The phone's list with each control's middle as 0..1 of the screen (what phone.tap takes)."""
    out = []
    for node in json.loads(text):
        left, top, right, bottom = node.pop("bounds")
        node["x"] = round(min(max((left + right) / 2 / width, 0.0), 1.0), 4)
        node["y"] = round(min(max((top + bottom) / 2 / height, 0.0), 1.0), 4)
        node["w"] = round((right - left) / width, 4)
        node["h"] = round((bottom - top) / height, 4)
        out.append(node)
    return out


@command("phone.tree", "phone_view", "The controls of the phone's screen as words (kind, text, description, state, and x/y for phone.tap). Not available on screens that forbid capture; then look with phone.view.",
         {"serial": "string", "offset": "integer?"}, gui=False)
def phone_tree(call, a):
    link = call.phone(str(a["serial"]))
    picture = link.native_size
    if not all(picture):
        raise KeyError("no_picture_yet")
    try:
        size = screen_size(link.shell_result(["wm", "size"], timeout=10), picture)
        dump = link.shell_result(["dumpsys", "window", "windows"], timeout=10)
    except Exception:                                                       # noqa: BLE001
        size, dump = None, ""
    if size is None or "Window #" not in dump:
        raise KeyError("tree_unavailable")                                  # it cannot be told whether the screen is protected (or how big it is): not read
    if secure_window(dump):
        raise PermissionError("protected_screen")
    text = link.screen_tree()
    if text is None:
        raise KeyError("tree_unavailable")
    found = elements(text, *size)
    start = max(0, int(a.get("offset", 0) or 0))
    out = {"elements": found[start:start + 100], "total": len(found)}
    if start + 100 < len(found):
        out["next_offset"] = start + 100
    return out
