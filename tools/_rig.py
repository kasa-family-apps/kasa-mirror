# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Test rig: the real brain with the real arms, in-process, without the single-instance guard or the device scan."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QSettings  # noqa: E402
from kasamirror.brain import Brain  # noqa: E402


class Rig:
    def __init__(self, language="tr"):
        """The language is kept in a throw-away settings file (never the user's own): Turkish unless a test asks otherwise."""
        self.settings = QSettings(str(Path(tempfile.mkdtemp()) / "lang.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("language/code", language)
        self.settings.setValue("language/explicit", True)
        self.brain = Brain(["test"], single_instance=False, language_settings=self.settings)
        self.app = self.brain.app
        self.window = self.brain.workspace.window
        self.window.show()

    def open(self, device):
        self.brain.open_phone(device)
        return self.brain.workspace.tab(device.serial)

    def capture(self, serial):
        return self.brain._phones[serial][2]

    def controls(self, serial):
        return self.brain._phones[serial][1]
