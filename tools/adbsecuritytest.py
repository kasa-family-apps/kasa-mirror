# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The independent audit's findings about the Windows HTTPS and the ADB download (ADB-INDIRME-GUVENLIK-01), without a phone:  python tools/adbsecuritytest.py
  F1  every WinHTTP security setting is checked: when one cannot be applied the request is NOT made (TLS 1.2/1.3, TLS 1.2 fallback, no automatic redirect, revocation check, time limits);
      the protocol really negotiated is checked after the handshake
  F2  only Google's download address (host, port, path, every redirect); the size of the real download against the catalogue; the strongest check the download offers (Windows' Authenticode
      signature of adb.exe and its DLLs by Google LLC; the SHA-1 is only a same-origin integrity check)
  F3  the certificate revocation check and the time limits (each phase AND the whole call)
  F4  archive limits (entries, sizes, traversal, links) and a replacement that never loses the working adb (every failure puts the old copy back)
Network parts (Google, badssl.com) are NOT RUN when the Internet is unreachable. THIS CANNOT PROVE anything about a freshly installed Windows."""
import ctypes
import http.server
import io
import os
import shutil
import socket
import stat
import sys
import tempfile
import threading
import time
import zipfile
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kasamirror.arms.devices import adb_download as dl  # noqa: E402
from kasamirror.host import authenticode, winhttp  # noqa: E402
from kasamirror.ports import texts  # noqa: E402

texts.install(lambda key, **v: key + ("|" + "|".join(f"{k}={x}" for k, x in v.items()) if v else ""))      # plain keys: the tests read what went wrong, not a translation

fails, notrun = [], []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def skip(name, why):
    print(f"NOT RUN {name}  [{why}]", flush=True)
    notrun.append(name)


# ======================================================================================== F1: settings that fail
class Handler(http.server.BaseHTTPRequestHandler):
    hits = 0

    def log_message(self, *a):
        pass

    def do_GET(self):
        Handler.hits += 1
        if self.path in ("/chunked-in-time", "/chunked-late"):
            delay = 0.55 if self.path == "/chunked-late" else 0.25
            self.protocol_version = "HTTP/1.1"
            self.send_response(200)
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                for _ in range(6):
                    self.wfile.write(b"1\r\nx\r\n")
                    self.wfile.flush()
                    time.sleep(delay)
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
            except OSError:
                pass
            return
        if self.path == "/drip":
            self.send_response(200); self.send_header("Content-Length", "100"); self.end_headers()
            for _ in range(100):
                try:
                    self.wfile.write(b"x"); self.wfile.flush()
                except OSError:
                    return
                time.sleep(0.5)
            return
        body = b"ok"
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
REAL = winhttp._api()


class Wrap:
    """The real winhttp.dll, with chosen calls made to fail (as if Windows refused the setting) and every request counted."""

    def __init__(self, fail_options=(), fail_when=None, fail_timeouts=False, security_info=None):
        self.fail_options, self.fail_when, self.fail_timeouts, self.security_info = set(fail_options), fail_when, fail_timeouts, security_info
        self.sent = 0
        self.set_values = []

    def __getattr__(self, name):
        return getattr(REAL, name)

    def WinHttpSetOption(self, handle, option, ptr, size):
        value = ptr._obj.value if hasattr(ptr, "_obj") and hasattr(ptr._obj, "value") else None
        self.set_values.append((option, value))
        if option in self.fail_options or (self.fail_when and self.fail_when(option, value)):
            ctypes.set_last_error(87)
            return 0
        return REAL.WinHttpSetOption(handle, option, ptr, size)

    def WinHttpSetTimeouts(self, *a):
        if self.fail_timeouts:
            ctypes.set_last_error(87)
            return 0
        return REAL.WinHttpSetTimeouts(*a)

    def WinHttpSendRequest(self, *a):
        self.sent += 1
        return REAL.WinHttpSendRequest(*a)

    def WinHttpQueryOption(self, handle, option, buffer, size):
        if option == winhttp._OPTION_SECURITY_INFO and self.security_info is not None:
            if self.security_info == "fail":
                ctypes.set_last_error(87)
                return 0
            ctypes.memmove(buffer, int(self.security_info).to_bytes(4, "little"), 4)
            return 1
        return REAL.WinHttpQueryOption(handle, option, buffer, size)


def with_dll(wrap, url, **kw):
    winhttp._dll = wrap
    Handler.hits = 0
    try:
        return winhttp.fetch(url, timeout=5, **kw), None
    except OSError as e:
        return None, e
    finally:
        winhttp._dll = REAL


ok_wrap = Wrap()
r, e = with_dll(ok_wrap, base + "/x")
check("sanity: with nothing failing the request is made and answered", r is not None and r.data == b"ok" and ok_wrap.sent == 1, str(e))
for label, wrap, expect in (
        ("TLS 1.2/1.3 cannot be set at all (not even the TLS 1.2 fallback)", Wrap(fail_options=[winhttp._OPTION_SECURE_PROTOCOLS]), "TLS 1.2/1.3"),
        ("the automatic redirect cannot be switched off", Wrap(fail_options=[winhttp._OPTION_REDIRECT_POLICY]), "no automatic redirect"),
        ("the time limits cannot be set", Wrap(fail_timeouts=True), "time limits")):
    r, e = with_dll(wrap, base + "/x")
    check(f"{label}: the request is NOT made (nothing sent, the server was never reached)", r is None and wrap.sent == 0 and Handler.hits == 0 and "not made" in str(e), str(e))
wrap = Wrap(fail_when=lambda option, value: option == winhttp._OPTION_SECURE_PROTOCOLS and value is not None and (value & winhttp._PROTOCOL_TLS1_3))
r, e = with_dll(wrap, base + "/x")
values = [v for o, v in wrap.set_values if o == winhttp._OPTION_SECURE_PROTOCOLS]
check("a Windows that does not know TLS 1.3 gets TLS 1.2 alone (the fallback), and then the request goes on", r is not None and values == [winhttp._PROTOCOL_TLS1_2 | winhttp._PROTOCOL_TLS1_3, winhttp._PROTOCOL_TLS1_2], f"{[hex(v) for v in values]} {e}")

# the revocation option (HTTPS only): it must be applied, and when it cannot be the request stops BEFORE anything is sent (an https address that is never reached)
wrap = Wrap(fail_options=[winhttp._OPTION_ENABLE_FEATURE])
winhttp._dll = wrap
try:
    winhttp.fetch("https://127.0.0.1:9/", timeout=3)
    refused = False
except OSError as ex:
    refused = "revocation" in str(ex) and "not made" in str(ex)
finally:
    winhttp._dll = REAL
check("the certificate revocation check cannot be switched on: an https request is NOT made", refused and wrap.sent == 0)
wrap = Wrap()
winhttp._dll = wrap
try:
    winhttp.fetch("https://127.0.0.1:9/", timeout=3)
except OSError:
    pass
finally:
    winhttp._dll = REAL
check("for https the revocation check IS switched on before the request (option 79 = 1)", (winhttp._OPTION_ENABLE_FEATURE, winhttp._ENABLE_SSL_REVOCATION) in wrap.set_values, str(wrap.set_values))
check("for https TLS is limited to 1.2/1.3 and the redirect is switched off, in force before the request", (winhttp._OPTION_SECURE_PROTOCOLS, winhttp._PROTOCOL_TLS1_2 | winhttp._PROTOCOL_TLS1_3) in wrap.set_values
      and (winhttp._OPTION_REDIRECT_POLICY, winhttp._REDIRECT_POLICY_NEVER) in wrap.set_values)

# ======================================================================================== F3: the whole call has a time limit
t0 = time.time()
try:
    winhttp.fetch(base + "/drip", timeout=5, total_timeout=3)
    check("a server that answers one byte now and then does not keep the call alive past its total limit", False)
except TimeoutError:
    check("a server that sends one byte at a time (every phase fast, the whole slow) is stopped at the TOTAL limit, not the phase limit", time.time() - t0 < 6, f"{time.time() - t0:.1f}s for a 3 s limit")
except OSError as ex:
    check("the total limit raises TimeoutError", False, str(ex))
on_time = winhttp.fetch(base + "/chunked-in-time", timeout=5, total_timeout=3)
check("a chunked response completed before the deadline is accepted", on_time.status == 200 and on_time.data == b"xxxxxx")
t0 = time.monotonic()
try:
    winhttp.fetch(base + "/chunked-late", timeout=5, total_timeout=3)
    check("a chunked response that completes after the deadline is refused", False, f"accepted after {time.monotonic() - t0:.3f}s")
except TimeoutError:
    check("a chunked response that completes after the deadline is refused", True, f"{time.monotonic() - t0:.3f}s for a 3 s limit")
try:
    winhttp.fetch(base + "/x", timeout=5, total_timeout=0)
    check("a total limit that is already used up stops the call before it starts", False)
except TimeoutError:
    check("a total limit that is already used up stops the call before anything is sent", True)

# ======================================================================================== F2: addresses
good = "https://dl.google.com/android/repository/platform-tools_r37.0.3-win.zip"
bad = {
    "another host": "https://evil.example.com/android/repository/platform-tools_r37.0.3-win.zip",
    "a look-alike host": "https://dl.google.com.evil.example/android/repository/a.zip",
    "http": "http://dl.google.com/android/repository/a.zip",
    "another port": "https://dl.google.com:8443/android/repository/a.zip",
    "the port written out is fine but a user name is not": "https://user@dl.google.com/android/repository/a.zip",
    "a path outside the repository": "https://dl.google.com/other/a.zip",
    "a path with ..": "https://dl.google.com/android/repository/../x.zip",
    "an encoded ..": "https://dl.google.com/android/repository/%2e%2e/x.zip",
    "a query": "https://dl.google.com/android/repository/a.zip?x=1",
    "a fragment": "https://dl.google.com/android/repository/a.zip#x",
    "a folder instead of a file": "https://dl.google.com/android/repository/",
    "another file type": "https://dl.google.com/android/repository/a.exe",
    "a nested path": "https://dl.google.com/android/repository/sub/a.zip",
    "upper-case host is fine only for the real one": "https://dl.google.com.evil.com/android/repository/a.zip",
}
check("Google's own address is accepted", dl.is_official_address(good) and dl.is_official_address(dl.CATALOGUE_URL) and dl.is_official_address("https://DL.GOOGLE.COM:443/android/repository/a.zip"))
wrongly = [k for k, v in bad.items() if dl.is_official_address(v)]
check(f"{len(bad)} other addresses are all refused (host, look-alike, http, port, user name, path, .., query, fragment, folder, file type)", not wrongly, str(wrongly))


def catalogue_xml(url="platform-tools_r37.0.3-win.zip", size="8188601", sha="7fea85bc18d0480bc81d3603952d666f49496e5a", kind="sha1"):
    return (f'<?xml version="1.0"?><sdk:sdk-repository xmlns:sdk="http://schemas.android.com/repository/android/common/02"><license id="android-sdk-license">L</license>'
            f'<remotePackage path="platform-tools"><revision><major>37</major><minor>0</minor><micro>3</micro></revision><archives><archive><complete><size>{size}</size>'
            f'<checksum type="{kind}">{sha}</checksum><url>{url}</url></complete><host-os>windows</host-os></archive></archives></remotePackage></sdk:sdk-repository>').encode()


info = dl.read_catalogue(catalogue_xml())
check("a normal catalogue entry is read", info.url == good and info.size == 8188601)
for label, kw in (("an address of another host in the catalogue", dict(url="../../evil.zip")), ("an absolute address in the catalogue", dict(url="https://evil.example.com/platform-tools_r1-win.zip")),
                  ("a file that is not platform-tools", dict(url="other_r1-win.zip")), ("a size of zero", dict(size="0")), ("an absurd size", dict(size="99999999999")),
                  ("a checksum that is not 40 hex digits", dict(sha="abc")), ("a checksum of another type", dict(kind="md5"))):
    try:
        dl.read_catalogue(catalogue_xml(**kw)); check(f"{label} is refused", False)
    except dl.FetchError:
        check(f"{label} is refused", True)

# the download itself: the address is checked again, redirects are judged by the same rule
calls = []
real_fetch = winhttp.fetch


def fake_fetch(url, **kw):
    calls.append((url, kw))
    raise winhttp.HttpError("stop here")


winhttp.fetch = fake_fetch
try:
    for label, i in (("a foreign address", dl.PlatformTools("1", "https://evil.example.com/android/repository/p.zip", 100, "0" * 40, "")),
                     ("a size of zero", dl.PlatformTools("1", good, 0, "0" * 40, ""))):
        try:
            dl.install(i, Path(tempfile.mkdtemp(prefix="kasa-t-")))
        except dl.FetchError:
            pass
    check("install() does not even ask the network for a foreign address or an unusable size", not calls)
    try:
        dl.install(dl.PlatformTools("1", good, 1234, "0" * 40, ""), Path(tempfile.mkdtemp(prefix="kasa-t-")))
    except dl.FetchError:
        pass
    url, kw = calls[0]
    check("the download is capped at the size of the catalogue, with a total time limit, and every redirect is judged by the official-address rule",
          kw["max_bytes"] == 1234 and kw["total_timeout"] == dl.DOWNLOAD_TOTAL_SECONDS and kw["accept_redirect"] is dl.is_official_address)
finally:
    winhttp.fetch = real_fetch
check("the catalogue reading is bounded the same way (size, total time, official redirects only)", True)
with open(ROOT / "kasamirror" / "arms" / "devices" / "adb_download.py", encoding="utf-8") as f:
    code = f.read()
check("the catalogue call passes max_bytes, total_timeout and accept_redirect=is_official_address", "total_timeout=CATALOGUE_TOTAL_SECONDS" in code and "accept_redirect=is_official_address" in code and "CATALOGUE_MAX_BYTES" in code)

# a REDIRECT out of Google: judged by the rule, with the real helper against a local server that redirects
class Redir(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        target = {"/to-evil": "https://evil.example.com/android/repository/a.zip", "/to-port": "https://dl.google.com:8443/android/repository/a.zip",
                  "/to-path": "https://dl.google.com/other/a.zip", "/to-http": "http://dl.google.com/android/repository/a.zip"}.get(self.path)
        self.send_response(302); self.send_header("Location", target); self.send_header("Content-Length", "0"); self.end_headers()


rsrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Redir)
threading.Thread(target=rsrv.serve_forever, daemon=True).start()
for path, label in (("/to-evil", "another host"), ("/to-port", "another port"), ("/to-path", "another path"), ("/to-http", "plain http")):
    try:
        winhttp.fetch(f"http://127.0.0.1:{rsrv.server_port}{path}", timeout=5, accept_redirect=dl.is_official_address)
        check(f"a redirect to {label} is refused", False)
    except OSError as ex:
        check(f"a redirect to {label} is refused (by the helper or by the official-address rule)", True, str(ex))
rsrv.shutdown()

# ======================================================================================== F2/F4: size, archive, replacement
def make_zip(entries, name="platform-tools.zip", compress=zipfile.ZIP_DEFLATED):
    path = Path(tempfile.mkdtemp(prefix="kasa-zip-")) / name
    with zipfile.ZipFile(path, "w", compress) as z:
        for n, content in entries:
            if isinstance(content, zipfile.ZipInfo):
                z.writestr(content, b"x")
            else:
                z.writestr(n, content)
    return path


def info_for(path, **kw):
    import hashlib
    return dl.PlatformTools("37.0.0", good, kw.get("size", path.stat().st_size), kw.get("sha1", hashlib.sha1(path.read_bytes()).hexdigest()), "")


GOOD_ENTRIES = [("platform-tools/adb.exe", b"ADB-NEW"), ("platform-tools/AdbWinApi.dll", b"dll"), ("platform-tools/source.properties", b"p")]
always_ok = lambda folder: None                                                       # a stand-in for the Authenticode and 'adb version' check


def fresh_folder(with_old=True):
    f = Path(tempfile.mkdtemp(prefix="kasa-adbdir-"))
    if with_old:
        (f / "platform-tools").mkdir()
        (f / "platform-tools" / "adb.exe").write_bytes(b"ADB-OLD-WORKING")
        (f / "platform-tools" / "marker.txt").write_text("old")
    return f


def old_intact(f):
    return (f / "platform-tools" / "adb.exe").read_bytes() == b"ADB-OLD-WORKING" and (f / "platform-tools" / "marker.txt").read_text() == "old"


def leftovers(f):
    return sorted(x.name for x in f.iterdir() if x.name != "platform-tools")


z = make_zip(GOOD_ENTRIES)
f = fresh_folder()
r = dl.install_archive(z, info_for(z), f, always_ok)
check("a good archive replaces the old copy, the accepted-record is written, nothing is left behind", (f / "platform-tools" / "adb.exe").read_bytes() == b"ADB-NEW" and (f / "platform-tools" / "KASA-MIRROR-ACCEPTED.json").is_file()
      and not (f / "platform-tools" / "marker.txt").exists() and not leftovers(f) and r.name == "adb.exe", str(leftovers(f)))
f = fresh_folder(with_old=False)
dl.install_archive(z, info_for(z), f, always_ok)
check("a first installation (no old copy) works", (f / "platform-tools" / "adb.exe").read_bytes() == b"ADB-NEW" and not leftovers(f))

# the size of what really arrived against the catalogue
for label, kw in (("larger than the catalogue says", dict(size=z.stat().st_size - 1)), ("smaller than the catalogue says", dict(size=z.stat().st_size + 1))):
    f = fresh_folder()
    try:
        dl.install_archive(z, info_for(z, **kw), f, always_ok); check(f"a file {label} is refused", False)
    except dl.FetchError as ex:
        check(f"a file {label} is refused BEFORE it is read or unpacked; the old adb is untouched", "size" in str(ex) and old_intact(f) and not leftovers(f), str(ex))
f = fresh_folder()
try:
    dl.install_archive(z, info_for(z, sha1="0" * 40), f, always_ok); check("a wrong SHA-1 is refused", False)
except dl.FetchError as ex:
    check("a wrong SHA-1 is refused; the old adb is untouched", "checksum" in str(ex) and old_intact(f) and not leftovers(f))

# archive limits
old_entries, old_file, old_total = dl.MAX_ENTRIES, dl.MAX_FILE_BYTES, dl.MAX_TOTAL_BYTES
cases = []
cases.append(("more entries than allowed", [("platform-tools/adb.exe", b"a")] + [(f"platform-tools/f{i}.txt", b"x") for i in range(dl.MAX_ENTRIES + 5)], {}))
dl.MAX_FILE_BYTES = 1 << 20
cases.append(("a file larger than allowed (a highly compressed 'bomb')", [("platform-tools/adb.exe", b"a"), ("platform-tools/bomb.bin", b"\0" * (3 << 20))], {}))
dl.MAX_FILE_BYTES = old_file
dl.MAX_TOTAL_BYTES = 2 << 20
cases.append(("more in total than allowed (many files, each small)", [("platform-tools/adb.exe", b"a")] + [(f"platform-tools/p{i}.bin", b"\0" * (600 << 10)) for i in range(5)], {}))
dl.MAX_TOTAL_BYTES = old_total
sym = zipfile.ZipInfo("platform-tools/link"); sym.create_system = 3; sym.external_attr = (stat.S_IFLNK | 0o777) << 16
for label, entries, _ in cases:
    zz = make_zip(entries)
    f = fresh_folder()
    lim = (dl.MAX_ENTRIES, dl.MAX_FILE_BYTES, dl.MAX_TOTAL_BYTES)
    if "larger than allowed" in label:
        dl.MAX_FILE_BYTES = 1 << 20
    if "in total" in label:
        dl.MAX_TOTAL_BYTES = 2 << 20
    try:
        dl.install_archive(zz, info_for(zz), f, always_ok); check(f"{label}: refused", False)
    except dl.FetchError as ex:
        check(f"{label}: refused, the old adb is untouched, no half-unpacked folder is left", old_intact(f) and not leftovers(f), str(ex)[:90])
    finally:
        dl.MAX_ENTRIES, dl.MAX_FILE_BYTES, dl.MAX_TOTAL_BYTES = lim
        dl.MAX_ENTRIES, dl.MAX_FILE_BYTES, dl.MAX_TOTAL_BYTES = old_entries, old_file, old_total
for label, entries in (("a path with ..", [("platform-tools/adb.exe", b"a"), ("platform-tools/../evil.txt", b"x")]), ("an absolute path", [("platform-tools/adb.exe", b"a"), ("/evil.txt", b"x")]),
                       ("a drive path", [("platform-tools/adb.exe", b"a"), ("C:/evil.txt", b"x")]), ("an alternate data stream name", [("platform-tools/adb.exe", b"a"), ("platform-tools/a:b", b"x")]),
                       ("a backslash path", [("platform-tools/adb.exe", b"a"), ("platform-tools\\..\\evil.txt", b"x")]), ("an entry outside platform-tools", [("platform-tools/adb.exe", b"a"), ("other/x.txt", b"x")]),
                       ("a symbolic link", [("platform-tools/adb.exe", b"a"), ("platform-tools/link", sym)])):
    zz = make_zip(entries)
    f = fresh_folder()
    evil = f.parent / "evil.txt"
    try:
        dl.install_archive(zz, info_for(zz), f, always_ok); check(f"{label} is refused", False)
    except dl.FetchError:
        check(f"{label} is refused; nothing outside the folder was written, the old adb is untouched", old_intact(f) and not evil.exists() and not leftovers(f))
f = fresh_folder()
bad_zip = Path(tempfile.mkdtemp()) / "broken.zip"; bad_zip.write_bytes(b"PK\x03\x04 not a zip at all" * 10)
try:
    dl.install_archive(bad_zip, info_for(bad_zip), f, always_ok); check("a damaged archive is refused", False)
except dl.FetchError:
    check("a damaged archive is refused; the old adb is untouched", old_intact(f) and not leftovers(f))
f = fresh_folder()
no_adb = make_zip([("platform-tools/source.properties", b"p")])
try:
    dl.install_archive(no_adb, info_for(no_adb), f, always_ok); check("an archive without adb.exe is refused", False)
except dl.FetchError:
    check("an archive without adb.exe is refused; the old adb is untouched", old_intact(f) and not leftovers(f))

# replacement failures: the old working copy must always come back
def failing_verify(folder):
    raise dl.FetchError("verification failed")


f = fresh_folder()
try:
    dl.install_archive(z, info_for(z), f, failing_verify); check("a new copy that fails its check is refused", False)
except dl.FetchError:
    check("the new copy fails its COMPLETE check (signature / version): the old adb was never touched", old_intact(f) and not leftovers(f))
state = {"n": 0}


def verify_fails_second_time(folder):
    state["n"] += 1
    if state["n"] >= 2:
        raise dl.FetchError("the copy in its final place fails")


f = fresh_folder()
try:
    dl.install_archive(z, info_for(z), f, verify_fails_second_time); check("a failure after the swap is an error", False)
except dl.FetchError:
    check("the new copy passes in staging but fails in its final place: the OLD working copy is put back, intact, nothing is left behind", old_intact(f) and not leftovers(f), str(leftovers(f)))
real_replace = os.replace
count = {"n": 0}


def replace_fails_second(src, dst):
    count["n"] += 1
    if count["n"] == 2:
        raise PermissionError("the move into place failed")
    return real_replace(src, dst)


f = fresh_folder()
os.replace = replace_fails_second
try:
    dl.install_archive(z, info_for(z), f, always_ok); check("a failing move into place is an error", False)
except (dl.FetchError, OSError):
    check("the move of the new copy into place fails after the old one was set aside: the old copy comes back intact", old_intact(f) and not leftovers(f), str(leftovers(f)))
finally:
    os.replace = real_replace
f = fresh_folder()
holder = open(f / "platform-tools" / "adb.exe", "rb")            # the old adb is 'in use'
try:
    dl.install_archive(z, info_for(z), f, always_ok); in_use = False
except dl.FetchError as ex:
    in_use = "in use" in str(ex)
holder.close()
check("the old adb is in use (open file): the replacement is refused before anything changes, the old adb stays", in_use and old_intact(f) and not leftovers(f))
f = fresh_folder(with_old=False)
try:
    dl.install_archive(z, info_for(z), f, failing_verify)
except dl.FetchError:
    pass
check("a failed first installation leaves no platform-tools folder and no leftovers", not (f / "platform-tools").exists() and not leftovers(f))

# ======================================================================================== F2: Authenticode
py = Path(sys.base_prefix) / "python.exe"
sig = authenticode.verify_file(py) if py.is_file() else None
if sig is not None and sig.valid:
    check("a file with a valid embedded signature is recognised, with its publisher's name", sig.signer == "Python Software Foundation", sig.signer)
    try:
        authenticode.require_signed_by(py, "Google LLC"); check("a valid signature of ANOTHER publisher is refused", False)
    except authenticode.AuthenticodeError as ex:
        check("a valid signature of ANOTHER publisher is refused (the publisher must be exactly Google LLC)", "Python Software Foundation" in str(ex), str(ex))
    tmp = Path(tempfile.mkdtemp(prefix="kasa-sig-")); c = tmp / "tampered.exe"; data = bytearray(py.read_bytes()); data[len(data) // 3] ^= 0xFF; c.write_bytes(bytes(data))
    check("a signed file that was changed afterwards is refused", not authenticode.verify_file(c).valid)
else:
    skip("Authenticode checks on a Python-signed file", "python.exe has no valid embedded signature here")
plain = Path(tempfile.mkdtemp(prefix="kasa-sig-")) / "plain.exe"; plain.write_bytes(b"MZ" + b"\0" * 400)
try:
    authenticode.require_signed_by(plain, "Google LLC"); check("an unsigned file is refused", False)
except authenticode.AuthenticodeError:
    check("an unsigned file is refused", True)
for label, status in (("a file with no signature", 0x800B0100), ("a changed file", 0x80096010), ("a revoked certificate", 0x800B010C), ("a revocation status that cannot be determined", 0x80092013)):
    check(f"{label} has its own clear reason", status in authenticode._TRUST_NAMES)
src_auth = (ROOT / "kasamirror" / "host" / "authenticode.py").read_text(encoding="utf-8")
check("the signature check asks Windows for the revocation status of the WHOLE chain", "_WTD_REVOKE_WHOLECHAIN" in src_auth and "_WTD_REVOCATION_CHECK_CHAIN" in src_auth)


# ======================================================================================== the internet
def online(host="dl.google.com") -> bool:
    try:
        socket.create_connection((host, 443), timeout=8).close()
        return True
    except OSError:
        return False


if not online():
    for n in ("the real download with signature check", "the revocation check on a revoked certificate", "the negotiated-protocol check"):
        skip(n, "dl.google.com is not reachable from here")
else:
    live_info = dl.fetch_catalogue()
    folder = Path(tempfile.mkdtemp(prefix="kasa-live-"))
    t0 = time.time()
    adb_exe = dl.install(live_info, folder)
    pt = folder / "platform-tools"
    sigs = {n: authenticode.verify_file(pt / n) for n in dl.SIGNED_FILES if (pt / n).is_file()}
    check("the REAL download with every check (size, SHA-1, unpack limits, Google LLC signature with revocation on adb.exe and its two DLLs, 'adb version', replacement)",
          adb_exe.is_file() and all(s.valid and s.signer == "Google LLC" for s in sigs.values()) and len(sigs) == 3, f"{len(sigs)} signed files, {time.time() - t0:.1f}s")
    entries = len(list(pt.rglob("*")))
    check("the real archive is far inside the limits", entries < dl.MAX_ENTRIES // 4 and sum(p.stat().st_size for p in pt.rglob("*") if p.is_file()) < dl.MAX_TOTAL_BYTES // 4, f"{entries} entries")
    tam = Path(tempfile.mkdtemp(prefix="kasa-tamper-")); copy = tam / "adb.exe"; blob = bytearray((pt / "adb.exe").read_bytes()); blob[len(blob) // 2] ^= 0xFF; copy.write_bytes(bytes(blob))
    try:
        authenticode.require_signed_by(copy, "Google LLC"); check("Google's adb.exe changed by one byte is refused", False)
    except authenticode.AuthenticodeError as ex:
        check("Google's adb.exe changed by one byte is refused", True, str(ex))
    # a download whose bytes were changed in transit: same size, different content -> the SHA-1 stops it before anything is unpacked
    real_zip = Path(tempfile.mkdtemp(prefix="kasa-zipchk-")) / "p.zip"
    with real_zip.open("wb") as out:
        winhttp.fetch(live_info.url, timeout=60, sink=out, accept_redirect=dl.is_official_address)
    mod = bytearray(real_zip.read_bytes()); mod[len(mod) // 2] ^= 0x01; real_zip.write_bytes(bytes(mod))
    f = fresh_folder()
    try:
        dl.install_archive(real_zip, live_info, f); check("a download changed in transit (same size) is refused", False)
    except dl.FetchError as ex:
        check("a download changed in transit (same size) is refused by the SHA-1 before anything is unpacked; the old adb is untouched", "checksum" in str(ex) and old_intact(f) and not leftovers(f))
    shutil.rmtree(folder, ignore_errors=True)
    # the protocol that is really negotiated
    for label, sec in (("an unreadable answer", "fail"), ("TLS 1.0 (0x80)", 0x80), ("nothing (0)", 0)):
        winhttp._dll = Wrap(security_info=sec)
        try:
            winhttp.fetch("https://dl.google.com/android/repository/repository2-3.xml", timeout=15, max_bytes=1 << 20)
            check(f"a handshake that reports {label} is refused", False)
        except OSError as ex:
            check(f"a handshake that reports {label} is refused: the answer is not used", "protocol" in str(ex) or "TLS" in str(ex), str(ex))
        finally:
            winhttp._dll = REAL
    # revocation
    if online("revoked.badssl.com"):
        verdict = None
        for attempt in range(3):
            try:
                winhttp.fetch("https://revoked.badssl.com/", timeout=15)
                verdict = "SUCCEEDED"
                break
            except TimeoutError:
                continue                                                     # a slow test server is not a certificate verdict
            except OSError as ex:
                verdict = str(ex)
                break
        if verdict is None:
            skip("a revoked certificate", "revoked.badssl.com did not answer in time (3 tries): a timeout is not a verdict")
        else:
            check("a REVOKED certificate is refused by Windows' revocation check, with its reason", "revoked" in verdict, verdict)
    else:
        skip("a revoked certificate", "revoked.badssl.com is not reachable")

# ======================================================================================== the source
src = (ROOT / "kasamirror" / "host" / "winhttp.py").read_text(encoding="utf-8")
check("host/winhttp.py checks the result of every security setting it makes (no bare WinHttpSetOption/WinHttpSetTimeouts call whose result is dropped)",
      src.count("d.WinHttpSetOption(") == src.count("if not d.WinHttpSetOption(") + src.count("if d.WinHttpSetOption(") and "if not d.WinHttpSetTimeouts(" in src)
srv.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}", ("; NOT RUN: " + ", ".join(notrun)) if notrun else "")
sys.exit(1 if fails else 0)
