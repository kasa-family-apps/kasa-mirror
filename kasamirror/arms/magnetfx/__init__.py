# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Magnetic-window effects arm (MANYETIK-EFEKT-01): when a window is dragged towards another one, live electric arcs reach between the facing edges, a hum follows the pull, and when
the windows snap together a wave of light and a short sound mark the join. Everything is generated live (no image, GIF, video or recorded sound). Its control centre is MagnetFxArm;
the files are its suckers:

  field    the pull between two windows: which edges face, how far, how strong (smoothed), when a join happened (pure arithmetic)
  arcs     bolts with forks and faint edge stirrings, painted with a glow
  styles   the three looks: Blue Arc (blue branching arcs), Plasma Curtain (plasma filaments), Spark Bridge (amber arcs and sparks)
  sound    the three sound characters (Magnetic Pulse, Electric Arc, Plasma Fusion), synthesised live in plain Python (the program ships no numpy), played through host/waveout.py
  stage    the one small see-through window and the clock that steps picture and sound together; idle when nothing happens
  prefs    what the user chose, remembered in settings.ini

The arm never imports another arm: the workspace tells it which windows are near through ports.magnet_fx, the settings and the menus reach it through ports.SettingsHooks (fx_*)."""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from ...ports import magnet_fx, tr
from . import prefs
from .stage import Stage

VISUAL_NAMES = ("magnetfx.v.blue", "magnetfx.v.plasma", "magnetfx.v.spark")
SOUND_NAMES = ("magnetfx.s.pulse", "magnetfx.s.arc", "magnetfx.s.plasma")


class MagnetFxArm(QObject):
    changed = Signal()                        # a choice was changed (by the menu, Settings or a reset)

    def __init__(self):
        super().__init__()
        self._stage = None                    # made when the first pair of windows comes near (nothing is built at start-up, and nothing at all if both effects are off)
        magnet_fx.pairs.connect(self._pairs)
        QTimer.singleShot(4000, self._warm)   # a few seconds after start-up, so that the very first approach does not have to build it in the middle of a drag

    def _warm(self) -> None:
        if self._stage is None and (prefs.get("visual") or prefs.get("sound")):
            self.stage

    @property
    def stage(self) -> Stage:
        if self._stage is None:
            self._stage = Stage()
        return self._stage

    def _pairs(self, pairs) -> None:
        if self._stage is None and not (pairs and (prefs.get("visual") or prefs.get("sound"))):
            return
        self.stage.set_pairs(pairs)

    # ---- the choices (the hooks of the menus and of Settings) ---------------------------------------------------------------------

    @staticmethod
    def get(name: str):
        return prefs.get(name)

    def set(self, name: str, value) -> None:
        if prefs.put(name, value):
            if self._stage is not None:
                self._stage.apply()
            self.changed.emit()

    @staticmethod
    def range(name: str) -> tuple:
        """(lowest, highest) whole percent of a level (volume, intensity)."""
        return prefs.RANGES[name]

    @staticmethod
    def choices(name: str) -> tuple:
        """((value, label), ...) in the current language, for the two styles."""
        if name == "visual_kind":
            return tuple((i, tr(k)) for i, k in enumerate(VISUAL_NAMES))
        if name == "sound_kind":
            return tuple((i, tr(k)) for i, k in enumerate(SOUND_NAMES))
        return ()

    def reset(self) -> None:
        prefs.reset()
        if self._stage is not None:
            self._stage.apply()
        self.changed.emit()

    def shutdown(self) -> None:
        prefs.flush()
        try:
            magnet_fx.pairs.disconnect(self._pairs)
        except (RuntimeError, TypeError):                    # (already done)
            return
        if self._stage is not None:
            self._stage.shutdown()
