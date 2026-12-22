# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""MANYETIK-EFEKT-01: the three live electric effects. All are generated frame by frame with QPainter from the shared Field (no image, GIF or video).

  BlueArc        branching lightning: a few bright cyan bolts with forks reach from both windows and meet; the join is a white-hot flash with sharp fronts running both ways.
  PlasmaCurtain  a curtain of thin, fluid violet-magenta filaments that sway and weave into each other across the gap (like a plasma globe); the join is a soft ripple.
  SparkBridge    crisp amber zig-zag arcs with flying sparks and bright crawling dashes on the facing edges; the join is a squashed shock ring and a burst of sparks."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient

from .arcs import Bolt, Flickers, glow_stroke
from .field import Field, Seam, smooth


def col(rgb: tuple, a: float = 1.0) -> QColor:
    c = QColor(*rgb)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def ease_out(x: float) -> float:
    return 1 - (1 - x) ** 3


class Effect:
    palette = ((0, 0, 0), (0, 0, 0), (0, 0, 0))             # glow, mid, core on a dark look
    wave_rgb = (255, 255, 255)

    def __init__(self):
        self.flick = Flickers()

    # -- colours -------------------------------------------------------------------
    def colors(self, dark: bool):
        g, m, c = (QColor(*x) for x in self.palette)
        if dark:
            return g, m, c
        return g, m.darker(150), m.darker(200)             # on a light look the white core would vanish: deeper tones, the core the deepest

    # -- frame ---------------------------------------------------------------------
    def step(self, dt: float, f: Field) -> None:
        s = f.strength
        rate = 5.0 * f.density * (0.15 + s) if (f.edges and s > 0.03) else 0.0
        self.flick.step(dt, f.rects, f.seam.side if f.seam else None, rate, f.bounds)

    def paint(self, p: QPainter, f: Field) -> None:
        raise NotImplementedError

    # -- shared pieces -------------------------------------------------------------
    def paint_flickers(self, p: QPainter, f: Field) -> None:
        g, m, c = self.colors(f.dark)
        for path, life in self.flick.paths():
            glow_stroke(p, path, g, m, c, 0.8, 0.45 * life)

    @staticmethod
    def box(seam: Seam, u0: float, u1: float, v0: float, v1: float) -> QRectF:
        a, b = seam.xy(u0, v0), seam.xy(u1, v1)
        return QRectF(QPointF(*a), QPointF(*b)).normalized()

    def pulse(self, p: QPainter, seam: Seam, v: float, width: float, u0: float, u1: float, rgb: tuple, alpha: float) -> None:
        """A soft band across the seam at position v (a bright front travelling along the joined edge)."""
        if alpha <= 0.002:
            return
        r = self.box(seam, u0, u1, v - width, v + width)
        ga, gb = seam.xy(0, v - width), seam.xy(0, v + width)
        grad = QLinearGradient(QPointF(*ga), QPointF(*gb))
        grad.setColorAt(0.0, col(rgb, 0))
        grad.setColorAt(0.5, col(rgb, alpha))
        grad.setColorAt(1.0, col(rgb, 0))
        p.fillRect(r, grad)

    def seam_flash(self, p: QPainter, w, rgb: tuple, k: float = 0.6) -> None:
        """At the moment of joining the whole joined edge lights up at once and cools down (the front of the wave runs on top of it)."""
        sm = w.seam
        al = k * (1 - w.p) ** 2.2
        if al > 0.01:
            p.fillRect(self.box(sm, -7, 7, sm.v0, sm.v1), col(rgb, al))

    def rim(self, p: QPainter, f: Field, rgb: tuple, strength: float) -> None:
        """Light on the two facing edges, brighter the closer the windows are."""
        s = f.seam
        if s is None or strength < 0.01:
            return
        for u, sign in ((0.0, 1), (s.gap, -1)):
            r = self.box(s, u - 1.5 if sign > 0 else u - 3, u + 3 if sign > 0 else u + 1.5, s.v0, s.v1)
            ga, gb = s.xy(u, s.v0), s.xy(u, s.v1)
            grad = QLinearGradient(QPointF(*ga), QPointF(*gb))
            grad.setColorAt(0.0, col(rgb, 0))
            grad.setColorAt(0.5, col(rgb, 0.6 * strength))
            grad.setColorAt(1.0, col(rgb, 0))
            p.fillRect(r, grad)

    def aura(self, p: QPainter, f: Field, rgb: tuple, strength: float) -> None:
        s = f.seam
        if s is None or strength < 0.01 or s.gap < 2:
            return
        r = self.box(s, 0, s.gap, s.v0, s.v1)
        ga, gb = s.xy(0, s.v0), s.xy(0, s.v1)
        grad = QLinearGradient(QPointF(*ga), QPointF(*gb))
        grad.setColorAt(0.0, col(rgb, 0))
        grad.setColorAt(0.5, col(rgb, 0.3 * strength))
        grad.setColorAt(1.0, col(rgb, 0))
        p.fillRect(r, grad)

    @staticmethod
    def stubs(seam: Seam, v: float, c: float, wob: float, gap: float, ka: float = 1.0) -> tuple:
        """The two arms of one arc: from window A towards B and from B towards A. They grow with c and meet in the middle when c reaches 1."""
        half = gap / 2
        ext = half if half <= 8 else 8 + (half - 8) * c
        ea, eb = ext * ka, ext * (2 - ka)                      # ka != 1: one arm reaches further than the other, they still meet in the middle at c = 1
        a0, a1 = seam.xy(-3, v), seam.xy(ea, v + wob * (1 - c))
        b0, b1 = seam.xy(gap + 3, v), seam.xy(gap - eb, v - wob * (1 - c))
        return (a0, a1), (b0, b1), ext >= half - 0.5

    _sprites: dict = {}

    def flare(self, p: QPainter, pt: tuple, radius: float, rgb: tuple, alpha: float) -> None:
        """A soft round glow. The glow itself is drawn once per (colour, size) and kept (a glow cache): every frame only places it."""
        if alpha <= 0.004:
            return
        r = max(2, int(round(radius)))
        key = (rgb, r)
        sprite = Effect._sprites.get(key)
        if sprite is None:
            size = 2 * r + 2
            sprite = QPixmap(size, size)
            sprite.fill(Qt.GlobalColor.transparent)
            q = QPainter(sprite)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            g = QRadialGradient(QPointF(r + 1, r + 1), r)
            g.setColorAt(0.0, col(rgb, 1.0))
            g.setColorAt(0.35, col(rgb, 0.35))
            g.setColorAt(1.0, col(rgb, 0))
            q.setBrush(g)
            q.setPen(Qt.PenStyle.NoPen)
            q.drawEllipse(QPointF(r + 1, r + 1), r, r)
            q.end()
            if len(Effect._sprites) > 160:
                Effect._sprites.clear()
            Effect._sprites[key] = sprite
        p.setOpacity(min(1.0, alpha))
        p.drawPixmap(QPointF(pt[0] - r - 1, pt[1] - r - 1), sprite)
        p.setOpacity(1.0)



