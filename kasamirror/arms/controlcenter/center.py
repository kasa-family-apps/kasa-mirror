# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Control Center (KONTROL-MERKEZI-01): the working console that takes the empty multi view while every mirrored phone has a window of its own. It keeps no setting and no logic of
its own: every key runs the very QAction a phone's toolbar button and menu entry run (ports.ControlSource), and every value is read from and written to the same hooks the menus and the
Settings window use (ports.SettingsHooks), so nothing here can disagree with them; the brain tells it to read again whenever any of them changed. Every key acts at once.

By default ONE phone is the target (the one picked in the list); the user may pick "all devices", and then only what is safe for several phones at once is offered (a region picture, a
recording of one phone are not; a screenshot and a recording of all of them put every phone into one picture or one video, and ending every mirroring asks first). KONTROL-MERKEZI-04: one page, read from top to bottom: the devices, a quiet strip of engraved keys, the phone's
settings as rows (name at the left, value at the right), the general effects and the connection and file keys. Parts wrap or move under their name when the window is narrow; the page
scrolls instead of squeezing."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ...ports import balloons, ControlPhone, ControlSource, SettingsHooks, texts, tr
from .sections import ActionStrip, DevicesPanel, EffectsPanel, Header, PhoneSection, ResultBar, ToolsPanel, _key
from .widgets import Rule, _px

PAGE_MAX = 640                    # logical pixels at 100 %: the widest the page gets (centred)
LIVE_MS = 1000                    # the live numbers are read again once a second, only while the Control Center is on screen

# (name, KEIS symbol, the key of its words, the action of the phone it runs ("" = the workspace does it), whether it is safe for several phones at once)
KEYS = (
    ("shot", "camera", "cc.s.shot", "capture.shot", True),
    ("snip", "scissors", "cc.s.snip", "capture.snip", False),
    ("rec", "record", "cc.s.rec", "", False),
    ("sound", "vol_on", "cc.s.sound", "audio.toggle", True),
    ("power", "power", "cc.s.power", "nav.power", True),
    ("rot_l", "rot_l", "cc.s.rot_l", "rotate.left", True),
    ("rot_r", "rot_r", "cc.s.rot_r", "rotate.right", True),
    ("vol_down", "vol_minus", "cc.s.vol_down", "nav.vol_down", True),
    ("vol_up", "vol_plus", "cc.s.vol_up", "nav.vol_up", True),
)
GROUPS = (("cc.capture", ("shot", "snip", "rec")), ("cc.group_power", ("power", "rot_l", "rot_r")))     # the strip: the name of a group, its keys
RECORDS = (("shots", "folder_shot", "cc.folder_shots"), ("videos", "folder_video", "cc.folder_videos"))     # the folders captures are saved in: keys of their own
SOUND = ("vol_down", "sound", "vol_up")                                                                                                       # the keys of the phone's sound row
SWITCHES = ("rec", "sound")                                                                                                                   # keys that stay down while on
FULL = {"shot": "capture.shot", "snip": "capture.snip", "rec": "rec.start", "sound": "audio.toggle", "power": "nav.power", "rot_l": "rotate.left", "rot_r": "rotate.right",
        "vol_down": "nav.vol_down", "vol_up": "nav.vol_up"}      # the whole name of each button (its balloon)
CAPTION = {k[0]: k[2] for k in KEYS}


