# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The file window's right-click menu (DOSYA-MENU-01), without a phone:  python tools/nophone.py transfermenutest
Everything happens in throw-away folders. The phone side is checked twice: the phone's own shell commands (the real PhoneEndpoint code) against a small simulated phone shell on a folder,
and the whole window flow against a stand-in phone that is a folder (its paths are the phone's way). No adb call is made, no real phone is touched, the real Recycle Bin is not touched
(the Recycle Bin call is replaced by one that moves to a folder of the test; its Windows call is checked separately and only up to its safety guard).
  1  rules: names, no overwrite, protected places, risky types, a folder is never pasted into itself
  2  this computer: rename, new folder, delete (to the bin) with their refusals
  3  the phone's commands: rename, new folder, delete, protected paths, info
  4  the copy job says which chosen items are COMPLETE (every file written and checked); a skip, a failure or a cancel keeps an item back
  5  the window: the menu's entries for each pick, copy and paste, cut and paste (the original leaves only after the check), delete asks first (Enter = no), rename, new folder, open,
     open with, properties, the top list of drives, the stand-in phone as source and as destination
  6  the 15 languages, four themes, a long word, right to left."""
import json
import os
import shlex
import shutil
import stat
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-menu-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, QTimer, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QInputDialog, QMessageBox, QWidget  # noqa: E402
from kasamirror.arms.transfer.menu import FileMenu  # noqa: E402

from kasamirror.arms.transfer import endpoints, engine, fileops, menu as menu_mod, panel as panel_mod  # noqa: E402
from kasamirror.arms.transfer import properties as props_mod  # noqa: E402
from kasamirror.arms.transfer.endpoints import PcEndpoint, PhoneEndpoint, TransferError  # noqa: E402
from kasamirror.arms.transfer.window import TransferWindow  # noqa: E402
from kasamirror.ports import tr  # noqa: E402

import faulthandler  # noqa: E402

faulthandler.dump_traceback_later(int(os.environ.get("KASA_TEST_DUMP", "0")) or 3600, exit=True)          # (a hung test shows where it stands instead of waiting for ever)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


root = Path(tempfile.mkdtemp(prefix="kasa-menu-files-"))
bin_dir = root / "_bin"
bin_dir.mkdir()


def fake_recycle(paths):
    """The test's Recycle Bin: a folder. (The real call is checked only up to its guard, below.)"""
    for p in paths:
        endpoints._guard_pc(p)
        shutil.move(p, str(bin_dir / (os.path.basename(p.rstrip("\\/")) + "." + str(time.time_ns()))))


endpoints.recycle = fake_recycle

class FakeClipboard:
    """The test never touches the owner's real Windows clipboard."""
    def __init__(self):
        self.data = None

    def mimeData(self):          # noqa: N802
        return self.data

    def setMimeData(self, d):    # noqa: N802
        self.data = d

    def clear(self):
        self.data = None


QApplication.clipboard = staticmethod(lambda _c=FakeClipboard(): _c)
rig = Rig("en")
app, brain = rig.app, rig.brain
ws = brain.workspace
ws.apply_look(app)


def pump(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait(cond, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def make(path: Path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# =====================================================================================================================================================
# 1. rules
# =====================================================================================================================================================
check("names on this computer: a good name passes; empty, a forbidden character, a trailing dot or space, a reserved word and a long one are refused",
      endpoints.name_problem(False, "photo 1.jpg") == "" and endpoints.name_problem(False, "") == "xfer.menu.err.name_empty" and endpoints.name_problem(False, "   ") == "xfer.menu.err.name_empty"
      and all(endpoints.name_problem(False, n) == "xfer.menu.err.name_bad" for n in ("a:b", "a/b", "a\\b", "a?", 'a"b', "x.", "x ", "CON", "nul.txt", "a" * 256)))
check("names on a phone: a slash, '.', '..', an empty name are refused; anything else passes", all(endpoints.name_problem(True, n) == "xfer.menu.err.name_bad" for n in ("a/b", ".", "..")) and endpoints.name_problem(True, "ü ö.jpg") == "" and endpoints.name_problem(True, "") == "xfer.menu.err.name_empty")
check("a folder is never pasted into itself or below itself", fileops.is_inside(str(root / "a" / "b"), str(root / "a"), "pc") and fileops.is_inside(str(root / "a"), str(root / "a"), "pc") and not fileops.is_inside(str(root / "ab"), str(root / "a"), "pc")
      and fileops.is_inside("/sdcard/A/B", "/sdcard/A", "S1") and not fileops.is_inside("/sdcard/AB", "/sdcard/A", "S1"))
check("types that can run programs are asked about before they are opened; documents are not", all(fileops.risky(n) for n in ("setup.EXE", "run.bat", "x.ps1", "a.lnk", "m.msi")) and not any(fileops.risky(n) for n in ("a.jpg", "b.pdf", "c.txt", "d.mp4")))
try:
    endpoints.recycle.__wrapped__
except AttributeError:
    pass
real_guard_ok = True
for bad in ("", "C:\\", os.path.abspath(os.sep)):
    try:
        endpoints._guard_pc(bad)
        real_guard_ok = False
    except TransferError as exc:
        real_guard_ok = real_guard_ok and exc.key == "xfer.menu.err.protected"
check("this computer: a drive, a drive's top or an empty path is never renamed or deleted (the guard of the real Recycle Bin call)", real_guard_ok)

# =====================================================================================================================================================
# 2. this computer
# =====================================================================================================================================================
pc = PcEndpoint()
d2 = root / "pc"
f1 = make(d2 / "one.txt", "hello")
d2.joinpath("sub").mkdir()
make(d2 / "sub" / "inner.txt", "inner")
new = fileops.rename_item(pc, str(f1), "two.txt")
check("rename: the item has its new name, the old one is gone, the content is the same", Path(new).name == "two.txt" and Path(new).read_text() == "hello" and not f1.exists())
make(d2 / "taken.txt", "keep me")
try:
    fileops.rename_item(pc, new, "taken.txt")
    refused = False
except TransferError as exc:
    refused = exc.key == "xfer.menu.err.exists"
check("rename to a name that is taken is refused: nothing is replaced", refused and (d2 / "taken.txt").read_text() == "keep me" and Path(new).exists())
try:
    fileops.rename_item(pc, new, "bad:name")
    refused = False
except TransferError as exc:
    refused = exc.key == "xfer.menu.err.name_bad"
check("rename to a name Windows cannot have is refused (never repaired silently)", refused and Path(new).exists())
case = fileops.rename_item(pc, new, "TWO.txt")
check("a change of capital letters only is allowed", Path(case).name == "TWO.txt")
a = fileops.new_folder(pc, str(d2), "New folder")
b = fileops.new_folder(pc, str(d2), "New folder")
check("new folder: a free name; a second one does not replace the first ('New folder (2)')", Path(a).name == "New folder" and Path(b).name == "New folder (2)" and Path(a).is_dir() and Path(b).is_dir())
try:
    pc.mkdir(a)
    refused = False
except TransferError as exc:
    refused = exc.key == "xfer.menu.err.exists"
check("making a folder whose name exists is an error, never silently accepted", refused)
n = fileops.delete_items(pc, [str(d2 / "taken.txt"), str(d2 / "sub")])
check("delete (to the bin): both items left the folder and are in the bin, nothing else was touched", n == 2 and not (d2 / "taken.txt").exists() and not (d2 / "sub").exists() and len(list(bin_dir.iterdir())) == 2 and Path(case).exists())
try:
    fileops.delete_items(pc, ["C:\\"])
    refused = False
except TransferError as exc:
    refused = exc.key == "xfer.menu.err.protected"
check("a drive cannot be deleted", refused)

# =====================================================================================================================================================
# 3. the phone's commands (the real PhoneEndpoint code against a simulated phone shell on a folder)
# =====================================================================================================================================================
phone_root = root / "phone_fs"
(phone_root / "sdcard").mkdir(parents=True)
(phone_root / "storage" / "ABCD-1234").mkdir(parents=True)
log: list = []


def host_path(p: str) -> str:
    return str(phone_root / p.lstrip("/").replace("/", os.sep))


def fake_sh(self, command: str, timeout: float = 20):
    log.append(command)
    parts = shlex.split(command)
    out, code = "", 0
    if parts[0] == "test":
        flag, p = parts[1], host_path(parts[2])
        code = 0 if (os.path.exists(p) if flag == "-e" else os.path.isdir(p)) else 1
    elif parts[0] == "mv":
        a, b = parts[-2], parts[-1]
        if not os.path.exists(host_path(b)):
            shutil.move(host_path(a), host_path(b))
    elif parts[0] == "mkdir":
        try:
            os.mkdir(host_path(parts[-1]))
        except OSError:
            code = 1
    elif parts[0] == "rm":
        p = host_path(parts[-1])
        shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else (os.path.exists(p) and os.remove(p))
    elif parts[0] == "stat":
        p = host_path(parts[-1])
        if os.path.exists(p):
            st = os.stat(p)
            out = f"{'directory' if os.path.isdir(p) else 'regular file'}|{0 if os.path.isdir(p) else st.st_size}|{int(st.st_mtime)}|{os.path.basename(p)}\n"
        else:
            code = 1
    return SimpleNamespace(returncode=code, stdout=out)


PhoneEndpoint._sh = fake_sh
ph = PhoneEndpoint("S22")
make(Path(host_path("/sdcard/DCIM/Camera/IMG1.jpg")), "pic")
r = fileops.rename_item(ph, "/sdcard/DCIM/Camera/IMG1.jpg", "Holiday.jpg")
check("phone: rename uses 'mv -n' with the names quoted, the item has the new name and the old one is gone", r == "/sdcard/DCIM/Camera/Holiday.jpg" and Path(host_path(r)).exists() and not Path(host_path("/sdcard/DCIM/Camera/IMG1.jpg")).exists()
      and any(c.startswith("mv -n -- ") for c in log))
make(Path(host_path("/sdcard/DCIM/Camera/Other.jpg")), "other")
try:
    fileops.rename_item(ph, r, "Other.jpg")
    refused = False
except TransferError as exc:
    refused = exc.key == "xfer.menu.err.exists"
check("phone: rename to a taken name is refused and both files are as they were", refused and Path(host_path("/sdcard/DCIM/Camera/Other.jpg")).read_text() == "other" and Path(host_path(r)).exists())
p1 = fileops.new_folder(ph, "/sdcard/DCIM", "New folder")
p2 = fileops.new_folder(ph, "/sdcard/DCIM", "New folder")
check("phone: new folder, then 'New folder (2)'", p1.endswith("/New folder") and p2.endswith("/New folder (2)") and Path(host_path(p1)).is_dir() and Path(host_path(p2)).is_dir())
protected = []
for bad in ("/sdcard", "/sdcard/", "/storage/ABCD-1234", "/system/bin/sh", "/sdcard/../data", "/storage/emulated/0", "/"):
    try:
        ph.delete([bad])
        protected.append(("deleted", bad))
    except TransferError as exc:
        if exc.key != "xfer.menu.err.protected":
            protected.append((exc.key, bad))
check("phone: a storage, a path outside the storages, '..' and the root are never deleted (the whole phone is protected)", not protected, str(protected))
for bad in ("/sdcard", "/storage/ABCD-1234", "/etc/hosts"):
    try:
        ph.rename(bad, "x")
        protected.append(("renamed", bad))
    except TransferError:
        pass
check("phone: a storage or a path outside the storages is never renamed", not protected, str(protected))
make(Path(host_path("/sdcard/Docs/a.txt")), "a")
make(Path(host_path("/sdcard/Docs/sub/b.txt")), "b")
ph.delete(["/sdcard/Docs"])
check("phone: delete removes the folder with everything in it, only that", not Path(host_path("/sdcard/Docs")).exists() and Path(host_path("/sdcard/DCIM")).exists())
info = ph.info("/sdcard/DCIM/Camera/Holiday.jpg")
check("phone: info answers name, size and time", info.name == "Holiday.jpg" and info.size == 3 and not info.is_dir and info.mtime > 0)

# =====================================================================================================================================================
# 4. the copy job says what arrived complete
# =====================================================================================================================================================
class Sink:
    def __init__(self, job):
        self.out = None
        self.conflicts = []
        job.finished.connect(lambda o: setattr(self, "out", o))
        job.conflict.connect(lambda name: (self.conflicts.append(name), job.answer(self.choice, False)))
    choice = engine.SKIP


def run_job(src, paths, dst, folder, choice=engine.SKIP, cancel_after_first=False, seconds=15):
    job = engine.TransferJob(src, dst, paths, folder)
    sink = Sink(job)
    sink.choice = choice
    if cancel_after_first:
        job.progress.connect(lambda p: job.cancel())
    job.start()
    assert wait(lambda: sink.out is not None, seconds), "the copy job did not finish"
    return sink


s4, t4 = root / "s4", root / "t4"
make(s4 / "a.txt", "A" * 10)
make(s4 / "dir" / "b.txt", "B" * 20)
make(s4 / "dir" / "c.txt", "C" * 30)
make(s4 / "e.txt", "E")
t4.mkdir()
sink = run_job(pc, [str(s4 / "a.txt"), str(s4 / "dir"), str(s4 / "e.txt")], pc, str(t4))
check("every file arrived and was checked: every chosen item is complete", sorted(sink.out.complete) == sorted([str(s4 / "a.txt"), str(s4 / "dir"), str(s4 / "e.txt")]) and sink.out.done == 4 and not sink.out.failed,
      str(sink.out.complete))
t4b = root / "t4b"
make(t4b / "dir" / "c.txt", "already here")                   # one file of the folder 'dir' already exists in the destination: the user says skip
sink = run_job(pc, [str(s4 / "a.txt"), str(s4 / "dir")], pc, str(t4b), choice=engine.SKIP)
check("a skipped file keeps its whole folder back (the folder is not complete), the other item is complete", sink.out.complete == [str(s4 / "a.txt")] and sink.out.skipped == 1 and (t4b / "dir" / "c.txt").read_text() == "already here", str(sink.out.complete))
t4c = root / "t4c"
make(t4c / "e.txt", "already here")
sink = run_job(pc, [str(s4 / "e.txt")], pc, str(t4c), choice=engine.REPLACE)
check("a replaced file (the user's own choice) is complete, written and checked", sink.out.complete == [str(s4 / "e.txt")] and (t4c / "e.txt").read_text() == "E")
t4d = root / "t4d"
t4d.mkdir()
big = make(s4 / "big.bin", "")
big.write_bytes(os.urandom(64 * 1024 * 1024))                # (big enough that the cancel always arrives while it is still copying)
sink = run_job(pc, [str(big)], pc, str(t4d), cancel_after_first=True)
check("a cancel leaves nothing complete and no half file in the destination", sink.out.cancelled and sink.out.complete == [] and not any(t4d.iterdir()), str(list(t4d.iterdir())))
real_open = endpoints.PcEndpoint.open_read


def broken_read(self, path):
    if path.endswith("c.txt"):
        raise TransferError("xfer.err.read", reason="denied")
    return real_open(self, path)


endpoints.PcEndpoint.open_read = broken_read
t4e = root / "t4e"
t4e.mkdir()
sink = run_job(pc, [str(s4 / "a.txt"), str(s4 / "dir")], pc, str(t4e))
endpoints.PcEndpoint.open_read = real_open
check("a file that could not be read keeps its folder back; the item without trouble is complete", sink.out.complete == [str(s4 / "a.txt")] and len(sink.out.failed) == 1, str(sink.out.complete))

# =====================================================================================================================================================
# 5. the window
# =====================================================================================================================================================
class FakePhone(PcEndpoint):
    """A phone that is a folder: its paths are written the phone's way (what the window sees); only what a phone is differs (no Recycle Bin: a delete is for good)."""
    is_phone = True
    base = root / "fakephone"

    def __init__(self, key="FAKE"):
        self.key = key

    def home(self):
        return str(self.base)

    def roots(self):
        return [str(self.base)]

    def delete(self, paths):
        for p in paths:
            if not str(p).startswith(str(self.base)) or os.path.normcase(str(p)) == os.path.normcase(str(self.base)):
                raise TransferError("xfer.menu.err.protected")
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)


FakePhone.base.mkdir()
real_endpoint_for = endpoints.endpoint_for
fake_for = lambda key: FakePhone(key) if key == "FAKE" else real_endpoint_for(key)  # noqa: E731
for module in (endpoints, panel_mod, menu_mod):
    module.endpoint_for = fake_for
import kasamirror.arms.transfer.window as window_mod  # noqa: E402

w = TransferWindow()
w.resize(1000, 640)
w.show()
w.set_devices([])
pump(0.3)
left, right = w.left, w.right
fm = w.menu
dialogs = {"ask": None, "name": None, "opened": [], "with": [], "question": QMessageBox.StandardButton.Yes}
FileMenu._ask_name = lambda self, old, keep_extension=False: (dialogs["name"], dialogs["name"] is not None)          # (the rename window is checked on its own, with its real buttons, in part 6)
QMessageBox.question = staticmethod(lambda *a, **k: dialogs["question"])
fileops.open_default = lambda path: dialogs["opened"].append(path)
fileops.open_with = lambda path: dialogs["with"].append(path)


def delete_answer(answer_yes: bool):
    """The delete question is a real dialog: it is answered by clicking its button (the one under Enter is 'Cancel')."""
    def click():
        box = QApplication.activeModalWidget()
        if box is None:
            QTimer.singleShot(50, click)
            return
        dialogs["text"] = box.text()
        dialogs["default"] = box.defaultButton().text() if box.defaultButton() else ""
        for b in box.buttons():
            if (b.text() == tr("xfer.menu.delete")) == answer_yes:
                b.click()
                return
    QTimer.singleShot(50, click)


def show(pane, folder):
    pane.choose(pane.key, folder) if pane.key != "pc" else pane.choose("pc", folder)
    assert wait(lambda: pane._shown and not pane._filling and (pane._rows or pane._status_error or pane._entries == [] and pane._gen > 0), 10)
    pump(0.3)


def pick(pane, *names):
    pane.list.clearSelection()
    assert wait(lambda: all(any(os.path.basename(p) == n for p in pane._items) for n in names), 8), f"{names} not listed in {pane.folder}: {[os.path.basename(p) for p in pane._items]}"
    for n in names:
        path = next(p for p in pane._items if os.path.basename(p) == n)
        pane._items[path].setSelected(True)
    pump(0.1)
    return [p for p in pane._items if os.path.basename(p) in names]


d5 = root / "win"
src_dir, dst_dir = d5 / "src", d5 / "dst"
make(src_dir / "doc.txt", "document")
make(src_dir / "setup.exe", "MZ")
make(src_dir / "folder" / "x.txt", "x" * 1000)
make(src_dir / "folder" / "deep" / "y.txt", "y" * 2000)
dst_dir.mkdir(parents=True)
show(left, str(src_dir))
show(right, str(dst_dir))

# -- which entries are usable
st = fm.state(left, "")
check("nothing picked, a folder shown: only Paste (if something is held), New folder and Properties of the folder can be used", st["new_folder"] and st["properties"] and not (st["open"] or st["cut"] or st["copy"] or st["rename"] or st["delete"] or st["open_with"] or st["paste"]))
pick(left, "doc.txt")
st = fm.state(left, "")
check("one file picked: Open, Open with, Cut, Copy, Rename, Delete, New folder, Properties are usable", all(st[k] for k in ("open", "open_with", "cut", "copy", "rename", "delete", "new_folder", "properties")) and not st["paste"])
pick(left, "folder")
st = fm.state(left, "")
check("one folder picked: Open is usable, Open with is not (a folder has no program)", st["open"] and not st["open_with"] and st["rename"])
pick(left, "doc.txt", "folder")
st = fm.state(left, "")
check("two items picked: Rename and Open are not usable, Cut, Copy and Delete are", not st["rename"] and not st["open"] and st["cut"] and st["copy"] and st["delete"])
menu = fm.build(left, "")
labels = [a.text() for a in menu.actions() if not a.isSeparator()]
check("the menu is a list in this order: Open, Open with, Cut, Copy, Paste, Rename, Delete, New folder, Properties",
      [t.split(chr(9))[0] for t in labels] == [tr(k) for k in ("xfer.menu.open", "xfer.menu.open_with", "xfer.menu.cut", "xfer.menu.copy", "xfer.menu.paste", "xfer.menu.rename", "xfer.menu.delete", "xfer.menu.new_folder", "xfer.menu.properties")], str(labels))

# -- copy and paste: the original stays
pick(left, "doc.txt")
fm.copy(left, left.selected_paths())
right.reload()
check("Paste is usable once something was copied", fm.state(right, "")["paste"])
fm.paste(right, str(dst_dir))
assert wait(lambda: not w.busy() and (dst_dir / "doc.txt").exists(), 15)
pump(0.5)
check("copy and paste: the file is in the other folder with the same content, the original is still there", (dst_dir / "doc.txt").read_text() == "document" and (src_dir / "doc.txt").exists())
fm.paste(right, str(dst_dir))                                   # the name is taken: the existing conflict question appears; answer 'keep both'
def conflict_keep():
    box = QApplication.activeModalWidget()
    if box is None:
        QTimer.singleShot(50, conflict_keep)
        return
    next(b for b in box.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton) if b.text() == tr("xfer.conflict.both")).click()
QTimer.singleShot(100, conflict_keep)
assert wait(lambda: (dst_dir / "doc (2).txt").exists() and not w.busy(), 15)
check("pasting where the name is taken asks (the existing question) and keeps both: nothing was replaced", (dst_dir / "doc.txt").read_text() == "document" and (dst_dir / "doc (2).txt").exists())

# -- a folder is never pasted into itself; a cut pasted in its own folder does nothing
pick(left, "folder")
fm.copy(left, left.selected_paths())
fm.paste(left, str(src_dir / "folder" / "deep"))
pump(0.3)
check("a folder cannot be pasted into itself or into a folder below it (told, nothing copied)", w.result.text() == tr("xfer.menu.paste_self") and not (src_dir / "folder" / "deep" / "folder").exists())
fm.cut(left, left.selected_paths())
fm.paste(left, str(src_dir))
pump(0.3)
check("a cut pasted into the folder it came from does nothing (told)", w.result.text() == tr("xfer.menu.paste_same") and (src_dir / "folder" / "x.txt").exists())

# -- a cut item is half transparent (as in File Explorer); copy, Esc and a paste bring it back
def alpha_of(pane, name):
    item = next(i for p_, i in pane._items.items() if p_.endswith(name))
    icon = item.icon(0) if hasattr(item, "icon") and callable(getattr(item, "treeWidget", None)) else item.icon()
    img = icon.pixmap(24, 24).toImage()
    return max(img.pixelColor(x, y).alpha() for x in range(img.width()) for y in range(img.height()))


pick(left, "doc.txt")
normal_alpha = alpha_of(left, "doc.txt")
fm.cut(left, left.selected_paths())
check("a cut file's picture is about half transparent; the one that was not cut is as before", alpha_of(left, "doc.txt") < normal_alpha * 0.6 and alpha_of(left, "folder") >= normal_alpha * 0.9, f"{alpha_of(left, 'doc.txt')} {normal_alpha}")
left._fill()
check("the half transparent picture is kept when the folder is read again", alpha_of(left, "doc.txt") < normal_alpha * 0.6)
fm.shortcut(left, "escape")
check("Esc cancels the cut: the picture is back to normal and nothing is waiting to be pasted", alpha_of(left, "doc.txt") >= normal_alpha * 0.9 and fm.clip.empty())
fm.cut(left, left.selected_paths())
fm.copy(left, left.selected_paths())
check("copying instead takes the transparency away (a copy leaves the original as it is)", alpha_of(left, "doc.txt") >= normal_alpha * 0.9)

# -- a picture's preview stays while the file is cut or copied (it is shown faded, not replaced by the drawn file icon)
from PySide6.QtGui import QColor, QImage  # noqa: E402
doc_path = next(p_ for p_ in left._items if p_.endswith("doc.txt"))
img = QImage(64, 64, QImage.Format.Format_ARGB32)
img.fill(QColor(220, 20, 20))
left._thumb_ready(left.thumbs.generation, doc_path, img)


def centre(pane, path):
    item = pane._items[path]
    pm = (item.icon(0) if hasattr(item, "treeWidget") and item.treeWidget() is not None else item.icon()).pixmap(24, 24).toImage()
    c = pm.pixelColor(12, 12)
    return c.red(), c.alpha()


pick(left, "doc.txt")
check("a preview is shown at full strength to begin with", centre(left, doc_path)[0] > 180 and centre(left, doc_path)[1] > 230, str(centre(left, doc_path)))
fm.copy(left, left.selected_paths())
check("copying keeps the preview exactly as it was (not the default file icon)", centre(left, doc_path)[0] > 180 and centre(left, doc_path)[1] > 230, str(centre(left, doc_path)))
fm.cut(left, left.selected_paths())
c0 = centre(left, doc_path)
check("cutting keeps the preview, shown half transparent (the same transparency as any cut item)", c0[0] > 180 and 90 < c0[1] < 150, str(c0))
fm.shortcut(left, "escape")
check("cancelling the cut brings the preview back at full strength", centre(left, doc_path)[0] > 180 and centre(left, doc_path)[1] > 230)
fm.cut(left, left.selected_paths())
img2 = QImage(64, 64, QImage.Format.Format_ARGB32)
img2.fill(QColor(20, 20, 220))
left._thumb_ready(left.thumbs.generation, doc_path, img2)
c1 = centre(left, doc_path)
check("a preview that arrives while the file is cut is shown faded too", c1[0] < 100 and 90 < c1[1] < 150, str(c1))
left.reload()
pump(0.4)
check("after a refresh every item is shown as usual (the cut stays on the clipboard for the paste)", not left._cut and not fm.clip.empty())
fm.clip = fileops.Clip() if "fileops" in globals() else fm.clip

# -- cut and paste: the original leaves only after the check
pick(left, "folder", "doc.txt")
before = {p.name: p.read_text() for p in (src_dir / "folder").rglob("*.txt")}
fm.cut(left, left.selected_paths())
move_to = d5 / "moved"
move_to.mkdir()
show(right, str(move_to))
fm.paste(right, str(move_to))
assert wait(lambda: not w.busy() and (move_to / "folder" / "deep" / "y.txt").exists() and not (src_dir / "folder").exists(), 20)
pump(0.5)
after = {p.name: p.read_text() for p in (move_to / "folder").rglob("*.txt")}
check("cut and paste: a folder with its sub-folder and a file arrived with the same content, and ONLY THEN the originals were taken from the source (to the bin)",
      after == before and (move_to / "doc.txt").read_text() == "document" and not (src_dir / "doc.txt").exists() and not (src_dir / "folder").exists() and (src_dir / "setup.exe").exists())
check("the originals went to the Recycle Bin (here: the test's bin), not for good: the checked files one by one, then the emptied folders", all(any(p.name.startswith(n + ".") for p in bin_dir.iterdir()) for n in ("doc.txt", "x.txt", "y.txt")))
check("the cut is used up by the paste (a second paste has nothing to move)", fm.clip.empty())

# -- cut and paste where a file is skipped: that original stays
show(left, str(move_to))
make(d5 / "back" / "folder" / "x.txt", "different content already there")
pick(left, "folder")
fm.cut(left, left.selected_paths())
back = d5 / "back"
show(right, str(back))
def conflict_skip():
    box = QApplication.activeModalWidget()
    if box is None:
        QTimer.singleShot(50, conflict_skip)
        return
    for b in box.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton):
        if b.text() == tr("xfer.conflict.all"):
            continue
    box.findChild(__import__("PySide6.QtWidgets", fromlist=["QCheckBox"]).QCheckBox).setChecked(True)
    next(b for b in box.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton) if b.text() == tr("xfer.conflict.skip")).click()
