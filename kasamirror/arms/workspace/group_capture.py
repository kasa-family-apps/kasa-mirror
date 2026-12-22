# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The screenshot and the video of all phones, as the menus and KASA Control Center ask for them. The capture and recorder arms do the work; the brain hands the ways in
here (provide), so the workspace imports neither."""
from __future__ import annotations

_hooks: dict = {}                     # "shot": f(), "record": f() (start or stop), "recording": f() -> bool, "count": f() -> int


def provide(**hooks) -> None:
    _hooks.update(hooks)


def available() -> bool:
    return bool(_hooks)


def shot() -> None:
    if available():
        _hooks["shot"]()


def record() -> None:
    if available():
        _hooks["record"]()


def recording() -> bool:
    return bool(available() and _hooks["recording"]())


def count() -> int:
    return _hooks["count"]() if available() else 0
