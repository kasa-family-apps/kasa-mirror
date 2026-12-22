# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Long names: a label that shortens itself to its width (full text on hover) and a helper for tab titles."""
from __future__ import annotations

from ...ports import balloons

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QLabel, QSizePolicy


def shorten(text: str, limit: int = 26) -> str:
    """Tab titles: at most `limit` characters, ending in an ellipsis when cut."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


class ElidedLabel(QLabel):
    """Shows as much of its text as fits and the whole text in the hover balloon."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
        self.set_full_text(text)

    def set_full_text(self, text: str):
        self._full = text
        balloons.say(self, text)
        self._elide()

    def full_text(self) -> str:
        return self._full

    def resizeEvent(self, event):
        self._elide()
        super().resizeEvent(event)

    def _elide(self):
        shown = QFontMetrics(self.font()).elidedText(self._full, Qt.TextElideMode.ElideRight, max(self.contentsRect().width(), 40))   # inside any style-sheet padding
        super().setText(shown)


class WrapLabel(QLabel):
    """Shows ALL of its text, on as many lines as the width needs (used for warnings and reasons that must never be cut)."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.set_full_text(text)

    def set_full_text(self, text: str):
        self._full = text
        self.setText(text)

    def full_text(self) -> str:
        return self._full
