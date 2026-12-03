# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The pages of the Settings window, one per category. A page only arranges settings that already exist: each control reads its value from the arm that keeps it (through
the hooks the brain handed over) and gives a change straight back, so it applies at once. A setting whose hook is missing is simply not shown. Nothing new is invented here."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDateTime, QLocale, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import QFrame, QLabel, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ... import APP_NAME, CONTACT_EMAIL, DEVELOPER, LICENSE_ID, PUBLISHER, SOURCE_URL, __version__
from ...host import save_places
from ...ports import SettingsHooks, textsize, tr
from .about_cards import AboutHeader, LinkCard
from .widgets import ButtonRow, Card, Combo, DiagInput, FolderControl, PathField, Row, Switch


class Page(QScrollArea):
    """One category: a big title, then groups (cards) of rows. It can be told to speak a new language and to read every value again."""

    def __init__(self, title_key: str):
        super().__init__()
        self.title_key = title_key
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("pagebody")
        self._lay = QVBoxLayout(body)
        self._lay.setContentsMargins(28, 22, 28, 28)
        self._lay.setSpacing(10)
        self.heading = QLabel()
        self.heading.setObjectName("pagetitle")
        textsize.sized(self.heading, 1.0, 9, QFont.Weight.DemiBold)          # the window's own size plus 9 points: it follows the text size, also when it changes
        self.heading.setWordWrap(True)
        self._lay.addWidget(self.heading)
        self._lay.addStretch(1)
        self.setWidget(body)
        self.cards: list[Card] = []
        self._heads: list[tuple[QLabel, str]] = []
        self._fillers: list = []                  # write the texts of a control that lists words (a combo box)
        self._readers: list = []                  # read a value from the arm that keeps it
        self.rows: dict[str, Row] = {}

    def resizeEvent(self, event):
        narrow = event.size().width() < 470
        side = 14 if narrow else 28                          # a narrow window gives the cards the room the margins would take
        m = self._lay.contentsMargins()
        if m.left() != side:
            self._lay.setContentsMargins(side, m.top(), side, m.bottom())
        super().resizeEvent(event)

    # ---- building -------------------------------------------------------------------------------------------

    def group(self, heading_key: str = "", part: str = "") -> Card:
        """A card, under a heading when `heading_key` is given. `part` names the group, so it can be scrolled to."""
        holder = QWidget()
        if part:
            holder.setObjectName(f"section_{part}")
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        if heading_key:
            label = QLabel()
            label.setObjectName("grouptitle")
            textsize.sized(label, 1.0, 2, QFont.Weight.DemiBold)
            box.addWidget(label)
            self._heads.append((label, heading_key))
        card = Card()
        box.addWidget(card)
        self.add_widget(holder)
        self.cards.append(card)
        return card

    def add_widget(self, widget: QWidget) -> QWidget:
        self._lay.insertWidget(self._lay.count() - 1, widget)
        return widget

    def _add(self, card: Card, name: str, row: Row) -> Row:
        self.rows[name] = row
        return card.add(row)

    def combo(self, card: Card, name: str, title_key: str, desc_key: str, choices, get, set_):
        """`choices()` -> [(value, text)] in the current language; `get()` -> the value now; `set_(value)` applies a new one."""
        box = Combo()

        def fill():
            box.blockSignals(True)
            box.clear()
            for value, text in choices():
                box.addItem(text, value)
            box.blockSignals(False)
            read()

        def read():
            i = box.findData(get())
            box.blockSignals(True)
            box.setCurrentIndex(max(0, i))
            box.blockSignals(False)

        box.activated.connect(lambda index: set_(box.itemData(index)))
        self._fillers.append(fill)
        self._readers.append(read)
        self._add(card, name, Row(box, title_key, desc_key))
        return box

    def switch(self, card: Card, name: str, title_key: str, desc_key: str, get, set_):
        sw = Switch()

        def read():
            sw.blockSignals(True)
            sw.setChecked(bool(get()))
            sw.blockSignals(False)

        sw.toggled.connect(lambda on: set_(on))
        self._readers.append(read)
        self._add(card, name, Row(sw, title_key, desc_key))
        return sw

    def buttons(self, card: Card, name: str, title_key: str, desc_key: str, items):
        """`items`: [(button text key, callback)]; a button that has nothing to do is greyed out through `enabled` (see about)."""
        holder = ButtonRow()
        made = []
        for key, callback in items:
            b = QPushButton()
            b.clicked.connect(lambda _c=False, cb=callback: cb())
            holder.add(b)
            made.append((b, key))
        self._fillers.append(lambda: [b.setText(tr(k)) for b, k in made])
        self._add(card, name, Row(holder, title_key, desc_key))
        return [b for b, _ in made]

    def folder(self, card: Card, name: str, title_key: str, desc_key: str, get, set_, open_, choose_key: str) -> FolderControl:
        control = FolderControl(get, set_, open_, choose_key)
        self._readers.append(control.refresh)
        self._add(card, name, Row(control, title_key, desc_key, stacked=True))
        return control

    # ---- following the language and the other places a value can change ------------------------------------------

    def scroll_to(self, part: str):
        """Bring one part of the page (a widget named section_<part>) to the top of the view. A page that was only just built has no sizes yet and a part may still move
        (a QR code appears), so the move is repeated a moment later; the user's own scrolling is not fought after that."""
        def go():
            target = self.widget().findChild(QWidget, f"section_{part}")
            if target is None:
                return
            self.widget().layout().activate()
            self.verticalScrollBar().setValue(max(0, target.mapTo(self.widget(), QPoint(0, 0)).y() - 12))
        for delay in (0, 150, 400):
            QTimer.singleShot(delay, go)

    def retranslate(self):
        self.heading.setText(tr(self.title_key))
        for label, key in self._heads:
            label.setText(tr(key))
        for card in self.cards:
            card.retranslate()
        for fill in self._fillers:
            fill()

    def refresh(self):
        for read in self._readers:
            read()


