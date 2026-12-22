# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The resolution the user picks for one phone: Full (default), High, Medium, Low, or Otomatik (autoquality.py: it follows the picture size). A lower level asks the phone's server to send a smaller
picture (its longest side is limited), which older and weaker phones can encode much faster. A phone either has a choice of its own, which it keeps, or follows
the general setting, also while it is connected. Only the phone whose size changes restarts its capture; its connection stays."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Signal

from ...host import device_prefs, userdata
from ...ports import Action, PhoneLinkPort
from . import autoquality

LEVELS = {"full": 0, "high": 1920, "medium": 1280, "low": 960}      # name -> longest side in pixels (0 = the phone's own size)
DEFAULT = "full"                                                       # what a phone that nobody chose for gets in an installation that already had settings
AUTO = "auto"                                                          # not a fixed size: autoquality.py follows the picture
PREF = "resolution"
FOLLOW = "general"                                                     # the menu entry "use the general setting" (kept as no choice at all)


class _Changes(QObject):
    chosen = Signal(str)                       # this phone's own choice changed (its serial)


class _Check(QObject):
    on = Signal(bool)                          # puts the check mark on one menu entry from outside


changes = _Changes()
_open: dict[str, dict] = {}                    # serial -> the connected phone: its link, watcher, applied level and menu marks
_marking = False                               # a check mark is being set from here: it is not a choice of the user


def default_level() -> str:
    """What a phone nobody chose for gets. A NEW installation (no settings file yet) starts with Otomatik; an installation that already had settings keeps
    Full for every phone that has no saved choice, so nobody's habits change by an update. Decided once, then written down."""
    s = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
    value = str(s.value("resolution/default", ""))
    if value in LEVELS or value == AUTO:
        return value
    path = userdata.settings_file()
    value = DEFAULT if (path.exists() and path.stat().st_size > 0) else AUTO
    s.setValue("resolution/default", value)
    s.sync()
    return value


def set_default_level(value: str) -> None:
    """The Settings window: what a phone nobody chose for gets from now on (phones that have their own choice keep it)."""
    if value in LEVELS or value == AUTO:
        s = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
        s.setValue("resolution/default", value)
        s.sync()
        for serial in list(_open):
            if not own_choice(serial):
                _apply(serial)                        # a connected phone that follows the general setting changes at once


def choices() -> tuple:
    """(level, translation key of its name) the Settings window offers as what a phone nobody chose for starts with."""
    return ((AUTO, "quality.auto"), ("full", "quality.full"), ("high", "quality.high"), ("medium", "quality.medium"), ("low", "quality.low"))


def own_choice(serial: str) -> str:
    """What the user chose for this phone, or "" when it follows the general setting."""
    value = device_prefs.get(serial, PREF, "")
    return value if value in LEVELS or value == AUTO else ""


def saved_level(serial: str) -> str:
    """The level this phone is shown with: its own choice, else the general setting."""
    return own_choice(serial) or default_level()


def set_choice(serial: str, value: str) -> None:
    """This phone's own choice ("" = follow the general setting): kept, applied if the phone is connected, and shown by its menu."""
    global _marking
    if value and value not in LEVELS and value != AUTO:
        return
    device_prefs.put(serial, PREF, value)
    phone = _open.get(serial)
    if phone is not None:
        _apply(serial)
        _marking = True
        try:
            phone["marks"][value or FOLLOW].on.emit(True)
        finally:
            _marking = False
    changes.chosen.emit(serial)


def _apply(serial: str) -> None:
    """Give a connected phone the level that holds for it now, when that is another one than it has."""
    phone = _open[serial]
    level = saved_level(serial)
    if level == phone["level"]:
        return
    phone["level"] = level
    link, auto = phone["link"], phone["auto"]
    if level == AUTO:
        if auto is not None:
            auto.activate(first_guess(serial))
        return
    if auto is not None:
        auto.deactivate()
    link.set_max_size(LEVELS[level])                 # only this phone's capture restarts


def first_guess(serial: str) -> int:
    """Otomatik, before any picture exists: the useful size for the picture the last time (the window size remembered for this phone), held back by the
    highest level the computer carried last time; else the phone's own size."""
    guess = len(autoquality.STEPS) - 1
    for key in ("view_portrait", "view_landscape"):
        try:
            w, h = (int(v) for v in device_prefs.get(serial, key).split(","))
        except ValueError:
            continue
        guess = autoquality.level_for(max(w, h), 0, autoquality.USEFUL_OVERSAMPLE)
        break
    cap = device_prefs.get(serial, autoquality.PREF_CAP, "")
    if cap.isdigit() and 0 <= int(cap) < len(autoquality.STEPS):
        guess = min(guess, int(cap))
    return autoquality.STEPS[guess]


def apply_saved(link: PhoneLinkPort) -> str:
    """Before the connection starts: use what this phone remembered. Returns the level name."""
    level = saved_level(link.serial)
    link.set_max_size(first_guess(link.serial) if level == AUTO else LEVELS[level])
    return level


def actions(link: PhoneLinkPort, auto: "autoquality.AutoQuality | None" = None) -> list[Action]:
    """Radio-style menu entries (View menu): the general setting, the four fixed sizes and Otomatik; what this phone has is checked."""
    serial = link.serial
    own = own_choice(serial)
    marks = {name: _Check() for name in (FOLLOW, *LEVELS, AUTO)}
    phone = _open[serial] = {"link": link, "auto": auto, "level": saved_level(serial), "marks": marks}
    stopped = getattr(link, "stopped", None)
    if stopped is not None:
        stopped.connect(lambda _reason, s=serial, p=phone: _open.pop(s, None) if _open.get(s) is p else None)

    def chose(name: str):
        def on(checked: bool):
            if checked and not _marking:                 # (the entry that lost its mark, or a mark set from here: nothing to do)
                set_choice(serial, "" if name == FOLLOW else name)
        return on

    out = []
    for n, name in enumerate((FOLLOW, *LEVELS, AUTO)):
        tip = "quality.general_tip" if name == FOLLOW else "quality.auto_tip" if name == AUTO else "quality.tip"
        out.append(Action(f"quality.{name}", tip, where="menu", order=39 + n, group="view", checkable=True, checked=name == (own or FOLLOW),
                          on_toggle=chose(name), checked_signal=marks[name].on, separator_before=n == 0, exclusive_group="quality"))
    return out
