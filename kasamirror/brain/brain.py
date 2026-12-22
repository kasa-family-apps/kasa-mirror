# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The brain: general management and coordination, nothing else.

It creates the arms, connects them through their public control centres and the ports, and decides the
order in which a phone is set up. All the real work (finding phones, talking to them, showing them, sending
input, screenshots, windows) is done by the arms.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

from .. import APP_NAME
from ..arms.agent import AgentArm, describe as describe_agent_commands
from ..arms.integrations import IntegrationsArm, help_text as agent_help_text
from ..arms.audio import AudioArm
from ..arms.balloons import BalloonsArm
from ..arms.capture import CaptureArm
from ..arms.controlcenter import ControlCenterArm
from ..arms.controls import ControlsArm
from ..arms.devices import DevicesArm, installer_step
from ..arms.icons import IconsArm
from ..arms.language import LanguageArm
from ..arms.legal import LegalArm
from ..arms.magnetfx import MagnetFxArm
from ..arms.link import LinkArm
from ..arms.recorder import RecorderArm
from ..arms.settings import SettingsArm
from ..arms.apkinstall import ApkInstallArm
from ..arms.transfer import TransferArm
from ..arms.updates import UpdatesArm
from ..arms.viewer import ViewerArm
from ..arms.wireless import WirelessArm
from ..arms.workspace import WorkspaceArm
from ..host import command_path as host_command_path, package, save_places, windows
from ..ports import AgentHost, Device, SettingsHooks, texts, tr
from .instance_guard import InstanceGuard


