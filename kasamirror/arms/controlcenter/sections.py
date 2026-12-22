# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The parts of the KASA Control Center page (KONTROL-MERKEZI-04), from top to bottom: the header, the devices (with Stop mirroring), the strip of engraved keys, the settings of the
chosen phone, the magnetic window effects, the connection and file keys and the result of the last action. They show and ask; the one place that decides what a key does is center.py.

To add a key to the strip: an entry in center.KEYS and its name in center.GROUPS. To add a setting of the phone or a general one: one `add(Row(...))` in the section it belongs to."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ...ports import balloons, ControlPhone, icons, looks, tr
from .widgets import Dropdown, Ends, FlowBox, KeyGroup, LabeledKey, Level, LinkButton, Row, Section, Seg, Switch, _px, muted

STRIP_KEY = 36                   # the engraved keys of the strip and the rows (logical pixels at 100 %; the tool bar's key is 31)
TOOL_KEY = 31
CARD_KEY = 22                    # the cross of a phone's card
CARD_LINES = 4                   # lines of phone cards shown before the cards scroll inside their place


def _key(symbol: str, size: int = STRIP_KEY, checkable: bool = False):
    key = icons.key_button(symbol, None, False, size, True)
    key.setCheckable(checkable)
    return key


class Header(QWidget):
    """The mark and the name at the left, the choice "one phone / all of them" at the right (under the name when the window is narrow)."""
    mode_chosen = Signal(object)

    def __init__(self):
        super().__init__()
        self.mark = QLabel()
        self.title = QLabel()
        looks.sheet(self.title, "color: palette(text);", "color: palette(text);")      # (its size follows the text size: refresh_mark)
        named = QWidget()
        row = QHBoxLayout(named)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(self.mark)
        row.addWidget(self.title)
        self.mode = Seg()
        self.mode.chosen.connect(self.mode_chosen)
        self.line = Ends(named, self.mode)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.line)

    def retranslate(self) -> None:
        self.title.setText(tr("cc.title"))
        self.line.fit()

    def set_choice(self, count: int, mode: str) -> None:
        self.mode.set_items([("one", tr("cc.mode_one")), ("all", tr("cc.mode_all") + (f" ({count})" if count > 1 else ""))], mode)
        self.mode.setVisible(count > 1)                          # one phone: nothing to choose between
        self.line.fit()

    def refresh_mark(self) -> None:
        font = QApplication.font()
        font.setPointSizeF(font.pointSizeF() * 1.45)
        font.setWeight(QFont.Weight.DemiBold)
        self.title.setFont(font)
        self.mark.setPixmap(icons.glyph_pixmap("grid", _px(20), "text", self.devicePixelRatioF()))


