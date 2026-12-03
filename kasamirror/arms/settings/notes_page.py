# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Release Notes page of About (SURUM-NOTLARI-01): a fixed heading with a way back, and under it a scrolling column of cards, one per release, newest first. A card's title is the
version and, when the release is published, its date (written the way the chosen language writes dates); each item is a bold title and a detailed text. Everything is read from the program's own
language catalogues (nothing is fetched, nothing is sent; no check of what is read). Texts may hold **bold** labels and "- " list lines; they are escaped before they are shown."""
from __future__ import annotations

import html
import re

from PySide6.QtCore import QDate, QLocale, Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ...ports import icons, textsize, tr
from . import notes_data

_BOLD = re.compile(r"\*\*(.+?)\*\*")


def rich(text: str) -> str:
    """The catalogue text as safe rich text: paragraphs, "- " lines as a list, **x** as bold. Nothing else in the text is taken as markup."""
    out, items = [], []

    def close():
        if items:
            out.append("<ul style='margin-top:2px; margin-bottom:2px;'>" + "".join(f"<li style='margin-bottom:3px;'>{i}</li>" for i in items) + "</ul>")
            items.clear()

    for line in text.split("\n"):
        escaped = _BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", html.escape(line.strip(), quote=False))
        if line.startswith("- "):
            items.append(_BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", html.escape(line[2:].strip(), quote=False)))
        elif escaped:
            close()
            out.append(f"<p style='margin-top:0px; margin-bottom:5px;'>{escaped}</p>")
    close()
    return "".join(out)


class NotesPage(QWidget):
    def __init__(self, language_code, go_back):
        super().__init__()
        self.setObjectName("notespage")
        self._code = language_code
        self._go_back = go_back
        self._cards: list[tuple[QFrame, QLabel, str, str, list]] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 18, 28, 0)
        outer.setSpacing(6)
        self.back = QPushButton()
        self.back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back.clicked.connect(lambda _c=False: self._go_back())
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.back)
        row.addStretch(1)
        outer.addLayout(row)
        self.heading = QLabel()
        self.heading.setObjectName("pagetitle")
        self.heading.setWordWrap(True)
        textsize.sized(self.heading, 1.0, 9, QFont.Weight.DemiBold)
        outer.addWidget(self.heading)                                       # fixed: only what is under it scrolls
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("pagebody")
        self._lay = QVBoxLayout(body)
        self._lay.setContentsMargins(0, 8, 0, 24)
        self._lay.setSpacing(12)
        for version, date, items in notes_data.RELEASES:
            card = QFrame()
            card.setObjectName("card")
            card.setProperty("notes", True)               # the themes give the long reading text a calm, opaque ground of their own (walnut: no wood grain behind the words; light: not glaring white)
            box = QVBoxLayout(card)
            box.setContentsMargins(20, 16, 20, 18)
            box.setSpacing(8)
            title = QLabel()
            title.setObjectName("rowtitle")
            title.setWordWrap(True)
            textsize.sized(title, 1.0, 3, QFont.Weight.DemiBold)
            box.addWidget(title)
            parts = []
            for item in items:
                head = QLabel()
                head.setObjectName("rowtitle")
                head.setWordWrap(True)
                textsize.sized(head, 1.0, 1, QFont.Weight.DemiBold)
                text = QLabel()
                text.setWordWrap(True)
                text.setTextFormat(Qt.TextFormat.RichText)
                text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
                box.addWidget(head)
                box.addWidget(text)
                parts.append((head, text, item))
            self._cards.append((card, title, version, date, parts))
            self._lay.addWidget(card)
        self._lay.addStretch(1)
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)
        self.retranslate()

    def resizeEvent(self, event):                                         # noqa: N802
        side = 14 if event.size().width() < 470 else 28                   # a narrow window gives the cards the room the margins would take
        m = self.layout().contentsMargins()
        if m.left() != side:
            self.layout().setContentsMargins(side, m.top(), side, m.bottom())
        super().resizeEvent(event)

    def _date(self, iso: str) -> str:
        y, m, d = (int(x) for x in iso.split("-"))
        loc = QLocale(self._code().replace("-", "_"))
        fmt = re.sub(r"d{3,}[,،]?\s*", "", loc.dateFormat(QLocale.FormatType.LongFormat)).strip(" ,،")       # the date as the language writes it, without the weekday (a release date is not a weekday)
        return loc.toString(QDate(y, m, d), fmt)

    def retranslate(self) -> None:
        self.back.setText(tr("notes.back"))
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        self.back.setIcon(QIcon(icons.glyph_pixmap("chevron_right" if rtl else "chevron_left", 16, "text", self.devicePixelRatioF())))
        self.heading.setText(tr("settings.about_notes"))
        for _card, title, version, date, parts in self._cards:
            title.setText(tr("notes.version_date", version=version, date=self._date(date)) if date else tr("notes.version", version=version))
            for head, text, item in parts:
                head.setText(tr(notes_data.key(version, item, "title")))
                text.setText(rich(tr(notes_data.key(version, item, "body"))))

    def changeEvent(self, event):                                         # noqa: N802
        if event.type() == event.Type.LayoutDirectionChange:
            self.retranslate()
        super().changeEvent(event)
