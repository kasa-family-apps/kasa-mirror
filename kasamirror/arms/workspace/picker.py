# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""First tab: the connected devices, one card each (name, kind and model, status, and its own Yansıt button)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPalette, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFrame, QHBoxLayout, QLabel, QListView, QListWidget,
                               QListWidgetItem, QMenu, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from .agents_bar import AgentsBar
from ...host.resources import asset
from ...ports import balloons, looks, Device, icons, texts, tr
from .card_drag import CardDrag
from .card_list import CardList
from .elide import ElidedLabel, WrapLabel
from .scale import notifier as text_size, px, sized

STATE_KEY = {                                   # adb state -> translation key of what the badge says
    "device": "state.ready",
    "unauthorized": "state.unauthorized",
    "offline": "state.offline",
    "authorizing": "state.authorizing",
    "no permissions": "state.no_permissions",
    "preparing": "state.preparing",              # connected, its details are being read (the devices arm)
}
KIND_ICON = {"tablet": "tablet", "tv": "tv", "car": "monitor"}      # kind code -> icon ("smartphone" otherwise)

# status colours (dark theme, light theme)
GREEN, BLUE, AMBER, RED = ((116, 208, 146), (22, 115, 58)), ((112, 206, 220), (13, 106, 120)), \
                          ((238, 184, 92), (150, 88, 0)), ((253, 152, 152), (180, 38, 38))


def _is_dark(palette: QPalette | None = None) -> bool:
    """Which theme is on: read from the application palette (the one the Look sets)."""
    return QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


def status_of(device: Device, is_open: bool) -> tuple[str, tuple]:
    """(text, colour pair) for the status badge."""
    if is_open:
        return tr("state.mirroring"), BLUE
    if device.unsupported:
        return tr("state.unsupported"), RED
    if device.online:
        return tr("state.ready"), GREEN
    if device.state == "offline" and device.transport == "wifi":
        return tr("state.offline_wifi"), AMBER                 # a phone on Wi-Fi has no cable to replug: the message fits the connection
    return (tr(STATE_KEY[device.state]) if device.state in STATE_KEY else device.state), AMBER