QTimer.singleShot(200, conflict_skip)
fm.paste(right, str(back))
assert wait(lambda: not w.busy(), 20)
pump(0.8)
check("cut and paste where the user skips a name that exists: the folder is NOT removed from the source (not everything was checked there), and nothing at the destination was replaced",
      (move_to / "folder" / "x.txt").exists() and (back / "folder" / "x.txt").read_text() == "different content already there")
check("... and the window says so (the original stays)", tr("xfer.menu.moved_kept", count=1) in w.result.text(), w.result.text())
fm.moved("pc", SimpleNamespace(cancelled=True, complete=[str(move_to / "folder")], moved_files=[str(move_to / "folder" / "x.txt")], moved_dirs=[(str(move_to / "folder"), str(move_to / "folder"))]), 1)      # a cancelled move: whatever the job says is complete, nothing is removed
pump(0.3)
check("a cancelled move removes nothing at all", (move_to / "folder" / "x.txt").exists())

# -- delete asks first; Enter says no
show(left, str(src_dir))
pick(left, "setup.exe")
delete_answer(False)
fm.delete(left, left.selected_paths())
pump(0.4)
check("delete asks first; the button under Enter is 'Cancel' (nothing is deleted by accident); answering no deletes nothing", dialogs["default"] == tr("xfer.cancel") and (src_dir / "setup.exe").exists() and "Recycle" in dialogs["text"], dialogs.get("text", ""))
delete_answer(True)
fm.delete(left, left.selected_paths())
assert wait(lambda: not (src_dir / "setup.exe").exists(), 10)
pump(0.5)
check("answering yes sends it to the Recycle Bin, the list shows it gone, the status says how many", not (src_dir / "setup.exe").exists() and tr("xfer.menu.deleted", count=1) in w.result.text() and "setup.exe" not in [os.path.basename(p) for p in left._items])