class ControlCenter(QWidget):
    def __init__(self, source: ControlSource, hooks: SettingsHooks, parent=None):
        super().__init__(parent)
        self.setObjectName("controlcenter")
        self._src, self._h = source, hooks
        self._mode = "one"                              # "one": the picked phone; "all": every phone
        self._selected = ""
        self._phones: list[ControlPhone] = []

        self.keys = {name: _key(symbol, checkable=name in SWITCHES) for name, symbol, *_rest in KEYS}
        for name, key in self.keys.items():
            key.clicked.connect(lambda _c=False, n=name: self._run(n))
        self.folders = {kind: _key(symbol) for kind, symbol, _words in RECORDS}
        for kind, key in self.folders.items():
            key.clicked.connect(lambda _c=False, k=kind: source.open_folder(k))
        self.header = Header()
        self.devices = DevicesPanel()
        self.strip = ActionStrip(GROUPS + (("cc.records", tuple(k for k, *_r in RECORDS)),), {**self.keys, **self.folders})
        self.phone = PhoneSection([self.keys[n] for n in SOUND])
        self.effects = EffectsPanel(hooks.fx_range) if hooks.fx_get is not None else None
        self.tools = ToolsPanel()
        self.result = ResultBar()

        page = QWidget()
        self._page = page
        stack = QVBoxLayout(page)
        stack.setContentsMargins(16, 12, 16, 14)
        stack.setSpacing(0)
        for gap, part in ((0, self.header), (8, Rule()), (10, self.devices), (10, Rule()), (10, self.strip), (10, Rule()), (20, self.phone), (20, self.effects), (20, Rule()), (12, self.tools)):
            if part is not None:
                stack.addSpacing(gap)
                stack.addWidget(part)
        stack.addStretch(1)
        stack.addWidget(self.result)
        holder = QWidget()
        holder_row = QHBoxLayout(holder)
        holder_row.setContentsMargins(0, 0, 0, 0)
        holder_row.addStretch(1)
        holder_row.addWidget(page, 100)
        holder_row.addStretch(1)
        self._scroll = QScrollArea(self)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)      # the standard Windows bar, when the content does not fit
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setWidget(holder)
        self._scroll.viewport().setAutoFillBackground(False)       # the look's own ground shows through
        holder.setAutoFillBackground(False)
        page.setAutoFillBackground(False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self._scroll)

        self.header.mode_chosen.connect(self._pick_mode)
        self.devices.phone_chosen.connect(self._pick_phone)
        self.devices.close_asked.connect(source.stop)                       # a card's cross: that phone's mirroring ends
        self.result.reveal.connect(source.reveal_file)
        self._saved = source.saved_file()                                  # (what was saved before this page existed is not "just saved")
        self.phone.quality.chosen.connect(self._quality)
        self.phone.use_general.clicked.connect(self._quality_general)
        self.phone.screen.chosen.connect(self._screen)
        self.phone.look.chosen.connect(self._look)
        if self.effects is not None:
            self.effects.toggled.connect(lambda name, on: hooks.fx_set(name, on))
            self.effects.kind_chosen.connect(lambda name, value: hooks.fx_set(name + "_kind", value))
            self.effects.level_changed.connect(lambda name, value: hooks.fx_set(name, value))
        self.tools.clicked.connect(self._tool)
        source.changed.connect(self._phones_changed)
        source.message.connect(self._said)
        self._live = QTimer(self)
        self._live.setInterval(LIVE_MS)
        self._live.timeout.connect(self._read_phones)
        texts.changed.connect(self.retranslate)
        self.retranslate()

    # ---- who is the target ------------------------------------------------------------------------------------------

    def targets(self) -> list[str]:
        """The phones a key acts on: the picked one, or (all devices) every phone whose connection is alive."""
        if self._mode == "all":
            return [p.serial for p in self._phones if not p.lost]
        return [self._selected] if self._selected and any(p.serial == self._selected and not p.lost for p in self._phones) else []

    def _pick_mode(self, mode) -> None:
        self._mode = "all" if mode == "all" else "one"
        self.refresh()

    def _pick_phone(self, serial: str) -> None:
        self._selected = serial
        if self._mode == "all":
            self._mode = "one"
        self.refresh()

    def _name_of(self, serial: str) -> str:
        return next((p.name for p in self._phones if p.serial == serial), serial)

    # ---- what a key does (the same QActions the phone's toolbar runs) -------------------------------------------------

    def _run(self, name: str) -> None:
        targets = self.targets()
        src = self._src
        if name == "rec" and self._mode == "all":
            if targets or src.group_recording():
                src.group_record()                      # every phone in one video (start or stop)
        elif not targets:
            return
        elif name == "shot" and self._mode == "all":
            src.group_shot()                            # every phone in one picture
        elif name == "rec":
            serial = targets[0]
            stopping = src.action(serial, "rec.stop")[0]
            src.run(serial, "rec.stop" if stopping else "rec.start")
        elif name == "sound":                           # a switch: every target ends in the same state (off if all were on)
            wanted = not all(src.action(s, "audio.toggle")[1] for s in targets)
            for serial in targets:
                if src.action(serial, "audio.toggle")[1] != wanted:
                    src.run(serial, "audio.toggle")
        else:
            qid = next(k[3] for k in KEYS if k[0] == name)
            for serial in targets:
                src.run(serial, qid)
        self._read_keys()

    def _usable(self, name: str, targets: list[str]) -> tuple[bool, bool, str]:
        """(can be used now, is switched on, why not) of one key for the present targets."""
        src = self._src
        if self._mode == "all" and name == "rec":
            recording = src.group_recording()
            return bool(targets) or recording, recording, ""
        if not targets:
            return False, False, ""
        meta = next(k for k in KEYS if k[0] == name)
        if len(targets) > 1 and not meta[4]:
            return False, False, tr("cc.all_blocked")
        if name == "rec":
            serial = targets[0]
            recording = src.action(serial, "rec.stop")[0]
            return (recording or src.action(serial, "rec.start")[0]), recording, ""
        states = [src.action(s, meta[3]) for s in targets]
        return all(s[0] for s in states), all(s[1] for s in states), ""

    # ---- quality (one phone's own choice, the same value Settings and the menu show) ------------------------------------

    def _effective(self, serial: str) -> str:
        h = self._h
        own = h.phone_quality_get(serial) if h.phone_quality_get is not None else ""
        return own or (h.quality_get() if h.quality_get is not None else "")

    def _quality(self, level) -> None:
        if self._h.phone_quality_set is None:
            return
        for serial in self.targets():
            self._h.phone_quality_set(serial, level)
        self.refresh()

    def _quality_general(self) -> None:
        self._quality("")

    # ---- the general tools ----------------------------------------------------------------------------------------------

    def _tool(self, name: str) -> None:
        src = self._src
        if name == "refresh":
            src.refresh_devices()
        elif name == "wireless":
            src.open_settings("connection", "qr")
        elif name == "files":
            src.open_files(self._selected)
        elif name == "settings":
            src.open_settings("general", "")

    # ---- keeping what is shown true --------------------------------------------------------------------------------------

    def _phones_changed(self) -> None:
        self._read_phones()

    def _read_phones(self) -> None:
        self._phones = self._src.phones()
        serials = [p.serial for p in self._phones]
        if self._selected not in serials:
            self._selected = next((p.serial for p in self._phones if not p.lost), serials[0] if serials else "")
        self.header.set_choice(len(self._phones), self._mode)
        self.devices.set_phones(self._phones, self._selected, self._mode)
        self._targets_changed()

    def _targets_changed(self) -> None:
        targets = self.targets()
        self.phone.title.setText(tr("cc.mode_all") + f" ({len(targets)})" if self._mode == "all" else tr("cc.this_phone"))
        self._read_keys()
        self._read_screen(targets)
        self._read_look(targets)
        self._read_quality(targets)
        self.phone.fit()

    def _read_keys(self) -> None:
        targets = self.targets()
        for name, symbol, caption, _qid, _all in KEYS:
            usable, on, why = self._usable(name, targets)
            key = self.keys[name]
            recording = name == "rec" and on
            words = tr("cc.s.rec_stop") if recording else tr(caption)
            full = tr("rec.stop") if recording else tr(FULL[name])
            if self._mode == "all" and name in ("shot", "rec") and not recording:
                full = tr({"shot": "capture.shot_all", "rec": "rec.all"}[name])
            key.setText(words)
            balloons.say(key, f"{full} · {why}" if why else full)
            key.setAccessibleName(full)
            key.setEnabled(usable)
            if name in SWITCHES:
                key.setChecked(on)
            if name == "rec":                                     # as on the tool bar: the ring while idle, the square while a recording runs
                key.set_symbol("stop" if on else symbol)
            if name == "sound":                                   # as on the tool bar: the speaker is crossed while the sound is off
                key.set_symbol(symbol if on else "vol_off")
            key.update()

    def _screen(self, value) -> None:
        """The phone's own screen dark or lit again, on the targets (the same switch as the Cihaz menu: each phone answers for itself)."""
        wanted = value == "dark"
        for serial in self.targets():
            usable, dark = self._src.action(serial, "display.dark")
            if usable and dark != wanted:                         # (a phone that cannot darken its screen is not asked)
                self._src.run(serial, "display.dark")
        self._read_keys()
        self._read_screen(self.targets())

    def _read_screen(self, targets: list[str]) -> None:
        """The switch follows the phones that can darken their screen; the words under it say what it cannot show: a phone that cannot, and (several phones) which one is dark."""
        states = {s: self._src.action(s, "display.dark") for s in targets}
        able = [on for usable, on in states.values() if usable]
        self.phone.screen.set_items([("lit", tr("cc.screen_lit")), ("dark", tr("cc.screen_dark"))], self._same(["dark" if on else "lit" for on in (able or [on for _u, on in states.values()])]))
        self.phone.screen.setEnabled(bool(able))
        if len(targets) == 1:
            note = "" if able else tr("dark.unsupported")
        elif len(able) < len(states) or len(set(able)) > 1:
            note = "\n".join(f"{self._name_of(s)}: " + (tr("cc.screen_dark" if on else "cc.screen_lit") if usable else tr("dark.unsupported")) for s, (usable, on) in states.items())
        else:
            note = ""
        self.phone.set_screen_note(note)

    def _look(self, value) -> None:
        """The targets' windows with or without their bars (the same switch as the Görünüm menu)."""
        wanted = value == "bare"
        for serial in self.targets():
            if self._src.action(serial, "window.bare")[1] != wanted:
                self._src.run(serial, "window.bare")
        self._read_look(self.targets())

    def _read_look(self, targets: list[str]) -> None:
        states = [self._src.action(s, "window.bare") for s in targets]
        self.phone.look.set_items([("normal", tr("cc.look_normal")), ("bare", tr("cc.look_bare"))], self._same(["bare" if on else "normal" for _u, on in states]))
        self.phone.look.setEnabled(bool(targets) and all(u for u, _on in states))

    def _read_quality(self, targets: list[str]) -> None:
        h = self._h
        panel = self.phone
        shown = bool(h.phone_quality_get is not None and h.quality_choices)
        panel.quality_row.setVisible(shown)
        if not shown:
            return
        panel.quality.set_items([(level, tr(key).split(" (")[0]) for level, key in h.quality_choices], self._same([self._effective(s) for s in targets]))
        panel.use_general.setVisible(any(h.phone_quality_get(s) for s in targets))
        panel.quality.setEnabled(bool(targets))

    @staticmethod
    def _same(values: list[str]):
        return values[0] if values and all(v == values[0] for v in values) else None

    def refresh(self) -> None:
        """Read every value again (a setting changed somewhere: the menu, Settings, a toolbar key, a reset)."""
        h = self._h
        for kind, _symbol, words in RECORDS:
            key = self.folders[kind]
            balloons.say(key, f"{tr(words)}\n{self._src.folder(kind)}")
            key.setText(tr(words))
            key.setAccessibleName(tr(words))
        if self.effects is not None:
            for name in ("visual", "sound"):
                self.effects.set_on(name, bool(h.fx_get(name)))
                self.effects.rows[name][2].set_items(h.fx_choices(name + "_kind"), h.fx_get(name + "_kind"))
            for name, level in self.effects.levels.items():
                level.set_value(int(h.fx_get(name)))
            self.effects.fit()
        self._read_phones()

    def retranslate(self) -> None:
        self.header.retranslate()
        self.header.refresh_mark()
        self.strip.retranslate()
        self.phone.retranslate()
        self.tools.retranslate()
        if self.effects is not None:
            self.effects.retranslate()
        self.refresh()

    def _said(self, serial: str, text: str) -> None:
        saved = self._src.saved_file()
        fresh = saved is not None and saved != self._saved
        self._saved = saved
        self.result.show_result(self._name_of(serial) if serial else "", text, saved[0] if fresh else None)

    # ---- being on screen -------------------------------------------------------------------------------------------------

    def changeEvent(self, event):                               # noqa: N802
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange, QEvent.Type.StyleChange, QEvent.Type.ApplicationFontChange, QEvent.Type.FontChange):
            QTimer.singleShot(0, self._restyle)                 # a new theme or text size: what is drawn here is drawn and measured again

    def _restyle(self) -> None:
        try:
            self.header.refresh_mark()
            self.result.refresh()
            self.strip.arrange()
            self.tools.arrange()
            self._fit_width()
            self.refresh()
        except (RuntimeError, AttributeError):                  # (the window is being closed, or is not built yet)
            pass

    def showEvent(self, event):                                 # noqa: N802
        super().showEvent(event)
        self._fit_width()
        self.refresh()
        self._live.start()

    def hideEvent(self, event):                                 # noqa: N802
        self._live.stop()                                       # nothing runs while the Control Center is not on screen
        super().hideEvent(event)

    def _fit_width(self) -> None:
        self._page.setMaximumWidth(_px(PAGE_MAX))