# ================================================================================ 1
class BlueArc(Effect):
    palette = ((40, 140, 255), (90, 210, 255), (240, 252, 255))
    wave_rgb = (170, 235, 255)

    def __init__(self):
        super().__init__()
        self.bolts = []
        self.clock, self.next_spawn = 0.0, 0.0

    def step(self, dt: float, f: Field) -> None:
        super().step(dt, f)
        s, seam = f.strength, f.seam
        self.clock += dt
        for b in self.bolts:
            b["age"] += dt
        if seam is not None and s >= 0.04:
            for b in self.bolts:
                b["a"].tick(dt)
                b["b"].tick(dt)
        self.bolts = [b for b in self.bolts if b["age"] < b["life"]]
        if seam is None or s < 0.04:
            return
        want = 2 + int(s * f.density * 3.6) + (2 if f.burst > 0.3 else 0)
        if len(self.bolts) < want and self.clock >= self.next_spawn:       # bolts are born one at a time at irregular moments, never all at once
            self.bolts.append(self.new_bolt(seam))
            gap_t = 0.0 if random.random() < 0.28 else random.expovariate(1 / 0.07)      # sometimes two arcs almost together, then a pause
            self.next_spawn = self.clock + gap_t * (0.35 if f.burst > 0.3 else 1.0)

    @staticmethod
    def new_bolt(seam) -> dict:
        """Wildly different arcs, like a real discharge: many short stubs, some medium, a few LONG slanting ones that cross a big part of the facing edges. Length, life,
        thickness, brightness, roughness, forks and the reach of each arm are all drawn independently."""
        roll = random.random()
        if roll < 0.5:
            span, life, n, rough = random.uniform(0, 22), random.triangular(0.1, 0.8, 0.3), random.randint(9, 15), random.uniform(0.18, 0.3)      # short, may linger
        elif roll < 0.82:
            span, life, n, rough = random.uniform(30, 100), random.triangular(0.08, 0.5, 0.18), random.randint(14, 22), random.uniform(0.14, 0.24)
        else:
            span, life, n, rough = random.uniform(120, 300), random.triangular(0.06, 0.3, 0.12), random.randint(24, 36), random.uniform(0.09, 0.16)  # long, brief strike
        span = min(span, max(0.0, seam.length - 16))
        half = span / 2
        lo, hi = seam.v0 + 6 + half, seam.v1 - 6 - half
        v = random.uniform(lo, hi) if hi > lo else (seam.v0 + seam.v1) / 2
        long_ = span > 100
        return {"v": v, "wob": random.choice((-1, 1)) * max(6.0, span), "span": span, "age": 0.0, "life": life,
                "width": random.uniform(0.5, 1.9) * (1.15 if long_ else 1.0), "bright": random.uniform(0.35, 1.0) * (1.0 if not long_ else random.uniform(0.7, 1.0)),
                "ka": random.uniform(0.4, 1.6), "thr": random.uniform(0.55, 0.95), "phase": random.uniform(0, 6.28), "hz": random.uniform(5, 13),
                "rough": random.uniform(0.9, 1.5),
                "a": Bolt(n, rough, random.uniform(6, 16), random.choice((0, 0, 1, 2, 3, 4, 5) if long_ else (0, 1, 2, 3))),
                "b": Bolt(max(8, n // 2), rough, random.uniform(6, 16), random.choice((0, 1, 2, 3)))}

    def paint(self, p: QPainter, f: Field) -> None:
        seam, s = f.seam, f.strength
        if seam is None:
            self.paint_flickers(p, f)
            return
        g, m, c = self.colors(f.dark)
        self.aura(p, f, (60, 170, 255), s)
        self.rim(p, f, (120, 225, 255), s)
        gap = seam.gap
        conn = smooth(0.04, 0.75, s)
        for b in self.bolts:
            k = min(1.0, b["age"] / b["life"])
            env = math.sin(math.pi * k ** 0.7) ** 0.6                         # quick strike, slower fade
            al = env * b["bright"] * (0.9 + 0.1 * math.sin(f.t * b["hz"] + b["phase"]))      # a slow, soft shimmer instead of a per-frame flicker
            v = max(seam.v0 + 2, min(seam.v1 - 2, b["v"]))
            w = b["width"]
            if gap < 5:
                a0, a1 = seam.xy(-8, v), seam.xy(8, v + b["wob"] * 0.4)
                glow_stroke(p, b["a"].path(a0, a1, 1.8), g, m, c, w, al * min(1.0, f.burst * 1.4))
                continue
            (a0, a1), (b0, b1), met = self.stubs(seam, v, conn, max(-40.0, min(40.0, b["wob"])), gap, b["ka"])
            if met and conn > b["thr"]:                                       # close enough: ONE slanting bolt bridges the gap, forking on the way
                q0, q1 = seam.xy(-3, v - b["wob"] / 2), seam.xy(gap + 3, v + b["wob"] / 2)
                length = math.hypot(gap + 6, b["wob"])
                amp = min(b["rough"], max(5.0, gap * 0.42) / (length * b["a"].rough))       # a long bolt wanders sideways only as far as the gap allows
                glow_stroke(p, b["a"].path(q0, q1, amp), g, m, c, w * 1.1, al)
                self.flare(p, q0, 8 + 7 * w, (200, 240, 255), 0.5 * al)
                self.flare(p, q1, 8 + 7 * w, (200, 240, 255), 0.5 * al)
                continue
            glow_stroke(p, b["a"].path(a0, a1), g, m, c, w, al)
            glow_stroke(p, b["b"].path(b0, b1), g, m, c, w * 0.85, al * 0.9)
            for tip in (a1, b1):
                self.flare(p, tip, 6 + 5 * w + 4 * s, (150, 225, 255), 0.45 * al)
        self.paint_flickers(p, f)
        self.paint_waves(p, f)

    def paint_waves(self, p: QPainter, f: Field) -> None:
        for w in f.waves:
            seam = w.seam
            half = seam.length / 2 + 24
            r = ease_out(w.p) * half
            al = (1 - w.p) ** 1.3
            self.seam_flash(p, w, (200, 240, 255))
            for sgn in (-1, 1):
                self.pulse(p, seam, w.centre + sgn * r, 30, -14, 14, (235, 252, 255), 1.0 * al)
                self.pulse(p, seam, w.centre + sgn * r * 0.78, 60, -10, 10, self.wave_rgb, 0.55 * al)
            self.flare(p, seam.xy(0, w.centre), 44 * (0.5 + w.p), (210, 245, 255), 0.7 * (1 - w.p) ** 2)


# ================================================================================ 2
class PlasmaCurtain(Effect):
    palette = ((140, 70, 255), (240, 90, 220), (255, 232, 250))
    wave_rgb = (225, 120, 255)

    def __init__(self):
        super().__init__()
        self.fil, self.clock, self.next_spawn = [], 0.0, 0.0

    def step(self, dt: float, f: Field) -> None:
        super().step(dt, f)
        s, seam = f.strength, f.seam
        self.clock += dt
        for x in self.fil:
            x["age"] += dt
        self.fil = [x for x in self.fil if x["age"] < x["life"]]
        if seam is None or s < 0.03:
            return
        want = int((3 + 15 * s) * min(1.5, f.density))
        if len(self.fil) < want and self.clock >= self.next_spawn:           # born one by one at irregular moments, some almost together
            self.fil.append(self.new_filament(seam))
            self.next_spawn = self.clock + (0.0 if random.random() < 0.3 else random.expovariate(1 / 0.03))

    @staticmethod
    def new_filament(seam) -> dict:
        """Each filament has its own length class (short, medium, a few long slanting ribbons), life, thickness, brightness, wave length and speed, reach of each arm
        and, for about half of them, a side branch that goes its own way."""
        r = random.random()
        if r < 0.55:
            span, life = random.uniform(0, 18), random.triangular(0.3, 1.7, 0.7)
        elif r < 0.85:
            span, life = random.uniform(25, 80), random.triangular(0.25, 1.3, 0.6)
        else:
            span, life = random.uniform(100, 240), random.triangular(0.3, 1.1, 0.55)
        span = min(span, max(0.0, seam.length - 14)) * random.choice((-1, 1))
        lo, hi = seam.v0 + 5 + max(0.0, -span), seam.v1 - 5 - max(0.0, span)
        v = random.uniform(lo, hi) if hi > lo else (seam.v0 + seam.v1) / 2
        br = None
        if random.random() < 0.5:
            br = {"at": random.uniform(0.2, 0.8), "dir": random.choice((-1, 1)), "len": random.uniform(0.18, 0.6), "sign": random.choice((-1, 1)),
                  "slope": random.uniform(0.3, 1.1), "amp": random.uniform(0.3, 1.0), "lam": random.uniform(14, 40)}
        return {"v": v, "span": span, "age": 0.0, "life": life, "amp": random.uniform(0.3, 1.6), "lam": random.uniform(22, 95), "w1": random.uniform(1.5, 4.5) * random.choice((-1, 1)),
                "w2": random.uniform(0.7, 2.2), "phi": random.uniform(0, 6.28), "width": random.uniform(0.5, 1.8), "bright": random.uniform(0.4, 1.0),
                "ka": random.uniform(0.45, 1.55), "thr": random.uniform(0.5, 0.95), "br": br}

    def paint(self, p: QPainter, f: Field) -> None:
        seam, s = f.seam, f.strength
        if seam is None:
            self.paint_flickers(p, f)
            return
        g, m, c = self.colors(f.dark)
        self.aura(p, f, (150, 80, 255), s * 1.3)
        self.rim(p, f, (225, 120, 255), s)
        gap = seam.gap
        t = f.t
        sway = 1 + 1.4 * f.burst
        for x in self.fil:
            k = min(1.0, x["age"] / x["life"])
            al = math.sin(math.pi * k ** 0.8) ** 0.7 * x["bright"] * (0.85 + 0.15 * math.sin(t * 2.7 + x["phi"]))
            v, span, w = x["v"], x["span"], x["width"]
            if gap < 5:
                if f.burst < 0.05:
                    continue
                path = QPainterPath()
                for i in range(13):
                    u = -9 + 18 * i / 12
                    o = 7 * x["amp"] * f.burst * 1.2 * math.sin(math.pi * i / 12) * math.sin(2 * math.pi * u / x["lam"] - x["w1"] * t + x["phi"])
                    px, py = seam.xy(u, max(seam.v0 + 2, min(seam.v1 - 2, v + o)))
                    path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
                glow_stroke(p, path, g, m, c, 0.9 * w, al * f.burst)
                continue
            amp = min(16.0, 0.14 * gap + 3.0) * x["amp"] * (0.5 + 0.5 * s) * sway
            conn = smooth(0.0, x["thr"], s)
            half = gap / 2
            ext = half if half <= 8 else 8 + (half - 8) * conn
            ea, eb = min(gap, ext * x["ka"]), min(gap, ext * (2 - x["ka"]))
            whole = ext >= half - 0.5
            parts = [(0.0, gap)] if whole else [(0.0, ea), (gap - eb, gap)]

            def pos(u: float) -> float:
                fr = u / gap
                env = max(0.0, math.sin(math.pi * fr)) ** 0.9
                return v + span * fr + amp * env * (math.sin(2 * math.pi * u / x["lam"] - x["w1"] * t + x["phi"]) + 0.35 * math.sin(2 * math.pi * u / (x["lam"] * 0.43) + x["w2"] * t * 1.7 + x["phi"] * 2))

            def clampv(y: float) -> float:
                return max(seam.v0 + 1, min(seam.v1 - 1, y))

            for a, b in parts:
                dist = math.hypot(b - a, span * (b - a) / gap)
                npts = max(6, int(dist / 6))
                path = QPainterPath()
                for i in range(npts + 1):
                    u = a + (b - a) * i / npts
                    px, py = seam.xy(u, clampv(pos(u)))
                    path.moveTo(px, py) if i == 0 else path.lineTo(px, py)
                glow_stroke(p, path, g, m, c, w, al * (0.4 + 0.6 * s))
                if not whole and (a == 0.0):
                    self.flare(p, seam.xy(b, clampv(pos(b))), 4 + 3 * w, (255, 190, 250), 0.55 * al)
                br = x["br"]
                if br is not None:
                    ub = gap * br["at"]
                    if a <= ub <= b:
                        end = max(0.0, min(gap, ub + br["dir"] * gap * br["len"]))
                        bp = QPainterPath()
                        n2 = max(5, int(abs(end - ub) / 5))
                        base_v = pos(ub)
                        for i in range(n2 + 1):
                            u = ub + (end - ub) * i / n2
                            o = br["sign"] * abs(u - ub) * br["slope"] + amp * br["amp"] * math.sin(2 * math.pi * (u - ub) / br["lam"] - x["w1"] * t * 1.3 + x["phi"]) * (i / n2)
                            px, py = seam.xy(u, clampv(base_v + o))
                            bp.moveTo(px, py) if i == 0 else bp.lineTo(px, py)
                        glow_stroke(p, bp, g, m, c, 0.6 * w, al * 0.7 * (0.4 + 0.6 * s))
        self.paint_flickers(p, f)
        self.paint_waves(p, f)

    def paint_waves(self, p: QPainter, f: Field) -> None:
        for w in f.waves:
            seam = w.seam
            half = seam.length / 2 + 30
            self.seam_flash(p, w, (225, 150, 255), 0.45)
            for i in range(3):
                r = ease_out(w.p) * half - i * 16
                if r <= 0:
                    continue
                al = (1 - w.p) ** 1.2 * (1 - i * 0.28)
                for sgn in (-1, 1):
                    self.pulse(p, seam, w.centre + sgn * r, 24 + 8 * i, -14, 14, self.wave_rgb, 0.75 * al)
            self.flare(p, seam.xy(0, w.centre), 60 * (0.4 + w.p), (210, 120, 255), 0.45 * (1 - w.p) ** 1.5)


# ================================================================================ 3
class SparkBridge(Effect):
    palette = ((255, 120, 20), (255, 190, 70), (255, 250, 225))
    wave_rgb = (255, 200, 90)

    def __init__(self):
        super().__init__()
        self.arcs, self.sparks, self.crawl = [], [], []
        self.clock, self.next_spawn, self.next_crawl = 0.0, 0.0, 0.0

    @staticmethod
    def new_arc(seam) -> dict:
        r = random.random()
        if r < 0.5:
            span, life, n = random.uniform(0, 20), random.triangular(0.08, 0.7, 0.22), random.randint(8, 13)
        elif r < 0.82:
            span, life, n = random.uniform(30, 100), random.triangular(0.07, 0.45, 0.16), random.randint(12, 20)
        else:
            span, life, n = random.uniform(120, 300), random.triangular(0.05, 0.28, 0.1), random.randint(22, 34)
        span = min(span, max(0.0, seam.length - 16))
        lo, hi = seam.v0 + 6 + span / 2, seam.v1 - 6 - span / 2
        v = random.uniform(lo, hi) if hi > lo else (seam.v0 + seam.v1) / 2
        rough = random.uniform(0.16, 0.3) if span < 100 else random.uniform(0.1, 0.17)
        a, b = Bolt(n, rough, 1, random.choice((0, 1, 1, 2, 3)) if span < 100 else random.choice((1, 2, 3, 4)), True), Bolt(max(8, n // 2), rough, 1, random.choice((0, 1, 2)), True)
        a.mix = b.mix = random.uniform(0.4, 0.8)                         # only part of the shape is re-rolled each time: crisp, but not a nervous flicker
        return {"v": v, "wob": random.choice((-1, 1)) * max(6.0, span), "age": 0.0, "life": life, "a": a, "b": b, "ka": random.uniform(0.4, 1.6), "thr": random.uniform(0.55, 0.95),
                "width": random.uniform(0.5, 1.6), "bright": random.uniform(0.4, 1.0), "period": random.uniform(1 / 28, 1 / 10), "acc": 0.0, "rough": random.uniform(0.9, 1.4)}

    def step(self, dt: float, f: Field) -> None:
        super().step(dt, f)
        s, seam = f.strength, f.seam
        self.clock += dt
        for a in self.arcs:
            a["age"] += dt
            a["acc"] += dt
            if a["acc"] >= a["period"]:
                a["acc"], a["period"] = 0.0, random.uniform(1 / 28, 1 / 10)
                a["a"].tick(0.04)
                a["b"].tick(0.04)
        self.arcs = [a for a in self.arcs if a["age"] < a["life"]]
        if seam is not None and s > 0.04:
            want = 2 + int(s * f.density * 2.6)
            if len(self.arcs) < want and self.clock >= self.next_spawn:
                self.arcs.append(self.new_arc(seam))
                self.next_spawn = self.clock + (0.0 if random.random() < 0.28 else random.expovariate(1 / 0.07))
            surge = 0.65 + 0.35 * math.sin(self.clock * 1.3) * math.sin(self.clock * 0.7 + 1)     # sparks come in waves, never at a steady rate
            if self.arcs and random.random() < dt * 60 * s * f.density * surge and len(self.sparks) < 120:
                a = random.choice(self.arcs)
                self.add_spark(seam.xy(random.uniform(2, max(3, seam.gap - 2)), a["v"] + random.uniform(-0.4, 0.4) * abs(a["wob"])))
            if len(self.crawl) < (1 + int(3 * s)) and self.clock >= self.next_crawl:
                self.crawl.append({"edge": random.choice((0, 1)), "pos": random.uniform(seam.v0, seam.v1), "sp": random.choice((-1, 1)) * random.uniform(60, 260), "len": random.uniform(10, 60),
                                   "age": 0.0, "life": random.uniform(0.15, 0.9), "bright": random.uniform(0.4, 1.0), "jit": random.uniform(0.8, 2.2)})
                self.next_crawl = self.clock + random.expovariate(1 / 0.15)
        for w in f.waves:
            if not getattr(w, "sparked", False):
                w.sparked = True
                cx, cy = w.seam.xy(0, w.centre)
                for _ in range(56):
                    sp = random.choice((random.uniform(80, 220), random.uniform(160, 420)))
                    dirv = random.choice((-1, 1))
                    vx, vy = (dirv * sp, random.gauss(0, 70)) if w.seam.horizontal else (random.gauss(0, 70), dirv * sp)
                    self.add_spark((cx + random.gauss(0, 4), cy + random.gauss(0, 4)), (vx, vy))
        for sp in self.sparks:
            sp[0] += sp[2] * dt
            sp[1] += sp[3] * dt
            drag = math.exp(-dt * sp[7])
            sp[2] *= drag
            sp[3] = sp[3] * drag + sp[8] * dt
            sp[4] += dt
        self.sparks = [sp for sp in self.sparks if sp[4] < sp[5]]
        for cr in self.crawl:
            cr["age"] += dt
            cr["pos"] += cr["sp"] * dt
            if seam is not None:
                if not (seam.v0 <= cr["pos"] <= seam.v1 - cr["len"]):
                    cr["pos"] = random.uniform(seam.v0, max(seam.v0 + 1, seam.v1 - cr["len"]))      # hops to a new place, like St. Elmo's fire
                    cr["sp"] = random.choice((-1, 1)) * random.uniform(60, 260)
        self.crawl = [c for c in self.crawl if c["age"] < c["life"]]

    def add_spark(self, pt: tuple, vel: tuple | None = None) -> None:
        """Three kinds: fine fast sparks, slow bigger embers that sink, and long fast streaks. Each with its own speed, size and life."""
        kind = random.random()
        if vel is None:
            ang = random.uniform(0, 6.283)
            sp = random.uniform(40, 150) if kind < 0.6 else (random.uniform(10, 50) if kind < 0.85 else random.uniform(200, 420))
            vel = (math.cos(ang) * sp, math.sin(ang) * sp)
        if kind < 0.6:
            size, life, drag, grav, tail = random.uniform(0.9, 1.6), random.uniform(0.25, 0.7), 3.0, 0.0, 0.03
        elif kind < 0.85:
            size, life, drag, grav, tail = random.uniform(1.8, 3.0), random.uniform(0.6, 1.3), 1.2, 40.0, 0.012
        else:
            size, life, drag, grav, tail = random.uniform(0.8, 1.2), random.uniform(0.12, 0.3), 4.0, 0.0, 0.05
        self.sparks.append([pt[0], pt[1], vel[0], vel[1], 0.0, life, size, drag, grav, tail])

    def paint(self, p: QPainter, f: Field) -> None:
        seam, s = f.seam, f.strength
        g, m, c = self.colors(f.dark)
        if seam is not None:
            self.aura(p, f, (255, 150, 40), s)
            self.rim(p, f, (255, 200, 90), s)
            gap = seam.gap
            conn = smooth(0.04, 0.75, s)
            for a in self.arcs:
                k = min(1.0, a["age"] / a["life"])
                al = math.sin(math.pi * k ** 0.7) ** 0.5 * a["bright"] * (0.9 + 0.1 * math.sin(f.t * 9 + a["period"] * 100))
                v = max(seam.v0 + 2, min(seam.v1 - 2, a["v"]))
                w = a["width"]
                if gap < 5:
                    a0, a1 = seam.xy(-8, v), seam.xy(8, v + a["wob"] * 0.3)
                    glow_stroke(p, a["a"].path(a0, a1, 1.5, False), g, m, c, 0.9 * w, al * min(1.0, f.burst * 1.4))
                    continue
                (a0, a1), (b0, b1), met = self.stubs(seam, v, conn, max(-40.0, min(40.0, a["wob"])), gap, a["ka"])
                if met and conn > a["thr"]:
                    q0, q1 = seam.xy(-3, v - a["wob"] / 2), seam.xy(gap + 3, v + a["wob"] / 2)
                    length = math.hypot(gap + 6, a["wob"])
                    amp = min(a["rough"], max(5.0, gap * 0.42) / (length * a["a"].rough))
                    glow_stroke(p, a["a"].path(q0, q1, amp), g, m, c, w, al)
                    self.flare(p, q0, 6 + 5 * w, (255, 220, 140), 0.5 * al)
                    self.flare(p, q1, 6 + 5 * w, (255, 220, 140), 0.5 * al)
                    continue
                glow_stroke(p, a["a"].path(a0, a1), g, m, c, w, al)
                glow_stroke(p, a["b"].path(b0, b1), g, m, c, w * 0.85, al * 0.9)
                for tip in (a1, b1):
                    self.flare(p, tip, 5 + 3 * w, (255, 220, 140), 0.5 * al)
            for cr in self.crawl:                                           # bright dashes running along the facing edges
                u = 0.0 if cr["edge"] == 0 else gap
                k = min(1.0, cr["age"] / cr["life"])
                al = math.sin(math.pi * k) * cr["bright"] * min(1.0, s * 1.6)
                pts = [seam.xy(u + random.uniform(-cr["jit"], cr["jit"]), cr["pos"] + cr["len"] * i / 7) for i in range(8)]
                path = QPainterPath(QPointF(*pts[0]))
                for q in pts[1:]:
                    path.lineTo(*q)
                glow_stroke(p, path, g, m, c, 0.8, al)
        pen = QPen()
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        for sp in self.sparks:                                              # flying sparks with a tail
            k = 1 - sp[4] / sp[5]
            pen.setColor(col((255, 215, 120) if k > 0.4 else (255, 140, 40), k))
            pen.setWidthF(sp[6] * (0.5 + 0.5 * k))
            p.setPen(pen)
            p.drawLine(QPointF(sp[0], sp[1]), QPointF(sp[0] - sp[2] * sp[9], sp[1] - sp[3] * sp[9]))
        self.paint_flickers(p, f)
        for w in f.waves:
            sm = w.seam
            half = sm.length / 2 + 24
            r = ease_out(w.p) * half
            al = (1 - w.p) ** 1.4
            ctr = sm.xy(0, w.centre)
            p.setPen(QPen(col((255, 215, 130), 0.9 * al), 2.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            rv, ru = r, max(6.0, r * 0.28)
            ex, ey = (rv, ru) if sm.horizontal else (ru, rv)
            p.drawEllipse(QPointF(*ctr), ex, ey)
            p.setPen(QPen(col((255, 150, 40), 0.5 * al), 5))
            p.drawEllipse(QPointF(*ctr), ex * 0.92, ey * 0.92)
            self.seam_flash(p, w, (255, 235, 180), 0.55)
            for sgn in (-1, 1):
                self.pulse(p, sm, w.centre + sgn * r, 24, -14, 14, (255, 245, 215), 1.0 * al)
            self.flare(p, ctr, 34 * (0.5 + w.p), (255, 230, 170), 0.8 * (1 - w.p) ** 2)


EFFECTS = (BlueArc, PlasmaCurtain, SparkBridge)
