# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The wireless connection, as a part of the Settings window (Bağlantı): three sections on one page. QR code (only when asked: show the code, the phone scans it; it can be
cancelled and expires by itself), pairing code (type the six digits and the address the phone shows) and the phones on this network (connect one that was paired before).
Every text is a catalogue key and follows a language change at once. It only shows and asks: the real work is in flows.py, run on a worker thread so the window never
waits for adb. Leaving the page (or closing the window) cancels a waiting pairing and forgets its secret; the network is looked at only while the page is in view."""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, QRegularExpression, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from ...host import adb
from ...ports import texts, tr
from . import flows, known, mdns, qrcode
from .rows import Flex, NetRow
from .payload import Pairing

QR_SECONDS = 120
SECTIONS = (("qr", "wifi.tab_qr"), ("code", "wifi.tab_code"), ("net", "wifi.tab_net"))
_ERRORS = {"wrong_code": "wifi.err_wrong_code", "unreachable": "wifi.err_unreachable", "timeout": "wifi.err_timeout", "expired": "wifi.err_expired", "no_mdns": "wifi.err_no_mdns",
           "not_paired": "wifi.err_not_paired", "bad_code": "wifi.err_bad_code", "bad_address": "wifi.err_bad_address", "failed": "wifi.err_failed", "adb_missing": "wifi.err_adb",
           "cancelled": "wifi.cancelled", "ambiguous": "wifi.err_ambiguous"}


def qr_pixmap(text: str, side: int, ratio: float) -> QPixmap:
    """The QR code of `text` as a picture of about `side` pixels: black modules on white with the four-module quiet zone every scanner needs, whatever the theme is."""
    matrix = qrcode.encode(text)
    n = len(matrix) + 8
    scale = max(3, int(side * ratio) // n)
    img = QImage(n * scale, n * scale, QImage.Format.Format_RGB32)
    img.fill(QColor("white"))
    painter = QPainter(img)
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                painter.fillRect((x + 4) * scale, (y + 4) * scale, scale, scale, QColor("black"))
    painter.end()
    pixmap = QPixmap.fromImage(img)
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


def _say(label: QLabel, text: str, source=None):
    """A status line takes room only while it has something to say. `source`: asks for the same sentence again (in the language of the moment): when the language is changed
    while the sentence is on the screen, it is written again in the new language and not left in the old one."""
    label.setText(text)
    label.setVisible(bool(text))
    label._source = source


class _Bridge(QObject):
    """Results of the worker threads, delivered to the window thread."""
    outcome = Signal(str, object)       # (which flow: "qr" | "code" | "connect", flows.Outcome)
    found = Signal()                    # the phone that scanned the code was found
    listed = Signal(list)               # the services on the network


class WirelessPanel(QWidget):
    paired = Signal(str)                # a phone's own serial number (used only to remember that it was paired here)
    changed = Signal()                  # something connected: the device list will show it
    adb_needed = Signal()               # a wish of the user could not be done because no usable adb is there: the connection preparation window is offered again

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bridge = _Bridge(self)
        self._bridge.outcome.connect(self._on_outcome)
        self._bridge.found.connect(lambda: self._status(tr("wifi.qr_found"), lambda: tr("wifi.qr_found")))
        self._bridge.listed.connect(self._on_listed)
        self._cancel = threading.Event()
        self._cancel.set()                  # nothing is waiting until the user asks for a code
        self._pairing: Pairing | None = None
        self._deadline = 0.0
        self._listing = False
        self._services: list[mdns.Service] = []
        self._rows: list = []               # what the network list shows: (address, remembered name, paired here)
        self._ticks = 0
        self.sections: dict[str, QWidget] = {}
        self.headings: dict[str, QLabel] = {}
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(10)
        self._build_qr()
        self._build_code()
        self._build_net()
        self._tick = QTimer(self)
        self._tick.setInterval(1000)
        self._tick.timeout.connect(self._on_tick)
        texts.changed.connect(self._retext)
        self._retext()

    # ---- the three sections
    def _label(self, wrap=True) -> QLabel:
        lab = QLabel()
        lab.setWordWrap(wrap)
        lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return lab

    def _section(self, name: str) -> QVBoxLayout:
        """A heading and a card under it, like the other settings; the card's layout is returned."""
        box = QWidget()
        box.setObjectName(f"section_{name}")
        heading = QLabel()
        heading.setObjectName("grouptitle")
        font = heading.font()
        font.setPointSizeF(font.pointSizeF() + 2)
        font.setWeight(font.Weight.DemiBold)
        heading.setFont(font)
        card = QFrame()
        card.setObjectName("card")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(18, 14, 18, 14)
        inner.setSpacing(8)
        outer = QVBoxLayout(box)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)
        outer.addWidget(heading)
        outer.addWidget(card)
        self._lay.addWidget(box)
        self.sections[name], self.headings[name] = box, heading
        return inner

    def _build_qr(self):
        lay = self._section("qr")
        self.qr_steps = self._label()
        self.qr_image = QLabel()
        self.qr_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_image.hide()
        self.qr_status = self._label()
        self.qr_status.setObjectName("rowdesc")
        self.qr_status.hide()
        self.qr_time = QLabel()
        self.qr_time.setWordWrap(True)
        self.qr_time.setObjectName("rowdesc")
        self.qr_time.hide()
        self.qr_new = QPushButton()
        self.qr_new.setObjectName("primary")
        self.qr_new.clicked.connect(self.start_qr)
        self.qr_cancel = QPushButton()
        self.qr_cancel.clicked.connect(lambda: self.cancel_qr(tell=True))
        self.qr_cancel.hide()
        words = QWidget()
        column = QVBoxLayout(words)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        column.addWidget(self.qr_status)
        column.addWidget(self.qr_time)
        self.qr_row = Flex(stack_below=380)
        self.qr_row.add(words, 1)
        self.qr_row.add_group([self.qr_new, self.qr_cancel])
        lay.addWidget(self.qr_steps)
        lay.addWidget(self.qr_image)
        lay.addWidget(self.qr_row)

    def _build_code(self):
        lay = self._section("code")
        self.code_steps = self._label()
        self.code_found_label = QLabel()
        self.code_found = QComboBox()
        self.code_found.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.code_found.setMinimumContentsLength(12)
        self.code_found.currentIndexChanged.connect(self._pick_found)
        self.address_label = QLabel()
        self.address = QLineEdit()
        self.address.setPlaceholderText("192.168.1.20:37045")
        self.code_label = QLabel()
        self.code = QLineEdit()
        self.code.setMaxLength(6)
        self.code.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,6}")))
        self.code.setPlaceholderText("123456")
        self.pair_button = QPushButton()
        self.pair_button.setObjectName("primary")
        self.pair_button.clicked.connect(self._pair_by_code)
        self.code_status = self._label()
        self.code_status.setObjectName("rowdesc")
        for label in (self.code_found_label, self.address_label, self.code_label):
            label.setWordWrap(True)                          # long words in any language fit a narrow window

        def field(label, edit) -> QWidget:
            box = QWidget()
            column = QVBoxLayout(box)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(4)
            column.addWidget(label)
            column.addWidget(edit)
            return box

        self.code.setMinimumWidth(90)
        self.address.setMinimumWidth(90)
        self.code_row = Flex(stack_below=400)
        self.code_row.add(field(self.address_label, self.address), 3)
        self.code_row.add(field(self.code_label, self.code), 1)
        for w in (self.code_steps, self.code_found_label, self.code_found, self.code_row):
            lay.addWidget(w)
        bottom = QHBoxLayout()
        self.code_status.setWordWrap(True)
        self.code_status.hide()
        bottom.addWidget(self.code_status, 1)
        bottom.addStretch(0)
        bottom.addWidget(self.pair_button, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(bottom)

    def _build_net(self):
        lay = self._section("net")
        self.net_hint = self._label()
        self.net_list = QListWidget()
        self.net_list.setObjectName("netlist")
        self.net_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.net_list.hide()
        self.net_connect = QPushButton()
        self.net_connect.setObjectName("primary")
        self.net_connect.clicked.connect(self._connect_selected)
        self.net_refresh = QPushButton()
        self.net_refresh.clicked.connect(self._refresh)
        self.manual_title = QLabel()
        self.manual_title.setWordWrap(True)
        font = self.manual_title.font()
        font.setWeight(font.Weight.DemiBold)
        self.manual_title.setFont(font)
        self.net_address = QLineEdit()
        self.net_address.setPlaceholderText("192.168.1.20:37015")
        self.net_address.setMinimumWidth(90)
        self.net_address_connect = QPushButton()
        self.net_address_connect.clicked.connect(self._connect_address)
        self.net_status = self._label()
        self.net_status.setObjectName("rowdesc")
        self.net_status.hide()
        self.net_buttons = Flex(stack_below=300)
        self.net_buttons.add(self.net_status, 1)
        self.net_buttons.add_group([self.net_refresh, self.net_connect])
        manual = QHBoxLayout()
        manual.addWidget(self.net_address, 1)
        manual.addWidget(self.net_address_connect)
        lay.addWidget(self.net_hint)
        lay.addWidget(self.net_list)
        lay.addWidget(self.net_buttons)
        lay.addWidget(self.manual_title)
        lay.addLayout(manual)

    def _retext(self):
        for name, key in SECTIONS:
            self.headings[name].setText(tr(key))
        self.qr_steps.setText(tr("wifi.qr_steps"))
        self.qr_new.setText(tr("wifi.qr_new") if self._pairing is not None else tr("wifi.qr_start"))
        self.qr_cancel.setText(tr("xfer.cancel"))
        self.code_steps.setText(tr("wifi.code_steps"))
        self.code_found_label.setText(tr("wifi.code_phone"))
        self.address_label.setText(tr("wifi.address"))
        self.code_label.setText(tr("wifi.code"))
        self.pair_button.setText(tr("wifi.pair"))
        self.net_hint.setText(tr("wifi.net_hint"))
        self.net_connect.setText(tr("wifi.connect"))
        self.net_refresh.setText(tr("wifi.refresh"))
        for label in (self.qr_status, self.code_status, self.net_status):          # a sentence that is on the screen follows the language too
            source = getattr(label, "_source", None)
            if source is not None:
                label.setText(source())
        self.manual_title.setText(tr("wifi.manual_title"))
        self.net_address.setAccessibleName(tr("wifi.manual_title"))
        self.net_address_connect.setText(tr("wifi.connect"))
        self._fill_services(force=True)

    # ---- in view or not
    def showEvent(self, event):
        super().showEvent(event)
        self._tick.start()
        self._refresh()

    def hideEvent(self, event):
        if not event.spontaneous():                 # (minimising the window changes nothing; leaving the page or closing it ends a waiting pairing)
            self._tick.stop()
            self.cancel_qr()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._tick.stop()
        self.cancel_qr()
        super().closeEvent(event)

    def begin(self, part: str):
        """Asked for from the first screen ("Kablosuz bağla" > QR or code): the QR code is made and shown at once (no second button), or the cursor waits in the address
        field of the pairing code section."""
        if part == "qr":
            self.start_qr()
        elif part == "code":
            self.address.setFocus()

    # ---- QR pairing
    def start_qr(self):
        self._cancel.set()                    # the previous wait (if any) ends
        self._cancel = threading.Event()
        pairing = Pairing()
        self._pairing = pairing
        self._deadline = time.monotonic() + QR_SECONDS
        self.qr_image.setPixmap(qr_pixmap(pairing.text(), 240, self.devicePixelRatioF() or 1.0))
        self.qr_image.show()
        self._status(tr("wifi.qr_waiting"), lambda: tr("wifi.qr_waiting"))
        self.qr_new.setEnabled(False)
        self.qr_new.setText(tr("wifi.qr_new"))
        self.qr_cancel.show()
        cancel = self._cancel

        def work():
            result = flows.pair_with_qr(pairing, cancel, QR_SECONDS, on_found=self._bridge.found.emit)
            if result.kind == "paired":
                result = flows.connect_after_pairing(result, cancel=cancel)
            if not cancel.is_set() or result.kind != "cancelled":
                self._bridge.outcome.emit("qr", result)

        threading.Thread(target=work, name="wifi-qr-pairing", daemon=True).start()
        self._on_tick()

    def cancel_qr(self, tell: bool = False):
        """Stop a waiting pairing, forget its secret and take the picture away."""
        waiting = self._pairing is not None and not self._cancel.is_set()
        self._cancel.set()
        if self._pairing is not None:
            self._pairing.forget()
            self._pairing = None
        self._clear_code()
        if tell and waiting:
            self._status(tr("wifi.cancelled"), lambda: tr("wifi.cancelled"))

    def _clear_code(self):
        self.qr_image.clear()                             # a finished, cancelled or failed attempt leaves no dead code on the screen
        self.qr_image.hide()
        _say(self.qr_time, "")
        self._status("")
        self.qr_cancel.hide()
        self.qr_new.setEnabled(True)
        self.qr_new.setText(tr("wifi.qr_start"))

    def _status(self, text: str, source=None):
        _say(self.qr_status, text, source)

    def _on_tick(self):
        if self._pairing is not None and not self._cancel.is_set():
            left = max(0, int(self._deadline - time.monotonic()))
            _say(self.qr_time, tr("wifi.qr_left", seconds=left))
        self._ticks += 1
        if self._ticks % 3 == 0:                           # the network is looked at every three seconds, not every second
            self._refresh()

    # ---- pairing code
    def _pick_found(self, index: int):
        if index > 0 and index - 1 < len(self._pairing_services()):
            self.address.setText(self._pairing_services()[index - 1].address)

    def _pairing_services(self) -> list[mdns.Service]:
        return [s for s in self._services if s.kind == "pairing" and not s.name.startswith("studio-")]

    def _pair_by_code(self):
        address, code = self.address.text().strip(), self.code.text().strip()
        _say(self.code_status, tr("wifi.pairing"), lambda: tr("wifi.pairing"))
        self.pair_button.setEnabled(False)
        cancel = threading.Event()

        def work():
            result = flows.pair_with_code(address, code, cancel)
            if result.kind == "paired":
                result = flows.connect_after_pairing(result)
            self._bridge.outcome.emit("code", result)

        threading.Thread(target=work, name="wifi-code-pairing", daemon=True).start()

    # ---- the network
    def _refresh(self):
        if self._listing or not self.isVisible():
            return
        self._listing = True

        def work():
            try:
                listed = mdns.parse_services(adb.mdns_services())
            except Exception:
                listed = []
            self._bridge.listed.emit(listed)

        threading.Thread(target=work, name="wifi-listing", daemon=True).start()

    def _on_listed(self, listed: list):
        self._listing = False
        self._services = listed
        self._fill_services()

    def _fill_services(self, force: bool = False):
        current = self.code_found.currentText()
        self.code_found.blockSignals(True)
        self.code_found.clear()
        pairing = self._pairing_services()
        self.code_found.addItem(tr("wifi.code_none") if not pairing else tr("wifi.code_choose"))
        for s in pairing:
            self.code_found.addItem(s.address)
        chosen = self.code_found.findText(current)
        self.code_found.setCurrentIndex(max(0, chosen))
        self.code_found.blockSignals(False)
        found = [s for s in self._services if s.kind == "connect"]
        rows = [(s.address, known.name_of(s.hardware_serial), known.fingerprint(s.hardware_serial) in known.known() if s.hardware_serial else False) for s in found]
        if force or rows != self._rows:                                 # written again only when something changed: the choice stays where it is
            picked = self._rows[self.net_list.currentRow()][0] if 0 <= self.net_list.currentRow() < len(self._rows) else ""
            self._rows = rows
            self.net_list.clear()
            for address, name, paired in rows:
                row = NetRow(name or tr("wifi.unknown_device"), tr("wifi.state_paired") if paired else tr("wifi.state_unpaired"), address)
                item = QListWidgetItem(self.net_list)
                item.setData(Qt.ItemDataRole.UserRole, address)
                item.setSizeHint(QSize(0, row.sizeHint().height()))
                self.net_list.setItemWidget(item, row)
                if address == picked:
                    self.net_list.setCurrentItem(item)
            self.net_list.setVisible(bool(rows))
            if rows:                                                     # as tall as its rows (four at most, then it scrolls): no empty space
                self.net_list.setFixedHeight(min(len(rows), 4) * self.net_list.sizeHintForRow(0) + 2 * self.net_list.frameWidth() + 6)
        if not found:
            _say(self.net_status, tr("wifi.net_none"), lambda: tr("wifi.net_none"))
        elif self.net_status.text() == tr("wifi.net_none"):
            _say(self.net_status, "")

    def _connect_selected(self):
        row = self.net_list.currentRow()
        found = [s for s in self._services if s.kind == "connect"]
        if 0 <= row < len(found):
            self._connect(found[row].address)

    def _connect_address(self):
        self._connect(self.net_address.text().strip())

    def _connect(self, address: str):
        _say(self.net_status, tr("wifi.connecting"), lambda: tr("wifi.connecting"))

        def work():
            self._bridge.outcome.emit("connect", flows.connect_to(address))

        threading.Thread(target=work, name="wifi-connect", daemon=True).start()

    # ---- results
    def _on_outcome(self, flow: str, result):
        text = self._message(result)
        again = lambda: self._message(result)                  # noqa: E731  (the same result in the language of the moment)
        if flow == "qr":
            self._pairing = None
            self._clear_code()
            self._status(text, again)
        elif flow == "code":
            self.pair_button.setEnabled(True)
            _say(self.code_status, text, again)
            self.code.clear()
        else:
            _say(self.net_status, text, again)
        if result.kind == "adb_missing":
            self.adb_needed.emit()
        if result.kind in ("paired", "connected"):
            if result.serial:
                self.paired.emit(result.serial)
            self.changed.emit()

    def _message(self, result) -> str:
        if result.kind == "connected":
            return tr("wifi.connected")
        if result.kind == "paired":
            return tr("wifi.paired")
        return tr(_ERRORS.get(result.kind, "wifi.err_failed"))
