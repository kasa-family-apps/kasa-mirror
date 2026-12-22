# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The small parts KASA Control Center is made of (KONTROL-MERKEZI-04): a settings row (name at the left, value at the right), a section of rows, a segmented choice, a switch, a list,
a quiet text button, groups of engraved KEIS keys that flow onto new lines, and a level. None of them knows what it is used for. Every size is asked from the font when it is needed,
every colour comes from the palette and every key from the icon arm (ports.icons), so the themes, the text size, the screen scale and long languages need no line of their own."""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPalette, QPen
from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QSlider, QVBoxLayout, QWidget

from ...ports import icons, looks


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    """`a` moved towards `b` by `t` (0..1)."""
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t), round(a.blue() + (b.blue() - a.blue()) * t))


def _px(value: int) -> int:
    return round(value * max(1.0, QApplication.font().pointSizeF() / 9.0))


def muted(label: QLabel) -> QLabel:
    looks.sheet(label, "color: palette(placeholder-text);", "color: palette(placeholder-text);")
    return label


class Rule(QWidget):
    """A one-pixel line between two rows, in the look's quiet edge colour."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(1)

    def paintEvent(self, _event):                               # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Mid))
        p.end()


class Row(QWidget):
    """One setting: its name (with an optional small symbol and an optional line under it) at the left, its control at the right. When the two do not fit side by side (a narrow window,
    a long language, large text) the control goes under the name; nothing is cut."""

    def __init__(self, control: QWidget, symbol: str = "", hint: QWidget | None = None):
        super().__init__()
        self.control, self.hint, self.symbol = control, hint, symbol
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.mark = QLabel()
        self.mark.setVisible(bool(symbol))
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)
        head.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(self.label, 1)
        self._names = QWidget()
        names = QVBoxLayout(self._names)
        names.setContentsMargins(0, 0, 0, 0)
        names.setSpacing(2)
        names.addLayout(head)
        if hint is not None:
            names.addWidget(hint, 0, Qt.AlignmentFlag.AlignLeft)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 7, 0, 7)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(6)
        self._stacked = None
        self._place(False)
        self.refresh_icon()

    def refresh_icon(self) -> None:
        if self.symbol:
            self.mark.setPixmap(icons.glyph_pixmap(self.symbol, _px(17), "text", self.devicePixelRatioF()))

    def _place(self, stacked: bool) -> None:
        if stacked == self._stacked:
            return
        self._stacked = stacked
        self._grid.removeWidget(self._names)
        self._grid.removeWidget(self.control)
        self._grid.addWidget(self._names, 0, 0)
        if stacked:
            self._grid.addWidget(self.control, 1, 0)
        else:
            self._grid.addWidget(self.control, 0, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._grid.setColumnStretch(0, 1)

    def fit(self) -> None:
        name = self.label.fontMetrics().horizontalAdvance(self.label.text()) + (_px(17) + 8 if self.symbol else 0)
        if self.hint is not None and not self.hint.isHidden():
            name = max(name, self.hint.sizeHint().width())
        self._place(self.width() < name + self.control.sizeHint().width() + 16)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        self.fit()

    def minimumSizeHint(self) -> QSize:                         # noqa: N802
        return QSize(_px(120), super().minimumSizeHint().height())


class Section(QWidget):
    """A quiet title and rows under it, each separated by a rule. A new setting is one `add` call."""

    def __init__(self):
        super().__init__()
        self.title = muted(QLabel())
        self.title.setWordWrap(True)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(0)
        self.body.addWidget(self.title)
        self.body.addSpacing(6)
        self.items: list[Row] = []

    def add(self, row: Row) -> Row:
        self.body.addWidget(Rule())
        self.body.addWidget(row)
        self.items.append(row)
        return row

    def fit(self) -> None:
        """Words or values changed: every row looks again whether its two halves still fit side by side."""
        for row in self.items:
            row.refresh_icon()
            row.fit()


class Seg(QWidget):
    """A segmented choice: one cell is picked, a click on another picks it at once (`chosen(value)`). The values are whatever the owner gives (a level, an index)."""
    chosen = Signal(object)

    def __init__(self):
        super().__init__()
        self._items: list[tuple[object, str]] = []
        self._value = None
        self._hover = -1
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def set_items(self, items, value) -> None:
        self._items, self._value = list(items), value
        self._height()
        self.updateGeometry()
        self.update()

    def set_value(self, value) -> None:
        if value != self._value:
            self._value = value
            self.update()

    def value(self):
        return self._value

    def _words(self) -> list[int]:
        """The room each cell's words need when picked (bold), so the picked cell is never cut."""
        bold = QFont(self.font())
        bold.setBold(True)
        fm = QFontMetrics(bold)
        return [fm.horizontalAdvance(t) + _px(14) for _v, t in self._items]

    def _line(self) -> int:
        return QFontMetrics(self.font()).height() + _px(12)

    def rows(self, total: float | None = None) -> list[list[int]]:
        """The cells line by line: one line when the words fit side by side, else as many as they need (a long language or a narrow window never cuts a word)."""
        total = float(self.width() - 2 if total is None else total)
        out, line, used = [], [], 0
        for i, w in enumerate(self._words()):
            if line and used + w > total:
                out.append(line)
                line, used = [], 0
            line.append(i)
            used += w
        return out + ([line] if line else [])

    def cells(self) -> list[tuple[int, QRect]]:
        """(item, its rectangle): every cell gets the room its words need and the rest of its line is shared equally; mirrored right to left."""
        inner = self.rect().adjusted(1, 1, -1, -1)
        rows, want, out = self.rows(inner.width()), self._words(), []
        if not rows:
            return out
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        tall = inner.height() / len(rows)
        for n, row in enumerate(rows):
            used = sum(want[i] for i in row)
            extra = max(0.0, inner.width() - used) / len(row)
            share = min(1.0, inner.width() / used) if used else 1.0
            edge = 0.0
            for i in row:
                w = want[i] * share + extra
                x = inner.right() + 1 - edge - w if rtl else inner.left() + edge
                out.append((i, QRect(round(x), inner.top() + round(n * tall), round(w), round(tall))))
                edge += w
        return out

    def _cell(self, pos) -> int:
        return next((i for i, r in self.cells() if r.contains(pos)), -1)

    def _height(self) -> None:
        height = max(1, len(self.rows())) * self._line() + 2
        if height != self.minimumHeight() or height != self.maximumHeight():
            self.setFixedHeight(height)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        self._height()

    def changeEvent(self, event):                               # noqa: N802
        super().changeEvent(event)
        if hasattr(self, "_items"):
            self._height()

    def sizeHint(self) -> QSize:                                # noqa: N802
        return QSize(max(sum(self._words()) + _px(8) * len(self._items), _px(80)), max(self.minimumHeight(), self._line() + 2))

    def minimumSizeHint(self) -> QSize:                         # noqa: N802
        return QSize(max(self._words(), default=_px(60)), max(self.minimumHeight(), self._line() + 2))

    def mouseMoveEvent(self, e):                                # noqa: N802
        i = self._cell(e.position().toPoint())
        if i != self._hover:
            self._hover = i
            self.update()

    def leaveEvent(self, _e):                                   # noqa: N802
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):                               # noqa: N802
        e.accept()

    def mouseReleaseEvent(self, e):                             # noqa: N802 (taken when the button is let go: what it changes may move a window)
        i = self._cell(e.position().toPoint())
        if i >= 0 and e.button() == Qt.MouseButton.LeftButton:
            self._pick(i)

    def keyPressEvent(self, e):                                 # noqa: N802
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(e.key())
        if step is None:
            return super().keyPressEvent(e)
        if self.layoutDirection() == Qt.LayoutDirection.RightToLeft:
            step = -step
        at = next((i for i, (v, _t) in enumerate(self._items) if v == self._value), -1) + step
        if 0 <= at < len(self._items):
            self._pick(at)

    def _pick(self, i: int) -> None:
        value = self._items[i][0]
        self._value = value
        self.update()
        self.chosen.emit(value)

    def paintEvent(self, _event):                               # noqa: N802
        """A sunken groove with its cells; the picked cell is a calm raised surface with a small accent line under its words, never a wide coloured fill."""
        if not self._items:
            return
        p = QPainter(self)
        pal = self.palette()
        rect = self.rect()
        p.fillRect(rect, _mix(pal.color(QPalette.ColorRole.Window), QColor(0, 0, 0), 0.22 if pal.color(QPalette.ColorRole.Window).lightness() < 128 else 0.06))
        p.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 1))
        p.drawRect(rect.adjusted(0, 0, -1, -1))
        bold = QFont(self.font())
        bold.setBold(True)
        for i, cell in self.cells():
            value, text = self._items[i]
            on = value == self._value
            if on:
                face = _mix(pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.Text), 0.18)
                if looks.mechanical:
                    icons.bevel(p, cell, False, face, False, 1)
                else:
                    p.fillRect(cell, face)
                p.fillRect(QRect(cell.left() + 5, cell.bottom() - 2, cell.width() - 10, 2), pal.color(QPalette.ColorRole.Highlight))
            elif i == self._hover:
                tint = QColor(pal.color(QPalette.ColorRole.Button))
                tint.setAlpha(80)
                p.fillRect(cell.adjusted(1, 1, -1, -1), tint)
            p.setPen(pal.color(QPalette.ColorRole.Text if on else QPalette.ColorRole.PlaceholderText))
            p.setFont(bold if on else self.font())
            p.drawText(cell.adjusted(3, 0, -3, -2), int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine), QFontMetrics(p.font()).elidedText(text, Qt.TextElideMode.ElideRight, cell.width() - 6))
        if self.hasFocus():
            p.setPen(QPen(pal.color(QPalette.ColorRole.Link), 2))
            p.drawRect(rect.adjusted(1, 1, -2, -2))
        p.end()


