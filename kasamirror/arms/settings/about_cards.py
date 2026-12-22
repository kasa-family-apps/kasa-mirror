# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The pieces of the About page of Settings (HAKKINDA-01, the approved design): a header card (name, version, a thin line, aligned developer / licence / copyright
lines, the engraved logo at the upper right, a second line and the Support row with its envelope and a clickable address) and cards that open something as a whole (the source
repository, the privacy policy, the licence notices): an icon, words, an arrow. Every card is a `#card` frame, so all four themes style them like the other cards, and all of them are as wide
as the page. Texts stay on their own line (never wrapped): a line that does not fit is shortened with an ellipsis and its whole text is in the tooltip. Nothing here knows an arm other
than the ones it asks through ports."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPalette, QPen
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ...host.engraving import engraved
from ...ports import balloons, icons, looks, textsize

ICON = 26                      # the icon of a card (logical pixels at 100 %)
ARROW = 18
MIN_WIDTH_FOR_LOGO = 470       # a narrower page leaves the logo out (the words keep the room)


class OneLine(QLabel):
    """A label that never wraps: when the room is too small the text is shortened with an ellipsis (the whole text stays in the tooltip). Its smallest size is small, so a narrow window
    shortens it instead of pushing the page wider."""

    def __init__(self, text: str = ""):
        super().__init__()
        self._full = ""
        self.setWordWrap(False)
        self.setAlignment(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter)      # at the reading side (the right in Arabic)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:                  # noqa: N802 (Qt name)
        self._full = text
        self._fit()

    def text_full(self) -> str:
        return self._full

    def sizeHint(self) -> QSize:                           # noqa: N802
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 2, super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:                    # noqa: N802
        return QSize(24, super().minimumSizeHint().height())

    def _fit(self) -> None:
        width = max(0, self.width() - 2)
        shown = self._full if width == 0 or self.fontMetrics().horizontalAdvance(self._full) <= width else self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, width)
        if shown != self.text():
            super().setText(shown)
        balloons.say(self, self._full if shown != self._full else "")
        self.updateGeometry()

    def resizeEvent(self, event):                          # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def changeEvent(self, event):                          # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._fit()


class AddressLabel(OneLine):
    """The Support address: a line that is clicked (or entered with Enter or Space) to write to it."""
    clicked = Signal()

    def mousePressEvent(self, event):                      # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):                        # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
            return
        super().keyPressEvent(event)


class EngravedLogo(QWidget):
    """The engraved logo of the main window's device list (the same pictures and the theme's own light on the cut), at a size that follows the text size. It only paints."""

    def __init__(self):
        super().__init__()
        self._scaled = None
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def _aspect(self) -> float:
        picture = engraved(True)
        return picture.width() / picture.height()

    def sizeHint(self) -> QSize:                           # noqa: N802
        height = round(self.fontMetrics().height() * 8.5)
        return QSize(round(height * self._aspect()), height)

    def minimumSizeHint(self) -> QSize:                    # noqa: N802
        return self.sizeHint()

    def changeEvent(self, event):                          # noqa: N802
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._scaled = None
            self.updateGeometry()
            self.update()
        super().changeEvent(event)

    def paintEvent(self, _event):                          # noqa: N802
        base = self.palette().color(QPalette.ColorRole.Base)
        dark = QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dark, dpr, base.rgb(), looks.engraving is not None)
        if self._scaled is None or self._scaled[0] != key:
            source = engraved(dark)
            if looks.engraving is not None:                  # a theme with its own light on the cut (walnut): exactly as the main window shows it
                source = looks.engraving(source)
            picture = source.scaled(max(1, round(self.width() * dpr)), max(1, round(self.height() * dpr)), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            if looks.engraving is None:                      # a plain look: the cut is made visible on the card's own colour, straight into its surface (no ground behind it)
                picture = _cut_into(picture, base)
            picture.setDevicePixelRatio(dpr)
            self._scaled = (key, picture)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(0, 0, self._scaled[1])
        painter.end()


def _cut_into(picture, base: QColor):
    """The engraved logo made for the colour of the card it is cut into. The picture holds two things: a lit edge (grey-white, in the colour channels) and a shadow (only in the alpha); here they
    are given colours taken from the card: on a dark card the lit edge is a lighter shade of it and the shadow is deep, on a light card the shadow is a darker shade of it and the lit edge is white.
    Nothing is drawn behind the picture, so the card's own surface shows through everywhere the cut does not reach."""
    image = picture.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied).copy()
    data = bytes(image.constBits())
    lit, alpha = data[2::4], data[3::4]                         # (premultiplied: the lit edge holds its own alpha in every colour channel, the shadow only in alpha)
    top_l = max(lit) or 1
    top_s = max((a - l for l, a in zip(lit, alpha)), default=1) or 1
    dark = base.lightness() < 128
    if dark:
        hi, kh = _mix(base, QColor(255, 255, 255), 0.8), 1.0
        sh, ks = _mix(base, QColor(0, 0, 0), 0.95), 1.0
    else:
        hi, kh = QColor(255, 255, 255), 1.0
        sh, ks = _mix(base, QColor(0, 0, 0), 0.8), 1.0
    out = bytearray(len(data))
    for i, (l, a) in enumerate(zip(lit, alpha)):
        if not a:
            continue
        h = min(1.0, l / top_l) * kh * 255                  # how much lit edge (0..255 of alpha)
        d = min(1.0, max(0, a - l) / top_s) * ks * 255      # how much shadow
        al = min(255.0, h + d)
        out[4 * i + 3] = round(al)
        for c, (hc, sc) in zip((2, 1, 0), ((hi.red(), sh.red()), (hi.green(), sh.green()), (hi.blue(), sh.blue()))):
            out[4 * i + c] = min(round(al), round((h * hc + d * sc) / 255))
    return QImage(bytes(out), image.width(), image.height(), image.bytesPerLine(), QImage.Format.Format_ARGB32_Premultiplied).copy()


