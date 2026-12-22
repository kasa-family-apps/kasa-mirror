# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where a finished screenshot goes: the clipboard AND a file in the folder the user chose (by default Pictures/Screenshots). What is reported is only what really happened."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QThread
from PySide6.QtGui import QGuiApplication, QImage

from ...host import fast_png, save_places
from ...ports import tr


@dataclass(frozen=True)
class Delivery:
    copied: bool          # the picture is on the clipboard (checked, not assumed)
    saved: str            # the file name when the file really was written, "" otherwise
    message: str          # the status-line text, true to the two results
    path: Path | None = None    # the file that was written (this capture's own, so that each phone can show exactly its file), None when nothing was saved

    @property
    def done(self) -> bool:
        return self.copied or bool(self.saved)

    def short_key(self) -> str:
        """The short wording for a narrow picture."""
        if self.copied and self.saved:
            return "capture.short_both"
        return "capture.short_copied" if self.copied else "capture.short_saved"

    def notice_key(self, region: bool) -> str:
        """The text of the small notice over the picture: copied, saved, or both (never something that did not happen)."""
        if self.copied and self.saved:
            return "capture.notice_snip_both" if region else "capture.notice_shot_both"
        if self.copied:
            return "capture.notice_snip_copied" if region else "capture.notice_shot_copied"
        return "capture.notice_snip" if region else "capture.notice_shot"


def _copy(image: QImage) -> bool:
    """On the clipboard, checked. Windows lets only one program hold the clipboard at a moment (a clipboard history or a remote-desktop tool may be reading it just then), so a
    refusal is tried again a few times, a few hundredths of a second apart, before it is reported as a failure."""
    for attempt in range(4):
        try:
            clipboard = QGuiApplication.clipboard()
            clipboard.setImage(image)
            data = clipboard.mimeData()
            if data is not None and data.hasImage():
                return True
        except Exception:
            pass
        if attempt < 3:
            QThread.msleep(40)
    return False


def _write(path: Path, image: QImage, png: bytes | None) -> bool:
    """The file: `png` (the very picture, already compressed by the phone) written as it is, else the picture compressed now (the quick lossless way)."""
    if png is None:
        return fast_png.write(path, image)
    try:
        if path.write_bytes(png) == len(png):
            return True
    except OSError:
        pass
    path.unlink(missing_ok=True)                          # nothing half-written stays and is called saved
    return False


def _save(image: QImage, device_title: str, png: bytes | None = None) -> Path | None:
    try:
        folder = save_places.folder(save_places.SHOTS)
        folder.mkdir(parents=True, exist_ok=True)
        path = save_places.unique_file(folder, f"{device_title}_{datetime.now():%Y%m%d_%H%M%S}".replace(" ", "_"), ".png")
        if _write(path, image, png):
            save_places.saved(save_places.SHOTS, path)
            return path
        return None
    except Exception:
        return None


def deliver(image: QImage, device_title: str, png: bytes | None = None, copy: bool = True) -> Delivery:
    """Copy `image` to the clipboard and save it as a file, and say what really came of each. `png`: `image` as the phone compressed it, saved without compressing again."""
    copied = copy and _copy(image)
    path = _save(image, device_title, png)
    saved = path.name if path is not None else ""
    if copied:
        message = tr("capture.copied", w=image.width(), h=image.height())
        message += tr("capture.saved", name=saved) if saved else tr("capture.save_failed")
    elif saved:
        message = tr("capture.saved_only", name=saved)
    else:
        message = tr("capture.nothing_done")
    return Delivery(copied, saved, message, path)
