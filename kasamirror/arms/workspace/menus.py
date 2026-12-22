# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The menu bar of a window: Görünüm, Cihaz, Yakalama, Dosyalar, Ayarlar.

WHAT EACH MENU HOLDS IS DECIDED IN ONE PLACE: the LAYOUT table below. To add an entry, move it to another menu or change its order, edit that table (nothing else): an entry names an
action by its id, which is the translation key of its label (for example "fit.fit"). The arms only offer actions; the workspace decides where they show up. Every setting can be reached from
its menu as well as from the Settings window (owner's decision, 08.12.2026): those entries are built by menu_prefs.py with the Settings window's own hooks.

* An id that the phone in front offers becomes that phone's QAction (the same one its toolbar button uses, so shortcut, check mark and enabled state are shared).
* An id that no phone offers (no phone is open) is shown greyed out, so the menus always show what exists and a menu never "disappears".
* A few window-wide entries are built here (Ayrı pencerede aç, the multi view, the file window, Ayarlar and the zoom row).
* An action an arm offers that neither the table nor HIDDEN names still appears, at the end of the menu of its `group` (so a new arm's action is never lost).

A menu is built again each time it opens, so what it shows is what is set now.

Alt+letter opens a menu. It must never be a letter an action shortcut uses (Alt+B, Alt+F, Alt+G, Alt+L, Alt+P and Alt+S belong to actions)."""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QMenu, QMenuBar, QWidgetAction

from ...ports import texts, tr
from . import group_capture, menu_prefs
from .magnet_setting import NAMES as SNAP_NAMES, setting as snap_setting
from .scroll_hint import setting as scroll_setting
from .step_row import StepRow
from .window_fit import lock_setting

SEP = ("sep",)
MAGNET_INFO = ("magnetinfo",)   # the permanent information row about separating magnetic windows (magnet_hint.py)
ZOOM = ("zoomrow",)           # the one-line zoom control (zoom_row.py): label, minus, percentage, plus, reset


def section(key: str):
    """A heading inside a menu (not clickable): it names what the entries below it act on."""
    return ("section", key)


def sub(key: str, *items):
    """A submenu with a translated title."""
    return ("sub", key, items)


def pref(name: str):
    """An entry that stands for a setting (menu_prefs.Builder)."""
    return ("pref", name)


VOLUME = ("volume",)          # the phone's volume keys on one line (step_row.py)

# menu key -> title key. The order is the order of the bar.
GROUPS = (("view", "menu.view"), ("device", "menu.device"), ("capture", "menu.capture"), ("files", "menu.files"), ("settings", "menu.settings"))

LAYOUT = {
    "view": (
        "fit.fit", "fit.full", ZOOM,
        SEP, sub("menu.quality", "quality.general", SEP, "quality.auto", "quality.full", "quality.high", "quality.medium", "quality.low"),
        sub("menu.rotate_view", "view.left", "view.right"),
        SEP, "multi.toggle", "multi.focus", "multi.reset", pref("multi_layout"), pref("control_center"),
        SEP, "window.detach", "devices.open_windows", "window.bare", "fit.lock", "scrollhint.menu", sub("magnet.snap", "magnet.snap.kasa", "magnet.snap.screen", "magnet.snap.other"), pref("magnet_fx"), pref("screen_size"),
        SEP, MAGNET_INFO,
    ),
    "device": (
        "devices.show", pref("wireless"), "devices.refresh",
        SEP, "audio.toggle", VOLUME, "nav.power", "display.dark", sub("menu.rotate_phone", "rotate.left", "rotate.right", "rotate.auto"),
        SEP, "clip.get", pref("awake"),
        SEP, pref("connection"), "tab.close",
    ),
    "capture": ("capture.shot", "capture.snip", SEP, "rec.start", "rec.stop", SEP, "capture.shot_all", "rec.all", SEP, pref("shots_folder"), pref("videos_folder")),
    "files": ("transfer.open", SEP, "transfer.pick", "transfer.send", SEP, pref("pc_folder"), pref("phone_folder")),
    "settings": (
        "settings.open",
        SEP, pref("language"), pref("theme"), pref("text_size"), pref("default_quality"),
        SEP, pref("agents"), pref("updates"),
        SEP, pref("reset"), pref("about"),
    ),
}
# actions no menu lists of its own (the volume keys are the VOLUME line)
HIDDEN = {"nav.vol_down", "nav.vol_up"}
# entries that exist only in the main window (a phone in its own window has nothing to separate from): not greyed out elsewhere, just absent
MAIN_WINDOW_ONLY = {"devices.open_windows", "window.detach", "multi.toggle", "multi.focus", "multi.reset", "transfer.open", "transfer.pick", "transfer.send", "devices.show", "devices.refresh", "tab.close"}

SHORTCUT_LETTERS = set("BFGLPS")


def _named(items) -> set:
    """Every action id the layout places somewhere (submenus too)."""
    out: set = set()
    for item in items:
        if isinstance(item, str):
            out.add(item)
        elif item and item[0] == "sub":
            out |= _named(item[2])
    return out


def titles(keys: list[str]) -> list[str]:
    """The menu-bar titles in the current language with their Alt+letter: a catalogue text that already holds an "&"
    keeps it; otherwise the first Latin letter nobody else (menu or action shortcut) uses is underlined. Scripts without
    Latin letters (Arabic, Cyrillic, CJK) get no underlined letter."""
    taken = set(SHORTCUT_LETTERS)
    out = [tr(k) for k in keys]
    for text in out:
        if "&" in text:
            taken.add(text[text.index("&") + 1].upper())
    for i, text in enumerate(out):
        if "&" in text:
            continue
        for j, ch in enumerate(text):
            if ch.isascii() and ch.isalpha() and ch.upper() not in taken:
                taken.add(ch.upper())
                out[i] = text[:j] + "&" + text[j:]
                break
    return out


class ActionMenus:
    def __init__(self, menubar: QMenuBar, owner, detach=None, multi=None, files=None, settings=None, devices=None):
        """`detach`: what "Ayrı pencerede aç" does for the phone in front (the main window only; None = no such entry).
        `multi`: the multi view's callbacks {"toggle": f(bool), "focus": f(), "reset": f()} (the main window only; None = no such entries).
        `files`: opens the file window; `settings`: opens the Settings window at (category, part). `devices`: the main window's {"show": f(), "refresh": f(), "close": QAction}."""
        self._owner = owner
        self._multi = multi
        self._settings = settings
        self._files = files
        self._detach = detach
        self._devices = devices
        self._tab = None
        self._globals: dict[str, QAction] = {}                  # window-wide entries by id
        self._global_keys: dict[str, str] = {}                  # ... and the translation key of each
        self._extra: list[tuple[QMenu, str]] = []              # menus of the owner that follow the language: (menu, key)
        self._spare: list = []                                  # submenus / placeholders of the build under way
        self._made: dict[str, list] = {}                        # ... and of each menu's last build, deleted after the next
        self._menubar = menubar
        self.menus = {key: menubar.addMenu(tr(title)) for key, title in GROUPS}
        self.settings = self.menus["settings"]
        self._build_window_entries()
        for key, menu in self.menus.items():
            menu.setToolTipsVisible(False)
            menu.aboutToShow.connect(lambda k=key: self._opening(k))
            menu.triggered.connect(lambda _a: QTimer.singleShot(0, menu_prefs.changed))      # something may have been set: an open Settings window reads again
        texts.changed.connect(self._language_changed)
        self.retranslate()                                     # titles with their Alt letters

    # ---- window-wide entries ----------------------------------------------------------------------------------

    def _make_global(self, entry_id: str, key: str, callback, enabled: bool = True, checkable: bool = False) -> QAction:
        act = QAction(tr(key), self._owner)
        act.setObjectName(entry_id)                     # the fixed English id (see phone_tab)
        if checkable:
            act.setCheckable(True)
            act.triggered.connect(lambda checked=False: callback(checked))
        else:
            act.triggered.connect(lambda _c=False: callback())
        act.setEnabled(enabled)
        self._globals[entry_id] = act
        self._global_keys[entry_id] = key
        return act

    def _build_window_entries(self):
        if self._detach is not None:
            self._make_global("window.detach", "tab.detach", self._detach, enabled=False)
        if self._files is not None:
            self._make_global("transfer.open", "xfer.open", lambda: self._files("open", ""))
            self._make_global("transfer.pick", "xfer.pick", lambda: self._files("pick", self._tab.device.serial if self._tab is not None else ""), enabled=False)
            self._make_global("transfer.send", "xfer.send", lambda: self._files("send", self._tab.device.serial if self._tab is not None else ""), enabled=False)
        if self._multi is not None:
            self._make_global("multi.toggle", "multi.menu", self._multi["toggle"], checkable=True)
            self._make_global("multi.focus", "multi.focus", self._multi["focus"], enabled=False)
            self._make_global("multi.reset", "multi.reset", self._multi["reset"], enabled=False)
        lock = self._make_global("fit.lock", "fit.lock", lock_setting.set, checkable=True)       # a switch of the whole program, not of a phone: usable with no phone in front too (a phone in front offers its own entry, which shows the same setting)
        lock.setChecked(lock_setting.enabled)
        lock_setting.changed.connect(lambda on: (lock.blockSignals(True), lock.setChecked(bool(on)), lock.blockSignals(False)))
        scroll = self._make_global("scrollhint.menu", "scrollhint.menu", scroll_setting.set, checkable=True)      # of the whole program, like the lock
        scroll.setChecked(scroll_setting.enabled)
        self._make_global("capture.shot_all", "capture.shot_all", group_capture.shot)          # all phones in one picture / one video
        self._make_global("rec.all", "rec.all", lambda _on: group_capture.record(), checkable=True)
        for name in SNAP_NAMES:                                   # what a dragged window is pulled to (MANYETIK-GENISLETME-01)
            entry = self._make_global(f"magnet.snap.{name}", f"magnet.snap.{name}", lambda on, n=name: snap_setting.set(n, on), checkable=True)
            entry.setChecked(snap_setting.get(name))
        snap_setting.changed.connect(self._snap_marks)
        if self._devices is not None:
            self._make_global("devices.show", "tab.devices", self._devices["show"])
            self._make_global("devices.refresh", "devices.refresh", self._devices["refresh"])
            self._make_global("devices.open_windows", "picker.open_windows", self._devices["windows"])
            self._globals["tab.close"] = self._devices["close"]
            self._global_keys["tab.close"] = "tab.close"
        if self._settings is not None:
            opener = self._make_global("settings.open", "menu.all_settings", lambda: self._settings("general", ""))
            opener.setShortcut(QKeySequence("Ctrl+,"))
            self._owner.addAction(opener)                      # the shortcut works wherever the window has the keyboard

    def _snap_marks(self):
        try:
            for name in SNAP_NAMES:
                entry = self._globals[f"magnet.snap.{name}"]
                entry.blockSignals(True)
                entry.setChecked(snap_setting.get(name))
                entry.blockSignals(False)
        except RuntimeError:
            pass                                              # (the window that held these menus is gone)

    def set_multi_state(self, on: bool, focused: bool, custom: bool, count: int):
        """The multi view's entries follow its state: the check mark, "focus" / "back to the grid", and "reset" only while the order was changed."""
        toggle, focus, reset = (self._globals.get(k) for k in ("multi.toggle", "multi.focus", "multi.reset"))
        if toggle is None:
            return
        toggle.blockSignals(True)
        toggle.setChecked(on)
        toggle.blockSignals(False)
        self._global_keys["multi.focus"] = "multi.unfocus" if focused else "multi.focus"
        focus.setText(tr(self._global_keys["multi.focus"]))
        focus.setEnabled(on and count > 0)
        reset.setEnabled(on and custom)

    def add_menu(self, key: str) -> QMenu:
        """A further menu of the bar that is written again when the language changes (for a future menu the layout table does not cover)."""
        menu = self._menubar.addMenu(tr(key))
        self._extra.append((menu, key))
        self.retranslate()
        return menu

    def _zoom_action(self, menu: QMenu) -> QAction:
        """The zoom row for the phone in front (greyed text when no phone is open)."""
        if self._tab is None:
            act = QAction(tr("zoom.label"), self._owner)
            act.setEnabled(False)
            self._spare.append(act)
            return act
        from .zoom_row import ZoomRow
        act = QWidgetAction(menu)
        act.setDefaultWidget(ZoomRow(self._tab))
        self._spare.append(act)
        return act

    def _info_action(self, menu: QMenu) -> QAction:
        """The quiet information row: how to separate magnetic windows (rebuilt with the menu, so it follows the language)."""
        from .magnet_hint import InfoRow
        act = QWidgetAction(menu)
        act.setDefaultWidget(InfoRow())
        self._spare.append(act)
        return act

    def _opening(self, key: str):
        """A menu is about to open: what depends on the screen, the window and the settings is brought up to date."""
        if key == "view" and self._tab is not None:
            self._tab.fit.refresh_options()
        self._build(key)

    def _volume_action(self, menu: QMenu) -> QAction:
        offered = self._tab.action_map() if self._tab is not None else {}
        down, up = offered.get("nav.vol_down"), offered.get("nav.vol_up")
        if down is None or up is None:
            act = QAction(tr("menu.volume"), self._owner)
            act.setEnabled(False)
        else:
            act = QWidgetAction(menu)
            act.setDefaultWidget(StepRow(tr("menu.volume"), down.trigger, up.trigger, tips=(down.text(), up.text())))
        act.setObjectName("volume")
        self._spare.append(act)
        return act

    # ---- language ---------------------------------------------------------------------------------------------

    def _language_changed(self):
        self.retranslate()

    def retranslate(self):
        """The language changed: menu titles (with fresh Alt letters), the window-wide entries and the layout's headings are written again."""
        keys = [k for _, k in GROUPS] + [k for _, k in self._extra]
        shown = titles(keys)
        for (key, _), title in zip(GROUPS, shown):
            self.menus[key].setTitle(title)
        for (menu, _), title in zip(self._extra, shown[len(GROUPS):]):
            menu.setTitle(title)
        for entry_id, act in self._globals.items():
            act.setText(tr(self._global_keys[entry_id]))
        QTimer.singleShot(0, lambda: self.set_tab(self._tab))      # headings, submenu titles and greyed entries speak the new language

    # ---- the content of the menus ----------------------------------------------------------------------------

    def set_tab(self, tab):
        """List the entries of `tab` (a PhoneTab); with no phone in front the phone-bound entries are shown greyed out."""
        self._tab = tab
        detach = self._globals.get("window.detach")
        if detach is not None:
            detach.setEnabled(tab is not None)
        for entry in ("transfer.pick", "transfer.send", "tab.close"):             # about the phone in front: greyed out with none
            if entry in self._globals:
                self._globals[entry].setEnabled(tab is not None)
        for key in self.menus:
            self._build(key)

    def _build(self, key: str):
        menu, tab = self.menus[key], self._tab
        if tab is not None:
            menu_prefs.sync(tab)
        offered = tab.action_map() if tab is not None else {}
        old, self._spare = self._made.get(key, []), []
        scroll = self._globals["scrollhint.menu"]
        scroll.blockSignals(True)
        scroll.setChecked(scroll_setting.enabled)
        scroll.blockSignals(False)
        menu.clear()
        if key == "capture":
            several = group_capture.count() > 0
            self._globals["capture.shot_all"].setEnabled(several)
            self._globals["rec.all"].setEnabled(several)
            self._globals["rec.all"].blockSignals(True)
            self._globals["rec.all"].setChecked(group_capture.recording())
            self._globals["rec.all"].blockSignals(False)
        menu.setFont(QApplication.font("QMenu"))              # (a menu made before a new theme or text size keeps its old words otherwise)
        self._fill(menu, LAYOUT.get(key, ()), offered)
        if tab is not None:                                  # an action the table does not name: at the end of the menu of its group
            placed = set().union(*(_named(items) for items in LAYOUT.values()))
            extra = [(a, q) for a, q in tab.menu_entries(key) if a.label not in placed and a.label not in HIDDEN]
            if extra and menu.actions():
                menu.addSeparator()
            for a, q in extra:
                menu.addAction(q)
        self._tidy(menu)
        self._made[key] = self._spare
        for obj in old:
            try:
                obj.deleteLater()
            except RuntimeError:
                pass                                              # already gone with its parent

    def _fill(self, menu: QMenu, items, offered: dict):
        for item in items:
            if item == SEP:
                menu.addSeparator()
            elif item == ZOOM:
                menu.addAction(self._zoom_action(menu))
            elif item == MAGNET_INFO:
                menu.addAction(self._info_action(menu))
            elif item == VOLUME:
                menu.addAction(self._volume_action(menu))
            elif isinstance(item, tuple) and item[0] == "pref" and item[1] in ("multi_layout", "control_center") and self._multi is None:
                continue                                                # (only the main window has a multi view)
            elif isinstance(item, tuple) and item[0] == "pref":
                menu_prefs.Builder(self._owner, self._settings, self._tab, self._spare).add(menu, item[1])
            elif isinstance(item, tuple) and item[0] == "section":
                menu.addSection(tr(item[1]))
            elif isinstance(item, tuple) and item[0] == "sub":
                title = tr(item[1])
                if item[1] == "menu.quality" and self._tab is not None:
                    title = tr("menu.quality_of", name=self._tab.device.title.replace("&", "&&"))      # (whose resolution is set here)
                submenu = QMenu(title, menu)
                submenu.setFont(QApplication.font("QMenu"))
                self._spare.append(submenu)
                self._fill(submenu, item[2], offered)
                submenu.setEnabled(any(a.isEnabled() for a in submenu.actions() if not a.isSeparator()))      # nothing usable inside: the submenu is greyed too
                menu.addMenu(submenu)
            else:
                act = offered.get(item) or self._globals.get(item)
                if act is None and item in MAIN_WINDOW_ONLY:
                    continue
                if act is None:                                  # no phone offers it: greyed out, named in the current language
                    act = QAction(tr(item), self._owner)       # owned by the window, not the menu: clearing a menu must not delete it behind our back
                    act.setEnabled(False)
                    act.setObjectName(item)
                    self._spare.append(act)
                menu.addAction(act)

    @staticmethod
    def _tidy(menu: QMenu):
        """No separator or heading at the top or the bottom of a menu, and no two in a row (entries that were left out)."""
        previous_loose = True
        for a in menu.actions():
            loose = a.isSeparator() and not a.text()            # a heading (a separator with a text) stays
            if loose and previous_loose:
                menu.removeAction(a)
                continue
            previous_loose = loose
        while menu.actions() and menu.actions()[-1].isSeparator() and not menu.actions()[-1].text():
            menu.removeAction(menu.actions()[-1])
