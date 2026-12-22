# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The language chosen in Setup reaches the program (KURULUM-DILI-01), with the REAL installer code in a throw-away Setup:  python tools/setuplangtest.py
A copy of packaging/installer.iss is compiled with an empty payload, another AppId, and the program's data folder moved into a temporary folder; it is run silently
(/LANG=...) and then the settings file there is read. The installed program, its registry entry and the real settings are not touched; no phone is involved.
  * a first install in German notes [language] setup=de; the 15 Setup languages note the program's 15 codes (checked through the table in the script)
  * an update in another Setup language keeps the earlier note; a language the user chose inside the program (explicit=true) is never replaced"""
import os
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PK = ROOT / "packaging"
INNO = next((c for c in (Path.home() / "AppData/Local/Programs/Inno Setup 6", Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Inno Setup 6") if (c / "ISCC.exe").exists()), None)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def section(text, name):
    m = re.search(rf"^\[{name}\]\n.*?(?=^\[|\Z)", text, re.M | re.S)
    return m.group(0) if m else ""


work = Path(tempfile.mkdtemp(prefix="kasa-setuplang-"))
data = work / "data"
text = (PK / "installer.iss").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
for name in ("Files", "Run", "Icons", "InstallDelete"):
    text = text.replace(section(text, name), "")
text = text.replace("..\\kasamirror", str(ROOT / "kasamirror")).replace("OutputDir=..\\build\\installer", f"OutputDir={work}")
text = re.sub(r"(function UserDataDir\(\): String;\nbegin\n)  Result := [^\n]*\n", lambda m: m.group(1) + f"  Result := '{data}';\n", text)
assert str(data) in text, "UserDataDir was not redirected"
# its uninstaller also removes the app's old download leftovers from the temporary folder: a test folder stands in, the user's own is never looked at
temp = work / "temp"
temp.mkdir()
assert text.count("RemoveTempDownloads(GetEnv('TEMP'));") == 1, "the temporary-folder cleanup changed: redirect it before running this test"
text = text.replace("RemoveTempDownloads(GetEnv('TEMP'));", f"RemoveTempDownloads('{temp}');")
assert "GetEnv('TEMP')" not in text, "the temporary folder is still read somewhere"
own_temp = dict(os.environ, TEMP=str(temp), TMP=str(temp))          # and Setup's and the uninstaller's own working copies go there too
text = re.sub(r"(AppId=)[^\n]*", lambda m: m.group(1) + "{{" + str(uuid.uuid4()).upper() + "}", text)
text = re.sub(r"DefaultDirName=[^\n]*", lambda m: f"DefaultDirName={work / 'app'}", text)
text = text.replace("UsePreviousAppDir=no\n", "")
tmp_iss = PK / "_setuplang_tmp.iss"
tmp_iss.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
try:
    r = subprocess.run([str(INNO / "ISCC.exe"), "/Q", str(tmp_iss)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("the throw-away Setup compiles", r.returncode == 0, (r.stdout + r.stderr)[-400:])
finally:
    tmp_iss.unlink(missing_ok=True)
exe = next(work.glob("KASA-Mirror-Setup*.exe"), None)
check("it was written", exe is not None)


def run(lang):
    return subprocess.run([str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LANG={lang}", f"/DIR={work / 'app'}", f"/LOG={work / 'setup.log'}"], capture_output=True, timeout=300, env=own_temp).returncode


def note():
    f = data / "settings.ini"
    if not f.exists():
        return None
    m = re.search(r"^\[language\]\n((?:[^\[\n][^\n]*\n)*)", f.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"), re.M)
    return dict(l.split("=", 1) for l in (m.group(1).strip().split("\n") if m else []) if "=" in l)


if exe is not None:
    check("first install in German: exit 0", run("german") == 0)
    check("the program's language note is de", (note() or {}).get("setup") == "de", str(note()))
    check("it is a note, not the user's own choice (explicit is not set)", "explicit" not in (note() or {}))
    check("an update in French keeps the earlier note (the existing preference is kept)", run("french") == 0 and (note() or {}).get("setup") == "de", str(note()))
    f = data / "settings.ini"
    f.write_text("[language]\nexplicit=true\ncode=tr\n", encoding="utf-8")
    check("a language the user chose inside the program is never replaced (Setup in Japanese)", run("japanese") == 0 and (note() or {}) == {"explicit": "true", "code": "tr"}, str(note()))
    f.unlink()
    check("first install in Arabic notes ar (right-to-left Setup too)", run("arabic") == 0 and (note() or {}).get("setup") == "ar", str(note()))
    f.unlink()
    check("an unsupported-Windows fallback is English: Setup in English notes en", run("english") == 0 and (note() or {}).get("setup") == "en", str(note()))
    unins = next((work / "app").glob("unins*.exe"), None)
    if unins:
        subprocess.run([str(unins), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], capture_output=True, timeout=120, env=own_temp)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
