# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Connection points: the only things the brain and the arms share.

An arm never imports another arm. When two arms have to work together they meet here, through plain
data (Device, Frame, Action) and small contracts (PhoneLinkPort, CanvasPort, Feature). The brain
connects them; this module imports nothing from KASA Mirror.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from PySide6.QtCore import QEvent, QObject, Signal
from PySide6.QtGui import QFont, QImage, QPalette
from PySide6.QtWidgets import QApplication, QWidget

_WIFI_SERIAL = re.compile(r"^(?:adb-.+-[A-Za-z0-9]{6}\._adb-tls-connect\._tcp\.?|\d{1,3}(?:\.\d{1,3}){3}:\d{1,5})$")
_TLS_NAME = re.compile(r"^adb-(?P<serial>.+)-[A-Za-z0-9]{6}\._adb-tls-connect\._tcp\.?$")


def wifi_serial(serial: str) -> bool:
    """True when adb names a device the way it does for a wireless connection ("adb-<serial>-<random>._adb-tls-connect._tcp" or "<ip>:<port>")."""
    return bool(_WIFI_SERIAL.match(serial))


def hardware_serial(serial: str) -> str:
    """The phone's own serial number when adb's name contains it (the wireless "adb-<serial>-<random>._adb-tls-connect._tcp" form); otherwise the name unchanged.
    Used to keep a phone's remembered choices the same whether it is plugged in or on Wi-Fi."""
    m = _TLS_NAME.match(serial)
    return m.group("serial") if m else serial


FILES_MIME = "application/x-kasamirror-files"      # a drag of files from the file window: JSON {"key": "pc" or a phone's serial, "paths": [...]}


class TextHub(QObject):
    """The one place every user-visible text comes from. Modules ask for a translation KEY (`tr("picker.title")`);
    the language arm plugs the real catalogue in with `install`. `changed` tells every module to show its texts
    again after the user picks another language."""
    changed = Signal()

    def __init__(self):
        super().__init__()
        self._source: Callable[..., str] | None = None

    def install(self, source: Callable[..., str] | None) -> None:
        self._source = source

    def tr(self, key: str, **values: Any) -> str:
        return self._source(key, **values) if self._source is not None else key


texts = TextHub()


def tr(key: str, **values: Any) -> str:
    """Translate `key` into the current language (English when a language lacks it); `{name}` placeholders take `values`."""
    return texts.tr(key, **values)


class IconHub:
    """The one door to every icon of the program (the icon arm registers itself here, as the language arm does with `texts`). A screen asks for a symbol by name; it never draws an icon
    or picks an icon colour of its own. `tone` is a name ("text", "muted", "button", "accent", "on_accent", "link"), not a colour."""

    def __init__(self):
        self._service = None

    def register(self, service) -> None:
        self._service = service

    def _s(self):
        if self._service is None:
            raise RuntimeError("the icon arm is not running (create IconsArm before the arms that draw)")
        return self._service

    @property
    def KEY(self) -> int:                                   # noqa: N802  (the measures of a key at 100 %, logical pixels)
        return self._s().KEY

    @property
    def GAP(self) -> int:                                   # noqa: N802
        return self._s().GAP

    def has(self, symbol: str) -> bool:
        return self._s().has(symbol)

    def symbol_of(self, name: str) -> "str | None":
        return self._s().symbol_of(name)

    def glyph_pixmap(self, symbol: str, size: int, tone: str = "text", dpr: "float | None" = None, disabled: bool = False):
        return self._s().glyph_pixmap(symbol, size, tone, dpr, disabled)

    def glyph_icon(self, symbol: str, size: int, tone: str = "button", dpr: "float | None" = None, disabled_tone: "str | None" = None):
        return self._s().glyph_icon(symbol, size, tone, dpr, disabled_tone)

    def tone_color(self, tone: str):
        return self._s().tone_color(tone)

    def key_button(self, symbol: str, symbol_off: "str | None" = None, plain: bool = False, key: "int | None" = None, focusable: bool = False):
        return self._s().key_button(symbol, symbol_off, plain, key, focusable)

    def pair_key(self, first, second, first_symbol: str, second_symbol: str):
        return self._s().pair_key(first, second, first_symbol, second_symbol)

    def is_key(self, widget) -> bool:
        return self._s().is_key(widget)

    def look(self) -> str:
        """The look in force: "light", "dark" or "retro"."""
        return self._s().look()

    def set_look(self, name: str) -> None:
        """Said by the theme before it sets its colours, so that every drawing takes the metal of that look."""
        self._s().set_look(name)

    def metal(self, theme: "str | None" = None) -> dict:
        """The metal of a look ("light" / "dark", or the one in force): the colours every surface of the program is made of."""
        return self._s().metal(theme)

    def bevel(self, painter, rect, sunken: bool = False, face=None, outline: bool = False, depth: int = 2, theme: "str | None" = None):
        """A square raised or sunken edge (light from the top left) drawn into `rect`; returns the rectangle inside it."""
        return self._s().bevel(painter, rect, sunken, face, outline, depth, theme)

    def brushed(self, color):
        return self._s().brushed(color)

    def sheet_metal(self, color):
        """The brushed face of a whole window, with the reflections of the light from the top left."""
        return self._s().sheet_metal(color)

    def shine(self, painter, rect, sunken: bool = False, strength: float = 1.0):
        """The still light on a raised or sunken face (`strength` below 1 for a face that should stay calm, such as the teal of a main button)."""
        self._s().shine(painter, rect, sunken, strength)

    def round_bevel(self, painter, rect, face, dot=None, theme: "str | None" = None):
        """The pressed-in circle of a radio button."""
        self._s().round_bevel(painter, rect, face, dot, theme)

    def folder_icon(self, size: int):
        return self._s().folder_icon(size)

    def file_icon(self, kind: str, size: int):
        return self._s().file_icon(kind, size)