class Switch(QAbstractButton):
    """An on/off switch. The knob's side tells the state, not the colour alone."""
    chosen = Signal(object)                # "on" | "off"

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.clicked.connect(lambda on: self.chosen.emit("on" if on else "off"))

    def set_value(self, value: str) -> None:
        self.setChecked(value == "on")
        self.update()

    def value(self) -> str:
        return "on" if self.isChecked() else "off"

    def sizeHint(self) -> QSize:                                # noqa: N802
        return QSize(_px(42), _px(22))

    def paintEvent(self, _event):                               # noqa: N802
        p = QPainter(self)
        pal = self.palette()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        on = self.isChecked()
        p.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 1))
        p.setBrush(pal.color(QPalette.ColorRole.Highlight) if on else _mix(pal.color(QPalette.ColorRole.Window), pal.color(QPalette.ColorRole.Text), 0.12))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        right = on != (self.layoutDirection() == Qt.LayoutDirection.RightToLeft)
        x = r.right() - d - 3 if right else r.left() + 3
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.color(QPalette.ColorRole.HighlightedText) if on else pal.color(QPalette.ColorRole.Text))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(pal.color(QPalette.ColorRole.Link), 2))
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.end()


class Dropdown(QComboBox):
    """A list of styles: `chosen(value)` only when the person picks one (a value set from outside never answers back)."""
    chosen = Signal(object)

    def __init__(self):
        super().__init__()
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.activated.connect(lambda i: self.chosen.emit(self.itemData(i)))

    def set_items(self, items, value) -> None:
        items = list(items)
        if [(self.itemData(i), self.itemText(i)) for i in range(self.count())] != items:
            self.clear()
            for data, text in items:
                self.addItem(text, data)
        self.setCurrentIndex(next((i for i, (data, _t) in enumerate(items) if data == value), -1))

    def value(self):
        return self.currentData()

    def wheelEvent(self, e):                                    # noqa: N802
        e.ignore()                                              # the wheel scrolls the page, it never changes a style in passing


