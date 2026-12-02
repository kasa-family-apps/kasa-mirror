# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Updates arm: tells the user when a new stable version has really been published (GUNCELLEME-BILDIRIMI-01). Its control centre is UpdatesArm; the files are its
suckers, each with one job:

  feed       asks GitHub's "latest release" of the official repository (anonymous, no key) and decides what is news (published, stable, newer); a failed query is
             an error, never "up to date"
  channel    Microsoft Store copy or GitHub Setup copy
  endpoints  the official addresses (the query, the release page); nothing else is ever asked or opened
  memory     the user's switch (on by default), the daily or weekly schedule, the last check and its result, the version already told

It never downloads or installs anything, never insists, and never touches the Store's own update management: on a Store copy it only opens Windows' Store updates
page. No network is not an error the user has to see (unless they asked): everything else in the program goes on as usual."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from ... import __version__
from ...ports import tr
from . import channel, endpoints, feed, memory

FIRST_CHECK_MS = 25_000              # a little after the start, never while the first picture is coming
TICK_MS = 60_000                     # a look at the clock once a minute (no network unless the schedule says so); it also catches a computer waking up


class UpdatesArm(QObject):
    checked = Signal()                          # a check ended: what Settings shows about the last one is new
    _done = Signal(bool, str, object)          # (asked by the user, "update" | "current" | "failed", Release | None) from the worker

    def __init__(self, parent_window=lambda: None):
        super().__init__()
        self._parent = parent_window
        self._busy = False
        self._manual_feedback = False
        self._done.connect(self._finished)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._auto_tick)

    def start(self):
        QTimer.singleShot(FIRST_CHECK_MS, self._auto_tick)
        self._timer.start(TICK_MS)

    def auto_enabled(self) -> bool:
        return memory.auto_enabled()

    def set_auto(self, on: bool):
        memory.set_auto(on)

    @staticmethod
    def schedule() -> tuple[str, int, str]:
        return memory.schedule()

    def set_schedule(self, frequency: str, weekday: int, time_of_day: str):
        memory.set_schedule(frequency, weekday, time_of_day)

    @staticmethod
    def last_result() -> tuple[float, str, str]:
        return memory.last_result()

    @staticmethod
    def by_store() -> bool:
        """A Microsoft Store copy: the Store brings its updates; there is no switch or schedule of ours to offer."""
        return channel.install_channel() == "store"

    def check_now(self):
        """The menu entry "check for updates": always answers (news, up to date, or why it could not)."""
        self._run(True)

    def _auto_tick(self):
        if memory.auto_enabled() and memory.due():
            self._run(False)

    def _run(self, asked: bool):
        if self._busy:
            if asked:
                self._manual_feedback = True
            return
        if channel.install_channel() == "store":
            if asked:                                          # the Store looks after its own updates: its page is the only thing offered
                QDesktopServices.openUrl(QUrl(endpoints.STORE_UPDATES))
            return
        address = endpoints.feed_address()
        if not address:
            if asked:
                self._say(tr("update.no_address"))
            return
        self._busy = True
        memory.mark_attempt()
        threading.Thread(target=self._work, args=(asked, address), daemon=True, name="kasa-update-check").start()

    def _work(self, asked: bool, address: str):
        try:
            release = feed.read_release(feed.fetch(address), __version__)
            self._done.emit(asked, "update" if release else "current", release)
        except Exception:                                      # no network, an error code, a time-out, a bad or untrusted answer: never "up to date"; quiet unless the user asked
            self._done.emit(asked, "failed", None)

    def _finished(self, asked: bool, status: str, release):
        self._busy = False
        asked = asked or self._manual_feedback
        self._manual_feedback = False
        memory.mark_checked(status, release.version if status == "update" and release is not None else "")
        self.checked.emit()
        if status == "update" and release is not None:
            if asked or not memory.already_told(release.version):
                memory.mark_told(release.version)
                self._notice(release)
        elif asked:
            self._say(tr("update.current", version=__version__) if status == "current" else tr("update.failed"))

    def _say(self, text: str):
        box = QMessageBox(self._parent())
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("update.title"))
        box.setText(text)
        box.exec()

    def _notice(self, release):
        """Sober and short: the new number and two ways out. "Update" goes to the official page; nothing is downloaded or installed from here."""
        box = QMessageBox(self._parent())
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("update.title"))
        box.setText(tr("update.found", version=release.version))
        box.setInformativeText(tr("update.found_text"))
        now = box.addButton(tr("update.now"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("update.later"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(now)
        box.exec()
        if box.clickedButton() is now and endpoints.is_official_page(release.page):
            QDesktopServices.openUrl(QUrl(release.page))


__all__ = ["UpdatesArm"]
