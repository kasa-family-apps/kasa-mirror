# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The phone's physical screen dark while the mirroring goes on (FIZIKSEL-EKRAN-01, -02). Not the power button (nav.power, which puts the whole phone to sleep and ends the picture): the phone's
panel is switched off through the phone's own helper while the picture, the sound and the control from this computer carry on.

One switch per phone, in the Cihaz menu and in KASA Control Center (both show the same QAction: one state). Two things are kept apart:
  * WANTED: what the person chose (dark or lit). It lives as long as this phone's tab, across every renewal of the connection (a change of resolution or picture quality restarts the
    phone's helper, which gives the light back when it ends);
  * ACTUAL: what the panel really is. The helper's answer says it, and after a darkening the phone's own display service is asked once more (SurfaceFlinger's power mode), so a darkening
    that "was done" but did not take effect is never shown as dark.
When a new connection comes up and the person still wants it dark, the screen is darkened again by itself; if that fails, the switch shows what is true (lit) and says why. What it never does:
  * it only darkens a screen that is on (a phone that sleeps is not woken for the person);
  * the light comes back with the same switch, with the phone's own power button, when the person closes the mirroring (the connection ends, the helper restores it) and when the program closes;
  * a phone that cannot do it (its helper says so, or its panel stayed lit after a darkening) says so in plain words and is not asked again while it is mirrored: the switch rests;
    everything else goes on and no other setting of the phone is touched."""
from __future__ import annotations

import re
import threading
import time

from PySide6.QtCore import QObject, Signal

from ...ports import Action, PhoneLinkPort, tr

DONE, UNSUPPORTED, FAILED = 0, 1, 2          # the helper's status
DARK, LIT = 0, 1                              # the helper's state
SETTLE = 0.35                                 # a new connection answers after this (its reading loop is up)
VERIFY_TRIES, VERIFY_WAIT = 4, 0.3            # the panel is read again this often after a darkening
_POWER_MODE = re.compile(r"powerMode=(\w+)")


def screen_is_on(link: PhoneLinkPort) -> bool | None:
    """True when Android says the phone is awake (its screen is on), False when it sleeps, None when it did not say."""
    text = link.shell_result(["dumpsys", "power"], 8)
    if "mWakefulness=" not in text:
        return None
    return "mWakefulness=Awake" in text


def panel_is_off(link: PhoneLinkPort) -> bool | None:
    """The real state of the phone's own (first) display as SurfaceFlinger holds it: True when its power mode is OFF, False when it is on or dozing, None when the phone did not say (an older
    Android that prints it differently): then the helper's word stands."""
    try:
        text = link.shell_result(["dumpsys", "SurfaceFlinger", "--displays"], 8)
    except Exception:                                          # noqa: BLE001
        return None
    found = _POWER_MODE.search(text or "")
    return None if found is None else found.group(1).upper() == "OFF"


