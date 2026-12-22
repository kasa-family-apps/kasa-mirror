# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The pieces a settings page is made of: a card that holds rows, a row (a title, a short explanation and one control), a switch, and a folder control (the chosen folder
as a field that opens the folder chooser, plus an Open button). A row puts its control beside the words and moves it under them when the window is narrow, so nothing is cut."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QRect, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFont, QPainter, QPalette, QPen
from PySide6.QtWidgets import (QAbstractButton, QAbstractSlider, QBoxLayout, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from ...ports import balloons, looks, icons, textsize, tr

NARROW = 460                     # a row narrower than this puts its control under the words


class Switch(QAbstractButton):
    """An on/off switch (a pill with a knob). It is a real button: the keyboard (Space) and screen readers work, and it shows a focus ring."""
    W, H = 40, 22

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(self.W, self.H)

    def _paint_metal(self, p, pal, on):
        _metal_switch(self, p, pal, on)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        on = self.isChecked()
        if looks.mechanical:
            self._paint_metal(p, pal, on)
            return
        track = pal.color(QPalette.ColorRole.Highlight) if on else pal.color(QPalette.ColorRole.Mid)
        if not self.isEnabled():
            track.setAlpha(110)
        rect = QRectF(1, 1, self.W - 2, self.H - 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        knob = self.H - 8
        x = self.W - 4 - knob if on else 4
        p.setBrush(pal.color(QPalette.ColorRole.HighlightedText) if on else pal.color(QPalette.ColorRole.Window))
        p.drawEllipse(QRectF(x, 4, knob, knob))
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(pal.color(QPalette.ColorRole.Link), 2))
            p.drawRoundedRect(QRectF(0, 0, self.W, self.H), self.H / 2, self.H / 2)


def _metal_switch(switch, p: QPainter, pal, on: bool):
    """A metal slide switch: a pressed-in track (accent when on) and a raised square knob that lies at the side of the state."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    track = pal.color(QPalette.ColorRole.Highlight if on else QPalette.ColorRole.Mid) if switch.isEnabled() else pal.color(QPalette.ColorRole.Window)
    inner = icons.bevel(p, QRect(0, 1, switch.W, switch.H - 2), True, track)
    knob = switch.W // 2 - 2
    right = on != (switch.layoutDirection() == Qt.LayoutDirection.RightToLeft)
    icons.bevel(p, QRect(inner.right() - knob + 1 if right else inner.left(), inner.top(), knob, inner.height()), False, icons.brushed(pal.color(QPalette.ColorRole.Button)))
    if switch.hasFocus():
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(pal.color(QPalette.ColorRole.WindowText), 2))
        p.drawRect(QRect(1, 1, switch.W - 2, switch.H - 2))


class _Bar(QAbstractSlider):
    """The slider itself: a groove with the part up to the value filled, and a knob. Drawn from the palette (the original looks) or as metal (a theme that draws everything itself,
    like the switch). A real slider: the keyboard (arrows, Page Up/Down, Home, End) and screen readers work, and it shows a focus ring. The wheel moves it only while it has the focus,
    so scrolling the page over it never changes a value by accident."""
    H = 26

    def __init__(self):
        super().__init__()
        self.setOrientation(Qt.Orientation.Horizontal)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setSingleStep(1)
        self.setPageStep(10)
        self.setTracking(True)

    def sizeHint(self) -> QSize:
        return QSize(190, self.H)

    def minimumSizeHint(self) -> QSize:
        return QSize(110, self.H)

    def _knob(self) -> int:
        return 14 if not looks.mechanical else 12

    def _span(self) -> tuple:
        k = self._knob()
        return k / 2 + 2, self.width() - k / 2 - 2          # where the middle of the knob may stand

    def _x_of(self, value: int) -> float:
        lo, hi = self._span()
        span = max(1, self.maximum() - self.minimum())
        share = (value - self.minimum()) / span
        if self.layoutDirection() == Qt.LayoutDirection.RightToLeft:
            share = 1 - share
        return lo + (hi - lo) * share

    def _value_at(self, x: float) -> int:
        lo, hi = self._span()
        share = min(1.0, max(0.0, (x - lo) / max(1.0, hi - lo)))
        if self.layoutDirection() == Qt.LayoutDirection.RightToLeft:
            share = 1 - share
        return round(self.minimum() + share * (self.maximum() - self.minimum()))

    def mousePressEvent(self, event):                                  # noqa: N802 (Qt name)
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.setSliderDown(True)
            self.setValue(self._value_at(event.position().x()))
            event.accept()

    def mouseMoveEvent(self, event):                                   # noqa: N802
        if self.isSliderDown():
            self.setValue(self._value_at(event.position().x()))
            event.accept()

    def mouseReleaseEvent(self, event):                                # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            self.setSliderDown(False)
            event.accept()

    def wheelEvent(self, event):                                       # noqa: N802
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self, _event):                                      # noqa: N802
        p = QPainter(self)
        pal = self.palette()
        x = self._x_of(self.value())
        mid = self.height() / 2
        k = self._knob()
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        if looks.mechanical:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            groove = QRect(2, int(mid) - 5, self.width() - 4, 10)
            inner = icons.bevel(p, groove, True, pal.color(QPalette.ColorRole.Mid))
            fill = QRect(int(x), inner.top(), inner.right() - int(x) + 1, inner.height()) if rtl else QRect(inner.left(), inner.top(), int(x) - inner.left() + 1, inner.height())
            p.fillRect(fill, pal.color(QPalette.ColorRole.Highlight))
            icons.bevel(p, QRect(int(x - k / 2), 2, k, self.height() - 4), False, icons.brushed(pal.color(QPalette.ColorRole.Button)))
            if self.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(pal.color(QPalette.ColorRole.WindowText), 2))
                p.drawRect(QRect(int(x - k / 2) - 2, 0, k + 4, self.height() - 1))
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        groove = QRectF(2, mid - 3, self.width() - 4, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pal.color(QPalette.ColorRole.Mid))
        p.drawRoundedRect(groove, 3, 3)
        filled = QRectF(x, groove.top(), groove.right() - x, groove.height()) if rtl else QRectF(groove.left(), groove.top(), x - groove.left(), groove.height())
        p.setBrush(pal.color(QPalette.ColorRole.Highlight))
        p.drawRoundedRect(filled, 3, 3)
        p.setBrush(pal.color(QPalette.ColorRole.HighlightedText))
        p.setPen(QPen(pal.color(QPalette.ColorRole.Highlight), 2))
        p.drawEllipse(QPointF(x, mid), k / 2, k / 2)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(pal.color(QPalette.ColorRole.Link), 2))
            p.drawEllipse(QPointF(x, mid), k / 2 + 3, k / 2 + 3)


class LevelControl(QWidget):
    """A level in whole percent: the slider and, at the right, the value now ("50 %"). Every change is applied at once through `changed`; `set_value` shows a value that came from
    elsewhere (the menu, a reset) without answering back, and never while the user is holding the slider."""
    changed = Signal(int)

    def __init__(self, low: int, high: int):
        super().__init__()
        self.bar = _Bar()
        self.bar.setRange(low, high)
        self.text = QLabel()
        self.text.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        self.text.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(self.bar, 1)
        row.addWidget(self.text)
        self.bar.valueChanged.connect(self._moved)
        self._fit()
        self._show_text()

    def _fit(self) -> None:
        self.text.setFixedWidth(self.text.fontMetrics().horizontalAdvance("100 %") + 6)

    def changeEvent(self, event):                                      # noqa: N802
        if event.type() == QEvent.Type.FontChange:
            self._fit()
        super().changeEvent(event)

    def _show_text(self) -> None:
        self.text.setText(f"{self.bar.value()} %")

    def _moved(self, value: int) -> None:
        self._show_text()
        self.changed.emit(value)

    def value(self) -> int:
        return self.bar.value()

    def set_value(self, value: int) -> None:
        if self.bar.isSliderDown() or self.bar.value() == value:
            return
        self.bar.blockSignals(True)
        self.bar.setValue(value)
        self.bar.blockSignals(False)
        self._show_text()

    def sizeHint(self) -> QSize:
        return QSize(260, _Bar.H)


class Combo(QComboBox):
    """The one drop-down of the Settings window: a quiet field with a plain arrow at the right, no separate button, no divider (the style sheet takes the built-in button away;
    the arrow is drawn here, in the text colour, on the left when the window reads right to left)."""

    def __init__(self):
        super().__init__()
        self.setProperty("ownArrow", True)                # a theme that draws drop-downs itself leaves the arrow to this field

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        return QSize(max(hint.width(), 190), hint.height())               # room for the usual words beside the title

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        return QSize(min(hint.width(), 130), hint.height())               # and it may shrink in a narrow window

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        pm = icons.glyph_pixmap("chevron_down", 14, "text", self.devicePixelRatioF(), not self.isEnabled())
        x = 16.0 if self.layoutDirection() == Qt.LayoutDirection.RightToLeft else self.width() - 16.0
        p.drawPixmap(int(x - 7), int(self.height() / 2.0 - 7), pm)


class PathField(Combo):
    """A read-only field that shows one folder; pressing it (or its arrow) asks for another folder instead of listing anything."""

    def __init__(self, on_press):
        super().__init__()
        self._on_press = on_press
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(6)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.addItem("")

    def set_path(self, path: str):
        self.setItemText(0, path)
        balloons.say(self, path)

    def showPopup(self):                                  # noqa: N802 (Qt name)
        self._on_press()


class DiagInput(QLineEdit):
    """A plain field for a diagonal in inches (comma or point). `on_done(ok, inches_or_None)` is called when the user finishes typing: empty means automatic (None); a value
    that is no number inside the range is not applied (ok False) and stays in the field to be corrected."""

    def __init__(self, on_done):
        super().__init__()
        self._on_done = on_done
        self._low, self._high = 1.0, 120.0
        self.setMaxLength(8)
        self.setFixedWidth(150)
        self.editingFinished.connect(self._finished)

    def show_value(self, value: float | None, low: float, high: float):
        self._low, self._high = low, high
        self.setPlaceholderText(tr("size.auto"))
        if not (self.hasFocus() and self.isModified()):                    # never over what is being typed
            self.setText("" if value is None else f"{value:g}")
            self.setModified(False)

    @staticmethod
    def parse(text: str, low: float, high: float) -> tuple[bool, float | None]:
        text = text.strip().replace(",", ".")
        if not text:
            return True, None
        try:
            value = float(text)
        except ValueError:
            return False, None
        return (True, value) if low <= value <= high else (False, None)

    def _finished(self):
        if not self.isModified():
            return
        ok, value = self.parse(self.text(), self._low, self._high)
        if ok:
            self.setModified(False)
        self._on_done(ok, value)


class FolderControl(QWidget):
    """The folder field and its Open button. `get()` -> the folder now, `set(Path)` keeps a new one, `open()` -> True when the folder could be opened."""
    changed = Signal()

    def __init__(self, get, set_, open_, choose_key: str):
        super().__init__()
        self._get, self._set, self._open, self._choose_key = get, set_, open_, choose_key
        self.field = PathField(self.choose)
        self.open_btn = QPushButton()
        self.open_btn.clicked.connect(self._opened)
        self.note = QLabel()
        self.note.setObjectName("rowdesc")
        self.note.setWordWrap(True)
        self.note.hide()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.field, 1)
        row.addWidget(self.open_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addLayout(row)
        lay.addWidget(self.note)
        self.setMinimumWidth(120)
        self.retranslate()

    def retranslate(self):
        self.open_btn.setText(tr("places.open"))
        balloons.say(self.open_btn, tr("places.open_tip"))
        self.note.setText(tr("places.open_failed"))
        self.refresh()

    def refresh(self):
        self.field.set_path(str(self._get()))

    def choose(self):
        start = Path(str(self._get()))
        chosen = QFileDialog.getExistingDirectory(self.window(), tr(self._choose_key), str(start if start.is_dir() else start.parent))
        if chosen:
            self._set(Path(chosen))
            self.note.hide()
            self.refresh()
            self.changed.emit()

    def _opened(self):
        self.note.setVisible(not self._open())


class ButtonRow(QWidget):
    """Buttons side by side; when they do not fit the width they stand one under the other (never cut, never a sideways scroll)."""

    def __init__(self):
        super().__init__()
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(8)
        self.buttons: list[QPushButton] = []

    def add(self, button: QPushButton):
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)          # the keyboard reaches it; a mouse click leaves no focus mark behind
        self.buttons.append(button)
        self._box.addWidget(button)

    def _wide_enough(self, width: int) -> bool:
        return width >= sum(b.sizeHint().width() for b in self.buttons) + 8 * max(0, len(self.buttons) - 1)

    def resizeEvent(self, event):
        want = QBoxLayout.Direction.LeftToRight if self._wide_enough(event.size().width()) else QBoxLayout.Direction.TopToBottom
        if self._box.direction() != want:
            self._box.setDirection(want)
        super().resizeEvent(event)

    def minimumSizeHint(self) -> QSize:
        return QSize(max((b.minimumSizeHint().width() for b in self.buttons), default=0), super().minimumSizeHint().height())


class Row(QWidget):
    """A title, a short explanation under it and one control, beside the words or (narrow) under them."""

    def __init__(self, control: QWidget, title_key: str, desc_key: str = "", stacked: bool = False, **desc_values):
        super().__init__()
        self.separator = None                        # the line above this row in its card (hidden together with the row)
        self.dynamic = None                          # when set, it writes the explanation (a text that depends on a value)
        self._stacked = stacked                      # a wide control (a folder path) always sits under the words
        self.control = control
        self._title_key, self._desc_key, self._values = title_key, desc_key, desc_values
        self.title = QLabel()
        self.title.setObjectName("rowtitle")
        self.title.setWordWrap(True)
        textsize.sized(self.title, 1.0, 1, QFont.Weight.DemiBold)
        self.desc = QLabel()
        self.desc.setObjectName("rowdesc")
        self.desc.setWordWrap(True)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.setContentsMargins(0, 0, 0, 0)
        words.addWidget(self.title)
        words.addWidget(self.desc)
        self._words = QWidget()
        self._words.setLayout(words)
        self._words.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(18, 14, 18, 14)
        self._box.setSpacing(18)
        self._box.addWidget(self._words, 1)
        self._box.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        self.retranslate()

    def retranslate(self):
        self.title.setText(tr(self._title_key))
        text = self.dynamic() if self.dynamic else (tr(self._desc_key, **self._values) if self._desc_key else "")
        self.desc.setText(text)
        self.desc.setVisible(bool(text))
        accessible = self.title.text()
        self.control.setAccessibleName(accessible)
        if hasattr(self.control, "field"):
            self.control.field.setAccessibleName(accessible)

    def set_shown(self, shown: bool):
        self.setVisible(shown)
        if self.separator is not None:
            self.separator.setVisible(shown)

    def resizeEvent(self, event):
        narrow = self._stacked or event.size().width() < NARROW
        want = QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        if self._box.direction() != want:
            self._box.setDirection(want)
            self._box.setAlignment(self.control, Qt.Alignment() if narrow else Qt.AlignmentFlag.AlignVCenter)      # narrow: the control takes the whole width
        super().resizeEvent(event)


class Card(QFrame):
    """A rounded card holding rows, a thin line between them."""

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(0)
        self.rows: list[Row] = []

    def add(self, row: Row) -> Row:
        if self.rows:
            line = QFrame()
            line.setObjectName("sep")
            line.setFrameShape(QFrame.Shape.HLine)
            self._lay.addWidget(line)
            row.separator = line
        self._lay.addWidget(row)
        self.rows.append(row)
        return row

    def add_widget(self, widget: QWidget) -> QWidget:
        self._lay.addWidget(widget)
        return widget

    def retranslate(self):
        for row in self.rows:
            row.retranslate()
            if isinstance(row.control, FolderControl):
                row.control.retranslate()
