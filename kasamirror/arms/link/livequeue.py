# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Per-stream live H.264 queue. The recorder always receives the original access units."""
from collections import deque
from threading import Condition
from time import monotonic, perf_counter


MAX_AGE = 0.250                    # local seconds, also limit bursts by the sender's PTS span
MAX_BYTES = 8 << 20                # allow a large independent picture
MAX_PACKETS = 32
RETRY = 0.5
RECOVERY_S = 0.75                # allow decoder preroll after an IDR, never relax byte/count limits
START = b"\x00\x00\x01"


class LiveQueue:
    def __init__(self):
        self._ready = Condition()
        self._items = deque()
        self._bytes = 0
        self._sps = self._pps = b""
        self._waiting = False
        self._next_request = 0.0
        self._grace_until = 0.0
        self._await_output = False
        self._newest = 0.0
        self.epoch = self.skipped = self.peak_bytes = self.peak_depth = 0
        self.last_reset = 0.0
        self.last_wait_ms = 0.0
        self._closed = False

    def _headers(self, data):
        """Only examine the prefix up to the first slice. Never scan a normal slice body."""
        i = data.find(START, 0, 4)
        while i >= 0 and i + 3 < len(data):
            i += 3
            kind = data[i] & 31
            if 1 <= kind <= 5:
                return kind
            end = data.find(START, i)
            if kind in (7, 8):
                stop = len(data) if end < 0 else end
                unit = b"\0" + START + data[i:stop].rstrip(b"\0") if 1 < stop - i <= 65536 else b""
                if kind == 7:
                    if unit != self._sps:
                        self._pps = b""
                    self._sps = unit
                else:
                    self._pps = unit
            i = end
        return 0

    def _reset(self):
        self.skipped += len(self._items)
        self._items.clear()
        self._bytes = 0
        self._waiting = True
        self._await_output = False
        self._grace_until = 0.0
        self.epoch += 1
        self.last_reset = monotonic()
        self._ready.notify()

    def put(self, arrived, data, pts_us=None):
        with self._ready:
            if self._closed:
                return
            kind = self._headers(data)
            now = perf_counter()
            if kind:
                self._newest = arrived
            if not self._waiting:
                full = self._bytes + len(data) > MAX_BYTES or len(self._items) >= MAX_PACKETS
                if self._items and now >= self._grace_until:
                    oldest, _, first_pts, _ = self._items[0]
                    full |= arrived - oldest > MAX_AGE
                    if first_pts is not None and pts_us is not None and kind:
                        full |= pts_us - first_pts > MAX_AGE * 1e6
                if full:
                    self._reset()
            restart = self._waiting
            if restart:
                if (kind != 5 or not self._sps or not self._pps
                        or len(data) + len(self._sps) + len(self._pps) > MAX_BYTES):
                    self.skipped += 1
                    return
                data = self._sps + self._pps + data
                self._waiting = False
                self._grace_until = now + RECOVERY_S
            self._items.append((arrived, data, pts_us if kind else None, restart))
            self._bytes += len(data)
            self.peak_depth = max(self.peak_depth, len(self._items))
            self.peak_bytes = max(self.peak_bytes, self._bytes)
            self._ready.notify()

    def get(self):
        """None requests a sync frame on the decoder thread, never on the shared socket reader."""
        with self._ready:
            while not self._closed:
                now = perf_counter()
                if self._await_output and now >= self._grace_until:
                    self._reset()
                if self._items:
                    self.last_wait_ms = (now - self._items[0][0]) * 1000
                    # A lone final picture is not a backlog, however long the consumer slept.
                    if len(self._items) == 1 or self.last_wait_ms <= MAX_AGE * 1000 or now < self._grace_until:
                        arrived, data, _, restart = self._items.popleft()
                        self._bytes -= len(data)
                        if restart:
                            self._await_output = True
                            self._grace_until = now + RECOVERY_S
                        return arrived, data, self.epoch, restart
                    self._reset()
                if self._waiting and now >= self._next_request:
                    self._next_request = now + RETRY
                    return None
                deadline = self._next_request if self._waiting else self._grace_until if self._await_output else None
                self._ready.wait(max(0, deadline - now) if deadline is not None else None)
            return None

    def decoded(self, epoch):
        if self._await_output and epoch == self.epoch:
            self._await_output = False

    def failed_restart(self, epoch):
        with self._ready:
            if epoch == self.epoch and not self._closed:
                self._reset()

    def close(self):
        with self._ready:
            self._closed = True
            self._items.clear()
            self._bytes = 0
            self._ready.notify_all()

    def snapshot(self):
        with self._ready:
            age = (perf_counter() - self._items[0][0]) * 1000 if self._items else 0
            return dict(depth=len(self._items), queued_bytes=self._bytes, oldest_ms=age, newest=self._newest,
                        peak_depth=self.peak_depth, peak_bytes=self.peak_bytes, waiting=self._waiting,
                        resets=self.epoch, skipped=self.skipped, last_reset=self.last_reset, wait_ms=self.last_wait_ms)