class Ends(QWidget):
    """One thing at the left and one at the right; when they do not fit side by side the second goes under the first (still at the right)."""

    def __init__(self, left: QWidget, right: QWidget):
        super().__init__()
        self.left, self.right = left, right
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(10)
        self._grid.setVerticalSpacing(4)
        self._stacked = None
        self._place(False)

    def _place(self, stacked: bool) -> None:
        if stacked == self._stacked:
            return
        self._stacked = stacked
        self._grid.removeWidget(self.left)
        self._grid.removeWidget(self.right)
        self._grid.addWidget(self.left, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        where = (1, 0) if stacked else (0, 1)
        self._grid.addWidget(self.right, *where, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._grid.setColumnStretch(0, 1)

    def fit(self) -> None:
        left = 0 if self.left.isHidden() else self.left.sizeHint().width()
        self._place(self.width() < left + self.right.sizeHint().width() + 16)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        self.fit()

    def minimumSizeHint(self) -> QSize:                         # noqa: N802
        return QSize(_px(120), super().minimumSizeHint().height())


class LinkButton(QAbstractButton):
    """A quiet text button (an optional KEIS symbol before the words): no face, underlined under the pointer. `danger`: in the look's own red."""

    def __init__(self, symbol: str = "", danger: bool = False):
        super().__init__()
        self.symbol, self.danger = symbol, danger
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:                                # noqa: N802
        fm = QFontMetrics(self.font())
        return QSize(fm.horizontalAdvance(self.text()) + (_px(19) if self.symbol else 0) + _px(8), max(fm.height() + _px(6), _px(22)))

    def minimumSizeHint(self) -> QSize:                         # noqa: N802
        return QSize(_px(60), self.sizeHint().height())

    def paintEvent(self, _event):                               # noqa: N802
        p = QPainter(self)
        pal = self.palette()
        color = QColor(pal.color(QPalette.ColorRole.Text))
        if self.danger:
            color = _mix(QColor(icons.metal()["red"]), color, 0.25 if pal.color(QPalette.ColorRole.Window).lightness() >= 128 else 0.45)
        if not self.isEnabled():
            color.setAlpha(100)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        r = self.rect().adjusted(_px(3), 0, -_px(3), 0)
        if self.symbol:
            size = _px(13)
            x = r.right() - size if rtl else r.left()
            pm = icons.glyph_pixmap(self.symbol, size, "text", self.devicePixelRatioF(), not self.isEnabled())
            p.drawPixmap(x, r.center().y() - size // 2, pm)
            r = r.adjusted(0 if rtl else size + _px(6), 0, -(size + _px(6)) if rtl else 0, 0)
        font = QFont(self.font())
        font.setUnderline(self.underMouse() and self.isEnabled())
        p.setFont(font)
        p.setPen(color)
        p.drawText(r, int(Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | Qt.TextFlag.TextSingleLine),
                   QFontMetrics(font).elidedText(self.text(), Qt.TextElideMode.ElideRight, r.width()))
        if self.hasFocus():
            p.setPen(QPen(pal.color(QPalette.ColorRole.Link), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()


class FlowBox(QWidget):
    """Puts its items side by side and goes to a new line when the next one does not fit (each keeps its own size)."""

    def __init__(self, gap: int = 18):
        super().__init__()
        self.items: list[QWidget] = []
        self._gap = gap
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def add(self, item: QWidget) -> QWidget:
        item.setParent(self)
        item.show()
        self.items.append(item)
        self.arrange()
        return item

    def _lines(self, width: int) -> list[list[tuple[QWidget, QSize]]]:
        lines, line, used = [], [], 0
        for item in self.items:
            size = item.sizeHint().boundedTo(QSize(max(width, 1), 10000))
            if line and used + _px(self._gap) + size.width() > width:
                lines.append(line)
                line, used = [], 0
            used += size.width() + (_px(self._gap) if line else 0)
            line.append((item, size))
        return lines + ([line] if line else [])

    def arrange(self) -> None:
        y = 0
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        for line in self._lines(self.width()):
            x, tall = 0, max(size.height() for _i, size in line)
            for item, size in line:
                item.setGeometry(self.width() - x - size.width() if rtl else x, y, size.width(), size.height())
                x += size.width() + _px(self._gap)
            y += tall + _px(8)
        height = max(0, y - _px(8))
        if height != self.minimumHeight() or height != self.maximumHeight():
            self.setFixedHeight(height)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        self.arrange()

    def changeEvent(self, event):                               # noqa: N802
        super().changeEvent(event)
        if hasattr(self, "items"):
            self.arrange()

    def sizeHint(self) -> QSize:                                # noqa: N802
        return QSize(sum(i.sizeHint().width() for i in self.items), self.minimumHeight())

    def minimumSizeHint(self) -> QSize:                         # noqa: N802
        return QSize(max((i.sizeHint().width() for i in self.items), default=0), self.minimumHeight())


class KeyGroup(QWidget):
    """A few engraved keys that belong together, with their common name under them."""

    def __init__(self, keys: list):
        super().__init__()
        self.name = muted(QLabel())
        self.name.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        row.addStretch(1)
        for key in keys:
            row.addWidget(key)
        row.addStretch(1)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        column.addLayout(row)
        column.addWidget(self.name)


class LabeledKey(QWidget):
    """An engraved key with its name beside it; a click on the name presses the key."""

    def __init__(self, key: QAbstractButton):
        super().__init__()
        self.key = key
        self.name = QLabel()
        self.name.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(key)
        row.addWidget(self.name)

    def mouseReleaseEvent(self, e):                             # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.key.click()


class Level(QWidget):
    """A level in whole percent: the slider and the value now (its name is the row's). Every change is applied at once (`changed`); `set_value` shows a value set elsewhere without answering back."""
    changed = Signal(int)

    def __init__(self, low: int, high: int):
        super().__init__()
        self.value_text = QLabel()
        self.value_text.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value_text.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.bar = QSlider(Qt.Orientation.Horizontal)
        self.bar.setRange(low, high)
        self.bar.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(self.bar, 1)
        row.addWidget(self.value_text)
        self.bar.valueChanged.connect(self._moved)
        self._show()

    def sizeHint(self) -> QSize:                                # noqa: N802
        return QSize(_px(300), self.bar.sizeHint().height() + _px(6))

    def _show(self) -> None:
        self.value_text.setMinimumWidth(self.value_text.fontMetrics().horizontalAdvance("150 %"))
        self.value_text.setText(f"{self.bar.value()} %")

    def _moved(self, value: int) -> None:
        self._show()
        self.changed.emit(value)

    def set_value(self, value: int) -> None:
        if self.bar.isSliderDown() or self.bar.value() == value:
            return
        self.bar.blockSignals(True)
        self.bar.setValue(value)
        self.bar.blockSignals(False)
        self._show()