icons = IconHub()


class LookHub:
    """What a screen needs to know about the theme in force, and the one way it dresses a widget of its own. A theme is either one of the original looks (`mechanical` False: each screen's
    own style sheet and rounded drawing) or a theme that draws everything itself (`mechanical` True: Retro Titanium 98, and any later theme of that kind). The workspace arm sets it
    (`wear`) before it sets the colours, and calls `dress_all` afterwards; no screen needs to know a theme by its name."""

    def __init__(self):
        self.mechanical = False
        self.engraving = None
        self.picture_ground = None
        self.accent_tone = "on_accent"                 # the icon tone on a main button: light on a coloured one, "button" where a theme's main button is a key like the others

    def wear(self, mechanical: bool, accent_tone: str = "on_accent", engraving: "Callable | None" = None, picture_ground: "str | None" = None) -> None:
        self.picture_ground = picture_ground           # the look's own colour around a mirrored picture ("#rrggbb"); None: the viewer's own dark ground
        self.mechanical = mechanical
        self.accent_tone = accent_tone
        self.engraving = engraving                     # a theme's own light on an engraved picture (picture -> picture); None: the picture as it is

    def sheet(self, widget, original: "str | Callable[[], str]", mechanical: "str | Callable[[], str]" = "") -> None:
        """`original` is the widget's own style sheet in the original looks; `mechanical` what it keeps when the theme draws everything (usually nothing)."""
        widget.setProperty("kasaSheet", (original, mechanical))
        self._dress(widget, force=False)

    def refresh(self, widget) -> None:
        """The colours changed: a sheet that is made from the palette is made again (set only when it really differs)."""
        self._dress(widget, force=False)

    def dress_all(self, widgets) -> None:
        for widget in widgets:
            if widget.property("kasaSheet") is not None:
                self._dress(widget, force=True)

    def _dress(self, widget, force: bool) -> None:
        pair = widget.property("kasaSheet")
        if pair is None:
            return
        css = pair[1 if self.mechanical else 0]
        css = css() if callable(css) else css
        if widget.styleSheet() == css and not force:
            return
        if force and widget.styleSheet():
            widget.setStyleSheet("")                 # (palette(...) words are read again)
        if css or widget.styleSheet():
            widget.setStyleSheet(css)
        if self.mechanical and not css:
            widget.setPalette(QPalette())            # an original sheet leaves its colours on the widget: a theme that draws everything starts from the application's own

    def radius(self, original: float) -> float:
        """The corner of something a screen paints itself: its own rounding, or square."""
        return 0.0 if self.mechanical else original


looks = LookHub()


