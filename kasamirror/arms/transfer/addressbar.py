# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The address bar of a side of the file window, like File Explorer's: the folder as clickable steps (Phone › DCIM › Camera). A step goes to that folder. When the
window is too narrow the first steps fold into a "…" button that lists them, so the folder you are in is always readable. Only shows and reports a click; the folder is
changed by the pane."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QSizePolicy, QToolButton
from ...ports import looks


class AddressBar(QFrame):
    chosen = Signal(str)                      # the folder of the step that was pressed

    def __init__(self):
        super().__init__()
        self.setObjectName("address")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self._steps: list[tuple[str, str]] = []                 # (label, folder) from the top to where we are
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(4, 2, 4, 2)
        self._row.setSpacing(0)
        self._widgets: list = []
        self._shown = None                                      # what the bar shows now: it is made anew only when this changes
        self._last = None                                       # the button of the folder we are in (its text alone follows the width)
        self._building = self._again = False
        self.setMinimumHeight(32)

    def steps(self) -> list[tuple[str, str]]:
        return list(self._steps)

    def set_folder(self, endpoint, folder: str, root_label: str = ""):
        """`root_label` names the top (this computer, or the phone): its step lists every drive or storage, so each side can be walked up to the very top."""
        chain, current = [], folder
        for _ in range(40):                                      # (a loop guard: a path never has this many steps)
            if not current or current in chain:
                break
            chain.append(current)
            up = endpoint.parent(current)
            if up == current:
                break
            current = up
        chain.reverse()
        self._steps = ([(root_label, "")] if root_label else []) + [(endpoint.name_of(path) or path, path) for path in chain]
        self.setToolTip(folder)
        self._rebuild()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rebuild()

    def _clear(self):
        while self._row.count():
            item = self._row.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()                                # hidden first: a step still waiting to be shown must not come up as a window of its own once it has no parent
                item.widget().setParent(None)                       # gone from the bar at once, freed a moment later
                item.widget().deleteLater()
        self._widgets = []
        self._shown = self._last = None

    def _rebuild(self):
        """Bring the bar up to date. Putting a step in can itself resize the bar (a theme being put on): that asks for one more pass afterwards, never a second pass inside this one."""
        if self._building:
            self._again = True
            return
        self._building = True
        try:
            for _ in range(3):                                  # (it settles at once; the bound is a guard)
                self._again = False
                self._fill()
                if not self._again:
                    break
        finally:
            self._building = False

    def _fill(self):
        """Show as many of the last steps as fit; the earlier ones are behind a "…" button."""
        if not self._steps:
            self._clear()
            return
        arrow = "‹" if self.layoutDirection() == Qt.LayoutDirection.RightToLeft else "›"
        probe = QToolButton()
        fm = probe.fontMetrics()
        room = max(60, self.width() - 12)
        widths = [fm.horizontalAdvance(label) + 22 + fm.horizontalAdvance(arrow) + 8 for label, _ in self._steps]
        shown, used = 0, 0
        for w in reversed(widths):                               # the folder we are in always shows (elided when even it is too long)
            if shown and used + w + 34 > room:
                break
            used += w
            shown += 1
        hidden = self._steps[:len(self._steps) - shown]
        visible = self._steps[len(hidden):]
        last_text = fm.elidedText(visible[-1][0], Qt.TextElideMode.ElideMiddle, max(40, room - 40))
        showing = (arrow, probe.font().key(), tuple(hidden), tuple(visible))
        if showing == self._shown:                               # the same folders: the buttons stay where they are
            if self._last.text() != last_text:
                self._last.setText(last_text)
                self._settle()
            return
        self._clear()
        if hidden:
            more = QToolButton()
            more.setText("…")
            looks.sheet(more, "QToolButton::menu-indicator { image: none; }")
            menu = QMenu(more)
            for label, path in hidden:
                menu.addAction(label).triggered.connect(lambda _c=False, p=path: self.chosen.emit(p))
            more.setMenu(menu)
            more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            self._add(more)
            self._add(self._separator(arrow))
        for index, (label, path) in enumerate(visible):
            button = QToolButton()
            last = index == len(visible) - 1
            button.setText(last_text if last else label)
            button.setToolTip(path)
            if last:
                font = button.font()
                font.setWeight(font.Weight.DemiBold)
                button.setFont(font)
                self._last = button
            button.clicked.connect(lambda _c=False, p=path: self.chosen.emit(p))
            self._add(button)
            if not last:
                self._add(self._separator(arrow))
        self._row.addStretch(1)
        self._shown = showing
        self._settle()

    def _settle(self):
        """The steps take their places now: until the layout ran they would be drawn spread over the whole bar."""
        self._row.invalidate()
        self._row.activate()

    def _separator(self, arrow: str) -> QLabel:
        label = QLabel(arrow)
        label.setEnabled(False)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return label

    def _add(self, widget):
        self._row.addWidget(widget)
        widget.show()                                           # said here: a bar rebuilt while a theme is being put on must not wait for the layout to show its steps
        self._widgets.append(widget)

    def sizeHint(self) -> QSize:
        return QSize(200, 32)
