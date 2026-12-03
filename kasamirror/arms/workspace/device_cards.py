# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The connected phones as a compact grid of cards (Settings > Bağlantı): icon, name, kind and connection, and the real state adb reports, with the same actions as the first
screen: "Yansıt" (or "Göster" for a phone that is mirrored already) on each card, and "Hepsini yansıt" and "Çoklu görünüm" above them when two or more phones are ready. They ask the main
window for exactly what the first screen's buttons ask for (the same handlers), then bring it to the front. Three cards to a row, two or one when the window is narrow. A name too long for its card fades out softly at the cut end and is shown whole on
hover. The list follows the device list (one phone is one card; the devices arm merges a phone that is connected twice)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QBoxLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ...ports import looks, Device, icons, texts, tr
from .picker import KIND_ICON, status_of
from .scale import notifier as text_size, px, sized

THREE_FROM, TWO_FROM = 660, 430                  # widths (logical pixels) from which three and two cards fit a row
FADE = 28                                        # the width of the soft fade at the cut end of a long name
REMOVE_KEY = 24                                  # the × key of a card and the Yenile key of the heading (a little smaller than a tool bar key)
REFRESH_MS = 900                                 # the Yenile key rests this long after a click (no pile of clicks)


class FadeLabel(QWidget):
    """One line of plain text. When it does not fit, it fades out at the cut end (no ellipsis) and the whole text is in the hover balloon."""

    def __init__(self, text: str, role: QPalette.ColorRole = QPalette.ColorRole.WindowText):
        super().__init__()
        self._role = role
        self._text = " ".join(text.split())
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def text(self) -> str:
        return self._text

    def is_cut(self) -> bool:
        return QFontMetrics(self.font()).horizontalAdvance(self._text) > self.width()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        return QSize(fm.horizontalAdvance(self._text), fm.height())

    def minimumSizeHint(self) -> QSize:
        return QSize(20, QFontMetrics(self.font()).height())

    def resizeEvent(self, event):
        self.setToolTip(self._text if self.is_cut() else "")
        super().resizeEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setFont(self.font())
        color = self.palette().color(self._role)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        if self.is_cut():                                              # the pen itself fades: no second layer, any background
            clear = QColor(color)
            clear.setAlpha(0)
            width = float(self.width())
            gradient = QLinearGradient(QPointF(0, 0), QPointF(width, 0))
            edge = min(1.0, FADE / max(width, 1.0))
            gradient.setColorAt(0.0, clear if rtl else color)
            gradient.setColorAt(edge if rtl else 1.0 - edge, color)
            gradient.setColorAt(1.0, color if rtl else clear)
            p.setPen(QPen(QBrush(gradient), 1))
        else:
            p.setPen(color)
        align = Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft
        flags = int(align | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine)
        p.drawText(QRectF(self.rect()), flags, self._text)