class _FontFollower(QObject):
    """Keeps the font of one widget at the application font times a factor (plus some points): set now and again whenever the text size changes. A child of the widget: it goes with it.
    A style sheet that is written again (a new theme, a new text size) gives a widget back the font it found when the sheet was first applied; the follower sees that (the widget's style or
    font changed) and puts its own font back, so the size is always the one the text size asks for."""

    def __init__(self, hub: "TextSizeHub", widget: QWidget, factor: float, add: float, weight: "QFont.Weight | None"):
        super().__init__(widget)
        self._hub, self._widget, self._factor, self._add, self._weight = hub, widget, factor, add, weight
        self._busy = False
        hub.changed.connect(self.apply)
        widget.installEventFilter(self)
        self.apply()

    def _wanted(self) -> QFont:
        font = QFont(QApplication.font())
        font.setPointSizeF(font.pointSizeF() * self._factor + self._add * self._hub.scale())          # (the extra points grow with the text too: the hierarchy keeps its proportions)
        if self._weight is not None:
            font.setWeight(self._weight)
        return font

    def apply(self) -> None:
        self._busy = True
        try:
            self._widget.setFont(self._wanted())
        finally:
            self._busy = False

    def eventFilter(self, watched, event):                        # noqa: N802 (Qt name)
        if not self._busy and event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange):
            want = self._wanted()
            have = watched.font()
            if abs(have.pointSizeF() - want.pointSizeF()) > 0.01 or (self._weight is not None and have.weight() != want.weight()):
                self.apply()
        return False


class TextSizeHub(QObject):
    """The text size of the program as every arm sees it (YAZI-BOYUTU-01): the application font relative to the 9 pt Windows default (the workspace arm sets that font from Windows' Text size and
    the user's choice and sends `changed` once when the choice changes). A size fixed in pixels is `px(value)` and is set again on `changed`; a heading font is `sized(widget, factor)` and follows by
    itself. The phone's picture is not text and is never part of this."""
    changed = Signal()
    REFERENCE_PT = 9.0

    def scale(self) -> float:
        return max(1.0, QApplication.font().pointSizeF() / self.REFERENCE_PT)

    def px(self, value: float) -> int:
        return round(value * self.scale())

    def sized(self, widget: QWidget, factor: float = 1.0, add: float = 0.0, weight: "QFont.Weight | None" = None) -> None:
        """The widget's font is the application font times `factor` plus `add` points (with a weight if given); it follows a later change of the text size too."""
        _FontFollower(self, widget, factor, add, weight)


textsize = TextSizeHub()


class ResizeHub(QObject):
    """Whether a window is being resized by the user right now (the pointer holds an edge). The windows say so (workspace), the picture reads it (viewer): while it is on, the picture is drawn
    with the cheap filter, so every step of the drag is quick; when it goes off the picture is drawn once more with the full filter. Nothing else is shared."""
    changed = Signal(bool)

    def __init__(self):
        super().__init__()
        self.active = False
        self.preview = False        # the group preview is showing (the real windows are invisible and only need to run at half speed for Windows' live pictures to stay live)

    def set(self, on: bool) -> None:
        if bool(on) != self.active:
            self.active = bool(on)
            self.changed.emit(self.active)


resizing = ResizeHub()


@dataclass
class FxPair:
    """Two magnetic windows that may be about to snap together, as the workspace sees them (MANYETIK-EFEKT-01). `a` is a window of the group that is being moved, `b` a window it could
    snap to: visible rectangles in physical pixels (left, top, right, bottom; right and bottom are the first pixel outside). `scale` is the monitor's scale (1.0 = 96 dpi), `place(hwnd)`
    puts a window of the effect directly above the higher of the two in Windows' stacking order, without taking the focus."""
    a: tuple
    b: tuple
    scale: float
    place: Callable[[int], None]


class MagnetFxHub(QObject):
    """The one line between the magnetic windows (workspace arm) and the effect arm: the workspace says which pairs are near while a window is dragged (nearest first, `None` or an empty
    list when none, or the drag ended); the effect arm listens. Neither knows the other."""
    pairs = Signal(object)

    def publish(self, pairs) -> None:
        self.pairs.emit(pairs)


magnet_fx = MagnetFxHub()


