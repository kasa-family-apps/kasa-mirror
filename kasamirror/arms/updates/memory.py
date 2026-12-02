# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What the program remembers about update checks, in its own settings file: the user's switch (on by default), the schedule (daily or weekly, at a time of day and, weekly,
on a day), when it last asked and what came of it, and which version it already told the user about (never told twice on its own).

The schedule: an automatic check is due when the latest scheduled moment has passed and no check has been attempted or succeeded since. Missed moments are caught up with
one check at the next start. A failure is reported as a failure and the next automatic check waits until the next scheduled moment. A manual check can be requested at any time."""
from __future__ import annotations

import time
from datetime import datetime, timedelta

from PySide6.QtCore import QSettings

from ...host import userdata

DAILY, WEEKLY = "daily", "weekly"
DEFAULT_TIME = "12:00"


def _s() -> QSettings:
    return QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)


def _put(**values) -> None:
    s = _s()
    for key, value in values.items():
        s.setValue(f"updates/{key}", value)
    s.sync()


def _float(key: str) -> float:
    try:
        return float(_s().value(f"updates/{key}", 0))
    except (TypeError, ValueError):
        return 0.0


def auto_enabled() -> bool:
    return str(_s().value("updates/auto", "true")).lower() != "false"


def set_auto(on: bool) -> None:
    _put(auto="true" if on else "false")


def _time_of(text: str) -> tuple[int, int] | None:
    try:
        hour, minute = (int(x) for x in str(text).split(":"))
    except ValueError:
        return None
    return (hour, minute) if 0 <= hour < 24 and 0 <= minute < 60 else None


def schedule() -> tuple[str, int, str]:
    """(DAILY or WEEKLY, weekday 0 = Monday ... 6 = Sunday, "HH:MM"). The weekday matters only for WEEKLY."""
    s = _s()
    frequency = WEEKLY if str(s.value("updates/frequency", DAILY)) == WEEKLY else DAILY
    try:
        weekday = int(s.value("updates/weekday", 0))
    except (TypeError, ValueError):
        weekday = 0
    text = str(s.value("updates/time", DEFAULT_TIME))
    return frequency, weekday if 0 <= weekday <= 6 else 0, text if _time_of(text) else DEFAULT_TIME


def set_schedule(frequency: str, weekday: int, text: str) -> None:
    """Values that make no sense are not taken."""
    if frequency in (DAILY, WEEKLY) and 0 <= int(weekday) <= 6 and _time_of(text):
        _put(frequency=frequency, weekday=int(weekday), time=text)


def latest_slot(now: float, frequency: str, weekday: int, text: str) -> float:
    """The most recent scheduled moment that is not after `now` (local time of the computer)."""
    hour, minute = _time_of(text) or _time_of(DEFAULT_TIME)
    current = datetime.fromtimestamp(now)
    slot = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if frequency == WEEKLY:
        slot -= timedelta(days=(current.weekday() - weekday) % 7)
        if slot > current:
            slot -= timedelta(days=7)
    elif slot > current:
        slot -= timedelta(days=1)
    return slot.timestamp()


def due(now: float | None = None) -> bool:
    now = time.time() if now is None else now
    slot = latest_slot(now, *schedule())
    success = _float("last_success")
    if success >= slot and success <= now + 60:                       # (a time in the future, from a wrong clock, does not count)
        return False
    attempt = _float("last_attempt")
    return not slot <= attempt <= now


def mark_attempt(now: float | None = None) -> None:
    """Remember the request before starting it, including when the application is closed mid-check."""
    _put(last_attempt=str(time.time() if now is None else now))


def mark_checked(status: str, version: str = "", now: float | None = None) -> None:
    """`status`: "current", "update" (with the version) or "failed"."""
    now = time.time() if now is None else now
    values = {"last_check": str(now), "last_result": status, "last_version": version}
    if status in ("current", "update"):
        values["last_success"] = str(now)
    _put(**values)


def last_result() -> tuple[float, str, str]:
    """(when, "current" | "update" | "failed" | "" for never or not known, the version found)."""
    s = _s()
    status = str(s.value("updates/last_result", ""))
    return (_float("last_check"), status, str(s.value("updates/last_version", ""))) if status in ("current", "update", "failed") else (0.0, "", "")


def already_told(version: str) -> bool:
    return str(_s().value("updates/told", "")) == version


def mark_told(version: str) -> None:
    _put(told=version)
