# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""MANYETIK-EFEKT-01 visual prototype: the stand-alone preview. Two real draggable windows, a click-through overlay that draws the live effect over them, and a control
window to pick one of the three effects and try it again and again. NOT part of the application: nothing here is imported by kasamirror, nothing of the app is changed.

    python tools/magnetfxpreview.py            the interactive preview
    python tools/magnetfxpreview.py --bench    scripted approach/join/separation per effect; prints frame cost (offscreen, no screen needed)"""
from __future__ import annotations

import math
import sys
import time

from PySide6.QtCore import QEasingCurve, QPoint, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QRadioButton, QSlider, QVBoxLayout, QWidget)

from kasamirror.arms.magnetfx.field import Field, pull
from kasamirror.arms.magnetfx.sound import NAMES, AudioOut, Synth
from kasamirror.arms.magnetfx.styles import EFFECTS

# The preview's own texts (the application takes its texts from the language catalogues).
VISUAL = (("Mavi Ark", "Dallanan, gerçekçi şimşek arkları. Beyaz-mavi, keskin; birleşmede sert beyaz bir parlama ve iki yöne koşan keskin dalga."),
          ("Plazma Perdesi", "Akışkan, ince mor-pembe filamentler; her biri kendi boyunda ve hızında salınır, kimi dallanır. Birleşmede yumuşak, yayılan dalgalar."),
          ("Kıvılcım Köprüsü", "Keskin kehribar zikzak arklar, irili ufaklı kıvılcımlar ve kenarlarda gezinen parlak çizgiler. Birleşmede ezilmiş şok halkası ve kıvılcım patlaması."))
BLURBS = ("Derin, tok ve zarif elektrik enerjisi: alçak uğultu, yaklaştıkça yükselen ton, birleşmede yumuşak 'tok' vuruş.",
          "Doğal elektrik çıtırtıları: yaklaştıkça sıklaşan çıtırtılar, birleşmede kısa çıtırtı kümesi ve yumuşak vuruş.",
          "Akıcı, fütüristik enerji: süzülen iki tonlu uğultu, birleşmede yükselen parlak süpürme ve tatmin edici kapanış.")

MARGIN = 80
INSET = 14          # the glow may bleed this far INTO a window; the phone picture stays clear


class Panel(QWidget):
    """A stand-in for a phone window: draggable anywhere, a placeholder picture inside."""

    def __init__(self, title: str, size: tuple, engine):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.title, self.engine, self._grab = title, engine, None
        self.setFixedSize(*size)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def paintEvent(self, _e):                                        # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark = self.engine.field.dark
        r = QRectF(self.rect())
        bg = QLinearGradient(0, 0, 0, r.height())
        bg.setColorAt(0, QColor(58, 63, 72) if dark else QColor(244, 246, 249))
        bg.setColorAt(1, QColor(34, 37, 44) if dark else QColor(222, 226, 232))
        p.fillRect(r, bg)
        screen = r.adjusted(10, 40, -10, -12)
        sg = QLinearGradient(0, screen.top(), 0, screen.bottom())
        sg.setColorAt(0, QColor(24, 60, 92) if dark else QColor(120, 170, 215))
        sg.setColorAt(1, QColor(14, 22, 40) if dark else QColor(190, 205, 230))
        p.fillRect(screen, sg)
        for i in range(7):                                           # a made-up app picture so the clear screen area is visible
            y = screen.top() + 26 + i * 54
            p.fillRect(QRectF(screen.left() + 16, y, screen.width() - 32, 38), QColor(255, 255, 255, 34 if dark else 90))
            p.fillRect(QRectF(screen.left() + 26, y + 12, 38, 14), QColor(80, 190, 200, 200))
        p.setPen(QColor(220, 226, 235) if dark else QColor(40, 46, 56))
        p.drawText(QRectF(14, 6, r.width() - 28, 30), int(Qt.AlignmentFlag.AlignVCenter), self.title)
        p.setPen(QColor(100, 110, 124) if dark else QColor(150, 158, 170))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()

    def mousePressEvent(self, e):                                    # noqa: N802
        self._grab = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):                                     # noqa: N802
        if self._grab is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.engine.drag_to(self, e.globalPosition().toPoint() - self._grab)

    def mouseReleaseEvent(self, _e):                                 # noqa: N802
        self._grab = None

    def moveEvent(self, e):                                          # noqa: N802
        super().moveEvent(e)
        self.engine.wake()


class Overlay(QWidget):
    """Click-through, transparent, always over the two windows; shown only while there is something to draw."""

    def __init__(self, engine):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.engine = engine
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _e):                                        # noqa: N802
        t0 = time.perf_counter()
        p = QPainter(self)
        self.engine.draw(p, self.geometry().topLeft())
        p.end()
        self.engine.note_paint(time.perf_counter() - t0)


class Engine:
    def __init__(self, offscreen: bool = False):
        self.field = Field()
        self.effects = [E() for E in EFFECTS]
        self.index = 0
        self.a = Panel("Telefon A", (300, 560), self)
        self.b = Panel("Telefon B", (260, 440), self)
        self.overlay = Overlay(self)
        self.offscreen = offscreen
        self.timer = QTimer()
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(8)                                    # frames are paced by the screen: update() is coalesced
        self.timer.timeout.connect(self.tick)
        self.last = time.perf_counter()
        self.last_move = 0.0
        self.paints, self.paint_s, self.t_start = 0, 0.0, 0.0
        self.paint_ms, self.fps = 0.0, 0.0
        self._frame_t = []
        self.anims = []
        self.visual_on, self.sound_on = True, True
        self.synth = Synth()
        self.synth.gain = 0.5
        self.audio = None if offscreen else AudioOut(self.synth)

    @property
    def effect(self):
        return self.effects[self.index]

    def rects(self) -> tuple:
        return tuple((w.x(), w.y(), w.x() + w.width(), w.y() + w.height()) for w in (self.a, self.b))

    # -- interaction ---------------------------------------------------------------
    def drag_to(self, win: Panel, pos: QPoint) -> None:
        other = self.b if win is self.a else self.a
        o = (other.x(), other.y(), other.x() + other.width(), other.y() + other.height())
        mv = (pos.x(), pos.y(), pos.x() + win.width(), pos.y() + win.height())
        dx, dy = pull(mv, o)
        win.move(pos.x() + round(dx), pos.y() + round(dy))
        self.wake()

    def wake(self) -> None:
        self.last_move = time.perf_counter()
        if not self.timer.isActive():
            self.last = time.perf_counter()
            self.timer.start()

    def animate(self, win: Panel, to: QPoint, ms: int, curve=QEasingCurve.Type.InOutCubic) -> None:
        a = QVariantAnimation()
        a.setDuration(ms)
        a.setStartValue(win.pos())
        a.setEndValue(to)
        a.setEasingCurve(curve)
        a.valueChanged.connect(lambda v: self.drag_to(win, v))
        a.finished.connect(lambda: self.anims.remove(a) if a in self.anims else None)
        self.anims.append(a)
        a.start()

    def approach(self) -> None:
        a, b = self.a, self.b
        y = max(a.y() + 40, min(b.y(), a.y() + a.height() - b.height() - 40)) if a.height() > b.height() else b.y()
        if b.x() < a.x() + a.width() + 140 or b.x() > a.x() + a.width() + 700:
            b.move(a.x() + a.width() + 360, y)
        self.animate(b, QPoint(a.x() + a.width(), y), 1700)

    def separate(self) -> None:
        self.animate(self.b, QPoint(self.b.x() + 300, self.b.y()), 1000, QEasingCurve.Type.InQuad)

    def reset(self, screen_rect=None) -> None:
        r = screen_rect or QApplication.primaryScreen().availableGeometry()
        cx, cy = r.center().x(), r.center().y()
        self.a.move(cx - 330, cy - 280)
        self.b.move(cx + 120, cy - 200)
        self.wake()

    # -- frame ---------------------------------------------------------------------
    def tick(self) -> None:
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        self.advance(dt)
        busy = self.field.alive() or now - self.last_move < 0.4 or self.anims
        if self.visual_on and (self.field.alive() or self.effect_busy()):
            r = self.union()
            if self.overlay.geometry() != r:
                self.overlay.setGeometry(r)
            if not self.overlay.isVisible():
                self.overlay.show()
            self.overlay.update()
        elif self.overlay.isVisible():
            self.overlay.hide()
        if not busy and not self.effect_busy():
            self.synth.update(0.0)
            self.timer.stop()
            self.paints, self.paint_s, self.t_start = 0, 0.0, 0.0

    def advance(self, dt: float) -> None:
        a, b = self.rects()
        self.field.step(dt, a, b)
        if self.visual_on:
            self.effect.step(dt, self.field)
        self.synth.update(self.field.level if self.sound_on else 0.0)         # the hum follows the same pull the picture draws
        for w in self.field.waves:
            if not getattr(w, "sounded", False):                              # the join sound starts in the same step that starts the wave
                w.sounded = True
                if self.sound_on:
                    self.synth.trigger_join()

    def effect_busy(self) -> bool:
        e = self.effect
        return bool(getattr(e, "sparks", None) or e.flick.items or getattr(e, "bolts", None) or getattr(e, "arcs", None))

    def union(self):
        a, b = self.a.geometry(), self.b.geometry()
        return a.united(b).adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)

    def draw(self, p: QPainter, origin: QPoint) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(-origin.x(), -origin.y())
        full = QPainterPath()
        full.addRect(QRectF(origin.x() - 5, origin.y() - 5, 5000, 5000))
        for r in self.field.rects:                                   # keep the phone pictures clear: glow only bleeds INSET px into a window
            hole = QPainterPath()
            hole.addRect(QRectF(r[0] + INSET, r[1] + INSET, r[2] - r[0] - 2 * INSET, r[3] - r[1] - 2 * INSET))
            full = full.subtracted(hole)
        p.setClipPath(full)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        self.effect.paint(p, self.field)

    def note_paint(self, seconds: float) -> None:
        now = time.perf_counter()
        self.paints += 1
        self.paint_s += seconds
        self._frame_t.append(now)
        self._frame_t = [t for t in self._frame_t if now - t <= 1.0]
        self.fps = len(self._frame_t)
        self.paint_ms = self.paint_s / self.paints * 1000

    def select(self, i: int) -> None:
        self.index = i
        self.paints, self.paint_s = 0, 0.0
        self.wake()


class Control(QWidget):
    def __init__(self, engine: Engine):
        super().__init__()
        self.engine = engine
        self.setWindowTitle("KASA Magnetic Pulse - Görsel Prototip (MANYETIK-EFEKT-01)")
        lay = QVBoxLayout(self)
        head = QLabel("<b>Üç canlı elektrik efekti</b><br>Telefon A ve B pencerelerini fareyle sürükleyin: yaklaştırın, birleştirin (yapışır), ayırın (uzaklaşırken söner).")
        head.setWordWrap(True)
        lay.addWidget(head)
        self.group = QButtonGroup(self)
        for i, (vname, vblurb) in enumerate(VISUAL):
            rb = QRadioButton(f"{i + 1}. {vname}")
            rb.setStyleSheet("font-weight:600;")
            self.group.addButton(rb, i)
            lay.addWidget(rb)
            d = QLabel(vblurb)
            d.setWordWrap(True)
            d.setStyleSheet("margin-left:22px;color:gray;")
            lay.addWidget(d)
            if i == 0:
                rb.setChecked(True)
        self.group.idClicked.connect(self.on_pick)
        lay.addSpacing(6)
        lay.addWidget(QLabel("<b>Ses karakteri</b> (görselden bağımsız seçilir)"))
        self.sgroup = QButtonGroup(self)
        for i, n in enumerate(NAMES):
            rb = QRadioButton(f"{i + 1}. {n}")
            rb.setStyleSheet("font-weight:600;")
            self.sgroup.addButton(rb, i)
            lay.addWidget(rb)
            d = QLabel(BLURBS[i])
            d.setWordWrap(True)
            d.setStyleSheet("margin-left:22px;color:gray;")
            lay.addWidget(d)
            if i == 0:
                rb.setChecked(True)
        self.sgroup.idClicked.connect(lambda i: engine.synth.set_profile(i))
        row = QHBoxLayout()
        self.vis = QCheckBox("Görsel efekt")
        self.vis.setChecked(True)
        self.vis.toggled.connect(lambda v: setattr(engine, "visual_on", v))
        self.snd = QCheckBox("Ses efekti")
        self.snd.setChecked(True)
        self.snd.toggled.connect(self.on_sound)
        row.addWidget(self.vis)
        row.addWidget(self.snd)
        row.addWidget(QLabel("Ses seviyesi"))
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(50)
        self.vol.valueChanged.connect(lambda v: setattr(engine.synth, "gain", v / 100))
        row.addWidget(self.vol)
        lay.addLayout(row)
        test = QPushButton("Birleşme sesini dinle")
        test.clicked.connect(lambda: engine.synth.trigger_join() if engine.sound_on else None)
        lay.addWidget(test)
        row = QHBoxLayout()
        row.addWidget(QLabel("Yoğunluk"))
        self.dens = QSlider(Qt.Orientation.Horizontal)
        self.dens.setRange(30, 160)
        self.dens.setValue(100)
        self.dens.valueChanged.connect(lambda v: setattr(engine.field, "density", v / 100))
        row.addWidget(self.dens)
        lay.addLayout(row)
        self.edges = QCheckBox("Diğer kenarlarda hafif kıpırtılar")
        self.edges.setChecked(True)
        self.edges.toggled.connect(lambda v: setattr(engine.field, "edges", v))
        lay.addWidget(self.edges)
        self.theme = QComboBox()
        self.theme.addItems(["Koyu pencere", "Açık pencere"])
        self.theme.currentIndexChanged.connect(self.on_theme)
        lay.addWidget(self.theme)
        row = QHBoxLayout()
        for text, fn in (("Otomatik birleştir", engine.approach), ("Ayır", engine.separate), ("Pencereleri sıfırla", engine.reset)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        lay.addLayout(row)
        self.stats = QLabel("")
        self.stats.setStyleSheet("color:gray;")
        lay.addWidget(self.stats)
        self.setFixedWidth(400)
        t = QTimer(self)
        t.timeout.connect(self.refresh)
        t.start(500)

    def on_sound(self, v: bool) -> None:
        self.engine.sound_on = v
        self.engine.synth.muted = not v
        self.engine.wake()

    def on_pick(self, i: int) -> None:
        self.engine.select(i)

    def on_theme(self, i: int) -> None:
        self.engine.field.dark = i == 0
        self.engine.a.update()
        self.engine.b.update()
        self.engine.wake()

    def refresh(self) -> None:
        e = self.engine
        if e.timer.isActive() and e.paints:
            msg = f"Ölçüm (yalnız efekt çizilirken): {e.fps} kare/sn · çizim ort. {e.paint_ms:.2f} ms"
        else:
            msg = "Boşta: zamanlayıcı durdu, efekt penceresi gizli (CPU ≈ 0)."
        if e.audio is not None and not e.audio.ok:
            msg += f" · SES YOK: {e.audio.error}"
        self.stats.setText(msg)

    def closeEvent(self, ev):                                        # noqa: N802
        QApplication.quit()
        super().closeEvent(ev)


def run_preview() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    eng = Engine()
    ctl = Control(eng)
    scr = app.primaryScreen().availableGeometry()
    ctl.move(scr.left() + 30, scr.top() + 60)
    ctl.show()
    eng.reset(scr)
    eng.a.show()
    eng.b.show()
    if "--demo" in sys.argv:                                          # used only to check the live overlay on a real screen
        QTimer.singleShot(1200, eng.approach)
    return app.exec()


def run_bench() -> int:
    """Scripted approach (3 s) -> join -> linger -> separation, at a fixed 60 steps/s. Measures step + paint into an image the size of the overlay."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication(sys.argv)
    eng = Engine(offscreen=True)
    eng.a.move(400, 200)
    for idx, e in enumerate(eng.effects):
        eng.select(idx)
        eng.field = Field()
        eng.b.move(400 + 300 + 360, 260)
        dt = 1 / 60
        times, peak = [], 0
        cpu0 = time.process_time()
        script = [(0.0, 3.0, 400 + 300 + 360, 400 + 300), (3.0, 3.8, 400 + 300, 400 + 300), (3.8, 4.8, 400 + 300, 400 + 300 + 300)]
        t = 0.0
        while t < 6.2:
            for t0, t1, x0, x1 in script:
                if t0 <= t < t1:
                    k = (t - t0) / (t1 - t0)
                    k = k * k * (3 - 2 * k)
                    eng.drag_to(eng.b, QPoint(round(x0 + (x1 - x0) * k), 260))
            c0 = time.perf_counter()
            eng.advance(dt)
            if eng.field.alive() or eng.effect_busy():
                r = eng.union()
                img = QImage(r.size(), QImage.Format.Format_ARGB32_Premultiplied)
                img.fill(0)
                p = QPainter(img)
                eng.draw(p, r.topLeft())
                p.end()
                times.append((time.perf_counter() - c0) * 1000)
            peak = max(peak, len(getattr(eng.effect, "sparks", [])))
            t += dt
        cpu = time.process_time() - cpu0
        times.sort()
        n = len(times)
        print(f"{VISUAL[idx][0]:18s} drawn frames {n:4d}  step+paint ms: mean {sum(times) / n:5.2f}  p95 {times[int(n * .95)]:5.2f}  max {times[-1]:5.2f}   budget 16.67 ms   cpu {cpu:.2f}s/6.2s   image {r.width()}x{r.height()}  peak sparks {peak}")
    return 0


def main() -> int:
    return run_bench() if "--bench" in sys.argv else run_preview()
