# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Licence and version bookkeeping:  python tools/licensetest.py
Every own source file carries the SPDX line, LICENSE is the GPL-3.0 text, NumPy is not a run-time dependency, and the version number has one
source (the derived files are rewritten from it correctly)."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "packaging"))
import version_tool as vt  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
own = [p for p in tracked if p.endswith((".py", ".java", ".ps1", ".iss", ".spec", ".sh"))]
missing = [p for p in own if "SPDX-License-Identifier: GPL-3.0-or-later" not in (ROOT / p).read_text(encoding="utf-8-sig")[:700]]
check(f"all {len(own)} own source files carry the GPL-3.0-or-later SPDX line (and the list of files is not empty: the test needs a git checkout)", not missing and len(own) > 100, str(missing[:3]))
lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
check("LICENSE is the GNU GPL version 3 text", "GNU GENERAL PUBLIC LICENSE" in lic and "Version 3, 29 June 2007" in lic and "END OF TERMS AND CONDITIONS" in lic)
check("the packaged licence folder has the same GPL text family", (ROOT / "licenses" / "GPL-3.0.txt").exists())
req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").lower()
check("NumPy is not a run-time dependency (only the measurement tools use it)", "numpy" not in req and "numpy" in dev)
imports = subprocess.run(["git", "grep", "-nE", r"^\s*(import numpy|from numpy)", "--", "kasamirror"], cwd=ROOT, capture_output=True, text=True).stdout
check("the program itself imports no NumPy", imports.strip() == "", imports[:80])
iss = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8-sig")
check("the Setup removes the old NumPy licence leftover, only that file", 'Name: "{app}\\licenses\\numpy-LICENSE.txt"' in iss and "InstallDelete" in iss)
notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
check("the notices do not list an avutil-61.dll in the top folder of the package (it is shipped once, in the ffmpeg folder)", "`_internal\avutil-61.dll`" not in notices and "(and `_internal\avutil-61.dll`)" not in notices)
check("no notice or licence file is shipped for an icon set the program does not contain, and the Setup removes the leftover of an earlier install",
      "Lucide" not in notices and "Feather" not in notices and not (ROOT / "licenses" / "Lucide-LICENSE.txt").exists() and 'Name: "{app}\\licenses\\Lucide-LICENSE.txt"' in iss)
check("the notices are English, name the GPL and do not list NumPy as shipped", "GPL-3.0-or-later" in notices and "Used only during development" in notices and "Üçüncü Taraf" not in notices)

v = vt.version()
check("the version is three plain numbers", bool(re.match(r"^\d+\.\d+\.\d+$", v)), v)
check("the MSIX version is the same number plus a last 0", vt.msix_version(v) == v + ".0", vt.msix_version(v))
check("a made-up 2.3.4 becomes 2.3.4.0 for MSIX; 0.9.1 is refused (Store majors start at 1)", vt.msix_version("2.3.4") == "2.3.4.0")
try:
    vt.msix_version("0.9.1")
    refused = False
except SystemExit:
    refused = True
