# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""APK-KURULUM-01, without phones:  python tools/nophone.py apkinstalltest
An APK dropped on a phone's picture is read (package, version, name: compared with Android's own aapt2 where it is installed), the question is shown with the target phone and the app, nothing is
installed before the answer, the result is told and the app can be opened when it worked; the plain file copy stays (the window offers it, several or mixed files stay an ordinary copy). adb is
a stand-in here: the installation, the version question and the opening are replaced by recorders, and the parsing of adb's answers is checked on its own text. No real phone, no real install."""
import glob
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from types import SimpleNamespace

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-apk-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _rig import Rig  # noqa: E402

from kasamirror.arms.apkinstall import ApkInstallArm, installer, read_apk  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.ports import Device, tr  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, brain = rig.app, rig.brain
brain.workspace.apply_look(app)


def pause(s=0.15):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


# ================================================================================================ reading the file
samples = glob.glob(os.path.expanduser(r"~\AppData\Local\Android\Sdk\emulator\resources\skins\*\user\*\*.apk"))
sample = samples[0] if samples else None
if sample:
    info = read_apk(sample)
    aapt2 = sorted(glob.glob(os.path.expanduser(r"~\AppData\Local\Android\Sdk\build-tools\*\aapt2.exe")))
    ok = info is not None and info.package and info.version_code >= 1 and info.size == os.path.getsize(sample)
    if aapt2:
        out = subprocess.run([aapt2[-1], "dump", "badging", sample], capture_output=True, text=True).stdout
        ok = ok and f"name='{info.package}'" in out and f"versionName='{info.version_name}'" in out and f"minSdkVersion:'{info.min_sdk}'" in out
    check("a real APK is read: package, version, oldest Android, size" + (" (same as aapt2)" if aapt2 else ""), ok, str(info))
else:
    print("NOT RUN  no sample APK on this computer")
tmp = Path(tempfile.mkdtemp(prefix="kasa-apkfiles-"))
(tmp / "x.apk").write_bytes(b"not a zip")
with zipfile.ZipFile(tmp / "empty.apk", "w") as z:
    z.writestr("classes.dex", b"dex")
with zipfile.ZipFile(tmp / "bad.apk", "w") as z:
    z.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00garbage-manifest")
check("a file that is not an APK, an archive without a manifest and a broken manifest give nothing (and no error)", read_apk(str(tmp / "x.apk")) is None and read_apk(str(tmp / "empty.apk")) is None
      and read_apk(str(tmp / "bad.apk")) is None and read_apk(str(tmp / "missing.apk")) is None)
check("what is taken as an APK drop: ONE .apk file from this computer, nothing else", ApkInstallArm.is_apk_drop("pc", ["a/b.APK"]) and not ApkInstallArm.is_apk_drop("pc", ["a.apk", "b.apk"])
      and not ApkInstallArm.is_apk_drop("pc", ["a.apk", "b.txt"]) and not ApkInstallArm.is_apk_drop("SERIAL", ["a.apk"]) and not ApkInstallArm.is_apk_drop("pc", ["a.txt"]))

# ================================================================================================ what adb says
runs = []


class FakeAdb:
    """adb.run answers from a script; nothing real is started."""
    AdbNotFound = FileNotFoundError

    def __init__(self):
        self.answers = []
        self.shell = ""

    def run(self, args, serial=None, timeout=20):
        runs.append((args, serial))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return SimpleNamespace(stdout=a[0], stderr=a[1] if len(a) > 2 else "", returncode=a[-1])

    def shell_output(self, command, serial, timeout):
        runs.append((["shell", *command], serial))
        return self.shell


