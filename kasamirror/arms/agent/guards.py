# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What stays the person's while agents work: their mouse, keyboard and keyboard focus. Everything the program offers a person, an agent may use.

While a command of an agent runs (`Mark`) the program does not bring a window to the front or give it the keyboard focus; a window or question opened then appears without taking
the focus; a file opened with another program is opened without activating it. A native file or folder chooser cannot be worked by a program, so it answers with the path the agent
prepared (files.answer_dialog) or is cancelled. A right-click menu an agent opens is kept (ports.menu_sink), not drawn: the agent reads it and chooses."""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

from shiboken6 import isValid
from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMenu, QMessageBox, QWidget

from ...host import agent_wire as wire
from ...ports import agent_acting


class Guard:
    in_agent = False
    blocked: list[str] = []
    suppressed_activations = 0
    human_events = 0
    human_pause = 2.0
    human_until: dict[int, float] = {}                 # id(top-level window) -> time until which a person was last busy there
    phone_human_until: dict[str, float] = {}
    installed = False
    dialog_answer: "str | None" = None              # the path the next native file or folder chooser answers with


class Mark:
    """The synchronous part of a command made for an agent."""
    def __enter__(self):
        self.prev, Guard.in_agent = Guard.in_agent, True
        self.acting, agent_acting.now = agent_acting.now, True

    def __exit__(self, *a):
        Guard.in_agent = self.prev
        agent_acting.now = self.acting


def deferred(fn) -> None:
    """Run `fn` on the next turn of the event loop, marked as an agent's (a click may open a modal question: the answer to the client must not wait for it)."""
    def run():
        with Mark():
            fn()
    QTimer.singleShot(0, run)


def _open_quietly(path: str) -> None:
    shell = ctypes.windll.shell32.ShellExecuteW
    shell.restype = ctypes.c_void_p
    shell.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int]
    if (shell(None, None, path, None, None, 4) or 0) <= 32:                 # 4: SW_SHOWNOACTIVATE
        raise OSError(f"cannot open {path}")


def install() -> None:
    """Patch the few functions that would reach outside the program, once. They pass straight through when no agent command is running."""
    if Guard.installed:
        return
    Guard.installed = True

    def refuse(name, orig, empty):
        def wrapper(*a, **k):
            if Guard.in_agent:
                answer, Guard.dialog_answer = Guard.dialog_answer, None            # the answer the agent gave beforehand, used once
                if answer and name.startswith("QFileDialog"):
                    return answer if name.endswith("getExistingDirectory") else ([answer], "") if name.endswith("Names") else (answer, "")
                Guard.blocked.append(name)
                return empty
            return orig(*a, **k)
        return wrapper

    for n, empty in (("getExistingDirectory", ""), ("getOpenFileName", ("", "")), ("getSaveFileName", ("", "")), ("getOpenFileNames", ([], ""))):
        setattr(QFileDialog, n, staticmethod(refuse("QFileDialog." + n, getattr(QFileDialog, n), empty)))
    if hasattr(os, "startfile"):
        orig_start = os.startfile

        def startfile(path, *a, **k):
            if Guard.in_agent and not a and not k:                # the same opening, shown without being activated: the person keeps the keyboard
                _open_quietly(str(path))
                return None
            return orig_start(path, *a, **k)
        os.startfile = startfile
    orig_raise, orig_activate = QWidget.raise_, QWidget.activateWindow

    def raise_(self):
        if Guard.in_agent:
            Guard.suppressed_activations += 1
            return None
        return orig_raise(self)

    def activate(self):
        if Guard.in_agent:
            Guard.suppressed_activations += 1
            return None
        return orig_activate(self)
    QWidget.raise_, QWidget.activateWindow = raise_, activate
    orig_visible = QWidget.setVisible

    def set_visible(self, visible):
        if Guard.in_agent and visible and self.isWindow():                    # a window an agent opens appears without taking the focus from the person
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        return orig_visible(self, visible)
    QWidget.setVisible = set_visible
    for name in ("show", "showNormal", "showMaximized", "showFullScreen"):               # (Qt's own show calls do not go through the Python setVisible)
        def make(orig):
            def shown(self, *a):
                if Guard.in_agent and self.isWindow():
                    self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
                return orig(self, *a)
            return shown
        setattr(QWidget, name, make(getattr(QWidget, name)))

    def lifted(orig):
        def run(self, *a):                                  # a question an agent opened appears without the focus; its own loop is not the agent's command
            if Guard.in_agent:
                self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            prev, Guard.in_agent = Guard.in_agent, False
            try:
                return orig(self, *a)
            finally:
                Guard.in_agent = prev
        return run
    for cls in (QDialog, QMessageBox):
        cls.exec = lifted(cls.exec)


def paused_for(widget) -> float:
    """Seconds left of the pause after a person last used the window of `widget` (0: free)."""
    if widget is None:
        return 0.0
    left = Guard.human_until.get(id(widget.window()), 0) - time.monotonic()
    return left if left > 0 else 0.0


def phone_paused(serial: str) -> float:
    left = Guard.phone_human_until.get(serial, 0) - time.monotonic()
    return left if left > 0 else 0.0


class _LastInput(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


_u32 = ctypes.WinDLL("user32", use_last_error=True)
_u32.GetForegroundWindow.restype = ctypes.c_void_p


def _last_input_tick() -> int:
    info = _LastInput(ctypes.sizeof(_LastInput), 0)
    _u32.GetLastInputInfo(ctypes.byref(info))
    return info.dwTime


class HumanWatch(QObject):
    """Notices that a PERSON uses the computer: Windows counts the time of the last real input (mouse, keyboard); when it changes, the window of this program under the pointer
    and the window that has the keyboard are the person's for a moment, and so is the phone whose picture is under the pointer. An agent's own commands never touch the system's
    input, so they never count. A person's mouse over something else does not stop an agent. (Polled, not a filter on every event: nothing runs per event.)"""

    def __init__(self, serial_of):
        super().__init__()
        self._serial_of = serial_of
        self._last = 0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._poll)

    def start(self) -> None:
        self._last = _last_input_tick()
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _poll(self) -> None:
        tick = _last_input_tick()
        if tick == self._last:
            return
        self._last = tick
        Guard.human_events += 1
        now = time.monotonic()
        under = QApplication.widgetAt(QCursor.pos())
        fg = QWidget.find(_u32.GetForegroundWindow() or 0)
        for w in (under, fg):
            if w is not None and isValid(w):
                Guard.human_until[id(w.window())] = now + Guard.human_pause
                serial = self._serial_of(w)
                if serial:
                    Guard.phone_human_until[serial] = now + Guard.human_pause


def refuse_if_paused(widget) -> None:
    left = paused_for(widget)
    if left:
        raise PermissionError(f"{wire.PAUSED}:{left:.1f}")
