# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Workspace arm: everything the user sees around the phones: the window, the tabs, the device picker,
windows of their own, the look. Its control centre is WorkspaceArm; the files are its suckers:

  main_window   window, tabs, menu
  phone_tab     one phone's tab, built from the Actions other arms offer
  picker        the list of connected phones
  floating      a phone in a window of its own
  multi_view    several phones in one window, in a balanced grid (multi_layout.py is its arithmetic)
  window_fit    window follows the phone's shape (fit, real pixels, full screen, aspect lock)
  aspect_lock   keeps the shape while the user drags an edge
  theme         light/dark look, Windows-following default, remembered choice
  window_place  every window of the program is kept inside its screen (opening, other screens, other scales)
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from ...ports import Action, CanvasPort, Device, LanguagePort, LegalPort, PhoneLinkPort
from . import window_layout as wl
from . import group_capture, menu_prefs
from .app_icon import app_icon
from .device_cards import DeviceCards
from .device_list_edit import DismissedDevices, SeenConnections
from .control_source import WorkspaceControl
from .main_window import MainWindow
from .phone_tab import PhoneTab
from .scroll_hint import setting as scroll_hint_setting
from .magnet_setting import setting as snap_setting
from .multi_layout import MAX_COLUMNS, MODES
from .multi_setting import setting as multi_setting
from . import scale as text_scale
from .scale import apply_system_text_scale
from .theme import CHOICES, DEFAULT, Look
from .window_fit import lock_setting
from .window_memory import WindowMemory, load_aspect_lock
from .window_place import stop_watching, watch_windows


