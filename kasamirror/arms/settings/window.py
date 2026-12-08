# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Settings window: the categories as an icon list on the left, the settings of the chosen category on the right. It is a window of its own (the phones keep mirroring
behind it). It applies every change at once, follows the language and the theme while open, reads the values again whenever it is shown or brought to the front (a setting
may have been changed in a menu meanwhile), and when it is narrow the list shrinks to its icons so that nothing is cut or has to scroll sideways."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QListWidgetItem, QStackedWidget, QWidget

from ...ports import looks, SettingsHooks, texts, tr
from . import look
from .pages import build_pages

COMPACT_BELOW = 600            # narrower than this: the category list shows only its icons
NAV_WIDE, NAV_COMPACT = 220, 58


class SettingsWindow(QWidget):
    def __init__(self, hooks: SettingsHooks):
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("settingswin")
        self.setMinimumSize(380, 360)
        self.resize(860, 580)
        self._compact = False
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setIconSize(QSize(look.ICON, look.ICON))
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.stack = QStackedWidget()
        self.pages: dict[str, tuple[str, object]] = {}              # key -> (icon kind, page)
        for key, icon, page in build_pages(hooks):
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.nav.addItem(item)
            self.stack.addWidget(page)
            self.pages[key] = (icon, page)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.itemClicked.connect(lambda item: self.stack.setCurrentIndex(self.nav.row(item)))      # (a click on About while its Release Notes are open brings About back)
        self.notes = None                                         # the Release Notes page of About: built the first time it is asked for
        self._language = hooks.language
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.nav)
        lay.addWidget(self.stack, 1)
        texts.changed.connect(self.retranslate)
        looks.sheet(self, look.sheet)
        self.nav.setCurrentRow(0)
        self.retranslate()

    # ---- which category -----------------------------------------------------------------------------------------

    def select(self, key: str):
        key = {"video": "files", "capture": "files", "appearance": "general"}.get(key, key)        # (categories that were joined with another)
        for i in range(self.nav.count()):
            if self.nav.item(i).data(Qt.ItemDataRole.UserRole) == key:
                self.nav.setCurrentRow(i)
                return

    def show_notes(self):
        """The Release Notes of About replace the page in the right half (a way back is on the page); the category list stays."""
        if self.notes is None:
            from .notes_page import NotesPage
            self.notes = NotesPage(lambda: self._language.current() if self._language is not None else "en", lambda: self.select("about") or self.stack.setCurrentIndex(self.nav.currentRow()))
            self.stack.addWidget(self.notes)
        self.stack.setCurrentWidget(self.notes)

    def current_key(self) -> str:
        item = self.nav.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else ""

    def show_part(self, part: str):
        """Scroll the chosen category to one of its parts (a widget named section_<part>). A pairing asked for from the first screen also begins: the QR code appears at once,
        the pairing code field waits for the address."""
        def go():
            if part == "notes":
                self.show_notes()
                return
            page = self.stack.currentWidget()
            if page is None or not hasattr(page, "scroll_to"):
                return
            panel = getattr(page, "wireless", None)
            if part in ("qr", "code") and panel is not None and hasattr(panel, "begin"):
                panel.begin(part)
            page.scroll_to(part)
        QTimer.singleShot(60, go)                      # once the window is shown

    # ---- words, colours, size ------------------------------------------------------------------------------------

    def retranslate(self):
        self.setWindowTitle(tr("settings.title"))
        for i in range(self.nav.count()):
            item = self.nav.item(i)
            key = item.data(Qt.ItemDataRole.UserRole)
            icon, page = self.pages[key]
            item.setIcon(look.category_icon(icon))
            item.setText("" if self._compact else tr(page.title_key))
            item.setToolTip(tr(page.title_key))
            item.setSizeHint(QSize(0, 44))
        for _icon, page in self.pages.values():
            page.retranslate()
        if self.notes is not None:
            self.notes.retranslate()
        self._fit_nav()

    def _icons(self):
        for i in range(self.nav.count()):
            self.nav.item(i).setIcon(look.category_icon(self.pages[self.nav.item(i).data(Qt.ItemDataRole.UserRole)][0]))

    def _fit_nav(self):
        compact = self.width() < COMPACT_BELOW
        self._compact = compact
        self.nav.setFixedWidth(NAV_COMPACT if compact else NAV_WIDE)
        for i in range(self.nav.count()):
            page = self.pages[self.nav.item(i).data(Qt.ItemDataRole.UserRole)][1]
            self.nav.item(i).setText("" if compact else tr(page.title_key))
        self.nav.setIconSize(QSize(look.ICON + (2 if compact else 0), look.ICON + (2 if compact else 0)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if (self.width() < COMPACT_BELOW) != self._compact:
            self._fit_nav()

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            looks.refresh(self)                                    # (the colours follow a change of theme; set only when the sheet really changed)
            self._icons()
        elif event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.refresh()                                         # something may have been changed in a menu meanwhile
        super().changeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def show_phone(self, row: str, serial: str):
        for _icon, page in self.pages.values():
            for picker in page.pickers:
                if getattr(picker, "name", "") == row:
                    picker.show_phone(serial)

    def refresh(self):
        for _icon, page in self.pages.values():
            page.refresh()
