# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One video of all mirrored phones side by side. The pictures are those the program shows (no second session, nothing of the desktop): taken FPS times a second on the interface
thread, put together there, and encoded on a thread of its own by Windows' encoder (host/mfvideo.py). The video has no sound. The size is set when the recording starts; a phone
that is turned or leaves afterwards is fitted into (or leaves dark) its own place."""
from __future__ import annotations

import queue
import threading
import time
from datetime import datetime

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QImage

from ...host import mfvideo, picture_row, save_places
from ...ports import tr

FPS = 20
HEIGHT = 1080                     # each phone's height in the video (pixels), never more than the pictures have


class GroupRecorder(QObject):
    message = Signal(str)
    changed = Signal()                  # started or stopped
    _ended = Signal(object, str)        # from the encoder thread: (path or None, error)

    def __init__(self):
        super().__init__()
        self._timer = QTimer(self)
        self._timer.setInterval(1000 // FPS)
        self._timer.timeout.connect(self._tick)
        self._queue: queue.Queue | None = None
        self._thread: threading.Thread | None = None
        self._sources: list = []
        self._places: list = []
        self._picture: QImage | None = None
        self._started = 0.0
        self.last_path = ""
        self._ended.connect(self._done)

    @property
    def recording(self) -> bool:
        return self._queue is not None

    def start(self, sources: list) -> bool:
        """`sources`: one `picture(height) -> QImage | None` for every phone, in the order they stand in the video."""
        if self.recording or not sources:
            return False
        first = [s(HEIGHT) for s in sources]
        if not any(i is not None for i in first):
            self.message.emit(tr("rec.nothing"))
            return False
        height = min(HEIGHT, max(i.height() for i in first if i is not None))
        height -= height % 2
        size, self._places = picture_row.cells([(i.width(), i.height()) if i is not None else (0, 0) for i in first], height)
        try:
            folder = save_places.folder(save_places.VIDEOS)
            folder.mkdir(parents=True, exist_ok=True)
            path = save_places.unique_file(folder, f"KASA_Mirror_{datetime.now():%Y%m%d_%H%M%S}", ".mp4")
        except OSError as e:
            self.message.emit(tr("rec.failed", error=e))
            return False
        self._sources = sources
        self._picture = QImage(size, QImage.Format.Format_RGB32)
        self._queue = queue.Queue(maxsize=4)
        self._thread = threading.Thread(target=self._encode, args=(path, size.width(), size.height(), self._queue), name="group-recorder", daemon=True)
        self._thread.start()
        self._started = time.monotonic()
        self._tick()
        self._timer.start()
        self.changed.emit()
        return True

    def stop(self) -> None:
        q, self._queue = self._queue, None
        if q is None:
            return
        self._timer.stop()
        q.put(None)
        self.changed.emit()

    def close(self) -> None:
        """The program ends: the file is completed before it does."""
        self.stop()
        if self._thread is not None:
            self._thread.join(10)

    def elapsed(self) -> int:
        return int(time.monotonic() - self._started) if self.recording else 0

    def _tick(self) -> None:
        q = self._queue
        if q is None or q.full():                        # (the encoder is behind: this picture is left out, the clock is not)
            return
        picture_row.draw(self._picture, self._places, [s(self._places[0].height()) for s in self._sources])
        q.put((bytes(self._picture.constBits()), time.monotonic() - self._started))

    def _encode(self, path, width: int, height: int, q: queue.Queue) -> None:
        writer, error = None, ""
        try:
            writer = mfvideo.VideoWriter(path, width, height, FPS)
        except Exception as e:                           # (the queue is still emptied, so that stop() never waits)
            error = str(e)
        while True:
            item = q.get()
            if item is None:
                break
            if writer is not None and not error:
                try:
                    writer.write(*item)
                except Exception as e:
                    error = str(e)
        if writer is not None:
            try:
                writer.close()
            except Exception as e:
                error = error or str(e)
        try:
            self._ended.emit(path if path.is_file() and not error else None, error)
        except RuntimeError:
            pass                                         # (the program is already gone)

    def _done(self, path, error: str) -> None:
        if path is None:
            if self.recording:
                self.stop()
            self.message.emit(tr("rec.failed", error=error))
            return
        self.last_path = str(path)
        save_places.saved(save_places.VIDEOS, path)
        self.message.emit(tr("rec.saved", name=path.name, count=1))