class WorkspaceArm(QObject):
    open_requested = Signal(object)      # Device the user chose in the picker
    phone_closed = Signal(str)           # serial of a phone whose tab or window the user closed
    main_closed = Signal()               # the user closed the main window
    files_requested = Signal(str, str)   # the user asked for the file window (mode, serial)
    settings_requested = Signal(str, str)   # the user asked for the Settings window (category)
    files_dropped = Signal(str, str, list)   # files dropped on a phone: (phone serial, source, paths)
    preferences_changed = Signal()       # a switch of the whole program changed somewhere, or another phone is in front
    refresh_requested = Signal()         # the Yenile key of the device list: read the devices and their states again (nothing is reconnected)

    def __init__(self, language: LanguagePort | None = None, legal: LegalPort | None = None):
        """`language` is the connection to the language arm (the list for Ayarlar > Dil, the current choice, the switch)."""
        super().__init__()
        self._devices: list[Device] = []                                # what the user sees (the phones taken off the list are not in it)
        self._all: list[Device] = []                                    # what the devices arm reported
        self._dismissed = DismissedDevices()
        self._seen = SeenConnections()
        self._refresh_pending = False                                   # Yenile was pressed: the fresh reading that follows is cleaned the same way
        self._cards: weakref.WeakSet = weakref.WeakSet()                # the card lists that follow the device list (the Settings window's)
        watch_windows()                                                 # every window of the program stays on its screen (Settings, files, dialogs too)
        self.window = MainWindow(language, legal)
        self.window.open_requested.connect(self.open_requested)
        self.window.phone_closed.connect(self.phone_closed)
        self.window.closed.connect(self.main_closed)
        self.window.device_remove_requested.connect(self.remove_device)
        self.window.device_refresh_requested.connect(self.refresh_devices)
        self.window.files_requested.connect(self.files_requested)
        self.window.files_dropped.connect(self.files_dropped)
        self.window.settings_requested.connect(self.settings_requested)
        self.window.open_changed.connect(self._share_open)
        self.window.front_changed.connect(self.preferences_changed)
        lock_setting.changed.connect(lambda _on: self.preferences_changed.emit())
        scroll_hint_setting.changed.connect(lambda _on: self.preferences_changed.emit())
        snap_setting.changed.connect(self.preferences_changed.emit)
        self.control = WorkspaceControl(self.window, self.files_requested.emit, self.settings_requested.emit, self.refresh_devices)     # what KASA Control Center asks of this arm
        multi_setting.changed.connect(self.window._sync_center)             # (Settings > Pencere: the Control Center may come or go at once)
        multi_setting.changed.connect(self.preferences_changed.emit)        # the multi view's layout, chosen in the menu or in Settings: both show the one value

    @staticmethod
    def prepare_app(app):
        """Before any window is built: the application font follows Windows' Text size setting."""
        app.setWindowIcon(app_icon())               # every window (also the floating ones and the dialogs) shows the program icon
        percent = apply_system_text_scale(app)
        text_scale.watch_windows(app)              # Windows' Text size changed while the program runs: it follows, nothing is restarted
        return percent

    def release_watchers(self):
        """The very last step of the program: nothing watches the whole application any more. A watcher left on it was called while Qt and Python were being taken apart at the
        end of the process, which crashed it (an access violation after everything had been done)."""
        stop_watching()
        text_scale.stop_watching(QApplication.instance())
        look = getattr(self, "look", None)
        if look is not None:
            look.stop_watching()

    def apply_look(self, app):
        """Appearance: follows Windows by default; the Görünüm > Tema menu lets the user pick light or dark."""
        self.look = Look(app)

    # ---- what the Settings window reads and sets ---------------------------------------------------------------------

    def sync_switches(self):
        """Every open phone's switches (menu entry and toolbar button) say what is set now."""
        for tab in self.window._every_tab():
            menu_prefs.sync(tab)

    def set_menu_hooks(self, hooks, changed, ask_reset):
        """The menus reach the same settings through the same hooks as the Settings window (menu_prefs.py)."""
        menu_prefs.provide(hooks, changed, ask_reset)
        self.window.refresh_menus()

    @staticmethod
    def aspect_lock() -> bool:
        return load_aspect_lock()

    def set_aspect_lock(self, on: bool):
        self.window.set_phone_option("fit.lock", on, lock_setting.set)

    @staticmethod
    def multi_layout_choices() -> tuple:
        """((mode, translation key), ...) of the multi view's layouts (COKLU-YERLESIM-01)."""
        return tuple((m, f"multi.layout.{m}") for m in MODES)

    @staticmethod
    def multi_layout() -> str:
        return multi_setting.mode

    @staticmethod
    def set_multi_layout(mode: str):
        multi_setting.set_mode(mode)

    @staticmethod
    def control_auto() -> bool:
        return multi_setting.center

    @staticmethod
    def set_control_auto(on: bool):
        multi_setting.set_center(on)

    # ---- the screenshot and the video of all phones ------------------------------------------------------------------

    def set_group_capture(self, **hooks):
        group_capture.provide(**hooks)

    def say_group(self, text: str):
        """What came of a capture of all phones: in the status line and in KASA Control Center."""
        self.window.show_message(text)
        self.control.message.emit("", text)

    def group_changed(self):
        self.control.changed.emit()

    def set_control_center(self, factory):
        """The brain hands over the way to build KASA Control Center (`factory(parent)` -> widget); the empty multi view shows it while every phone has a window of its own."""
        self.window._center_factory = factory
        self.window.set_center_tab(factory(self.window.tabs))
        self.window._sync_center()
        if self.window.multi is not None:
            self.window.multi.set_center(factory(self.window.multi))

    @staticmethod
    def multi_columns() -> int:
        return multi_setting.columns

    @staticmethod
    def set_multi_columns(columns: int):
        multi_setting.set_columns(columns)

    @staticmethod
    def multi_columns_choices() -> tuple:
        return tuple(range(1, MAX_COLUMNS + 1))

    @staticmethod
    def reset_multi_layout():
        multi_setting.reset()

    @staticmethod
    def scroll_hint() -> bool:
        return scroll_hint_setting.enabled

    def set_scroll_hint(self, on: bool):
        self.window.set_phone_option("scrollhint.menu", on, scroll_hint_setting.set)

    # ---- the real sizes (Settings > Genel): per monitor and per phone ------------------------------------------------

    def screen_sizes(self) -> dict:
        """The monitor the window is on and the connected phones: what was typed in (None = automatic) and what was detected (None = unknown), in diagonal inches."""
        screen = self.window.screen()
        size, dpr, dpi = screen.size(), screen.devicePixelRatio(), wl.monitor_dpi(screen)
        monitor = {"name": screen.name(), "value": WindowMemory.load_monitor_diag(screen.name()),
                   "detected": (size.width() ** 2 + size.height() ** 2) ** 0.5 * dpr / dpi if dpi else None}
        phones = []
        for device in self._devices:
            if not device.online:
                continue
            tab = self.window.tab_for(device.serial)
            rw, rh = tab.canvas.rotated_native_size() if tab is not None else (0, 0)
            if not rw and device.panels:                                   # not mirrored: the phone's largest built-in screen gives the shape
                rw, rh = max(((p[0], p[1]) for p in device.panels), key=lambda s: s[0] * s[1])
            inches = wl.phone_inches(device.panels, rw, rh) if rw else None
            phones.append({"serial": device.serial, "title": device.title, "value": WindowMemory.load_phone_diag(device.serial),
                           "detected": (inches[0] ** 2 + inches[1] ** 2) ** 0.5 if inches else None})
        front = self.window.current_phone_tab()
        return {"monitor": monitor, "phones": phones, "front": front.device.serial if front is not None else "", "range": wl.DIAGONAL_IN}

    def reset_sizes(self):
        """Settings > Varsayılana döndür: every typed-in monitor and phone size is forgotten (the real sizes are used again)."""
        WindowMemory.forget_diagonals()
        self._size_changed()

    def set_monitor_diag(self, screen_name: str, inches: float | None):
        WindowMemory.save_monitor_diag(screen_name, inches)
        self._size_changed()

    def set_phone_diag(self, serial: str, inches: float | None):
        WindowMemory.save_phone_diag(serial, inches)
        self._size_changed()

    def _size_changed(self):
        tab = self.window.current_phone_tab()
        if tab is not None:
            tab.fit.zoom_reset()                                            # 100 % means the real size: it is worked out again

    def connected_phones(self) -> tuple[list[tuple[str, str]], str]:
        """([(serial, name)] of the phones that are ready, the serial of the phone in front or "") for the per-phone settings."""
        front = self.window.current_phone_tab()
        return [(d.serial, d.title) for d in self._devices if d.online], front.device.serial if front is not None else ""

    def set_open_phone_option(self, serial: str, action_id: str, on: bool):
        """A switch of one open phone (its toolbar button and menu share the action): set from outside, it behaves like a click."""
        tab = self.window.tab_for(serial)
        act = tab.action_map().get(action_id) if tab is not None else None
        if act is not None and act.isChecked() != on:
            act.setChecked(on)

    def bare_window(self, serial: str) -> bool | None:
        """The frameless look of that phone's own window; None while it has no window of its own."""
        tab = self.window.tab_for(serial)
        act = tab.action_map().get("window.bare") if tab is not None else None
        return act.isChecked() if act is not None and act.isEnabled() else None

    def set_bare_window(self, serial: str, on: bool):
        if self.bare_window(serial) is not None:
            self.set_open_phone_option(serial, "window.bare", on)

    @staticmethod
    def snap_get(name: str) -> bool:
        return snap_setting.get(name)

    @staticmethod
    def snap_set(name: str, on: bool):
        snap_setting.set(name, on)

    @staticmethod
    def reset_snap():
        snap_setting.reset()

    def device_cards(self, parent=None):
        """A list of the connected phones as cards, like the first screen, with its actions (Yansıt on a card, Hepsini yansıt, Çoklu görünüm: the main window's own handlers,
        then the main window comes to the front), kept up to date."""
        cards = DeviceCards(parent)
        cards.set_devices(self._devices)
        cards.set_open(self.window.open_serials())
        cards.open_requested.connect(lambda device: self._from_settings(lambda: self.window._open_single(device)))
        cards.open_all_requested.connect(lambda: self._from_settings(self.window._open_all_from_user))
        cards.open_multi_requested.connect(lambda: self._from_settings(lambda: self.window._multi_from_user(True)))
        cards.remove_requested.connect(self.remove_device)
        cards.refresh_requested.connect(self.refresh_devices)
        self._cards.add(cards)
        return cards

    def _from_settings(self, action):
        action()
        self.window.bring_to_front()

    def _share_open(self, serials):
        for cards in list(self._cards):
            try:
                cards.set_open(serials)
            except RuntimeError:                                        # (the window that held it is gone)
                pass

    def theme_mode(self) -> str:
        look = getattr(self, "look", None)
        return look.mode if look is not None else DEFAULT

    def set_theme(self, mode: str):
        self.look.choose(mode)

    def reset_theme(self):
        self.look.choose(DEFAULT)

    def set_close_question(self, may_close):
        """`may_close()` is asked before the main window closes; False keeps it (and the program) open."""
        self.window.may_close = may_close

    @staticmethod
    def theme_choices() -> tuple:
        return CHOICES

    @staticmethod
    def text_size_choices() -> tuple:
        return text_scale.CHOICES

    @staticmethod
    def text_size() -> int:
        return text_scale.user_percent()

    @staticmethod
    def set_text_size(percent: int):
        """Ayarlar > Genel > Yazı boyutu: applied to the whole program at once (scale.py), saved."""
        text_scale.choose(int(percent))

    @staticmethod
    def reset_text_size():
        text_scale.choose(text_scale.DEFAULT)

    def show(self):
        self.window.show()

    def dispose_pictures(self):
        self.window.dispose_pictures()

    def bring_to_front(self):
        self.window.bring_to_front()

    def remove_device(self, device: Device):
        """The × of a card (Settings > Bağlantı): this phone leaves the device list and, if it is open, its view is closed the ordinary way (a recording in progress is completed, the
        connection ends). Nothing is forgotten: the pairing and the saved name stay, no other phone is touched; the card returns only when the phone truly reconnects."""
        self._dismissed.dismiss(device)
        if self.window.has_phone(device.serial):
            self.window._close_phone_view(device.serial)
        self._push_devices()

    def refresh_devices(self):
        """The Yenile key (the first screen's and Settings > Bağlantı's: one behaviour). The devices that really are there are shown again now and once more when the new reading
        arrives: a phone taken off the list that is reachable comes back, dead or not valid connection cards are cleared, a phone is never listed twice. Pairings, saved names,
        open connections, mirroring, sound and recordings are not touched. The devices arm is asked to read again at once."""
        self._dismissed.refresh(self._all)
        self._refresh_pending = True
        self._push_devices()
        self.refresh_requested.emit()

    def known_devices(self) -> list[Device]:
        """The phones the device list shows now."""
        return list(self._devices)

    def open_device(self, device: Device):
        """As "Yansıt" on that phone's card does."""
        self.window._open_single(device)

    def close_view(self, serial: str):
        """Close that phone's tab, grid cell or window."""
        self.window._close_phone_view(serial)

    def set_devices(self, devices: list[Device]):
        self._all = list(devices)
        if self._refresh_pending:
            self._refresh_pending = False
            self._dismissed.refresh(self._all)
        self._push_devices()

    def _push_devices(self):
        devices = self._dismissed.filter(self._seen.filter(self._all))
        self._devices = list(devices)
        for cards in list(self._cards):
            try:
                cards.set_devices(self._devices)
            except RuntimeError:                                        # (the window that held it is gone)
                self._cards.discard(cards)
        self.window.set_devices(devices)

    def show_problem(self, text: str):
        self.window.show_message(text)

    def has_phone(self, serial: str) -> bool:
        return self.window.has_phone(serial)

    def in_multi(self, serial: str) -> bool:
        return self.window.in_multi(serial)

    def focus_phone(self, serial: str):
        self.window.focus_phone(serial)

    def tab(self, serial: str) -> PhoneTab | None:
        return self.window.tab_for(serial)

    def add_phone(self, device: Device, link: PhoneLinkPort, canvas: CanvasPort, actions: list[Action]) -> PhoneTab:
        """Give a phone a tab. `actions` are the buttons, menu entries and shortcuts the arms offer for it."""
        tab = PhoneTab(device, link, canvas, actions)
        self.control.watch(tab)
        tab.action_map()["window.bare"].toggled.connect(lambda _on: self.preferences_changed.emit())      # an open Settings window and the Control Center read it again
        self.window.add_phone(tab)
        return tab


__all__ = ["WorkspaceArm", "PhoneTab"]