class LanguagePort(Protocol):
    """What the workspace may use of the language arm: the list for Ayarlar > Dil, the current choice and the switch."""
    def languages(self) -> list[tuple[str, str]]: ...      # (code, name in the CURRENT language), always the same 15
    def current(self) -> str: ...
    def choose(self, code: str) -> None: ...


class LegalPort(Protocol):
    """What the workspace may use of the legal arm (the Hakkında menu): the privacy policy, the About window, the licence notices."""
    def show_privacy(self, parent=None) -> None: ...
    def show_about(self, parent=None) -> None: ...
    def open_licences(self) -> bool: ...                       # False when the notices file is not there
    def has_licences(self) -> bool: ...


@dataclass(frozen=True)
class Device:
    """An Android device seen by adb (phone, tablet, foldable, ...)."""
    serial: str
    state: str
    model: str = ""
    name: str = ""
    api_level: int = 0           # 0 = not asked yet
    kind: str = ""               # code: "phone", "tablet", "tv", "watch" or "car" (shown through the translation keys kind.*)
    unsupported: str = ""        # translation key of the reason when the device cannot be mirrored ("" = it can); {api} = api_level
    notice: str = ""             # translation key of a remark that does not block (for example: this Android version is untested)
    panels: tuple = ()           # the built-in screens the phone reports: (pixel width, pixel height, x dpi, y dpi); the window uses them for the real size
    via: tuple = ()              # the serials the SAME phone also has on another connection (USB and Wi-Fi are one phone; the devices arm merges them by its trusted identity)

    @property
    def transport(self) -> str:
        """"wifi" for a wireless connection, "usb" for everything else (cable, emulator)."""
        return "wifi" if wifi_serial(self.serial) else "usb"

    @property
    def also_other_transport(self) -> bool:
        """True when the phone is connected both by cable and by Wi-Fi at once (shown as one phone)."""
        return any(wifi_serial(v) != wifi_serial(self.serial) for v in self.via)

    @property
    def online(self) -> bool:
        return self.state == "device"

    @property
    def usable(self) -> bool:
        return self.online and not self.unsupported

    @property
    def title(self) -> str:
        return self.name or self.model or self.serial


@dataclass
class YuvFrame:
    """The decoded picture as it came from the decoder (planar 4:2:0, BT.709 limited range), for the graphics card to scale and colour-convert.
    `planes` are (address, bytes per row, width, height) of Y, U and V; `keep` owns the memory behind the addresses (it is freed with it)."""
    width: int
    height: int
    planes: tuple
    keep: object
    nv12: bool = False               # two planes: luma and interleaved chroma (what the hardware decoder gives), else three planes


@dataclass
class Frame:
    """One picture of the phone, ready to paint. Either `image` (already scaled to the window and rotated, by the processor) or `yuv` (the graphics
    card does the scaling, the colour conversion and the rotation)."""
    image: "QImage | None"   # already scaled to the window and rotated by `view_rotation`
    pixels: bytes            # keeps the buffer behind `image` alive
    native_w: int
    native_h: int
    view_rotation: int = 0
    yuv: "YuvFrame | None" = None


@dataclass(frozen=True)
class Action:
    """A button, menu entry or shortcut an arm offers. The workspace decides how to show it: one Action becomes
    one QAction, so a button and its menu entry always share the shortcut, the check mark and the enabled state."""
    label: str                        # translation key of what the menu shows (also the button's name), e.g. "rotate.left"
    tooltip: str = ""                 # optional translation key of the extra words for the hover balloon; the shortcut is added automatically
    callback: Callable[[], None] | None = None
    where: str = "toolbar"            # "toolbar", "menu" or "both"
    order: int = 0                    # position inside its place (lower first)
    shortcut: str = ""                # for example "Alt+S"
    checkable: bool = False
    checked: bool = False
    on_toggle: Callable[[bool], None] | None = None
    separator_before: bool = False
    icon: str = ""                    # icon name from the workspace's icon set ("" = text only)
    group: str = ""                   # fallback menu group ("view", "rotate", "capture", "settings"): used only when the menu layout (workspace/menus.py LAYOUT) does not name this action
    exclusive_group: str = ""         # checkable entries with the same name act like radio buttons (one checked at a time)
    enabled: bool = True              # state when the entry is created
    enabled_signal: Any = None        # optional Qt signal(bool): the arm tells later whether the entry is usable (for example Stop only while recording)
    checked_signal: Any = None        # optional Qt signal(bool): the arm tells later what a checkable entry really holds (for example a switch that could not be turned on)
    balloon: str = ""                 # translation key of the short hover balloon of a toolbar button (a few words, one line, like Windows); "" = the label
    balloon_off: str = ""             # for a checkable entry: the balloon while it is switched off (balloon is then the one while it is on)
    icon_off: str = ""                # for a checkable entry: the icon while it is switched off (icon is then the one while it is on)
    plain: bool = False               # a checkable button that never gets the highlighted "pressed" look: its icon shows the state