class CompactCard(QFrame):
    open_clicked = Signal(object)                # Device: "Yansıt" / "Göster" on this card
    remove_clicked = Signal(object)              # Device: the × at the top right (takes the card off the list; nothing is forgotten)

    def __init__(self, device: Device, is_open: bool = False):
        super().__init__()
        self.setObjectName("card")
        self.device = device
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        text, colors = status_of(device, is_open)
        dark = QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
        r, g, b = colors[0] if dark else colors[1]
        self.icon = QLabel()
        self.icon.setFixedSize(px(28), px(28))
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon.setPixmap(icons.glyph_pixmap(KIND_ICON.get(device.kind, "smartphone"), px(26), "text" if device.usable else "muted", self.devicePixelRatioF()))
        self.name = FadeLabel(device.title)
        sized(self.name, 1.0, 0, QFont.Weight.DemiBold)
        parts = [tr(f"kind.{device.kind}") if device.kind else tr("picker.generic")]
        if device.also_other_transport:
            parts.append(tr("picker.transport_both"))
        else:
            parts.append(tr("picker.transport_wifi") if device.transport == "wifi" else "USB")
        self.detail = FadeLabel("  ·  ".join(parts), QPalette.ColorRole.PlaceholderText)       # a long kind/connection fades out like a long name, never cut hard
        self.status = QLabel(text)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)                  # a long state (offline: the reason) wraps inside its pill
        self.status.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.status.setObjectName("pill")
        looks.sheet(self.status, f"font-weight: 600; color: rgb({r},{g},{b}); background: rgba({r},{g},{b},{0.20 if dark else 0.14}); border-radius: 8px; padding: 2px 8px;",
                    f"color: rgb({r},{g},{b});")
        names = QVBoxLayout()                                      # the name, and right under it the kind and the connection
        names.setSpacing(0)
        names.addWidget(self.name)
        names.addWidget(self.detail)
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        head.addLayout(names, 1)
        self.remove = icons.key_button("close", key=REMOVE_KEY, focusable=True)          # KEIS ×, top right of every card (connected and offline)
        self.remove.setToolTip(tr("devices.remove"))
        self.remove.setAccessibleName(f"{tr('devices.remove')}: {device.title}")
        self.remove.clicked.connect(lambda: self.remove_clicked.emit(self.device))
        head.addWidget(self.remove, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        lay.addLayout(head)
        self.button = QPushButton(tr("picker.show") if is_open else tr("picker.mirror"))          # the first screen's own words
        self.button.setObjectName("primary")
        self.button.setEnabled(device.usable)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(lambda: self.open_clicked.emit(self.device))
        foot = QBoxLayout(QBoxLayout.Direction.LeftToRight)         # the state at the bottom left, the action at the bottom right, in one row (one under the other when the card is too narrow for both: large text size)
        self._foot = foot
        foot.setSpacing(8)
        foot.addWidget(self.status, 0, Qt.AlignmentFlag.AlignVCenter)
        foot.addStretch(1)
        foot.addWidget(self.button)
        lay.addLayout(foot)
        self.setToolTip(device.title)
        text_size.changed.connect(self.rescale)

    def rescale(self):
        """The text size changed: the icon is sized again at the new size (the fonts follow by themselves)."""
        self.icon.setFixedSize(px(28), px(28))
        self.icon.setPixmap(icons.glyph_pixmap(KIND_ICON.get(self.device.kind, "smartphone"), px(26), "text" if self.device.usable else "muted", self.devicePixelRatioF()))
        self.updateGeometry()

    def needed_width(self) -> int:
        """The width at which the state and the action fit side by side."""
        m = self.layout().contentsMargins()
        return min(self.status.sizeHint().width(), px(120)) + self.button.sizeHint().width() + self._foot.spacing() + m.left() + m.right()

    def resizeEvent(self, event):
        side = self.width() >= self.needed_width()
        want = QBoxLayout.Direction.LeftToRight if side else QBoxLayout.Direction.TopToBottom
        if self._foot.direction() != want:
            self._foot.setDirection(want)
        super().resizeEvent(event)


class DeviceCards(QWidget):
    open_requested = Signal(object)             # Device: "Yansıt" on one card
    open_all_requested = Signal()               # "Hepsini yansıt"
    open_multi_requested = Signal()             # "Çoklu görünüm"
    remove_requested = Signal(object)           # Device: the × of one card
    refresh_requested = Signal()                # the Yenile key at the right of the heading

    def __init__(self, parent=None):
        super().__init__(parent)
        self._devices: list[Device] = []
        self._restyling = False
        self._open: set[str] = set()
        self.cards: dict[str, CompactCard] = {}
        self.columns = 3
        self.empty = QLabel()
        self.empty.setObjectName("rowdesc")
        self.empty.setWordWrap(True)
        self.open_all = QPushButton()
        self.open_all.clicked.connect(self.open_all_requested)
        self.open_multi = QPushButton()
        self.open_multi.clicked.connect(self.open_multi_requested)
        text_size.changed.connect(self.retranslate)             # a new text size: the cards and the icons are made again at the new size
        self.heading = QLabel()                                    # "Bağlı cihazlar (2)": the count is the number of cards
        self.heading.setObjectName("grouptitle")
        sized(self.heading, 1.0, 2, QFont.Weight.Bold)
        self.heading.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.refresh = icons.key_button("refresh", key=REMOVE_KEY, focusable=True)        # KEIS Yenile, right of the heading
        self.refresh.clicked.connect(self._refresh_clicked)
        self.head_row = QWidget()
        head_row = QHBoxLayout(self.head_row)
        head_row.setContentsMargins(0, 0, 0, 0)
        head_row.setSpacing(8)
        head_row.addWidget(self.heading, 1)
        head_row.addWidget(self.refresh, 0, Qt.AlignmentFlag.AlignVCenter)
        self.bar = QWidget()                                       # the two actions that mean something with two or more phones
        bar = QHBoxLayout(self.bar)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(8)
        bar.addWidget(self.open_all)
        bar.addWidget(self.open_multi)
        self._top = QGridLayout()                                  # one row: heading left, the two actions right; in a narrow window the actions go under the heading
        self._top.setContentsMargins(0, 0, 0, 0)
        self._top.setHorizontalSpacing(12)
        self._top.setVerticalSpacing(6)
        self._top.setColumnStretch(0, 1)
        self._narrow_top = False
        self._placed_columns = 0
        self._place_top()
        self._holder = QWidget()
        self._grid = QGridLayout(self._holder)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(8)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)
        outer.addLayout(self._top)
        outer.addWidget(self._holder)
        texts.changed.connect(self.retranslate)
        self.retranslate()

    def _restyle(self):
        try:
            self.retranslate()
        finally:
            self._restyling = False

    def _refresh_clicked(self):
        self.refresh.setEnabled(False)
        QTimer.singleShot(REFRESH_MS, lambda: self.refresh.setEnabled(True))
        self.refresh_requested.emit()

    def set_open(self, serials):
        """The phones that are mirrored now (their cards say 'Göster' and 'Hepsini yansıt' counts only the others)."""
        self._open = set(serials)
        self.set_devices(self._devices)

    def _place_top(self):
        self._top.removeWidget(self.head_row)
        self._top.removeWidget(self.bar)
        if self._narrow_top:
            self._top.addWidget(self.head_row, 0, 0)
            self._top.addWidget(self.bar, 1, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            self._top.addWidget(self.head_row, 0, 0)
            self._top.addWidget(self.bar, 0, 1, Qt.AlignmentFlag.AlignRight)

    def _update_bar(self):
        ready = [d for d in self._devices if d.usable]
        many = len(ready) >= 2                                     # as on the first screen: with fewer than two phones these two actions mean nothing
        self.bar.setVisible(many)
        self.open_all.setEnabled(any(d.serial not in self._open for d in ready))
        self.open_multi.setEnabled(True)

    def set_devices(self, devices: list[Device]):
        """The list is short and changes rarely: the cards are written again from what the phones report now (state, connection, name)."""
        self._devices = list(devices)
        for card in self.cards.values():
            self._grid.removeWidget(card)
            card.setParent(None)
            card.deleteLater()
        self.cards = {d.serial: CompactCard(d, d.serial in self._open) for d in self._devices}
        for card in self.cards.values():
            card.open_clicked.connect(self.open_requested)
            card.remove_clicked.connect(self.remove_requested)
        self._place()
        self._update_bar()
        self.heading.setText(f"{tr('settings.devices')} ({len(self._devices)})")

    def _fit_columns(self) -> int:
        """The columns the width allows, and at most as many as leave every card wide enough for its state and action side by side (a large Windows text size needs wider cards)."""
        need = max((c.needed_width() for c in self.cards.values()), default=0)
        spacing = self._grid.horizontalSpacing()
        fit = max(1, (self.width() + spacing) // (need + spacing)) if need else 3
        return min(self.columns, fit)

    def _place(self):
        self._grid.removeWidget(self.empty)
        for card in self.cards.values():
            self._grid.removeWidget(card)
        columns = max(1, min(self._fit_columns(), len(self.cards)))        # two phones fill the row as two wide cards (not two of three)
        self._placed_columns = self._fit_columns()
        for column in range(3):
            self._grid.setColumnStretch(column, 1 if column < columns else 0)
        self.empty.setVisible(not self.cards)
        if not self.cards:
            self._grid.addWidget(self.empty, 0, 0, 1, self.columns)
        for index, card in enumerate(self.cards.values()):
            self._grid.addWidget(card, index // columns, index % columns)
            card.show()

    def resizeEvent(self, event):
        width = event.size().width()
        columns = 3 if width >= THREE_FROM else 2 if width >= TWO_FROM else 1
        if columns != self.columns:
            self.columns = columns
        if self._placed_columns != self._fit_columns():
            self._place()
        narrow = width < 440
        if narrow != self._narrow_top:
            self._narrow_top = narrow
            self._place_top()
        super().resizeEvent(event)

    def minimumSizeHint(self) -> QSize:
        return QSize(120, super().minimumSizeHint().height())             # narrow is always possible: the grid folds to fewer columns

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.ApplicationPaletteChange, QEvent.Type.PaletteChange) and not self._restyling:
            self._restyling = True
            QTimer.singleShot(0, self._restyle)                       # the state colours and every icon follow the theme (written again from the new palette)
        super().changeEvent(event)

    def retranslate(self):
        self.empty.setText(tr("settings.no_devices"))
        self.refresh.setToolTip(tr("devices.refresh"))
        self.refresh.setAccessibleName(tr("devices.refresh"))
        self.open_all.setText(tr("picker.open_all"))
        self.open_all.setToolTip(tr("picker.open_all_tip"))
        self.open_multi.setText(tr("multi.menu"))
        self.open_multi.setToolTip(tr("picker.multi_tip"))
        self.open_multi.setIcon(icons.glyph_icon("grid", px(16), "button", self.devicePixelRatioF()))
        self.set_devices(self._devices)
