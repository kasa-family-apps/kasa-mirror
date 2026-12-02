# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Connection security of the phone-side server, tested with real attacker-style connections.

Each test starts its own server on the phone with a token the 'attacker' does not know, then talks to
the forwarded port the way an unauthorised program on the PC would.
"""
import os
import secrets
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb  # noqa: E402
from kasamirror.arms.link.server_launcher import REMOTE_JAR, server_jar  # noqa: E402
from kasamirror.arms.link.handshake import authenticate, proof as _proof  # noqa: E402

serial = sys.argv[1]
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'OK    ' if ok else 'FAILED'} {name}  {detail}")


class Server:
    def __init__(self, token: bytes | None):
        self.name = "km_" + secrets.token_hex(8)
        self.token = token
        self.log = []
        self.proc = adb.popen(["shell", f"CLASSPATH={REMOTE_JAR}", "app_process", "/", "dev.kasamirror.server.Server",
                               f"socket={self.name}", "max_fps=30"], serial, stdin=True)
        if token is not None:
            self.proc.stdin.write(token.hex() + "\n")
            self.proc.stdin.flush()
        self.proc.stdin.close()
        self.ready = threading.Event()
        threading.Thread(target=self._read, daemon=True).start()
        self.port = None
        if token is not None:
            assert self.ready.wait(15), "server did not become ready: " + str(self.log)
            self.port = int(adb.run(["forward", "tcp:0", f"localabstract:{self.name}"], serial).stdout.strip())

    def _read(self):
        for line in self.proc.stdout:
            line = line.rstrip()
            self.log.append(line)
            if "KM_READY" in line:
                self.ready.set()

    def connect(self, timeout=8):
        return socket.create_connection(("127.0.0.1", self.port), timeout=timeout)

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
        if self.port:
            adb.run(["forward", "--remove", f"tcp:{self.port}"], serial, timeout=5)

    def exited(self, within):
        t = time.time() + within
        while time.time() < t:
            if self.proc.poll() is not None:
                return True
            time.sleep(0.1)
        return False


def recv_all(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return buf
        buf += chunk
    return buf


def legit(server: Server):
    s = server.connect()
    authenticate(s, server.token, server.name)
    name = recv_all(s, 64).rstrip(b"\0").decode()
    first = recv_all(s, 1)
    return s, name, first


adb.run(["push", str(server_jar()), REMOTE_JAR], serial)
good = secrets.token_bytes(32)

# 1) the normal case still works
srv = Server(good)
s, model, first = legit(srv)
check("legitimate client authenticates and gets the stream", first == b"\x01", f"device {model!r}, first message type {first!r}")
auth_lines = [l for l in srv.log if "KM_AUTH" in l]
check("server checked the peer's Android user (uid)", bool(auth_lines), auth_lines[0] if auth_lines else "")
ps = adb.run(["shell", "ps -A -o USER,ARGS | grep kasamirror.server"], serial).stdout
check("token is not on the command line (ps shows only the socket name)", good.hex() not in ps and srv.name in ps,
      ps.strip().splitlines()[0][:110] if ps.strip() else "no ps line")
s.close()
srv.stop()

# 2) no token at all: the server refuses to start
srv = Server(None)
t0 = time.time()
check("server started without a token exits by itself", srv.exited(15), f"after {time.time() - t0:.1f} s, log: {srv.log[:2]}")
srv.stop()

# 3) wrong secrets, then the right client still gets in
srv = Server(good)
a = srv.connect()
magic, nonce = recv_all(a, 4), recv_all(a, 16)
a.sendall(os.urandom(32))
ack = recv_all(a, 1)
check("random answer is refused", ack == b"\x00", f"ack {ack!r}")
check("refused connection gets no data and is closed", recv_all(a, 1) == b"")
a.close()

b = srv.connect()
magic, nonce = recv_all(b, 4), recv_all(b, 16)
b.sendall(_proof(secrets.token_bytes(32), b"C", nonce, srv.name))
check("answer computed with a wrong token is refused", recv_all(b, 1) == b"\x00")
b.close()

c1 = srv.connect()
m1, n1 = recv_all(c1, 4), recv_all(c1, 16)
stolen = _proof(good, b"C", n1, srv.name)            # a valid answer, but for the first challenge only
c1.close()
c2 = srv.connect()
m2, n2 = recv_all(c2, 4), recv_all(c2, 16)
c2.sendall(stolen)
check("an old valid answer replayed on a new connection is refused", n1 != n2 and recv_all(c2, 1) == b"\x00")
c2.close()

d = srv.connect()
recv_all(d, 20)
d.sendall(os.urandom(1000))
check("1000 bytes of garbage are refused", recv_all(d, 1) in (b"\x00", b""))
d.close()
s, model, first = legit(srv)
check("after all those attacks the legitimate client still connects", first == b"\x01", f"refusals logged: {sum('KM_REJECT #' in l for l in srv.log)}")
s.close()
srv.stop()

# 4) a silent connection cannot block the door for long
srv = Server(good)
silent = srv.connect()
t0 = time.time()
s, model, first = legit(srv)
waited = time.time() - t0
check("silent connection holds the door only for the timeout", first == b"\x01" and waited < 9, f"legitimate client waited {waited:.1f} s")
silent.close()
s.close()
srv.stop()

# 5) too many refused attempts: the server shuts itself down
srv = Server(good)
for i in range(20):
    x = srv.connect()
    recv_all(x, 20)
    x.sendall(os.urandom(32))
    recv_all(x, 1)
    x.close()
check("after 20 refused attempts the server exits", srv.exited(8), f"log tail: {srv.log[-1:]}")
try:
    late = srv.connect(timeout=3)          # adb's PC-side listener may still accept, but nothing answers
    late.settimeout(3)
    check("and nothing answers any more (no challenge, no data)", recv_all(late, 4) == b"")
    late.close()
except OSError:
    check("and nothing answers any more (no challenge, no data)", True)
srv.stop()

# 6) the real client class, end to end
from PySide6.QtCore import QCoreApplication  # noqa: E402
from kasamirror.arms.link import PhoneLink  # noqa: E402

app = QCoreApplication([])
session = PhoneLink(serial, max_fps=30)
stopped = []
session.stopped.connect(stopped.append)
session.start()
t = time.time() + 6
frames = None
while time.time() < t and frames is None:
    app.processEvents()
    frames = session.take_frame()
    time.sleep(0.02)
check("PhoneLink (real client) streams with authentication", frames is not None and not stopped,
      f"first frame {frames.native_w}x{frames.native_h}" if frames else f"stopped: {stopped}")
check("its server log shows the authenticated peer", any("KM_AUTH" in l for l in session.server_log), str(list(session.server_log)[:1]))
session.stop()
app.processEvents()
time.sleep(0.3)

print("\nALL OK" if all(results) else f"\n{results.count(False)} FAILED")
