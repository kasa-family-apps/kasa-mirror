# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Capture arm: screenshots of a phone at its real resolution, whole or cut with the mouse. Its control
centre is CaptureArm; the files are its suckers, each with one job:

  screencap  grab the phone's screen (lossless, full resolution)
  overlay    the frozen picture, inside the application window, on which the user drags a rectangle
  delivery   the clipboard and a file in the chosen folder (Pictures/Screenshots by default)
  feedback   the soft flash over what was captured and the small notice (YAKALAMA-GERI-BILDIRIM-01); notice_size works out how big the notice is for the visible picture
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QRect, Signal
from PySide6.QtGui import QTransform

from ...host import save_places
from ...ports import Action, PhoneLinkPort, tr
from .delivery import deliver
from .feedback import show_feedback
from .overlay import SnipOverlay
from .screencap import ScreenGrabber


class CaptureFeature(QObject):
    """The screenshot feature of one phone."""
    message = Signal(str, int)           # text for the status line and how long to show it (ms)

    def __init__(self, serial: str, device_title: str, anchor, rotation_provider, helper=None):
        super().__init__()
        self._serial = serial
        self._helper = helper                       # the phone's picture over its open connection (None: only the adb command)
        self._title = device_title
        self._anchor = anchor                       # the widget showing the device's picture: the snip layer covers it
        self._rotation = rotation_provider          # how many degrees the user turned the picture
        self._grabber = ScreenGrabber()
        self._grabber.grabbed.connect(self._on_grabbed)
        self._busy = False
        self._region = True
        self._overlay = None
        self._feedback = ()                         # the flash and the notice that are showing (kept only so they are not collected early)

    def take(self, region: bool):
        """region=True lets the user cut a part out, False takes the whole screen."""
        if self._busy:
            return
        self._busy = True
        self._region = region
        self.message.emit(tr("capture.taking"), 8000)
        self._grabber.grab(self._serial, self._helper)

    def _on_grabbed(self, image, error, png=None):
        self._busy = False
        if image is None or image.isNull():
            self.message.emit(tr("capture.failed", error=error), 3500)
            return
        rotation = self._rotation()
        if rotation:                     # cut what the user sees, in the orientation they see it
            image = image.transformed(QTransform().rotate(rotation))
            png = None                   # no longer the picture the phone compressed
        if not self._region:
            self._finish(image, self._picture_rect(), png)
            return
        self._overlay = SnipOverlay(image, self._anchor)
        self._overlay.finished.connect(lambda result, o=self._overlay: self._finish(result, o.region))
        self._overlay.start()

    def _picture_rect(self) -> QRect:
        """Where the phone's picture is drawn inside the picture area (the whole area when the area cannot say)."""
        rect = getattr(self._anchor, "picture_rect", None)
        return rect() if rect is not None else self._anchor.rect()

    def _finish(self, image, region: QRect | None = None, png: bytes | None = None):
        """`region`: where the flash goes (the part of the picture area that was captured). A cancelled or failed capture shows nothing of it."""
        was_region = self._region
        self._overlay = None
        if image is None:
            self.message.emit(tr("capture.cancelled"), 3500)
            return
        result = deliver(image, self._title, png)
        self.message.emit(result.message, 3500)       # the screenshot is already made from the phone's own picture here: what follows is only drawn over the window
        if not result.done:
            return                                    # neither copied nor saved: no flash and no notice that would say otherwise
        on_click = None
        if result.path is not None:                                                # the notice is a button in the single view and in the multi view alike: it shows THIS capture's own file
            on_click = lambda path=result.path: save_places.reveal_file(path)
        self._feedback = show_feedback(self._anchor, region if region is not None and not region.isEmpty() else self._picture_rect(),
                                       tr(result.notice_key(was_region)), tr(result.short_key()), self._picture_rect(), on_click)

    def announce_file(self, text: str, short: str, path) -> None:
        """The same small clickable notice for another finished file of this phone (a video recording): no flash, the plate shows `path` selected in Explorer when clicked. Only a file that is really there is announced."""
        if path is None or not path.is_file():
            return
        self._feedback = show_feedback(self._anchor, QRect(), text, short, self._picture_rect(), lambda p=path: save_places.reveal_file(p))

    def actions(self) -> list[Action]:
        return [
            Action("capture.shot", "capture.shot_tip",
                   lambda: self.take(False), where="both", order=20, shortcut="Alt+P", icon="camera",
                   group="capture", separator_before=True, balloon="tip.shot"),
            Action("capture.snip", "capture.snip_tip",
                   lambda: self.take(True), where="both", order=21, shortcut="Alt+S", icon="scissors",
                   group="capture", balloon="tip.snip"),
        ]


class CaptureArm:
    def attach(self, link: PhoneLinkPort, device_title: str, anchor, rotation_provider) -> CaptureFeature:
        """Screenshots for one phone. `anchor` is a widget on the monitor to use, `rotation_provider` returns the view rotation in degrees."""
        return CaptureFeature(link.serial, device_title, anchor, rotation_provider, getattr(link, "screenshot", None))


__all__ = ["CaptureArm", "CaptureFeature"]
