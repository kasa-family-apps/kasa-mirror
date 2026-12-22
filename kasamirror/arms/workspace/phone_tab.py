# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One device's tab: toolbar, picture and status line. The toolbar and the menu entries are built from the Actions
the other arms offer (one Action = one QAction, so a button and its menu entry share shortcut, check mark and
state); the tab does not know which arm an Action came from."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QApplication, QLabel, QSizePolicy, QToolBar, QToolButton, QVBoxLayout, QWidget

from ...ports import balloons, looks, Action, CanvasPort, Device, PhoneLinkPort, icons, texts, tr
from .elide import ElidedLabel
from .file_drop import DropVeil, dropped_files, veil_text
from .frameless import FRAME, bare_action
from .fullscreen import FullscreenExit
from .scale import notifier as text_size, px
from .scroll_hint import ScrollHint, setting as scroll_hint_setting
from .toolbar_layout import TOOLBAR, KeyToolBar, sized
from .window_fit import WindowFit, lock_setting

MENU_ICON = 17           # the flat icons of the menu entries
ICON_SIZE = 20           # the symbol on a tool bar key (KEIS-01)
TOOLBAR_STYLE = """
QToolButton { border: 1px solid transparent; border-radius: 6px; padding: 1px 3px; }
QToolButton::menu-indicator { image: none; width: 0px; }
QToolButton:hover { background: palette(button); }
QToolButton:pressed { background: palette(mid); }
QToolButton:checked { background: palette(highlight); color: palette(highlighted-text); border-color: palette(highlight); }
QToolButton:checked:hover { background: palette(link); border-color: palette(link); }
QToolButton[plain="true"]:checked { background: transparent; color: palette(button-text); border-color: transparent; }
QToolButton[plain="true"]:checked:hover { background: palette(button); border-color: transparent; }
"""


_ARROWS = {"Left": "←", "Right": "→", "Up": "↑", "Down": "↓"}


def shortcut_hint(shortcut: str) -> str:
    """"Alt+Left" shown as "Alt+←"."""
    return "+".join(_ARROWS.get(part, part) for part in shortcut.split("+"))


def tooltip_for(a: Action, checked: bool | None = None) -> str:
    """The hover balloon, in the current language. A toolbar button has a SHORT one-line balloon (a few words and its shortcut, like Windows
    shows); for a switch it follows the state (`checked`). An entry without a balloon key keeps the name and the longer explanation."""
    key = a.balloon_off if (a.balloon_off and checked is False) else a.balloon
    if key:
        return tr(key) + (f" ({shortcut_hint(a.shortcut)})" if a.shortcut else "")
    head = tr(a.label) + (f" ({shortcut_hint(a.shortcut)})" if a.shortcut else "")
    return f"{head}\n{tr(a.tooltip)}" if a.tooltip else head


