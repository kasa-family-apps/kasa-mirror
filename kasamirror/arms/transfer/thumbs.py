# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Small pictures of the image files a pane shows (DOSYA-GORUNUM-01). They are made only for what is on screen, a few at a time, on threads of their own, and thrown away
with the folder: nothing is kept on disk, no folder is copied, and the memory used is capped. A new folder, another place or a closing window cancels everything that is
waiting or being read. A file that is too big, broken, not readable or not an image the program can read simply gets no picture (the caller keeps the drawn file icon).
Pictures are read through the place's own read access (a computer's file, or a phone's file through adb's sync service); reading stops at once when cancelled."""
from __future__ import annotations

import posixpath
import threading
from collections import deque

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QSize, Qt, Signal
from PySide6.QtGui import QImage, QImageReader

MAX_BYTES = 12 * 1024 * 1024            # a file bigger than this is not read for a picture
MAX_PIXELS = 80_000_000                 # a picture with more pixels than this is not decoded (a decompression bomb)
READ_CHUNK = 256 * 1024
WORKERS = 2
SUPPORTED = {"jpg", "jpeg", "png", "bmp"}      # what the program's Qt reads: PNG and BMP are built in, JPEG is the qjpeg plugin kept in the package for this (see packaging)
BUDGET_BYTES = 32 * 1024 * 1024         # the pictures a pane keeps in memory at most; the pane drops those far from the screen


def supported(name: str) -> bool:
    return posixpath.splitext(name.lower())[1].lstrip(".") in SUPPORTED


class _Cancelled(Exception):
    pass


def decode(data: bytes, box: int) -> QImage | None:
    """The picture in `data` fitted into a box x box square (never enlarged), turned upright by its own orientation note. None when it cannot be read."""
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buf)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid():
        if size.width() <= 0 or size.height() <= 0 or size.width() * size.height() > MAX_PIXELS:
            return None
        if size.width() > box or size.height() > box:
            reader.setScaledSize(size.scaled(QSize(box, box), Qt.AspectRatioMode.KeepAspectRatio))          # a JPEG is decoded already reduced
    image = reader.read()
    if image.isNull():
        return None
    if image.width() > box or image.height() > box:                         # formats that cannot reduce while decoding
        image = image.scaled(box, box, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return image


class Thumbnailer(QObject):
    ready = Signal(int, str, object)       # (token of the request, path, QImage or None when no picture can be made)

    def __init__(self, workers: int = WORKERS):
        super().__init__()
        self._lock = threading.Condition()
        self._queue: deque = deque()
        self._gen = 0
        self._paused = False
        self._closed = True
        self._wanted: set = set()
        self._workers = workers
        self._run_of = 0                       # counts the starts: a thread of an earlier one leaves
        self._threads: list = []
        self.start()

    # ---- the GUI side ------------------------------------------------------------------------------------------

    @property
    def generation(self) -> int:
        return self._gen

    def reset(self) -> int:
        """Another folder, another place or a changed size: everything waiting is dropped, what is being read stops at the next piece."""
        with self._lock:
            self._gen += 1
            self._queue.clear()
            self._wanted.clear()
            return self._gen

    def request(self, path: str, opener, box: int, front: bool = False) -> None:
        """Ask for the picture of `path`; `opener()` gives the place's reader (read / close / abort). Asking again for something already waiting does nothing."""
        with self._lock:
            key = (self._gen, path, box)
            if key in self._wanted:
                return
            self._wanted.add(key)
            job = (self._gen, path, opener, box)
            if front:
                self._queue.appendleft(job)
            else:
                self._queue.append(job)
            self._lock.notify()

    def pending(self) -> int:
        with self._lock:
            return len(self._queue)

    def pause(self, on: bool) -> None:
        """A copy is running: pictures wait, so mirroring and copying are not slowed (what is being read stops after its piece)."""
        with self._lock:
            self._paused = on
            self._lock.notify_all()

    def start(self) -> None:
        """Start the picture threads (again): a window that was closed and is shown once more makes pictures as before. Nothing happens while they run."""
        with self._lock:
            if not self._closed:
                return
            self._closed = False
            self._run_of += 1
            mine = self._run_of
        self._threads = [threading.Thread(target=self._run, args=(mine,), daemon=True, name="kasa-thumbs") for _ in range(self._workers)]
        for t in self._threads:
            t.start()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._gen += 1
            self._queue.clear()
            self._lock.notify_all()

    # ---- the threads ---------------------------------------------------------------------------------------------

    def _alive(self, gen: int) -> bool:
        return gen == self._gen and not self._closed

    def _run(self, mine: int) -> None:
        while True:
            with self._lock:
                while not self._closed and mine == self._run_of and (self._paused or not self._queue):
                    self._lock.wait(0.5)
                if self._closed or mine != self._run_of:
                    return
                gen, path, opener, box = self._queue.popleft()
            if gen != self._gen:
                continue
            image = None
            try:
                image = self._make(gen, path, opener, box)
            except _Cancelled:
                with self._lock:
                    self._wanted.discard((gen, path, box))          # stopped (paused for a copy): the pane may ask again
                continue
            except Exception:                                   # a broken or unreadable file: no picture, nothing else
                image = None
            if self._alive(gen):
                self.ready.emit(gen, path, image)

    def _make(self, gen: int, path: str, opener, box: int):
        reader = opener()
        data = bytearray()
        try:
            while True:
                if not self._alive(gen) or self._paused:
                    reader.abort()
                    if self._paused and self._alive(gen):                     # paused for a copy: asked again later by the pane
                        raise _Cancelled
                    raise _Cancelled
                piece = reader.read(READ_CHUNK)
                if not piece:
                    break
                data += piece
                if len(data) > MAX_BYTES:
                    reader.abort()
                    return None
            reader.close()
        except _Cancelled:
            raise
        except Exception:
            try:
                reader.abort()
            except Exception:
                pass
            return None
        return decode(bytes(data), box)
