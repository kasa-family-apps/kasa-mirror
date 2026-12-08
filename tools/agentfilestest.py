# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Agent arm, the file window, no phone: an agent uses the existing file manager as a person does. The commands are called in this process
(the pipe is tested by tools/agenttest.py); a question's own loop (rename, delete) runs inside this process's event loop, as in the program.  Run: python tools/agentfilestest.py"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

os.environ["KASA_MIRROR_AGENT_PIPE_TAG"] = "-files-%d" % os.getpid()
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasaagent_home_")           # (the person's settings are not touched)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from kasamirror.arms.agent import COMMANDS, Call, guards  # noqa: E402

failed = []


def check(label, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + label + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        failed.append(label)


rig = Rig("en")
brain, app = rig.brain, rig.app
brain.workspace.apply_look(app)
arm = brain.agent
arm.start()
base = Path(tempfile.mkdtemp(prefix="kasaagent_scope_"))
(base / "allowed" / "sub").mkdir(parents=True)
(base / "secret").mkdir()
for rel in ("allowed/a.txt", "allowed/b.txt", "allowed/sub/c.txt", "secret/s.txt"):
    (base / rel).write_text("x")
def pump(sec=0.5):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def C(cmd, **a):
    guards.Guard.human_until.clear()                     # (a person near the mouse during the run would pause the agent: not what is tested here)
    try:
        return COMMANDS[cmd].run(Call(arm.shared), a)
    except PermissionError as e:
        return {"error": str(e)}
    except KeyError as e:
        return {"error": "KeyError:" + str(e)}


def entry(menu, start):
    return next(x for x in menu if x["text"].startswith(start))


brain.transfer.show()
pump(0.8)
wins = C("agent.windows")["windows"]
fw = next(w for w in wins if w["title"] == "File transfer")
nodes = C("ui.tree", window=fw["id"])["nodes"]
views = [n for n in nodes if n["class"] == "FileList"]
check("the file window's two lists are found by an agent", len(views) == 2)
pc = views[0]["ref"]
C("files.goto", ref=pc, path=str(base / "allowed"))
pump(0.8)
rows = C("ui.items", ref=pc)["rows"]
check("a folder opens in the file manager and its rows are read", sorted(r["text"] for r in rows) == ["a.txt", "b.txt", "sub"], str(rows))
check("the folder listing command works", {e["name"] for e in C("files.list", path=str(base / "allowed"))["entries"]} >= {"a.txt", "b.txt", "sub"})
C("ui.click", ref=next(n for n in nodes if n["name"] == "Up")["ref"])
pump(0.8)
rows = C("ui.items", ref=pc)["rows"]
check("Up goes to the folder above, as for a person", {"allowed", "secret"} <= {r["text"] for r in rows}, str(rows)[:200])
C("files.goto", ref=pc, path=str(base / "allowed"))
pump(0.8)

# the right-click menu, copy and paste into another allowed folder
row = lambda name: next(r["row"] for r in C("ui.items", ref=pc)["rows"] if r["text"] == name)
C("ui.context", ref=pc, row=row("a.txt"))
pump(0.5)
menu = C("ui.popup")["menu"] or []
names = [x["text"] for x in menu]
check("the right-click menu opens without being drawn and its entries are read", all(any(n.startswith(k) for n in names) for k in ("Open", "Copy", "Paste", "Rename", "Delete", "Properties")), str(names))
C("ui.trigger", ref=entry(menu, "Copy")["ref"])
pump(0.3)
C("files.goto", ref=pc, path=str(base / "allowed" / "sub"))
pump(0.8)
C("ui.context", ref=pc)
pump(0.5)
C("ui.trigger", ref=entry(C("ui.popup")["menu"], "Paste")["ref"])
pump(2.5)
check("copy and paste into another allowed folder make the copy", (base / "allowed" / "sub" / "a.txt").exists(), str(sorted(x.name for x in (base / "allowed" / "sub").iterdir())))
C("files.goto", ref=pc, path=str(base / "allowed"))
pump(0.8)


# a question's own loop: rename (answered by the agent) and delete (the agent answers both)
ref_ren = {}


def rename_answer():
    ws = C("agent.windows")["windows"]
    d = next(w for w in ws if w["modal"])
    t = C("ui.tree", window=d["id"])["nodes"]
    C("ui.type", ref=next(n for n in t if n["role"] == "textbox")["ref"], text="renamed.txt")
    ok = next(n for n in t if n["role"] == "button" and n["name"].replace("&", "") in ("OK", "Ok"))
    QTimer.singleShot(300, lambda: C("ui.click", ref=ok["ref"]))


C("ui.context", ref=pc, row=row("a.txt"))
pump(0.5)
ren = entry(C("ui.popup")["menu"], "Rename")
QTimer.singleShot(800, rename_answer)
C("ui.trigger", ref=ren["ref"])
pump(2.5)
check("the rename question is answered by the agent (no needless ban)", (base / "allowed" / "renamed.txt").exists(), str(sorted(x.name for x in (base / "allowed").iterdir())))
res = {}


def delete_probe():
    q = next(w for w in C("agent.windows")["windows"] if w["class"] == "QMessageBox")
    t = C("ui.tree", window=q["id"])["nodes"]
    yes = next(n for n in t if n["role"] == "button" and n["name"].replace("&", "") not in ("No", "Cancel"))
    res["yes"] = C("ui.click", ref=yes["ref"])


C("ui.context", ref=pc, row=row("renamed.txt"))
pump(0.5)
dele = entry(C("ui.popup")["menu"], "Delete")
QTimer.singleShot(800, delete_probe)
C("ui.trigger", ref=dele["ref"])
pump(3.0)
check("the agent deletes with the program's own question, as a person does", res.get("yes", {}).get("dispatched") and not (base / "allowed" / "renamed.txt").exists(), str(res))

# native choosers answered beforehand, windows
C("files.answer_dialog", path=str(base / "allowed"))
with guards.Mark():
    got1 = QFileDialog.getExistingDirectory(None, "x")
    got2 = QFileDialog.getExistingDirectory(None, "x")
check("a chooser answered beforehand gives that path once, then is cancelled again", got1 == os.path.realpath(str(base / "allowed")) and got2 == "", f"{got1!r} {got2!r}")
check("another window can be minimized and restored", C("window.set", window=fw["id"], op="minimize").get("done") and C("window.set", window=fw["id"], op="restore").get("done"))
C("window.set", window=fw["id"], op="close")
pump(0.4)
arm.shutdown()
shutil.rmtree(base, ignore_errors=True)
brain.shutdown()
print("\n" + ("ALL OK" if not failed else "FAILED: " + "; ".join(failed)))
sys.exit(1 if failed else 0)
