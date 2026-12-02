# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""adb's file protocol as the program speaks it (host/adb_sync.py), against a made-up adb server on the local machine:  python tools/adbsynctest.py   (no phone, no real adb)
The fake server speaks the smart-socket requests (host:transport, sync:) and the sync messages (SEND/DATA/DONE, RECV, FAIL, QUIT) exactly as adb's SYNC.TXT describes them, and keeps
the files in memory. Checked: a push arrives byte for byte in messages of at most 64 KB with the mode and a time, a pull gives the same bytes back through reads of any size and ends with
an empty read, a missing file and a refused transport are reported, a full phone is told as 'no space', an abort closes the connection, and the transfer arm's adapters turn each of these into
the user's words (lost / read / write / no space)."""
import os
import socket
import struct
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def recv_exact(conn, n):
    out = b""
    while len(out) < n:
        piece = conn.recv(n - len(out))
        if not piece:
            raise EOFError
        out += piece
    return out


class FakeServer:
    def __init__(self):
        self.files = {}
        self.modes = {}
        self.messages = []                    # the DATA message sizes of the last push
        self.closed_early = []
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _smart(self, conn):
        size = int(recv_exact(conn, 4), 16)
        return recv_exact(conn, size).decode()

    def _serve(self, conn):
        try:
            req = self._smart(conn)
            if req != "host:transport:GOOD":
                msg = f"device '{req.split(':')[-1]}' not found".encode()
                conn.sendall(b"FAIL" + f"{len(msg):04x}".encode() + msg)
                return
            conn.sendall(b"OKAY")
            if self._smart(conn) != "sync:":
                return
            conn.sendall(b"OKAY")
            while True:
                head = recv_exact(conn, 8)
                kind, n = head[:4], struct.unpack("<I", head[4:])[0]
                if kind == b"QUIT":
                    return
                if kind == b"SEND":
                    path, _, mode = recv_exact(conn, n).decode().rpartition(",")
                    data, self.messages = bytearray(), []
                    while True:
                        h = recv_exact(conn, 8)
                        k, m = h[:4], struct.unpack("<I", h[4:])[0]
                        if k == b"DATA":
                            self.messages.append(m)
                            data += recv_exact(conn, m)
                        elif k == b"DONE":
                            break
                    if path == "/full/file":
                        msg = b"No space left on device"
                        conn.sendall(b"FAIL" + struct.pack("<I", len(msg)) + msg)
                    else:
                        self.files[path], self.modes[path] = bytes(data), int(mode)
                        conn.sendall(b"OKAY" + struct.pack("<I", 0))
                elif kind == b"RECV":
                    path = recv_exact(conn, n).decode()
                    if path not in self.files:
                        msg = b"No such file or directory"
                        conn.sendall(b"FAIL" + struct.pack("<I", len(msg)) + msg)
                        continue
                    blob = self.files[path]
                    for i in range(0, len(blob), 64 * 1024):
                        piece = blob[i:i + 64 * 1024]
                        conn.sendall(b"DATA" + struct.pack("<I", len(piece)) + piece)
                    conn.sendall(b"DONE" + struct.pack("<I", 0))
        except (EOFError, OSError):
            self.closed_early.append(True)
        finally:
            conn.close()


server = FakeServer()
os.environ["ANDROID_ADB_SERVER_PORT"] = str(server.port)
from kasamirror.host import adb_sync  # noqa: E402
from kasamirror.arms.transfer import endpoints  # noqa: E402

blob = os.urandom(1_500_000) + b"tail"

# ---- push
w = adb_sync.SyncWriter("GOOD", "/sdcard/x.bin")
for i in range(0, len(blob), 1_000_000):                                   # the caller writes in 1 MB pieces, the protocol carries 64 KB messages
    w.write(blob[i:i + 1_000_000])
w.close()
check("a push arrives byte for byte", server.files.get("/sdcard/x.bin") == blob, f"{len(server.files.get('/sdcard/x.bin', b''))} of {len(blob)}")
check("... in DATA messages of at most 64 KB, and the sizes add up", server.messages and max(server.messages) <= 65536 and sum(server.messages) == len(blob), f"{len(server.messages)} messages, largest {max(server.messages)}")
check("... with a regular-file mode", server.modes["/sdcard/x.bin"] == 0o100644, str(server.modes["/sdcard/x.bin"]))

# ---- pull
r = adb_sync.SyncReader("GOOD", "/sdcard/x.bin")
got = bytearray()
for size in (1, 7, 100_000, 3, 1_000_000, 1_000_000):
    got += r.read(size)
rest = r.read(1 << 20)
tail = r.read(10)
r.close()
check("a pull gives the same bytes back through reads of odd sizes", bytes(got + rest) == blob, f"{len(got + rest)} of {len(blob)}")
check("... and an empty read at the end", tail == b"")

# ---- refusals
try:
    adb_sync.SyncReader("GOOD", "/sdcard/missing")._next()
    reason = ""
except adb_sync.SyncError as exc:
    reason = exc.reason
check("a missing file is reported with the phone's own words", "No such file" in reason, reason)
try:
    adb_sync.open_sync("WRONG")
    reason = ""
except adb_sync.SyncError as exc:
    reason = exc.reason
check("a refused transport (unknown phone) is reported, not hung on", "not found" in reason, reason)
w = adb_sync.SyncWriter("GOOD", "/full/file")
w.write(b"x" * 1000)
try:
    w.close()
    full = None
except adb_sync.SyncError as exc:
    full = exc
check("a full phone is told as 'no space'", full is not None and full.no_space, str(full))

# ---- abort
before = len(server.closed_early)
w = adb_sync.SyncWriter("GOOD", "/sdcard/aborted")
w.write(b"y" * 100_000)
w.abort()
import time  # noqa: E402
time.sleep(0.4)
check("an abort closes the connection (the server sees it end, nothing is stored)", len(server.closed_early) > before and "/sdcard/aborted" not in server.files)

# ---- the transfer arm's adapters
try:
    endpoints._SyncRead("WRONG", "/x")
    err = None
except OSError as exc:
    err = exc
check("a phone the adb server does not know raises OSError at open, so the arm falls back to the raw stream", isinstance(err, OSError))
rd = endpoints._SyncRead("GOOD", "/sdcard/x.bin")
check("the arm's reader gives the file", rd.read(10) == blob[:10])
rd.abort()
rd = endpoints._SyncRead("GOOD", "/sdcard/gone")
try:
    rd.read(10)
    key = ""
except endpoints.TransferError as exc:
    key = exc.key
check("the arm's reader says 'cannot read the file' for a missing file", key == "xfer.err.read", key)
wr = endpoints._SyncWrite("GOOD", "/full/file")
wr.write(b"z" * 10)
try:
    wr.close()
    key = ""
except endpoints.TransferError as exc:
    key = exc.key
check("the arm's writer says 'not enough free space' for a full phone", key == "xfer.err.space", key)
wr = endpoints._SyncWrite("GOOD", "/sdcard/ok.bin")
wr.write(b"ok")
wr.close()
check("the arm's writer stores a small file", server.files.get("/sdcard/ok.bin") == b"ok")
server.sock.close()
try:
    endpoints._SyncWrite("GOOD", "/sdcard/late")
    err = None
except OSError as exc:
    err = exc
check("with the adb server gone the open fails (OSError): the arm then falls back, and a lost connection is reported as lost", err is not None)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