# -- rename and new folder
make(src_dir / "old.txt", "o")
left.reload()
pump(0.6)
pick(left, "old.txt")
dialogs["name"] = "new.txt"
fm.rename(left, left.selected_paths()[0])
assert wait(lambda: (src_dir / "new.txt").exists(), 10)
pump(0.6)
check("rename: the new name is on disk, the list shows it, and it is the picked item", (src_dir / "new.txt").read_text() == "o" and not (src_dir / "old.txt").exists() and [os.path.basename(p) for p in left.selected_paths()] == ["new.txt"],
      str([os.path.basename(p) for p in left.selected_paths()]))
# -- a changed extension asks first (the same question File Explorer asks); the same extension, in any letter case, does not
def ext_answer(answer_yes: bool):
    def click():
        box = QApplication.activeModalWidget()
        if box is None:
            QTimer.singleShot(50, click)
            return
        dialogs["ext_text"], dialogs["ext_default"] = box.text(), (box.defaultButton().text() if box.defaultButton() else "")
        for b in box.buttons():
            if (b.text() == tr("xfer.menu.ext_yes")) == answer_yes:
                b.click()
                return
    QTimer.singleShot(50, click)


make(src_dir / "ext.txt", "e")
left.reload()
pump(0.6)
pick(left, "ext.txt")
dialogs["name"] = "ext.png"
ext_answer(False)
fm.rename(left, left.selected_paths()[0])
pump(0.6)
check("a changed extension asks first; Enter says no (Cancel is the default); answering no leaves the file as it was", (src_dir / "ext.txt").exists() and not (src_dir / "ext.png").exists() and dialogs["ext_default"] == tr("xfer.cancel")
      and ".txt" in dialogs["ext_text"] and ".png" in dialogs["ext_text"], dialogs.get("ext_text", ""))
