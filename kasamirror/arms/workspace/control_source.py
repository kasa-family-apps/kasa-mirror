# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What KASA Control Center asks of the workspace (KONTROL-MERKEZI-01): the mirrored phones with their live numbers, and the very same actions a phone's toolbar button and menu entry
run (the QAction of that phone: there is no second way to do anything). The Control Center is another arm; it reaches this only through ports.ControlSource."""
from __future__ import annotations

from ...host import save_places
from ...ports import ControlPhone, ControlSource, wifi_serial
from . import group_capture


class WorkspaceControl(ControlSource):
    def __init__(self, window, open_files, open_settings, refresh_devices):
        super().__init__()
        self._w = window
        self._open_files, self._open_settings, self._refresh = open_files, open_settings, refresh_devices
        window.open_changed.connect(lambda _serials: self.changed.emit())
        window.phones_changed.connect(self.changed)

    def watch(self, tab) -> None:
        """A phone was added: what its status line says is the result the Control Center shows."""
        serial = tab.device.serial
        tab.flashed.connect(lambda text, s=serial: self.message.emit(s, text))
        tab.state_changed.connect(lambda _state: self.changed.emit())

    def phones(self) -> list[ControlPhone]:
        out = []
        for tab in self._w.open_tabs():
            try:
                w, h = tab.link.native_size
            except Exception:                                           # (a link that does not know its size yet)
                w = h = 0
            out.append(ControlPhone(tab.device.serial, tab.device.title, wifi_serial(tab.device.serial), int(w or 0), int(h or 0), tab.fps, tab.lag_ms, tab.is_lost))
        return out

    def _act(self, serial: str, action_id: str):
        tab = self._w.tab_for(serial)
        return tab.action_map().get(action_id) if tab is not None else None

    def action(self, serial: str, action_id: str) -> tuple[bool, bool]:
        act = self._act(serial, action_id)
        if act is None:
            return False, False
        return act.isEnabled(), act.isCheckable() and act.isChecked()

    def run(self, serial: str, action_id: str) -> None:
        act = self._act(serial, action_id)
        if act is not None and act.isEnabled():
            act.trigger()

    def group_shot(self) -> None:
        group_capture.shot()

    def group_record(self) -> None:
        group_capture.record()

    def group_recording(self) -> bool:
        return group_capture.recording()

    def folder(self, kind: str) -> str:
        return str(save_places.folder(kind))

    def open_folder(self, kind: str) -> None:
        save_places.open_folder(kind)

    def saved_file(self) -> "tuple | None":
        return save_places.newest()

    def reveal_file(self, path) -> None:
        save_places.reveal_file(path)

    def stop(self, serial: str) -> None:
        self._w._close_phone_view(serial)

    def refresh_devices(self) -> None:
        self._refresh()

    def open_settings(self, category: str = "", part: str = "") -> None:
        self._open_settings(category, part)

    def open_files(self, serial: str = "") -> None:
        self._open_files("open", "")