fake = FakeAdb()
installer.adb = fake
fake.answers = [("Performing Streamed Install\nSuccess\n", 0)]
check("`adb install -r` is what runs (never -d, never an uninstall); Success is a success", installer.install("S1", "a.apk") == (True, "") and runs[-1] == (["install", "-r", "a.apk"], "S1"))
fake.answers = [("Performing Streamed Install\nadb: failed to install a.apk: Failure [INSTALL_FAILED_USER_RESTRICTED: Install canceled by user]\n", 1)]
check("Android's refusal is returned with its code", installer.install("S1", "a.apk") == (False, "INSTALL_FAILED_USER_RESTRICTED"))
fake.answers = [subprocess.TimeoutExpired("adb", 1)]
check("a timeout is told as such (never as a success)", installer.install("S1", "a.apk") == (False, "TIMEOUT"))
fake.answers = [("", 1)]
check("silence is 'no answer'", installer.install("S1", "a.apk") == (False, "NO_ANSWER"))
check("no command of the program removes or downgrades an app", all("uninstall" not in a and "-d" not in a for a, _s in runs))
fake.shell = "Packages:\n  Package [com.x.app] (abc):\n    versionCode=7\n    versionName=2.5.1\n"
check("the version the phone has is read (an update is told as such)", installer.installed_version("S1", "com.x.app") == "2.5.1")
fake.shell = "Unable to find package: com.x.app"
check("an app the phone does not have is None", installer.installed_version("S1", "com.x.app") is None)
fake.answers = [("Events injected: 1\n## Network stats: elapsed time=3ms\n", 0), ("monkey aborted\n", 252)]
check("opening the app: one launcher event; a failure is told", installer.open_app("S1", "com.x.app") and not installer.open_app("S1", "com.x.app")
      and runs[-1][0][:5] == ["shell", "monkey", "-p", "com.x.app", "-c"])

# ================================================================================================ the window and the flow (installer functions replaced by recorders)
calls = []
state = {"installed": None, "result": (True, ""), "open": True}


def f_version(serial, package):
    calls.append(("version", serial, package))
    return state["installed"]


def f_install(serial, path):
    calls.append(("install", serial, path))
    return state["result"]


def f_open(serial, package):
    calls.append(("open", serial, package))
    return state["open"]


installer.installed_version, installer.install, installer.open_app = f_version, f_install, f_open
copied = []
arm = ApkInstallArm()
apk = sample or str(tmp / "x.apk")
if sample:
    opened = arm.offer("S1", "Galaxy S22 Ultra", apk, lambda: copied.append("copy"))
    dlg = arm._dialogs.get("S1")
    pause(0.2)
    check("the question is shown for that phone and that app, with the phone's name, the package, the version and the size", opened and dlg is not None and dlg.isVisible()
          and "Galaxy S22 Ultra" in dlg.heading.text() and read_apk(apk).package in dlg._values["package"].text() and dlg._values["version"].text() and dlg._values["size"].text())
    check("NOTHING is installed before the answer (only the version was asked)", not [c for c in calls if c[0] == "install"] and not copied)
    check("a second drop on the same phone while its window is open starts nothing new", arm.offer("S1", "Galaxy S22 Ultra", apk, lambda: None) and len(arm._dialogs) == 1)
    dlg.install.click()
    pause(0.5)
    check("'Kur' installs on THAT phone, that file; the progress is shown and the result says it worked", ("install", "S1", apk) in calls and dlg.result.isVisible() and dlg.open.isVisible(), str(calls))
    dlg.open.click()
    pause(0.4)
    check("'Uygulamayı aç' opens that package on that phone and closes the window", ("open", "S1", read_apk(apk).package) in calls and "S1" not in arm._dialogs)
    # failure
    calls.clear()
    state["result"] = (False, "INSTALL_FAILED_VERSION_DOWNGRADE")
    arm.offer("S1", "Galaxy S22 Ultra", apk, lambda: None)
    d2 = arm._dialogs["S1"]
    d2.install.click()
    pause(0.5)
    check("a refusal is told in plain words (the reason of that code), no 'open' offered, nothing removed", d2.result.isVisible() and tr("apk.err.downgrade") in d2.result.text() and not d2.open.isVisible())
    d2.cancel.click()
    pause(0.2)
    # cancel
    calls.clear()
    arm.offer("S1", "Galaxy S22 Ultra", apk, lambda: copied.append("copy"))
    arm._dialogs["S1"].cancel.click()
    pause(0.2)
    check("Cancel installs nothing and copies nothing", not [c for c in calls if c[0] in ("install", "open")] and not copied and "S1" not in arm._dialogs)
    # copy as a file
    arm.offer("S1", "Galaxy S22 Ultra", apk, lambda: copied.append("copy"))
    arm._dialogs["S1"].copy.click()
    pause(0.2)
    check("'Dosya olarak kopyala' hands the file to the ordinary copy (the existing file transfer), installs nothing", copied == ["copy"] and not [c for c in calls if c[0] == "install"])
    # an update
    state["installed"] = "1.0"
    state["result"] = (True, "")
    arm.offer("S2", "Redmi", apk, lambda: None)
    d3 = arm._dialogs["S2"]
    check("an app the phone has already is shown as an update that keeps its data", "1.0" in d3.note.text())
    d3.cancel.click()
    pause(0.1)
    # languages and looks
    bad = []
    for code in catalog.CODES:
        brain.language.choose(code)
        arm.offer("S3", "Phone", apk, lambda: None)
        d4 = arm._dialogs["S3"]
        texts = [d4.heading.text(), d4.install.text(), d4.copy.text(), d4.cancel.text(), d4.note.text(), d4.open.text()]
        if any((not t) or t.startswith("apk.") for t in texts) or "{" in "".join(texts):
            bad.append(code)
        d4.cancel.click()
        pause(0.05)
    brain.language.choose("tr")
    check("every word of the window exists in all 15 languages, with its numbers filled in", not bad, str(bad))
    for mode in ("walnut", "retro", "light", "dark"):
        brain.workspace.set_theme(mode)
        pause(0.2)
        arm.offer("S4", "Phone", apk, lambda: None)
        d5 = arm._dialogs["S4"]
        pause(0.1)
        check(f"[{mode}] the window is drawn in the look", not d5.grab().isNull() and d5.width() > 300)
        d5.cancel.click()
        pause(0.05)
    brain.workspace.set_theme("walnut")