ext_answer(True)
fm.rename(left, left.selected_paths()[0])
assert wait(lambda: (src_dir / "ext.png").exists(), 10)
check("answering yes renames it with the new extension", (src_dir / "ext.png").exists() and not (src_dir / "ext.txt").exists())
left.reload()
pump(0.6)
pick(left, "ext.png")
dialogs["name"] = "ext2.PNG"
dialogs.pop("ext_text", None)
fm.rename(left, left.selected_paths()[0])
assert wait(lambda: (src_dir / "ext2.PNG").exists(), 10)
check("the same extension in another letter case does not ask", "ext_text" not in dialogs and (src_dir / "ext2.PNG").exists())
(src_dir / "ext2.PNG").rename(src_dir / "ext.txt")
left.reload()
pump(0.6)
make(src_dir / "taken.txt", "t")
left.reload()
pump(0.6)
pick(left, "new.txt")
dialogs["name"] = "taken.txt"
fm.rename(left, left.selected_paths()[0])
pump(0.8)
check("rename to a taken name: told, nothing replaced, both files are as they were", (src_dir / "taken.txt").read_text() == "t" and (src_dir / "new.txt").exists() and w.result.text() == tr("xfer.menu.err.exists"), w.result.text())
fm.new_folder(left, str(src_dir))
assert wait(lambda: (src_dir / tr("xfer.menu.new_folder_name")).is_dir(), 10)
pump(0.6)
check("new folder: made with the translated name and it is the picked item, ready to be renamed", [os.path.basename(p) for p in left.selected_paths()] == [tr("xfer.menu.new_folder_name")], str(left.selected_paths()))

