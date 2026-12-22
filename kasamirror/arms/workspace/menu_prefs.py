# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The menu entries that stand for a setting. They read and write through the very hooks the Settings window uses (ports.SettingsHooks, handed over by the brain), so a menu and Settings
can never disagree: the menu is built again each time it opens, and after a choice in a menu the open Settings window reads again. Without hooks (a test of the window alone) these
entries are left out."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDateTime, QLocale, Qt, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QWidgetAction

from ... import CONTACT_EMAIL, SOURCE_URL
from ...host import save_places
from ...ports import balloons, tr
from .scroll_hint import setting as scroll_setting
from .step_row import StepRow
from .window_fit import lock_setting

_hooks = None
_changed = lambda: None
_ask_reset = None


def provide(hooks, changed, ask_reset) -> None:
    """`hooks`: ports.SettingsHooks. `changed()`: something was set here, an open Settings window reads again. `ask_reset(parent)`: the same question and reset as in Settings."""
    global _hooks, _changed, _ask_reset
    _hooks, _changed, _ask_reset = hooks, changed, ask_reset


def changed() -> None:
    _changed()


def sync(tab) -> None:
    """The switches a phone's actions share with Settings are set from the one kept value, so a menu or a toolbar button never shows an old state. Only that phone's own
    sound is read for it."""
    wanted = {"fit.lock": lock_setting.enabled, "scrollhint.menu": scroll_setting.enabled}
    if _hooks is not None and _hooks.audio_get is not None:
        wanted["audio.toggle"] = _hooks.audio_get(tab.device.serial)
    offered = tab.action_map()
    general = offered.get("quality.general")
    if general is not None and _hooks is not None and _hooks.quality_get is not None:
        general.setText(f"{tr('quality.general')}: {tr('quality.' + _hooks.quality_get())}")      # (and says what that is now)
    for name, on in wanted.items():
        act = offered.get(name)
        if act is not None and act.isCheckable() and act.isChecked() != bool(on):
            act.setChecked(bool(on))