def _mix(a: QColor, b: QColor, share: float) -> QColor:
    return QColor(round(a.red() + (b.red() - a.red()) * share), round(a.green() + (b.green() - a.green()) * share), round(a.blue() + (b.blue() - a.blue()) * share))


class IconLabel(QLabel):
    """A KEIS symbol in the colour of the text, drawn again when the theme or the screen scale changes."""

    def __init__(self, symbol: str, size: int = ICON):
        super().__init__()
        self._symbol, self._size = symbol, size
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_symbol(symbol)

    def set_symbol(self, symbol: str) -> None:
        self._symbol = symbol
        self.setPixmap(icons.glyph_pixmap(symbol, self._size, "text", self.devicePixelRatioF(), not self.isEnabled()))

    def changeEvent(self, event):                          # noqa: N802
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange, QEvent.Type.EnabledChange, QEvent.Type.ScreenChangeInternal):
            self.set_symbol(self._symbol)
        super().changeEvent(event)


class AboutHeader(QFrame):
    """The card with the name, the facts and the engraved logo, and under a line the Support row. `rows` is [(label, value)] written by the page (in the language in force)."""
    link_clicked = Signal()

    def __init__(self, name: str):
        super().__init__()
        self.setObjectName("card")
        grid = QGridLayout(self)
        grid.setContentsMargins(20, 18, 20, 18)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(6)
        self.name = OneLine(name)
        textsize.sized(self.name, 1.0, 6, QFont.Weight.DemiBold)
        self.version = OneLine()
        self.version.setObjectName("rowdesc")
        self.line1 = _line()
        grid.addWidget(self.name, 0, 0, 1, 2)
        grid.addWidget(self.version, 1, 0, 1, 2)
        grid.addWidget(self.line1, 2, 0, 1, 2)
        grid.setRowMinimumHeight(2, 12)
        self.labels: list[QLabel] = []
        self.values: list[OneLine] = []
        for i in range(3):
            label = QLabel()
            label.setObjectName("rowdesc")
            value = OneLine()
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(label, 3 + i, 0)
            grid.addWidget(value, 3 + i, 1)
            self.labels.append(label)
            self.values.append(value)
        self.logo = EngravedLogo()
        grid.addWidget(self.logo, 0, 2, 6, 1, Qt.AlignmentFlag.AlignCenter)
        grid.setColumnStretch(1, 1)
        self.line2 = _line()
        grid.addWidget(self.line2, 6, 0, 1, 3)
        grid.setRowMinimumHeight(6, 12)
        self.mail_icon = IconLabel("mail", 22)
        self.support_label = QLabel()
        self.support_label.setObjectName("rowdesc")
        support = QHBoxLayout()
        support.setContentsMargins(0, 0, 0, 0)
        support.setSpacing(12)
        support.addWidget(self.mail_icon)
        support.addWidget(self.support_label)
        support.addStretch(1)
        self.support_box = QWidget()
        self.support_box.setLayout(support)
        grid.addWidget(self.support_box, 7, 0)
        self.address = AddressLabel()
        self.address.setCursor(Qt.CursorShape.PointingHandCursor)
        self.address.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.address.clicked.connect(self.link_clicked)
        grid.addWidget(self.address, 7, 1, 1, 2)

    def set_texts(self, version: str, rows: list, support_label: str, address: str) -> None:
        self.version.setText(version)
        for (label, value), l, v in zip(rows, self.labels, self.values):
            l.setText(label)
            v.setText(value)
        self.support_label.setText(support_label)
        self.address.setText(address)
        self.address.setAccessibleName(f"{support_label}: {address}")

    def resizeEvent(self, event):                          # noqa: N802
        self.logo.setVisible(event.size().width() >= MIN_WIDTH_FOR_LOGO)
        super().resizeEvent(event)


