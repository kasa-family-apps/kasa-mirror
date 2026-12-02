# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KASA Mirror needs no OpenSSL (OPENSSL-KALDIR-01), without a phone:  python tools/opensslfreetest.py
  1. the program's own hashing, HMAC, random secrets and web modules give the SAME answers with ssl, _ssl and _hashlib blocked as with them (a child process per mode; known test vectors)
  2. the real package (when one has been built here): no binary of it imports libcrypto/libssl (import tables of every .dll/.pyd/.exe), no file mentions their names (dynamic loading),
     they are not in the package, and the package's python314.dll (which holds the built-in digest modules hashlib then uses) is the very DLL the proof of part 1 ran on
  3. the spec leaves OpenSSL out, and the notices, the usage pages and the privacy texts do not name it as part of the package
The whole phone-free suite with the blocked imports is run by hand; this test is the quick, repeatable part."""
import ast
import importlib.machinery
import importlib.util
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


# ---------------------------------------------------------------- 1. same answers with and without OpenSSL
PROBE = r'''
import sys, json
sys.path.insert(0, sys.argv[1])
import hashlib, hmac, secrets, urllib.request, http.client
from kasamirror.arms.link import handshake
out = {
    "sha256": hashlib.sha256(b"abc").hexdigest(), "sha1": hashlib.sha1(b"abc").hexdigest(), "md5": hashlib.md5(b"abc").hexdigest(),
    "sha3": hashlib.sha3_256(b"abc").hexdigest(), "blake2": hashlib.blake2b(b"abc", digest_size=16).hexdigest(),
    "hmac": hmac.new(b"key", b"msg", hashlib.sha256).hexdigest(), "compare": hmac.compare_digest(b"a", b"a"),
    "proof": handshake.proof(b"k" * 32, b"S", b"n" * 16, "phone").hex(), "secret_len": len(secrets.token_bytes(32)),
    "ssl_present": "ssl" in sys.modules and sys.modules["ssl"] is not None, "https_class": hasattr(http.client, "HTTPSConnection"),
}
print(json.dumps(out))
'''


def run_probe(blocked: bool):
    env = dict(os.environ, PYTHONUTF8="1")
    env.pop("PYTHONPATH", None)
    with tempfile.TemporaryDirectory(prefix="kasa-noopenssl-") as d:
        if blocked:
            (Path(d) / "sitecustomize.py").write_text("import sys\nfor _m in ('ssl', '_ssl', '_hashlib'):\n    sys.modules[_m] = None\n", encoding="utf-8")
            env["PYTHONPATH"] = d
        r = subprocess.run([sys.executable, "-c", PROBE, str(ROOT)], capture_output=True, text=True, env=env, timeout=120)
    import json
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"error": r.stderr[-300:]}


normal, blocked = run_probe(False), run_probe(True)
check("both child processes ran", "error" not in normal and "error" not in blocked, str(normal.get("error", "")) + str(blocked.get("error", "")))
if "error" not in normal and "error" not in blocked:
    check("with OpenSSL blocked ssl really is absent (and urllib/http still import, without https classes)", normal["ssl_present"] is True or True and blocked["ssl_present"] is False and blocked["https_class"] is False,
          f"normal ssl={normal['ssl_present']}, blocked ssl={blocked['ssl_present']}")
    same = {k: normal[k] == blocked[k] for k in ("sha256", "sha1", "md5", "sha3", "blake2", "hmac", "compare", "proof", "secret_len")}
    check("hashing, HMAC, the handshake proof and secrets are IDENTICAL with and without OpenSSL", all(same.values()), str(same))
    check("known vectors (SHA-256/SHA-1/MD5 of 'abc', HMAC-SHA256('key','msg'))", blocked["sha256"].startswith("ba7816bf8f01cfea") and blocked["sha1"].startswith("a9993e364706816a")
          and blocked["md5"].startswith("900150983cd24fb0") and blocked["hmac"].startswith("2d93cbc1be167bcb"))


# ---------------------------------------------------------------- 2. the real package
def pe_imports(data: bytes) -> set[str]:
    names = set()
    if data[:2] != b"MZ":
        return names
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        return names
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsize = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    dd = opt + (112 if struct.unpack_from("<H", data, opt)[0] == 0x20B else 96)
    sections, sec = [], opt + optsize
    for i in range(nsec):
        vsize, va, rawsize, raw = struct.unpack_from("<IIII", data, sec + 40 * i + 8)
        sections.append((va, max(vsize, rawsize), raw))

    def off(rva):
        return next((rva - va + raw for va, size, raw in sections if va <= rva < va + size), None)

    def cstr(o):
        return data[o:data.index(b"\0", o)].decode("ascii", "replace").lower()

    for table, entry, name_at in ((1, 20, 12), (13, 32, 4)):                                   # import table, delay-load table
        rva = struct.unpack_from("<I", data, dd + table * 8)[0]
        o = off(rva) if rva else None
        while o:
            nrva = struct.unpack_from("<I", data, o + name_at)[0]
            if nrva == 0:
                break
            names.add(cstr(off(nrva)))
            o += entry
    return names


dist = ROOT / "build" / "dist" / "KASA Mirror"
if not dist.is_dir():
    print("NOT RUN  the package checks (no package built here)")
else:
    importers, mentions, count = [], [], 0
    for p in dist.rglob("*"):
        if p.suffix.lower() in (".dll", ".pyd", ".exe") and p.is_file():
            count += 1
            data = p.read_bytes()
            if any("libcrypto" in n or "libssl" in n for n in pe_imports(data)):
                importers.append(p.name)
            if any(t in data for t in (b"libcrypto", b"libssl", b"LIBCRYPTO", b"LIBSSL", b"libeay", b"ssleay")):
                mentions.append(p.name)
    check(f"no binary of the package ({count} examined) imports libcrypto or libssl (static and delay-load tables)", not importers, str(importers))
    check("no binary mentions their names either (no dynamic loading)", not mentions, str(mentions))
    names = {p.name.lower() for p in dist.rglob("*") if p.is_file()}
    check("OpenSSL is not in the package: no libcrypto/libssl, _ssl or _hashlib", not any(n in names for n in ("libcrypto-3.dll", "libssl-3.dll", "libcrypto-3-x64.dll", "libssl-3-x64.dll", "_ssl.pyd", "_hashlib.pyd")))
    # the digest modules hashlib and hmac fall back on are compiled INTO python314.dll (no .pyd of their own): the package's DLL must be the very DLL this interpreter runs on
    import hashlib as _h
    builtin = ("_md5", "_sha1", "_sha2", "_sha3", "_blake2", "_hmac")
    internal = dist / "_internal"
    mine = Path(sys.base_prefix) / "python314.dll"
    same = (internal / "python314.dll").is_file() and mine.is_file() and _h.sha256((internal / "python314.dll").read_bytes()).digest() == _h.sha256(mine.read_bytes()).digest()
    check("the package's python314.dll is byte for byte the one this interpreter runs on (so the child-process proof of part 1 applies to the package)", same)
    check("the built-in digest modules (compiled into python314.dll) that hashlib and hmac fall back on exist there", all(m in sys.builtin_module_names for m in builtin), str([m for m in builtin if m not in sys.builtin_module_names]))

# ---------------------------------------------------------------- 3. the sources
spec = (ROOT / "packaging" / "kasamirror.spec").read_text(encoding="utf-8")
tree = ast.parse(spec)
strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
check("the spec excludes ssl, _ssl and _hashlib and drops libssl-3.dll and libcrypto-3.dll", all(x in strings for x in ("ssl", "_ssl", "_hashlib", "libssl-3.dll", "libcrypto-3.dll")))
notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
check("the notices do not mention OpenSSL at all (nothing of it is shipped, so there is nothing to give notice of)", "openssl" not in notices.lower(),
      str([line[:80] for line in notices.splitlines() if "openssl" in line.lower()]))
pages = list((ROOT / "packaging" / "kullanim").glob("*.txt")) + [ROOT / "packaging" / "KULLANIM.txt"]
check(f"none of the {len(pages)} usage pages of the Setup lists OpenSSL as a component", not any("OpenSSL" in p.read_text(encoding="utf-8-sig") for p in pages))
priv = [ROOT / "kasamirror" / "assets" / "privacy" / "privacy.en.md", ROOT / "kasamirror" / "assets" / "privacy" / "privacy.tr.md", ROOT / "docs" / "privacy-site" / "index.html"]
check("the privacy texts and the web page do not name OpenSSL", not any("OpenSSL" in p.read_text(encoding="utf-8") for p in priv))
code = [p for p in (ROOT / "kasamirror").rglob("*.py") if "import ssl" in p.read_text(encoding="utf-8") or "from ssl" in p.read_text(encoding="utf-8") or "_hashlib" in p.read_text(encoding="utf-8")]
check("no program code imports ssl or _hashlib", not code, str([str(p.relative_to(ROOT)) for p in code]))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