class Builder:
    """Fills one named entry into a menu. `keep` collects what is made, to be deleted when the menu is built again."""

    def __init__(self, owner, settings, tab, keep: list):
        self.owner, self.settings, self.tab, self.keep = owner, settings, tab, keep

    # ---- small pieces -------------------------------------------------------------------------------------------

    def entry(self, menu: QMenu, words: str, callback=None, enabled: bool = True, name: str = "", checked=None) -> QAction:
        act = QAction(words, menu)
        act.setObjectName(name)
        if checked is not None:
            act.setCheckable(True)
            act.setChecked(bool(checked))
        if callback is not None:
            act.triggered.connect(lambda on=False: callback(on) if checked is not None else callback())
        act.setEnabled(enabled)
        menu.addAction(act)
        self.keep.append(act)
        return act

    def sub(self, menu: QMenu, words: str, name: str) -> QMenu:
        child = QMenu(words, menu)
        child.setFont(QApplication.font("QMenu"))
        child.setObjectName(name)
        child.menuAction().setObjectName(name)
        menu.addMenu(child)
        self.keep.append(child)
        return child

    def choices(self, menu: QMenu, items, current, choose):
        group = QActionGroup(menu)
        group.setExclusive(True)
        for value, words in items:
            group.addAction(self.entry(menu, words, lambda _on, v=value: choose(v), checked=value == current, name=str(value)))

    def row(self, menu: QMenu, row: StepRow, name: str):
        act = QWidgetAction(menu)
        act.setObjectName(name)
        act.setDefaultWidget(row)
        menu.addAction(act)
        self.keep.append(act)

    def go(self, category: str, part: str = ""):
        return lambda: self.settings(category, part)

    # ---- the entries, by the name the layout table uses ----------------------------------------------------------

    def add(self, menu: QMenu, name: str):
        if _hooks is None:
            return
        getattr(self, "_" + name)(menu, _hooks)

    def _multi_layout(self, menu, h):
        """The multi view's layout (COKLU-YERLESIM-01): five choices and, for the custom one, the number of columns; the same two values Settings shows (hooks)."""
        if h.multi_layout_get is None:
            return
        child = self.sub(menu, tr("multi.layout"), "multi.layout")
        self.choices(child, [(m, tr(k)) for m, k in h.multi_layout_choices], h.multi_layout_get(), h.multi_layout_set)
        choices = list(h.multi_columns_choices)

        def step(by: int):
            at = choices.index(h.multi_columns_get()) + by
            if 0 <= at < len(choices):
                h.multi_columns_set(choices[at])
                _changed()

        self.row(child, StepRow(tr("multi.columns"), lambda: step(-1), lambda: step(1), value=lambda: str(h.multi_columns_get()),
                                can=lambda: (h.multi_columns_get() != choices[0], h.multi_columns_get() != choices[-1])), "multi.columns")

    def _control_center(self, menu, h):
        """KASA Control Center shows itself in the empty multi view (KONTROL-MERKEZI-01): the same switch Settings > Pencere shows (hooks)."""
        if h.control_auto_get is not None:
            self.entry(menu, tr("cc.auto"), h.control_auto_set, checked=h.control_auto_get(), name="cc.auto")

    def _magnet_fx(self, menu, h):
        """The effects of magnetic windows: the same values Settings shows (hooks), so the two can never disagree."""
        if h.fx_get is None:
            return
        child = self.sub(menu, tr("magnetfx.grp"), "magnetfx")
        self.entry(child, tr("magnetfx.visual"), lambda on: h.fx_set("visual", on), checked=h.fx_get("visual"), name="magnetfx.visual")
        self.choices(self.sub(child, tr("magnetfx.visual_kind"), "magnetfx.visual_kind"), h.fx_choices("visual_kind"), h.fx_get("visual_kind"), lambda v: h.fx_set("visual_kind", v))
        self.entry(child, tr("magnetfx.sound"), lambda on: h.fx_set("sound", on), checked=h.fx_get("sound"), name="magnetfx.sound")
        self.choices(self.sub(child, tr("magnetfx.sound_kind"), "magnetfx.sound_kind"), h.fx_choices("sound_kind"), h.fx_get("sound_kind"), lambda v: h.fx_set("sound_kind", v))
        for name, tips in (("volume", (tr("nav.vol_down"), tr("nav.vol_up"))), ("intensity", ("", ""))):          # a level: the same whole percent Settings shows, in steps of 5 here
            low, high = h.fx_range(name)

            def step(by: int, name=name, low=low, high=high):
                h.fx_set(name, max(low, min(high, h.fx_get(name) + by * 5)))
                _changed()

            self.row(child, StepRow(tr("magnetfx." + name), lambda step=step: step(-1), lambda step=step: step(1), value=lambda name=name: f"{h.fx_get(name)} %",
                                    can=lambda name=name, low=low, high=high: (h.fx_get(name) > low, h.fx_get(name) < high), tips=tips), "magnetfx." + name)

    def _wireless(self, menu, h):
        if self.settings is None or h.wireless_panel is None:
            return
        child = self.sub(menu, tr("picker.wireless"), "wireless")
        self.entry(child, tr("picker.wireless_qr"), self.go("connection", "qr"), name="wireless.qr")
        self.entry(child, tr("picker.wireless_code"), self.go("connection", "code"), name="wireless.code")

    def _awake(self, menu, h):
        if h.awake_get is not None:
            self.entry(menu, tr("awake.toggle"), lambda on: h.awake_set(on), checked=h.awake_get(), name="awake.toggle")

    def _connection(self, menu, h):
        if self.settings is not None:
            self.entry(menu, tr("menu.connection_settings"), self.go("connection", "devices"), name="connection.settings")

    def _screen_size(self, menu, h):
        if self.settings is None or h.screen_sizes is None:
            return
        monitor = h.screen_sizes()["monitor"]
        inches = monitor["value"] or monitor["detected"]
        self.entry(menu, tr("size.title") + (f" ({inches:.1f}″)" if inches else "") + "…", self.go("general", "size"), name="size.title")

    def _folder(self, menu, words, name, path: str, choose, open_it, enabled: bool = True):
        child = self.sub(menu, words, name)
        if path:
            balloons.say(self.entry(child, child.fontMetrics().elidedText(path, Qt.TextElideMode.ElideMiddle, 320), enabled=False, name=name + ".path"), path)
        if open_it is not None:
            self.entry(child, tr("menu.folder_open"), open_it, enabled=enabled, name=name + ".open")
        self.entry(child, tr("menu.folder_choose"), choose, enabled=enabled, name=name + ".choose")
        child.setEnabled(enabled)

    def _pick_folder(self, title: str, current: str, take):
        chosen = QFileDialog.getExistingDirectory(self.owner, title, current)
        if chosen:
            take(Path(chosen))
            _changed()

    def _shots_folder(self, menu, h):
        self._kind_folder(menu, tr("places.shots"), "shots.folder", save_places.SHOTS, "places.choose_shots")

    def _videos_folder(self, menu, h):
        self._kind_folder(menu, tr("settings.grp.videos"), "videos.folder", save_places.VIDEOS, "places.choose_videos")

    def _kind_folder(self, menu, words, name, kind, title_key):
        now = str(save_places.folder(kind))
        self._folder(menu, words, name, now, lambda: self._pick_folder(tr(title_key), now, lambda p: save_places.choose(kind, p)), lambda: save_places.open_folder(kind))

    def _pc_folder(self, menu, h):
        if h.pc_folder_get is None:
            return
        now = h.pc_folder_get()
        self._folder(menu, tr("settings.drop_title"), "pc.folder", now, lambda: self._pick_folder(tr("settings.drop_title"), now, lambda p: h.pc_folder_set(str(p))),
                     lambda: save_places.open_path(Path(h.pc_folder_get())))

    def _phone_folder(self, menu, h):
        if h.phone_folder_get is None:
            return
        tab = self.tab
        serial, title = (tab.device.serial, tab.device.title) if tab is not None else ("", "")

        def choose():
            if h.phone_folder_choose(serial, title, self.owner):
                _changed()

        self._folder(menu, tr("settings.phone_drop"), "phone.folder", h.phone_folder_get(serial) if serial else "", choose, None, enabled=bool(serial))

    def _language(self, menu, h):
        if h.language is not None:
            self.choices(self.sub(menu, tr("menu.language"), "language"), h.language.languages(), h.language.current(), h.language.choose)

    def _theme(self, menu, h):
        if h.theme_get is not None:
            self.choices(self.sub(menu, tr("menu.theme"), "theme"), [(m, tr(k)) for m, k in h.theme_choices], h.theme_get(), h.theme_set)

    def _text_size(self, menu, h):
        if h.text_size_get is None:
            return
        sizes = list(h.text_size_choices)

        def step(by: int):
            at = sizes.index(h.text_size_get()) + by
            if 0 <= at < len(sizes):
                h.text_size_set(sizes[at])
                _changed()

        self.row(menu, StepRow(tr("settings.text_size"), lambda: step(-1), lambda: step(1), value=lambda: f"{h.text_size_get()} %",
                               can=lambda: (h.text_size_get() != sizes[0], h.text_size_get() != sizes[-1]), tips=(tr("zoom.out"), tr("zoom.in"))), "text.size")

    def _default_quality(self, menu, h):
        if h.quality_get is not None:
            self.choices(self.sub(menu, tr("settings.default_quality"), "default.quality"), [(v, tr(k)) for v, k in h.quality_choices], h.quality_get(), h.quality_set)

    def _agents(self, menu, h):
        if self.settings is not None and h.agents_list is not None:
            self.entry(menu, tr("settings.cat.agents") + "…", self.go("agents"), name="settings.agents")

    def _updates(self, menu, h):
        if h.update_check is None and h.update_auto_get is None:
            return
        child = self.sub(menu, tr("settings.cat.updates"), "updates")
        if h.update_auto_get is not None:
            self.entry(child, tr("update.auto"), lambda on: h.update_auto_set(on), checked=h.update_auto_get(), name="update.auto")
        if h.update_schedule_get is not None:
            self._schedule(child, h)
        if h.update_last is not None:
            when, status, version = h.update_last()
            key = {"current": "settings.last_current", "update": "settings.last_found", "failed": "settings.last_failed"}.get(status)
            stamp = QLocale().toString(QDateTime.fromSecsSinceEpoch(int(when)), QLocale.FormatType.ShortFormat) if key else ""
            self.entry(child, tr(key, time=stamp, version=version) if key else tr("settings.last_never"), enabled=False, name="update.last")
        if h.update_check is not None:
            self.entry(child, tr("update.check"), h.update_check, name="update.check")

    def _schedule(self, menu, h):
        on = bool(h.update_auto_get())
        frequency, weekday, _time = h.update_schedule_get()
        locale = QLocale((h.language.current() if h.language is not None else "en").replace("-", "_"))

        def put(index: int, value):
            now = list(h.update_schedule_get())
            now[index] = value
            h.update_schedule_set(*now)
            _changed()

        often = self.sub(menu, tr("settings.frequency"), "update.frequency")
        self.choices(often, [("daily", tr("settings.daily")), ("weekly", tr("settings.weekly"))], frequency, lambda v: put(0, v))
        often.setEnabled(on)
        if frequency == "weekly":
            days = self.sub(menu, tr("settings.day"), "update.day")
            self.choices(days, [(d, locale.dayName(d + 1)) for d in range(7)], weekday, lambda v: put(1, v))
            days.setEnabled(on)

        def step(by: int):                                     # half hours, round the clock
            hour, minute = (int(x) for x in h.update_schedule_get()[2].split(":"))
            total = ((hour * 60 + minute) // 30 + by) % 48 * 30
            put(2, f"{total // 60:02d}:{total % 60:02d}")

        self.row(menu, StepRow(tr("settings.time"), lambda: step(-1), lambda: step(1), value=lambda: h.update_schedule_get()[2], can=lambda: (on, on)), "update.time")

    def _reset(self, menu, h):
        if h.reset is not None and _ask_reset is not None:
            self.entry(menu, tr("settings.reset_title") + "…", lambda: _ask_reset(self.owner), name="settings.reset")

    def _about(self, menu, h):
        if self.settings is None:
            return
        child = self.sub(menu, tr("settings.cat.about"), "about")
        self.entry(child, tr("menu.about_app"), self.go("about"), name="about.app")
        self.entry(child, tr("settings.about_notes"), self.go("about", "notes"), name="about.notes")
        if h.legal is not None:
            self.entry(child, tr("menu.privacy"), lambda: h.legal.show_privacy(self.owner), name="about.privacy")
            self.entry(child, tr("menu.licences"), lambda: h.legal.open_licences(), enabled=bool(h.legal.has_licences()), name="about.licences")
        self.entry(child, tr("settings.about_oss"), lambda: QDesktopServices.openUrl(QUrl(SOURCE_URL)), name="about.source")
        self.entry(child, tr("menu.support"), lambda: QDesktopServices.openUrl(QUrl(f"mailto:{CONTACT_EMAIL}")), name="about.support")
