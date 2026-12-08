# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The right-click menu of the file window's two sides (DOSYA-MENU-01), a list in the style of Windows' own: Open, Open with, Cut, Copy, Paste, Rename, Delete, New folder, Properties.
`FileMenu` belongs to the window and only decides and asks: which entries are usable for what is picked and where, and what the user is asked before anything happens. The work is done by
the existing pieces: a paste is a copy job of the window (engine.py), a cut is that job followed by the removal of the originals it reported complete, the rest is fileops.py.

Which entries are usable:
  Open        one item: a folder is entered, a file is opened with the program Windows has for it (a phone's file from a read-only copy)
  Open with   one file: Windows' own "Open with" window
  Cut, Copy   something picked, inside a drive or storage
  Paste       something was cut or copied (here or in File Explorer), inside a drive or storage; into the folder under the pointer, else into the folder shown
  Rename      one item;  Delete  something picked (asked first);  New folder  inside a drive or storage;  Properties  something picked, or the folder shown"""
from __future__ import annotations

import os

from PySide6.QtCore import QObject, QPoint, QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QLineEdit, QMenu, QMessageBox

from ...ports import agent_acting, run_menu, tr
from . import fileops
from .endpoints import PC, PcEndpoint, TransferError, endpoint_for
from .format import human_size
from .properties import PropertiesDialog


class FileMenu(QObject):
    def __init__(self, window):
        super().__init__(window)
        self._w = window
        self.clip = fileops.Clip()
        self.ops = fileops.FileOps(self)
        self.ops.done.connect(self._done)
        self._pending_select: dict = {}

    # ---- the menu -------------------------------------------------------------------------------------------------------

    def show(self, pane, global_pos: QPoint, hit: str) -> None:
        menu = self.build(pane, hit)
        run_menu(menu, global_pos)

    def state(self, pane, hit: str) -> dict:
        """What each entry may do for this pick (one place for the rule: the menu and its tests read the same)."""
        picked = pane.selected_paths()
        inside = bool(pane.folder)                                   # not the top list of drives or storages
        dirs = {p for p in picked if pane.is_dir(p)}
        one = len(picked) == 1
        target = hit if hit and pane.is_dir(hit) and one else pane.folder
        has_clip = not self.clip.empty() or bool(fileops.windows_clip_paths(QApplication.clipboard().mimeData()))
        return {
            "open": one,
            "open_with": one and inside and not (picked[0] in dirs),
            "cut": bool(picked) and inside,
            "copy": bool(picked) and inside,
            "paste": inside and bool(target) and has_clip,
            "rename": one and inside,
            "delete": bool(picked) and inside,
            "new_folder": inside,
            "properties": inside,
            "target": target,
            "picked": picked,
        }

    def build(self, pane, hit: str) -> QMenu:
        s = self.state(pane, hit)
        menu = QMenu(self._w)
        menu.setObjectName("filemenu")
        entries = (("open", "xfer.menu.open", "", lambda: self.open_item(pane, s["picked"][0])),
                   ("open_with", "xfer.menu.open_with", "", lambda: self.open_with(pane, s["picked"][0])),
                   None,
                   ("cut", "xfer.menu.cut", "Ctrl+X", lambda: self.cut(pane, s["picked"])),
                   ("copy", "xfer.menu.copy", "Ctrl+C", lambda: self.copy(pane, s["picked"])),
                   ("paste", "xfer.menu.paste", "Ctrl+V", lambda: self.paste(pane, s["target"])),
                   None,
                   ("rename", "xfer.menu.rename", "F2", lambda: self.rename(pane, s["picked"][0])),
                   ("delete", "xfer.menu.delete", "Del", lambda: self.delete(pane, s["picked"])),
                   None,
                   ("new_folder", "xfer.menu.new_folder", "", lambda: self.new_folder(pane, s["target"])),
                   ("properties", "xfer.menu.properties", "", lambda: self.properties(pane, s["picked"])))
        self.actions = {}
        for entry in entries:
            if entry is None:
                menu.addSeparator()
                continue
            key, text, keys, run = entry
            act = menu.addAction(tr(text) + (f"\t{keys}" if keys else ""))                  # (the key is shown at the right, like Windows' own menus; the keys work on the lists)
            act.setEnabled(bool(s[key]))
            act.triggered.connect(lambda _c=False, f=run: f())
            self.actions[key] = act
        return menu

    def shortcut(self, pane, name: str) -> None:
        """A key of File Explorer on a side (F2, Delete, Ctrl+C, Ctrl+X, Ctrl+V): exactly what the right-click entry of the same name does, and only where that entry is usable."""
        if name == "escape":
            if self.clip.cut:
                self.clip = fileops.Clip()
                self._mark_cut()
            return
        s = self.state(pane, "")
        if not s.get(name):
            return
        picked = s["picked"]
        if name == "rename":
            self.rename(pane, picked[0])
        elif name == "delete":
            self.delete(pane, picked)
        elif name == "copy":
            self.copy(pane, picked)
        elif name == "cut":
            self.cut(pane, picked)
        elif name == "paste":
            self.paste(pane, pane.folder)                            # File Explorer pastes into the folder that is shown

    # ---- clipboard ------------------------------------------------------------------------------------------------------

    def _mark_cut(self) -> None:
        """What was cut is shown half transparent on its side (and nowhere once it was pasted, copied over or cancelled)."""
        for side in (self._w.left, self._w.right):
            side.set_cut(self.clip.paths if self.clip.cut and self.clip.key == side.key else ())

    def copy(self, pane, paths: list[str]) -> None:
        self.clip = fileops.Clip(pane.key, list(paths), False)
        self._mark_cut()
        if pane.key == PC and not agent_acting.now:                  # File Explorer can paste what is copied from this computer; an agent's copy stays inside the program
            from PySide6.QtCore import QMimeData, QUrl
            data = QMimeData()
            data.setUrls([QUrl.fromLocalFile(p) for p in paths])
            QApplication.clipboard().setMimeData(data)
        self._w.say(tr("xfer.menu.copied_clip", count=len(paths)))

    def cut(self, pane, paths: list[str]) -> None:
        self.clip = fileops.Clip(pane.key, list(paths), True)
        self._mark_cut()
        self._w.say(tr("xfer.menu.cut_clip", count=len(paths)))

    def paste(self, pane, folder: str) -> None:
        clip = self.clip
        if clip.empty():
            outside = fileops.windows_clip_paths(QApplication.clipboard().mimeData())
            clip = fileops.Clip(PC, outside, False)                  # copied in File Explorer: a copy of files of this computer
        if clip.empty():
            self._w.say(tr("xfer.menu.paste_nothing"))
            return
        if not folder:
            self._w.say(tr("xfer.root_pick"))
            return
        if any(fileops.is_inside(folder, p, clip.key) for p in clip.paths if clip.key == pane.key and endpoint_for(clip.key).is_dir(p)):
            self._w.say(tr("xfer.menu.paste_self"))
            return
        if clip.cut and clip.key == pane.key and all(fileops.parent_of(p, clip.key) == folder.rstrip("\\/") for p in clip.paths):
            self._w.say(tr("xfer.menu.paste_same"))                  # cut in a folder and pasted in it again: nothing to move
            return
        self._w.start(endpoint_for(clip.key), list(clip.paths), pane.endpoint, folder, pane, move=clip.cut)
        if clip.cut:
            self.clip = fileops.Clip()                               # a cut is pasted once
            self._mark_cut()

    def moved(self, source_key: str, out, asked: int) -> None:
        """A cut and paste finished: the files of the items that arrived complete and checked are removed (never anything else); the rest stays."""
        if out.cancelled or not out.complete:
            if asked:
                self._w.say_more(tr("xfer.menu.moved_kept", count=asked))
            return
        self._pending_removal = (asked, len(out.complete))
        self.ops.run("remove", fileops.remove_moved, endpoint_for(source_key), list(out.moved_files), list(out.moved_dirs))

    # ---- the entries ----------------------------------------------------------------------------------------------------

    def open_item(self, pane, path: str) -> None:
        if pane.is_dir(path):
            pane.show_folder(path)
            return
        self._open(pane, path, with_dialog=False)

    def open_with(self, pane, path: str) -> None:
        self._open(pane, path, with_dialog=True)

    def _open(self, pane, path: str, with_dialog: bool) -> None:
        name = pane.endpoint.name_of(path)
        if fileops.risky(name) and QMessageBox.question(self._w, tr("xfer.title"), tr("xfer.menu.open_risky", name=name), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                                         QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        try:
            if pane.key == PC:
                (fileops.open_with if with_dialog else fileops.open_default)(path)
                return
            size = pane.endpoint.size(path)
            if size > fileops.BIG_OPEN and QMessageBox.question(self._w, tr("xfer.title"), tr("xfer.menu.open_big", name=name, size=human_size(size)),
                                                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
        except TransferError as exc:
            self._w.say(tr("xfer.menu.open_failed", name=name, reason=tr(exc.key, **exc.values)))
            return
        folder = fileops.new_open_folder()
        self._w.say(tr("xfer.menu.opening", name=name))
        self._w.start(pane.endpoint, [path], PcEndpoint(), folder, None, after=lambda out, n=name, f=folder, d=with_dialog: self._opened(out, n, f, d))

    def _opened(self, out, name: str, folder: str, with_dialog: bool) -> None:
        """The copy of a phone's file is on this computer: it is made read-only, then opened."""
        target = os.path.join(folder, name)
        if out.cancelled or not out.done or not os.path.isfile(target):
            return
        fileops.make_read_only(target)
        try:
            (fileops.open_with if with_dialog else fileops.open_default)(target)
        except TransferError as exc:
            self._w.say(tr("xfer.menu.open_failed", name=name, reason=tr(exc.key, **exc.values)))

    def name_dialog(self, old: str, keep_extension: bool = False) -> QInputDialog:
        """The rename window: the same one Qt's getText makes, but its OK and Cancel buttons are worded in the language of the program (xfer.ok, xfer.cancel), not the system's."""
        dlg = QInputDialog(self._w)
        dlg.setWindowTitle(tr("xfer.menu.rename_title"))
        dlg.setLabelText(tr("xfer.menu.rename_prompt"))
        dlg.setTextEchoMode(QLineEdit.EchoMode.Normal)
        dlg.setTextValue(old)
        dlg.setOkButtonText(tr("xfer.ok"))
        dlg.setCancelButtonText(tr("xfer.cancel"))
        stem = len(os.path.splitext(old)[0]) if keep_extension else 0
        if 0 < stem < len(old):                                      # a file: only its name is selected, not ".jpg" (as in File Explorer); the dialog selects everything itself when it opens, so this follows it
            edit = dlg.findChild(QLineEdit)
            if edit is not None:
                QTimer.singleShot(0, lambda: edit.setSelection(0, stem))
        return dlg

    def _ask_name(self, old: str, keep_extension: bool = False) -> tuple:
        dlg = self.name_dialog(old, keep_extension)
        ok = dlg.exec() == QInputDialog.DialogCode.Accepted
        return dlg.textValue(), ok

    def rename(self, pane, path: str) -> None:
        old = pane.endpoint.name_of(path)
        is_file = not pane.endpoint.is_dir(path)
        text, ok = self._ask_name(old, keep_extension=is_file)
        if ok and text.strip() and text.strip() != old:
            if is_file and not self._extension_ok(old, text.strip()):
                return
            self._pane = pane
            self.ops.run("rename", fileops.rename_item, pane.endpoint, path, text)

    def _extension_ok(self, old: str, new: str) -> bool:
        """A file is given another extension (or loses it): File Explorer's warning, asked first. Enter says no: nothing changes by accident."""
        before, after = os.path.splitext(old)[1], os.path.splitext(new)[1]
        if before.lower() == after.lower():
            return True
        none = tr("xfer.menu.ext_none")
        box = QMessageBox(QMessageBox.Icon.Warning, tr("xfer.menu.ext_title"), tr("xfer.menu.ext_text", old=before or none, new=after or none), QMessageBox.StandardButton.NoButton, self._w)
        yes = box.addButton(tr("xfer.menu.ext_yes"), QMessageBox.ButtonRole.DestructiveRole)
        no = box.addButton(tr("xfer.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(no)
        box.setEscapeButton(no)
        box.exec()
        return box.clickedButton() is yes

    def delete(self, pane, paths: list[str]) -> None:
        phone = pane.endpoint.is_phone
        name = pane.endpoint.name_of(paths[0])
        one = len(paths) == 1
        key = ("xfer.menu.delete_phone" if phone else "xfer.menu.delete_pc") + ("_one" if one else "_many")
        box = QMessageBox(QMessageBox.Icon.Warning, tr("xfer.menu.delete"), tr(key, name=name, count=len(paths)), QMessageBox.StandardButton.NoButton, self._w)
        yes = box.addButton(tr("xfer.menu.delete"), QMessageBox.ButtonRole.DestructiveRole)
        no = box.addButton(tr("xfer.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(no)                                     # Enter says no: nothing is deleted by accident
        box.setEscapeButton(no)
        box.exec()
        if box.clickedButton() is yes:
            self._pane = pane
            self.ops.run("delete", fileops.delete_items, pane.endpoint, list(paths))

    def new_folder(self, pane, folder: str) -> None:
        self._pane = pane
        self.ops.run("new_folder", fileops.new_folder, pane.endpoint, folder, tr("xfer.menu.new_folder_name"))

    def properties(self, pane, paths: list[str]) -> None:
        shown = list(paths) or ([pane.folder] if pane.folder else [])
        if not shown:
            return
        where = fileops.parent_of(shown[0], pane.key) if paths else (fileops.parent_of(pane.folder, pane.key) or pane.folder)
        PropertiesDialog(self._w, pane.endpoint, shown, where).exec()

    # ---- what the thread answers -----------------------------------------------------------------------------------------

    def _done(self, kind: str, result, error) -> None:
        w = self._w
        pane = getattr(self, "_pane", None)
        if error is not None:
            w.say(tr(error.key, **error.values))
            for p in (w.left, w.right):
                p.reload()
            return
        if kind == "remove":
            asked, removed = getattr(self, "_pending_removal", (0, 0))
            removed -= len(result or [])                                  # an item whose folder kept a file that appeared meanwhile is not counted as moved
            w.say_more(tr("xfer.menu.moved", count=removed) + (" " + tr("xfer.menu.moved_kept", count=asked - removed) if asked > removed else ""))
        elif kind == "delete":
            w.say(tr("xfer.menu.deleted", count=result))
        elif kind == "rename":
            w.say(tr("xfer.menu.renamed", name=pane.endpoint.name_of(result) if pane is not None else str(result)))
            if pane is not None:
                pane.select_after_reload([result])
        elif kind == "new_folder":
            w.say(tr("xfer.menu.created", name=pane.endpoint.name_of(result) if pane is not None else str(result)))
            if pane is not None:
                pane.select_after_reload([result])
        for p in (w.left, w.right):                                   # a side that shows the changed place shows it now
            p.reload()
