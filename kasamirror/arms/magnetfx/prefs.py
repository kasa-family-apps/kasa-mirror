# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the user chose for the magnetic-window effects (MANYETIK-EFEKT-01), remembered in settings.ini: the picture and the sound are each on or off (both on by default), each has
its own style, the sound has a volume and the effects have an intensity. Read once and kept; `put` is the only writer."""
from __future__ import annotations

from PySide6.QtCore import QSettings

from ...host import userdata

DEFAULTS = {"visual": True, "visual_kind": 0, "sound": True, "sound_kind": 0, "volume": 50, "intensity": 100}
CHOICES = {"visual_kind": (0, 1, 2), "sound_kind": (0, 1, 2)}                       # a list of values
RANGES = {"volume": (0, 100), "intensity": (50, 150)}                                # whole percent, one step at a time
_kept: dict = {}
_dirty: set = set()
_timer = None


def _file() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def _valid(name: str, value) -> bool:
    if name in CHOICES:
        return value in CHOICES[name]
    if name in RANGES:
        return RANGES[name][0] <= value <= RANGES[name][1]
    return True


def get(name: str):
    if name not in _kept:
        raw = _file().value("magnetfx/" + name, None)
        default = DEFAULTS[name]
        value = default
        if raw is not None:
            if isinstance(default, bool):
                value = str(raw).lower() != "false"
            else:
                try:
                    value = int(raw)
                except (TypeError, ValueError):
                    value = default
                if not _valid(name, value):
                    value = default
        _kept[name] = value
    return _kept[name]


def put(name: str, value) -> bool:
    """True when the value changed. The new value is in force at once; it is written to settings.ini a moment later (a slider being dragged changes it many times a second)."""
    value = bool(value) if isinstance(DEFAULTS[name], bool) else int(value)
    if not _valid(name, value):
        return False
    if get(name) == value:
        return False
    _kept[name] = value
    _dirty.add(name)
    _schedule()
    return True


def _schedule() -> None:
    global _timer
    from PySide6.QtCore import QTimer
    if _timer is None:
        _timer = QTimer()
        _timer.setSingleShot(True)
        _timer.setInterval(400)
        _timer.timeout.connect(flush)
    _timer.start()


def flush() -> None:
    """Write what changed (also at shutdown)."""
    if not _dirty:
        return
    s = _file()
    for name in sorted(_dirty):
        value = _kept[name]
        s.setValue("magnetfx/" + name, "true" if value is True else "false" if value is False else value)
    s.sync()
    _dirty.clear()


def reset() -> None:
    for name, default in DEFAULTS.items():
        put(name, default)
    flush()


def forget() -> None:
    """(tests) write what is waiting, then drop what was read, so the next read comes from the file again."""
    flush()
    _kept.clear()
