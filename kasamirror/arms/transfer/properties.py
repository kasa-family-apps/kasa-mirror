# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The Properties window of the right-click menu (DOSYA-MENU-01): name, type, place, size, dates of one picked item, or the count and the whole size of several. A folder's size is
added up on a thread of its own while the window is open ("Calculating…"), and stops when the window is closed. Nothing is changed here."""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ...ports import tr
from . import fileops, rows as rowdata
from .endpoints import TransferError
from .format import human_size


class PropertiesDialog(QDialog):
    measured = Signal(object)

    def __init__(self, parent, ep, paths: list[str], location: str):
        super().__init__(parent)
        self.setWindowTitle(tr("xfer.prop.title"))
        self._ep, self._paths = ep, list(paths)
        self._cancel = threading.Event()
        self.setMinimumWidth(440)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.values: dict[str, QLabel] = {}
        facts = self._facts(location)
        for key, label, text in facts:
            value = QLabel(text)
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.values[key] = value
            form.addRow(QLabel(label + ":"), value)
        close = QPushButton(tr("xfer.prop.close"))
        close.setDefault(True)
        close.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addLayout(buttons)
        self.measured.connect(self._show_measure)
        threading.Thread(target=self._measure, daemon=True, name="kasa-properties").start()

    def _facts(self, location: str) -> list:
        """[(key, label, text)]: what is known at once; the size of a folder follows."""
        ep, paths = self._ep, self._paths
        out = []
        if len(paths) == 1:
            try:
                entry = ep.info(paths[0])
            except TransferError as exc:
                entry = None
                out.append(("name", tr("xfer.col.name"), paths[0]))
                out.append(("error", tr("xfer.prop.title"), tr(exc.key, **exc.values)))
            if entry is not None:
                row = rowdata.build([entry], ep, location)[0]
                out.append(("name", tr("xfer.col.name"), entry.name))
                out.append(("type", tr("xfer.col.type"), row.type_text))
                out.append(("where", tr("xfer.prop.location"), location))
                out.append(("size", tr("xfer.col.size"), tr("xfer.prop.calc") if entry.is_dir else f"{human_size(entry.size)} ({entry.size:,} B)"))
                if entry.is_dir:
                    out.append(("contains", tr("xfer.prop.contains"), tr("xfer.prop.calc")))
                for key, field_, title in (("mtime", "mtime", "xfer.col.date"), ("ctime", "ctime", "xfer.col.created"), ("atime", "atime", "xfer.col.accessed")):
                    text = row.date_text(field_)
                    if text:
                        out.append((key, tr(title), text))
        else:
            out.append(("name", tr("xfer.col.name"), tr("xfer.prop.selected", count=len(paths))))
            out.append(("where", tr("xfer.prop.location"), location))
            out.append(("size", tr("xfer.col.size"), tr("xfer.prop.calc")))
            out.append(("contains", tr("xfer.prop.contains"), tr("xfer.prop.calc")))
        return out

    def _measure(self) -> None:
        try:
            result = fileops.measure(self._ep, self._paths, self._cancel)
        except Exception:
            result = None
        if not self._cancel.is_set():
            self.measured.emit(result)

    def _show_measure(self, result) -> None:
        if result is None:
            return
        files, folders, size = result
        if "size" in self.values and (len(self._paths) > 1 or self.values["size"].text() == tr("xfer.prop.calc")):
            self.values["size"].setText(f"{human_size(size)} ({size:,} B)")
        if "contains" in self.values:
            inside = max(0, folders - 1) if len(self._paths) == 1 else folders          # (the picked folder itself is not "inside" itself)
            self.values["contains"].setText(tr("xfer.prop.items", files=files, folders=inside))

    def done(self, code: int) -> None:
        self._cancel.set()                                    # a sum of a big folder on a phone stops with the window
        super().done(code)
