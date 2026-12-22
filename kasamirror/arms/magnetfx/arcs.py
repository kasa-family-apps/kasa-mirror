# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""MANYETIK-EFEKT-01: the building blocks every effect shares - writhing bolts with branches, faint edge flickers, painting with a glow.
Everything is generated live (no image, GIF or video)."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen


class Bolt:
    """One electric arc between two points. Its shape is a straight line plus per-point offsets that drift continuously (an Ornstein-Uhlenbeck walk), so the arc
    writhes smoothly instead of jumping; `rate` makes it calmer or more nervous. Branches fork off at some vertices."""

    def __init__(self, n: int = 18, rough: float = 0.16, rate: float = 14.0, branches: int = 2, jagged: bool = False):
        self.n, self.rough, self.rate, self.jagged = n, rough, rate, jagged
        self.mix = 1.0                                   # jagged bolts: the share of the shape that is re-rolled each time
        self.off = [random.gauss(0, 1) for _ in range(n)]
        self.br = []
        for _ in range(branches):
            self.br.append({"i": random.randint(n // 4, n * 3 // 4), "sign": random.choice((-1, 1)), "ang": random.uniform(0.35, 0.8), "len": random.uniform(0.18, 0.7),
                            "off": [random.gauss(0, 1) for _ in range(8)]})

    def tick(self, dt: float) -> None:
        k = self.mix if self.jagged else min(1.0, dt * self.rate)
        for i in range(self.n):
            self.off[i] += (random.gauss(0, 1) - self.off[i]) * k
        for b in self.br:
            for i in range(8):
                b["off"][i] += (random.gauss(0, 1) - b["off"][i]) * k

    def points(self, p0: tuple, p1: tuple, amp: float = 1.0) -> list:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length, dx / length
        a = length * self.rough * amp + 1.5
        pts = []
        for i in range(self.n):
            t = i / (self.n - 1)
            env = math.sin(math.pi * t) ** 0.75
            o = self.off[i] * a * env
            pts.append((p0[0] + dx * t + nx * o, p0[1] + dy * t + ny * o))
        return pts

    def path(self, p0: tuple, p1: tuple, amp: float = 1.0, with_branches: bool = True) -> QPainterPath:
        pts = self.points(p0, p1, amp)
        path = QPainterPath(QPointF(*pts[0]))
        for q in pts[1:]:
            path.lineTo(q[0], q[1])
        if with_branches and self.br and math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 14:
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            base = math.atan2(dy, dx)
            length = math.hypot(dx, dy)
            for b in self.br:
                sx, sy = pts[b["i"]]
                ang = base + b["sign"] * b["ang"]
                bl = length * b["len"]
                ux, uy = math.cos(ang), math.sin(ang)
                path.moveTo(sx, sy)
                for j in range(1, 8):
                    t = j / 7
                    o = b["off"][j] * bl * 0.1 * math.sin(math.pi * t)
                    path.lineTo(sx + ux * bl * t - uy * o, sy + uy * bl * t + ux * o)
        return path


def glow_stroke(p: QPainter, path: QPainterPath, glow: QColor, mid: QColor, core: QColor, width: float = 1.0, alpha: float = 1.0) -> None:
    """Three passes: a wide faint halo, a mid layer, a thin bright core."""
    p.setBrush(Qt.BrushStyle.NoBrush)
    for w, c, a in ((6.0, glow, 0.2), (2.4, mid, 0.6), (1.1, core, 1.0)):
        col = QColor(c)
        col.setAlphaF(max(0.0, min(1.0, a * alpha)))
        pen = QPen(col, w * width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPath(path)


class Flickers:
    """The light, seldom electric stirring on the OTHER edges of the windows (never the facing ones): short crawling arcs that hug an edge and die within a fraction of a second."""

    def __init__(self):
        self.items = []

    def step(self, dt: float, rects: tuple, skip_side: str | None, rate: float, bounds: tuple | None = None) -> None:
        for it in self.items:
            it["age"] += dt
        self.items = [it for it in self.items if it["age"] < it["life"]]
        if rate > 0 and random.random() < rate * dt:
            wi = random.randint(0, 1)
            r = rects[wi]
            sides = ["left", "right", "top", "bottom"]
            facing = {"right": "left", "left": "right", "bottom": "top", "top": "bottom"}
            if skip_side:
                sides.remove(skip_side if wi == 0 else facing[skip_side])
            side = random.choice(sides)
            horiz = side in ("top", "bottom")
            span = (r[2] - r[0]) if horiz else (r[3] - r[1])
            ln = random.uniform(26, 70)
            start = random.uniform(8, max(9, span - ln - 8))
            a, b = self.ends(r, side, start, start + ln)
            if bounds is not None and not all(bounds[0] <= q[0] <= bounds[2] and bounds[1] <= q[1] <= bounds[3] for q in (a, b)):
                return                                          # only where the effect window is: nothing is drawn (or kept alive) outside it
            self.items.append({"r": r, "side": side, "start": start, "len": ln, "age": 0.0, "life": random.uniform(0.16, 0.3), "bolt": Bolt(10, 0.1, 40, 0), "sign": random.choice((-1, 1))})

    @staticmethod
    def ends(r: tuple, side: str, s: float, e: float) -> tuple:
        if side == "top":
            return (r[0] + s, r[1]), (r[0] + e, r[1])
        if side == "bottom":
            return (r[0] + s, r[3]), (r[0] + e, r[3])
        if side == "left":
            return (r[0], r[1] + s), (r[0], r[1] + e)
        return (r[2], r[1] + s), (r[2], r[1] + e)

    def paths(self) -> list:
        out = []
        for it in self.items:
            r, side = it["r"], it["side"]
            it["bolt"].tick(0.016)
            s, e = it["start"], it["start"] + it["len"]
            a, b = self.ends(r, side, s, e)
            life = math.sin(math.pi * it["age"] / it["life"])
            out.append((it["bolt"].path(a, b, 0.5, False), life))
        return out