# -- open and open with, risky types
make(src_dir / "run.bat", "echo")
left.reload()
pump(0.6)
pick(left, "taken.txt")
fm.open_item(left, left.selected_paths()[0])
check("Open on a file of this computer opens it with the program Windows has for it", dialogs["opened"] == [str(src_dir / "taken.txt")])
dialogs["opened"].clear()
fm.open_with(left, left.selected_paths()[0])
check("Open with calls Windows' own 'Open with'", dialogs["with"] == [str(src_dir / "taken.txt")])
pick(left, "run.bat")
dialogs["question"] = QMessageBox.StandardButton.No
fm.open_item(left, left.selected_paths()[0])
check("a file that can run programs is not opened when the question is answered no", dialogs["opened"] == [])
dialogs["question"] = QMessageBox.StandardButton.Yes
fm.open_item(left, left.selected_paths()[0])
check("... and is opened when the user says yes", dialogs["opened"] == [str(src_dir / "run.bat")])
pick(left, tr("xfer.menu.new_folder_name"))
fm.open_item(left, left.selected_paths()[0])
assert wait(lambda: left.folder == str(src_dir / tr("xfer.menu.new_folder_name")), 5)
check("Open on a folder enters it", left.folder == str(src_dir / tr("xfer.menu.new_folder_name")))
show(left, str(src_dir))

# -- properties
shown = {}
props_mod.PropertiesDialog.exec = lambda self: shown.setdefault("dlg", self) and None
make(src_dir / "folder2" / "p.txt", "12345")
make(src_dir / "folder2" / "sub" / "q.txt", "1234567890")
left.reload()
pump(0.6)
pick(left, "folder2")
fm.properties(left, left.selected_paths())
dlg = shown["dlg"]
assert wait(lambda: "calculating" not in dlg.values["size"].text().lower() and tr("xfer.prop.calc") != dlg.values["size"].text(), 10)
check("properties of a folder: its name, type, place, the size and the count of everything inside it (the sub-folder included)", dlg.values["name"].text() == "folder2" and dlg.values["size"].text().startswith("15") and dlg.values["contains"].text() == tr("xfer.prop.items", files=2, folders=1), str({k: v.text() for k, v in dlg.values.items()}))
shown.clear()
pick(left, "taken.txt", "folder2")
fm.properties(left, left.selected_paths())
dlg = shown["dlg"]
assert wait(lambda: tr("xfer.prop.calc") != dlg.values["contains"].text(), 10)
check("properties of two items: how many are picked and the whole size", dlg.values["name"].text() == tr("xfer.prop.selected", count=2) and dlg.values["size"].text().startswith("16"), str({k: v.text() for k, v in dlg.values.items()}))

# -- the top list of drives: only Open
left.show_folder("")
assert wait(lambda: left._rows, 10)
pump(0.3)
left.list.clearSelection()
first = next(iter(left._items))
left._items[first].setSelected(True)
pump(0.1)
st = fm.state(left, "")
check("in the list of drives only Open can be used (nothing is cut, copied, renamed, deleted or made there)", st["open"] and not any(st[k] for k in ("open_with", "cut", "copy", "paste", "rename", "delete", "new_folder", "properties")), str({k: v for k, v in st.items() if k not in ("picked",)}))
show(left, str(src_dir))

# -- the stand-in phone: as source (open from a copy) and as destination (paste, rename, delete for good)
phone = FakePhone.base
make(phone / "DCIM" / "photo.jpg", "jpeg-bytes")
make(phone / "DCIM" / "clip.txt", "note")
right.choose("FAKE", str(phone / "DCIM"))
assert wait(lambda: right._key == "FAKE" and right._rows, 10)
pump(0.5)
pick(right, "clip.txt")
dialogs["opened"].clear()
fm.open_item(right, right.selected_paths()[0])
assert wait(lambda: dialogs["opened"], 15), "the copy to open never finished: " + w.result.text()
opened = Path(dialogs["opened"][0])
print("      opened:", opened, "| status:", w.result.text()[:120], "| right folder:", right.folder, flush=True)
check("Open on a phone's file: it is copied to a folder of its own on this computer first, made read-only, and that copy is opened (never the phone's file itself)",
      opened.read_text() == "note" and "KASA Mirror open" in str(opened) and not os.access(opened, os.W_OK) and (phone / "DCIM" / "clip.txt").exists(), str(opened))
