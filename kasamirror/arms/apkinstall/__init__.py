# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""APK arm: an APK dropped on a phone's picture is installed on that phone, after the person says yes (APK-KURULUM-01). Its control centre is ApkInstallArm; the files are its suckers:

  apk_info   what the file says about itself (package, version, name), read with the standard library only
  installer  the phone's installed version, `adb install -r`, opening the app (the program's own adb helpers)
  dialog     the question, the progress and the result, with "open the app" when it worked

A dropped file is told apart from an ordinary file copy by what it is: ONE file ending in .apk whose manifest can be read. The window then offers to install it, to copy it as the plain file it
is (the existing file transfer, unchanged) or to do nothing. Several files, or a mixed drop, stay an ordinary copy. Nothing is installed without the answer, never on a phone that is not the one
that was dropped on, and an app is never removed or downgraded to make room."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Signal

from ...ports import tr
from . import installer
from .apk_info import ApkInfo, read_apk
from .dialog import ApkDialog


class ApkInstallArm(QObject):
    _finished = Signal(str, bool, str)         # (phone serial, done, the code Android gave)
    _opened = Signal(str, bool)

    def __init__(self):
        super().__init__()
        self._dialogs: dict[str, ApkDialog] = {}
        self._finished.connect(self._on_finished)
        self._opened.connect(self._on_opened)

    @staticmethod
    def is_apk_drop(source: str, paths: list) -> bool:
        """True for what this arm takes: files from this computer, exactly one, ending in .apk."""
        return source == "pc" and len(paths) == 1 and str(paths[0]).lower().endswith(".apk")

    def offer(self, serial: str, phone_name: str, path: str, copy_as_file) -> bool:
        """Show the question for this APK on this phone. False when the file is not an APK that can be read (the caller then copies it as the file it is) or one window for this phone is open."""
        if serial in self._dialogs:
            return True                                               # (a second drop on the same phone while its window is open: nothing new starts)
        info = read_apk(path)
        if info is None:
            return False
        dialog = ApkDialog(phone_name, info, installer.installed_version(serial, info.package))
        self._dialogs[serial] = dialog
        dialog.install_clicked.connect(lambda: self._install(serial))
        dialog.copy_clicked.connect(lambda: (dialog.reject(), copy_as_file()))
        dialog.open_clicked.connect(lambda: self._open(serial))
        dialog.finished.connect(lambda _r, s=serial: self._forget(s))
        dialog.show()
        return True

    def _forget(self, serial: str) -> None:
        dialog = self._dialogs.pop(serial, None)
        if dialog is not None:
            dialog.deleteLater()

    def retranslate(self) -> None:
        for dialog in self._dialogs.values():
            dialog.retranslate()

    # ---- the installation (a worker thread: adb waits)

    def _install(self, serial: str) -> None:
        dialog = self._dialogs.get(serial)
        if dialog is None:
            return
        dialog.working()
        path = dialog._info.path
        threading.Thread(target=lambda: self._finished.emit(serial, *installer.install(serial, path)), name="apk-install", daemon=True).start()

    def _on_finished(self, serial: str, ok: bool, code: str) -> None:
        dialog = self._dialogs.get(serial)
        if dialog is None:
            return
        if ok:
            dialog.show_result(True, tr("apk.ok", app=dialog._info.label or dialog._info.package))
        else:
            reason = tr(installer.REASONS.get(code, "apk.err.none" if code in ("NO_ANSWER", "TIMEOUT") else "apk.err.other"), why=code or "?")
            dialog.show_result(False, tr("apk.failed") + "\n" + reason)

    def _open(self, serial: str) -> None:
        dialog = self._dialogs.get(serial)
        if dialog is None:
            return
        package = dialog._info.package
        dialog.open.setEnabled(False)
        threading.Thread(target=lambda: self._opened.emit(serial, installer.open_app(serial, package)), name="apk-open", daemon=True).start()

    def _on_opened(self, serial: str, ok: bool) -> None:
        dialog = self._dialogs.get(serial)
        if dialog is not None:
            dialog.opened(ok)
            dialog.open.setEnabled(not ok)


__all__ = ["ApkInstallArm", "ApkInfo", "read_apk"]