class PhoneTab(QWidget):
    state_changed = Signal(str)      # "lost" when the connection to the device ends
    files_dropped = Signal(str, list)   # (where the files come from, their paths): files were dropped on this phone's picture
    flashed = Signal(str)            # a message of the status line (the result of an action): KASA Control Center shows the same words

    def __init__(self, device: Device, link: PhoneLinkPort, canvas: CanvasPort, actions: list[Action], parent=None):
        super().__init__(parent)
        self.device = device
        self.link = link
        self.canvas = canvas
        self.fit = WindowFit(self, canvas)
        self.scroll_hint = ScrollHint(canvas)       # how to move a picture bigger than the window: stays while it does not fit, never in the way
        self.fullscreen = FullscreenExit(self, lambda: self.window().showNormal(), lambda: self.fit.window_state_changed())      # Esc and a visible button leave full screen
        self._flash_until = 0.0
        self.fps = self.lag_ms = 0.0
        self.is_lost = False
        self._items: list[tuple[Action, QAction]] = []
        self._exclusive: dict[str, QActionGroup] = {}
        self._status_text = lambda: tr("status.connecting")        # what the status line says; asked again when the language changes
        self.status = ElidedLabel(self._status_text())     # too long for the window: shortened, the whole text in the balloon
        looks.sheet(self.status, "color: palette(placeholder-text); padding: 2px 8px;"); self.status.setObjectName("phonestatus")
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        self.bare = False                           # the frameless look of a window of its own (frameless.py)
        for a in actions + self.fit.actions() + self.scroll_hint.actions() + [bare_action(self._bare_toggled)]:
            self._items.append((a, self._make_qaction(a)))
        self._apply_icons()
        hint_act = self.action_map().get("scrollhint.menu")
        if hint_act is not None:
            scroll_hint_setting.changed.connect(hint_act.setChecked)     # the switch is one for all phones: every menu shows the same tick
        lock_act = self.action_map().get("fit.lock")
        if lock_act is not None:
            lock_setting.changed.connect(lock_act.setChecked)            # the aspect lock too: this menu, the other phones' menus and the Settings window say the same

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_toolbar())
        self.badge = QLabel()                                  # the red recording bar under the toolbar: its own row, so a narrow window can never hide it
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        looks.sheet(self.badge, "color: white; background: #d32f2f; padding: 3px 10px; font-weight: 700;"); self.badge.setObjectName("recbadge")
        self.badge.setVisible(False)
        layout.addWidget(self.badge)
        layout.addWidget(canvas, 1)
        layout.addWidget(self.status)

        self.setAcceptDrops(True)
        self._drop_veil = DropVeil(self)
        self._first_picture = True
        canvas.native_changed.connect(self._on_native_changed)
        link.stats.connect(self._on_stats)
        link.size_changed.connect(lambda w, h, _rot: self._set_status(lambda: f"{w}×{h}"))
        link.stopped.connect(self._on_stopped)
        texts.changed.connect(self.retranslate)
        text_size.changed.connect(self._rescale)

    def _rescale(self):
        """The text size changed: the keys of the tool bar, their icons and the menu icons are sized again (the picture is not touched); then the window takes the phone's shape again when the
        aspect lock is on, because the bar changed the room the picture has."""
        self._apply_icons()
        bar = self._bar
        bar.setIconSize(QSize(px(ICON_SIZE), px(ICON_SIZE)))
        for b in bar.findChildren(QToolButton):
            if b.objectName() == "qt_toolbar_ext_button":
                continue
            b.setIconSize(QSize(px(ICON_SIZE), px(ICON_SIZE)))
            if b.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly:
                b.setFixedSize(QSize(px(icons.KEY), px(icons.KEY)))
            else:
                b.setMinimumHeight(px(icons.KEY))
        bar.updateGeometry()
        QTimer.singleShot(0, self.fit.fit_to_aspect)

    def _bare_toggled(self, on: bool):
        window = self.window()
        if hasattr(window, "set_bare"):             # only a window of its own has the look
            window.set_bare(on)

    def set_bare(self, on: bool):
        """The frameless look: the bars are hidden (the recording is then shown by the frame), and the picture keeps a margin for the 2 px line."""
        self.bare = bool(on)
        self._bar.setVisible(not on)
        self.status.setVisible(not on)
        self.badge.setVisible(not on and bool(self.badge.text()))
        m = FRAME if on else 0
        self.layout().setContentsMargins(m, m, m, m)
        self.updateGeometry()

    def set_embedded(self, embedded: bool, front_rule=None):
        """In the multi view (embedded) the grid decides the size: the window never follows this phone's shape and the picture fills its cell.
        `front_rule` says whether this phone is the one the user works with (it alone is heard)."""
        self._front_rule = front_rule if embedded else None
        self.fit.set_embedded(embedded)
        if not embedded and not self._first_picture:
            QTimer.singleShot(0, self.fit.place_first)       # back in a tab or a window: the size remembered for this phone

    def in_front(self) -> bool:
        """The phone the user is working with: the tab in front, the window, or the selected cell of the multi view. Only this phone's sound is played."""
        rule = getattr(self, "_front_rule", None)
        return bool(rule()) if rule is not None else self.isVisible()

    def hint_scroll(self):
        """The picture size changed and it is bigger than the window: the short note in the status line and the how-to-move helper
        (both only while "Kaydırma yardımını göster" is on)."""
        if scroll_hint_setting.enabled:
            self.flash(tr("zoom.pan_hint"))
        self.scroll_hint.sync()

    def minimumSizeHint(self):
        bar = None if getattr(self, "bare", False) else getattr(self, "_bar", None)
        needed = bar.sizeHint().width() if bar is not None else 0         # the nine buttons always fit: the window is never narrower than they are
        return QSize(max(120, needed), 240)

    # --- actions: toolbar buttons and menu entries -----------------------------------------------

    def _make_qaction(self, a: Action) -> QAction:
        act = QAction(tr(a.label), self)
        act.setObjectName(a.label)                      # the fixed English id: how a program (an agent) tells this entry from the others in every language
        balloons.say(act, tooltip_for(a, a.checked if a.checkable else None))
        act.setStatusTip(self._status_tip(a))
        if a.checkable:
            act.setCheckable(True)
            if a.exclusive_group:
                group = self._exclusive.setdefault(a.exclusive_group, QActionGroup(self))
                group.setExclusive(True)
                group.addAction(act)
            act.setChecked(a.checked)
            act.toggled.connect(lambda _on, a=a, act=act: self._state_changed(a, act))      # balloon and icon follow a switch
        if a.callback is not None:
            act.triggered.connect(lambda _checked=False, cb=a.callback: cb())
        if a.on_toggle is not None:
            act.toggled.connect(a.on_toggle)
        act.setEnabled(a.enabled)
        if a.enabled_signal is not None:
            a.enabled_signal.connect(act.setEnabled)          # the arm says later whether the entry is usable (queued when it comes from another thread)
        if a.checked_signal is not None:
            a.checked_signal.connect(act.setChecked)
        if a.shortcut:
            act.setShortcut(QKeySequence(a.shortcut))
            act.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)      # only while the keyboard is in THIS phone (several phones can be on screen at once)
            self.addAction(act)
        return act

    @staticmethod
    def _status_tip(a: Action) -> str:
        return ((tr(a.tooltip) if a.tooltip else "") + (f"  ({shortcut_hint(a.shortcut)})" if a.shortcut else "")).strip()

    def retranslate(self):
        """The language changed: every button, menu entry, balloon and the status line speak the new one."""
        for a, act in self._items:
            act.setText(tr(a.label))
            balloons.say(act, tooltip_for(a, act.isChecked() if a.checkable else None))
            act.setStatusTip(self._status_tip(a))
        self.status.set_full_text(self._status_text())
        self._name_overflow()
        self.fullscreen.retranslate()
        self.fit.refresh_options()                 # the words that depend on a state (Tam ekran / Tam ekrandan çık)

    def set_action_label(self, label: str, key: str):
        """The entry whose id is `label` is worded with the translation `key` (an entry whose words depend on its state)."""
        for a, act in self._items:
            if a.label == label:
                act.setText(tr(key))

    def _state_changed(self, a: Action, act: QAction):
        """A switch changed: its balloon (Telefon sesini kapat / aç) and its icon (speaker / muted speaker) show the new state."""
        balloons.say(act, tooltip_for(a, act.isChecked()))
        self._apply_icons()

    def _set_status(self, text_fn):
        self._status_text = text_fn
        self.status.set_full_text(text_fn())

    def action_map(self) -> dict[str, QAction]:
        """Every action of this phone by its id (the translation key of its label): what the menu layout picks from."""
        return {a.label: q for a, q in self._items}

    def menu_entries(self, group: str) -> list[tuple[Action, QAction]]:
        """The entries of one menu group, in their order. The menu layout (menus.py) uses this only for an action it does not name."""
        return sorted(((a, q) for a, q in self._items if a.group == group and a.where in ("menu", "both")),
                      key=lambda item: item[0].order)

    def _apply_icons(self):
        dpr = self.devicePixelRatioF()
        for a, act in self._items:
            if a.icon:
                name = a.icon_off if (a.icon_off and a.checkable and not act.isChecked()) else a.icon
                act.setIcon(icons.glyph_icon(name, px(MENU_ICON), "text" if looks.mechanical else "button", dpr))

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._apply_icons()
        super().changeEvent(event)

    def restyle(self):
        """The theme changed: the icons are made again (the style sheets are dressed again by the theme)."""
        self._apply_icons()

    def _tool_button(self, a: Action, act: QAction) -> QToolButton:
        symbol = icons.symbol_of(a.icon) if a.icon else None
        b = icons.key_button(symbol, icons.symbol_of(a.icon_off) if a.icon_off else None, a.plain) if symbol else QToolButton()          # a KEIS key; an action without an icon keeps the plain button
        b.setDefaultAction(act)
        b.setAutoRaise(True)
        b.setIconSize(QSize(px(ICON_SIZE), px(ICON_SIZE)))
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)          # keep keyboard focus on the picture
        if a.plain:
            b.setProperty("plain", True)                 # a switch whose icon shows its state: no highlighted "pressed" background
        if a.icon:
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            b.setFixedSize(QSize(px(icons.KEY), px(icons.KEY)))
            if icons.is_key(b):
                b.setAutoRaise(False)
        else:
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            b.setMinimumHeight(px(icons.KEY))
        return b

    def _build_toolbar(self) -> QToolBar:
        bar = self._bar = KeyToolBar()          # nine small buttons side by side (toolbar_layout.py); it still collapses into an overflow menu if the window gets extremely narrow
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setIconSize(QSize(px(ICON_SIZE), px(ICON_SIZE)))
        bar.setObjectName("phonebar")
        looks.sheet(bar, TOOLBAR_STYLE)
        offered = {a.label: (a, q) for a, q in self._items if a.where in ("toolbar", "both")}
        size = (px(ICON_SIZE), px(icons.KEY), px(icons.KEY))
        for name, kind, balloon, ids in TOOLBAR:
            have = [offered[i] for i in ids if i in offered]
            if not have:
                continue
            if kind == "one" or len(have) == 1:
                a, act = have[0]
                bar.addWidget(self._tool_button(a, act))
            elif kind == "pair":
                b = sized(icons.pair_key(have[0][1], have[1][1], have[0][0].icon, have[1][0].icon), *size)
                bar.addWidget(b)
        named = {i for _n, _k, _b, ids in TOOLBAR for i in ids}
        for a, act in sorted((v for k, v in offered.items() if k not in named), key=lambda item: item[0].order):
            bar.addWidget(self._tool_button(a, act))               # an action nobody placed in the table still gets its own button
        self._more = bar.findChild(QToolButton, "qt_toolbar_ext_button")      # Qt's overflow button: it needs a name and a balloon
        self._name_overflow()
        return bar

    def _name_overflow(self):
        if getattr(self, "_more", None) is not None:
            self._more.setAccessibleName(tr("toolbar.more"))
            balloons.say(self._more, tr("toolbar.more_tip"))

    def set_indicator(self, text: str):
        """The recording badge: text while recording, empty to hide it."""
        self.badge.setText(text)
        self.badge.setVisible(bool(text) and not self.bare)
        frame = getattr(self.window(), "_frame", None)
        if frame is not None:
            frame.recording = bool(text)
            frame.update()

    def _on_native_changed(self):
        """The first picture shapes the window to the device once; after that only the aspect lock does (off by default)."""
        first, self._first_picture = self._first_picture, False
        if first:
            if self.isVisible():
                QTimer.singleShot(0, self.fit.place_first)      # the remembered size, or the phone's real size on this monitor
            else:
                self._place_when_shown = True                  # a tab in the background (two phones opened at once) has no picture area to measure yet: it
                                                               # is placed when it comes to the front (it used to be measured at once: a window 164 px wide)
        else:
            QTimer.singleShot(0, self.fit.reshape)

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_place_when_shown", False):
            self._place_when_shown = False
            QTimer.singleShot(0, self.fit.place_first)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit.note_resized()

    # --- files dropped on the picture --------------------------------------------------------------------------

    def _droppable(self, md) -> bool:
        got = dropped_files(md)
        return got is not None and got[0] != self.device.serial         # (files of this very phone dropped on it would only copy it onto itself)

    def dragEnterEvent(self, e):
        if self._droppable(e.mimeData()):
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
            self._drop_veil.show_for(veil_text(e.mimeData(), self.device.title), self.canvas.geometry())
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if self._droppable(e.mimeData()):
            e.setDropAction(Qt.DropAction.CopyAction)
            e.accept()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._drop_veil.hide()

    def dropEvent(self, e):
        self._drop_veil.hide()
        got = dropped_files(e.mimeData())
        if got is None or got[0] == self.device.serial:
            e.ignore()
            return
        e.setDropAction(Qt.DropAction.CopyAction)
        e.accept()
        self.files_dropped.emit(got[0], got[1])

    # --- status line ------------------------------------------------------------------------

    def flash(self, text: str, ms: int = 3500):
        """Show a short message in the status line until it fades back to the live numbers."""
        self._flash_until = time.monotonic() + ms / 1000
        self.status.set_full_text(text)         # a message already written in the language of the moment
        self.flashed.emit(text)

    def _on_stats(self, fps, lag_ms):
        self.fps, self.lag_ms = float(fps), float(lag_ms)
        if time.monotonic() < self._flash_until:
            return
        w, h = self.link.native_size
        self._set_status(lambda: tr("status.stats", w=w, h=h, fps=round(fps), lag=round(lag_ms)))

    def _on_stopped(self, reason):
        self.is_lost = True
        self.canvas.set_message(lambda: f"{tr('status.lost')}\n{reason}")
        self._set_status(lambda: tr("status.lost"))
        self.state_changed.emit("lost")