check("0.9.1 refused for MSIX", refused)
vi = (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8-sig")
out = vt._version_info(vi, "2.3.4")
check("file properties follow a new number (both forms)", "filevers=(2, 3, 4, 0)" in out and "'FileVersion', '2.3.4'" in out and "'ProductVersion', '2.3.4'" in out)
check("installer default and information page first line follow a new number", '#define AppVersion "2.3.4"' in vt._iss(iss, "2.3.4") and vt._first_line("KASA Mirror 1.0.0\nx", "2.3.4").startswith("KASA Mirror 2.3.4\n"))
ps = (ROOT / "packaging" / "msix" / "build_msix.ps1").read_text(encoding="utf-8-sig")
check("MSIX default follows a new number", "[string]$Version = '2.3.4.0'" in vt._msix(ps, "2.3.4"))
r = subprocess.run([sys.executable, str(ROOT / "packaging" / "version_tool.py"), "--check"], capture_output=True, text=True)
check("today every derived file agrees with __version__", r.returncode == 0, r.stdout.strip()[:100])
b = (ROOT / "packaging" / "build_installer.ps1").read_text(encoding="utf-8-sig")
check("the Setup build passes the one version to Inno Setup", "/DAppVersion=$version" in b and "version_tool.py --write" in b)
check("both package builds write the source stamp (version and commit) next to the package", "version_tool.py --stamp" in b and "version_tool.py --stamp" in ps)
import tempfile  # noqa: E402
_a, _b = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
(_a / "SOURCE.txt").write_text("1.1.0 abc\n", encoding="utf-8")
(_b / "SOURCE.txt").write_text("1.1.0 abc\n", encoding="utf-8")
check("two packages of one version and one committed source match", vt.same_source(_a, _b) is None)
(_b / "SOURCE.txt").write_text("1.1.0 abd\n", encoding="utf-8")
check("another commit, a missing stamp or uncommitted changes never match", vt.same_source(_a, _b) is not None and vt.same_source(_a, Path(tempfile.mkdtemp())) is not None
      and (_a / "SOURCE.txt").write_text("1.1.0 abc+dirty\n", encoding="utf-8") is not None and (_b / "SOURCE.txt").write_text("1.1.0 abc+dirty\n", encoding="utf-8") is not None and vt.same_source(_a, _b) is not None)

# ---- the public export check really catches what it must (made-up bad files in a temp folder), and passes a clean one
import tempfile  # noqa: E402
sys.path.insert(0, str(ROOT / "tools"))
import export_source as ex  # noqa: E402

tmp = Path(tempfile.mkdtemp())
BS = chr(92)
bad = {"a.py": "p = 'C:" + BS + "Users" + BS + "someone'",
       "b.py": "t = 'ghp_" + "a" * 30 + "'",
       "c.md": "write to someone.else" + "@gmail.com",
       "d.txt": "-----BEGIN RSA " + "PRIVATE KEY-----",
       "e.py": "password = '" + "hunter2hunter2'"}
good = {"ok.py": "print(1)", "ok.md": "contact kasafamilyapps@gmail.com"}
chosen = {}
for name, body in {**bad, **good}.items():
    (tmp / name).write_text(body, encoding="utf-8")
    chosen[name] = tmp / name
found, _ = ex.scan(chosen)
hit = {f.split(":")[0] for f in found}
check("the export check refuses a user path, a token, a stranger's e-mail, a key block and a literal password", hit == set(bad), str(sorted(hit)))
check("the export check lets a clean file and the approved contact through", not ({"ok.py", "ok.md"} & hit))
# the two known look-alikes pass only where they are and as they are written: elsewhere, changed, or with a stranger's address beside them, the check still stops
AT = "@"
dll = "  external 'GetFileAttributesW" + AT + "kernel32.dll stdcall';"
url = '    "x": "https://user' + AT + 'dl.google.com/android/repository/a.zip",'
stranger = " someone.else" + AT + "gmail.com"


def findings_of(rel, body):
    f = tmp / "probe.txt"
    f.write_text(body, encoding="utf-8")
    return ex.scan({rel: f.with_name("probe.txt")})[0] if rel.endswith((".iss", ".py", ".md", ".txt")) else None


check("export check: the two look-alikes pass in their own file", not findings_of("packaging/uninstall_data.iss", dll) and not findings_of("tools/adbsecuritytest.py", url))
check("export check: the same texts are still refused in any other file", bool(findings_of("packaging/other.iss", dll)) and bool(findings_of("tools/other.py", url)) and bool(findings_of("tools/adbsecuritytest.py", dll)) and bool(findings_of("packaging/uninstall_data.iss", url)))
check("export check: a stranger's address on the same line, or elsewhere in those files, is still refused",
      all(any("someone.else" in x for x in findings_of(rel, body)) for rel, body in (("packaging/uninstall_data.iss", dll + stranger), ("tools/adbsecuritytest.py", url + stranger), ("packaging/uninstall_data.iss", dll + "\n;" + stranger))))
check("export check: a changed look-alike is refused", bool(findings_of("packaging/uninstall_data.iss", dll.replace("kernel32", "gmail"))) and bool(findings_of("tools/adbsecuritytest.py", url.replace("/a.zip", "/b.zip"))))
check("export check: a user path on such a line is still refused", bool(findings_of("packaging/uninstall_data.iss", dll + " C:" + BS + "Users" + BS + "someone")))
check("the export never picks private documents, builds, keys or recordings", not any(ex.allowed(x) for x in ["README.md", "AGENTS.md", "KASA_MIRROR_PRIVATE_NOTES.md", "build/x.exe", "server/kasamirror-server.jar", "tools/ui_x.png", "a.pfx", "docs/RAPOR.md"]))
check("the export picks the program, the phone helper and the licences", all(ex.allowed(x) for x in ["kasamirror/ports.py", "server/src/dev/kasamirror/server/Server.java", "licenses/GPL-3.0.txt", "LICENSE", "THIRD_PARTY_NOTICES.md"]))
# ---- the Python runtime's incorporated components, HACL*, R8/D8 and the abridged disclaimers (LISANS-DENETIM-04)
import re as _re2  # noqa: E402
import zipfile as _zip  # noqa: E402
_pyl = (ROOT / "licenses" / "Python-bundled-components.txt").read_text(encoding="utf-8")
_r8 = (ROOT / "licenses" / "R8-LICENSE.txt").read_text(encoding="utf-8")
check("HACL*: the complete MIT text with the copyright lines of the files CPython ships, and the upstream revision CPython records, are in licenses/",
      "Copyright (c) 2016-2022 INRIA, CMU and Microsoft Corporation" in _pyl and "Copyright (c) 2022-2023 HACL* Contributors" in _pyl and "8ba599b2f6c9701b3dc961db895b0856a2210f76" in _pyl
      and "IN NO EVENT SHALL THE" in _pyl and "THE SOFTWARE IS PROVIDED \"AS IS\"" in _pyl)
check("the notices name HACL* with its MIT licence, and do NOT call the Python runtime's built-in hash code PSF-licensed",
      "**HACL\\***" in notices and "HACL*, built into `python314.dll`, MIT licence" in notices and "HACL*, part of the Python runtime, PSF licence" not in notices)
check("the licences of the libraries the official Python 3.14.7 build is made with (bzip2, libffi, mpdecimal, xz, zlib-ng, zstd, Expat) are in licenses/ and the notices send there, not to the PSF file",
      all(t in _pyl for t in ("bzip2 / libbzip2 1.0.8", "libffi", "libmpdec", "XZ Utils 5.2.5", "zlib-ng 2.2.4", "Zstandard (zstd) 1.5.7", "expat", "Mersenne Twister", "SipHash24", "mimalloc", "Unicode Character Database"))
      and "details in the Python licence document" not in notices and "Python-bundled-components.txt" in notices)
check("the Python version in the notices and the licence file is the one of the interpreter the package is built with", sys.version.split()[0] == "3.14.7" and "3.14.7" in notices and "823f032" in notices and "tags/v3.14.7:823f032" in _pyl)
_dex = _zip.ZipFile(ROOT / "server" / "kasamirror-server.jar").read("classes.dex")
_marker = _re2.search(rb'~~D8\{[^}]*"sha-1":"([0-9a-f]{40})"[^}]*"version":"([^"]+)"', _dex)
check("R8/D8: the version and commit D8 recorded inside the shipped DEX are the ones the notices and the R8 licence file name",
      _marker is not None and _marker.group(2).decode() in notices and _marker.group(1).decode() in notices and _marker.group(1).decode() in _r8 and _marker.group(2).decode() in _r8,
      f"{_marker.group(2).decode()} {_marker.group(1).decode()[:10]}" if _marker else "no marker")
check("R8: the complete, unchanged licence text (copyright line, the three conditions and the WHOLE disclaimer) is in licenses/, and the notices no longer carry a shortened copy",
      "Copyright (c) 2016, the R8 project authors." in _r8 and "Neither the name of Google Inc." in _r8 and "EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE." in _r8 and "THIS SOFTWARE IS PROVIDED \"AS IS\"\u2026" not in notices
      and "THIS SOFTWARE IS PROVIDED \"AS IS\"…" not in notices)
_types = set(_re2.findall(rb"Lcom/android/tools/r8/[A-Za-z0-9/$_]+;", _dex))
check("R8: the only R8 class in the DEX is the one the notices name", _types == {b"Lcom/android/tools/r8/annotations/LambdaMethod;"} and "com.android.tools.r8.annotations.LambdaMethod" in notices, str(_types))
check("no notice or licence text ends in an ellipsis where a licence's disclaimer should continue", not _re2.search(r'(?i)DISCLAIMER[^.\n]{0,40}…|AS IS"…|as-is", without any express or implied warranty; the origin', notices))
check("the notices point to the complete texts of libpng and zlib instead of a paraphrase, and those texts hold the whole disclaimer",
      "libpng section" in notices and "zlib section" in notices and "this software is provided 'as-is', without any express or implied" in (ROOT / "licenses" / "Qt-third-party-licenses.txt").read_text(encoding="utf-8").lower()
      and 'the png reference library is supplied "as is"' in (ROOT / "licenses" / "Qt-third-party-licenses.txt").read_text(encoding="utf-8").lower())

# ---- the real package (when one has been built here): what is inside is what the notices say
import re as _re  # noqa: E402
dist = ROOT / "build" / "dist" / "KASA Mirror"
if dist.is_dir():
    internal = dist / "_internal"
    names = {p.name.lower() for p in internal.rglob("*") if p.is_file()}
    low = notices.lower()
    shipped = {"qt6core.dll": "qt", "avcodec-63.dll": "ffmpeg", "python314.dll": "python", "vcruntime140.dll": "visual c++", "libffi-8.dll": "libffi",
               "pyexpat.pyd": "expat", "_bz2.pyd": "bzip2", "_lzma.pyd": "lzma", "_zstd.pyd": "zstd", "_decimal.pyd": "mpdecimal"}
    unnamed = [f for f, key in shipped.items() if f in names and key not in low]
    check("every library the package really contains is named in the notices", not unnamed, str(unnamed))
    check("no image plugin that nothing reads is shipped (WebP): fewer third-party parts, smaller package", "qwebp.dll" not in names)
    check("FFmpeg's avutil is in the package once (the program loads it from the ffmpeg folder), not twice", not (internal / "avutil-61.dll").exists() and (internal / "ffmpeg" / "avutil-61.dll").exists())
    check("Qt's network library and the SVG image/icon plugins are not shipped (nothing uses them; their Public Suffix List data therefore needs no notice)",
          not any(n in names for n in ("qt6network.dll", "qtnetwork.pyd", "qsvg.dll", "qsvgicon.dll")), str(sorted(n for n in names if "network" in n or "qsvg" in n)))
    qt_file = (ROOT / "licenses" / "Qt-bundled-components.txt").read_text(encoding="utf-8")
    check("the notices FreeType (credit sentence with the year and the 'based in part on the work of the FreeType Team' disclaimer), HarfBuzz (the two paragraphs) and PCRE2 (BSD text and exemption) require are in licenses/",
          "copyright (c) 2026 The FreeType Project" in qt_file and "based in part on the work of the FreeType Team" in qt_file and "IN NO EVENT SHALL THE COPYRIGHT HOLDER BE LIABLE" in qt_file
          and "Redistributions in binary form must reproduce" in qt_file and "EXEMPTION FOR BINARY LIBRARY-LIKE PACKAGES" in qt_file)
    qt3 = (ROOT / "licenses" / "Qt-third-party-licenses.txt").read_text(encoding="utf-8")
    check("the official licence texts of libpng, zlib, FreeType (FTL, BDF, PCF), double-conversion, MD4C, Pixman, TinyCBOR, Imlib2, and the ICC profile are in licenses/",
          all(t.lower() in qt3.lower() for t in ("PNG Reference Library License version 2", "zlib License", "The FreeType Project LICENSE", "double-conversion", "MD4C", "Pixman", "TinyCBOR", "Imlib2 License",
                                  "International Color Consortium", "Adobe Glyph List", "Vulkan Memory Allocator", "D3D12 Memory Allocator")))
    check("the licence file is in the package folder of the installer source", (ROOT / "licenses" / "Qt-bundled-components.txt").exists() and "licenses\\*" in (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8-sig"))
    core, gui = (internal / "PySide6" / "Qt6Core.dll").read_bytes(), (internal / "PySide6" / "Qt6Gui.dll").read_bytes()
    found = {"freetype": b"Freetype" in gui or b"FreeType" in gui, "harfbuzz": b"harfbuzz" in gui.lower(), "pcre2": b"pcre2" in core.lower(), "libpng": b"libpng warning" in gui, "zlib": bool(_re.search(rb"inflate [\d.]+ Copyright", (dist / "KASA Mirror.exe").read_bytes()))}
    check("the components found inside Qt are named with their licence in the notices (FreeType credit sentence, HarfBuzz, PCRE2, libpng, zlib)",
          all(found.values()) and "copyright © 2026 the freetype project" in low and "harfbuzz" in low and "pcre2" in low and "libpng licence" in low and "zlib licence" in low, str(found))
    check("OpenSSL is not in the package (no libcrypto/libssl, no _ssl/_hashlib), and the notices say so instead of listing it", not any(n in names for n in ("libcrypto-3.dll", "libssl-3.dll", "_ssl.pyd", "_hashlib.pyd"))
          and all("not" in line.lower() for line in notices.splitlines() if "openssl" in line.lower()), str(sorted(n for n in names if "ssl" in n or "crypto" in n or "hashlib" in n)))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
