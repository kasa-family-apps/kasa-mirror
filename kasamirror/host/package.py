# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Whether this process runs as a packaged (Microsoft Store) app, asked of Windows. The one place that knows: where the data is kept and where updates come from follow it."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

_NO_PACKAGE = 15700            # APPMODEL_ERROR_NO_PACKAGE
_TOO_SMALL = 122               # ERROR_INSUFFICIENT_BUFFER: there is a name, and this is how long it is


def family_name() -> str:
    """The package family name ("name_publisherid") of a packaged copy; "" for a Setup copy, a run from the source, or when Windows cannot say."""
    try:
        kernel = ctypes.WinDLL("kernel32")
        length = wintypes.UINT(0)
        if kernel.GetCurrentPackageFamilyName(ctypes.byref(length), None) != _TOO_SMALL or not length.value:
            return ""
        name = ctypes.create_unicode_buffer(length.value)
        return name.value if kernel.GetCurrentPackageFamilyName(ctypes.byref(length), name) == 0 else ""
    except (OSError, AttributeError):
        return ""


def packaged() -> bool:
    """True for any packaged copy (also when the name cannot be read: anything but "there is no package")."""
    try:
        length = wintypes.UINT(0)
        return ctypes.WinDLL("kernel32").GetCurrentPackageFullName(ctypes.byref(length), None) != _NO_PACKAGE
    except (OSError, AttributeError):
        return False