# the line over the phone's picture while a file is held above it
from PySide6.QtCore import QMimeData, QUrl  # noqa: E402
from kasamirror.arms.workspace.file_drop import veil_text  # noqa: E402


def urls(*paths):
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(p) for p in paths])
    return md


check("holding ONE APK over a phone says the app would be installed there (and the window asks first)", veil_text(urls(str(tmp / "a.apk")), "Phone") == tr("apk.drop_here", name="Phone") and "Phone" in tr("apk.drop_here", name="Phone"))
check("every other drop keeps the ordinary copy line: a plain file, several files, an APK with another file", all(veil_text(urls(*paths), "Phone") == tr("xfer.drop_here", name="Phone")
      for paths in ([str(tmp / "a.txt")], [str(tmp / "a.apk"), str(tmp / "b.apk")], [str(tmp / "a.apk"), str(tmp / "b.txt")])))
bad = []
for code in catalog.CODES:
    brain.language.choose(code)
    t = veil_text(urls(str(tmp / "a.apk")), "NAME")
    if "NAME" not in t or t.startswith("apk.") or t == veil_text(urls(str(tmp / "a.txt")), "NAME"):
        bad.append(code)
brain.language.choose("tr")
check("the install line exists in all 15 languages, has the phone's name, and differs from the copy line", not bad, str(bad))

# an unreadable APK is not taken
check("an APK that cannot be read is not offered (the file is copied as the file it is)", arm.offer("S5", "Phone", str(tmp / "x.apk"), lambda: None) is False and "S5" not in arm._dialogs)

# ================================================================================================ the real brain: where a drop goes
dev = Device("S9", "device", "M", "Phone Nine", 36, "phone")
brain.workspace.set_devices([dev])
pause(0.2)
routed = []
brain.transfer.drop_on_phone = lambda serial, source, paths: routed.append((serial, source, list(paths)))
if sample:
    brain._dropped_on_phone("S9", "pc", [sample])
    pause(0.2)
    d6 = brain.apkinstall._dialogs.get("S9")
    check("the brain: one APK from this computer opens the installation window for that phone (named by its device title), not the copy", d6 is not None and "Phone Nine" in d6.heading.text() and not routed)
    d6.cancel.click()
    pause(0.1)
brain._dropped_on_phone("S9", "pc", [str(tmp / "a.txt")])
brain._dropped_on_phone("S9", "pc", [sample or "a.apk", "b.apk"])
brain._dropped_on_phone("S9", "OTHERPHONE", [sample or "a.apk"])
brain._dropped_on_phone("S9", "pc", [str(tmp / "x.apk")])
check("anything else is copied exactly as before: a plain file, several files, files from another phone, an APK that cannot be read", len(routed) == 4, str(routed))

print("\nFAILED: " + ", ".join(fails) if fails else "\nALL OK")
sys.exit(1 if fails else 0)