def build_pages(h: SettingsHooks) -> list[tuple[str, str, Page]]:
    """[(key, icon, page)] for the categories, in the order of the list on the left. A category with nothing to show is left out."""
    pages: list[tuple[str, str, Page]] = [("general", "general", _general(h)), ("files", "files", _files(h))]
    if h.wireless_panel is not None or h.awake_get is not None or h.device_cards is not None:
        pages.append(("connection", "connection", _connection(h)))
    if h.update_auto_get is not None or h.update_check is not None:      # (a Store copy has only the check: the page stays, with the Store's own note)
        pages.append(("updates", "updates", _updates(h)))
    pages.append(("about", "about", _about(h)))
    return pages


def _general(h: SettingsHooks) -> Page:
    p = Page("settings.cat.general")                        # language, theme, window, real size and picture
    if h.language is not None or h.theme_get is not None:
        card = p.group("settings.grp.look")
        if h.language is not None:
            p.combo(card, "language", "menu.language", "", lambda: [(c, n) for c, n in h.language.languages()], h.language.current, h.language.choose)
        if h.theme_get is not None:
            p.combo(card, "theme", "menu.theme", "", lambda: [(m, tr(k)) for m, k in h.theme_choices], h.theme_get, h.theme_set)
        if h.text_size_get is not None:
            p.combo(card, "textsize", "settings.text_size", "settings.text_size_desc", lambda: [(v, f"{v} %") for v in h.text_size_choices], h.text_size_get, h.text_size_set)
    if h.aspect_lock_get is not None or h.scroll_hint_get is not None:
        card = p.group("settings.grp.window")
        if h.aspect_lock_get is not None:
            p.switch(card, "lock", "fit.lock", "fit.lock_tip", h.aspect_lock_get, h.aspect_lock_set)
        if h.scroll_hint_get is not None:
            p.switch(card, "scroll", "scrollhint.menu", "scrollhint.text", h.scroll_hint_get, h.scroll_hint_set)
    if h.screen_sizes is not None:
        SizeCard(p, h)
    if h.quality_get is not None:
        p.combo(p.group("settings.grp.picture"), "quality", "settings.default_quality", "settings.quality_desc", lambda: [(v, tr(k)) for v, k in h.quality_choices], h.quality_get, h.quality_set)
    if h.phones is not None and h.audio_get is not None:
        _phone_sound(p, p.group("settings.grp.sound", "audio"), h)
    if h.reset is not None:
        _reset(p, h)
    return p


