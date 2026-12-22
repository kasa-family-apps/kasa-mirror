# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The stage of the magnetic-window effects (MANYETIK-EFEKT-01): ONE small see-through window that draws the live electric effect only where two windows face each other (not over the
whole of both windows), and the sound that goes with it. It is told which pairs are near (FxPair, nearest first); it does nothing else and owns no setting.

  Overlay   the window: transparent for the mouse and the keyboard, never takes the focus, sits directly above the higher window of the pair in Windows' own stacking order (like the
            turquoise lines do), is shown only while something is drawn, and is clear over the windows' insides (the glow bleeds at most INSET px into a window: the phone picture stays clear)
  Stage     the clock: while there is something to draw or hear it steps the field, the picture and the sound together (so the join sound starts in the step that starts the wave);
            when everything has faded the clock stops, the window hides and the sound device is given back (idle costs nothing)"""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QPainter, QPainterPath
from PySide6.QtWidgets import QApplication, QWidget

from . import prefs
from .field import Field, seam_of
from .sound import AudioOut, Synth
from .styles import EFFECTS

MARGIN = 70          # logical px the window reaches beyond the facing edges and the gap (waves and glows need room)
INSET = 14           # how far the glow may bleed INTO a window
PLACE_EVERY = 0.15   # seconds between two checks of the stacking order while shown


class Overlay(QWidget):
    def __init__(self, stage):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.stage = stage
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setObjectName("magnetfx.overlay")

    def paintEvent(self, _e):                                          # noqa: N802 (Qt name)
        t0 = time.perf_counter()
        p = QPainter(self)
        self.stage.draw(p, self.geometry().topLeft(), self.size())
        p.end()
        self.stage.painted(time.perf_counter() - t0)


class Stage(QObject):
    def __init__(self):
        super().__init__()
        self.field = Field()
        self.effects = [E() for E in EFFECTS]
        self.synth = Synth()
        self.audio = AudioOut(self.synth, idle_close=1.2)
        self.overlay = Overlay(self)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)                                      # 60 frames a second is the target: more would only cost
        self.timer.timeout.connect(self.tick)
        self.pairs: list = []
        self.place = None
        self.last = time.perf_counter()
        self.last_place = 0.0
        self.paints, self.paint_s = 0, 0.0
        self.visual_on = self.sound_on = True
        self.kind = 0
        self.apply()

    # ---- the settings ----------------------------------------------------------------------------------------------------------------

    def apply(self) -> None:
        """Take the user's choices (called whenever one changes)."""
        self.visual_on, self.sound_on, self.kind = prefs.get("visual"), prefs.get("sound"), prefs.get("visual_kind")
        self.field.density = prefs.get("intensity") / 100
        self.synth.gain = prefs.get("volume") / 100
        self.synth.set_profile(prefs.get("sound_kind"))
        self.synth.muted = not self.sound_on
        if not self.visual_on:
            self.overlay.hide()
        if not self.sound_on:
            self.synth.update(0.0)
            self.audio.close()                                          # the sound was switched off: the device goes back at once
        if not (self.visual_on or self.sound_on):
            self.stop()

    @property
    def effect(self):
        return self.effects[self.kind]

    # ---- what the windows say --------------------------------------------------------------------------------------------------------

    def set_pairs(self, pairs) -> None:
        self.pairs = list(pairs or [])
        if self.pairs and (self.visual_on or self.sound_on):
            self.wake()

    def wake(self) -> None:
        if not self.timer.isActive():
            self.last = time.perf_counter()
            self.timer.start()

    def stop(self) -> None:
        self.timer.stop()
        self.synth.update(0.0)
        self.overlay.hide()

    # ---- the clock -------------------------------------------------------------------------------------------------------------------

    def current(self):
        """The first near pair that really faces another (a, b in logical px, its scale, how to stack), or None."""
        for pair in self.pairs:
            s = max(1.0, pair.scale)
            a, b = tuple(v / s for v in pair.a), tuple(v / s for v in pair.b)
            if seam_of(a, b) is not None:
                return a, b, pair
        return None

    def tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        cur = self.current()
        self.field.dark = QApplication.palette().color(QApplication.palette().ColorRole.Window).lightness() < 128
        self.field.step(dt, cur[0] if cur else None, cur[1] if cur else None)
        if cur:
            self.place = cur[2].place
        if self.visual_on:
            r = self.region()
            self.field.bounds = (r.left(), r.top(), r.left() + r.width(), r.top() + r.height()) if r is not None else None
            self.effect.step(dt, self.field)
        self.synth.update(self.field.level if self.sound_on else 0.0)
        for w in self.field.waves:
            if not getattr(w, "sounded", False):                        # the join sound starts in the same step that starts the wave
                w.sounded = True
                if self.sound_on:
                    self.synth.trigger_join()
        if self.sound_on and self.synth.busy():
            self.audio.wake()
        drawing = self.visual_on and (self.field.alive() or self.effect_busy())
        if drawing:
            r = self.region()
            if r is not None:
                if self.overlay.geometry() != r:
                    self.overlay.setGeometry(r)
                if not self.overlay.isVisible():
                    self.overlay.show()
                    self.last_place = 0.0
                if self.place is not None and now - self.last_place >= PLACE_EVERY:
                    self.last_place = now
                    self.place(int(self.overlay.winId()))
                self.overlay.update()
        elif self.overlay.isVisible():
            self.overlay.hide()
        idle = not self.pairs and not self.field.alive() and not self.effect_busy() and not (self.sound_on and self.synth.busy())
        if idle:
            self.synth.update(0.0)
            self.timer.stop()
            self.paints, self.paint_s = 0, 0.0

    def effect_busy(self) -> bool:
        e = self.effect
        return bool(e.flick.items or getattr(e, "sparks", None) or getattr(e, "bolts", None) or getattr(e, "arcs", None) or getattr(e, "fil", None))

    def region(self):
        """The effect window: the facing edges and the gap, with room for waves and glows (logical px), or None."""
        s = self.field.seam
        if s is None:
            return None
        a, b = s.xy(-MARGIN, s.v0 - MARGIN), s.xy(s.gap + MARGIN, s.v1 + MARGIN)
        r = QRectF(QPointF(*a), QPointF(*b)).normalized()
        return QRect(int(r.left()), int(r.top()), int(r.width()) + 1, int(r.height()) + 1)

    # ---- painting --------------------------------------------------------------------------------------------------------------------

    def draw(self, p: QPainter, origin, size) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(-origin.x(), -origin.y())
        full = QPainterPath()
        full.addRect(QRectF(origin.x(), origin.y(), size.width(), size.height()))
        for r in self.field.rects:                                       # the phone pictures stay clear: glow bleeds only INSET px into a window
            hole = QPainterPath()
            hole.addRect(QRectF(r[0] + INSET, r[1] + INSET, r[2] - r[0] - 2 * INSET, r[3] - r[1] - 2 * INSET))
            full = full.subtracted(hole)
        p.setClipPath(full)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        self.effect.paint(p, self.field)

    def painted(self, seconds: float) -> None:
        self.paints += 1
        self.paint_s += seconds

    def shutdown(self) -> None:
        self.stop()
        self.audio.shutdown()
        self.overlay.deleteLater()
