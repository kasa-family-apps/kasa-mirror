# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The connection preparation window (ADB-ONAY-01, ADB-KURULUM-ENTEGRASYON-01): nothing leaves the computer until the user accepts; the accept button is the one
act that downloads; "not now" and closing make no connection; a failure can be tried again; the texts exist in all 15 languages and the terms link is Google's.
Network and download are replaced by counters: nothing is really contacted.   Run: python tools/adbconsenttest.py"""
import socket
import sys
import time
import urllib.request
from pathlib import Path

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _rig import Rig  # noqa: E402
from kasamirror.arms.devices import adb_download as dl  # noqa: E402
from kasamirror.arms.devices.adb_setup_dialog import AdbSetupDialog  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


calls = {"catalogue": 0, "download": 0, "urlopen": 0}
INFO = dl.PlatformTools("37.0.0", "https://example.invalid/pt.zip", 7_400_000, "0" * 40, "Test licence text")
fail_next = {"on": False}


def fake_fetch(timeout=30):
    calls["catalogue"] += 1
    if fail_next["on"]:
        raise dl.FetchError("offline")
    return INFO


def fake_install(info, folder=None, progress=None):
    calls["download"] += 1
    if progress:
        progress(1_000_000, info.size)
    return Path("adb.exe")


def spy_urlopen(*a, **k):
    calls["urlopen"] += 1
    raise AssertionError("a web request was made")


dl.fetch_catalogue = fake_fetch
dl.install = fake_install
urllib.request.urlopen = spy_urlopen
from kasamirror.host import winhttp  # noqa: E402
winhttp.fetch = spy_urlopen                          # the program's HTTPS goes through Windows' WinHTTP (host/winhttp.py): that door is watched too
sockets = []
real_create = socket.create_connection
socket.create_connection = lambda *a, **k: (sockets.append(a), real_create(*a, **k))[1]

rig = Rig("tr")
app, lang = rig.app, rig.brain.language


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


dlg = AdbSetupDialog()
dlg.show()
pause(1.0)
check("window open for a second: nothing requested (no catalogue, no web request, no connection)", sum(calls.values()) == 0 and not sockets, f"{calls} {len(sockets)}")
check("it is the small preparation window: title, one sentence of terms with a link, 'accept and download' and 'not now'",
      dlg.windowTitle() == "Bağlantı hazırlığı" and "Android SDK" in dlg.terms.text() and dlg.accept_button.isEnabled() and dlg.later_button.isEnabled()
      and dlg.accept_button.text() == "İndir ve kur" and not hasattr(dlg, "connect_button") and not hasattr(dlg, "license_button"))
opened = []
from PySide6.QtGui import QDesktopServices  # noqa: E402
QDesktopServices.openUrl = staticmethod(lambda url: opened.append(url.toString()) or True)
dlg.terms.linkActivated.emit("terms")
check("the terms are visible before the button is pressed; a click on the link (and only that) opens Google's page in the browser", "<a href=\"terms\">" in dlg.terms.text() and opened == [dl.LICENSE_PAGE] and sum(calls.values()) == 0, str(opened))
dlg.accept_button.click()
pause(0.8)
check("accepting reads the catalogue once and downloads once", calls["catalogue"] == 1 and calls["download"] == 1, str(calls))
check("the revision and size are shown while it downloads", "37.0.0" in dlg.status.text() and "7,4" in dlg.status.text(), dlg.status.text())
check("it closes by itself when the adb is ready", not dlg.isVisible())

fail_next["on"] = True
before = dict(calls)
dlg2 = AdbSetupDialog()
dlg2.show()
pause(0.4)
dlg2.accept_button.click()
pause(0.8)
check("a failed download: the reason is shown, the window stays, 'try again' and 'not now' can be pressed, nothing was downloaded",
      dlg2.isVisible() and dlg2.accept_button.isEnabled() and dlg2.later_button.isEnabled() and "offline" in dlg2.status.text() and dlg2.accept_button.text() == "Tekrar dene"
      and calls["download"] == before["download"], dlg2.status.text())
fail_next["on"] = False
dlg2.accept_button.click()
pause(0.8)
check("trying again works", calls["download"] == before["download"] + 1 and not dlg2.isVisible(), str(calls))
dlg3 = AdbSetupDialog()
dlg3.show()
pause(0.4)
mark = dict(calls)
dlg3.later_button.click()
pause(0.3)
check("'Not now' makes no connection at all", calls == mark and not dlg3.isVisible() and dlg3.result() == 0, str(calls))
bad = []
for code in catalog.CODES:
    lang.choose(code)
    d = AdbSetupDialog()
    texts = [d.windowTitle(), d.text.text(), d.terms.text(), d.accept_button.text(), d.later_button.text()]
    if any((not t.strip()) or t.startswith("adb.") for t in texts) or '<a href="terms">' not in d.terms.text():
        bad.append(code)
    d.deleteLater()
check("title, text, terms with the link name, 'accept' and 'not now' exist in all 15 languages", not bad, str(bad))
check("urlopen was never reached by the window itself", calls["urlopen"] == 0)
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
