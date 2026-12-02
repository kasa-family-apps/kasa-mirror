# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The surface of a KEIS key (Retro Titanium 98 character): a square key with a soft outline, a lit and a shadowed edge, an inner edge, a brushed-titanium face and the
symbol engraved into it (a lit edge under a dark groove). Five states: normal, hover, pressed (sunken), active (sunken, with a lit bar under the symbol, so a state is never colour
only) and disabled. Everything is drawn in whole device pixels, so the key is crisp at every Windows scale. Two palettes (tones.py): Windows light and Windows dark, one metal in two lights.

The approved measures at 100 % (logical pixels): key 31, symbol 20, frame 3 (1 outline + 1 lit/shadow edge + 1 inner edge), gap between keys 2, tool bar 39."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .symbols import RED, SYMBOLS
from .tones import KEY_PALETTE

KEY = 31                  # logical pixels of a key
SYMBOL_FRACTION = 0.645   # the symbol is this share of the key (20 of 31)
GAP = 2                   # between two keys
BAR = 39                  # the tool bar's height
STATES = ("normal", "hover", "pressed", "active", "disabled")

def symbol_size(n: int) -> int:
    return round(n * SYMBOL_FRACTION)


def _face_gradient(c: dict, f0: str, f1: str, f2: str, pressed: bool) -> str:
    """The key face. A metal that names a "glint" (Retro Titanium 98's brass) is lit from the top left with one soft reflection; the others keep their even top to bottom run."""
    if "glint" not in c:
        return f'<linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{f0}"/><stop offset=".5" stop-color="{f1}"/><stop offset="1" stop-color="{f2}"/></linearGradient>'
    stops = ((0, f2), (.35, f1), (.65, f1), (1, f0)) if pressed else ((0, c["glint"]), (.32, f0), (.52, c["glint"]), (.68, f1), (1, f2))
    return '<linearGradient id="f" x1="0" y1="0" x2="1" y2="1">' + "".join(f'<stop offset="{at}" stop-color="{colour}"/>' for at, colour in stops) + "</linearGradient>"


def svg_key(n: int, symbol: str, theme: str, state: str) -> str:
    """The key as an SVG of exactly n x n device pixels."""
    c = KEY_PALETTE[theme]
    pressed = state in ("pressed", "active")
    b1, b2 = max(1, round(n * 0.04)), max(1, round(n * 0.025))
    inset = 1 + b1 + b2
    hi, sh, hi2, sh2 = (c["sh"], c["hi"], c["sh2"], c["hi2"]) if pressed else (c["hi"], c["sh"], c["hi2"], c["sh2"])
    f0, f1, f2 = (c["f2"], c["f1"], c["f0"]) if pressed else (c["f0"], c["f1"], c["f2"])
    if state == "hover":
        f0, f1, f2 = c["f0"], c["f0"], c["f1"]
    glyph, edge = c["gl"], c["ge"]
    red = symbol in RED and state != "disabled"
    if red:
        glyph, edge = c["red"], c["redge"]
    if state == "disabled":
        glyph, edge = c["dis"], c["ge"]
    g = symbol_size(n)
    k = g / 24
    shift = max(1, round(n / 32)) if pressed else 0
    off = (n - g) / 2 + shift
    e = max(1, round(n / 32))
    d = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n}" height="{n}" shape-rendering="crispEdges">',
         f'<defs>{_face_gradient(c, f0, f1, f2, pressed)}</defs>',
         f'<rect width="{n}" height="{n}" fill="{c["out"]}"/>']
    o, m0 = 1, n - 2
    d.append(f'<path d="M{o} {o + m0}V{o}H{o + m0}L{o + m0 - b1} {o + b1}H{o + b1}V{o + m0 - b1}Z" fill="{hi}"/>')
    d.append(f'<path d="M{o} {o + m0}H{o + m0}V{o}L{o + m0 - b1} {o + b1}V{o + m0 - b1}H{o + b1}Z" fill="{sh}"/>')
    i2, m1 = o + b1, m0 - 2 * b1
    d.append(f'<path d="M{i2} {i2 + m1}V{i2}H{i2 + m1}L{i2 + m1 - b2} {i2 + b2}H{i2 + b2}V{i2 + m1 - b2}Z" fill="{hi2}"/>')
    d.append(f'<path d="M{i2} {i2 + m1}H{i2 + m1}V{i2}L{i2 + m1 - b2} {i2 + b2}V{i2 + m1 - b2}H{i2 + b2}Z" fill="{sh2}"/>')
    d.append(f'<rect x="{inset}" y="{inset}" width="{n - 2 * inset}" height="{n - 2 * inset}" fill="url(#f)"/>')
    d.append(f'<g shape-rendering="geometricPrecision" opacity="{".5" if state == "disabled" else "1"}" fill="none" stroke-linejoin="miter" stroke-linecap="square" '
             f'transform="translate({off} {off}) scale({k})">')
    path = SYMBOLS[symbol]
    d.append(f'<path d="{path}" stroke="{edge}" stroke-width="2.7" transform="translate({0.1 / k * e} {0.9 / k * e})"/>')
    d.append(f'<path d="{path}" stroke="{glyph}" stroke-width="2.3"/>')
    if symbol == "record":
        d.append(f'<circle cx="12" cy="12" r="4.8" fill="{glyph}" stroke="none"/>')
    elif symbol == "stop":
        d.append(f'<rect x="8" y="8" width="8" height="8" fill="{glyph}" stroke="none"/>')
    d.append("</g>")
    if state == "active":                                      # a lit bar under the symbol: the state is told by shape and light, not by colour alone
        bar_h = max(2, round(n * 0.07))
        w = round(n * 0.34)
        d.append(f'<rect x="{(n - w) // 2}" y="{n - inset - bar_h}" width="{w}" height="{bar_h}" fill="{c["led"]}"/>')
    d.append("</svg>")
    return "".join(d)


@lru_cache(maxsize=512)
def key_pixmap(n: int, dpr: float, symbol: str, theme: str, state: str) -> QPixmap:
    """The key at n x n device pixels, marked with the device pixel ratio so its logical size is n / dpr."""
    renderer = QSvgRenderer(QByteArray(svg_key(n, symbol, theme, state).encode("utf-8")))
    img = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    renderer.render(p, QRectF(0, 0, n, n))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm


def clear_cache() -> None:
    key_pixmap.cache_clear()