@dataclass(frozen=True)
class ControlPhone:
    """One mirrored phone as KASA Control Center shows it (KONTROL-MERKEZI-01): who it is, how it is connected and the live numbers of its picture."""
    serial: str
    name: str
    wifi: bool = False                 # connected over Wi-Fi (else USB)
    width: int = 0                     # the picture's size in pixels (0 = not known yet)
    height: int = 0
    fps: float = 0.0
    lag_ms: float = 0.0
    lost: bool = False                 # the connection is gone


class ControlSource(QObject):
    """What KASA Control Center may ask of the workspace (it never imports the workspace): the mirrored phones, and the very same actions a phone's toolbar and menu run. The workspace
    arm implements it (workspace/control_source.py). `changed` says the list of phones or a live number changed; `message(serial, text)` carries what a phone said in its status line
    (the result of an action)."""
    changed = Signal()
    message = Signal(str, str)

    def phones(self) -> list[ControlPhone]:
        return []

    def action(self, serial: str, action_id: str) -> tuple[bool, bool]:
        """(the phone offers this action and it can be used now, it is switched on) of the toolbar/menu action `action_id` of that phone."""
        return False, False

    def run(self, serial: str, action_id: str) -> None:
        """Run that action as a click on its toolbar button does."""

    def group_shot(self) -> None:
        """One screenshot of all mirrored phones side by side."""

    def group_record(self) -> None:
        """Start the video of all phones, or finish the one running."""

    def group_recording(self) -> bool:
        return False

    def folder(self, kind: str) -> str:
        """The folder screenshots ("shots") or recordings ("videos") are saved in."""
        return ""

    def open_folder(self, kind: str) -> None:
        """Open that folder, with the last file saved there selected."""

    def saved_file(self) -> "tuple | None":
        """(path, stamp) of the newest file this program saved in this session, or None."""
        return None

    def reveal_file(self, path) -> None:
        """Show this file, selected, in its folder."""

    def stop(self, serial: str) -> None:
        """Stop mirroring that phone (its view is closed the ordinary way)."""

    def refresh_devices(self) -> None: ...

    def open_settings(self, category: str = "", part: str = "") -> None: ...

    def open_files(self, serial: str = "") -> None: ...