class DeviceCard(QFrame):
    """One device: icon, name, kind · model, status and the primary action; the KEIS × at the top right takes it off the list (nothing is forgotten)."""
    open_clicked = Signal(object)
    remove_clicked = Signal(object)

    def __init__(self, device: Device, is_open: bool, parent=None):
        super().__init__(parent)
        self.device = device
        self._is_open = is_open
        self.setObjectName("card")
        self.setProperty("selected", False)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        self.icon = QLabel()
        self.icon.setFixedSize(px(40), px(40))
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name = ElidedLabel(device.title)
        looks.sheet(self.name, "font-weight: 600;"); self.name.setObjectName("strong")
        sized(self.name, 1.25)                              # 15 px at the default 9 pt, and it grows with the text size
        self.detail = ElidedLabel(self._detail_text())
        looks.sheet(self.detail, "color: palette(placeholder-text);"); self.detail.setObjectName("muted")
        self.status = QLabel()
        self.status.setWordWrap(True)                       # the state (for example the USB permission request) is never cut
        self.status.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.note = WrapLabel("")                           # reasons and warnings wrap on as many lines as they need
        looks.sheet(self.note, "color: palette(placeholder-text);"); self.note.setObjectName("muted")
        self.button = QPushButton(tr("picker.mirror"))
        self.button.setObjectName("primary")
        self.button.setMinimumHeight(max(px(34), QFontMetrics(self.button.font()).height() + 18))
        self.button.setMinimumWidth(px(96))
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setFocusPolicy(Qt.FocusPolicy.TabFocus)      # a mouse click leaves no focus frame behind; the Tab key still reaches it
        self.button.clicked.connect(lambda: self.open_clicked.emit(self.device))
        self.remove = icons.key_button("close", key=REMOVE_KEY, focusable=True)        # KEIS ×, top right of every card (ready and offline)
        self.remove.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        balloons.say(self.remove, tr("devices.remove"))
        self.remove.setAccessibleName(f"{tr('devices.remove')}: {device.title}")
        self.remove.clicked.connect(lambda: self.remove_clicked.emit(self.device))
        for label in (self.icon, self.name, self.detail, self.status, self.note):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)   # clicks reach the list (select, double-click)

        text = QVBoxLayout()
        text.setSpacing(1)
        text.addWidget(self.name)
        text.addWidget(self.detail)
        self._status_row = QHBoxLayout()                    # the state pill, and the note beside it when the note fits on one line
        self._status_row.setSpacing(8)
        self._status_row.addWidget(self.status)
        self._status_row.addStretch(1)
        self._status_row.setContentsMargins(0, 3, 0, 0)
        self._note_row = QVBoxLayout()                      # ... otherwise the note sits under the pill, wrapped
        self._note_row.setContentsMargins(0, 0, 0, 0)
        self._note_beside = False
        text.addLayout(self._status_row)
        text.addLayout(self._note_row)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)
        row.addWidget(self.icon)
        row.addLayout(text, 1)
        right = QVBoxLayout()                               # the × at the top right, the action below it (centred in what is left)
        right.setSpacing(6)
        right.addWidget(self.remove, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        right.addStretch(1)
        right.addWidget(self.button, 0, Qt.AlignmentFlag.AlignRight)
        right.addStretch(1)
        row.addLayout(right)
        self.set_state(device, is_open)
        text_size.changed.connect(self.rescale)

    def rescale(self):
        """The text size changed: what was fixed in pixels at the old size is set again (the fonts follow by themselves)."""
        self.icon.setFixedSize(px(40), px(40))
        self.button.setMinimumHeight(max(px(34), QFontMetrics(self.button.font()).height() + 18))
        self.button.setMinimumWidth(px(96))
        self._refresh_icon()
        self._place_note(self.width())
        self.updateGeometry()

    def _detail_text(self) -> str:
        d = self.device
        parts = [tr(f"kind.{d.kind}") if d.kind else tr("picker.generic")]
        if d.model and d.model != d.title:
            parts.append(d.model)
        if d.also_other_transport:
            parts.append(tr("picker.transport_both"))          # one phone, connected by cable and on Wi-Fi at once
        elif d.transport == "wifi":
            parts.append(tr("picker.transport_wifi"))
        else:
            parts.append("USB")                                   # the kind of connection is always said
        return "  ·  ".join(parts)

    def set_state(self, device: Device, is_open: bool):
        self.device = device
        self._is_open = is_open
        text, colors = status_of(device, is_open)
        dark = _is_dark(self.palette())
        r, g, b = colors[0] if dark else colors[1]
        # a small pill: tinted background, same-colour text: readable on both themes, easy to tell apart
        self.status.setText(text)
        self.status.setObjectName("pill")
        looks.sheet(self.status, f"font-weight: 600; color: rgb({r},{g},{b}); background: rgba({r},{g},{b},{0.20 if dark else 0.14}); border-radius: 10px; padding: 2px 10px;",
                    f"color: rgb({r},{g},{b});")
        self.setProperty("open", is_open)
        self.style().unpolish(self)
        self.style().polish(self)
        note_key = device.unsupported or (device.notice if device.online else "")
        note = tr(note_key, api=device.api_level) if note_key else ""
        self.note.set_full_text(note)
        self.note.setVisible(bool(note))
        self._place_note(self.width())
        self.button.setText(tr("picker.show") if is_open else tr("picker.mirror"))
        self.button.setEnabled(device.usable)
        self.name.set_full_text(device.title)
        self._refresh_icon()

    def _refresh_icon(self):
        name = KIND_ICON.get(self.device.kind, "smartphone")
        self.icon.setPixmap(icons.glyph_pixmap(name, px(28), "text" if self.device.usable else "muted", self.devicePixelRatioF()))

    def _place_note(self, width: int) -> int:
        """Decide where the note goes for a card `width` wide (beside the pill if it fits on one line, else under it) and
        return the width the text column has. Widths are measured with the real fonts, so larger text moves the note down."""
        for w in (self, self.button, self.status, self.note):
            w.ensurePolished()                               # measure with the style sheet's padding and weights already applied
        m = self.layout().contentsMargins()
        text_w = max(80, width - m.left() - m.right() - self.icon.width() - 2 * self.layout().spacing() - self.button.sizeHint().width())
        bold = self.status.font()
        bold.setWeight(QFont.Weight.DemiBold)                # the pill is semi-bold (style sheet), measure it that way
        pill_w = QFontMetrics(bold).horizontalAdvance(self.status.text()) + 36      # text + the pill's own padding and border
        note_w = QFontMetrics(self.note.font()).horizontalAdvance(self.note.full_text()) + 6
        beside = bool(self.note.full_text()) and note_w <= text_w - pill_w - 8
        if beside != self._note_beside or self.note.parentWidget() is None or self._note_row.indexOf(self.note) < 0 and self._status_row.indexOf(self.note) < 0:
            self._status_row.removeWidget(self.note)
            self._note_row.removeWidget(self.note)
            if beside:
                self._status_row.insertWidget(1, self.note, 1)
            else:
                self._note_row.addWidget(self.note)
            self._note_beside = beside
        self.status.setFixedWidth(min(text_w, pill_w))        # as wide as its text, or as wide as the column and then wrapped
        return text_w

    def height_for(self, width: int) -> int:
        """The height this card needs at `width` (its texts wrap instead of being cut)."""
        self._place_note(width)
        self.layout().invalidate()
        return max(self.sizeHint().height(), self.layout().heightForWidth(width))

    def resizeEvent(self, event):
        self._place_note(self.width())
        super().resizeEvent(event)

    def set_selected(self, selected: bool):
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def restyle(self):
        self.set_state(self.device, self._is_open)


CARD_STYLE = """
QWidget#picker { background: palette(window); }
QListWidget { background: palette(window); border: none; outline: none; }
QListWidget::item, QListWidget::item:selected, QListWidget::item:hover { background: transparent; border: none; }
/* cards: raised from the window, a thin edge; selected = accent edge and a lighter face; mirrored = accent bar on the left */
QFrame#card { background: palette(base); border: 1px solid palette(mid); border-radius: 10px; }
QFrame#card[open="true"] { border-left: 4px solid palette(highlight); }
QFrame#card[selected="true"] { background: palette(alternate-base); border: 2px solid palette(highlight); }
QFrame#card[selected="true"][open="true"] { border: 2px solid palette(highlight); border-left: 5px solid palette(highlight); }
/* buttons: one shape and one accent. Primary = filled (Mirror, Show); secondary = outlined (Open all, Control) */
QPushButton#primary { background: palette(highlight); color: palette(highlighted-text); border: 1px solid palette(highlight);
                      border-radius: 7px; padding: 6px 16px; font-weight: 600; }
QPushButton#primary:hover { background: palette(link); border-color: palette(link); }
QPushButton#primary:focus { border: 2px solid palette(window-text); padding: 5px 15px; }   /* keyboard focus must be visible */
QPushButton#primary:disabled { background: palette(button); color: palette(placeholder-text); border-color: palette(mid); }
QPushButton#secondary { background: transparent; color: palette(window-text); border: 1px solid palette(highlight);
                        border-radius: 7px; padding: 6px 14px; font-weight: 600; }
QPushButton#secondary:hover { background: palette(button); }
QPushButton#secondary:focus { border: 2px solid palette(link); padding: 5px 13px; }   /* keyboard focus must be visible */
QPushButton#secondary:disabled { color: palette(placeholder-text); border-color: palette(mid); }
"""


LOGO_SIZE = 68       # the header shield, logical px (was 48, then 57; now about 20 % larger than 57: MANYETIK-ANA-PENCERE-01)
TITLE_ROW = 57       # the height the words beside the shield always had: they keep it (and stay centred on the shield) while the shield grows
HEADER_KEY = 34      # the engraved keys of the header (logical px at 100 %)
REMOVE_KEY = 24      # the × key of a card and the Yenile key of the header (logical px at 100 %)
SLACK = 6            # a few pixels over what the keys need before they go under the title
REFRESH_MS = 900     # the Yenile key rests this long after a click


class DevicePicker(QWidget):
    open_requested = Signal(object)      # Device
    open_multi_requested = Signal()      # "Çoklu görünüm": every ready phone, opened straight into the shared grid
    open_all_requested = Signal()        # "Hepsini yansıt": every ready phone, each in a tab of its own
    open_windows_requested = Signal()    # every ready phone, each in a window of its own (a mirrored one moves out, its connection untouched)
    wireless_requested = Signal(str)     # "Kablosuz bağla": which pairing the user wants, "qr" or "code" (the Settings > Bağlantı section of that name)
    remove_requested = Signal(object)    # Device: the × of one card (the phone leaves the list; nothing is forgotten)
    refresh_requested = Signal()         # the Yenile key: read the devices and their states again
    agents_requested = Signal()          # "Bağlantıları yönet" of the field at the foot: Settings > AI agents
    drop_requested = Signal(object, QPoint)   # DRAG-MIRROR-01: a ready card dragged out of the main window and let go there (the Device, the global position)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._devices: list[Device] = []
        self._open: set[str] = set()
        self._cards: dict[str, DeviceCard] = {}
        self._drag: CardDrag | None = None
        self.setObjectName("picker")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        looks.sheet(self, CARD_STYLE)

        logo = QLabel()
        dpr = self.devicePixelRatioF() or 1.0
        pixmap = QPixmap(str(asset("logo-256.png")))
        pixmap.setDevicePixelRatio(dpr)
        logo.setPixmap(pixmap.scaled(int(LOGO_SIZE * dpr), int(LOGO_SIZE * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation))
        self.title = title = QLabel(tr("picker.title"))
        looks.sheet(title, "font-weight: 700;"); title.setObjectName("heading")
        sized(title, 20 / 12)                               # 20 px at the default 9 pt, and it grows with the text size
        self.count = QLabel("")
        looks.sheet(self.count, "color: palette(placeholder-text);"); self.count.setObjectName("muted")
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(title)
        titles.addWidget(self.count)
        # the header's actions are engraved KEIS keys alone (their names are in the balloons): compact, the same in every language
        def key(symbol):
            return icons.key_button(symbol, key=HEADER_KEY, focusable=True)

        self.open_all = key("open_all")
        self.open_all.clicked.connect(self.open_all_requested)
        self.open_windows = key("open_windows")
        self.open_windows.clicked.connect(self.open_windows_requested)
        self.open_multi = key("grid")
        self.open_multi.clicked.connect(self.open_multi_requested)
        self.wireless = key("wifi")                            # always there: connecting a phone by Wi-Fi is how a first phone gets onto the list
        self._wireless_menu = QMenu(self.wireless)
        self._wireless_qr = self._wireless_menu.addAction(tr("picker.wireless_qr"))
        self._wireless_code = self._wireless_menu.addAction(tr("picker.wireless_code"))
        self._wireless_qr.triggered.connect(lambda: self.wireless_requested.emit("qr"))
        self._wireless_code.triggered.connect(lambda: self.wireless_requested.emit("code"))
        self.wireless.setMenu(self._wireless_menu)
        self.wireless.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.refresh = key("refresh")
        self.refresh.clicked.connect(self._refresh_clicked)
        self._name_keys()
        self.buttons = QWidget()                              # what needs two or more phones
        self._buttons_layout = QHBoxLayout(self.buttons)
        self._buttons_layout.setContentsMargins(0, 0, 0, 0)
        self._buttons_layout.setSpacing(6)
        for b in (self.open_all, self.open_windows, self.open_multi):
            self._buttons_layout.addWidget(b)
        self.tools = QWidget()                               # connect without a cable, refresh
        self._tools_layout = QHBoxLayout(self.tools)
        self._tools_layout.setContentsMargins(0, 0, 0, 0)
        self._tools_layout.setSpacing(6)
        self._tools_layout.addWidget(self.wireless)
        self._tools_layout.addWidget(self.refresh)
        self.right = QWidget()
        right = QHBoxLayout(self.right)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(16)
        right.addWidget(self.buttons)
        right.addWidget(self.tools)
        header = QHBoxLayout()
        header.setSpacing(12)
        header.addWidget(logo)
        self._words = words = QWidget()                      # title and count: as high as they were beside the 57 px shield, centred on the (larger) shield
        words.setLayout(titles)
        titles.setContentsMargins(0, 0, 0, 0)
        words.setMinimumHeight(px(TITLE_ROW))
        words.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        header.addWidget(words, 1, Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.right, 0, Qt.AlignmentFlag.AlignVCenter)
        self._header = header

        self.list = CardList()
        self.list.setSpacing(6)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.itemActivated.connect(lambda _item: self._open_selected())     # double click or Enter
        self.list.itemSelectionChanged.connect(self._on_selection)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        layout.addLayout(header)
        self._layout = layout
        self._buttons_below = False
        layout.addWidget(self.list, 1)
        self.agents = AgentsBar()                             # fixed at the foot: the list scrolls above it
        self.agents.manage_requested.connect(self.agents_requested)
        layout.addWidget(self.agents)
        for key in (self.open_all, self.open_windows, self.open_multi, self.wireless, self.refresh):      # keyboard focus (and its frame) only by the Tab key, never from a mouse click
            key.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._update_buttons()
        texts.changed.connect(self.retranslate)
        text_size.changed.connect(self.rescale)

    def _name_keys(self) -> None:
        """Each key's short balloon and its whole name (screen readers, and a program that drives the window)."""
        for key, name, tip in ((self.open_all, "picker.open_all", "picker.open_all"), (self.open_windows, "picker.open_windows", "picker.open_windows"),
                               (self.open_multi, "multi.menu", "multi.menu"), (self.wireless, "picker.wireless", "picker.wireless"), (self.refresh, "devices.refresh", "tip.refresh")):
            key.setText(tr(name))
            key.setAccessibleName(tr(name))
            balloons.say(key, tr(tip))

    def rescale(self):
        """The text size changed: the title row is sized again (the keys size themselves), then the header and the cards are placed again."""
        self._words.setMinimumHeight(px(TITLE_ROW))
        self.restyle()
        self._place_buttons()
        self._fit_cards()
        self.updateGeometry()

    def enable_drag(self, window, can_drag, preview_of=None) -> None:
        """KASA Drag & Mirror: a ready card can be dragged out of `window`; `can_drag(device)` says which one may go now (see card_drag.py)."""
        self._drag = CardDrag(window, can_drag, preview_of, self)
        self._drag.drop_requested.connect(self.drop_requested)
        for card in self._cards.values():
            self._drag.attach(card)

    def retranslate(self):
        """The language changed: titles, buttons, cards, counts and hints are written again."""
        self.title.setText(tr("picker.title"))
        self._name_keys()
        self.agents.retranslate()
        self._wireless_qr.setText(tr("picker.wireless_qr"))
        self._wireless_code.setText(tr("picker.wireless_code"))
        self.set_devices(self._devices)
        self._place_buttons()

    def changeEvent(self, event):                                 # noqa: N802 (Qt name)
        super().changeEvent(event)
        if event.type() in (QEvent.Type.ApplicationPaletteChange, QEvent.Type.PaletteChange) and hasattr(self, "open_multi") and not getattr(self, "_restyling", False):
            self._restyling = True
            QTimer.singleShot(0, self._restyle_once)              # the icons are made in the new colours (they were left in the old ones after a theme change)

    def _restyle_once(self):
        try:
            self.restyle()
        finally:
            self._restyling = False

    def restyle(self):
        """Style sheets freeze the palette they were applied with: apply them again after a theme change."""
        looks.sheet(self, CARD_STYLE)
        for key in (self.open_all, self.open_windows, self.open_multi, self.wireless, self.refresh):
            key.update()
        self.agents.restyle()
        for card in self._cards.values():
            card.restyle()
        self.list.refresh()                  # the engraved logo gets the new theme's colours

    def minimumSizeHint(self):
        # A hidden tab must not decide how narrow the whole window can get; the window grows to
        # fit_width() when this page is shown.
        return QSize(160, 200)

    def card_room(self) -> int:
        """The height the list needs to show one whole card."""
        first = self.list.item(0)
        return (first.sizeHint().height() if first is not None else px(90)) + 2 * self.list.spacing()

    def fit_width(self) -> int:
        return px(440)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        old = event.oldSize()
        if not old.isValid() or old.width() != event.size().width():        # the cards and the buttons depend on the width alone: a change of the height only asks nothing of them
            self._place_buttons(words_changed=False)             # (only the room changed: the words and their sizes are as they were)
            self._fit_cards()

    def _place_buttons(self, words_changed: bool = True):
        """The keys sit on the title line when it has the room (the title and the count keep what they need), else on a line of their own under it."""
        self.right.layout().invalidate()
        need = self.right.sizeHint().width() + px(SLACK)
        header_free = self.width() - 40 - px(LOGO_SIZE) - 12 - 12 - max(self.title.sizeHint().width(), self.count.sizeHint().width(), 120)
        below = header_free < need
        if below != self._buttons_below:
            self._buttons_below = below
            if below:
                self._header.removeWidget(self.right)
                self._layout.insertWidget(1, self.right, 0, Qt.AlignmentFlag.AlignLeft)
            else:
                self._layout.removeWidget(self.right)
                self._header.addWidget(self.right, 0, Qt.AlignmentFlag.AlignVCenter)

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_cards()

    def _fit_cards(self):
        """Every card is as wide as the list; re-measured whenever the window changes size."""
        width = max(100, self.list.viewport().width() - 2 * self.list.spacing())
        for i in range(self.list.count()):
            item = self.list.item(i)
            card = self._cards.get(item.data(Qt.ItemDataRole.UserRole))
            height = card.height_for(width) + 2 if card is not None else item.sizeHint().height()
            item.setSizeHint(QSize(width, height))
        self.list.doItemsLayout()

    def set_devices(self, devices: list[Device]):
        self._devices = devices
        selected = self._selected_serial()
        self.list.clear()
        self._cards.clear()
        for d in devices:
            card = DeviceCard(d, d.serial in self._open)
            card.open_clicked.connect(self.open_requested)
            card.remove_clicked.connect(self.remove_requested)
            if self._drag is not None:
                self._drag.attach(card)
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, d.serial)
            item.setSizeHint(QSize(100, card.sizeHint().height() + 2))
            if not d.usable:
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)      # cannot be opened or selected
            self.list.addItem(item)
            self.list.setItemWidget(item, card)
            self._cards[d.serial] = card
            if d.serial == selected and d.usable:
                item.setSelected(True)
        if not devices:
            self.count.setText(tr("picker.none"))
        else:
            ready = sum(1 for d in devices if d.usable)
            self.count.setText(tr("picker.count", total=len(devices), ready=ready))
        if self.list.count() and not self.list.selectedItems():
            for i in range(self.list.count()):
                if self.list.item(i).flags() & Qt.ItemFlag.ItemIsEnabled:
                    self.list.setCurrentRow(i)
                    break
        self._on_selection()
        self._update_buttons()
        self._fit_cards()
        QTimer.singleShot(0, self._fit_cards)                # once more when the cards are laid out for real

    def _refresh_clicked(self):
        self.refresh.setEnabled(False)
        QTimer.singleShot(REFRESH_MS, lambda: self.refresh.setEnabled(True))
        self.refresh_requested.emit()

    def mark_open(self, serial: str, is_open: bool):
        (self._open.add if is_open else self._open.discard)(serial)
        self.set_devices(self._devices)

    def open_all_ready(self):
        for d in self.ready_unopened():
            self.open_requested.emit(d)

    def ready_unopened(self) -> list[Device]:
        """The phones that can be mirrored and are not mirrored yet."""
        return [d for d in self._devices if d.usable and d.serial not in self._open]

    def _selected_serial(self):
        items = self.list.selectedItems()
        return items[0].data(Qt.ItemDataRole.UserRole) if items else None

    def _on_selection(self):
        chosen = self._selected_serial()
        for serial, card in self._cards.items():
            card.set_selected(serial == chosen)

    def _open_selected(self):
        serial = self._selected_serial()
        for d in self._devices:
            if d.serial == serial and d.usable:
                self.open_requested.emit(d)

    def _update_buttons(self):
        ready = [d for d in self._devices if d.usable]
        many = len(ready) >= 2                                   # "mirror all" and "multi view" only mean something when there are at least two phones to mirror
        self.buttons.setVisible(many)
        self.open_all.setVisible(many)
        self.open_windows.setVisible(many)
        self.open_multi.setVisible(many)
        self.open_all.setEnabled(len([d for d in ready if d.serial not in self._open]) > 0)
        self.open_multi.setEnabled(True)                         # (also when they are all open already: it then shows them together)
        self._place_buttons()

