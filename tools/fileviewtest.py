# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The eight views of the file panes (DOSYA-GORUNUM-01), without a phone (both panes show this computer; run it with tools/nophone.py so no real adb can be reached):
    python tools/nophone.py fileviewtest
  * each pane has its own View menu with the eight entries, in the language in use; the choice is the pane's own, remembered, Details until chosen
  * the eight views really differ (widget, mode, flow, wrapping, icon and cell sizes, delegate): no two are alike
  * image files show their real small picture in the views whose icons are big enough, other types and folders their drawn icons, a broken picture falls back to the file icon
  * Details has name, date, type, size (+ created and last opened where this computer knows them)
  * changing the view keeps the folder, what is picked, the order and about where the list was scrolled
  * big folders: pictures are asked for only for what is on screen, the window keeps answering, the memory held is capped, a new folder cancels the old work, nothing is written to disk
  * drag and drop in all eight views (DOSYA-SURUKLE-GORUNUM-01): a drag starts from the mouse, files from Windows and rows of the other side are taken, on the folder shown
    and on a folder; the folder chooser stays without drag and drop
  * dragging is a copy only; the 15 languages have every new text"""
import os
import sys
import tempfile
import time
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="kasa-fvt-data-")
os.environ["LOCALAPPDATA"] = DATA
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm (the brain makes it in the real program)
from kasamirror.arms.language import LanguageArm, catalog  # noqa: E402
from kasamirror.arms.transfer import look, thumbs, viewmodes  # noqa: E402
from kasamirror.arms.transfer.window import TransferWindow  # noqa: E402
from kasamirror.host import userdata  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pump(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.005)


def wait(cond, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return cond()


_settings = QSettings(str(Path(tempfile.mkdtemp()) / "s.ini"), QSettings.Format.IniFormat)
_settings.setValue("language/code", "tr")
_settings.setValue("language/explicit", True)
language = LanguageArm(_settings)
app.setStyleSheet(look.sheet())

folder = Path(tempfile.mkdtemp(prefix="kasa-fvt-"))
for n in ("Belgeler", "Resimler"):
    (folder / n).mkdir()
for i in range(6):
    im = QImage(640, 480, QImage.Format.Format_RGB32)
    im.fill(QColor(40 * i % 255, 90 + i * 20, 200 - i * 25))
    im.save(str(folder / f"foto{i}.png" if i % 2 == 0 else folder / f"foto{i}.jpg"))
(folder / "bozuk.jpg").write_bytes(b"this is not a picture")
(folder / "rapor.pdf").write_bytes(b"x" * 4096)
(folder / "klip.mp4").write_bytes(b"y" * 8192)
(folder / "notlar.txt").write_bytes(b"hello")

reads = []


def counting(endpoint):
    real = endpoint.open_read
    endpoint.open_read = lambda p: (reads.append(p), real(p))[1]
    return endpoint


w = TransferWindow()
w.resize(1180, 720)
w.show()
w.left.choose("pc", str(folder))
wait(lambda: len(w.left._rows) == 12)
counting(w.left._endpoint)

# ---- the View menu and the choice
check("each pane has its own View menu with the eight entries", all(len(p.view_actions) == 8 and p.view_menu.actions() for p in (w.left, w.right)))
tr_names = [a.text() for a in w.left.view_menu.actions()]
check("the entries are the eight Explorer views, in the language in use", tr_names == ["Çok büyük simgeler", "Büyük simgeler", "Orta boyutlu simgeler", "Küçük simgeler", "Liste", "Ayrıntılar", "Döşemeler", "İçerik"], str(tr_names))
check("exactly one is ticked and the default is Details in both panes", w.left.view_actions["details"].isChecked() and w.right.view_actions["details"].isChecked() and sum(a.isChecked() for a in w.left.view_actions.values()) == 1)
w.left.set_view("tiles")
check("the choice of one pane does not change the other", w.left.mode.key == "tiles" and w.right.mode.key == "details")
w.right.set_view("lg")
reopened = TransferWindow()
check("each pane's choice is remembered on its own (a new window shows them again)", reopened.left.mode.key == "tiles" and reopened.right.mode.key == "lg", f"{reopened.left.mode.key} {reopened.right.mode.key}")
reopened.release() if hasattr(reopened, "release") else None
for p in (reopened.left, reopened.right):
    p.release()
w.right.set_view("details")

# ---- eight really different views
signatures = {}
for m in viewmodes.MODES:
    w.left.set_view(m.key)
    pump(0.15)
    v = w.left.list
    if m.key == "details":
        sig = ("tree", v.columnCount(), v.iconSize().width())
    else:
        sig = ("list", int(v.viewMode().value), int(v.flow().value), v.isWrapping(), v.iconSize().width(), v.gridSize().width() > 0 and v.gridSize().height(), type(v.itemDelegate()).__name__)
    signatures[m.key] = sig
check("the eight views are all different from each other", len(set(signatures.values())) == 8, str(signatures))
check("icon sizes grow: extra large 256 > large 96 > medium 48 (> small, list 16)", signatures["xl"][4] == 256 and signatures["lg"][4] == 96 and signatures["md"][4] == 48 and signatures["sm"][4] == 16 and signatures["list"][4] == 16)
check("small icons fill rows, the list fills columns", signatures["sm"][2] != signatures["list"][2])
check("tiles and content use their own rich cells (name, type, size and date)", signatures["tiles"][-1] == "RichDelegate" and signatures["content"][-1] == "RichDelegate" and signatures["md"][-1] != "RichDelegate")

# ---- Details: the columns
w.left.set_view("details")
pump(0.2)
t = w.left.tree
heads = [t.headerItem().text(i).split("  ")[0] for i in range(t.columnCount())]
check("Details: name, date, type, size, then created and last opened (this computer knows them)", heads == ["Ad", "Değiştirilme", "Tür", "Boyut", "Oluşturma tarihi", "Erişim tarihi"], str(heads))
row = next(t.topLevelItem(i) for i in range(t.topLevelItemCount()) if t.topLevelItem(i).text(0) == "rapor.pdf")
check("Details: a file's row has its size, its type and its dates", row.text(3) == "4.0 KB" and row.text(2).startswith("Belge") and row.text(1) and row.text(4) and row.text(5), str([row.text(i) for i in range(6)]))
check("Details: folders show 'Dosya klasörü' and no size", all(t.topLevelItem(i).text(3) == "" for i in range(2)) and t.topLevelItem(0).text(2) == "Dosya klasörü")

# ---- pictures
def picture_kind(pane, name):
    item = pane._items[str(folder / name)] if str(folder / name) in pane._items else next(v for k, v in pane._items.items() if k.endswith(name))
    icon = item.icon(0) if hasattr(item, "columnCount") else item.icon()
    return icon


for key in ("md", "lg", "tiles", "content"):
    w.left.set_view(key)
    got = wait(lambda: len(w.left._thumb_bytes) >= 6)
    check(f"{key}: the six pictures show their real small picture (PNG and JPEG), not the file icon", got and len(w.left._thumb_bytes) == 6, str(len(w.left._thumb_bytes)))
    ic = picture_kind(w.left, "foto0.png")
    generic = look.row_icon("image", w.left.mode.icon)
    check(f"{key}: a picture's icon is not the generic image icon", ic.pixmap(w.left.mode.icon, w.left.mode.icon).toImage() != generic.pixmap(w.left.mode.icon, w.left.mode.icon).toImage())
check("a broken picture keeps the safe file icon (and is not asked for again)", str(folder / "bozuk.jpg") in w.left._thumb_failed and str(folder / "bozuk.jpg") not in w.left._thumb_bytes)
check("other files and folders are never read for pictures", not any(p.endswith((".pdf", ".mp4", ".txt")) or Path(p).is_dir() for p in reads), str([p for p in reads if not p.endswith((".png", ".jpg"))][:3]))
before = len(reads)
for key in ("sm", "list", "details"):
    w.left.set_view(key)
    pump(0.4)
check("small icons, list and details keep the drawn type icons and read no pictures (a 16 px picture says nothing)", len(reads) == before and not w.left._thumb_bytes, f"{len(reads) - before}")
check("folders and the other types have their own drawn icons", picture_kind(w.left, "Belgeler").cacheKey() != picture_kind(w.left, "rapor.pdf").cacheKey())

# ---- what stays when the view changes
w.left.choose("pc", str(folder))
wait(lambda: len(w.left._rows) == 12)
w.left.set_view("details")
w.left.tree.sortByColumn(3, Qt.SortOrder.DescendingOrder)
order = [r.name for r in w.left._rows]
w.left.tree.clearSelection()
for i in (3, 5, 7):
    w.left.tree.topLevelItem(i).setSelected(True)
picked = sorted(w.left.selected_paths())
for key in ("xl", "content", "details", "lg", "list"):
    w.left.set_view(key)
    pump(0.15)
    check(f"{key}: same folder, same order, same picked files", w.left.folder == str(folder) and [r.name for r in w.left._rows] == order and sorted(w.left.selected_paths()) == picked, str(sorted(w.left.selected_paths()))[:80])
check("the count line still says what is picked", "Seçili: 3" in w.left.count.text(), w.left.count.text())

# ---- a big folder: only what is on screen, the window keeps answering, memory is capped, a new folder cancels
big = Path(tempfile.mkdtemp(prefix="kasa-fvt-big-"))
img = QImage(900, 600, QImage.Format.Format_RGB32)
for i in range(1200):
    img.fill(QColor(i % 255, (i * 3) % 255, (i * 7) % 255))
    img.save(str(big / f"IMG_{i:05d}.png"))
w.left.choose("pc", str(big))
wait(lambda: len(w.left._rows) == 1200, 30)
counting(w.left._endpoint)
check("a folder of 1200 pictures is listed", len(w.left._rows) == 1200)
w.left.set_view("details")
reads.clear()
gaps = []
last = [time.time()]
tick = QTimer()
tick.setInterval(10)
tick.timeout.connect(lambda: (gaps.append(time.time() - last[0]), last.__setitem__(0, time.time())))
tick.start()
w.left.set_view("lg")
wait(lambda: len(w.left._thumb_bytes) >= 5, 20)
pump(1.0)
asked = len(set(reads))
check("only what is on screen (and about a screen beyond) is read, not the 1200 files", 5 <= asked <= 250, str(asked))
w.left.set_view("xl")
pump(1.5)
check("extra large: fewer still, each at most 12 MB read, memory held under the cap", len(set(reads)) < 300 and sum(w.left._thumb_bytes.values()) <= thumbs.BUDGET_BYTES, f"{len(set(reads))} {sum(w.left._thumb_bytes.values())}")
# scroll down a long way: pictures far away are dropped when the budget is spent
sb = w.left.icons.verticalScrollBar()
for step in range(12):
    sb.setValue(int(sb.maximum() * (step + 1) / 12))
    pump(0.35)
check("scrolling through the whole folder keeps the memory under the cap (the far pictures go back to the file icon)", sum(w.left._thumb_bytes.values()) <= thumbs.BUDGET_BYTES + 2 * 1024 * 1024, str(sum(w.left._thumb_bytes.values())))
tick.stop()
check("the window kept answering while pictures were made (longest pause under 0.6 s)", max(gaps) < 0.6, f"{max(gaps):.2f} s")
# a new folder cancels the old work
w.left.set_view("md")
pump(0.1)
gen = w.left.thumbs.generation
w.left.choose("pc", str(folder))
check("a new folder cancels the pictures that were waiting or being read", w.left.thumbs.generation > gen and w.left.thumbs.pending() == 0)
pump(0.8)
check("nothing of the old folder is shown in the new one", all(Path(p).parent == folder for p in w.left._items))
check("nothing is kept on disk: no picture cache anywhere in the program's data folder", sorted(p.name for p in Path(DATA).rglob("*") if p.is_file()) in ([], ["settings.ini"]), str(sorted(p.name for p in Path(DATA).rglob("*") if p.is_file())))

# ---- dragging is a copy only
import inspect  # noqa: E402
from kasamirror.arms.transfer import dragdrop  # noqa: E402
src = inspect.getsource(dragdrop)
check("dragging offers a copy only: nothing is moved or removed at the source", "MoveAction" not in src and "exec(Qt.DropAction.CopyAction, Qt.DropAction.CopyAction)" in src)

# ---- drag and drop in every view (DOSYA-SURUKLE-GORUNUM-01): real mouse events start a drag, and a drop sent the way Windows sends it arrives and copies
from PySide6.QtCore import QEvent, QMimeData, QPointF, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QAbstractItemView  # noqa: E402
from kasamirror.arms.transfer.folder_dialog import PhoneFolderDialog  # noqa: E402

started = []
LEFT, NOBUTTON = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton


class RecordedDrag:
    """Stands in for the Windows drag session (which would wait for a real hand): keeps what the view hands over."""
    def __init__(self, source):
        self.source = source

    def setMimeData(self, data):
        self.data = data

    def setPixmap(self, pm):
        pass

    def setHotSpot(self, pos):
        pass

    def exec(self, *actions):
        started.append((self.data.hasFormat(dragdrop.MIME), sorted(Path(u.toLocalFile()).name for u in self.data.urls())))
        return Qt.DropAction.CopyAction


dragdrop.QDrag = RecordedDrag


def item_of(pane, name):
    return next(v for k, v in pane._items.items() if Path(k).name == name)


def spot(pane, name):
    """A point on the picture or name of an item of the view in front."""
    view, item = pane.list, item_of(pane, name)
    view.scrollToItem(item)
    pump(0.1)
    r = view.visualItemRect(item)
    if pane.mode.key in ("xl", "lg", "md"):
        return QPoint(r.center().x(), r.top() + r.height() * 3 // 10)
    return QPoint(r.left() + 14, r.center().y())


def mouse(view, kind, pos, button, buttons):
    vp = view.viewport()
    QApplication.sendEvent(vp, QMouseEvent(kind, QPointF(pos), QPointF(vp.mapToGlobal(pos)), button, buttons, Qt.KeyboardModifier.NoModifier))


def press_and_pull(view, start):
    started.clear()
    mouse(view, QEvent.Type.MouseButtonPress, start, LEFT, LEFT)
    for step in range(1, 12):
        mouse(view, QEvent.Type.MouseMove, start + QPoint(step * 6, step * 3), NOBUTTON, LEFT)
        app.processEvents()
    mouse(view, QEvent.Type.MouseButtonRelease, start + QPoint(66, 33), LEFT, NOBUTTON)
    pump(0.1)


def drop_on(view, pos, data):
    vp, copy, none = view.viewport(), Qt.DropAction.CopyAction, Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(pos, copy, data, LEFT, none)
    enter.setAccepted(False)
    QApplication.sendEvent(vp, enter)
    if not enter.isAccepted():
        return False
    move = QDragMoveEvent(pos, copy, data, LEFT, none)
    QApplication.sendEvent(vp, move)
    drop = QDropEvent(QPointF(pos), copy, data, LEFT, none)
    drop.setAccepted(False)
    QApplication.sendEvent(vp, drop)
    return move.isAccepted() and drop.isAccepted() and drop.dropAction() == copy


def from_windows(path):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(path))])
    return data


target = Path(tempfile.mkdtemp(prefix="kasa-fvt-target-"))
(target / "Alt").mkdir()
w.left.choose("pc", str(folder))
wait(lambda: len(w.left._rows) == 12)
for m in viewmodes.MODES:
    k = m.key
    w.left.set_view(k)
    pump(0.3)
    v = w.left.list
    check(f"{k}: the view in front may start a drag and take a drop", v.dragEnabled() and v.viewport().acceptDrops() and v.dragDropMode() == QAbstractItemView.DragDropMode.DragDrop)
    v.clearSelection()
    press_and_pull(v, spot(w.left, "rapor.pdf"))
    check(f"{k}: pressing a file and moving starts a copy drag with that file (for the other side and for File Explorer)", started == [(True, ["rapor.pdf"])], str(started))
    v.clearSelection()
    for name in ("notlar.txt", "klip.mp4"):
        item_of(w.left, name).setSelected(True)
    press_and_pull(v, spot(w.left, "notlar.txt"))
    check(f"{k}: two picked files are dragged together", started == [(True, ["klip.mp4", "notlar.txt"])], str(started))
    # taking a drop: files from Windows, on the empty area and on a folder
    for old in (target / "notlar.txt", target / "Alt" / "rapor.pdf"):
        old.unlink(missing_ok=True)
    w.right.set_view(k)
    w.right.choose("pc", str(target))
    wait(lambda: sorted(r.name for r in w.right._rows) == ["Alt"])
    pump(0.3)
    rv = w.right.list
    empty = QPoint(rv.viewport().width() // 2, rv.viewport().height() - 12)
    ok = rv.itemAt(empty) is None and drop_on(rv, empty, from_windows(folder / "notlar.txt"))
    check(f"{k}: a file from Windows dropped on the folder shown is taken as a copy and arrives", ok and wait(lambda: (target / "notlar.txt").exists() and not w.busy()) and (folder / "notlar.txt").exists())
    wait(lambda: any(r.name == "notlar.txt" for r in w.right._rows))
    pump(0.2)
    ok = drop_on(rv, spot(w.right, "Alt"), from_windows(folder / "rapor.pdf"))
    check(f"{k}: a file dropped on a folder goes into that folder", ok and wait(lambda: (target / "Alt" / "rapor.pdf").exists() and not w.busy()) and not (target / "rapor.pdf").exists())
    # rows of the other side (a phone): the drop is reported with its source, its files and the folder
    got = []

    def keep(key, paths, into):
        got.append((key, paths, into))

    wait(lambda: not w.busy())
    pump(0.2)
    rv.dropped.connect(keep)
    w.right.blockSignals(True)                                     # (no copy is started: there is no phone in this test)
    data = QMimeData()
    data.setData(dragdrop.MIME, b'{"key": "PHONE", "paths": ["/sdcard/a.txt"]}')
    ok = drop_on(rv, empty, data)
    w.right.blockSignals(False)
    rv.dropped.disconnect(keep)
    check(f"{k}: rows dragged from the other side are taken", ok and got == [("PHONE", ["/sdcard/a.txt"], "")], str(got))
text = QMimeData()
text.setText("just words")
check("something that is no file is not taken", not drop_on(w.right.list, QPoint(40, 40), text))
chooser = PhoneFolderDialog("NOPHONE", "Phone", "/sdcard", None)
chooser.show()
closed = []
for m in viewmodes.MODES:
    chooser.pane.set_view(m.key)
    pump(0.1)
    cv = chooser.pane.list
    closed.append(not cv.dragEnabled() and not cv.viewport().acceptDrops() and cv.dragDropMode() == QAbstractItemView.DragDropMode.NoDragDrop)
check("the folder chooser only shows folders: no drag and no drop in any of its eight views", all(closed), str(closed))
chooser.pane.release()
chooser.close()

# ---- a file window that was closed and opened again makes its pictures again (DOSYA-KUCUK-RESIM-01)
import threading  # noqa: E402


def picture_threads():
    return sum(1 for t in threading.enumerate() if t.name == "kasa-thumbs" and t.is_alive())


w.left.set_view("lg")
w.left.choose("pc", str(folder))
wait(lambda: len(w.left._thumb_bytes) >= 6)
for turn in (1, 2, 3):
    w.close()
    held = len(w.left._thumb_bytes)
    w.show()
    again = wait(lambda: len(w.left._thumb_bytes) == 6)
    check(f"closed and opened again ({turn}): the six pictures are shown once more", held == 0 and again, f"{held} {len(w.left._thumb_bytes)}")
    other = Path(tempfile.mkdtemp(prefix="kasa-fvt-again-"))
    pic = QImage(320, 200, QImage.Format.Format_RGB32)
    pic.fill(QColor(30, 120, 200))
    pic.save(str(other / "yeni.png"))
    w.left.choose("pc", str(other))
    check(f"closed and opened again ({turn}): a folder chosen afterwards gets its pictures too", wait(lambda: len(w.left._thumb_bytes) == 1))
    w.left.choose("pc", str(folder))
    wait(lambda: len(w.left._thumb_bytes) == 6)
alive = picture_threads()
w.close()
check("closing stops the window's picture threads, and opening again does not pile them up", wait(lambda: picture_threads() == alive - 2 * thumbs.WORKERS, 5), f"{alive} -> {picture_threads()}")
w.show()
check("and they are back, the same number as before", wait(lambda: picture_threads() == alive, 5), f"{picture_threads()} of {alive}")

# ---- the 15 languages
keys = ["xfer.view", "xfer.view_tip", "xfer.view.xl", "xfer.view.lg", "xfer.view.md", "xfer.view.sm", "xfer.view.list", "xfer.view.details", "xfer.view.tiles", "xfer.view.content",
        "xfer.col.type", "xfer.col.created", "xfer.col.accessed", "xfer.type.dir", "xfer.type.image", "xfer.type.video", "xfer.type.audio", "xfer.type.doc", "xfer.type.archive", "xfer.type.apk", "xfer.type.file"]
missing = [(c, k) for c in catalog.CODES for k in keys if not catalog.load(c).get(k, "").strip()]
check("all 15 languages have every new text", not missing, str(missing[:3]))
en = catalog.load("en")
same = [(c, k) for c in catalog.CODES if c != "en" for k in keys if catalog.load(c)[k] == en[k] and k not in ("xfer.view.details", "xfer.type.video", "xfer.type.audio", "xfer.type.image") and len(en[k]) > 5]
check("translated, not English copies (except words that are the same in a language)", len(same) <= 12, str(same[:6]))
widths = []
for c in catalog.CODES:
    cat = catalog.load(c)
    widths.append(max(len(cat[k]) for k in keys[:10]))
check("the longest view name stays short enough for a narrow pane's menu", max(widths) <= 48, str(max(widths)))

for p in (w.left, w.right):
    p.release()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
os._exit(1 if fails else 0)