def _line() -> QFrame:
    line = QFrame()
    line.setObjectName("sep")
    line.setFrameShape(QFrame.Shape.HLine)
    return line


class LinkCard(QFrame):
    """A card that is one button: an icon, a title (and a smaller line under it), an arrow that points the way the text reads. The whole card is clicked; Enter and Space work too."""
    activated = Signal()

    def __init__(self, symbol: str, activate):
        super().__init__()
        self.setObjectName("card")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.icon = IconLabel(symbol, ICON)
        self.title = OneLine()
        self.title.setObjectName("rowtitle")
        textsize.sized(self.title, 1.0, 1, QFont.Weight.DemiBold)
        self.sub = OneLine()
        self.sub.setObjectName("rowdesc")
        self.sub.hide()
        words = QVBoxLayout()
        words.setContentsMargins(0, 0, 0, 0)
        words.setSpacing(2)
        words.addWidget(self.title)
        words.addWidget(self.sub)
        self.arrow = IconLabel("chevron_right", ARROW)
        row = QHBoxLayout(self)
        row.setContentsMargins(20, 14, 20, 14)
        row.setSpacing(18)
        row.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(words, 1)
        row.addWidget(self.arrow, 0, Qt.AlignmentFlag.AlignVCenter)
        self.activated.connect(activate)
        self._down = False
        self._point_arrow()

    def set_texts(self, title: str, sub: str = "") -> None:
        self.title.setText(title)
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))
        self.setAccessibleName(title + (f" - {sub}" if sub else ""))

    def _point_arrow(self) -> None:
        self.arrow.set_symbol("chevron_left" if self.layoutDirection() == Qt.LayoutDirection.RightToLeft else "chevron_right")

    def changeEvent(self, event):                          # noqa: N802
        if event.type() == QEvent.Type.LayoutDirectionChange:
            self._point_arrow()
        super().changeEvent(event)

    def showEvent(self, event):                            # noqa: N802
        super().showEvent(event)
        self._point_arrow()

    def enterEvent(self, event):                           # noqa: N802
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):                           # noqa: N802
        super().leaveEvent(event)
        self.update()

    def mousePressEvent(self, event):                      # noqa: N802
        self._down = event.button() == Qt.MouseButton.LeftButton and self.isEnabled()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):                    # noqa: N802
        if self._down and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self._down = False
            self.activated.emit()
        self._down = False
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):                        # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.isEnabled():
            self.activated.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):                           # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.underMouse() and self.isEnabled():                          # the theme's own text colour, faintly: it is a button
            tint = self.palette().color(QPalette.ColorRole.WindowText)
            tint.setAlpha(22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint)
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 9, 9)
        if self.hasFocus() and self.focusPolicy() != Qt.FocusPolicy.NoFocus and not self.underMouse():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(self.palette().color(QPalette.ColorRole.Link), 2))
            p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 8, 8)
        p.end()
