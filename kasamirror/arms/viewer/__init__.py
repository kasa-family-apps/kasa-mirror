# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Viewer arm: shows one phone and sends the PC's mouse and keyboard to it. Its control centre is
ViewerArm; the files are its suckers, each with one job:

  canvas     the widget: holds the picture, paints it, passes events on
  geometry   where the picture sits and how a screen point maps back to the phone (pure arithmetic)
  pointer    mouse as a finger, wheel, right and middle click
  keyboard   typing, Ctrl shortcuts, paste
  keymap     Qt key -> Android key tables
  quality    the resolution the user picks for one phone (Full / High / Medium / Low / Otomatik), remembered per phone
  autoquality  Otomatik: asks the phone for a size that fits the picture on screen (optional, never the default)
"""
from __future__ import annotations

from PySide6.QtCore import QCoreApplication, Qt

from ...host import package
from ...ports import Action, PhoneLinkPort
from . import glpicture, quality
from .autoquality import AutoQuality
from .canvas import Canvas


class ViewerArm:
    @staticmethod
    def prepare():
        """Right after the application exists, before any window is built."""
        if package.packaged():                      # a Store copy writes nothing beside a Setup copy's data: Qt's own shader cache (in %LOCALAPPDATA%\\KASA Mirror) stays off
            QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DisableShaderDiskCache)
        glpicture.prepare()

    def __init__(self):
        self._autos: dict[str, AutoQuality] = {}          # serial -> the watcher of that phone's Otomatik resolution

    @staticmethod
    def default_level() -> str:
        return quality.default_level()

    @staticmethod
    def set_default_level(value: str) -> None:
        quality.set_default_level(value)

    @staticmethod
    def phone_choice(serial: str) -> str:
        """This phone's own resolution, or "" when it follows the general setting."""
        return quality.own_choice(serial)

    @staticmethod
    def set_phone_choice(serial: str, value: str) -> None:
        quality.set_choice(serial, value)

    @staticmethod
    def phone_choice_changes():
        """A signal (serial) sent when a phone's own choice changes."""
        return quality.changes.chosen

    @staticmethod
    def level_choices() -> tuple:
        return quality.choices()

    @staticmethod
    def anchor_window(window) -> None:
        """Before the main window is first shown: makes it a window that composes with the graphics card from the start (see glpicture.WindowAnchor)."""
        if glpicture.available():
            glpicture.WindowAnchor(window)

    def create_canvas(self, link: PhoneLinkPort) -> Canvas:
        """The picture of a phone. It listens to the link and takes care of its own size and rotation."""
        level = quality.apply_saved(link)            # this phone's remembered resolution, before the connection starts
        canvas = Canvas(link)
        auto = self._autos[link.serial] = AutoQuality(link, canvas)
        if level == quality.AUTO:
            auto.activate(quality.first_guess(link.serial))      # keeps the size the connection started with, then watches the picture
        return canvas

    def actions(self, canvas: Canvas, link: PhoneLinkPort | None = None) -> list[Action]:
        """What the viewer offers: rotate only the picture, and the resolution choice. The PC's mouse and keyboard always control the phone."""
        return [
            Action("view.left", "view.left_tip",
                   callback=lambda: canvas.rotate_view(-90), where="menu", order=20, shortcut="Alt+Shift+Left",
                   group="rotate", separator_before=True),
            Action("view.right", "view.right_tip",
                   callback=lambda: canvas.rotate_view(90), where="menu", order=21, shortcut="Alt+Shift+Right",
                   group="rotate"),
        ] + (quality.actions(link, self._autos.get(link.serial)) if link is not None else [])


__all__ = ["ViewerArm", "Canvas"]
