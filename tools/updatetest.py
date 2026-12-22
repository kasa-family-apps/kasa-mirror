# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The update notice, with controlled made-up GitHub answers only (a file or a local server; the real repository is private, so the real query is not used here):
    python tools/updatetest.py
What is news (published, stable, newer), the failures that must NEVER read as "up to date" (404, 403, 429, 500, time-out, no network, broken or foreign answers,
redirects elsewhere), the switch (on by default, remembered), one attempt per scheduled time, one notice per version, the Store and GitHub copies kept apart, nothing is sent
but an anonymous request, the Update button only opens the official page, the menu entries."""
import http.server
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()      # the remembered switch and times go into a throw-away settings folder
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from kasamirror import __version__  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.updates import channel, endpoints, feed, memory  # noqa: E402
from kasamirror.arms.updates.feed import FeedError  # noqa: E402
import kasamirror.arms.updates as upd  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


# ---- what is news
OFFICIAL = "https://github.com/kasa-family-apps/kasa-mirror/"
doc = lambda **kw: {"tag_name": "v9.9.9", "draft": False, "prerelease": False, "html_url": OFFICIAL + "releases/tag/v9.9.9", "name": "KASA Mirror 9.9.9", **kw}


def fails_with(document, kind):
    try:
        feed.read_release(document, "1.0.0")
    except FeedError as e:
        return e.kind == kind
    return False


check("versions: plain stable numbers compare as numbers (1.10 is newer than 1.9)", feed.newer(feed.parse_version("1.10"), feed.parse_version("1.9")) and not feed.newer((1, 0, 0), (1, 0)), "")
check("a pre-release or a word is not a stable version", feed.parse_version("2.0.0-beta") is None and feed.parse_version("latest") is None and feed.parse_version("") is None)
r = feed.read_release(doc(), "1.0.0")
check("a published, newer, stable release is news; the page is the fixed official release page", r is not None and r.version == "9.9.9" and r.page == endpoints.RELEASES_PAGE, str(r))
check("the tag may or may not start with v", feed.read_release(doc(tag_name="9.9.9"), "1.0.0").version == "9.9.9")
check("a draft -> nothing", feed.read_release(doc(draft=True), "1.0.0") is None)
check("a pre-release -> nothing (GitHub's flag)", feed.read_release(doc(prerelease=True), "1.0.0") is None)
check("a beta / rc tag -> nothing even when the flag is missing", feed.read_release(doc(tag_name="v9.9.9-beta1"), "1.0.0") is None and feed.read_release(doc(tag_name="v9.9.9-rc.1"), "1.0.0") is None)
check("the same or an older version -> nothing (an old release is not an update)", feed.read_release(doc(tag_name="v1.0.0"), "1.0.0") is None and feed.read_release(doc(tag_name="v0.9"), "1.0.0") is None and feed.read_release(doc(tag_name="v0.9.9"), "1.0.0") is None)
check("a link outside the official repository is refused (a failed check, not news)", all(fails_with(doc(html_url=u), "untrusted") for u in
      ["https://example.invalid/kasa", "https://github.com/kasa-passvault/kasa-mirror/releases/tag/v9.9.9", "http://github.com/kasa-family-apps/kasa-mirror/releases", "https://github.com/someone-else/kasa-mirror/releases/tag/v9.9.9",
       "https://github.com.evil.example/kasa-family-apps/kasa-mirror/", "https://github.com/kasa-family-apps/kasa-mirror-fake/releases", "javascript:alert(1)", "https://github.com/kasa-family-apps/kasa-mirror/../x"]))
check("garbage -> a failed check, not 'up to date': not an object, no tag, a number as tag, wrong flag types, a tag that is no version", all(fails_with(d, "bad_answer") for d in
      ["text", [], {}, {"stable": "x"}, doc(tag_name=5), doc(tag_name=""), doc(draft="no"), doc(tag_name="nightly")]))

# ---- what is remembered
check("the automatic check is ON by default", memory.auto_enabled() is True)
memory.set_auto(False)
check("the user's switch off is remembered", memory.auto_enabled() is False)
memory.set_auto(True)
check("and on again", memory.auto_enabled() is True)
from datetime import datetime  # noqa: E402


def at(day, hour, minute=0):
    return datetime(2026, 11, day, hour, minute).timestamp()          # 23.11.2026 is a Monday


check("the default schedule is daily at 12:00", memory.schedule() == ("daily", 0, "12:00"))
check("daily: before today's time the latest moment is yesterday's, after it today's", memory.latest_slot(at(26, 9), "daily", 0, "12:00") == at(25, 12) and memory.latest_slot(at(26, 13), "daily", 0, "12:00") == at(26, 12) and memory.latest_slot(at(26, 12), "daily", 0, "12:00") == at(26, 12))
check("weekly: the chosen weekday and time; before it on that day, the week before", memory.latest_slot(at(26, 9), "weekly", 0, "12:00") == at(23, 12) and memory.latest_slot(at(23, 11), "weekly", 0, "12:00") == at(16, 12) and memory.latest_slot(at(26, 9), "weekly", 3, "08:30") == at(26, 8, 30) and memory.latest_slot(at(26, 9), "weekly", 6, "23:00") == at(22, 23))
check("never asked yet: a check is due", memory.due(at(26, 13)))
memory.mark_checked("current", now=at(26, 13))
check("succeeded after today's moment: not due again that day", not memory.due(at(26, 14)) and not memory.due(at(27, 11, 59)))
check("the next day's moment: due again", memory.due(at(27, 12, 1)))
check("many moments missed (computer off for days): due once, and one success settles all of them", memory.due(at(30, 15)) and (memory.mark_checked("current", now=at(30, 15)) or not memory.due(at(30, 15, 5))))
memory.mark_attempt(at(30, 15))
memory.mark_checked("failed", now=at(30, 15))
memory._put(last_success=str(at(28, 9)))
december_slot = datetime(2026, 12, 1, 12).timestamp()
check("a failed daily attempt waits until the next daily slot",
      not memory.due(at(30, 15, 1)) and not memory.due(at(30, 21, 1)) and not memory.due(december_slot - 1) and memory.due(december_slot))
memory.set_schedule("weekly", 4, "12:00")
memory.mark_attempt(at(27, 12))
memory.mark_checked("failed", now=at(27, 12, 1))
next_week = datetime(2026, 12, 4, 12).timestamp()
check("a failed weekly attempt waits until the next weekly slot",
      not memory.due(at(28, 12)) and not memory.due(next_week - 1) and memory.due(next_week))
memory.set_schedule("daily", 0, "12:00")
memory._put(last_success="0", last_attempt=str(at(26, 12)))
check("missed slots need one attempt, even if the program closes before the check finishes",
      memory.due(at(30, 13)) and (memory.mark_attempt(at(30, 13)) or not memory.due(at(30, 13, 1))))
memory.mark_attempt(at(26, 10))
memory.mark_checked("current", now=at(26, 10))
check("a manual check made before the scheduled moment does not replace it", memory.due(at(26, 12, 5)))
memory._put(last_success=str(at(26, 12, 30)), last_attempt=str(at(26, 12, 30)))
check("a manual check made after the moment makes a second request unnecessary", not memory.due(at(26, 12, 31)))
memory._put(last_success=str(at(29, 12)), last_attempt=str(at(29, 12)))
check("a time in the future (a wrong clock) does not silence the checks", memory.due(at(26, 13)))
memory.set_schedule("weekly", 4, "18:30")
check("the schedule is kept", memory.schedule() == ("weekly", 4, "18:30"))
for bad in (("monthly", 1, "10:00"), ("daily", 9, "10:00"), ("daily", 1, "25:00"), ("daily", 1, "ten")):
    memory.set_schedule(*bad)
check("there is no monthly choice, and values that make no sense are not taken", memory.schedule() == ("weekly", 4, "18:30"))
memory.set_schedule("daily", 0, "12:00")
memory.mark_checked("update", "9.9.9", now=at(26, 13))
check("the last check and its real result are remembered", memory.last_result() == (at(26, 13), "update", "9.9.9"))
memory.mark_checked("failed", now=at(26, 14))
check("a failure is shown as a failure, never as up to date", memory.last_result() == (at(26, 14), "failed", ""))
check("a version told is remembered, another is new", (memory.mark_told("2.0") or memory.already_told("2.0")) and not memory.already_told("2.1"))
memory._s().remove("updates/told")
for _k in ("last_check", "last_attempt", "last_success", "last_result", "last_version"):
    memory._s().remove(f"updates/{_k}")


def overdue():
    """As if the last tries were long ago: the scheduled moment has passed since."""
    s = memory._s()
    for key in ("last_success", "last_attempt"):
        s.setValue(f"updates/{key}", str(time.time() - 9 * 86400))
    s.sync()


# ---- the arm, with a made-up feed in a file
rig = Rig()
app, win, brain = rig.app, rig.window, rig.brain
arm = brain.updates
tmp = Path(tempfile.mkdtemp())
feedfile = tmp / "feed.json"
feedfile.write_text(json.dumps(doc()), encoding="utf-8")
os.environ["KASA_MIRROR_UPDATE_FEED"] = str(feedfile)

noticed, said, opened, fetched = [], [], [], []
arm._notice = lambda release: noticed.append(release.version)
arm._say = lambda text: said.append(text)
upd.QDesktopServices.openUrl = staticmethod(lambda url: opened.append(url.toString()) or True)
orig_fetch = feed.fetch
feed.fetch = lambda a: (fetched.append(a), orig_fetch(a))[1]
channel.install_channel = lambda: "github"
upd.channel.install_channel = lambda: "github"


def settle():
    t = time.time() + 3
    while time.time() < t and arm._busy is not False:
        app.processEvents()
        time.sleep(0.02)
    for _ in range(10):
        app.processEvents()
        time.sleep(0.01)


arm._auto_tick()
settle()
check("auto on and due: a newer published version gives ONE notice", noticed == ["9.9.9"] and len(fetched) == 1, str(noticed))
arm._auto_tick()
settle()
check("asked again at once: not due until the next scheduled moment, no second request", len(fetched) == 1 and noticed == ["9.9.9"])
overdue()
arm._auto_tick()
settle()
check("a day later the check runs again, but the same version is not announced again", len(fetched) == 2 and noticed == ["9.9.9"], f"{len(fetched)} {noticed}")
feedfile.write_text(json.dumps(doc(tag_name="v10.0.0", html_url=OFFICIAL + "releases/tag/v10.0.0")), encoding="utf-8")
overdue()
arm._auto_tick()
settle()
check("a still newer version is announced once more", noticed == ["9.9.9", "10.0.0"])

arm.set_auto(False)
overdue()
before = len(fetched)
arm._auto_tick()
settle()
check("switched off: nothing is asked, nothing shown", len(fetched) == before)
arm.set_auto(True)

said.clear()
arm.check_now()
settle()
check("asked by the user: the news is shown even though it was told before", noticed[-1] == "10.0.0" and len(noticed) == 3)
feedfile.write_text(json.dumps(doc(tag_name="v1.0.0", html_url=OFFICIAL + "releases/tag/v1.0.0")), encoding="utf-8")
arm.check_now()
settle()
check("asked by the user, nothing newer: 'up to date' with this version", said and __version__ in said[-1], str(said))
feedfile.unlink()
pending_arm = upd.UpdatesArm()
pending_arm._busy = True
pending_arm._say = lambda text: said.append(text)
said.clear()
pending_arm.check_now()
pending_arm._finished(False, "current", None)
check("Check now during an automatic request shows that request's result", bool(said) and __version__ in said[-1])
arm.check_now()
settle()
check("asked by the user, the answer cannot be read: 'could not be completed', NOT 'up to date'", len(said) >= 2 and "tamamlanamadı" in said[-1] and __version__ not in said[-1], str(said[-1:]))
check("an unreadable feed is quiet when it is the automatic check", True)
overdue()
n = len(said)
arm._auto_tick()
settle()
check("(automatic + unreadable feed: no message at all)", len(said) == n)
check("(and the failed try is not repeated at once)", not memory.due())

# no network: an address that nobody answers
os.environ["KASA_MIRROR_UPDATE_FEED"] = "http://127.0.0.1:9/feed.json"
overdue()
n = len(said)
t0 = time.time()
arm._auto_tick()
settle()
check("no network (nobody answers): quiet, quick, the program goes on", len(said) == n and time.time() - t0 < 10, f"{time.time() - t0:.1f}s")

# the official addresses
del os.environ["KASA_MIRROR_UPDATE_FEED"]
check("the official query is GitHub's latest release of the official repository, over https", endpoints.feed_address() == "https://api.github.com/repos/kasa-family-apps/kasa-mirror/releases/latest" and endpoints.RELEASES_PAGE == "https://github.com/kasa-family-apps/kasa-mirror/releases/latest")
os.environ["KASA_MIRROR_UPDATE_FEED"] = "https://example.invalid/feed.json"
check("an address from the environment must be a file or localhost (anything else is ignored and the official one is used)", endpoints.feed_address() == endpoints.RELEASES_API)
check("no access key is built into the program", not any(k in open(endpoints.__file__, encoding="utf-8").read().lower() + open(feed.__file__, encoding="utf-8").read().lower() for k in ("authorization", "bearer", "token=", "ghp_", "github_pat")))

# ---- failing queries against a local server: each one must be a FAILED check (message when asked, quiet when automatic), never "up to date", never news
import socket  # noqa: E402

state = {"mode": "ok", "hits": 0, "headers": []}


class G(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        state["hits"] += 1
        state["headers"].append(dict(self.headers))
        m = "ok" if self.path == "/ok2" else state["mode"]
        if m.startswith("code"):
            self.send_response(int(m[4:]))
            if m == "code429":
                self.send_header("Retry-After", "3600")
            if m == "code403":
                self.send_header("X-RateLimit-Remaining", "0")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if m == "hang":
            time.sleep(3)
            return
        if m in ("redirect_evil", "redirect_same"):
            self.send_response(301)
            self.send_header("Location", "https://example.invalid/steal" if m == "redirect_evil" else f"http://127.0.0.1:{srv2.server_port}/ok2")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = {"broken": b"{not json", "array": b"[1,2,3]", "empty": b"", "huge": b'{"tag_name":"v9.9.9","x":"' + b"a" * (600 * 1024) + b'"}',
                "foreign": json.dumps(doc(html_url="https://example.invalid/kasa")).encode(), "old": json.dumps(doc(tag_name="v0.5.0")).encode(),
                "draft": json.dumps(doc(draft=True)).encode(), "pre": json.dumps(doc(prerelease=True)).encode()}.get(m, json.dumps(doc()).encode())
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv2 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G)
threading.Thread(target=srv2.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv2.server_port}/ok"
feed.TIMEOUT = 1
feed.TOTAL_TIMEOUT = 2          # the limit of the whole check is the one the program keeps exactly; WinHTTP's own limit of a phase is coarse (1 s was measured as 1.7 to 5.6 s)


def query(mode):
    state["mode"] = mode
    try:
        return "ok", feed.read_release(feed.fetch(base), "1.0.0")
    except FeedError as e:
        return e.kind, e.code


check("the query works against the local server (control)", query("ok")[0] == "ok" and query("ok")[1].version == "9.9.9")
check("404 (no release yet, or a private repository) is a failed check with the code", query("code404") == ("http", 404), str(query("code404")))
check("403 (rate limit) is a failed check", query("code403") == ("http", 403))
check("429 (too many requests) is a failed check", query("code429") == ("http", 429))
check("500 is a failed check", query("code500") == ("http", 500))
t0 = time.time()
hung = query("hang")
checktime = time.time() - t0
check("a time-out is a failed check, quickly", hung[0] == "timeout" and checktime < 2.5, f"{hung} {checktime:.2f} s")
s0 = socket.socket()
s0.bind(("127.0.0.1", 0))
dead = s0.getsockname()[1]
s0.close()
try:
    feed.fetch(f"http://127.0.0.1:{dead}/x")
    nonet = None
except FeedError as e:
    nonet = e.kind
check("no network (nobody answers) is a failed check (refused or timed out, never an answer)", nonet in ("network", "timeout"), str(nonet))
check("a broken, empty, non-object or oversized answer is a failed check", [query(m)[0] for m in ("broken", "empty", "array", "huge")] == ["bad_answer"] * 4, str([query(m) for m in ("broken", "empty", "array", "huge")]))
check("an answer pointing outside the official repository is a failed check", query("foreign")[0] == "untrusted", str(query("foreign")))
check("an old release, a draft and a pre-release are simply no news", [query(m) for m in ("old", "draft", "pre")] == [("ok", None)] * 3, str([query(m) for m in ("old", "draft", "pre")]))
check("a redirect to a foreign host is refused (and nothing is sent there)", query("redirect_evil")[0] == "untrusted", str(query("redirect_evil")))
check("a redirect inside the same host is followed", query("redirect_same")[0] == "ok" and query("redirect_same")[1] is not None, str(query("redirect_same")))
h = {k.lower(): v for k, v in state["headers"][-1].items()}
check("the request carries no key, cookie or version", "authorization" not in h and "cookie" not in h and h.get("user-agent") == "KASA-Mirror-update-check" and "x-kasa" not in "".join(h), str(sorted(h)))

# the arm: a failed query is told as a failure when asked, silently counted when automatic, and never marked as seen
os.environ["KASA_MIRROR_UPDATE_FEED"] = base
memory._s().remove("updates/told")
for mode in ("code404", "code403", "code429", "code500", "hang", "broken", "foreign"):
    state["mode"] = mode
    said.clear()
    noticed.clear()
    arm.check_now()
    settle()
    check(f"asked, {mode}: a failure message, not 'up to date', no notice", len(said) == 1 and "tamamlanamadı" in said[0] and __version__ not in said[0] and noticed == [], str(said))
for mode in ("code404", "code429", "hang", "broken"):
    state["mode"] = mode
    said.clear()
    noticed.clear()
    overdue()
    hits = state["hits"]
    arm._auto_tick()
    settle()
    check(f"automatic, {mode}: quiet (no message, no notice), and it is not asked again at once", said == [] and noticed == [] and state["hits"] == hits + 1 and not memory.due(), str(said))
state["mode"] = "ok"
overdue()
arm._auto_tick()
settle()
check("after the failures a good answer is announced (a failure never marked the version as told)", noticed == ["9.9.9"], str(noticed))
n = state["hits"]
arm._auto_tick()
settle()
check("and no second request before the next scheduled moment", state["hits"] == n)
srv2.shutdown()
feed.TIMEOUT, feed.TOTAL_TIMEOUT = 8, 20

# the Store copy: the Store's own page only
upd.channel.install_channel = lambda: "store"
os.environ["KASA_MIRROR_UPDATE_FEED"] = str(feedfile)
feed.fetch = lambda a: (_ for _ in ()).throw(AssertionError("the Store copy must not look at our feed"))
opened.clear()
arm.check_now()
settle()
check("Store copy: the check opens Windows' Store updates page and asks nobody", opened == [endpoints.STORE_UPDATES], str(opened))
overdue()
arm._auto_tick()
settle()
check("Store copy: the automatic check does nothing (the Store manages its own updates)", opened == [endpoints.STORE_UPDATES] and not arm._busy)
upd.channel.install_channel = lambda: "github"
feed.fetch = orig_fetch

# the notice itself: the new number and two buttons; Update goes to the official page, Later goes nowhere
arm2 = type(arm)(lambda: win)
rel = feed.Release("12.3.4", endpoints.RELEASES_PAGE)


def press(label):
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QMessageBox) and w.isVisible():
            shown.append((w.text(), [b.text() for b in w.buttons()]))
            next(b for b in w.buttons() if b.text() == label).click()
            return
    QTimer.singleShot(50, lambda: press(label))


shown, opened = [], []
upd.QDesktopServices.openUrl = staticmethod(lambda url: opened.append(url.toString()) or True)
QTimer.singleShot(100, lambda: press("Daha sonra"))
arm2._notice(rel)
check("the notice names the new version and has Güncelle and Daha sonra", shown and "12.3.4" in shown[0][0] and shown[0][1] == ["Güncelle", "Daha sonra"], str(shown))
check("'Daha sonra' opens nothing", opened == [])
QTimer.singleShot(100, lambda: press("Güncelle"))
arm2._notice(rel)
check("'Güncelle' goes to the official release page (nothing is downloaded or installed)", opened == [endpoints.RELEASES_PAGE], str(opened))
opened.clear()
QTimer.singleShot(100, lambda: press("Güncelle"))
arm2._notice(feed.Release("12.3.5", "https://example.invalid/kasa"))
check("a page that is not the official one is never opened, whatever the button", opened == [], str(opened))

# ---- what is sent: a plain request, nothing about the user or the phones
seen = []


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        seen.append((self.path, dict(self.headers)))
        body = json.dumps(doc(tag_name="v1.0.0")).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
got = feed.fetch(f"http://127.0.0.1:{srv.server_port}/kasa-feed.json")
srv.shutdown()
hdr = {k.lower(): v for k, v in seen[0][1].items()}
check("a feed read over http works and the request is anonymous (no cookie, no version, no identifier)", got["tag_name"] == "v1.0.0" and "cookie" not in hdr and "authorization" not in hdr and hdr.get("user-agent") == "KASA-Mirror-update-check" and set(hdr) <= {"accept", "user-agent", "host", "accept-encoding", "connection", "x-github-api-version"}, str(sorted(hdr)))

# ---- the menus
upd.channel.install_channel = lambda: "github"
bar = {a.text().replace("&", ""): a.menu() for a in win.menuBar().actions()}
every = [a.text() for m in bar.values() for a in m.actions()]
check("the one update entry is in the Ayarlar menu and leads to Settings > Güncellemeler", "Hakkında" not in bar and [x for x in every if "Güncelleme" in x] == ["Güncellemeler"] and "Güncellemeler" in [a.text() for a in bar["Ayarlar"].actions()], str(every))

# ---- 15 languages
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
keys = ["update.check", "update.auto", "update.title", "update.found", "update.found_text", "update.now", "update.later", "update.current", "update.failed", "update.no_address"]
missing = [(c, k) for c in codes for k in keys if not catalog.load(c).get(k)]
check("all ten texts exist in all 15 languages", not missing, str(missing[:3]))
check("the placeholders survive in every language", all("{version}" in catalog.load(c)["update.found"] and "{version}" in catalog.load(c)["update.current"] for c in codes))

brain.shutdown()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
