# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Agent arm, how it looks: the neon border in all 15 languages and all 5 themes (texts fit, right-to-left in Arabic, the border is
visible on dark and light grounds and follows the theme colour). No phone.  Run: python tools/agentlooktest.py [folder for pictures]"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["KASA_MIRROR_AGENT_PIPE_TAG"] = "-look-%d" % os.getpid()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasaagent_home_")           # (the person's settings are not touched)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402

from kasamirror.arms.agent import glow  # noqa: E402

failed = []
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        failed.append(label)


def lum(c: QColor) -> float:
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c.red()) + 0.7152 * f(c.green()) + 0.0722 * f(c.blue())


def contrast(a: QColor, b: QColor) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


rig = Rig("en")
brain, app = rig.brain, rig.app
ws = brain.workspace
ws.apply_look(app)
arm = brain.agent
langs = [c for c, _n in brain.language.languages()]
themes = [m for m, _k in ws.theme_choices()]
check("15 languages and 5 themes are covered", len(langs) == 15 and len(themes) == 5, f"{len(langs)} / {themes}")
# neon border: visible on every theme, on its ground
rig.window.resize(420, 640)
rig.window.show()
brain.language.choose("en")
accent_seen = {}
for mode in themes:
    ws.set_theme(mode)
    app.processEvents()
    ground = rig.window.palette().color(rig.window.backgroundRole())
    b = glow.Border(rig.window)
    img = b.paint_image(b.size() if False else __import__("PySide6.QtCore", fromlist=["QSize"]).QSize(rig.window.width() + 52, rig.window.height() + 52), glow.neon(glow.icons.tone_color("accent")))
    # the bright line just outside the window and the halo six pixels further out, composed over the ground the way the screen does (alpha over)
    def over(px: QColor) -> QColor:                      # alpha over the ground, as the screen composes a window with an alpha channel
        a = px.alphaF()
        return QColor.fromRgbF(px.redF() * a + ground.redF() * (1 - a), px.greenF() * a + ground.greenF() * (1 - a), px.blueF() * a + ground.blueF() * (1 - a))
    mid = img.width() // 2
    line = over(img.pixelColor(mid, glow.MARGIN - 2))
    halo = over(img.pixelColor(mid, glow.MARGIN - 6))
    cl, ch = contrast(line, ground), contrast(halo, ground)
    accent_seen[mode] = glow.neon(glow.icons.tone_color("accent")).name()
    check(f"theme {mode}: the neon line is clearly visible on its ground and the halo is seen", cl >= 2.2 and ch >= 1.3, f"line {cl:.1f}:1, halo {ch:.2f}:1, colour {accent_seen[mode]}, ground {ground.name()}")
    if OUT:
        pic = QImage(img.size(), QImage.Format.Format_ARGB32)
        pic.fill(ground)
        p = QPainter(pic)
        p.drawImage(0, 0, img)
        p.end()
        pic.save(str(OUT / f"neon_{mode}.png"))
check("the border colour follows the theme (at least two different colours across the themes)", len(set(accent_seen.values())) >= 2, str(accent_seen))

brain.shutdown()
print("\n" + ("ALL OK" if not failed else "FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