class PhysicalScreen(QObject):
    message = Signal(str, int)          # text for the status line and how long to show it (ms)
    checked = Signal(bool)              # what the switch shows = what the panel really is (the one state of menu and Control Center)
    enabled = Signal(bool)              # False once the phone said it cannot
    _answered = Signal(object, bool, str)
    _reapplied = Signal(object, str)

    def __init__(self, link: PhoneLinkPort):
        super().__init__()
        self._link = link
        self._wanted = False            # the person's choice
        self._actual = False            # the panel's real state, as last confirmed
        self._busy = False
        self._answered.connect(self._done)
        self._reapplied.connect(self._again)
        for name, slot in (("session_started", self._session_started), ("session_ended", self._session_ended)):
            signal = getattr(link, name, None)
            if signal is not None:
                signal.connect(slot)

    # ---- the two states, kept apart

    @property
    def wanted(self) -> bool:
        return self._wanted

    @property
    def actual(self) -> bool:
        return self._actual

    # ---- the person's switch

    def toggle(self, on: bool) -> None:
        if on == self._actual and not self._busy:
            self._wanted = on                                  # (the switch only showed what the panel is: nothing to ask; while a renewed connection is awaited it also withdraws the wish)
            return
        if self._busy:
            self.checked.emit(self._actual)                    # (a second press while the phone is still answering changes nothing)
            return
        self._wanted = on
        self._busy = True
        threading.Thread(target=self._work, args=(on,), name="physical-screen", daemon=True).start()

    def _work(self, on: bool) -> None:
        try:
            if on and screen_is_on(self._link) is False:
                self._answered.emit(None, on, "asleep")
                return
            self._answered.emit(self._set(on), on, "")
        except Exception:                                      # noqa: BLE001
            self._answered.emit(None, on, "")

    def _set(self, on: bool):
        """Ask the helper; for a darkening also read the panel back. (status, state, verified): None when no answer; state is what is TRUE afterwards."""
        reply = self._link.display_state(1 if on else 2) if hasattr(self._link, "display_state") else None
        if reply is None or reply[0] != DONE or not on or reply[1] != DARK:
            return None if reply is None else (reply[0], reply[1], True)
        for _ in range(VERIFY_TRIES):
            off = panel_is_off(self._link)
            if off is None:
                return reply[0], DARK, True                    # not readable on this phone: the helper's word stands
            if off:
                return reply[0], DARK, True
            time.sleep(VERIFY_WAIT)
        self._link.display_state(2)                            # it did not take effect: the helper is told to forget the darkening
        return DONE, LIT, False

    def _done(self, reply, wanted: bool, why: str) -> None:
        self._busy = False
        if why == "asleep":
            self._wanted = self._actual
            self.checked.emit(self._actual)
            self.message.emit(tr("dark.asleep"), 5000)
            return
        if reply is None:
            self._wanted = self._actual
            self.checked.emit(self._actual)
            self.message.emit(tr("dark.no_answer"), 5000)
            return
        status, state, verified = reply
        if status == UNSUPPORTED:
            self._wanted = self._actual = False
            self.checked.emit(False)
            self.enabled.emit(False)
            self.message.emit(tr("dark.unsupported"), 6000)
        elif status != DONE:
            self._wanted = self._actual
            self.checked.emit(self._actual)
            self.message.emit(tr("dark.failed"), 5000)
        elif wanted and state != DARK:
            self._wanted = False                               # it was not (really) darkened: never shown as done, and not tried again on this phone
            self._actual = False
            self.checked.emit(False)
            self.enabled.emit(False)
            self.message.emit(tr("dark.not_effective"), 6000)
        else:
            self._actual = state == DARK
            self._wanted = self._actual
            self.checked.emit(self._actual)
            self.message.emit(tr("dark.on") if self._actual else tr("dark.off"), 3500)

    # ---- the connection is renewed (resolution, quality) or ends

    def _session_ended(self) -> None:
        self._actual = False                                   # the helper gave the light back; what is SHOWN is kept while it is renewed (a moment), then it follows the truth

    def _session_started(self) -> None:
        if not self._wanted or self._busy:
            return
        self._busy = True
        threading.Thread(target=self._reapply, name="physical-screen-again", daemon=True).start()

    def _reapply(self) -> None:
        time.sleep(SETTLE)
        why = ""
        reply = None
        try:
            if screen_is_on(self._link) is False:
                why = "asleep"
            else:
                reply = self._set(True)
        except Exception:                                      # noqa: BLE001
            reply = None
        self._reapplied.emit(reply, why)

    def _again(self, reply, why: str) -> None:
        self._busy = False
        ok = reply is not None and reply[0] == DONE and reply[1] == DARK
        if ok:
            self._actual = True
            self.checked.emit(True)
            self.message.emit(tr("dark.again"), 3500)
            return
        self._actual = False                                   # the truth: lit. The wish is dropped (no retrying behind the person's back); the switch can be pressed again
        self._wanted = False
        self.checked.emit(False)
        if reply is not None and reply[0] == UNSUPPORTED:
            self.enabled.emit(False)
            self.message.emit(tr("dark.unsupported"), 6000)
        else:
            self.message.emit(tr("dark.asleep") if why == "asleep" else tr("dark.reapply_failed"), 6000)

    def actions(self) -> list[Action]:
        return [Action("display.dark", "display.dark_tip", None, where="menu", order=3, checkable=True, on_toggle=self.toggle, icon="smartphone-off", group="device",
                       checked_signal=self.checked, enabled_signal=self.enabled)]