class Brain:
    def __init__(self, argv: list[str], single_instance: bool = True, language_settings=None):
        """`language_settings` (a QSettings) lets tests keep the language choice out of the user's real settings file."""
        windows.set_app_user_model_id("KASA.Mirror")
        self.app = QApplication(argv)
        self.app.setApplicationName(APP_NAME)
        self.icons = IconsArm()                      # every icon of the program comes from here (ports.icons): before any arm that draws
        WorkspaceArm.prepare_app(self.app)           # text size of Windows, before any window is built
        ViewerArm.prepare()                          # how windows present a graphics-card picture, before any window is built
        self._guard = InstanceGuard() if single_instance else None

        self.language = LanguageArm(language_settings)               # first: every other arm asks it for its texts
        self.balloons = BalloonsArm(self.app)                 # the one place that shows balloons, for every window
        self.devices = DevicesArm()
        self.link = LinkArm()
        self.viewer = ViewerArm()
        self.capture = CaptureArm()
        self.audio = AudioArm()
        self.recorder = RecorderArm()
        self.group_shot = self.capture.group()
        self.group_recorder = self.recorder.group()
        self._pictures: dict = {}                            # serial -> (link, canvas) of each open phone, for the captures of all phones
        self.controls = ControlsArm()
        self.legal = LegalArm(self.language)
        self.workspace = WorkspaceArm(self.language, self.legal)
        self.workspace.set_group_capture(shot=self._shot_all, record=self._record_all, recording=lambda: self.group_recorder.recording, count=lambda: len(self._pictures))
        self.group_shot.message.connect(self.workspace.say_group)
        self.group_recorder.message.connect(self.workspace.say_group)
        self.group_recorder.changed.connect(self.workspace.group_changed)
        self.magnetfx = MagnetFxArm()                 # the effects of magnetic windows: the workspace tells it which windows are near (ports.magnet_fx)
        self.transfer = TransferArm()
        self.apkinstall = ApkInstallArm()
        self.wireless = WirelessArm()
        self.updates = UpdatesArm(lambda: self.workspace.window)
        self.awake = self.controls.awake_keeper(self.link.light_session)
        self.agent = AgentArm(self._agent_host())
        self.integrations = IntegrationsArm()
        hooks = self._announcing(self._settings_hooks())
        self.settings = SettingsArm(hooks, lambda: self.workspace.window)
        self.workspace.set_menu_hooks(hooks, self.settings.refresh, self.settings.ask_reset)
        self.controlcenter = ControlCenterArm(self.workspace.control, hooks)     # the console of the empty multi view: reaches the phones and the settings only through ports (KONTROL-MERKEZI-01)
        self.workspace.set_control_center(self.controlcenter.create)
        self.workspace.settings_requested.connect(self.settings.open)
        self.updates.checked.connect(self.settings.refresh)
        self._announce = QTimer(self.app)                     # one setting changed, from anywhere: everything that shows it reads again
        self._announce.setSingleShot(True)
        self._announce.setInterval(0)
        self._announce.timeout.connect(self._show_current_values)
        self.workspace.preferences_changed.connect(self._announce.start)       # (a switch of the whole program, or another phone came to the front)
        self.devices.devices_changed.connect(self.awake.set_devices)
        self.awake.message.connect(lambda text, _ms: self.workspace.show_problem(text))
        self.audio.changed.connect(lambda serial: self._phone_setting_changed("sound_phone", serial))      # (the toolbar's speaker button, the menu and Settings stay in step)
        self.viewer.phone_choice_changes().connect(lambda serial: self._phone_setting_changed("quality_phone", serial))
        self.transfer.folder_changes().connect(lambda key: self._phone_setting_changed("folder_phone", key))
        self._phones: dict[str, tuple] = {}       # serial -> (link, features): kept alive while the phone is open
        self._media: dict[str, tuple] = {}        # serial -> (audio, recorder) of that phone

        self.devices.devices_changed.connect(self.workspace.set_devices)
        self.devices.devices_changed.connect(self.controls.set_devices)
        self.devices.devices_changed.connect(self.wireless.set_devices)      # (names of phones paired here, for the network list)
        self.devices.devices_changed.connect(self.transfer.set_devices)
        self.devices.devices_changed.connect(lambda _devices: self.settings.refresh())      # (after the workspace has the new list)
        self.workspace.files_requested.connect(self.transfer.handle)
        self.workspace.files_dropped.connect(self._dropped_on_phone)
        texts.changed.connect(self.apkinstall.retranslate)
        self.devices.problem.connect(self.workspace.show_problem)
        self.wireless.adb_needed.connect(lambda: self.devices.ensure_adb(self.workspace.window))      # the user wanted a wireless connection and there is no usable adb
        self.workspace.open_requested.connect(self.open_phone)
        self.workspace.phone_closed.connect(self.close_phone)
        self.workspace.refresh_requested.connect(self.devices.refresh)
        self.workspace.set_close_question(self.transfer.close_window)         # the main window closes only when a copy under way may be stopped
        self.workspace.main_closed.connect(self._quit_with_main_window)

    SETTERS = ("theme_set", "text_size_set", "aspect_lock_set", "scroll_hint_set", "monitor_diag_set", "phone_diag_set", "quality_set", "phone_quality_set", "pc_folder_set", "update_auto_set",
               "update_schedule_set", "awake_set", "audio_set", "fx_set", "multi_layout_set", "multi_columns_set", "control_auto_set", "reset")

    def _announcing(self, hooks: SettingsHooks) -> SettingsHooks:
        """The one set of hooks the menus and the Settings window share: every setter says afterwards that a value changed, whoever called it."""
        def told(setter):
            def run(*args):
                out = setter(*args)
                self._announce.start()
                return out
            return run

        return replace(hooks, **{name: told(getattr(hooks, name)) for name in self.SETTERS if getattr(hooks, name) is not None})

    def _show_current_values(self):
        self.workspace.sync_switches()
        self.settings.refresh()
        self.controlcenter.refresh()

    def _phone_setting_changed(self, row: str, serial: str):
        """A setting of one phone was changed: the Settings row of that setting shows that phone. ("pc" is the computer's own folder.)"""
        if serial != "pc":
            self.settings.show_phone(row, serial)
        self._announce.start()

    def _agent_host(self) -> AgentHost:
        """What the agent arm may ask for: the phones seen and open (their links and the widgets that show them), their names, the main window, and starting or stopping a mirror."""
        ws = self.workspace

        def surface(serial: str):
            tab = ws.tab(serial)
            return getattr(tab, "canvas", None) if tab is not None else None

        def serial_of(widget):
            w = widget
            while w is not None:
                for serial in self._phones:
                    if w is surface(serial):
                        return serial
                w = w.parentWidget()
            return None

        def title_of(serial: str) -> str:
            tab = ws.tab(serial)
            return tab.device.title if tab is not None else serial

        def capture_area(serial: str, area, copy: bool):
            self._phones[serial][2].take_area(area, copy)

        def capture_last(serial: str):
            c = self._phones[serial][2]
            return c.finished_count, c.last_path

        return AgentHost(phones=lambda: {s: p[0] for s, p in self._phones.items()}, phone_surface=surface, serial_of=serial_of, title_of=title_of, main_window=lambda: ws.window,
                         capture_area=capture_area, capture_last=capture_last, devices=ws.known_devices, open_device=ws.open_device, close_device=ws.close_view)

    def _quit_with_main_window(self):
        """The main window is the program: with it every other window of ours (Settings, files, dialogs, notices) closes and the program ends."""
        self.agent.shutdown()
        self.settings.shutdown()
        QTimer.singleShot(0, self.app.quit)

    def _reset_preferences(self):
        """Settings > Genel > Varsayılana döndür (the user confirmed): language, theme, the window options, typed-in sizes, the default resolution, the save and drop folders, the
        phone sound, keep-awake and the update choices go back to their defaults, each through the setter of the arm that keeps it. NOT touched: files (the folders only stop
        being 'chosen'), wireless pairings and the names of paired phones, connection permissions, the notes that restore phone settings, window positions, per-phone views."""
        ws = self.workspace
        self.language.use_system()
        ws.reset_theme()
        ws.reset_text_size()
        ws.set_aspect_lock(True)
        ws.set_scroll_hint(True)
        ws.reset_multi_layout()
        ws.reset_snap()
        ws.reset_sizes()
        self.viewer.set_default_level("auto")
        save_places.reset(save_places.SHOTS)
        save_places.reset(save_places.VIDEOS)
        self.transfer.reset_folders()
        self.audio.forget_all()
        for serial, _name in ws.connected_phones()[0]:
            ws.set_open_phone_option(serial, "audio.toggle", True)         # an open phone's toolbar button follows at once
        self.magnetfx.reset()
        self.awake.set_enabled(False)
        self.updates.set_auto(True)
        self.updates.set_schedule("daily", 0, "12:00")
        self.settings.refresh()

    def _settings_hooks(self) -> SettingsHooks:
        """What the Settings window reads and sets: each value stays with the arm that keeps it (the window owns none of them)."""
        ws, viewer, transfer, updates = self.workspace, self.viewer, self.transfer, self.updates
        own = not updates.by_store()                   # a Store copy has no update switch, schedule or last result of its own to show

        audio = self.audio

        def audio_set(serial: str, on: bool):
            audio.remember(serial, on)
            ws.set_open_phone_option(serial, "audio.toggle", on)      # an open phone's toolbar button follows at once

        return SettingsHooks(
            language=self.language, legal=self.legal,
            agents_list=lambda: self.integrations.list(),
            agents_set=lambda agent_id, on: self.integrations.connect(agent_id) if on else self.integrations.disconnect(agent_id),
            theme_choices=ws.theme_choices(), theme_get=ws.theme_mode, theme_set=ws.set_theme,
            text_size_choices=ws.text_size_choices(), text_size_get=ws.text_size, text_size_set=ws.set_text_size,
            aspect_lock_get=ws.aspect_lock, aspect_lock_set=ws.set_aspect_lock,
            scroll_hint_get=ws.scroll_hint, scroll_hint_set=ws.set_scroll_hint,
            multi_layout_choices=ws.multi_layout_choices(), multi_layout_get=ws.multi_layout, multi_layout_set=ws.set_multi_layout,
            multi_columns_choices=ws.multi_columns_choices(), multi_columns_get=ws.multi_columns, multi_columns_set=ws.set_multi_columns,
            control_auto_get=ws.control_auto, control_auto_set=ws.set_control_auto,
            bare_get=ws.bare_window, bare_set=ws.set_bare_window,
            snap_get=ws.snap_get, snap_set=ws.snap_set,
            screen_sizes=ws.screen_sizes, monitor_diag_set=ws.set_monitor_diag, phone_diag_set=ws.set_phone_diag,
            quality_choices=viewer.level_choices(), quality_get=viewer.default_level, quality_set=viewer.set_default_level,
            phone_quality_get=viewer.phone_choice, phone_quality_set=viewer.set_phone_choice,
            pc_folder_get=transfer.pc_folder, pc_folder_set=transfer.set_pc_folder,
            update_auto_get=updates.auto_enabled if own else None, update_auto_set=updates.set_auto if own else None, update_check=updates.check_now,
            phones=ws.connected_phones, audio_get=audio.wanted, audio_set=audio_set,
            phone_folder_get=transfer.phone_folder, phone_folder_choose=transfer.choose_phone_folder,
            awake_get=lambda: self.awake.wanted(), awake_set=lambda on: self.awake.set_enabled(on),
            fx_get=self.magnetfx.get, fx_set=self.magnetfx.set, fx_choices=self.magnetfx.choices, fx_range=self.magnetfx.range,
            wireless_panel=self.wireless.panel, device_cards=ws.device_cards,
            update_schedule_get=updates.schedule if own else None, update_schedule_set=updates.set_schedule if own else None, update_last=updates.last_result if own else None,
            reset=self._reset_preferences)

    def _dropped_on_phone(self, serial: str, source: str, paths: list):
        """Files dropped on a phone's picture: one APK from this computer is offered for installation (the window also offers the plain copy); everything else is copied as before."""
        if ApkInstallArm.is_apk_drop(source, paths):
            name = next((d.title for d in self.workspace.known_devices() if d.serial == serial), serial)
            if self.apkinstall.offer(serial, name, paths[0], lambda: self.transfer.drop_on_phone(serial, source, paths)):
                return
        self.transfer.drop_on_phone(serial, source, paths)

    def run(self) -> int:
        if self._guard is not None and self._guard.hand_over_to_running_instance(raise_it="--agent-start" not in sys.argv):
            return 0
        self.workspace.apply_look(self.app)
        self.viewer.anchor_window(self.workspace.window)      # before the window is first shown: no white flash when the first picture comes
        if "--agent-start" in sys.argv:                       # an agent started the program: the person keeps the keyboard
            self.workspace.window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.workspace.show()
        self.agent.start()
        self.integrations.write_help()
        if self._guard is not None:
            self._guard.listen(self.workspace.bring_to_front)
        self.devices.ensure_adb(self.workspace.window)
        self.updates.start()
        self.devices.start()
        self.wireless.start()
        code = self.app.exec()
        self.shutdown()
        return code

    def open_phone(self, device: Device):
        """Set up one phone: a link, its picture, its features, a tab. The order matters only here."""
        if self.workspace.has_phone(device.serial):
            self.workspace.focus_phone(device.serial)
            return
        link = self.link.open(device)
        canvas = self.viewer.create_canvas(link)
        controls = self.controls.attach(link)
        capture = self.capture.attach(link, device.title, canvas, lambda: canvas.view_rotation)
        front: list = []                                   # filled with the tab below: only the phone whose tab is in front is heard
        audio = self.audio.attach(link, lambda: bool(front) and front[0].in_front())
        recorder = self.recorder.attach(link, device.title, canvas)
        actions = controls.actions() + capture.actions() + self.viewer.actions(canvas, link) + audio.actions() + recorder.actions()
        tab = self.workspace.add_phone(device, link, canvas, actions)
        front.append(tab)
        for feature in (controls, capture, audio, recorder):
            feature.message.connect(tab.flash)
        recorder.indicator.connect(tab.set_indicator)
        recorder.saved.connect(lambda path, c=capture: c.announce_file(tr("rec.notice"), tr("capture.short_saved"), path))     # the screenshot's own clickable notice, for the saved video (single and multi view)
        self._phones[device.serial] = (link, controls, capture)
        self._pictures[device.serial] = (link, canvas)
        self._media[device.serial] = (audio, recorder)
        self.devices.set_busy(self._phones)                # a phone open on Wi-Fi stays on Wi-Fi in the list even when its cable is plugged in
        link.start()

    # ---- the screenshot and the video of all phones -------------------------------------------------------------

    def _shot_all(self):
        self.group_shot.take([(serial, getattr(link, "screenshot", None), lambda c=canvas: c.view_rotation) for serial, (link, canvas) in self._pictures.items() if link.is_running])

    def _record_all(self):
        if self.group_recorder.recording:
            self.group_recorder.stop()
        else:
            self.group_recorder.start([lambda h, c=canvas: self._picture_or_none(c, h) for link, canvas in self._pictures.values() if link.is_running])

    @staticmethod
    def _picture_or_none(canvas, height: int):
        try:
            return canvas.group_picture(height)
        except RuntimeError:                                  # (that phone's view was closed meanwhile: its place stays dark)
            return None

    def close_phone(self, serial: str):
        self._pictures.pop(serial, None)
        if not self._pictures:
            self.group_recorder.stop()                        # the last phone left: the video of all phones is completed
        media = self._media.pop(serial, None)
        if media is not None:
            media[1].close()                              # a recording in progress is completed first
            media[0].close()
        phone = self._phones.pop(serial, None)
        if phone is not None:
            phone[1].close()                              # what the controls changed on the phone (rotation settings) is given back while the phone is still reachable
            phone[0].stop()
        self.devices.set_busy(self._phones)

    def shutdown(self):
        self.agent.shutdown()
        self.group_recorder.close()                        # a video of all phones is completed first
        self.magnetfx.shutdown()
        self.balloons.shutdown()
        self.transfer.shutdown()
        self.settings.shutdown()
        self.wireless.stop()
        self.awake.shutdown()                              # the signals end (each phone's own timeout is in force at once); a phone still owed an earlier version's value gets it while it is reachable
        self.devices.stop()
        for serial in list(self._phones):
            self.close_phone(serial)
        self.workspace.dispose_pictures()                  # with Qt and the graphics driver still alive
        self.workspace.release_watchers()                  # last: Qt must not call back into Python while the process ends


def agent_help() -> str:
    return agent_help_text()


def disconnect_agents() -> None:
    """The uninstaller's step: what the program added to agent programs is taken out again."""
    IntegrationsArm().disconnect_all()


def command_path(add: bool) -> None:
    """Setup installations only: the `kasamirror` command beside the installed program."""
    if getattr(sys, "frozen", False) and not package.packaged():
        folder = Path(sys.executable).parent
        host_command_path.add(folder) if add else host_command_path.remove(folder)


def agent_commands() -> list:
    """What an agent may ask the program to do (for the MCP server, which runs without a brain and also while the program is closed)."""
    return describe_agent_commands()


def run_adb_setup(argv: list[str]) -> int:
    """Setup's ADB step (`KASA Mirror.exe --adb-setup ...`): no window, no tabs, no device scan; only the devices arm's own step, with English texts for its messages."""
    from ..arms.language import catalog
    texts.install(lambda key, **values: catalog.load("en").get(key, key).format(**values))
    return installer_step(argv)
