# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The keep-active signal of one phone: while the Settings switch is on and the phone is connected, this thread tells the phone's power service every few seconds that it is in use, so
the screen's own inactivity timer starts again. Nothing on the phone is changed: no setting, no wake lock, nothing stays behind. The signals come only from here, so they stop at once
when the connection ends, the program closes or dies, or the switch goes off, and the phone's own screen timeout takes over again.

How often: a third of the time the screen now stays on without activity, at most 15 seconds. That time is asked of the phone with every signal (it is the system's own working-out, with
the lock screen's shorter limit, an app's limit or a device policy in it), so a change while the phone is in use is followed from the next signal on. When the phone does not say, 2 seconds.

Where: over the open connection of a mirrored phone; otherwise over a picture-less session of its own, which is given up as soon as the phone is mirrored (and made again when it is not)."""
from __future__ import annotations

import threading

MIN_INTERVAL = 1.0                  # seconds: even a very short screen timeout is followed no closer than this
MAX_INTERVAL = 15.0
SAFE_INTERVAL = 2.0                 # when the phone's timeout is not known
RETRY = 10.0                        # a session that could not be made is tried again after this
GIVE_UP_AFTER = 3                   # signals in a row the phone itself refuses (it has no such call): it is reported and left alone


def interval_for(timeout_ms: int | None) -> float:
    """Seconds until the next signal for a screen that stays on `timeout_ms` without activity (None or not above 0: not known)."""
    if not timeout_ms or timeout_ms <= 0:
        return SAFE_INTERVAL
    return max(MIN_INTERVAL, min(MAX_INTERVAL, timeout_ms / 3000.0))


class PhoneSignal(threading.Thread):
    def __init__(self, serial: str, helper, make_session, wanted, report):
        super().__init__(name=f"kasa-awake-{serial}", daemon=True)
        self.serial = serial
        self._helper = helper                       # serial -> the open connection of a mirrored phone, or None
        self._make_session = make_session           # serial -> a picture-less session (open(), keep_active(), alive, close())
        self._wanted = wanted                       # -> False when this phone is no longer to be kept on (switch off, phone gone)
        self._report = report                       # called once when this phone cannot be kept on
        self._stop_now = threading.Event()
        self._session = None
        self._refused = 0

    def stop(self) -> None:
        self._stop_now.set()

    def run(self) -> None:
        try:
            while not self._stop_now.is_set() and self._wanted():
                wait = self._once()
                if wait is None:
                    return
                self._stop_now.wait(wait)
        finally:
            self._drop_session()

    def _drop_session(self) -> None:
        session, self._session = self._session, None
        if session is not None:
            try:
                session.close()
            except Exception:
                pass

    def _once(self) -> float | None:
        """One signal. Returns the seconds to wait, or None when this phone is to be left alone."""
        link = self._helper(self.serial)
        if link is not None:
            answer = link.keep_active()
            if answer and answer[0]:
                self._drop_session()                # the mirror's connection carries it now
        else:
            answer = self._through_session()
            if answer is False:
                return RETRY
        return self._after(answer)

    def _through_session(self):
        """The answer through the picture-less session (made first when there is none); False when it could not be made."""
        if self._session is not None and not self._session.alive:
            self._drop_session()
        if self._session is None:
            session = None
            try:
                session = self._make_session(self.serial)
                session.open()
            except Exception:
                if session is not None:
                    try:
                        session.close()
                    except Exception:
                        pass
                self._refused += 1
                return self._failed_to_start()
            self._session = session
        return self._session.keep_active()

    def _failed_to_start(self):
        if self._refused >= GIVE_UP_AFTER:
            self._report()
            self._refused = -10 ** 9                # told once
        return False

    def _after(self, answer) -> float | None:
        if answer is None:                          # no reply (the connection is going away): look again soon, the session is made anew if it ended
            return SAFE_INTERVAL
        signalled, timeout = answer
        if signalled:
            self._refused = 0
            return interval_for(timeout)
        self._refused += 1
        if self._refused >= GIVE_UP_AFTER:
            self._report()
            return None
        return SAFE_INTERVAL
