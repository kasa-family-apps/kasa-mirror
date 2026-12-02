# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Rotate the phone and restore only setting values still owned by this session.

Two ways to the phone's two settings, with the same rules of ownership. While the phone is mirrored, the program's own helper on the phone reads and writes them over the
open connection (milliseconds; a write happens only if the row is still the one that was read). Otherwise, or when that way does not answer, one `adb shell` command does it."""
from __future__ import annotations

import re
import threading
from typing import NamedTuple

from PySide6.QtCore import QObject, Signal

from ...host import adb, device_prefs
from ...ports import Action, PhoneLinkPort

PENDING = "rotation_restore"
KEYS = ("accelerometer_rotation", "user_rotation")
VALID = ({"0", "1", "null"}, {"0", "1", "2", "3", "null"})
SHELL_TIMEOUT = 10                       # one reading of the settings table takes about 1.2 s on a phone; a script below holds up to two of them
ROWS = "KM_ROWS"                         # ends a complete reading of the two rows
NOW = "KM_NOW"                           # ends a complete report of the two values after giving back


class Row(NamedTuple):
    value: str
    revision: str


class Restore(NamedTuple):
    before: str
    applied: Row


# One reading of the whole settings table gives both rows with their revision numbers (`content` costs the phone about a second per start, so it is started once for
# both). Only the two lines asked for leave the phone. The marker is printed only when the table really was read: a failed reading never looks like "both rows absent".
_READ = ('rows() { t=$(content query --user 0 --uri content://settings/system --projection _id:name:value) && case "$t" in "Row: "*) '
         'echo "$t" | grep -E "^Row: [0-9]+ _id=[0-9]+, name=(accelerometer_rotation|user_rotation), value="; echo ' + ROWS + ';; esac; }; '
         'a=$(rows); echo "$a"')
_ROW_LINE = re.compile(r"Row: [0-9]+ _id=([0-9]+), name=(accelerometer_rotation|user_rotation), value=([0-9]+|NULL)")


def _snapshot(lines: list[str]) -> list[Row] | None:
    """Both rows of one complete reading (a row that does not exist is ("null", "")); None when a line is not one we understand."""
    rows = [Row("null", "")] * len(KEYS)
    for line in lines:
        found = _ROW_LINE.fullmatch(line)
        if not found:
            return None
        i = KEYS.index(found[2])
        if found[3].lower() not in VALID[i]:
            return None
        rows[i] = Row(found[3].lower(), found[1])
    return rows


def _sections(output: str, marker: str) -> list[list[str]]:
    """The complete parts of a reply: each ends with the marker; whatever follows the last marker is incomplete and dropped."""
    parts, part = [], []
    for line in output.splitlines():
        if line == marker:
            parts.append(part)
            part = []
        elif line:
            part.append(line)
    return parts


def _write(key: str, value: str) -> str:
    if value == "null":
        return f"settings --user 0 delete system {key} >/dev/null"
    return f"settings --user 0 put system {key} {value}"


def _get(key: str) -> str:
    return f'"$(settings --user 0 get system {key})"'


def _is_row(key: str, row: Row) -> str:
    """True on the phone when the reading just made shows exactly this row (same value and same revision number)."""
    if not row.revision:
        return f'! echo "$a" | grep -q " name={key}, "'
    value = "NULL" if row.value == "null" else row.value
    return f'echo "$a" | grep -q " _id={row.revision}, name={key}, value={value}$"'


def _turn_script(angle: str) -> str:
    """Read both rows and, in the same go, switch automatic rotation off and set the angle (a value already there is not written again), then read once more.
    Nothing is written unless the reading is complete and both values are ones we know; the angle is written only if automatic rotation really is off."""
    auto, user = KEYS
    known = []
    for key, values in zip(KEYS, VALID):
        allowed = "|".join("NULL" if v == "null" else v for v in sorted(values))
        known.append(f'{{ ! echo "$a" | grep -q " name={key}, " || echo "$a" | grep -Eq " name={key}, value=({allowed})$"; }}')
    off = f'{{ echo "$a" | grep -q " name={auto}, value=0$" || {{ {_write(auto, "0")} && [ {_get(auto)} = 0 ]; }}; }}'
    turn = f'{{ echo "$a" | grep -q " name={user}, value={angle}$" || {_write(user, angle)}; }}'
    return f'{_READ}; case "$a" in *{ROWS}) if {" && ".join(known)}; then {off} && {turn}; rows; fi;; esac'


def _give_back_script(pending: list[Restore | None]) -> str:
    """Put back, angle first, only rows that are still exactly as this program left them; then report both values. A failed angle leaves automatic rotation as it is."""
    auto, angle = pending
    steps = ["ok=1"]
    if angle:
        key = KEYS[1]
        steps.append(f'if {_is_row(key, angle.applied)}; then {{ {_write(key, angle.before)} && [ {_get(key)} = {angle.before} ]; }} || ok=; fi')
    if auto:
        # Writing the angle can make Android re-save the auto-rotate row (same value, new revision number). The row was ours in the reading above; right before
        # it is written its value alone is asked again.
        key = KEYS[0]
        steps.append(f'if [ "$ok" ] && {_is_row(key, auto.applied)} && [ {_get(key)} = {auto.applied.value} ]; then {_write(key, auto.before)}; fi')
    report = "; ".join(f"echo {_get(key)}" for key in KEYS)
    return f'{_READ}; case "$a" in *{ROWS}) {"; ".join(steps)}; {report}; echo {NOW};; esac'


def _decode(note: str) -> list[Restore | None]:
    pending = [None, None]
    parts = note.split(";")
    if len(parts) == len(KEYS):
        for i, (part, allowed) in enumerate(zip(parts, VALID)):
            before, value, revision = (part.split(",") + ["", "", ""])[:3]
            if before in allowed and value in allowed and revision.isascii() and revision.isdecimal():
                pending[i] = Restore(before, Row(value, revision))
    return pending


class ConnectedRotationLink:
    """Only the two settings are needed to recover a connected phone without opening a mirror."""

    def __init__(self, serial: str):
        self.serial = serial

    def shell_result(self, command: list[str], timeout: int) -> str:
        return adb.shell_output(command, self.serial, timeout)

    def rotation_rows(self):
        return None                                  # no mirroring connection: the adb command is the way

    def rotation_put(self, index: int, value: str, expected):
        return None


class PhoneRotation(QObject):
    can_restore = Signal(bool)                    # "Otomatik döndürmeyi geri aç" is usable only while there is something to give back

    def __init__(self, link: PhoneLinkPort | ConnectedRotationLink, lock=None):
        super().__init__()
        self._link = link
        self._lock = lock if lock is not None else threading.Lock()
        # Old single-bit notes have no original angle or revision to compare.
        self._pending = _decode(device_prefs.get(link.serial, PENDING, ""))
        self._closing = False
        self._recovering = any(self._pending)
        if self._recovering:
            self._background(self._recover)

    # ---- the three things the user can ask --------------------------------------------------------------------------

    def rotate(self, direction: int = 1):
        """Turn the phone's screen by 90 degrees: +1 counterclockwise (left), -1 clockwise (right)."""
        nxt = (self._link.rotation + direction) % 4
        self._background(lambda: self._turn_to(nxt))

    def auto(self):
        """The user asks for the phone's own auto-rotate back."""
        self._background(self._give_back)

    def close(self):
        """The phone's tab or the program is closing: give the setting back now (the connection to the phone is still open)."""
        self._closing = True
        with self._lock:
            self._give_back()

    # ---- work (never on the GUI thread: adb takes a moment) -------------------------------------------------------------

    def _background(self, fn):
        def run():
            with self._lock:
                if not self._closing:
                    fn()
        threading.Thread(target=run, daemon=True).start()

    def is_closed(self) -> bool:
        return self._closing

    def _auto_changed(self) -> bool:
        return self._pending[0] is not None

    def _record(self, pending: list[Restore | None]) -> bool:
        note = ";".join(",".join((change.before, *change.applied)) if change else "" for change in pending)
        if not device_prefs.put(self._link.serial, PENDING, note if any(pending) else ""):
            return False
        self._pending = pending
        self.can_restore.emit(self._auto_changed())
        return True

    @staticmethod
    def _resaved(change: Restore, before: Row | None, after: Row | None) -> bool:
        """Android 16 / One UI re-saves the auto-rotate row (same value, new id) as a reaction to OUR angle write (seen on a real S22 Ultra).
        It is ours only if the row was still ours right before that write and has the same value right after it."""
        return before == change.applied and after is not None and after.value == change.applied.value

    def _shell(self, command: str) -> str:
        return self._link.shell_result([command], timeout=SHELL_TIMEOUT)

    def _recover(self):
        if self._recovering:
            # A scan-triggered restore and a newly opened tab can share this lock.
            self._pending = _decode(device_prefs.get(self._link.serial, PENDING, ""))
            self._give_back()
            self._recovering = any(self._pending)

    @staticmethod
    def _known(rows) -> list[Row] | None:
        """Rows from the phone's helper, only if both are values this program understands."""
        if rows is None or len(rows) != len(KEYS) or any(value not in allowed for (value, _revision), allowed in zip(rows, VALID)):
            return None
        return [Row(*row) for row in rows]

    def _helper_rows(self) -> list[Row] | None:
        return self._known(self._link.rotation_rows())

    def _helper_put(self, index: int, value: str, expected: Row) -> list[Row] | None:
        """The rows after writing `value`, or None when it is not certain that exactly this write happened."""
        reply = self._link.rotation_put(index, value, tuple(expected))
        rows = self._known(reply[1]) if reply else None
        if rows is None or not reply[0] or rows[index].value != value or rows[index].revision == expected.revision:
            return None
        return rows

    def _keep(self, pending: list[Restore | None]):
        if pending != self._pending and not self._record(pending):
            self._pending = pending                             # keep confirmed ownership in this process for a normal close

    def _turn_to(self, nxt: int):
        self._recover()
        if self._recovering or self._closing:
            return
        if not self._record(self._pending.copy()):             # a phone is touched only while a note about it can be kept
            return
        rows = self._helper_rows()
        if rows is None or not self._turn_by_helper(rows, str(nxt)):
            self._turn_by_shell(nxt)

    def _turn_by_helper(self, before: list[Row], angle: str) -> bool:
        """False only when nothing was changed this way (the adb command may then try)."""
        pending = [change if change and before[i] == change.applied else None for i, change in enumerate(self._pending)]     # what someone else changed is theirs now
        rows, written = before, False
        for i, target in enumerate(("0", angle)):
            if rows[i].value == target:
                continue
            if self._closing:
                break
            after = self._helper_put(i, target, rows[i])
            if after is None:
                if not written:
                    return False
                break
            original = pending[i].before if pending[i] else rows[i].value
            pending[i] = Restore(original, after[i]) if original != target else None
            if i == 1 and pending[0] and self._resaved(pending[0], rows[0], after[0]):
                pending[0] = Restore(pending[0].before, after[0])
            rows, written = after, True
            self._keep(pending.copy())                         # noted write by write
        self._keep(pending)
        return True

    def _turn_by_shell(self, nxt: int):
        replies = _sections(self._shell(_turn_script(str(nxt))), ROWS)
        before = _snapshot(replies[0]) if replies else None
        if before is None:
            return
        pending = [change if change and before[i] == change.applied else None for i, change in enumerate(self._pending)]     # what someone else changed is theirs now
        after = _snapshot(replies[1]) if len(replies) > 1 else None
        if after is not None:
            for i, target in enumerate(("0", str(nxt))):
                if before[i].value == target:
                    continue
                applied = after[i]
                # Android gives a row a new revision number when its value changes: value and number together prove that this write is the one we see.
                if applied.value != target or not applied.revision or applied.revision == before[i].revision:
                    break
                original = pending[i].before if pending[i] else before[i].value
                pending[i] = Restore(original, applied) if original != target else None
                if i == 1 and pending[0] and self._resaved(pending[0], before[0], after[0]):
                    pending[0] = Restore(pending[0].before, after[0])
        self._keep(pending)

    def _give_back(self):
        if any(self._pending) and not self._give_back_by_helper() and any(self._pending):
            self._give_back_by_shell()

    def _give_back_by_helper(self) -> bool:
        """Put back, angle first, what is still ours. False when something is left that only the adb command can try (no answer, a failed write, a row to be removed)."""
        rows = self._helper_rows()
        if rows is None:
            return False
        pending = self._pending.copy()
        auto_before = None
        for i in reversed(range(len(KEYS))):
            change = pending[i]
            if change is None:
                continue
            if i == 0 and rows[0] != change.applied and self._resaved(change, auto_before, rows[0]):
                change = Restore(change.before, rows[0])
            if rows[i] == change.applied:
                if change.before == "null":                    # the helper writes values, it removes nothing
                    self._keep(pending)
                    return False
                if i == 1 and pending[0]:
                    auto_before = rows[0]
                after = self._helper_put(i, change.before, rows[i])
                if after is None:
                    self._keep(pending)
                    return False
                if i == 1 and pending[0] and self._resaved(pending[0], auto_before, after[0]):
                    pending[0] = Restore(pending[0].before, after[0])      # the re-saved row is still ours, also for a later try
                rows = after
            pending[i] = None
        self._keep(pending)
        return True

    def _give_back_by_shell(self):
        output = self._shell(_give_back_script(self._pending))
        replies = _sections(output, ROWS)
        before = _snapshot(replies[0]) if replies else None
        report = _sections(output.partition(ROWS + "\n")[2], NOW)
        if before is None or not report or len(report[0]) != len(KEYS):
            return
        now = report[0]
        pending = self._pending.copy()
        for i in reversed(range(len(KEYS))):
            change = pending[i]
            if change is None:
                continue
            if before[i] == change.applied and now[i] == change.applied.value:
                break                                           # still ours and not given back: kept for the next try (automatic rotation waits for the angle)
            pending[i] = None
        if pending != self._pending:
            self._record(pending)

    def actions(self) -> list[Action]:
        return [
            Action("rotate.left", "rotate.left_tip", lambda: self.rotate(+1),
                   where="both", order=10, shortcut="Alt+Left", icon="rotate-ccw", group="rotate", separator_before=True, balloon="tip.rot_left"),
            Action("rotate.right", "rotate.right_tip", lambda: self.rotate(-1),
                   where="both", order=11, shortcut="Alt+Right", icon="rotate-cw", group="rotate", balloon="tip.rot_right"),
            Action("rotate.auto", "rotate.auto_tip", callback=self.auto, where="menu", order=12, group="rotate",
                   enabled=self._auto_changed(), enabled_signal=self.can_restore),
        ]