def _reset(page: Page, h: SettingsHooks):
    """The preferences of this window go back to their defaults, after the user said yes. Files, wireless pairings and connection permissions are never part of it."""
    card = page.group("settings.grp.reset", "reset")
    done = QLabel()
    done.setObjectName("rowdesc")
    done.setWordWrap(True)
    done.setVisible(False)

    def ask():
        box = QMessageBox(page)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("settings.reset_ask_title"))
        box.setText(tr("settings.reset_ask"))
        go = box.addButton(tr("settings.reset_button"), QMessageBox.ButtonRole.AcceptRole)
        stay = box.addButton(tr("settings.reset_cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(stay)                          # Enter or Esc does not reset anything
        box.setEscapeButton(stay)
        box.exec()
        if box.clickedButton() is go:
            h.reset()
            done.setText(tr("settings.reset_done"))
            done.setVisible(True)

    page.buttons(card, "reset", "settings.reset_title", "settings.reset_desc", [("settings.reset_button", ask)])
    page._fillers.append(lambda: done.setText(tr("settings.reset_done")) if done.isVisible() else None)
    card.add_widget(done) if hasattr(card, "add_widget") else page.add_widget(done)


def _files(h: SettingsHooks) -> Page:
    """Where things are saved: three independent cards (screenshots, recordings, the file window's folder on this computer)."""
    p = Page("settings.cat.files_records")
    p.folder(p.group("places.shots", "shots"), "shots", "settings.folder", "settings.shots_desc", lambda: save_places.folder(save_places.SHOTS), lambda path: save_places.choose(save_places.SHOTS, path),
             lambda: save_places.open_folder(save_places.SHOTS), "places.choose_shots")
    p.folder(p.group("settings.grp.videos", "videos"), "videos", "settings.folder", "settings.videos_desc", lambda: save_places.folder(save_places.VIDEOS), lambda path: save_places.choose(save_places.VIDEOS, path),
             lambda: save_places.open_folder(save_places.VIDEOS), "places.choose_videos")
    if h.pc_folder_get is not None:
        transfer = p.group("settings.cat.files", "transfer")
        p.folder(transfer, "pc_folder", "settings.drop_title", "settings.drop_desc", h.pc_folder_get, lambda path: h.pc_folder_set(str(path)),
                 lambda: save_places.open_path(Path(h.pc_folder_get())), "settings.drop_title")
        if h.phones is not None and h.phone_folder_get is not None:
            _phone_folder(p, transfer, h)
    return p


def _connection(h: SettingsHooks) -> Page:
    p = Page("settings.cat.connection")
    if h.awake_get is not None:
        p.switch(p.group(), "awake", "awake.toggle", "awake.tip", h.awake_get, h.awake_set)
    if h.device_cards is not None:
        holder = QWidget()
        holder.setObjectName("section_devices")
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        p.devices = h.device_cards()                                      # (it carries its own heading with the count, and the two shared actions beside it)
        lay.addWidget(p.devices)
        p.add_widget(holder)
    if h.wireless_panel is not None:
        p.wireless = p.add_widget(h.wireless_panel())
        if hasattr(p.wireless, "changed"):
            p.wireless.changed.connect(lambda: p.scroll_to("devices"))      # a phone was paired or connected: the view goes to the connected phones, where it appears
    return p


def _updates(h: SettingsHooks) -> Page:
    p = Page("settings.cat.updates")
    card = p.group()
    if h.update_auto_get is None:                      # a Microsoft Store copy: the Store updates it; the button opens the Store's own page
        if h.update_check is not None:
            p.buttons(card, "check", "update.check", "settings.updates_store", [("settings.check_now", h.update_check)])
        return p

    def switched(on: bool):
        h.update_auto_set(on)
        p.refresh()

    p.switch(card, "auto", "update.auto", "settings.updates_desc", h.update_auto_get, switched)
    if h.update_schedule_get is not None:
        def put(index: int, value):
            current = list(h.update_schedule_get())
            current[index] = value
            h.update_schedule_set(*current)
            p.refresh()

        def locale() -> QLocale:
            return QLocale((h.language.current() if h.language is not None else "en").replace("-", "_"))

        def times():
            slots = [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 30)]
            chosen = h.update_schedule_get()[2]
            return [(t, t) for t in sorted(set(slots) | {chosen})]

        p.combo(card, "frequency", "settings.frequency", "", lambda: [("daily", tr("settings.daily")), ("weekly", tr("settings.weekly"))], lambda: h.update_schedule_get()[0], lambda v: put(0, v))
        p.combo(card, "weekday", "settings.day", "", lambda: [(d, locale().dayName(d + 1)) for d in range(7)], lambda: h.update_schedule_get()[1], lambda v: put(1, v))
        p.combo(card, "time", "settings.time", "", times, lambda: h.update_schedule_get()[2], lambda v: put(2, v))

        def schedule_state():
            on = bool(h.update_auto_get())
            for name in ("frequency", "weekday", "time"):
                p.rows[name].setEnabled(on)                       # off: the fields rest, the choices are kept
            p.rows["weekday"].set_shown(h.update_schedule_get()[0] == "weekly")

        p._readers.append(schedule_state)
        if h.update_last is not None:
            value = QLabel()
            value.setObjectName("rowdesc")
            value.setWordWrap(True)

            def last():
                when, status, version = h.update_last()
                if not status:
                    value.setText(tr("settings.last_never"))
                    return
                stamp = locale().toString(QDateTime.fromSecsSinceEpoch(int(when)), QLocale.FormatType.ShortFormat)
                key = {"current": "settings.last_current", "update": "settings.last_found", "failed": "settings.last_failed"}[status]
                value.setText(tr(key, time=stamp, version=version))

            p._readers.append(last)
            p._add(card, "last", Row(value, "settings.last_check", stacked=True))
    if h.update_check is not None:
        p.buttons(card, "check", "update.check", "", [("settings.check_now", h.update_check)])
    return p


class PhonePicker:
    """The row "Telefon" of a per-phone setting: the ready phones (the one in front first). With none, it rests and says so. Nothing connects to a phone from here."""

    def __init__(self, page: Page, card: Card, name: str, h: SettingsHooks, chosen):
        self.serial = ""
        self.title = ""
        self._h, self._chosen = h, chosen                    # chosen(): the dependent rows read the picked phone
        self.box = Combo()
        self.box.activated.connect(self._picked)
        self.row = Row(self.box, "settings.which_phone")
        self.row.dynamic = lambda: "" if self.serial else tr("settings.no_devices")
        page._add(card, name, self.row)
        page._readers.append(self.read)

    def read(self):
        phones, front = self._h.phones()
        serials = [s for s, _t in phones]
        if self.serial not in serials:
            self.serial = front if front in serials else (serials[0] if serials else "")
        self.box.blockSignals(True)
        self.box.clear()
        for serial, title in phones:
            self.box.addItem(title, serial)
        self.box.setCurrentIndex(max(0, self.box.findData(self.serial)))
        self.box.blockSignals(False)
        self.box.setEnabled(bool(serials))
        self.title = dict(phones).get(self.serial, "")
        self.row.retranslate()
        self._chosen()

    def _picked(self, index: int):
        self.serial = self.box.itemData(index)
        self.read()


def _phone_sound(page: Page, card: Card, h: SettingsHooks):
    switch = Switch()

    def show():
        switch.blockSignals(True)
        switch.setChecked(bool(picker.serial) and h.audio_get(picker.serial))
        switch.blockSignals(False)
        switch.setEnabled(bool(picker.serial))

    picker = PhonePicker(page, card, "sound_phone", h, show)
    switch.toggled.connect(lambda on: picker.serial and h.audio_set(picker.serial, on))
    page._add(card, "sound", Row(switch, "audio.toggle", "audio.tip"))


def _phone_folder(page: Page, card: Card, h: SettingsHooks):
    def ask():
        if picker.serial and h.phone_folder_choose(picker.serial, picker.title, page.window()):
            show()

    field = PathField(ask)

    def show():
        field.set_path(h.phone_folder_get(picker.serial) if picker.serial else "")
        field.setEnabled(bool(picker.serial))

    picker = PhonePicker(page, card, "folder_phone", h, show)
    page._add(card, "phone_folder", Row(field, "settings.phone_drop", "xfer.set_default_tip", stacked=True))


class SizeCard:
    """Settings > Genel > Gerçek ekran ölçüsü: the monitor's and a phone's diagonal in inches, each with what was detected. A typed number is applied at once when it is a
    believable one; an empty field means automatic; anything else is not applied and says why. No phone connected: its field rests and nothing is claimed."""

    def __init__(self, page: Page, h: SettingsHooks):
        self.h, self.page = h, page
        self._phone = ""                                              # the phone whose size is shown
        card = page.group("size.title", "size")
        intro = QLabel()
        intro.setObjectName("rowdesc")
        intro.setWordWrap(True)
        intro.setContentsMargins(18, 14, 18, 6)
        card.add_widget(intro)
        page._fillers.append(lambda: intro.setText(tr("settings.size_desc")))
        self.monitor = DiagInput(self._apply_monitor)
        self.monitor_row = Row(self.monitor, "size.monitor")
        self.monitor_row.dynamic = lambda: self._detected(self._info["monitor"]["detected"])
        page._add(card, "monitor", self.monitor_row)
        self.picker = Combo()
        self.picker.setMinimumContentsLength(14)
        self.picker.setSizeAdjustPolicy(Combo.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.picker.activated.connect(self._pick)
        self.picker_row = page._add(card, "which_phone", Row(self.picker, "settings.which_phone"))
        self.phone = DiagInput(self._apply_phone)
        self.phone_row = Row(self.phone, "size.phone")
        self.phone_row.dynamic = lambda: self._detected(self._current()["detected"]) if self._current() else tr("settings.no_devices")
        page._add(card, "phone", self.phone_row)
        self.warning = QLabel()
        self.warning.setObjectName("warn")
        self.warning.setWordWrap(True)
        self.warning.setContentsMargins(18, 0, 18, 12)
        self.warning.hide()
        card.add_widget(self.warning)
        self._info = h.screen_sizes()
        page._readers.append(self.read)
        page._fillers.append(self.read)

    def _current(self) -> dict | None:
        return next((x for x in self._info["phones"] if x["serial"] == self._phone), None)

    @staticmethod
    def _detected(inches) -> str:
        return tr("size.found", inches=f"{inches:.1f}") if inches else tr("size.unknown")

    def read(self):
        self._info = self.h.screen_sizes()
        low, high = self._info["range"]
        serials = [x["serial"] for x in self._info["phones"]]
        if self._phone not in serials:
            self._phone = self._info["front"] if self._info["front"] in serials else (serials[0] if serials else "")
        self.picker.blockSignals(True)
        self.picker.clear()
        for x in self._info["phones"]:
            self.picker.addItem(x["title"], x["serial"])
        self.picker.setCurrentIndex(max(0, self.picker.findData(self._phone)))
        self.picker.blockSignals(False)
        self.picker_row.set_shown(len(serials) > 1)
        current = self._current()
        self.monitor.show_value(self._info["monitor"]["value"], low, high)
        self.phone.show_value(current["value"] if current else None, low, high)
        self.phone.setEnabled(current is not None)
        self.monitor_row.retranslate()
        self.phone_row.retranslate()

    def _pick(self, index: int):
        self._phone = self.picker.itemData(index)
        self.phone.setModified(False)
        self.read()

    def _say(self, ok: bool):
        low, high = self._info["range"]
        self.warning.setText("" if ok else tr("settings.size_invalid", min=f"{low:g}", max=f"{high:g}"))
        self.warning.setVisible(not ok)

    def _apply_monitor(self, ok: bool, inches):
        self._say(ok)
        if ok:
            self.h.monitor_diag_set(self._info["monitor"]["name"], inches)
            self.read()

    def _apply_phone(self, ok: bool, inches):
        self._say(ok)
        if ok and self._phone:
            self.h.phone_diag_set(self._phone, inches)
            self.read()


def _about(h: SettingsHooks) -> Page:
    """HAKKINDA-01 (the approved design): the header card (name, version, developer, licence, copyright, the engraved logo, the Support row with its address), the card that opens the
    source repository (free and open source), and the cards of the privacy policy and the licence notices: each a whole-card button, no Open buttons. The About window of the menu is not repeated here."""
    p = Page("settings.cat.about")
    head = AboutHeader(APP_NAME)
    head.link_clicked.connect(lambda: QDesktopServices.openUrl(QUrl(f"mailto:{CONTACT_EMAIL}")))
    p.add_widget(head)
    p._fillers.append(lambda: head.set_texts(tr("settings.about_version", version=__version__),
                                             [(tr("settings.about_dev"), DEVELOPER), (tr("settings.about_lic"), LICENSE_ID), (tr("settings.about_copy"), f"© 2026 {PUBLISHER}")],
                                             tr("settings.about_support"), CONTACT_EMAIL))
    source = LinkCard("github", lambda: QDesktopServices.openUrl(QUrl(SOURCE_URL)))
    p.add_widget(source)
    p._fillers.append(lambda: source.set_texts(tr("settings.about_oss"), tr("settings.about_oss_sub")))
    if h.legal is not None:
        privacy = LinkCard("shield_check", lambda: h.legal.show_privacy(p.window()))
        licences = LinkCard("document", lambda: h.legal.open_licences())
        for card, key in ((privacy, "menu.privacy"), (licences, "menu.licences")):
            p.add_widget(card)
            p._fillers.append(lambda c=card, k=key: c.set_texts(tr(k)))
        p._readers.append(lambda: licences.setEnabled(bool(h.legal.has_licences())))
        p.link_cards = {"source": source, "privacy": privacy, "licences": licences}
    else:
        p.link_cards = {"source": source}
    notes = LinkCard("release_notes", lambda: p.window().show_notes() if hasattr(p.window(), "show_notes") else None)          # the fifth card: what changed in each version
    p.add_widget(notes)
    p._fillers.append(lambda: notes.set_texts(tr("settings.about_notes"), tr("settings.about_notes_sub")))
    p.link_cards["notes"] = notes
    p.header = head
    return p
