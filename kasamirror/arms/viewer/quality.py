# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The resolution the user picks for one phone: Full (default), High, Medium, Low, or Otomatik (autoquality.py: it follows the picture size). A lower level asks the phone's server to send a smaller
picture (its longest side is limited), which older and weaker phones can encode much faster. Each phone remembers its own choice;
only that phone's connection restarts when it changes."""
from __future__ import annotations

from PySide6.QtCore import QSettings

from ...host import device_prefs, userdata
from ...ports import Action, PhoneLinkPort
from . import autoquality

LEVELS = {"full": 0, "high": 1920, "medium": 1280, "low": 960}      # name -> longest side in pixels (0 = the phone's own size)
DEFAULT = "full"                                                       # what a phone that nobody chose for gets in an installation that already had settings
AUTO = "auto"                                                          # not a fixed size: autoquality.py follows the picture
PREF = "resolution"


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


def choices() -> tuple:
    """(level, translation key of its name) the Settings window offers as what a phone nobody chose for starts with."""
    return ((AUTO, "quality.auto"), ("full", "quality.full"), ("high", "quality.high"), ("medium", "quality.medium"), ("low", "quality.low"))


def saved_level(serial: str) -> str:
    value = device_prefs.get(serial, PREF, "")
    return value if value in LEVELS or value == AUTO else default_level()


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
    """Five radio-style menu entries (View menu): the four fixed sizes and Otomatik; the one this phone remembered is checked."""
    current = saved_level(link.serial)

    def chose(level: str):
        def on(checked: bool):
            if not checked:
                return                                   # the entry that lost its check mark: nothing to do
            device_prefs.put(link.serial, PREF, level)
            if level == AUTO:
                if auto is not None:
                    auto.activate(first_guess(link.serial))
                return
            if auto is not None:
                auto.deactivate()
            link.set_max_size(LEVELS[level])             # only this phone's connection restarts
        return on

    out = []
    for n, level in enumerate((*LEVELS, AUTO)):
        out.append(Action(f"quality.{level}", "quality.auto_tip" if level == AUTO else "quality.tip", where="menu", order=40 + n, group="view",
                          checkable=True, checked=level == current, on_toggle=chose(level),
                          separator_before=n == 0, exclusive_group="quality"))
    return out
