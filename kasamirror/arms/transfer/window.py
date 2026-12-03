# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The file window: two equal sides (each is this computer or one phone) with the two direction buttons between them, so the place files come from and the place
they go to are always in view. Pick files and folders (several at once), drag them to the other side or drop Windows files on a side, or press the arrow button that
points to the other side (only the button that can be used is coloured). The progress shows only while a copy runs: what is copied from where to where, how much,
how fast, how long it will take, and a Cancel button. Copying never removes anything; the right-click menu (menu.py) adds Open, Cut, Copy, Paste, Rename, Delete, New folder and Properties
with the rules that keep files safe (fileops.py). It is a window of its own: the tabs, the phone windows
and the multi view go on as they are, and the phones keep mirroring."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QToolButton, QVBoxLayout, QWidget)

from ...ports import looks, texts, tr
from .engine import KEEP_BOTH, REPLACE, SKIP, Outcome, TransferJob
from .format import human_size, human_time
from . import fileops, look
from .menu import FileMenu
from .panel import FilePane


class ConflictDialog(QDialog):
    """A file of this name is already there: the user decides (replace / keep both / skip), for this file or for all that follow."""

    def __init__(self, parent, name: str):
        super().__init__(parent)
        self.setWindowTitle(tr("xfer.conflict.title"))
        self.choice = SKIP
        text = QLabel(tr("xfer.conflict.text", name=name))
        text.setWordWrap(True)
        self.all = QCheckBox(tr("xfer.conflict.all"))
        row = QHBoxLayout()
        for key, choice in (("xfer.conflict.replace", REPLACE), ("xfer.conflict.both", KEEP_BOTH), ("xfer.conflict.skip", SKIP)):
            b = QPushButton(tr(key))
            b.setAutoDefault(choice == KEEP_BOTH)
            b.setDefault(choice == KEEP_BOTH)                 # the safe answer is the one under Enter: nothing is lost
            b.clicked.connect(lambda _c=False, c=choice: self._pick(c))
            row.addWidget(b)
        lay = QVBoxLayout(self)
        lay.addWidget(text)
        lay.addWidget(self.all)
        lay.addLayout(row)
        self.setMinimumWidth(420)

    def _pick(self, choice: str):
        self.choice = choice
        self.accept()

    def reject(self):
        self.choice = SKIP
        super().reject()