pick(right, "photo.jpg")
delete_answer(False)
fm.delete(right, right.selected_paths())
pump(0.4)
check("deleting on a phone says it cannot be undone (no Recycle Bin question) and asks first", "cannot be undone" in dialogs["text"] and (phone / "DCIM" / "photo.jpg").exists())
fm.copy(left, pick(left, "taken.txt"))
fm.paste(right, str(phone / "DCIM"))
assert wait(lambda: (phone / "DCIM" / "taken.txt").exists() and not w.busy(), 15)
check("paste onto the phone copies the file there (the original stays)", (phone / "DCIM" / "taken.txt").read_text() == "t" and (src_dir / "taken.txt").exists())
pick(right, "photo.jpg")
fm.cut(right, right.selected_paths())
fm.paste(left, str(src_dir))
assert wait(lambda: (src_dir / "photo.jpg").exists() and not (phone / "DCIM" / "photo.jpg").exists() and not w.busy(), 20)
pump(0.5)
check("cut on the phone and paste on this computer: it arrived, was checked, and only then it left the phone", (src_dir / "photo.jpg").read_text() == "jpeg-bytes" and not (phone / "DCIM" / "photo.jpg").exists())
pick(right, "clip.txt")
delete_answer(True)
fm.delete(right, right.selected_paths())
assert wait(lambda: not (phone / "DCIM" / "clip.txt").exists(), 10)
check("a confirmed delete on the phone removes only that item", not (phone / "DCIM" / "clip.txt").exists() and (phone / "DCIM" / "taken.txt").exists())
w.close()
check("closing the file window removes the copies made to open phone files", not any(os.path.isdir(d) for d in fileops._open_dirs) and not opened.exists())

# =====================================================================================================================================================
# 5b. cut and paste safety: the same file, the same folder, a folder into itself, failures, cancels, a file that appears meanwhile (DOSYA-MENU-01)
# =====================================================================================================================================================
d6 = root / "safety"
src6 = d6 / "src"
make(src6 / "X.txt", "precious")
make(src6 / "tree" / "a.txt", "A" * 50)
make(src6 / "tree" / "deep" / "b.txt", "B" * 60)
bin_before = len(list(bin_dir.iterdir()))
for label, folder in (("the same folder", str(src6)), ("the same folder spelled with other capitals and a trailing slash", str(src6).upper() + "\\"), ("the same folder through its short or alternative spelling", str(src6) + "\\.")):
    sink = run_job(pc, [str(src6 / "X.txt")], pc, folder, choice=engine.REPLACE)
    check(f"a file pasted onto ITSELF ({label}, even when the answer is Replace) is never copied onto itself: skipped, not complete, nothing to remove", sink.out.skipped == 1 and sink.out.complete == [] and sink.out.moved_files == []
          and (src6 / "X.txt").read_text() == "precious", str((sink.out.skipped, sink.out.complete)))
    if sink.out.complete or sink.out.moved_files:
        fileops.remove_moved(pc, sink.out.moved_files, sink.out.moved_dirs)
check("... so a move onto the same file removes nothing: the file is still there and nothing went to the bin", (src6 / "X.txt").read_text() == "precious" and len(list(bin_dir.iterdir())) == bin_before)
sink = run_job(pc, [str(src6 / "tree")], pc, str(src6), choice=engine.REPLACE)
check("a folder pasted into the folder it is in (every file is the same file) removes nothing", sink.out.complete == [] and sink.out.moved_files == [] and (src6 / "tree" / "deep" / "b.txt").exists() and len(list(bin_dir.iterdir())) == bin_before)
sink = run_job(pc, [str(src6 / "tree")], pc, str(src6 / "tree" / "deep"))
check("a folder is never copied or moved INTO ITSELF or below itself (engine level, whatever the window did): refused, nothing written, nothing complete", sink.out.complete == [] and any(k == "xfer.menu.paste_self" for _n, k, _v in sink.out.failed)
      and not (src6 / "tree" / "deep" / "tree").exists())
sink = run_job(pc, [str(src6 / "tree")], pc, (str(src6 / "tree" / "deep")).upper() + "\\")
check("... also when the destination is written with other capitals and a slash", sink.out.complete == [] and not (src6 / "tree" / "deep" / "tree").exists())
# the window: cut and paste into the same folder, spelled another way, does nothing
show(left, str(src6))
pick(left, "X.txt")
fm.cut(left, left.selected_paths())
fm.paste(left, str(src6).upper() + "\\")
pump(0.8)
check("window: a cut pasted into the same folder (another spelling) never removes the file", (src6 / "X.txt").read_text() == "precious" and len(list(bin_dir.iterdir())) == bin_before, w.result.text())
# keep both: the copy keeps another name and only then the original may go
t6 = d6 / "t6"
make(t6 / "X.txt", "different")
sink = run_job(pc, [str(src6 / "X.txt")], pc, str(t6), choice=engine.KEEP_BOTH)
check("pasting where another file has the name and the answer is 'keep both': the copy has a new name, nothing of the other file changed, and the original is complete", (t6 / "X.txt").read_text() == "different" and (t6 / "X (2).txt").read_text() == "precious" and sink.out.complete == [str(src6 / "X.txt")])
# a check that fails (the destination's SHA-256 does not match): the copy is thrown away, the original stays
real_sha = PcEndpoint.sha256
PcEndpoint.sha256 = lambda self, path: "0" * 64 if path.endswith(".kasa-part") else real_sha(self, path)
t7 = d6 / "t7"
t7.mkdir()
sink = run_job(pc, [str(src6 / "X.txt")], pc, str(t7), seconds=60)
PcEndpoint.sha256 = real_sha
check("a copy that does not match the original is removed and NOTHING is complete: no original may be taken, no half file stays", sink.out.complete == [] and sink.out.moved_files == [] and sink.out.done == 0 and not any(t7.rglob("*.kasa-part"))
      and not any(p.is_file() for p in t7.rglob("*")) and (src6 / "X.txt").exists())
# a connection that is lost in the middle
real_read = PcEndpoint.open_read


class Dying:
    def __init__(self, path):
        self._r, self._n = real_read(pc, path), 0

    def read(self, n):
        self._n += 1
        if self._n > 1:
            raise TransferError("xfer.err.lost", reason="gone")
        return self._r.read(n)

    def close(self): self._r.close()

    def abort(self): self._r.abort()


PcEndpoint.open_read = lambda self, path: Dying(path)
t8 = d6 / "t8"
t8.mkdir()
big2 = make(src6 / "big2.bin", "")
big2.write_bytes(os.urandom(3 * 1024 * 1024))
sink = run_job(pc, [str(big2), str(src6 / "X.txt")], pc, str(t8))
PcEndpoint.open_read = real_read
check("a lost connection in the middle: nothing is complete, no original is taken, no half file stays", sink.out.lost and sink.out.complete == [] and sink.out.moved_files == [] and big2.exists() and (src6 / "X.txt").exists() and not any(t8.rglob("*")), str(list(t8.rglob("*"))))
# a full destination
real_free = PcEndpoint.free_space
PcEndpoint.free_space = lambda self, path: 10
t9 = d6 / "t9"
t9.mkdir()
sink = run_job(pc, [str(big2)], pc, str(t9))
PcEndpoint.free_space = real_free
check("a destination without room: nothing is copied, nothing is complete, the original stays", sink.out.no_space and sink.out.complete == [] and big2.exists() and not any(t9.rglob("*")))
# a file that appears in the source folder while the copy runs: it is never removed, its folder stays
t10 = d6 / "t10"
t10.mkdir()
sink = run_job(pc, [str(src6 / "tree")], pc, str(t10))
late = src6 / "tree" / "deep" / "late.txt"
late.write_text("arrived while copying")
left_items = fileops.remove_moved(pc, sink.out.moved_files, sink.out.moved_dirs)
check("a move removes exactly the files that were planned, copied and checked: a file that appeared meanwhile survives and keeps its folders, the checked files are gone",
      late.read_text() == "arrived while copying" and not (src6 / "tree" / "a.txt").exists() and not (src6 / "tree" / "deep" / "b.txt").exists() and (t10 / "tree" / "deep" / "b.txt").read_text() == "B" * 60
      and left_items == [str(src6 / "tree")] and (src6 / "tree" / "deep").exists(), str(left_items))