class PhoneLinkPort(Protocol):
    """What the other arms may use of a connected phone."""
    serial: str
    rotation: int                     # display rotation of the phone, 0..3
    native_size: tuple[int, int]
    is_running: bool
    audio_state: Any                  # Qt signal audio_state(state, reason)
    def subscribe(self, kind: str, callback) -> None: ...         # raw messages for the recorder and the audio player (reading thread)
    def unsubscribe(self, kind: str, callback) -> None: ...
    parameter_sets: Any               # bytes or None: the stream's SPS/PPS when the encoder sends them only at the start
    def request_key_frame(self) -> None: ...                       # a recording starts on a key frame
    def request_audio(self, owner: str, capture: bool, aac: bool = False) -> None: ...      # combined with other owners' wishes
    def set_max_size(self, longest_side: int) -> None: ...      # 0 = the phone's own size; restarts only this phone's connection
    frame_ready: Any                  # Qt signals: frame_ready(), size_changed(w, h, rot),
    size_changed: Any                 # stats(fps, lag_ms), stopped(reason)
    stats: Any
    stopped: Any
    session_started: Any              # Qt signals of the phone's helper connection: a (new) session is up / the session ended (FIZIKSEL-EKRAN-02)
    session_ended: Any

    def set_target(self, width: int, height: int, rotation: int = 0) -> None: ...
    def set_gpu_output(self, on: bool) -> None: ...                # True: pictures come as YUV planes (Frame.yuv) for the graphics card, not as scaled images
    def take_frame(self) -> Frame | None: ...
    def video_metrics(self) -> dict: ...   # current live queue and last completed local sampling window
    @property
    def video_session(self) -> object | None: ...   # changes on every reconnection
    def send_touch(self, action: int, x: int, y: int, frame_w: int, frame_h: int) -> None: ...
    def send_key(self, action: int, keycode: int, meta: int = 0) -> None: ...
    def tap_key(self, keycode: int, meta: int = 0) -> None: ...
    def send_text(self, text: str) -> None: ...
    def send_scroll(self, x: int, y: int, frame_w: int, frame_h: int, horizontal: float, vertical: float) -> None: ...
    def rotation_rows(self) -> "tuple | None": ...               # the phone's two rotation settings as ((value, revision), (value, revision)); None: not to be had this way
    def rotation_put(self, index: int, value: str, expected: tuple) -> "tuple | None": ...    # (written, rows after); only if the row is still `expected`; None: no answer
    def screenshot(self) -> "bytes | None": ...                  # the screen at full size as the phone's PNG; None: not to be had this way
    def app_list(self) -> "str | None": ...                      # the launcher's apps as JSON text; None: not to be had
    def screen_tree(self) -> "str | None": ...                   # the controls of the screen as JSON text; None: not to be had
    def screen_timeout(self) -> "tuple | None": ...              # (milliseconds, the phone's serial number); None: not to be had this way
    def keep_active(self) -> "tuple | None": ...                 # one "the phone is in use" signal: (signalled, the screen's timeout in ms, -1 not known); None: no answer. Blocking
    def display_state(self, op: int = 0) -> "tuple | None": ...  # FIZIKSEL-EKRAN-01: (status, state) of the phone's physical screen after op (0 read, 1 darken, 2 light); None: no answer. Blocking
    def clipboard_text(self) -> "str | None": ...                # the phone's clipboard text ("" none); None: no answer. Blocking
    def set_clipboard_text(self, text: str) -> bool: ...          # blocking
    def clipboard_stamp(self) -> "str | None": ...               # changes with every write to the phone's clipboard. Blocking
    def shell_result(self, command: list[str], timeout: int = 10) -> str: ...      # blocking: call it from a worker thread, never from the GUI thread
    def stop(self) -> None: ...


class CanvasPort(Protocol):
    """What the other arms may use of the picture of a phone."""
    native_changed: Any               # Qt signal, emitted when the phone's size or the view rotation changes

    @property
    def view_rotation(self) -> int: ...
    def native_size(self) -> tuple[int, int]: ...
    def rotated_native_size(self) -> tuple[int, int]: ...
    def rotate_view(self, delta_degrees: int) -> None: ...
    def set_zoom_size(self, size) -> None: ...                  # the picture is drawn at exactly this size (device-independent pixels, never bigger than the area); None = fill the area
    def picture_size(self) -> tuple[float, float]: ...            # the size the picture is really drawn at (device-independent pixels)
    def picture_rect(self): ...                                  # where the picture is drawn inside the widget, as a QRect (device-independent pixels, kept inside the widget)
    def set_message(self, text: "str | Callable[[], str]") -> None: ...      # a callable is asked again at every repaint (follows the language)
    def thumbnail(self, side: int, *, cached: bool = True) -> "QImage | None": ...  # cached fallback only for dragging


class Feature(Protocol):
    """Something an arm attaches to one phone: it offers actions and may report messages."""
    def actions(self) -> list[Action]: ...


class MenuSink:
    """A right-click menu normally opens and waits for the person's choice (`run_menu`). While the program does something for an agent (`active`) the menu is not drawn: it is kept
    here, and the agent reads its entries and chooses one."""
    def __init__(self):
        self.active = False
        self.menu = None

    def take(self, menu) -> bool:
        if not self.active:
            return False
        old, self.menu = self.menu, menu
        if old is not None and old is not menu:
            old.deleteLater()
        return True


menu_sink = MenuSink()


class _AgentActing:
    """True while the program does something an agent asked for: what would touch the person's own clipboard is then left out unless the agent was told to."""
    now = False


