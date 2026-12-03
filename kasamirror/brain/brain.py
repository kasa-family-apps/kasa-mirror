# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The brain: general management and coordination, nothing else.

It creates the arms, connects them through their public control centres and the ports, and decides the
order in which a phone is set up. All the real work (finding phones, talking to them, showing them, sending
input, screenshots, windows) is done by the arms.
"""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .. import APP_NAME
from ..arms.audio import AudioArm
from ..arms.capture import CaptureArm
from ..arms.controls import ControlsArm
from ..arms.devices import DevicesArm, installer_step
from ..arms.icons import IconsArm
from ..arms.language import LanguageArm
from ..arms.legal import LegalArm
from ..arms.link import LinkArm
from ..arms.recorder import RecorderArm
from ..arms.settings import SettingsArm
from ..arms.transfer import TransferArm
from ..arms.updates import UpdatesArm
from ..arms.viewer import ViewerArm
from ..arms.wireless import WirelessArm
from ..arms.workspace import WorkspaceArm
from ..host import save_places, windows
from ..ports import Device, SettingsHooks, texts, tr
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
        self.devices = DevicesArm()
        self.link = LinkArm()
        self.viewer = ViewerArm()
        self.capture = CaptureArm()
        self.audio = AudioArm()
        self.recorder = RecorderArm()
        self.controls = ControlsArm()
        self.legal = LegalArm(self.language)
        self.workspace = WorkspaceArm(self.language, self.legal)
        self.transfer = TransferArm()
        self.wireless = WirelessArm()
        self.updates = UpdatesArm(lambda: self.workspace.window)
        self.awake = self.controls.awake_keeper()
        self.settings = SettingsArm(self._settings_hooks(), lambda: self.workspace.window)
        self.workspace.settings_requested.connect(self.settings.open)
        self.updates.checked.connect(self.settings.refresh)
        self.devices.devices_changed.connect(self.awake.set_devices)
        self.awake.message.connect(lambda text, _ms: self.workspace.show_problem(text))
        self.audio.changed.connect(lambda _serial: self.settings.refresh())                  # (the toolbar's speaker button and Settings stay in step)
        self.transfer.folder_changes().connect(lambda _key: self.settings.refresh())
        self._phones: dict[str, tuple] = {}       # serial -> (link, features): kept alive while the phone is open
        self._media: dict[str, tuple] = {}        # serial -> (audio, recorder) of that phone

        self.devices.devices_changed.connect(self.workspace.set_devices)
        self.devices.devices_changed.connect(self.controls.set_devices)
        self.devices.devices_changed.connect(self.wireless.set_devices)      # (names of phones paired here, for the network list)
        self.devices.devices_changed.connect(self.transfer.set_devices)
        self.devices.devices_changed.connect(lambda _devices: self.settings.refresh())      # (after the workspace has the new list)
        self.workspace.files_requested.connect(self.transfer.handle)
        self.workspace.files_dropped.connect(self.transfer.drop_on_phone)
        self.devices.problem.connect(self.workspace.show_problem)
        self.wireless.adb_needed.connect(lambda: self.devices.ensure_adb(self.workspace.window))      # the user wanted a wireless connection and there is no usable adb
        self.workspace.open_requested.connect(self.open_phone)
        self.workspace.phone_closed.connect(self.close_phone)
        self.workspace.refresh_requested.connect(self.devices.refresh)
        self.workspace.set_close_question(self.transfer.close_window)         # the main window closes only when a copy under way may be stopped
        self.workspace.main_closed.connect(self._quit_with_main_window)

    def _quit_with_main_window(self):
        """The main window is the program: with it every other window of ours (Settings, files, dialogs, notices) closes and the program ends."""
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
        ws.reset_sizes()
        self.viewer.set_default_level("auto")
        save_places.reset(save_places.SHOTS)
        save_places.reset(save_places.VIDEOS)
        self.transfer.reset_folders()
        self.audio.forget_all()
        for serial, _name in ws.connected_phones()[0]:
            ws.set_open_phone_option(serial, "audio.toggle", True)         # an open phone's toolbar button follows at once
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
            theme_choices=ws.theme_choices(), theme_get=ws.theme_mode, theme_set=ws.set_theme,
            text_size_choices=ws.text_size_choices(), text_size_get=ws.text_size, text_size_set=ws.set_text_size,
            aspect_lock_get=ws.aspect_lock, aspect_lock_set=ws.set_aspect_lock,
            scroll_hint_get=ws.scroll_hint, scroll_hint_set=ws.set_scroll_hint,
            screen_sizes=ws.screen_sizes, monitor_diag_set=ws.set_monitor_diag, phone_diag_set=ws.set_phone_diag,
            quality_choices=viewer.level_choices(), quality_get=viewer.default_level, quality_set=viewer.set_default_level,
            pc_folder_get=transfer.pc_folder, pc_folder_set=transfer.set_pc_folder,
            update_auto_get=updates.auto_enabled if own else None, update_auto_set=updates.set_auto if own else None, update_check=updates.check_now,
            phones=ws.connected_phones, audio_get=audio.wanted, audio_set=audio_set,
            phone_folder_get=transfer.phone_folder, phone_folder_choose=transfer.choose_phone_folder,
            awake_get=lambda: self.awake.wanted(), awake_set=lambda on: self.awake.set_enabled(on),
            wireless_panel=self.wireless.panel, device_cards=ws.device_cards,
            update_schedule_get=updates.schedule if own else None, update_schedule_set=updates.set_schedule if own else None, update_last=updates.last_result if own else None,
            reset=self._reset_preferences)

    def run(self) -> int:
        if self._guard is not None and self._guard.hand_over_to_running_instance():
            return 0
        self.workspace.apply_look(self.app)
        self.viewer.anchor_window(self.workspace.window)      # before the window is first shown: no white flash when the first picture comes
        self.workspace.show()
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
        for feature in (capture, audio, recorder):
            feature.message.connect(tab.flash)
        recorder.indicator.connect(tab.set_indicator)
        recorder.saved.connect(lambda path, c=capture: c.announce_file(tr("rec.notice"), tr("capture.short_saved"), path))     # the screenshot's own clickable notice, for the saved video (single and multi view)
        self._phones[device.serial] = (link, controls, capture)
        self._media[device.serial] = (audio, recorder)
        self.devices.set_busy(self._phones)                # a phone open on Wi-Fi stays on Wi-Fi in the list even when its cable is plugged in
        link.start()

    def close_phone(self, serial: str):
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
        self.transfer.shutdown()
        self.settings.shutdown()
        self.wireless.stop()
        self.awake.shutdown()                              # while the phones are still reachable: each gets its own screen timeout back
        self.devices.stop()
        for serial in list(self._phones):
            self.close_phone(serial)
        self.workspace.dispose_pictures()                  # with Qt and the graphics driver still alive
        self.workspace.release_watchers()                  # last: Qt must not call back into Python while the process ends


def run_adb_setup(argv: list[str]) -> int:
    """Setup's ADB step (`KASA Mirror.exe --adb-setup ...`): no window, no tabs, no device scan; only the devices arm's own step, with English texts for its messages."""
    from ..arms.language import catalog
    texts.install(lambda key, **values: catalog.load("en").get(key, key).format(**values))
    return installer_step(argv)