# the removal itself fails: nothing is half-removed silently, the window says so, the files stay
make(src6 / "keep" / "k.txt", "k")
t11 = d6 / "t11"
t11.mkdir()
sink = run_job(pc, [str(src6 / "keep")], pc, str(t11))
endpoints.recycle = lambda paths: (_ for _ in ()).throw(TransferError("xfer.menu.err.failed", reason="Windows said no"))
show(left, str(src6))
fm.moved("pc", sink.out, 1)
assert wait(lambda: "Windows said no" in w.result.text(), 10)
endpoints.recycle = fake_recycle
check("a removal that fails leaves the original where it is and the window says why (the copy at the destination is complete)", (src6 / "keep" / "k.txt").exists() and (t11 / "keep" / "k.txt").exists() and "Windows said no" in w.result.text(), w.result.text())

# =====================================================================================================================================================
# 5c. the way File Explorer is used: double click, a slow second click, F2, Delete, Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+A (DOSYA-GEZGINI-01), on both kinds of side
# =====================================================================================================================================================
w.show()
QApplication.setDoubleClickInterval(150)                      # (the test does not wait half a second for every click)
rename_calls = []
real_ask_name = FileMenu._ask_name
FileMenu._ask_name = lambda self, old, keep_extension=False: (rename_calls.append(old) or dialogs["name"], dialogs["name"] is not None)
d8 = root / "explorer"
make(d8 / "f1.txt", "one")
make(d8 / "f2.txt", "two")
make(d8 / "dirA" / "in.txt", "inside")
dst8 = d8 / "target"
dst8.mkdir()
show(left, str(d8))
right.choose("pc", str(dst8))                                  # (the right side was the stand-in phone: both sides are this computer for the first part)
show(right, str(dst8))


def spot(pane, name):
    """Where the name of an item is on the list in front (inside the name column of the details table, on the item of an icon view)."""
    path = next(p for p in pane._items if os.path.basename(p) == name)
    r = pane.list.visualItemRect(pane._items[path])
    return QPoint(r.left() + 45, r.center().y())


def click(pane, name, double=False):
    """A click, or a double click the way Windows delivers it: press, release, the double-click event, release."""
    vp, pos = pane.list.viewport(), spot(pane, name)
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)
    if double:
        ev = QMouseEvent(QEvent.Type.MouseButtonDblClick, QPointF(pos), QPointF(vp.mapToGlobal(pos)), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(vp, ev)
        QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)
    pump(0.05)


def key(pane, k, mod=Qt.KeyboardModifier.NoModifier):
    pane.list.setFocus()
    QTest.keyClick(pane.list, k, mod)
    pump(0.15)