agent_acting = _AgentActing()


def run_menu(menu, pos):
    """Open `menu` at `pos` and wait for the choice (None for an agent: its menu is kept, not shown)."""
    return None if menu_sink.take(menu) else menu.exec(pos)


@dataclass(frozen=True)
class AgentHost:
    """What the agent arm may ask of the program, handed over by the brain (the arm imports no other arm). Questions about what is open, and what the device list does: start and stop mirroring a phone."""
    phones: Callable[[], dict]                             # serial -> PhoneLinkPort of every phone that is open
    phone_surface: Callable[[str], Any]                    # serial -> the widget that shows that phone's picture (None when its tab is not built)
    serial_of: Callable[[Any], "str | None"]               # any widget -> the serial of the phone whose picture it shows or lies inside (None: not a phone view)
    title_of: Callable[[str], str]                         # serial -> the name shown for that phone
    main_window: Callable[[], Any]                         # the main window
    capture_area: Callable[[str, "tuple | None", bool], None] = None    # (serial, (x, y, w, h) as 0..1 of the picture as the person sees it, or None = the whole screen, also to the clipboard): the screenshot feature, saved as the person's own
    capture_last: Callable[[str], tuple] = None            # serial -> (how many captures were finished, the file of the last one or "")
    devices: Callable[[], list] = None                     # every Device the program sees now
    open_device: Callable[[Any], None] = None              # Device -> mirror it, as "Yansıt" of the device list does
    close_device: Callable[[str], None] = None             # serial -> close its tab, as the person's own close does


@dataclass
class SettingsHooks:
    """What the Settings window may use, handed over by the brain (the window belongs to the settings arm, the things it changes belong to the other arms). A missing hook
    (None) means that setting is not offered. Every setter applies at once and every getter answers from the arm that keeps the value."""
    language: Any = None                                   # a LanguagePort: the 15 names in the current language, the current choice, the switch
    legal: Any = None                                      # a LegalPort: the Hakkında windows
    theme_choices: tuple = ()                              # ((mode, translation key), ...)
    theme_get: Callable[[], str] | None = None
    theme_set: Callable[[str], None] | None = None
    text_size_choices: tuple = ()                          # (percent, ...): the text sizes the user may choose
    text_size_get: Callable[[], int] | None = None
    text_size_set: Callable[[int], None] | None = None
    aspect_lock_get: Callable[[], bool] | None = None
    aspect_lock_set: Callable[[bool], None] | None = None
    scroll_hint_get: Callable[[], bool] | None = None
    scroll_hint_set: Callable[[bool], None] | None = None
    multi_layout_choices: tuple = ()                       # ((mode, translation key), ...): the multi view's layouts (COKLU-YERLESIM-01)
    multi_layout_get: Callable[[], str] | None = None
    multi_layout_set: Callable[[str], None] | None = None
    multi_columns_choices: tuple = ()                      # (1, 2, ... ): the number of columns the custom layout may have
    multi_columns_get: Callable[[], int] | None = None
    multi_columns_set: Callable[[int], None] | None = None
    control_auto_get: Callable[[], bool] | None = None     # KASA Control Center shows itself in the empty multi view while every phone has a window of its own (KONTROL-MERKEZI-01)
    control_auto_set: Callable[[bool], None] | None = None
    bare_get: Callable[[str], Any] | None = None           # the frameless look of one phone's own window (CERCEVESIZ-GORUNUM-01); None = it has no window of its own
    bare_set: Callable[[str, bool], None] | None = None
    snap_get: Callable[[str], bool] | None = None           # what a dragged window is pulled to (MANYETIK-GENISLETME-01): "kasa", "screen", "other"
    snap_set: Callable[[str, bool], None] | None = None
    screen_sizes: Callable[[], dict] | None = None         # the monitor and the connected phones: typed-in and detected diagonals (see WorkspaceArm.screen_sizes)
    monitor_diag_set: Callable[[str, float | None], None] | None = None      # (monitor name, inches or None = automatic)
    phone_diag_set: Callable[[str, float | None], None] | None = None        # (phone serial, inches or None = automatic)
    quality_choices: tuple = ()                            # ((level, translation key), ...) for phones nobody chose a resolution for
    quality_get: Callable[[], str] | None = None
    quality_set: Callable[[str], None] | None = None
    phone_quality_get: Callable[[str], str] | None = None          # one phone's own resolution, "" = it follows the general one
    phone_quality_set: Callable[[str, str], None] | None = None    # (serial, level or "")
    pc_folder_get: Callable[[], str] | None = None         # the folder this computer's side of the file window opens in
    pc_folder_set: Callable[[str], None] | None = None
    update_auto_get: Callable[[], bool] | None = None
    update_auto_set: Callable[[bool], None] | None = None
    update_check: Callable[[], None] | None = None
    awake_get: Callable[[], bool] | None = None            # keep every connected phone's screen on
    awake_set: Callable[[bool], None] | None = None
    phones: Callable[[], tuple] | None = None              # ([(serial, name)] of the ready phones, the serial of the one in front or "")
    audio_get: Callable[[str], bool] | None = None         # "phone sound on this PC", per phone
    audio_set: Callable[[str, bool], None] | None = None
    phone_folder_get: Callable[[str], str] | None = None   # the folder files dropped on this phone go to
    phone_folder_choose: Callable[[str, str, Any], bool] | None = None      # (serial, name, parent window): ask for a folder on the connected phone
    wireless_panel: Callable[[], Any] | None = None        # a widget with the wireless sections (QR code, pairing code, phones on this network), from the wireless arm
    device_cards: Callable[[], Any] | None = None          # a widget listing the connected phones as cards, from the workspace arm
    update_schedule_get: Callable[[], tuple] | None = None # (daily | weekly, weekday 0..6, "HH:MM")
    update_schedule_set: Callable[[str, int, str], None] | None = None
    update_last: Callable[[], tuple] | None = None # (when, "current" | "update" | "failed" | "", version)
    fx_get: Callable[[str], Any] | None = None             # the magnetic-window effects (MANYETIK-EFEKT-01): one value by name: visual, visual_kind, sound, sound_kind, volume, intensity
    fx_set: Callable[[str, Any], None] | None = None
    fx_choices: Callable[[str], tuple] | None = None       # ((value, label), ...) of a name that has a list (the two styles)
    fx_range: Callable[[str], tuple] | None = None         # (lowest, highest) whole percent of a level: volume, intensity
    reset: Callable[[], None] | None = None                # Settings > Genel > Varsayılana döndür (asked for after the user confirmed): the preferences go back to their defaults
    agents_list: Callable[[], list] | None = None          # the agent programs of this computer: [{"id", "name", "state", "file", "verified"}] (integrations arm)
    agents_set: Callable[[str, bool], str] | None = None   # connect (True) or remove (False) one of them, only when the person asks; returns its state


