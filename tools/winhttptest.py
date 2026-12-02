# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""HTTPS through Windows' own WinHTTP (ADB-SERTIFIKA-01), without a phone:  python tools/winhttptest.py
  local server (this computer only): status errors, redirect rules, the size cap, the timeout, the refusal of every address that is not https (and not this computer)
  the internet (public servers; NOT RUN when it is unreachable): Google's real catalogue and the real download with its checksum, GitHub's API, and four servers with a BAD
    certificate (expired, wrong host name, self-signed, untrusted root) that Windows must refuse
  source: nothing turns certificate or host-name checking off, and no program code still opens https through Python's own ssl.
THIS CANNOT PROVE the fix on a freshly installed Windows (the reproduction of the missing root was done by removing it from Python's list): that acceptance stays open."""
import http.server
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kasamirror.arms.devices import adb_download as dl  # noqa: E402
from kasamirror.host import winhttp  # noqa: E402

fails, notrun = [], []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def skip(name, why):
    print(f"NOT RUN {name}  [{why}]", flush=True)
    notrun.append(name)


# ------------------------------------------------------------------ a local server
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        p = self.path
        if p == "/ok":
            body = b"hello"
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        elif p == "/404":
            self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers()
        elif p == "/500":
            self.send_response(500); self.send_header("Content-Length", "0"); self.end_headers()
        elif p == "/to-ok":
            self.send_response(302); self.send_header("Location", "/ok"); self.send_header("Content-Length", "0"); self.end_headers()
        elif p == "/to-elsewhere":
            self.send_response(302); self.send_header("Location", "http://example.com/x"); self.send_header("Content-Length", "0"); self.end_headers()
        elif p == "/loop":
            self.send_response(302); self.send_header("Location", "/loop"); self.send_header("Content-Length", "0"); self.end_headers()
        elif p == "/big":
            body = b"x" * 200_000
            self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        elif p == "/slow":
            time.sleep(6)
            try:
                self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
            except OSError:
                pass                                           # the client had given up by then, as the test wants
        else:
            self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers()


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"

r = winhttp.fetch(base + "/ok", timeout=5)
check("local server: a normal answer is read (status, headers, body)", r.status == 200 and r.data == b"hello" and r.headers.get("content-length") == "5")
for path, code in (("/404", 404), ("/500", 500)):
    try:
        winhttp.fetch(base + path, timeout=5); check(f"status {code} is an error", False)
    except winhttp.HttpStatusError as e:
        check(f"status {code} raises HttpStatusError with the code (an OSError)", e.code == code and isinstance(e, OSError))
try:
    winhttp.fetch(base + "/to-ok", timeout=5); check("a redirect is NOT followed unless the caller allows it", False)
except winhttp.HttpError as e:
    check("a redirect is NOT followed unless the caller allows it", "not allowed" in str(e), str(e))
r = winhttp.fetch(base + "/to-ok", timeout=5, accept_redirect=lambda a: a.startswith(base))
check("an allowed redirect is followed (and only to what the caller accepts)", r.status == 200 and r.data == b"hello")
asked = []
try:
    winhttp.fetch(base + "/to-elsewhere", timeout=5, accept_redirect=lambda a: asked.append(a) or True); check("a redirect to a plain http address elsewhere is refused", False)
except winhttp.HttpError as e:
    check("a redirect to a plain http address that is not this computer is refused BEFORE the caller is even asked", not asked and "only https" in str(e), str(e))
try:
    winhttp.fetch(base + "/loop", timeout=5, accept_redirect=lambda a: True); check("a redirect loop ends", False)
except winhttp.HttpError as e:
    check("a redirect loop ends after a few steps", "too many" in str(e), str(e))
try:
    winhttp.fetch(base + "/big", timeout=5, max_bytes=1000); check("the size cap is enforced", False)
except winhttp.TooLargeError:
    check("an answer larger than the cap is refused (TooLargeError)", True)
t0 = time.time()
try:
    winhttp.fetch(base + "/slow", timeout=2); check("a server that does not answer times out", False)
except TimeoutError:
    check("a server that does not answer raises TimeoutError in about the timeout", time.time() - t0 < 5, f"{time.time() - t0:.1f}s")
except OSError as e:
    check("a server that does not answer raises TimeoutError", False, str(e))
dead = socket.socket(); dead.bind(("127.0.0.1", 0)); port = dead.getsockname()[1]; dead.close()
try:
    winhttp.fetch(f"http://127.0.0.1:{port}/", timeout=3); check("a refused connection is an error", False)
except OSError as e:
    check("a refused connection is an OSError (the callers map it to 'network')", not isinstance(e, TimeoutError), str(e))
for bad in ("http://example.com/", "ftp://example.com/", "file:///C:/Windows/win.ini", "//example.com/", "https:///x", "javascript:1"):
    try:
        winhttp.fetch(bad, timeout=3); check(f"{bad!r} is refused", False)
    except OSError as e:
        check(f"{bad!r} is refused (only https, or http to this computer itself)", "only https" in str(e))
srv.shutdown()

# ------------------------------------------------------------------ the internet
def online() -> bool:
    try:
        socket.create_connection(("dl.google.com", 443), timeout=6).close()
        return True
    except OSError:
        return False


if not online():
    for n in ("Google catalogue", "real download", "GitHub API", "four bad certificates"):
        skip(n, "the internet (dl.google.com) is not reachable from here")
else:
    info = dl.fetch_catalogue()
    check("Google's real catalogue is read through Windows (the call that failed on a fresh Windows)", bool(info.revision) and info.sha1 and info.url.startswith("https://dl.google.com/"), f"platform-tools {info.revision}, {info.size} bytes")
    with tempfile.TemporaryDirectory(prefix="kasa-winhttp-") as folder:
        seen = []
        path = dl.install(info, Path(folder), progress=lambda d, t: seen.append((d, t)))
        check("the approved download works: SHA-1 of the catalogue matches, the archive unpacks, adb.exe is there (temporary folder, nothing else touched)", path.is_file() and path.name == "adb.exe", str(path.name))
        check("progress is reported against the size the catalogue promised", bool(seen) and seen[-1][1] == info.size and seen[-1][0] > 1_000_000, str(seen[-1]) if seen else "")
    try:
        r = winhttp.fetch("https://api.github.com/rate_limit", headers={"User-Agent": "KASA-Mirror-test", "Accept": "application/vnd.github+json"}, timeout=10)
        check("GitHub's API (the update check) is read through Windows", r.status == 200 and b"resources" in r.data)
    except OSError as e:
        check("GitHub's API is read through Windows", False, str(e))
    for host, reason in (("expired.badssl.com", "expired"), ("wrong.host.badssl.com", "host name"), ("self-signed.badssl.com", "not trusted"), ("untrusted-root.badssl.com", "not trusted")):
        reachable = False
        for _try in range(3):
            try:
                socket.create_connection((host, 443), timeout=10).close()
                reachable = True
                break
            except OSError:
                time.sleep(1)
        if not reachable:
            skip(f"bad certificate: {host}", "that test server is not reachable (3 tries)")
            continue
        for attempt in range(3):
            try:
                winhttp.fetch(f"https://{host}/", timeout=10)
                check(f"{host} (bad certificate) is REFUSED", False, "the request succeeded")
                break
            except TimeoutError:
                if attempt == 2:
                    skip(f"bad certificate: {host}", "the test server did not answer in time (3 tries): a timeout is not a certificate verdict")
                continue
            except OSError as e:
                check(f"{host} (bad certificate) is REFUSED by Windows' certificate check, with its reason", getattr(e, "winerror_code", 0) == winhttp.ERROR_SECURE_FAILURE and reason in str(e), str(e))
                break

# ------------------------------------------------------------------ the source
import ast  # noqa: E402
tree = ast.parse((ROOT / "kasamirror" / "host" / "winhttp.py").read_text(encoding="utf-8"))
doc_nodes = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
names = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name)] + [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)] + [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_nodes]
check("host/winhttp.py never sets a security flag or an 'ignore' option (no certificate or host-name error can be waved through)", not any("SECURITY_FLAG" in str(x).upper() or "IGNORE" in str(x).upper() for x in names), str([x for x in names if "SECURITY_FLAG" in str(x).upper() or "IGNORE" in str(x).upper()]))
program = {p: p.read_text(encoding="utf-8") for p in (ROOT / "kasamirror").rglob("*.py")}
bad = [str(p.relative_to(ROOT)) for p, t in program.items() if any(x in t for x in ("urlopen", "urllib.request", "CERT_NONE", "_create_unverified_context", "check_hostname = False", "verify=False", "ssl._"))]
check("no program code opens a web address through Python's ssl any more, and nothing anywhere turns verification off", not bad, str(bad))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", ("; NOT RUN: " + ", ".join(notrun)) if notrun else "")
sys.exit(1 if fails else 0)