class DeviceCard(QFrame):
    """One phone: its name, how it is connected, and a cross that ends its mirroring. The card of a phone the keys act on is lit (teal bar and edge, a lighter face)."""
    clicked = Signal(str)
    close_asked = Signal(str)

    def __init__(self, serial: str):
        super().__init__()
        self.serial = serial
        self._on = False
        self._full = ""
        self.name = QLabel()
        looks.sheet(self.name, "font-weight: 700; color: palette(text);", "font-weight: 700; color: palette(text);")
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.link = muted(QLabel())
        self.close_key = icons.key_button("close", None, False, CARD_KEY, True)
        self.close_key.clicked.connect(lambda _c=False: self.close_asked.emit(self.serial))
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 4, 5, 4)
        row.setSpacing(8)
        row.addWidget(self.name, 1)
        row.addWidget(self.link)
        row.addWidget(self.close_key)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def show_phone(self, phone: ControlPhone) -> None:
        self._full = phone.name
        self.link.setText(tr("status.lost") if phone.lost else ("Wi-Fi" if phone.wifi else "USB"))
        balloons.say(self.close_key, tr("cc.stop"))
        self.close_key.setAccessibleName(f"{tr('cc.stop')}: {phone.name}")
        self.setAccessibleName(phone.name)
        self._elide()

    def _elide(self) -> None:
        room = max(20, self.name.width())
        shown = self.name.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, room)
        self.name.setText(shown)
        balloons.say(self.name, self._full)                      # (a balloon only when the name is cut: arms/balloons decides)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        self._elide()

    def set_picked(self, on: bool) -> None:
        self._on = on
        self.update()

    def mousePressEvent(self, e):                               # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.serial)

    def keyPressEvent(self, e):                                 # noqa: N802
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit(self.serial)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, event):                                # noqa: N802
        p = QPainter(self)
        pal = self.palette()
        r = self.rect().adjusted(0, 0, -1, -1)
        face = QColor(pal.color(QPalette.ColorRole.Text))
        face.setAlpha(34 if self._on else 10)
        p.fillRect(r, face)
        p.setPen(pal.color(QPalette.ColorRole.Highlight if self._on else QPalette.ColorRole.Mid))
        p.drawRect(r)
        if self._on:
            bar = _px(4)
            p.fillRect(self.width() - bar if self.layoutDirection() == Qt.LayoutDirection.RightToLeft else 0, 0, bar, self.height(), pal.color(QPalette.ColorRole.Highlight))
        if self.hasFocus():
            p.setPen(pal.color(QPalette.ColorRole.Link))
            p.drawRect(r.adjusted(2, 2, -2, -2))
        p.end()
        super().paintEvent(event)


