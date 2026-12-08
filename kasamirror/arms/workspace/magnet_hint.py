# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How the user learns that Shift separates magnetic windows (MANYETIK-PENCERE-BILGI-01). Two small pieces, one text (`magnet.hint`, 15 languages):

  InfoRow       a permanent, quiet information row at the end of the Görünüm menu (KEIS info mark + the sentence, wrapped so it is never cut, in the muted text colour)
  MagnetHint    the one-time note after the very first magnetic join: a small panel over the lower part of the window that was moved, mouse-transparent (nothing is blocked), wrapped
                inside the window's width, visible for a few seconds. It replaces the earlier line in the status row, which was cut short in a narrow window and went unnoticed.
Nothing here knows how windows are linked."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QWidget

from ...ports import looks, icons, tr

ROW_WIDTH = 300            # logical pixels: the text wraps to this width in the menu
NOTE_MS = 9000
TURQUOISE = QColor(38, 205, 214)


def wrapped_height(text: str, width: int, font) -> int:
    return QFontMetrics(font).boundingRect(QRect(0, 0, width, 10000), int(Qt.TextFlag.TextWordWrap), text).height()


class InfoRow(QWidget):
    """The information row of the Görünüm menu: not clickable, no hover, wraps instead of cutting."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.mark = QLabel()
        self.mark.setFixedSize(18, 18)
        self.mark.setPixmap(icons.glyph_pixmap("info", 16, "text", self.devicePixelRatioF()))
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setFont(QApplication.font("QMenu"))
        self._dress()
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 12, 6)
        row.setSpacing(8)
        row.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(self.text, 1)
        self.refresh()

    def _dress(self) -> None:
        pal = QApplication.palette()
        pal.setColor(QPalette.ColorRole.WindowText, pal.color(QPalette.ColorRole.PlaceholderText))      # the muted colour of the look in force (contrast >= 4.5)
        self.text.setPalette(pal)
        self.mark.setPixmap(icons.glyph_pixmap("info", 16, "text", self.devicePixelRatioF()))

    def showEvent(self, event):                                      # noqa: N802 (Qt name)
        self._dress()                                                 # the menu opens in whatever theme is on now
        super().showEvent(event)

    def refresh(self) -> None:
        t = tr("magnet.hint")
        self.text.setText(t)
        inner = ROW_WIDTH - 24 - 18 - 8
        self.text.setFixedWidth(inner)
        self.text.setFixedHeight(wrapped_height(t, inner, self.text.font()) + 2)
        self.setFixedSize(ROW_WIDTH, self.text.height() + 12)


class MagnetHint(QWidget):
    """The one-time note over the window that made the first magnetic join."""

    def __init__(self):
        super().__init__(None)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self._text = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_in(self, win, ms: int = NOTE_MS) -> None:
        """Show the note in `win` (a child of it, so it moves and closes with it)."""
        self.setParent(win)
        self._text = tr("magnet.hint")
        width = max(120, min(380, win.width() - 24))
        font = QApplication.font()
        text_w = width - 28
        h = wrapped_height(self._text, text_w, font) + 20
        status = win.tab.status.height() if hasattr(win, "tab") else 0
        self.setGeometry(max(8, (win.width() - width) // 2), max(8, win.height() - status - h - 14), width, h)
        self.raise_()
        self.show()
        self._timer.start(ms)

    def paintEvent(self, _event):                                    # noqa: N802 (Qt name)
        p = QPainter(self)
        pal = QApplication.palette()
        bg = QColor(pal.color(QPalette.ColorRole.ToolTipBase))
        bg.setAlpha(238)
        p.fillRect(self.rect(), bg)
        p.fillRect(QRect(0, 0, 4, self.height()), TURQUOISE)
        p.setPen(pal.color(QPalette.ColorRole.ToolTipText))
        p.drawText(QRect(14, 0, self.width() - 22, self.height()), int(Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap), self._text)
        if looks.mechanical:
            icons.bevel(p, self.rect(), outline=True, depth=1)
        else:
            p.setPen(QColor(120, 128, 140, 140))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()
