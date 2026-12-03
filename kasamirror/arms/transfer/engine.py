# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""One copy job, from the chosen files and folders to a folder on another place. It runs on a thread of its own, one piece (1 MB) at a time: nothing big is held in
memory, nothing else is touched, the mirroring of the phones goes on beside it. The rules that keep the user's files safe:
  - the source is only ever read, never changed or deleted;
  - a file is written under a temporary name and takes its real name only after it was checked (SHA-256 of what was read against what the destination holds);
  - a name that already exists is never overwritten without the user's choice (replace / keep both / skip, for this file or for all);
  - not enough room, a lost connection, a cancel or a failed check leave no half file behind.
The job also says which of the chosen items arrived COMPLETE (`Outcome.complete`: every file of it was written, checked against its SHA-256 and given its real name): only those may ever be
removed from the source by a "Cut and Paste" (fileops.py); the job itself never removes anything."""
from __future__ import annotations

import hashlib
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, Signal

from .endpoints import CHUNK, TransferError, hash_stream

PART = ".kasa-part"
REPLACE, KEEP_BOTH, SKIP = "replace", "both", "skip"


@dataclass
class Plan:
    files: list = field(default_factory=list)       # (source path, name relative to the destination folder, size)
    folders: list = field(default_factory=list)     # relative folders to make (also the empty ones)
    owners: list = field(default_factory=list)      # the chosen item each file of `files` belongs to (the same position)
    dirs: list = field(default_factory=list)        # (source folder, the chosen item it belongs to) for every folder found, in the order found
    total: int = 0


@dataclass
class Outcome:
    done: int = 0
    skipped: int = 0
    failed: list = field(default_factory=list)      # (name, translation key, values)
    bytes: int = 0
    seconds: float = 0.0
    cancelled: bool = False
    lost: bool = False
    no_space: bool = False
    complete: list = field(default_factory=list)    # the chosen items (source paths) of which EVERY file arrived and was checked: the only ones a move may take from the source
    moved_files: list = field(default_factory=list)  # exactly the source files of those items that were planned, copied and checked (a move removes these and nothing else)
    moved_dirs: list = field(default_factory=list)   # (source folder, item) of those items: removed only when empty (a file that appeared meanwhile keeps its folder)


def make_plan(src, paths: list[str]) -> Plan:
    """What the chosen items hold: every file with its size, every folder (a chosen folder is copied with all that is inside it)."""
    plan = Plan()

    def walk(path: str, rel: str, owner: str):
        if src.is_dir(path):
            plan.folders.append(rel)
            plan.dirs.append((path, owner))
            for e in sorted(src.listdir(path), key=lambda e: e.name.lower()):
                walk(src.join(path, e.name), f"{rel}/{e.name}", owner)
        else:
            size = src.size(path)
            plan.files.append((path, rel, size))
            plan.owners.append(owner)
            plan.total += size

    for p in paths:
        walk(p, src.name_of(p), p)
    return plan


def free_name(dst, folder: str, rel: str) -> str:
    """"photo.jpg" -> "photo (2).jpg": the first name nobody holds in the destination."""
    head, _, tail = rel.rpartition("/")
    stem, dot, ext = tail.rpartition(".") if "." in tail.lstrip(".") else (tail, "", "")
    n = 2
    while True:
        cand = (head + "/" if head else "") + f"{stem} ({n}){dot}{ext}"
        if not dst.exists(dst.join(folder, cand)):
            return cand
        n += 1


class TransferJob(QObject):
    progress = Signal(object)          # dict: name, done, total, speed (bytes/s), eta (s or -1), phase ("copy" | "verify"), index, count
    conflict = Signal(str)             # a name that already exists in the destination: the job waits for answer()
    finished = Signal(object)          # Outcome

    def __init__(self, src, dst, paths: list[str], dest_folder: str):
        super().__init__()
        self._src, self._dst, self._paths, self._folder = src, dst, paths, dest_folder
        self._cancel = threading.Event()
        self._answer = threading.Event()
        self._choice = SKIP
        self._sticky: str | None = None             # "for all the following"
        self._thread = threading.Thread(target=self._run, daemon=True, name="kasa-transfer")
        self._current = None                        # (reader, writer) in use: a cancel closes them to wake a stuck pipe
        self._verified: set = set()                 # the source files that arrived, were checked and have their real name in the destination

    def start(self):
        self._thread.start()

    def cancel(self):
        self._cancel.set()
        self._answer.set()                          # also frees a job that waits for the user's choice
        cur = self._current
        if cur:
            for part in cur:
                try:
                    part.abort()
                except Exception:
                    pass

    def answer(self, choice: str, for_all: bool):
        self._choice = choice
        if for_all:
            self._sticky = choice
        self._answer.set()

    # ---- the thread -------------------------------------------------------------------------------------------

    def _run(self):
        out = Outcome()
        began = time.monotonic()
        try:
            plan = make_plan(self._src, self._paths)
            if self._src.key == self._dst.key:                  # a folder is never copied into itself or below itself (the copy would grow inside what it copies, and a move would then remove it)
                for p in self._paths:
                    if self._src.is_dir(p) and self._dst.within(self._folder, p):
                        raise TransferError("xfer.menu.paste_self")
            free = self._dst.free_space(self._folder)
            if 0 <= free < plan.total + CHUNK:
                out.no_space = True
                out.failed.append(("", "xfer.err.space", {}))
                return
            self._dst.makedirs(self._folder)
            for rel in plan.folders:
                self._dst.makedirs(self._dst.join(self._folder, rel))
            self._copy_all(plan, out, began)
            self._mark_complete(plan, out)
        except TransferError as exc:
            out.failed.append(("", exc.key, exc.values))
            out.lost = exc.key == "xfer.err.lost"
        except Exception as exc:                    # nothing escapes a thread silently: the user is told
            out.failed.append(("", "xfer.err.unknown", {"reason": str(exc)[:80]}))
        finally:
            out.seconds = time.monotonic() - began
            out.cancelled = self._cancel.is_set()
            self.finished.emit(out)

    def _mark_complete(self, plan: Plan, out: Outcome) -> None:
        """The chosen items of which every file arrived and was checked. Nothing is complete after a cancel, a lost connection, a full destination or any failed or skipped file of that item."""
        if self._cancel.is_set() or out.lost or out.no_space:
            return
        bad = {plan.owners[i] for i, (path, _rel, _size) in enumerate(plan.files) if path not in self._verified}      # (a skipped, failed or not reached file keeps its whole item back)
        out.complete = [p for p in self._paths if p not in bad]
        done = set(out.complete)
        out.moved_files = [path for i, (path, _rel, _size) in enumerate(plan.files) if plan.owners[i] in done and path in self._verified]
        out.moved_dirs = [(d, owner) for d, owner in plan.dirs if owner in done]

    def _decide(self, rel: str) -> str:
        if self._sticky:
            return self._sticky
        self._answer.clear()
        self.conflict.emit(rel)
        self._answer.wait()
        return SKIP if self._cancel.is_set() else self._choice

    def _copy_all(self, plan: Plan, out: Outcome, began: float):
        meter = _Meter(self, plan, began)
        for index, (path, rel, size) in enumerate(plan.files, 1):
            if self._cancel.is_set():
                return
            final = self._dst.join(self._folder, rel)
            replace = False
            if self._src.key == self._dst.key and self._dst.exists(final) and self._src.same(path, final):
                out.skipped += 1                              # the destination IS this file: never copied onto itself (it would be replaced by its own copy and a move would then remove it)
                meter.sent += size
                continue
            if self._dst.exists(final):
                choice = self._decide(rel)
                if self._cancel.is_set():
                    return
                if choice == SKIP:
                    out.skipped += 1
                    meter.sent += size
                    continue
                if choice == KEEP_BOTH:
                    rel = free_name(self._dst, self._folder, rel)
                    final = self._dst.join(self._folder, rel)
                else:
                    replace = True
            tmp = final + PART
            base = meter.sent
            try:
                self._copy_one(path, rel, size, tmp, meter, index)
                self._dst.finish(tmp, final, replace)
                self._verified.add(path)
                out.done += 1
                out.bytes += size
            except TransferError as exc:
                self._discard(tmp)
                meter.sent = base + size
                if self._cancel.is_set():
                    return
                out.failed.append((rel, exc.key, exc.values))
                if exc.key == "xfer.err.lost":
                    out.lost = True
                    return
                if exc.key == "xfer.err.space":
                    out.no_space = True
                    return
            except Exception:
                if not self._cancel.is_set():
                    raise
                self._discard(tmp)                  # a cancel closed the reader or writer under the copy (an error that is not ours): the half file is still thrown away
                return
        meter.emit("", len(plan.files), "copy", force=True)

    def _discard(self, tmp: str):
        """Throw the half file away. A phone may still be finishing its last write when the pipe is cut, so it is removed again until it is really gone."""
        for _ in range(4):
            self._dst.remove(tmp)
            time.sleep(0.3)
            try:
                if not self._dst.exists(tmp):
                    return
            except TransferError:
                return

    def _copy_one(self, path, rel, size, tmp, meter, index):
        """Read the file in pieces, write each piece, keep the SHA-256 of what went through; then ask the destination for its own SHA-256."""
        h = hashlib.sha256()
        reader = self._src.open_read(path)
        try:
            writer = self._dst.open_write(tmp)               # (opening truncates a leftover of an earlier try: nothing to delete first)
        except BaseException:
            reader.abort()
            raise
        self._current = (reader, writer)
        got = 0
        base = meter.sent
        try:
            while True:
                block = reader.read(CHUNK)
                if self._cancel.is_set():
                    raise TransferError("xfer.err.cancel")
                if not block:
                    break
                writer.write(block)
                h.update(block)
                got += len(block)
                meter.sent = base + got
                meter.emit(rel, index, "copy")
            reader.close()
            writer.close()
        except BaseException:
            reader.abort()
            writer.abort()
            raise
        finally:
            self._current = None
        if got != size:
            raise TransferError("xfer.err.size")
        meter.sent = base + size
        meter.emit(rel, index, "verify", force=True)
        self._verify(tmp, h.hexdigest())

    def _verify(self, tmp: str, digest: str):
        """The destination's own SHA-256 against that of what was read. A phone may still be finishing the write when the pipe closes (its storage
        is slow to settle), so a mismatch is looked at again a few times before it counts as a failed check."""
        for attempt in range(6):
            if self._cancel.is_set():
                raise TransferError("xfer.err.cancel")
            try:
                if self._dst.sha256(tmp) == digest:
                    return
            except TransferError:
                pass
            time.sleep(0.25 * (attempt + 1))
        raise TransferError("xfer.err.verify")


class _Meter:
    """Bytes done so far, the speed over the last few seconds and what is left; reports at most a few times a second."""

    def __init__(self, job: TransferJob, plan: Plan, began: float):
        self._job, self._plan = job, plan
        self.sent = 0
        self._window: deque = deque([(began, 0)], maxlen=40)
        self._last = 0.0

    def emit(self, name: str, index: int, phase: str, force: bool = False):
        now = time.monotonic()
        if not force and now - self._last < 0.15:
            return
        self._last = now
        self._window.append((now, self.sent))
        t0, b0 = self._window[0]
        speed = (self.sent - b0) / (now - t0) if now - t0 > 0.3 else 0.0
        eta = (self._plan.total - self.sent) / speed if speed > 1 else -1
        self._job.progress.emit({"name": name, "done": self.sent, "total": self._plan.total, "speed": speed, "eta": eta,
                                 "phase": phase, "index": index, "count": len(self._plan.files)})


__all__ = ["TransferJob", "Plan", "Outcome", "make_plan", "REPLACE", "KEEP_BOTH", "SKIP", "hash_stream"]