class TransferWindow(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("xferwin")
        self.setMinimumSize(760, 480)
        self.resize(980, 620)
        self._job: TransferJob | None = None
        self._dest: FilePane | None = None
        self._dst_place = ("", "")
        self._queue: list = []                     # copies asked for while one runs: they follow one after the other
        self._carry = ""                            # what the finished copies of this run said
        self._job_info: dict = {}                   # what the running copy is for: a move (the originals leave after the check), or a call to make when it is done
        self._titles: dict[str, str] = {}
        self._placed = False                       # the two sides were given their first places
        self.left = FilePane("left")                      # (each side keeps its own View choice under this name)
        self.right = FilePane("right")
        for pane in (self.left, self.right):
            pane.selected.connect(self._picked)
            pane.selection_changed.connect(self._buttons)
            pane.dropped.connect(self._dropped)
            pane.place_changed.connect(lambda _p: self._labels())
        self.menu = FileMenu(self)                           # the right-click menu of both sides (menu.py)
        for pane in (self.left, self.right):
            pane.menu_requested.connect(self.menu.show)
            pane.open_requested.connect(self.menu.open_item)      # a double-clicked file opens, a slow second click renames, F2, Delete, Ctrl+C, X and V do what the menu does
            pane.rename_requested.connect(self.menu.rename)
            pane.shortcut.connect(self.menu.shortcut)
        self.to_right = self._direction(self.left)             # the arrow that copies what is picked on the left side to the right one, and the other way round
        self.to_left = self._direction(self.right)
        middle = QVBoxLayout()
        middle.setSpacing(10)
        middle.addStretch(1)
        middle.addWidget(self.to_right)
        middle.addWidget(self.to_left)
        middle.addStretch(1)
        sides = QHBoxLayout()
        sides.setSpacing(12)
        sides.addWidget(self.left, 1)
        sides.addLayout(middle)
        sides.addWidget(self.right, 1)
        self.hint = QLabel()
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.route = QLabel()
        looks.sheet(self.route, "font-weight: 600;")
        self.route.setObjectName("route")
        self.detail = QLabel()
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        self.cancel_btn = QPushButton()
        self.cancel_btn.clicked.connect(self._cancel)
        self.result = QLabel()
        self.result.setObjectName("result")
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.progress_box = QWidget()
        self.progress_box.setObjectName("progress")
        pl = QVBoxLayout(self.progress_box)
        pl.setContentsMargins(12, 10, 12, 10)
        row = QHBoxLayout()
        row.addWidget(self.bar, 1)
        row.addWidget(self.cancel_btn)
        pl.addWidget(self.route)
        pl.addLayout(row)
        pl.addWidget(self.detail)
        self.progress_box.hide()
        rule = QFrame()
        rule.setObjectName("rule")
        self.ready = QLabel()                                    # "Ready to copy" while nothing is said; a result (or a message) takes its place
        self.tick = QLabel()
        self.note = QLabel()
        self.note.setObjectName("note")
        self.note.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        status = QHBoxLayout()
        status.setSpacing(8)
        status.addWidget(self.tick)
        status.addWidget(self.ready)
        status.addWidget(self.result, 1)
        status.addWidget(self.note)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 12, 20, 12)
        lay.setSpacing(10)
        lay.addWidget(self.hint)
        lay.addLayout(sides, 1)
        lay.addWidget(self.progress_box)
        lay.addWidget(rule)
        lay.addLayout(status)
        texts.changed.connect(self.retranslate)
        self.retranslate()
        looks.sheet(self, look.sheet)

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            looks.refresh(self)                                  # (the colours follow a change of theme; set only when the sheet really changed)
            self._buttons()                                      # (the arrows are drawn in the colours of the theme)
        elif event.type() == QEvent.Type.LayoutDirectionChange:
            self._buttons()                                      # (right to left: the arrows turn round with the sides)
        super().changeEvent(event)

    def _direction(self, source: FilePane) -> QToolButton:
        button = QToolButton()
        button.setObjectName("dir")
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setIconSize(QSize(26, 26))
        button.setFixedSize(84, 72)
        button.setEnabled(False)
        button.clicked.connect(lambda _c=False, p=source: self._copy_selection(p))
        return button

    def _picked(self, pane: FilePane):
        self._other(pane).clear_selection()                      # one side at a time: the button of the side that has files picked is the only one that can be used
        self._buttons()

    def _buttons(self):
        """Only the arrow that can be used is coloured: it needs files picked on the side it starts from."""
        for button, pane in ((self.to_right, self.left), (self.to_left, self.right)):
            button.setEnabled(pane.has_selection())
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        self.to_right.setIcon(look.direction_icon(26, rtl))
        self.to_left.setIcon(look.direction_icon(26, not rtl))

    def _sync(self):
        """The calm "ready" line shows while there is no result or message to show."""
        quiet = not self.result.text()
        self.ready.setVisible(quiet)
        self.tick.setVisible(quiet)

    # ---- places ----------------------------------------------------------------------------------------------

    def set_devices(self, devices):
        self._titles = {d.serial: d.title for d in devices if d.online}
        first = not self._placed
        self._placed = True
        self.left.set_devices(devices)
        self.right.set_devices(devices)
        phones = [d for d in devices if d.online]
        if first:
            self.left.choose("pc")
            self.right.choose(phones[0].serial if phones else "pc")
        elif phones and self.left.key == "pc" and self.right.key == "pc":
            self.right.choose(phones[0].serial)                          # a phone came while both sides showed this computer: it takes the empty side (a copy that runs keeps its own target)
        self._labels()

    def show_phone_files(self, serial: str):
        """The phone's files on the left, this computer's Downloads on the right: the safe way to pick files out of a phone (its apps cannot be dragged from)."""
        self.left.choose(serial)
        self.right.choose("pc")
        self._labels()

    def _name_of(self, pane: FilePane) -> str:
        i = pane.combo.findData(pane.key)
        return pane.combo.itemText(i) if i >= 0 else pane.key

    def _labels(self):
        """Each arrow says where it sends the files: "To phone" / "To computer" (the whole name of the place is in its tip)."""
        self.left.set_taken(self.right.key)                        # both sides use the same place list, each leaving out what the other shows
        self.right.set_taken(self.left.key)
        for button, other in ((self.to_right, self.right), (self.to_left, self.left)):
            button.setText(tr("xfer.btn.pc") if other.key == "pc" else tr("xfer.btn.phone"))
            button.setToolTip(tr("xfer.copy_to", target=self._name_of(other)))
            button.setAccessibleName(button.toolTip())
        self._buttons()

    def retranslate(self):
        self.setWindowTitle(tr("xfer.title"))
        self.hint.setText(tr("xfer.hint"))
        self.cancel_btn.setText(tr("xfer.cancel"))
        self.ready.setText(tr("xfer.ready"))
        self.note.setText(tr("xfer.note"))
        self.tick.setPixmap(look.ready_icon(18).pixmap(18, 18))
        self.left.retranslate()
        self.right.retranslate()
        self._labels()
        self._sync()

    # ---- a copy ----------------------------------------------------------------------------------------------

    def _other(self, pane: FilePane) -> FilePane:
        return self.right if pane is self.left else self.left

    def _copy_selection(self, pane: FilePane):
        paths = pane.selected_paths()
        dest = self._other(pane)
        if not paths:
            self.result.setText(tr("xfer.nothing_selected"))
        elif not pane.folder or not dest.folder:                 # the top list (drives, storages) only shows the way: nothing is copied from or into it
            self.result.setText(tr("xfer.root_pick"))
        else:
            self.start(pane.endpoint, paths, dest.endpoint, dest.folder, dest)
            return
        self._sync()

    def _dropped(self, dest: FilePane, key: str, paths: list, folder: str):
        from .endpoints import endpoint_for
        if not (folder or dest.folder):
            self.result.setText(tr("xfer.root_pick"))
            self._sync()
            return
        self.start(endpoint_for(key), paths, dest.endpoint, folder or dest.folder, dest)

    def name_of_place(self, key: str) -> str:
        return tr("xfer.pc") if key == "pc" else self._titles.get(key) or self._phone_name(key)

    def say(self, text: str) -> None:
        """A line in the status row (the result of the last thing done)."""
        self.result.setText(text)
        self._sync()

    def say_more(self, text: str) -> None:
        """A line under what the status row already says."""
        self.say((self.result.text() + chr(10) if self.result.text() else "") + text)

    def start(self, src, paths: list[str], dst, folder: str, dest_pane: FilePane | None = None, move: bool = False, after=None):
        """Copy `paths` of `src` into `folder` of `dst`. A request made while one runs waits its turn: nothing is refused and two never run at once. `move`: the originals that arrived
        complete and checked are removed afterwards (a cut and paste); `after(outcome)`: called when the copy is done (a phone's file copied to be opened)."""
        if self._job is not None:
            self._queue.append((src, paths, dst, folder, dest_pane, move, after))
            self.result.setText((self._carry + chr(10) if self._carry else "") + tr("xfer.queued", count=len(self._queue)))
            self._sync()
            return
        self.result.setText(self._carry)
        self._sync()
        self.route.setText(tr("xfer.route", source=self.name_of_place(src.key), target=self.name_of_place(dst.key), folder=folder))
        self.detail.setText(tr("xfer.preparing"))
        self.bar.setValue(0)
        self.progress_box.show()
        for pane in (self.left, self.right):
            pane.set_busy(True)                              # no pictures are read while files are copied
        self._dest = dest_pane
        self._dst_place = (dst.key, folder)
        self._job_info = {"move": move, "after": after, "src": src.key, "asked": len(paths)}
        job = self._job = TransferJob(src, dst, paths, folder)
        job.progress.connect(self._progress)
        job.conflict.connect(self._conflict)
        job.finished.connect(self._finished)
        self._labels()
        job.start()

    def _phone_name(self, serial: str) -> str:
        for pane in (self.left, self.right):
            i = pane.combo.findData(serial)
            if i >= 0:
                return pane.combo.itemText(i)
        return serial

    def _progress(self, p: dict):
        total = max(1, p["total"])
        self.bar.setValue(int(p["done"] * 1000 / total))
        eta = human_time(p["eta"]) if p["eta"] >= 0 else tr("xfer.eta_unknown")
        what = tr("xfer.verifying", name=p["name"]) if p["phase"] == "verify" else tr("xfer.copying", name=p["name"], index=p["index"], count=p["count"])
        self.detail.setText(f"{what}\n" + tr("xfer.progress", done=human_size(p["done"]), total=human_size(p["total"]), speed=human_size(p["speed"]) + "/s", eta=eta))

    def _conflict(self, name: str):
        job = self._job
        if job is None:
            return
        dlg = ConflictDialog(self, name)
        dlg.exec()
        job.answer(dlg.choice, dlg.all.isChecked())

    def _cancel(self):
        if self._job is not None:
            self.cancel_btn.setEnabled(False)
            self._job.cancel()

    def _finished(self, out: Outcome):
        info, self._job_info = self._job_info, {}
        self._job = None
        self.progress_box.hide()
        for pane in (self.left, self.right):
            pane.set_busy(False)
        self.cancel_btn.setEnabled(True)
        lines = []
        if out.cancelled:
            lines.append(tr("xfer.cancelled"))
        elif out.no_space:
            lines.append(tr("xfer.err.space"))
        if out.done and not out.cancelled:
            speed = out.bytes / out.seconds if out.seconds > 0 else 0
            lines.append(tr("xfer.done", count=out.done, size=human_size(out.bytes), time=human_time(out.seconds), speed=human_size(speed) + "/s"))
        if out.skipped:
            lines.append(tr("xfer.skipped", count=out.skipped))
        for name, key, values in out.failed[:4]:
            if key == "xfer.err.space" and out.no_space and not name:
                continue
            lines.append((f"{name}: " if name else "") + tr(key, **values))
        if len(out.failed) > 4:
            lines.append(tr("xfer.more_failed", count=len(out.failed) - 4))
        text = "\n".join(([self._carry] if self._carry else []) + lines)
        self.result.setText(text)
        self._sync()
        self._labels()
        for pane in (self.left, self.right):                 # a side that shows the place the files went to shows them now
            if (pane.key, pane.folder) == self._dst_place:
                pane.reload()
        self._dest = None
        if info.get("move"):
            self.menu.moved(info["src"], out, info["asked"])      # the originals that arrived complete and checked leave; nothing else
        if info.get("after") is not None:
            info["after"](out)
        if self._queue and not out.cancelled:
            self._carry = text
            self.start(*self._queue.pop(0))
        else:
            self._carry = ""
            self._queue.clear()

    def busy(self) -> bool:
        """Files are being copied right now."""
        return self._job is not None

    def closeEvent(self, e):
        if self._job is not None:
            if QMessageBox.question(self, tr("xfer.title"), tr("xfer.close_ask")) != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            self._job.cancel()
        self._queue.clear()                                  # (kept when the answer was "no": the waiting copies go on too)
        fileops.clean_open_folders()                         # the copies made to open a phone's files are removed
        for pane in (self.left, self.right):
            pane.release()                                   # the picture threads stop with the window
        e.accept()
