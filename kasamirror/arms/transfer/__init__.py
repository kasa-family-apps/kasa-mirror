# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Transfer arm: copying files between this computer and the phones, and from one phone to another (DOSYA-AKTARIMI-01). Its control centre is TransferArm; the
files are its suckers, each with one job:

  endpoints  the places: this computer and a phone (reached through adb, nothing installed on the phone, no network, no account)
  engine     one copy job on its own thread: pieces of 1 MB, temporary name, SHA-256 check, never overwrites or deletes without the user's word
  panel      one side of the window: place, folder, files, drag and drop
  window     the two sides, the copy buttons, progress, cancel, the question about a name that already exists
  format     sizes and times
"""
from __future__ import annotations

from PySide6.QtCore import QObject

from ...ports import Device


class TransferArm(QObject):
    def __init__(self):
        super().__init__()
        self._window = None
        self._devices: list[Device] = []

    def set_devices(self, devices: list[Device]):
        self._devices = list(devices)
        if self._window is not None:
            self._window.set_devices(self._devices)

    def handle(self, mode: str, serial: str):
        """The Dosyalar menu: "open" the file window, "pick" files out of the phone in front, "send" files from this computer to it."""
        if mode == "send" and serial:
            self.send_to_phone(serial)
            return
        self.show()
        if mode == "pick" and serial:
            self._window.show_phone_files(serial)

    def send_to_phone(self, serial: str):
        """The ordinary Windows file dialog (several files at once) as the plain way to put files on a phone; they go to its Downloads (or the folder the user chose)."""
        from PySide6.QtWidgets import QFileDialog
        from ...ports import tr
        paths, _ = QFileDialog.getOpenFileNames(None, tr("xfer.send"))
        if paths:
            self.drop_on_phone(serial, "pc", paths)

    def drop_on_phone(self, serial: str, source: str, paths: list):
        """Files were dropped on a phone's picture: they are copied to that phone's Downloads (or the folder the user chose for drops), with the file window showing the progress."""
        from .defaults import default_folder
        from .endpoints import PhoneEndpoint, endpoint_for
        self.show()
        self._window.start(endpoint_for(source), list(paths), PhoneEndpoint(serial), default_folder(serial))

    @staticmethod
    def pc_folder() -> str:
        """The folder this computer's side of the file window opens in (the Settings window shows and changes it)."""
        from .defaults import default_folder
        from .endpoints import PC
        return default_folder(PC)

    @staticmethod
    def set_pc_folder(folder: str) -> None:
        from .defaults import set_default_folder
        from .endpoints import PC
        set_default_folder(PC, folder)

    @staticmethod
    def reset_folders() -> None:
        """The drop folders go back to their defaults (Downloads of this computer and of each phone); nothing in them is touched."""
        from ...host import device_prefs
        from .defaults import PC, _NAME, changes
        device_prefs.put(PC, _NAME, "")
        device_prefs.forget_all(_NAME)
        changes.changed.emit(PC)

    @staticmethod
    def phone_folder(serial: str) -> str:
        """The folder files dropped on this phone go to (its Downloads unless the user chose another)."""
        from .defaults import default_folder
        return default_folder(serial)

    @staticmethod
    def choose_phone_folder(serial: str, title: str, parent=None) -> bool:
        """Ask for a folder on the connected phone and keep it as its drop folder. True when one was chosen."""
        from .defaults import default_folder, set_default_folder
        from .folder_dialog import PhoneFolderDialog
        dialog = PhoneFolderDialog(serial, title, default_folder(serial), parent)
        if not dialog.exec() or not dialog.folder():
            return False
        set_default_folder(serial, dialog.folder())
        return True

    @staticmethod
    def folder_changes():
        """A signal raised when a drop folder is chosen anywhere (the file window or Settings)."""
        from .defaults import changes
        return changes.changed

    def show(self):
        """Open the file window (one only): it is built the first time it is asked for, so nothing costs anything until then."""
        if self._window is None:
            from .window import TransferWindow
            self._window = TransferWindow()
            self._window.set_devices(self._devices)
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()

    def close_window(self) -> bool:
        """Close the file window. While files are being copied it comes to the front and asks first; False = the user keeps copying."""
        window = self._window
        if window is None:
            return True
        if window.busy():
            if window.isMinimized():
                window.showNormal()
            self.show()
        return window.close()

    def shutdown(self):
        if self._window is not None:
            self._window.close()


__all__ = ["TransferArm"]