class BalloonHub:
    """THE one way to give anything in the program a balloon (an explanation shown when the pointer rests on it). No arm calls Qt's tooltip itself (tools/architecture_check.py fails
    when one does): the words go in through here, and arms/balloons alone draws them (look, wrapping, staying on the screen, when they are shown).

        balloons.say(widget, text)              words already translated (the owner writes them again when the language changes)
        balloons.key(widget, "some.key")        a translation key: the words follow the language by themselves
        balloons.tab(tab_widget, index, text)   the balloon of one tab

    A balloon is shown for a symbol button and for words that are cut short; `always=True` shows it on anything else too."""

    def __init__(self):
        self._service = None

    def provide(self, service) -> None:
        self._service = service

    @staticmethod
    def say(target, text: str, *, always: bool = False) -> None:
        """`target`: a widget, a QAction or a list item."""
        if always:
            target.setProperty("balloon_always", True)
        target.setToolTip(text)

    def key(self, target, key: str, *, always: bool = False, **values) -> None:
        target.setProperty("balloon_key", key)
        target.setProperty("balloon_values", values)
        self.say(target, tr(key, **values), always=always)

    @staticmethod
    def tab(tabs, index: int, text: str) -> None:
        tabs.setTabToolTip(index, text)

    def show_now(self, widget, over, text: str) -> None:
        """A balloon at a place of the program's own choosing (`over`: global rectangle), for something that is not a widget of its own."""
        if self._service is not None:
            self._service.show_now(widget, over, text)

    def hide_now(self) -> None:
        if self._service is not None:
            self._service.hide_now()


balloons = BalloonHub()
