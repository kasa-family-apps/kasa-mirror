# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Files dropped on a phone's picture and the plain ways to pick files (DOSYA-AKTARIMI-01, second part):  python tools/transferdroptest.py <serialA> <serialB>
Real phones, made-up files only. Windows files and rows of the file window are dropped on a phone in a tab, in a window of its own and in the multi view: they land in
that phone's Downloads (or in the folder the user chose for drops); the phone's own picture is highlighted while files are over it; a normal mouse press and move on the
picture is still a touch; the other ways (menu: pick files from a phone / send files to a phone) work; PC rows can be handed to Explorer, a phone's rows cannot."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from kasamirror.arms.transfer import defaults  # noqa: E402
from kasamirror.host import adb  # noqa: E402
from kasamirror.ports import FILES_MIME, Device  # noqa: E402

A, B = sys.argv[1:3]
rig = Rig()
app, win, brain = rig.app, rig.window, rig.brain
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pause(s):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def wait(cond, timeout=120):
    t = time.time() + timeout
    while time.time() < t and not cond():
        pause(0.05)
    return cond()


def device(serial):
    from kasamirror.arms.devices import capability
    facts = capability.probe(serial)
    model = adb.run(["shell", "getprop", "ro.product.model"], serial, timeout=6).stdout.strip() or serial
    return Device(serial, "device", model, model, facts.get("api_level", 0), facts.get("kind", "phone"), facts.get("unsupported", ""), "", facts.get("panels", ()))


def idle():
    return wait(lambda: (brain.transfer._window is None) or (brain.transfer._window._job is None and not brain.transfer._window._queue), 180)


def urls_mime(paths):
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    return md


def rows_mime(key, paths):
    md = QMimeData()
    md.setData(FILES_MIME, json.dumps({"key": key, "paths": paths}).encode("utf-8"))
    return md


