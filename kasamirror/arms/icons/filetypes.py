# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The pictures of file types (a folder, a picture, a video, a sound, a document, an archive, an app): the Explorer-like coloured tiles of the file window. They are file-type visuals,
not interface symbols, so they keep their own colours (file-type visuals are left out of the engraved set), but they are made HERE, in the common icon
arm, and not in the screen that shows them: no screen defines icon geometry or colours of its own."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from .tones import theme_of_app


def _canvas(size: int):
    dpr = max(1.0, QApplication.primaryScreen().devicePixelRatio() if QApplication.primaryScreen() else 1.0)
    pm = QPixmap(round(size * dpr), round(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    return pm, p


def _folder(size: int) -> QPixmap:
    pm, p = _canvas(size)
    s = size / 20.0
    p.scale(s, s)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(214, 150, 22))                                           # the back and its tab
    tab = QPainterPath()
    tab.addRoundedRect(QRectF(1.5, 3.0, 8.0, 5.0), 1.6, 1.6)
    p.drawPath(tab)
    p.drawRoundedRect(QRectF(1.5, 5.0, 17.0, 11.5), 2.0, 2.0)
    grad = QLinearGradient(0, 6.5, 0, 17.5)                                    # the front, lighter, like Explorer's yellow folder
    grad.setColorAt(0.0, QColor(255, 216, 108))
    grad.setColorAt(1.0, QColor(247, 186, 52))
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(QRectF(1.5, 6.6, 17.0, 10.4), 2.0, 2.0)
    p.end()
    return pm


def _page(p: QPainter, dark: bool):
    paper = QColor(246, 247, 250) if dark else QColor(255, 255, 255)
    edge = QColor(150, 156, 170) if dark else QColor(140, 146, 160)
    fold = QColor(206, 210, 220)
    path = QPainterPath()
    path.moveTo(4.5, 1.5)
    path.lineTo(12.2, 1.5)
    path.lineTo(16.0, 5.3)
    path.lineTo(16.0, 17.0)
    path.quadTo(16.0, 18.5, 14.5, 18.5)
    path.lineTo(5.5, 18.5)
    path.quadTo(4.0, 18.5, 4.0, 17.0)
    path.lineTo(4.0, 2.0)
    path.quadTo(4.0, 1.5, 4.5, 1.5)
    p.setPen(QPen(edge, 0.9))
    p.setBrush(paper)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fold)
    corner = QPainterPath()
    corner.moveTo(12.2, 1.5)
    corner.lineTo(12.2, 4.3)
    corner.quadTo(12.2, 5.3, 13.2, 5.3)
    corner.lineTo(16.0, 5.3)
    corner.closeSubpath()
    p.drawPath(corner)


def _file(size: int, kind: str, dark: bool) -> QPixmap:
    pm, p = _canvas(size)
    s = size / 20.0
    p.scale(s, s)
    _page(p, dark)
    p.setPen(Qt.PenStyle.NoPen)
    if kind == "image":
        p.setBrush(QColor(66, 133, 244))
        p.drawRoundedRect(QRectF(6.0, 8.0, 8.0, 7.5), 1.0, 1.0)
        p.setBrush(QColor(255, 255, 255))
        mountain = QPainterPath()
        mountain.moveTo(6.4, 15.2)
        mountain.lineTo(9.2, 11.2)
        mountain.lineTo(11.0, 13.4)
        mountain.lineTo(12.0, 12.2)
        mountain.lineTo(13.6, 15.2)
        mountain.closeSubpath()
        p.drawPath(mountain)
        p.drawEllipse(QPointF(11.8, 10.2), 0.9, 0.9)
    elif kind == "video":
        p.setBrush(QColor(224, 74, 62))
        p.drawRoundedRect(QRectF(6.0, 8.0, 8.0, 7.5), 1.2, 1.2)
        p.setBrush(QColor(255, 255, 255))
        play = QPainterPath()
        play.moveTo(8.9, 9.7)
        play.lineTo(12.0, 11.75)
        play.lineTo(8.9, 13.8)
        play.closeSubpath()
        p.drawPath(play)
    elif kind == "audio":
        p.setBrush(QColor(150, 90, 190))
        p.drawEllipse(QPointF(8.6, 14.0), 1.8, 1.4)
        p.drawRect(QRectF(9.9, 8.0, 0.9, 6.0))
        flag = QPainterPath()
        flag.moveTo(10.8, 8.0)
        flag.quadTo(13.6, 8.6, 13.0, 11.4)
        flag.quadTo(12.4, 9.8, 10.8, 9.6)
        flag.closeSubpath()
        p.drawPath(flag)
    elif kind == "doc":
        p.setBrush(QColor(86, 120, 190))
        for y in (8.2, 10.4, 12.6, 14.8):
            p.drawRoundedRect(QRectF(6.2, y, 7.6 if y < 14 else 5.0, 1.1), 0.5, 0.5)
    elif kind == "archive":
        p.setBrush(QColor(224, 160, 40))
        p.drawRoundedRect(QRectF(8.6, 2.6, 2.8, 15.0), 0.5, 0.5)
        p.setBrush(QColor(255, 255, 255))
        for y in (3.6, 6.0, 8.4, 10.8):
            p.drawRect(QRectF(9.2, y, 1.6, 1.0))
    elif kind == "apk":
        p.setBrush(QColor(56, 190, 118))
        p.drawRoundedRect(QRectF(6.0, 8.4, 8.0, 7.0), 1.4, 1.4)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QPointF(8.4, 11.4), 0.7, 0.7)
        p.drawEllipse(QPointF(11.6, 11.4), 0.7, 0.7)
    p.end()
    return pm


def _icon(pixmap: QPixmap) -> QIcon:
    """The same picture in every state: a selected row must not tint the folder or the file (Qt does that to a plain icon)."""
    icon = QIcon()
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Selected, QIcon.Mode.Active):
        icon.addPixmap(pixmap, mode)
    return icon


_cache: dict = {}


def _get(key, make):
    if key not in _cache:
        if len(_cache) > 200:
            _cache.clear()
        _cache[key] = make()
    return _cache[key]


def folder_icon(size: int) -> QIcon:
    return _get(("dir", size), lambda: _icon(_folder(size)))


def file_icon(kind: str, size: int) -> QIcon:
    dark = theme_of_app() == "dark"
    return _get((kind, dark, size), lambda: _icon(_file(size, kind, dark)))


def clear_cache() -> None:
    _cache.clear()
