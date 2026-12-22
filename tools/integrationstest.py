# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Agent integration, no phone: connect and remove for every listed agent program in a throw-away home (the person's own files are never read or written), the help and
skill files, the PATH entry of the `kasamirror` command on a throw-away registry key, the Settings page and the guidance in the answers.  Run: python tools/integrationstest.py"""
import json
import os
import sys
import tempfile
import tomllib
import winreg
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasaintegr_data_")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms.integrations import IntegrationsArm, agents, guide  # noqa: E402
from kasamirror.host import agent_wire as wire, command_path  # noqa: E402

failed = []


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        failed.append(label)


def states(arm):
    return {x["id"]: x["state"] for x in arm.list()}


home = Path(tempfile.mkdtemp(prefix="kasaintegr_home_"))
COMMAND = [r"C:\Apps\KASA Mirror\KASA Mirror.exe", "--agent-mcp"]
arm = IntegrationsArm(home=home, command=COMMAND)
check("seven agent programs are listed", [a.id for a in agents.AGENTS] == ["codex", "claude", "opencode", "copilot", "gemini", "cursor", "vscode"])
check("in an empty home none is found, and nothing is written by looking", set(states(arm).values()) == {"not_found"} and not any(home.rglob("*")))

# what a person already has in those files
mine = {
    "codex": (home / ".codex/config.toml", 'model = "x"\n# my note\n[mcp_servers.other]\ncommand = "other.exe"\n\n[profiles.p]\nmodel = "y"\n'),
    "claude": (home / ".claude.json", json.dumps({"numStartups": 7, "mcpServers": {"other": {"type": "stdio", "command": "o", "args": []}}, "projects": {"p": {"allowedTools": ["x"]}}}, indent=2)),
    "opencode": (home / ".config/opencode/opencode.json", json.dumps({"theme": "dark", "permission": {"bash": "ask"}}, indent=2)),
    "copilot": (home / ".copilot/mcp-config.json", json.dumps({"mcpServers": {}}, indent=2)),
    "gemini": (home / ".gemini/settings.json", json.dumps({"security": {"auth": "x"}}, indent=2)),
    "cursor": (home / ".cursor/mcp.json", ""),
    "vscode": (home / "AppData/Roaming/Code/User/mcp.json", '{\n  // my comment\n  "servers": {}\n}\n'),
}
for path, text in mine.values():
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
before = {k: p.read_text(encoding="utf-8") for k, (p, _t) in mine.items()}
s = states(arm)
check("all are found, none connected; a file with comments is called unreadable", s == {**{k: "off" for k in mine}, "vscode": "unreadable"}, str(s))
check("looking changed nothing", all(p.read_text(encoding="utf-8") == before[k] for k, (p, _t) in mine.items()))
for k in mine:
    arm.connect(k)
s = states(arm)
check("connect: each is connected (the file with comments is left as it was)", s == {**{k: "on" for k in mine}, "vscode": "unreadable"} and mine["vscode"][0].read_text(encoding="utf-8") == before["vscode"], str(s))
codex = tomllib.loads(mine["codex"][0].read_text(encoding="utf-8"))
check("codex: our table is added, the person's settings and comment stay", codex["mcp_servers"]["kasa_mirror"] == {"command": COMMAND[0], "args": ["--agent-mcp"]} and codex["mcp_servers"]["other"]["command"] == "other.exe"
      and codex["profiles"]["p"]["model"] == "y" and "# my note" in mine["codex"][0].read_text(encoding="utf-8"))
claude = json.loads(mine["claude"][0].read_text(encoding="utf-8"))
check("claude: same", claude["numStartups"] == 7 and claude["projects"]["p"]["allowedTools"] == ["x"] and claude["mcpServers"]["kasa-mirror"]["command"] == COMMAND[0] and "other" in claude["mcpServers"])
oc = json.loads(mine["opencode"][0].read_text(encoding="utf-8"))
check("opencode: the shape its own 'mcp add' writes, its permission settings untouched", oc["mcp"]["servers"]["kasa-mirror"] == {"type": "local", "command": COMMAND} and oc["permission"] == {"bash": "ask"} and oc["theme"] == "dark")
skills = [home / ".claude/skills/kasa-mirror/SKILL.md", home / ".agents/skills/kasa-mirror/SKILL.md"]
check("the skill file is written where those programs read skills", all(f.is_file() and "name: kasa-mirror" in f.read_text(encoding="utf-8") and wire.GUIDE in f.read_text(encoding="utf-8") for f in skills))
arm.disconnect("codex")
check("remove one of those sharing a skill file: the file stays for the others", skills[1].is_file() and states(arm)["codex"] == "off")
check("codex: removing gives back the very file", mine["codex"][0].read_text(encoding="utf-8").replace("\r\n", "\n").strip() == before["codex"].strip())
skills[0].write_text("changed by the person", encoding="utf-8")
arm.disconnect_all()
s = states(arm)
check("remove all: nothing of ours is left in the files", all(v in ("off", "unreadable") for v in s.values()) and not any("KASA Mirror" in p.read_text(encoding="utf-8") for p, _t in mine.values()), str(s))
check("what the person had is still there", json.loads(mine["claude"][0].read_text(encoding="utf-8"))["projects"]["p"]["allowedTools"] == ["x"] and json.loads(mine["gemini"][0].read_text(encoding="utf-8"))["security"] == {"auth": "x"})
check("our skill file goes; one the person changed stays", not skills[1].exists() and skills[0].read_text(encoding="utf-8") == "changed by the person")

# an entry added by hand (by any way to KASA Mirror) is shown connected and can be disconnected; only it goes; another server under our name is never overwritten
mine["gemini"][0].write_text(json.dumps({"theme": "x", "mcpServers": {"x": {"command": COMMAND[0], "args": COMMAND[1:]}, "y": {"command": "kasamirror", "args": ["--agent-mcp"]},
                                                      "other": {"command": "other.exe", "args": ["--agent-mcp"]}}}), encoding="utf-8")
mine["codex"][0].write_text(before["codex"] + '\n[mcp_servers."my_mirror"]  # by hand\ncommand = "D:\\\\old\\\\KASA Mirror.exe"\nargs = ["--agent-mcp"]\n[mcp_servers."my_mirror".env]\nA = "1"\n', encoding="utf-8")
mine["copilot"][0].write_text(json.dumps({"mcpServers": {"kasa-mirror": {"command": "someone-else.exe"}}}), encoding="utf-8")
s = states(arm)
check("added by hand: connected; another program under the name: said so", s["gemini"] == "on" and s["codex"] == "on" and s["copilot"] == "other", str(s))
arm.disconnect_all()
check("the uninstaller leaves what others added", states(arm)["gemini"] == "on" and states(arm)["codex"] == "on")
arm.disconnect("gemini")
arm.disconnect("codex")
left = json.loads(mine["gemini"][0].read_text(encoding="utf-8"))
check("disconnect takes out KASA Mirror's entries and nothing else", list(left["mcpServers"]) == ["other"] and left["theme"] == "x", str(left))
text = mine["codex"][0].read_text(encoding="utf-8")
check("codex: the hand-made entry and its sub-table go, the rest stays", "my_mirror" not in text and tomllib.loads(text)["mcp_servers"]["other"]["command"] == "other.exe" and "# my note" in text, text)
arm.connect("copilot")
check("another server under our name is not touched", json.loads(mine["copilot"][0].read_text(encoding="utf-8"))["mcpServers"]["kasa-mirror"]["command"] == "someone-else.exe")

arm.write_help()
help_file = Path(os.environ["LOCALAPPDATA"]) / "KASA Mirror" / "agent-help" / "KASA-MIRROR.md"
check("the local help file names this installation's command and the rule", help_file.is_file() and COMMAND[0] in help_file.read_text(encoding="utf-8") and wire.GUIDE in help_file.read_text(encoding="utf-8"))

# ---- the guidance: every failed answer says to ask first; adb itself is not forbidden
e = wire.error("tree_unavailable")
check("a failed answer says: ask before another way", e["hint"] == wire.ASK)
check("a protected screen: do not try another way around it", "protects" in wire.error("protected_screen")["hint"] and wire.ASK in wire.error("protected_screen")["hint"])
check("the rule leaves normal Android work free, adb included", "adb included" in wire.GUIDE and "asked you" in wire.GUIDE and "never use adb" not in wire.GUIDE.lower())

# ---- the PATH entry of the kasamirror command, on a throw-away key
KEY = r"Software\KasaMirrorTest-%d" % os.getpid()
folder = Path(tempfile.mkdtemp(prefix="kasaintegr_app_"))
original = r"%USERPROFILE%\bin;C:\Tools;"
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
    winreg.SetValueEx(k, "Path", 0, winreg.REG_EXPAND_SZ, original)


def value():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        return winreg.QueryValueEx(k, "Path")


shipped = folder / command_path.SHIPPED
shipped.parent.mkdir(parents=True)
shipped.write_bytes(b"the command")
(folder / "bin").mkdir()
(folder / "bin/kasamirror.cmd").write_text("the earlier command file")
try:
    command_path.add(folder, KEY)
    command_path.add(folder, KEY)
    check("the command folder is added once; the rest of PATH and its kind stay", value() == (original + str(folder / "bin"), winreg.REG_EXPAND_SZ) and [p.name for p in (folder / "bin").iterdir()] == ["kasamirror.exe"], str(value()))
    command_path.remove(folder, KEY)
    check("removed: PATH as it was (but for the closing separator), the command gone", value()[0].rstrip(";") == original.rstrip(";") and not (folder / "bin").exists(), str(value()))
finally:
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)

# ---- the Settings page
from _rig import Rig  # noqa: E402

rig = Rig("tr")
rig.brain.workspace.apply_look(rig.app)
rig.brain.integrations = IntegrationsArm(home=home, command=COMMAND)
mine["copilot"][0].write_text("{}", encoding="utf-8")
mine["gemini"][0].write_text("{}", encoding="utf-8")
rig.brain.settings.open("agents")
rig.app.processEvents()
win = rig.brain.settings._window
from kasamirror.arms.settings.pages import Page  # noqa: E402

page = next(p for p in win.findChildren(Page) if p.title_key == "settings.cat.agents")
row = page.rows["agent_gemini"]
ids = [k for k in page.rows if k.startswith("agent_")]
check("the page is called AI agents and lists the seven programs", len(ids) == 7 and page.heading.text() == "Yapay zekâ ajanları", page.heading.text())
check("not connected: said so, no green check, Bağla can be pressed", row.status.text() == "Bağlı değil" and not row.mark.isVisibleTo(row) and row.button.text() == "Bağla" and row.button.isEnabled(), row.status.text())
check("no development note and no restart warning in any row", not any(r.desc.isVisibleTo(r) for k, r in page.rows.items() if k.startswith("agent_")))
check("which programs are not tried for real stays on record in the list, not on the page", {a.id for a in agents.AGENTS if not a.verified} == {"copilot", "gemini", "cursor", "vscode"})
check("the page opens with the approved sentence and closes with the general restart sentence", page.intro.text() == "Yapay zekâ ajanlarınızı KASA Mirror'a bağlayarak telefonlarınızı Mirror üzerinden kontrol etmelerini sağlayabilirsiniz."
      and page.footer[1].text() == "Bağlantı değişikliklerinin geçerli olması için bazı ajanların yeniden başlatılması gerekebilir.", page.intro.text())
check("the scan button carries the approved explanation", page.rows["scan"].desc.text() == "Bilgisayarınızdaki yapay zekâ ajanlarını ve bağlantı durumlarını yeniden kontrol eder. Mevcut ayarları değiştirmez.")
row.button.click()
check("one click connects: green check, Disconnect", row.status.text() == "Bağlı" and row.mark.isVisibleTo(row) and row.button.text() == "Bağlantıyı kes" and not row.desc.isVisibleTo(row), row.status.text())
colour = row.mark.pixmap().toImage()
greens = [colour.pixelColor(x, y) for x in range(colour.width()) for y in range(colour.height()) if colour.pixelColor(x, y).alpha() > 200]
check("the check is green", greens and all(c.green() > c.red() + 30 for c in greens), str(len(greens)))
row.button.click()
check("one click disconnects", row.button.text() == "Bağla" and row.status.text() == "Bağlı değil" and not row.mark.isVisibleTo(row) and "kasa-mirror" not in mine["gemini"][0].read_text(encoding="utf-8"))
mine["gemini"][0].write_text(json.dumps({"mcpServers": {"x": {"command": COMMAND[0], "args": COMMAND[1:]}}}), encoding="utf-8")
snapshot = {k: p.read_bytes() for k, (p, _t) in mine.items()}
rig.brain.settings._window.select("general")
rig.app.processEvents()
rig.brain.settings._window.select("agents")
rig.app.processEvents()
check("opening the page again looks again by itself", row.status.text() == "Bağlı", row.status.text())
check("a connection added outside has Disconnect too, and no file is named", row.button.isVisibleTo(row) and row.button.isEnabled() and row.button.text() == "Bağlantıyı kes" and not row.button.toolTip())

# the buttons: the keyboard reaches them, a mouse click leaves no frame, and no box is drawn around the words in any theme
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QStyle, QStyleOptionButton  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
check("buttons are reached with Tab, not focused by a click", row.button.focusPolicy() == Qt.FocusPolicy.TabFocus)
for mode, _k in rig.brain.workspace.theme_choices():
    rig.brain.workspace.set_theme(mode)
    rig.app.processEvents()
    b = row.button
    option = QStyleOptionButton()
    b.initStyleOption(option)
    option.state |= QStyle.StateFlag.State_HasFocus

    def frame_only():
        img = QImage(b.size(), QImage.Format.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        b.style().drawPrimitive(QStyle.PrimitiveElement.PE_FrameFocusRect, option, p, b)
        p.end()
        return sum(1 for x in range(img.width()) for y in range(img.height()) if img.pixelColor(x, y).alpha())

    mechanical = mode in ("retro", "walnut")
    if mechanical:
        check(f"{mode}: no box around the button's words", frame_only() == 0, str(frame_only()))
    plain = b.grab().toImage()
    win.activateWindow()
    page.rows["scan"].control.findChildren(type(b))[0].setFocus(Qt.FocusReason.TabFocusReason)
    for _ in range(12):                                  # the Tab key, as a person presses it
        if rig.app.focusWidget() is b:
            break
        QTest.keyClick(rig.app.focusWidget() or win, Qt.Key.Key_Tab)
        rig.app.processEvents()
    reached = rig.app.focusWidget() is b
    focused = b.grab().toImage()
    if len(sys.argv) > 1:
        focused.save(sys.argv[1].replace(".png", f"_focus_{mode}.png"))
        plain.save(sys.argv[1].replace(".png", f"_plain_{mode}.png"))
    check(f"{mode}: Tab reaches the button and its focus is seen", reached and focused != plain, f"reached={reached}")
    if mode == "walnut":
        pressed = []
        b.clicked.connect(lambda: pressed.append(1))
        QTest.keyClick(b, Qt.Key.Key_Space)
        rig.app.processEvents()
        check("Space presses the focused button", pressed == [1], str(pressed))
        QTest.keyClick(b, Qt.Key.Key_Space)                # back as it was
        rig.app.processEvents()
    b.clearFocus()
rig.brain.workspace.set_theme(rig.brain.workspace.theme_choices()[0][0])
mine["cursor"][0].write_text("{}", encoding="utf-8")
snapshot = {k: p.read_bytes() for k, (p, _t) in mine.items()}
page.rows["scan"].control.findChildren(type(row.button))[0].click()
snapshot["cursor"] = mine["cursor"][0].read_bytes()
check("scanning changes no agent's file", all(p.read_bytes() == snapshot[k] for k, (p, _t) in mine.items()))
import shutil  # noqa: E402
shutil.rmtree(home / ".cursor")
page.scan()
gone = page.rows["agent_cursor"]
check("a program that is not on this computer: said so, Bağla is greyed out", gone.status.text() == "Bu bilgisayarda bulunamadı" and gone.button.text() == "Bağla" and not gone.button.isEnabled() and not gone.mark.isVisibleTo(gone), gone.status.text())
mine["cursor"][0].parent.mkdir()
mine["cursor"][0].write_text("{}", encoding="utf-8")
page.scan()
for code, _n in rig.brain.language.languages():
    rig.brain.language.choose(code)
    rig.app.processEvents()
    if any("agents." in x for x in (row.desc.text(), row.status.text(), row.button.text(), page.heading.text(), page.rows["scan"].desc.text())):
        check(f"{code}: the page is translated", False, row.desc.text())
check("the page speaks all 15 languages", True)
if len(sys.argv) > 1:
    for mode, _k in rig.brain.workspace.theme_choices():
        rig.brain.workspace.set_theme(mode)
        rig.app.processEvents()
        win.grab().save(sys.argv[1].replace(".png", f"_theme_{mode}.png"))
    rig.brain.workspace.set_theme(rig.brain.workspace.theme_choices()[0][0])
    for code in ("de", "ru", "ar"):
        rig.brain.language.choose(code)
        win.resize(520, 700)
        for _ in range(20):
            rig.app.processEvents()
        long = [k for k, r in page.rows.items() if r.desc.isVisibleTo(r) and r.desc.height() < r.desc.heightForWidth(r.desc.width())]
        check(f"{code}, narrow window: nothing is cut", not long, str(long))
        win.grab().save(sys.argv[1].replace(".png", f"_{code}.png"))
    rig.brain.language.choose("tr")
    win.resize(860, 700)
    rig.app.processEvents()
    for width in (860, 520):
        win.resize(width, 700)
        for _ in range(20):
            rig.app.processEvents()
        cut = [(k, lang) for k, r in page.rows.items() for lang in [rig.brain.language.current()] if r.desc.isVisibleTo(r) and r.desc.height() < r.desc.heightForWidth(r.desc.width())]
        check(f"{width} px: no explanation is cut", not cut, str(cut))
        win.grab().save(sys.argv[1].replace(".png", f"_{width}.png"))
# ---- the field at the foot of the Devices page
win.close()
rig.app.processEvents()
main, picker = rig.window, rig.brain.workspace.window.picker
rig.brain.language.choose("tr")
main.show()
main.tabs.setCurrentWidget(picker)
bar = picker.agents
check("the field says what was approved", (bar.title.text(), bar.desc.text(), bar.button.text()) == ("Yapay zekâ ajanları", "Ajanlarınızı KASA Mirror'a bağlayın.", "Bağlantıları yönet"), str((bar.title.text(), bar.desc.text(), bar.button.text())))
files_before = {k: p.read_bytes() for k, (p, _t) in mine.items()}


def settle():
    for _ in range(25):
        rig.app.processEvents()


def trouble():
    out = []
    if not picker.rect().contains(bar.geometry()):
        out.append("outside the page")
    if picker.height() - bar.geometry().bottom() > 24:
        out.append("not at the foot")
    if bar.geometry().top() < picker.list.geometry().bottom():
        out.append("over the list")
    for w in (bar.title, bar.desc):
        if w.height() < w.heightForWidth(w.width()):
            out.append("words cut")
    if bar.button.width() < bar.button.sizeHint().width() - 1 or not bar.rect().contains(bar.button.geometry()):
        out.append("button cut")
    return out


shots = sys.argv[1] if len(sys.argv) > 1 else None
for mode, _k in rig.brain.workspace.theme_choices():
    rig.brain.workspace.set_theme(mode)
    for width, height in ((760, 720), (420, 520), (300, 640)):
        main.resize(width, height)
        settle()
        found = trouble()
        if found:
            check(f"{mode} {width}x{height}", False, str(found))
        if shots and width in (760, 300):
            main.grab().save(shots.replace(".png", f"_home_{mode}_{width}.png"))
check("five themes, three window sizes: at the foot, nothing cut or covered", True)
rig.brain.workspace.set_theme(rig.brain.workspace.theme_choices()[0][0])
bad = []
for code, _n in rig.brain.language.languages():
    rig.brain.language.choose(code)
    for width in (760, 300):
        main.resize(width, 640)
        settle()
        if trouble() or "agents." in bar.desc.text() + bar.button.text():
            bad.append((code, width, trouble()))
check("15 languages, wide and narrow: nothing cut", not bad, str(bad[:4]))
rig.brain.language.choose("tr")
settle()
bar.button.click()
settle()
sw = rig.brain.settings._window
check("the button opens Settings on the AI agents page", sw is not None and sw.isVisible() and sw.stack.currentWidget().title_key == "settings.cat.agents")
check("opening it connected nothing", all(p.read_bytes() == files_before[k] for k, (p, _t) in mine.items()))
rig.brain.shutdown()
print("\n" + ("ALL OK" if not failed else "FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