dialogs["opened"].clear()
click(left, "dirA", double=True)
assert wait(lambda: left.folder == str(d8 / "dirA"), 5)
check("double click on a folder enters it", left.folder == str(d8 / "dirA"))
show(left, str(d8))
click(left, "f1.txt", double=True)
check("double click on a file opens it with the program Windows has for it", dialogs["opened"] == [str(d8 / "f1.txt")], str(dialogs["opened"]))
rename_calls.clear()
click(left, "f1.txt")
click(left, "f1.txt", double=True)
pump(0.6)
check("a double click is never taken for a slow second click: it opens, and no rename starts", rename_calls == [])
click(left, "f2.txt")                                         # the first click only picks the item
pump(0.7)
check("one click on an item only picks it: no rename starts", rename_calls == [] and [os.path.basename(p) for p in left.selected_paths()] == ["f2.txt"])
dialogs["name"] = "f2b.txt"
click(left, "f2.txt")                                         # a second click on the name of the picked item, slowly: rename
assert wait(lambda: (d8 / "f2b.txt").exists(), 6)
pump(0.5)
check("a slow second click on the name of the picked item starts the rename (the existing rename: asks for the new name) and the item has it", (d8 / "f2b.txt").read_text() == "two" and not (d8 / "f2.txt").exists() and rename_calls == ["f2.txt"], str(rename_calls))
rename_calls.clear()
click(left, "f2b.txt")
click(left, "f1.txt")
pump(0.7)
check("a second click on ANOTHER item is only a pick: no rename", rename_calls == [])
# F2
dialogs["name"] = "f2c.txt"
pick(left, "f2b.txt")
key(left, Qt.Key.Key_F2)
assert wait(lambda: (d8 / "f2c.txt").exists(), 6)
pump(0.4)
check("F2 renames the picked item", (d8 / "f2c.txt").read_text() == "two" and not (d8 / "f2b.txt").exists())
pick(left, "f1.txt", "f2c.txt")
rename_calls.clear()
key(left, Qt.Key.Key_F2)
check("F2 with two items picked does nothing", rename_calls == [])
# Delete
pick(left, "f1.txt")
delete_answer(False)
key(left, Qt.Key.Key_Delete)
pump(0.5)
check("Delete asks first (Enter = Cancel); answering no keeps the file", (d8 / "f1.txt").exists() and dialogs["default"] == tr("xfer.cancel"))
delete_answer(True)
key(left, Qt.Key.Key_Delete)
assert wait(lambda: not (d8 / "f1.txt").exists(), 10)
check("answering yes sends it to the Recycle Bin", not (d8 / "f1.txt").exists() and any(p.name.startswith("f1.txt.") for p in bin_dir.iterdir()))
# Ctrl+C, Ctrl+V into the other side's folder
pick(left, "f2c.txt")
key(left, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
key(right, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
assert wait(lambda: (dst8 / "f2c.txt").exists() and not w.busy(), 15)
check("Ctrl+C on one side and Ctrl+V on the other copies the item into the folder that is shown there; the original stays", (dst8 / "f2c.txt").read_text() == "two" and (d8 / "f2c.txt").exists())
# Ctrl+X, Ctrl+V: a move, only after the check
make(d8 / "m1.txt", "to move")
left.reload()
pump(0.6)
pick(left, "m1.txt")
key(left, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
key(right, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
assert wait(lambda: (dst8 / "m1.txt").exists() and not (d8 / "m1.txt").exists() and not w.busy(), 20)
check("Ctrl+X and Ctrl+V moves it: it arrived (same content) and only then left the source", (dst8 / "m1.txt").read_text() == "to move" and not (d8 / "m1.txt").exists())
# the same folder on both sides: a cut pasted where it is must lose nothing
make(d8 / "same.txt", "never lose me")
show(left, str(d8))
show(right, str(d8))
pick(left, "same.txt")
before_bin = len(list(bin_dir.iterdir()))
key(left, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
key(right, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
pump(1.0)
check("Ctrl+X then Ctrl+V into the same folder (the other side shows the same folder): nothing is lost, nothing goes to the bin", (d8 / "same.txt").read_text() == "never lose me" and len(list(bin_dir.iterdir())) == before_bin, w.result.text())
pick(left, "same.txt")
key(left, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
show(right, str(d8).upper() + "\\")                              # the same folder written another way
key(right, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
pump(1.0)
check("... also when the folder is written with other capitals and a trailing slash", (d8 / "same.txt").read_text() == "never lose me" and len(list(bin_dir.iterdir())) == before_bin, w.result.text())
# Ctrl+A
show(left, str(d8))
key(left, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
check("Ctrl+A picks every item of the folder shown", len(left.selected_paths()) == len(left._rows) > 1, f"{len(left.selected_paths())} of {len(left._rows)}")
# a plain key does nothing; keys do nothing in the list of drives
left.show_folder("")
assert wait(lambda: left._rows, 10)
pump(0.3)
left.list.clearSelection()
left._items[next(iter(left._items))].setSelected(True)
dialogs["opened"].clear()
rename_calls.clear()
key(left, Qt.Key.Key_F2)
key(left, Qt.Key.Key_Delete)
key(left, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
check("in the list of drives F2, Delete and Ctrl+X do nothing", rename_calls == [] and not any(p.name.startswith("C:") for p in bin_dir.iterdir()) and fm.clip.empty())
show(left, str(d8))
# the stand-in phone side: the same keys, in the phone's way
make(phone / "Docs" / "p1.txt", "phone one")
make(phone / "Docs" / "p2.txt", "phone two")
right.choose("FAKE", str(phone / "Docs"))
assert wait(lambda: right._key == "FAKE" and any(os.path.basename(p) == "p1.txt" for p in right._items), 10)
dialogs["opened"].clear()
click(right, "p1.txt", double=True)
assert wait(lambda: dialogs["opened"], 15)
check("double click on a phone's file opens it (from a read-only copy on this computer)", Path(dialogs["opened"][0]).read_text() == "phone one" and "KASA Mirror open" in dialogs["opened"][0])
dialogs["name"] = "p1b.txt"
pick(right, "p1.txt")
key(right, Qt.Key.Key_F2)
assert wait(lambda: (phone / "Docs" / "p1b.txt").exists(), 8)
pump(0.5)
check("F2 on the phone's side renames the phone's item", (phone / "Docs" / "p1b.txt").read_text() == "phone one" and not (phone / "Docs" / "p1.txt").exists())
pick(right, "p2.txt")
key(right, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
key(left, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
assert wait(lambda: (d8 / "p2.txt").exists() and not w.busy(), 15)
check("Ctrl+C on the phone's side and Ctrl+V on this computer's side copies the file; the phone keeps its file", (d8 / "p2.txt").read_text() == "phone two" and (phone / "Docs" / "p2.txt").exists())
pick(right, "p2.txt")
delete_answer(False)
key(right, Qt.Key.Key_Delete)
pump(0.5)
check("Delete on the phone's side asks first and says it cannot be undone; answering no keeps the file", "cannot be undone" in dialogs["text"] and (phone / "Docs" / "p2.txt").exists())
pick(right, "p2.txt")
key(right, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
show(left, str(d8 / "target"))
key(left, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
assert wait(lambda: (d8 / "target" / "p2.txt").exists() and not (phone / "Docs" / "p2.txt").exists() and not w.busy(), 20)
check("Ctrl+X on the phone's side and Ctrl+V here moves the file: it arrived, and only then it left the phone", (d8 / "target" / "p2.txt").read_text() == "phone two" and not (phone / "Docs" / "p2.txt").exists())
FileMenu._ask_name = real_ask_name
QApplication.setDoubleClickInterval(500)
w.close()

# =====================================================================================================================================================
# 6. languages, themes, a long word, right to left
# =====================================================================================================================================================
langs = ["ar", "de", "en", "es", "fr", "id", "it", "ja", "ko", "nl", "pl", "pt-BR", "ru", "tr", "zh-Hans"]
loc = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
KEYS = [k for k in json.loads((loc / "en.json").read_text(encoding="utf-8")) if k.startswith(("xfer.menu.", "xfer.prop."))]
missing = [(c, k) for c in langs for k in KEYS if not json.loads((loc / f"{c}.json").read_text(encoding="utf-8")).get(k, "").strip()]
check(f"the {len(KEYS)} texts of the menu and of Properties exist in all 15 languages", len(KEYS) >= 40 and not missing, str(missing[:3]))
note_bad = [c for c in langs if json.loads((loc / f"{c}.json").read_text(encoding="utf-8"))["xfer.note"] == json.loads((loc / "en.json").read_text(encoding="utf-8"))["xfer.note"] and c != "en"]
check("the note under the file window no longer says 'files are only copied': it is rewritten in every language", not note_bad and "never deletes" in json.loads((loc / "en.json").read_text(encoding="utf-8"))["xfer.note"], str(note_bad))
w2 = TransferWindow()
w2.resize(900, 600)
w2.show()
show(w2.left, str(src_dir))
pump(0.3)
cut_off = []
for code in langs:
    brain.language.choose(code)
    pump(0.3)
    for theme in ("light", "dark", "retro", "walnut"):
        ws.set_theme(theme)
        pump(0.2)
        pick(w2.left, "taken.txt")
        m = w2.menu.build(w2.left, "")
        fmx = m.fontMetrics()
        longest = max(fmx.horizontalAdvance(a.text().replace("&", "")) for a in m.actions() if not a.isSeparator())
        if m.sizeHint().width() < longest + 8 or any(a.text() in ("", a.objectName()) or a.text().startswith("xfer.") for a in m.actions() if not a.isSeparator()):
            cut_off.append((code, theme, m.sizeHint().width(), longest))
        m.deleteLater()
check("in all 15 languages and the four themes the menu is wide enough for its longest entry and every entry is written in the language (none shows its key)", not cut_off, str(cut_off[:3]))
wrong_buttons = []
for code in langs:                                                   # the rename window: its OK and Cancel buttons are worded in the program's language (DOSYA-GEZGINI-02)
    brain.language.choose(code)
    pump(0.2)
    texts = json.loads((loc / f"{code}.json").read_text(encoding="utf-8"))
    dlg = w2.menu.name_dialog("a.txt")
    dlg.show()
    pump(0.1)
    bb = dlg.findChild(QDialogButtonBox)
    got = (bb.button(QDialogButtonBox.StandardButton.Ok).text().replace("&", ""), bb.button(QDialogButtonBox.StandardButton.Cancel).text().replace("&", ""))
    if got != (texts["xfer.ok"], texts["xfer.cancel"]) or got[0] in ("", "xfer.ok") or (code != "en" and got[1] == json.loads((loc / "en.json").read_text(encoding="utf-8"))["xfer.cancel"]):
        wrong_buttons.append((code, got))
    dlg.close()
    dlg.deleteLater()
check("the rename window shows its OK and Cancel buttons in the program's language, in all 15 languages (not the system's)", not wrong_buttons, str(wrong_buttons[:3]))
ok_texts = {c: json.loads((loc / f"{c}.json").read_text(encoding="utf-8"))["xfer.ok"] for c in langs}
check("the OK words are the right ones: Tamam, Aceptar, 확인, 确定, موافق, ОК (the others keep the international OK of their language)", (ok_texts["tr"], ok_texts["es"], ok_texts["ko"], ok_texts["zh-Hans"], ok_texts["ar"], ok_texts["ru"]) == ("Tamam", "Aceptar", "확인", "确定", "موافق", "ОК"))
brain.language.choose("ar")
pump(0.4)
m = w2.menu.build(w2.left, "")
check("Arabic: the menu follows the right-to-left layout of the window", m.layoutDirection() == Qt.LayoutDirection.RightToLeft or QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft, str(m.layoutDirection()))
brain.language.choose("en")
w2.close()

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
