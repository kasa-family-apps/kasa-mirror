# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The fixed field at the foot of the Devices page that leads to Settings > AI agents. It only opens that page: it connects nothing and says nothing by itself."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QBoxLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from ...ports import icons, looks, textsize, tr

ICON = 26                         # logical px at 100 %


class AgentsBar(QFrame):
    manage_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("card")                         # the look of the page's own cards, in every theme
        self.icon = QLabel()
        self.title = QLabel()
        self.title.setWordWrap(True)
        textsize.sized(self.title, 1.0, 1, QFont.Weight.DemiBold)
        self.desc = QLabel()
        looks.sheet(self.desc, "color: palette(placeholder-text);")
        self.desc.setObjectName("muted")
        self.desc.setWordWrap(True)
        self.button = QPushButton()
        self.button.setObjectName("secondary")
        self.button.setFocusPolicy(Qt.FocusPolicy.TabFocus)         # the keyboard reaches it; a mouse click leaves no focus frame behind
        self.button.clicked.connect(self.manage_requested)
        words = QVBoxLayout()
        words.setContentsMargins(0, 0, 0, 0)
        words.setSpacing(2)
        words.addWidget(self.title)
        words.addWidget(self.desc)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(12)
        head.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addLayout(words, 1)
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(14, 10, 14, 10)
        self._box.setSpacing(12)
        self._box.addLayout(head, 1)
        self._box.addWidget(self.button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.retranslate()
        self.restyle()

    def retranslate(self):
        self.title.setText(tr("settings.cat.agents"))
        self.desc.setText(tr("agents.card_desc"))
        self.button.setText(tr("agents.manage"))
        self.button.setAccessibleName(f"{self.title.text()}: {self.button.text()}")
        self._arrange()

    def restyle(self):
        side = textsize.px(ICON)
        self.icon.setFixedSize(side, side)
        self.icon.setPixmap(icons.glyph_pixmap("plug", side, "text", self.devicePixelRatioF()))
        self.button.setMinimumHeight(max(34, QFontMetrics(self.button.font()).height() + 18))
        self._arrange()

    def changeEvent(self, event):                                 # noqa: N802 (Qt name)
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.FontChange) and hasattr(self, "button"):
            QTimer.singleShot(0, self.restyle)

    def minimumSizeHint(self) -> QSize:                           # noqa: N802 (Qt name)
        return QSize(150, super().minimumSizeHint().height())

    def resizeEvent(self, event):                                 # noqa: N802 (Qt name)
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self):
        """The button beside the words while both have their room, else under them; the words wrap and get the height they need."""
        if self.width() <= 0:
            return
        words = max(QFontMetrics(self.title.font()).horizontalAdvance(self.title.text()), 150)
        below = self.width() < self.icon.width() + words + self.button.sizeHint().width() + 70
        want = QBoxLayout.Direction.TopToBottom if below else QBoxLayout.Direction.LeftToRight
        if self._box.direction() != want:
            self._box.setDirection(want)
            self._box.setAlignment(self.button, Qt.Alignment() if below else Qt.AlignmentFlag.AlignVCenter)
        for label in (self.title, self.desc):
            if label.width() > 0:
                label.setMinimumHeight(0)
                label.setMinimumHeight(label.heightForWidth(label.width()))