def drop(widget, md, pos=QPoint(60, 120)):
    enter = QDragEnterEvent(pos, Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    widget.dragEnterEvent(enter)
    ev = QDropEvent(QPointF(pos), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    widget.dropEvent(ev)
    return enter, ev


def ls(serial, folder):
    return adb.run(["shell", f"ls -1 '{folder}' 2>/dev/null"], serial, timeout=15).stdout.splitlines()


devices = [device(A), device(B)]
tabs = [rig.open(d) for d in devices]
links = [brain._phones[d.serial][0] for d in devices]
wait(lambda: all(l.native_size[0] for l in links), 30)
pause(2)
brain.transfer.set_devices(devices)

work = Path(tempfile.mkdtemp(prefix="kasa_drop_"))
tag = f"kasa_drop_{os.getpid()}"
f1 = work / f"{tag}_one.txt"
f1.write_bytes(b"one\n" * 500)
f2 = work / f"{tag}_two.bin"
f2.write_bytes(os.urandom(3_000_000))
folder = work / f"{tag}_dir"
(folder / "sub").mkdir(parents=True)
(folder / "sub" / "x.bin").write_bytes(os.urandom(200_000))
(folder / "y.txt").write_bytes(b"y")
sha = lambda p: __import__("hashlib").sha256(Path(p).read_bytes()).hexdigest()
D = "/sdcard/Download"
made = {A: [], B: []}

# ---- the menu: three entries now, the two about a phone are live with a phone in front
files_menu = next(a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "Dosyalar")
acts = [a for a in files_menu.actions() if not a.isSeparator()]
check("Dosyalar has: file transfer, pick files from this phone, send files to this phone (the last two live)", [a.text() for a in acts] == ["Dosya aktarımı…", "Bu telefondan dosya seç…", "Bu telefona dosya gönder…"] and acts[1].isEnabled() and acts[2].isEnabled(), str([a.text() for a in acts]))

# ---- Windows files dropped on the picture of a phone in a tab: they go to Downloads
t0 = tabs[0]
win.tabs.setCurrentWidget(t0)
m0 = urls_mime([f1, f2, folder])
enter, _ = drop(t0, m0)
check("the picture accepts the drop (a copy)", enter.isAccepted())
pause(1.5)
check("files are on the phone, in Downloads, folder and all (made-up files)", idle() and f"{tag}_one.txt" in ls(A, D) and f"{tag}_two.bin" in ls(A, D) and "y.txt" in ls(A, f"{D}/{tag}_dir") and "x.bin" in ls(A, f"{D}/{tag}_dir/sub"), str(ls(A, D))[:80])
made[A] += [f"{D}/{tag}_one.txt", f"{D}/{tag}_two.bin", f"{D}/{tag}_dir"]
out = adb.run(["shell", f"sha256sum '{D}/{tag}_two.bin'"], A, timeout=30).stdout.split()[0]
check("the dropped file is byte for byte the same", out == sha(f2))
check("the progress and the result are in the file window", brain.transfer._window is not None and brain.transfer._window.result.text() != "", brain.transfer._window.result.text()[:80])

check("the window opened by a drop starts with this computer on the left and the first phone on the right", brain.transfer._window.left.key == "pc" and brain.transfer._window.right.key == A, f"{brain.transfer._window.left.key} {brain.transfer._window.right.key}")

# ---- the highlight shows while files are over the picture and goes away
md = urls_mime([f1])
enter = QDragEnterEvent(QPoint(50, 50), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
t0.dragEnterEvent(enter)
pause(0.2)
check("while files are held over the picture it is highlighted and names the phone", t0._drop_veil.isVisible() and devices[0].title in t0._drop_veil._text, t0._drop_veil._text)
t0.dragLeaveEvent(QDragLeaveEvent())
check("the highlight goes away when they leave", not t0._drop_veil.isVisible())

# ---- a drop of nothing that can be copied, and a phone's own files on itself, are not taken
bad = QMimeData()
bad.setText("hello")
e = QDragEnterEvent(QPoint(5, 5), Qt.DropAction.CopyAction, bad, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
t0.dragEnterEvent(e)
check("text dragged over the picture is not accepted", not e.isAccepted())
own = rows_mime(A, [f"{D}/{tag}_one.txt"])
e = QDragEnterEvent(QPoint(5, 5), Qt.DropAction.CopyAction, own, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
t0.dragEnterEvent(e)
check("a phone's own files are not taken by that same phone", not e.isAccepted())

# ---- the user's own folder wins over Downloads
mine = f"{D}/{tag}_mine"
defaults.set_default_folder(B, mine)
k3 = urls_mime([f1])
drop(tabs[1], k3)
pause(1)
check("a folder chosen for drops is used instead of Downloads", idle() and f"{tag}_one.txt" in ls(B, mine) and f"{tag}_one.txt" not in ls(B, D), str(ls(B, mine)))
made[B].append(mine)
defaults.set_default_folder(B, "")
check("with nothing chosen the default is the Downloads folder of the phone and of this computer", defaults.default_folder(B) == D and defaults.default_folder("pc").lower().endswith("downloads"), defaults.default_folder("pc"))

# ---- rows of the file window dragged onto a phone, from this computer and from another phone (phone -> phone)
keep1 = rows_mime("pc", [str(f2)])
drop(tabs[1], keep1)
pause(1)
check("rows of this computer dropped on a phone go to its Downloads", idle() and f"{tag}_two.bin" in ls(B, D))
made[B].append(f"{D}/{tag}_two.bin")
keep2 = rows_mime(A, [f"{D}/{tag}_dir"])
drop(tabs[1], keep2)
pause(1)
check("rows of one phone dropped on the other phone's picture arrive there (phone -> phone)", idle() and "y.txt" in ls(B, f"{D}/{tag}_dir") and "x.bin" in ls(B, f"{D}/{tag}_dir/sub"))
made[B].append(f"{D}/{tag}_dir")
check("the source files are untouched on phone A", f"{tag}_dir" in ls(A, D) and f"{tag}_two.bin" in ls(A, D))

# ---- a second drop while one runs waits its turn
g = work / f"{tag}_big.bin"
with open(g, "wb") as fh:
    for _ in range(60):
        fh.write(os.urandom(1 << 20))
k4 = urls_mime([g])
drop(tabs[0], k4)
pause(0.3)
q = work / f"{tag}_q.txt"
q.write_bytes(b"q")
k5 = urls_mime([q])
drop(tabs[0], k5)
pause(0.2)
w = brain.transfer._window
check("a drop while a copy runs is queued, not refused", len(w._queue) == 1 or w._job is None, w.result.text())
check("both finish, one after the other", idle() and f"{tag}_big.bin" in ls(A, D) and f"{tag}_q.txt" in ls(A, D))
made[A].append(f"{D}/{tag}_big.bin")

# ---- the window of its own and the multi view take drops too
win._detach_current()
pause(2)
floating = win._floating[0] if win._floating else None
ftab = floating.tab if floating else None
if ftab is not None:
    marker = work / f"{tag}_float.txt"
    marker.write_bytes(b"float")
    k6 = urls_mime([marker])
    drop(ftab, k6)
    pause(1)
    check("a phone in a window of its own takes drops", idle() and f"{tag}_float.txt" in ls(ftab.device.serial, D))
    made[ftab.device.serial].append(f"{D}/{tag}_float.txt")
    floating.close()
    pause(1.5)
win.set_multi(True)
pause(2)
cell_tabs = [t for t in tabs if t.parent() is not None and win.multi.serials().count(t.device.serial)]
marker2 = work / f"{tag}_multi.txt"
marker2.write_bytes(b"multi")
if cell_tabs:
    ct = cell_tabs[0]
    k7 = urls_mime([marker2])
    drop(ct, k7)
    pause(1)
    check("a phone in the multi view takes drops (the one under the pointer)", idle() and f"{tag}_multi.txt" in ls(ct.device.serial, D))
    made[ct.device.serial].append(f"{D}/{tag}_multi.txt")
win.set_multi(False)
pause(1)

# ---- a plain mouse press and move on the picture is still a touch (the drop never takes it over)
touches = []
for tab in tabs:
    if tab.parent() is not None:
        orig = tab.link.send_touch
        tab.link.send_touch = lambda *a, _o=orig, **k: (touches.append(a), _o(*a, **k))[1]
win.tabs.setCurrentWidget(tabs[1] if win.tabs.indexOf(tabs[1]) >= 0 else tabs[0])
cv = win.tabs.currentWidget().canvas
QTest.mousePress(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(cv.width() // 2, cv.height() // 2))
for i in range(1, 6):
    QTest.mouseMove(cv, QPoint(cv.width() // 2, cv.height() // 2 - i * 8))
    pause(0.02)
QTest.mouseRelease(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(cv.width() // 2, cv.height() // 2 - 40))
pause(0.3)
check("a press-and-move on the picture still sends a touch (down, moves, up)", len(touches) >= 3, str(len(touches)))

# ---- the other ways in: the menu entries
from PySide6.QtWidgets import QFileDialog  # noqa: E402
sendfile = work / f"{tag}_send.txt"
sendfile.write_bytes(b"send")
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([str(sendfile)], ""))
cur = win.current_phone_tab().device.serial          # (the phone whose window the test closed above is gone: the one left is in front)
pause(0.3)
acts[2].trigger()
pause(1)
check("'Bu telefona dosya gönder…' copies the chosen file to the Downloads of the phone in front", idle() and f"{tag}_send.txt" in ls(cur, D), f"{cur} {str(ls(cur, D))[:60]}")
made[cur].append(f"{D}/{tag}_send.txt")
acts[1].trigger()
pause(1.5)
tw = brain.transfer._window
check("'Bu telefondan dosya seç…' shows that phone's files on the left and this computer's on the right", tw.left.key == cur and tw.right.key == "pc" and tw.left.folder == D, f"{tw.left.key} {tw.right.key} {tw.left.folder}")

# ---- the file window: Explorer can take rows of this computer; a phone's rows are for the other side only; the preview card
tw.right.choose("pc", str(work))
pause(1)
tw.right.list.selectAll()
md = tw.right.list.mimeData(tw.right.list.selectedItems())
check("rows of this computer also carry the real files for Explorer", md.hasUrls() and md.hasFormat(FILES_MIME) and len(md.urls()) == tw.right.list.topLevelItemCount(), str(len(md.urls())))
tw.left.list.selectAll()
md2 = tw.left.list.mimeData(tw.left.list.selectedItems())
check("rows of a phone carry no files for Explorer (the other side is the way out)", md2.hasFormat(FILES_MIME) and not md2.hasUrls())
card = tw.right.list._card(tw.right.list.selectedItems())
check("the drag preview card is drawn (names only, small)", not card.isNull() and card.width() < 520 and card.height() < 80, f"{card.width()}x{card.height()}")
check("the set-as-drop-folder button is there and names the current state", tw.left.default_btn.text() in ("Bırakma klasörü yap", "Bırakma klasörü"), tw.left.default_btn.text())

for serial, paths_ in made.items():
    for p in paths_:
        adb.run(["shell", f"rm -rf '{p}'"], serial, timeout=30)
for serial in (A, B):
    for n in ls(serial, D):
        if n.startswith(tag):
            adb.run(["shell", f"rm -rf '{D}/{n}'"], serial, timeout=30)
brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