class DevicesPanel(QWidget):
    """The mirrored phones as cards, two in a line (one in a very narrow window). More than four lines scroll inside their own place: the keys below stay where they are."""
    phone_chosen = Signal(str)
    close_asked = Signal(str)

    def __init__(self):
        super().__init__()
        self.rows: dict[str, DeviceCard] = {}
        self._inside = QWidget()
        self.grid = QGridLayout(self._inside)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(6)
        self.area = QScrollArea()
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setWidget(self._inside)
        self.area.viewport().setAutoFillBackground(False)
        self._inside.setAutoFillBackground(False)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.area)

    def columns(self) -> int:
        return 1 if self.width() < _px(380) else 2

    def set_phones(self, phones: list[ControlPhone], selected: str, mode: str) -> None:
        wanted = [p.serial for p in phones]
        if list(self.rows) != wanted:
            for card in self.rows.values():
                card.hide()
                card.deleteLater()
            self.rows = {}
            for phone in phones:
                card = DeviceCard(phone.serial)
                card.clicked.connect(self.phone_chosen)
                card.close_asked.connect(self.close_asked)
                self.rows[phone.serial] = card
            self._cols = 0
        for phone in phones:
            card = self.rows[phone.serial]
            card.show_phone(phone)
            card.set_picked(mode == "all" or phone.serial == selected)
        self.arrange()
        self.setVisible(bool(phones))

    def arrange(self) -> None:
        cols = self.columns()
        cards = list(self.rows.values())
        if cols != getattr(self, "_cols", 0):
            self._cols = cols
            while self.grid.count():
                self.grid.takeAt(0)
            for n, card in enumerate(cards):
                self.grid.addWidget(card, n // cols, n % cols)
            for c in range(2):
                self.grid.setColumnStretch(c, 1 if c < cols else 0)
        if not cards:
            return
        lines = (len(cards) + cols - 1) // cols
        line = max(c.sizeHint().height() for c in cards)
        height = min(lines, CARD_LINES) * (line + self.grid.spacing()) - self.grid.spacing()
        self.area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if lines > CARD_LINES else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setFixedHeight(height)

    def resizeEvent(self, event):                               # noqa: N802
        super().resizeEvent(event)
        self.arrange()


class ActionStrip(FlowBox):
    """The engraved keys in named groups, side by side in equal places with a thin line between them; in a narrow window the groups go onto further lines."""

    def __init__(self, groups, keys: dict):
        super().__init__(gap=24)
        self.groups: list[tuple[str, KeyGroup]] = []
        self.lines: list[int] = []                              # where the separating lines are (x)
        for words, names in groups:
            group = KeyGroup([keys[n] for n in names])
            self.groups.append((words, group))
            self.add(group)

    def arrange(self) -> None:
        sizes = [g.sizeHint() for g in self.items]
        share = self.width() // max(1, len(self.items))
        if not sizes or any(s.width() + _px(12) > share for s in sizes):
            self.lines = []
            super().arrange()
            self.update()
            return
        tall = max(s.height() for s in sizes)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        self.lines = [share * n for n in range(1, len(self.items))]
        for n, item in enumerate(self.items):
            place = len(self.items) - 1 - n if rtl else n
            item.setGeometry(share * place, 0, share, tall)
        if tall != self.minimumHeight() or tall != self.maximumHeight():
            self.setFixedHeight(tall)
        self.update()

    def paintEvent(self, _event):                               # noqa: N802
        p = QPainter(self)
        for x in self.lines:
            p.fillRect(x, 2, 1, self.height() - 4, self.palette().color(QPalette.ColorRole.Mid))
        p.end()

    def retranslate(self) -> None:
        for words, group in self.groups:
            group.name.setText(tr(words))
        self.arrange()


class PhoneSection(Section):
    """The settings of the target phone(s): its own screen, its sound, its picture quality."""

    def __init__(self, sound_keys: list):
        super().__init__()
        self.screen = Seg()
        sound = QWidget()
        sound_row = QHBoxLayout(sound)
        sound_row.setContentsMargins(0, 0, 0, 0)
        sound_row.setSpacing(3)
        for key in sound_keys:
            sound_row.addWidget(key)
        sound_row.addStretch(1)
        self.quality = Seg()
        self.use_general = LinkButton()
        self.look = Seg()                                       # the phone's own window with or without its bars (CERCEVESIZ-GORUNUM-01)
        self.screen_row = self.add(Row(self.screen))
        self.screen_note = muted(QLabel())                      # what the switch cannot show: a phone that cannot, or phones that differ
        self.screen_note.setWordWrap(True)
        self.screen_note.setContentsMargins(0, 0, 0, 8)
        self.screen_note.hide()
        self.body.addWidget(self.screen_note)
        self.sound_row = self.add(Row(sound))
        self.quality_row = self.add(Row(self.quality, hint=self.use_general))
        self.look_row = self.add(Row(self.look))

    def set_screen_note(self, words: str) -> None:
        if words != self.screen_note.text():
            self.screen_note.setText(words)
        self.screen_note.setVisible(bool(words))

    def retranslate(self) -> None:
        self.screen_row.label.setText(tr("cc.screen"))
        self.sound_row.label.setText(tr("cc.s.sound"))
        self.quality_row.label.setText(tr("cc.quality"))
        self.use_general.setText(tr("quality.general"))
        self.use_general.updateGeometry()
        balloons.say(self.screen, tr("display.dark_tip"))
        self.look_row.label.setText(tr("cc.window_look"))
        balloons.say(self.look, tr("window.bare_tip"))
        for w in (self.quality_row.label, self.quality):
            balloons.say(w, tr("cc.quality_note"))                  # the quality is the chosen device's own; the general setting is not changed


class EffectsPanel(Section):
    """The magnetic window effects: general, they do not depend on the chosen phone. Each effect is a row (style and switch) and a row with its level."""
    toggled = Signal(str, bool)           # ("visual" | "sound", on)
    kind_chosen = Signal(str, object)
    level_changed = Signal(str, int)

    def __init__(self, low_high):
        super().__init__()
        self.rows = {}
        self.levels: dict[str, Level] = {}
        self.level_rows: dict[str, Row] = {}
        for name, symbol, level_name in (("visual", "bolt", "intensity"), ("sound", "vol_on", "volume")):
            kind = Dropdown()
            kind.chosen.connect(lambda v, n=name: self.kind_chosen.emit(n, v))
            onoff = Switch()
            onoff.chosen.connect(lambda v, n=name: self.toggled.emit(n, v == "on"))
            pair = QWidget()
            line = QHBoxLayout(pair)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(12)
            line.addWidget(kind)
            line.addWidget(onoff)
            row = self.add(Row(pair, symbol=symbol))
            low, high = low_high(level_name)
            level = Level(low, high)
            level.changed.connect(lambda v, n=level_name: self.level_changed.emit(n, v))
            self.level_rows[level_name] = self.add(Row(level))
            self.rows[name] = (onoff, row.label, kind)
            self.levels[level_name] = level

    def set_on(self, name: str, on: bool) -> None:
        self.rows[name][0].set_value("on" if on else "off")

    def retranslate(self) -> None:
        self.title.setText(f"{tr('magnetfx.grp')} · {tr('cc.general')}")
        for name, full in (("visual", "magnetfx.visual"), ("sound", "magnetfx.sound")):
            onoff, label, kind = self.rows[name]
            label.setText(tr(full))
            balloons.say(kind, tr(full))
            balloons.say(onoff, tr(full))
            onoff.setAccessibleName(tr(full))
        for name, words in (("volume", "magnetfx.volume"), ("intensity", "magnetfx.intensity")):
            self.level_rows[name].label.setText(tr(words))
            self.levels[name].bar.setAccessibleName(tr(words))


class ToolsPanel(FlowBox):
    """The general keys: refresh, connect without a cable, file transfer, all settings. A new one is one more entry in TOOLS."""
    clicked = Signal(str)
    TOOLS = (("refresh", "refresh", "cc.refresh", "devices.refresh"), ("wireless", "wifi", "picker.wireless", "picker.wireless"), ("files", "folder", "cc.files", "xfer.open"),
             ("settings", "sliders", "cc.settings", "settings.menu"))

    def __init__(self):
        super().__init__(gap=26)
        self.keys = {}
        self.entries: dict[str, LabeledKey] = {}
        for name, symbol, _words, _tip in self.TOOLS:
            key = _key(symbol, TOOL_KEY)
            key.clicked.connect(lambda _c=False, n=name: self.clicked.emit(n))
            self.keys[name] = key
            self.entries[name] = self.add(LabeledKey(key))

    def retranslate(self) -> None:
        for name, _symbol, words, tip in self.TOOLS:
            self.entries[name].name.setText(tr(words))
            self.keys[name].setText(tr(words))
            balloons.say(self.keys[name], tr(tip).rstrip("…"))
            self.keys[name].setAccessibleName(tr(words))
        self.arrange()


class ResultBar(QWidget):
    """The words of the last action and which phone it was; when it saved a file, "show in folder" opens the folder with that file selected. Nothing is shown before the first one."""
    reveal = Signal(object)

    def __init__(self):
        super().__init__()
        self.check = QLabel()
        self.text = muted(QLabel())
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.who = muted(QLabel())
        self.show_file = LinkButton()
        self.show_file.clicked.connect(lambda: self.reveal.emit(self.path))
        self.path = None
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 8, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.check)
        row.addWidget(self.text, 1)
        row.addWidget(self.who)
        row.addWidget(self.show_file)
        self.setVisible(False)

    def show_result(self, who: str, text: str, path=None) -> None:
        self.path = path
        self.text.setText(text)
        balloons.say(self.text, text)
        self.who.setText(who)
        self.who.setVisible(bool(who))
        self.show_file.setText(tr("cc.show_in_folder"))
        self.show_file.updateGeometry()
        self.show_file.setVisible(path is not None)
        self.refresh()
        self.setVisible(True)

    def refresh(self) -> None:
        self.check.setPixmap(icons.glyph_pixmap("check", _px(14), "accent", self.devicePixelRatioF()))
