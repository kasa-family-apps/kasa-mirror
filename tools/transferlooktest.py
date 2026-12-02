# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The new look of the file window (DOSYA-ARAYUZ-01):  python tools/transferlooktest.py   (no phone: both sides show this computer; nothing is copied)
Only the look is checked: Explorer-style rows (drawn icons by kind, folders above files whichever way a column is sorted, sort arrow), the address bar (steps, a click goes
there, a narrow window folds the first steps into "..."), the two sides, the theme and the language following live, right-to-left. The way files are copied is not touched here."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolButton  # noqa: E402

from kasamirror.arms.icons import IconsArm  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.transfer import look  # noqa: E402
from kasamirror.arms.transfer.window import TransferWindow  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402
from kasamirror.ports import texts  # noqa: E402

app = QApplication([])
IconsArm()                                  # every icon of the program comes from the icon arm (the brain makes it in the real program)
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


lang = {"code": "tr"}
texts.install(lambda key, **v: catalog.load(lang["code"]).get(key, key).format(**v))


def pump(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def names(pane):
    return [pane.list.topLevelItem(i).text(0) for i in range(pane.list.topLevelItemCount())]


def wait_for(pane, count):
    end = time.time() + 5
    while pane.list.topLevelItemCount() != count and time.time() < end:
        pump(0.05)


root = Path(tempfile.mkdtemp(prefix="kasa_look_")) / "Pictures" / "Camera" / "2026"
root.mkdir(parents=True)
for d in ("Zeta", "alfa", "Mavi"):
    (root / d).mkdir()
files = {"b_photo.jpg": 300, "a_clip.mp4": 50, "c_song.mp3": 700, "d_paper.pdf": 20, "e_pack.zip": 9, "f_app.apk": 400, "g_notes.txt": 5, "h_other.bin": 1}
for i, (n, size) in enumerate(files.items()):
    p = root / n
    p.write_bytes(b"x" * size)
    os.utime(p, (1_700_000_000 + i * 1000, 1_700_000_000 + i * 1000))
app.setPalette(theme._palette(theme._DARK, (120, 120, 128)))

w = TransferWindow()
w.set_devices([])
w.left.choose("pc", str(root))
w.right.choose("pc", str(root.parent))
w.resize(1000, 560)
w.show()
wait_for(w.left, 11)
pump()

# ---- rows
check("the folder lists its 3 folders and 8 files", w.left.list.topLevelItemCount() == 11, str(names(w.left)))
first = names(w.left)
check("by name, A to Z: folders first (without regard to case), then files", first[:3] == ["alfa", "Mavi", "Zeta"] and first[3:] == sorted(files, key=str.lower), str(first))
w.left.list.sortByColumn(0, Qt.SortOrder.DescendingOrder)
pump(0.1)
desc = names(w.left)
check("by name, Z to A: folders are STILL above the files (like Explorer)", desc[:3] == ["Zeta", "Mavi", "alfa"] and desc[3:] == sorted(files, key=str.lower, reverse=True), str(desc))
w.left.list.sortByColumn(3, Qt.SortOrder.AscendingOrder)
pump(0.1)
by_size = names(w.left)
check("by size: folders above, files from the smallest to the largest (numbers, not text)", by_size[3:] == sorted(files, key=files.get), str(by_size))
w.left.list.sortByColumn(3, Qt.SortOrder.DescendingOrder)
pump(0.1)
check("by size, largest first: folders still above", names(w.left)[:3] != [] and set(names(w.left)[:3]) == {"alfa", "Mavi", "Zeta"} and names(w.left)[3:] == sorted(files, key=files.get, reverse=True))
w.left.list.sortByColumn(1, Qt.SortOrder.AscendingOrder)
pump(0.1)
dated = [n for n in names(w.left) if n in files]
check("by date: oldest first (the files were stamped in this order)", dated == list(files), str(dated))
head = w.left.list.headerItem()
check("the sorted column shows an arrow in its title, the others do not", "▲" in head.text(1) and "▲" not in head.text(0) and "▼" not in head.text(2), str([head.text(i) for i in range(3)]))
check("the column order is the Explorer's: name, date modified, type, size (size on the right), then the dates this computer adds", head.text(0).startswith("Ad") and head.text(1).startswith("Değiştirilme") and head.text(2).startswith("Tür") and head.text(3).startswith("Boyut") and w.left.list.topLevelItem(0).textAlignment(3) & Qt.AlignmentFlag.AlignRight)
w.left.list.sortByColumn(0, Qt.SortOrder.AscendingOrder)
pump(0.1)

# ---- icons
icons = {}
for i in range(w.left.list.topLevelItemCount()):
    item = w.left.list.topLevelItem(i)
    icons[item.text(0)] = item.data(0, Qt.ItemDataRole.UserRole + 2)
check("each row has a kind (folder, image, video, sound, document, archive, app, other)", icons["alfa"] == "dir" and icons["b_photo.jpg"] == "image" and icons["a_clip.mp4"] == "video" and icons["c_song.mp3"] == "audio" and icons["d_paper.pdf"] == "doc" and icons["e_pack.zip"] == "archive" and icons["f_app.apk"] == "apk" and icons["h_other.bin"] == "file", str(icons))
sizes = {k: look.row_icon(k).pixmap(20, 20).toImage() for k in ("dir", "image", "video", "audio", "doc", "archive", "apk", "file")}
check("the eight icons are drawn and all look different from each other", all(not v.isNull() for v in sizes.values()) and len({bytes(v.constBits()) for v in sizes.values()}) == 8)
folder = look.folder_icon()
check("a selected row does not tint its icon (the same picture in every state)", folder.pixmap(20, 20, QIcon.Mode.Selected).toImage() == folder.pixmap(20, 20, QIcon.Mode.Normal).toImage())
check("the folder icon is Explorer yellow", look.folder_icon().pixmap(20, 20).toImage().pixelColor(10, 12).red() > 200)

# ---- the address bar
bar = w.left.address
steps = bar.steps()
check("the address bar shows the folder as steps down to it, the last one being the folder itself", steps[-1][1] == str(root) and steps[-2][1] == str(root.parent) and len(steps) >= 4 and steps[-1][0] == "2026", str(steps[-3:]))
buttons = [b for b in bar.findChildren(QToolButton) if b.toolTip() == str(root.parent)]
check("each step is a button; pressing one goes to that folder", len(buttons) == 1)
buttons[0].click()
wait_for(w.left, 1)
pump(0.2)
check("... the pane shows that folder (its one child: 2026) and the bar follows", w.left.folder == str(root.parent) and names(w.left) == ["2026"] and bar.steps()[-1][1] == str(root.parent), f"{w.left.folder} {names(w.left)}")
w.left.go_up()
pump(0.3)
check("the up button goes one folder up", w.left.folder == str(root.parent.parent))
w.left.choose("pc", str(root))
wait_for(w.left, 11)
bar.resize(200, 32)
pump(0.2)
narrow = bar.findChildren(QToolButton)
check("a narrow window: the first steps fold into '...' and the folder you are in is still readable", any(b.text() == "…" for b in narrow) and any(b.text() == "2026" for b in narrow), str([b.text() for b in narrow]))
more = next(b for b in narrow if b.text() == "…")
check("the '...' lists the folded steps (a menu)", more.menu() is not None and len(more.menu().actions()) >= 1, str([a.text() for a in more.menu().actions()]) if more.menu() else "")
w.left.list.itemDoubleClicked.emit(w.left.list.topLevelItem(0), 0)
wait_for(w.left, 0)
pump(0.2)
check("double-clicking a folder goes into it, the bar follows", w.left.folder == str(root / "alfa") and bar.steps()[-1][0] == "alfa", w.left.folder)
w.left.choose("pc", str(root))
wait_for(w.left, 11)

# ---- both sides, direction buttons, labels (the approved design: two equal sides, an arrow between them, only the usable arrow coloured)
check("both sides are there, each with place, up, refresh, address, list", all(p.combo.count() >= 1 and p.up.icon() and not p.up.icon().isNull() and not p.refresh_btn.icon().isNull() for p in (w.left, w.right)))
check("the place list names this computer with its own icon", not w.left.combo.itemIcon(0).isNull() and w.left.combo.itemText(0) == "Bu bilgisayar")
check("no copy button inside a side any more: the two arrows between the sides do it", not hasattr(w.left, "copy_btn") and w.to_right.objectName() == "dir" and w.to_left.objectName() == "dir")
check("nothing picked: neither arrow can be used (neither is coloured)", not w.to_right.isEnabled() and not w.to_left.isEnabled())
check("the arrows name where they send (this computer on both sides here)", w.to_right.text() == "Bilgisayara" and "Bu bilgisayar" in w.to_right.toolTip(), w.to_right.text())
w.left.list.selectAll()
pump(0.1)
check("files picked on the left: only the arrow that starts there can be used", w.to_right.isEnabled() and not w.to_left.isEnabled())
w.right.list.selectAll()
pump(0.1)
check("picking on the other side leaves nothing picked on the first (one arrow at a time)", w.to_left.isEnabled() and not w.to_right.isEnabled() and not w.left.list.selectedItems())
count = w.right.count.text()
check("under the list: how many items, how many picked", count.startswith("Öğe: 1") and "Seçili: 1" in count, count)
w.left.list.selectAll()
pump(0.1)
count = w.left.count.text()
check("... with the size of the picked files (a folder has none)", "Öğe: 11 · Seçili: 11" in count and "KB" in count, count)
check("the quiet 'ready' line shows while nothing is said, and the note that files are only copied", w.ready.isVisibleTo(w) and "Kopyalamaya hazır" == w.ready.text() and "silinmez" in w.note.text(), w.ready.text())
check("the idle window shows no progress bar", not w.progress_box.isVisibleTo(w))
check("the set-as-drop-folder button is still there and names the state", w.left.default_btn.text() in ("Bırakma klasörü yap", "Bırakma klasörü"), w.left.default_btn.text())
w.left.default_btn.click()
pump(0.1)
check("... pressing it makes this folder the drop folder", w.left.default_btn.text() == "Bırakma klasörü" and not w.left.default_btn.isEnabled())

# ---- up to the very top: every drive of this computer, then nothing above
w.left.choose("pc", str(root))
wait_for(w.left, 11)
top = w.left.endpoint
drive = os.path.splitdrive(str(root))[0] + "\\"
check("this computer: the folder above a drive is the list of drives, and above that nothing", top.parent(drive) == "" and top.parent("") == "", repr(top.parent(drive)))
check("the top lists every drive that answers (disks, USB sticks)", [e.name for e in top.listdir("")] == top.roots() and drive in top.roots() and all(e.is_dir for e in top.listdir("")))
w.left.show_folder("")
wait_for(w.left, len(top.roots()))
pump(0.2)
shown_drives = [w.left.list.topLevelItem(i).text(0) for i in range(w.left.list.topLevelItemCount())]
real_drives = [w.left.list.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) for i in range(w.left.list.topLevelItemCount())]
check("the pane shows the drives at the top and its address is just 'Bu bilgisayar'", w.left.folder == "" and real_drives == top.roots() and w.left.address.steps() == [("Bu bilgisayar", "")], str(w.left.address.steps()))
check("each drive shows the name File Explorer gives it, with its letter: 'Yerel Disk (C:)' style, while the real path stays 'C:\\'", all(f"({r[0]}:)" in n for n, r in zip(shown_drives, real_drives)), str(shown_drives))
w.left.list.selectAll()
pump(0.1)
w.to_right.click()
pump(0.1)
check("... where nothing is copied from (it only shows the way)", "sürücü" in w.result.text() and w._job is None, w.result.text())
w.result.setText("")
w.left.reload()
wait_for(w.left, len(top.roots()))
check("refresh at the top stays at the top", w.left.folder == "" and w.left.list.topLevelItemCount() == len(top.roots()))
w.left.list.itemDoubleClicked.emit(w.left.list.topLevelItem(0), 0)
pump(0.5)
check("a drive opens like a folder, and its address starts at 'Bu bilgisayar'", w.left.folder == top.roots()[0] and w.left.address.steps()[0] == ("Bu bilgisayar", "") and w.left.address.steps()[-1][1] == top.roots()[0], str(w.left.address.steps()))
check("... the drive is ONE step with its Explorer name (no 'C:' followed by 'C:\\')", [n for n, _p in w.left.address.steps()].count(shown_drives[0]) == 1 and not any(n.rstrip("\\") in ("C:", "D:") for n, _p in w.left.address.steps()), str(w.left.address.steps()))
w.left.go_up()
pump(0.3)
check("up from a drive goes to the top list", w.left.folder == "")
w.left.choose("pc", str(root))
wait_for(w.left, 11)
inside = w.left.address.steps()
check("a folder deep in a drive reads like Explorer: This computer > Local disk (C:) > ... > the folder; every step still goes to its real path",
      inside[0] == ("Bu bilgisayar", "") and f"({drive[0]}:)" in inside[1][0] and inside[1][1] == drive and inside[-1] == ("2026", str(root)) and all(os.path.isdir(pth) for _n, pth in inside[1:]), str(inside[:3]))
denied = Path(tempfile.mkdtemp(prefix="kasa_denied_"))
import kasamirror.arms.transfer.endpoints as endpoints  # noqa: E402
real_scandir = os.scandir


def refuse(path):
    if str(path) == str(denied):
        raise PermissionError(13, "Access is denied")
    return real_scandir(path)


os.scandir = refuse
w.left.show_folder(str(denied))
pump(0.5)
os.scandir = real_scandir
check("a folder Windows does not open says so in plain words, nothing is forced", w.left.status.isVisibleTo(w.left) and "erişim izni yok" in w.left.status.text(), w.left.status.text())
w.left.choose("pc", str(root))
wait_for(w.left, 11)

# ---- the phone's side, without a phone (the adb answers are made up; nothing can reach a real one)
phone = endpoints.PhoneEndpoint("FAKE")
check("phone: the internal storage and card tops are told apart from folders", phone.is_volume("/sdcard") and phone.is_volume("/storage/ABCD-1234") and not phone.is_volume("/sdcard/DCIM") and not phone.is_volume("/storage/emulated") and not phone.is_volume("/storage/ABCD-1234/Music"))
check("phone: a folder's parent is the folder above, a storage's parent is the storage list, above it nothing",
      phone.parent("/sdcard/DCIM/Camera") == "/sdcard/DCIM" and phone.parent("/sdcard") == "" and phone.parent("/storage/ABCD-1234/Music") == "/storage/ABCD-1234" and phone.parent("/storage/ABCD-1234") == "" and phone.parent("") == "")


class Done:
    def __init__(self, out, code=0):
        self.stdout, self.returncode = out, code


phone._sh = lambda command, timeout=20: Done("emulated\nABCD-1234\nself\n")
vol = phone.volumes()
check("phone: the storage list has the internal storage and each other storage, not the technical entries", [e.name for e in vol] == ["/sdcard", "/storage/ABCD-1234"] and vol[0].label_key == "xfer.vol.internal" and vol[1].label_key == "xfer.vol.external" and vol[1].label == "", str(vol))
check("phone: its names are readable: internal storage, never 'sdcard'", phone.name_of("/sdcard") == "Dahili depolama" and phone.name_of("/storage/emulated/0") == "Dahili depolama" and phone.name_of("/sdcard/DCIM") == "DCIM")
check("phone: a storage whose kind Android did not tell is 'external storage', never called a card on a guess", vol[1].label_key == "xfer.vol.external" and phone.name_of("/storage/ABCD-1234") == "Harici depolama", str(vol[1]))
dump = """DiskInfo{disk:179,64}:
    sysPath=/devices/platform/soc/mmc_host/mmc1
    size=63864569856 label=SanDisk flags=SD
VolumeInfo{public:179,65}:
    type=PUBLIC diskId=disk:179,64 partGuid= mountFlags=VISIBLE
    fsType=exfat fsUuid=ABCD-1234 fsLabel=
    path=/storage/ABCD-1234 internalPath=/mnt/media_rw/ABCD-1234
DiskInfo{disk:8,0}:
    sysPath=/devices/platform/xhci/usb1
    flags=USB
VolumeInfo{public:8,1}:
    type=PUBLIC diskId=disk:8,0
    path=/storage/1111-2222
VolumeInfo{emulated}:
    type=EMULATED diskId= path=/storage/emulated
"""
check("phone: Android's own text tells an SD card from a USB drive (and an unknown one is left out)", endpoints.storage_kinds(dump) == {"ABCD-1234": "xfer.vol.card", "1111-2222": "xfer.vol.usb"} and endpoints.storage_kinds("nothing") == {} and endpoints.storage_kinds("DiskInfo{disk:1,2}:\n flags=0x4\nVolumeInfo{public:1,3}:\n diskId=disk:1,2\n path=/storage/AAAA-BBBB\n") == {"AAAA-BBBB": "xfer.vol.card"})
phone._sh = lambda command, timeout=20: Done("emulated\nABCD-1234\n1111-2222\nself\n") if command.startswith("ls -1") else Done(dump)
vol = phone.volumes()
check("phone: the list shows the internal storage, the SD card and the USB drive by their real kind",
      [(e.name, e.label_key) for e in vol] == [("/sdcard", "xfer.vol.internal"), ("/storage/ABCD-1234", "xfer.vol.card"), ("/storage/1111-2222", "xfer.vol.usb")] and phone.name_of("/storage/ABCD-1234") == "SD kart" and phone.name_of("/storage/1111-2222") == "USB sürücü", str(vol))
phone._sh = lambda command, timeout=20: Done("emulated\nAAAA-1111\nBBBB-2222\nself\n") if command.startswith("ls -1") else Done("DiskInfo{disk:1,1}:\n flags=SD\nVolumeInfo{public:1,2}:\n diskId=disk:1,1\n path=/storage/AAAA-1111\nDiskInfo{disk:2,1}:\n flags=SD\nVolumeInfo{public:2,2}:\n diskId=disk:2,1\n path=/storage/BBBB-2222\n")
vol = phone.volumes()
check("phone: two cards are told apart by their id", [e.label for e in vol[1:]] == ["AAAA-1111", "BBBB-2222"] and phone.name_of("/storage/AAAA-1111") == "SD kart (AAAA-1111)", str([(e.label_key, e.label) for e in vol]))
check("phone: the real folder paths are untouched by the names (only the shown name differs)", phone.join("/sdcard", "DCIM") == "/sdcard/DCIM" and phone.parent("/sdcard/DCIM") == "/sdcard")



def listing(command):
    try:
        phone.listdir("/sdcard/x")
        return ""
    except endpoints.TransferError as exc:
        return exc.key


phone._sh = lambda command, timeout=20: Done("@@NOCD\n") if command.startswith("if cd") else Done("", 0)
check("phone: a folder the shell may not enter is reported as 'not allowed', not as empty", listing(None) == "xfer.err.denied", listing(None))
phone._sh = lambda command, timeout=20: Done("ls: /x: Permission denied\n") if command.startswith("ls -A") else Done("")
check("phone: a folder that lists nothing and says 'permission denied' is reported as not allowed", listing(None) == "xfer.err.denied", listing(None))
phone._sh = lambda command, timeout=20: Done("")
check("phone: a really empty folder stays empty", phone.listdir("/sdcard/Empty") == [])

# ---- the place of each side: one shared component, an arrow only when there is something to choose, the same device never on both sides
from kasamirror.ports import Device  # noqa: E402
from kasamirror.arms.transfer.panel import PlaceCombo  # noqa: E402
w.left.choose("pc", str(root))
w.right.choose("pc", str(root.parent))
w.set_devices([])
pump(0.2)
check("both sides use the same component for their place", type(w.left.combo) is PlaceCombo and type(w.right.combo) is PlaceCombo)
check("no phone: nothing to choose, no arrow, and the name does not open a list", not w.left.combo._pick and not w.right.combo._pick)
phone_a, phone_b = Device("AAAA", "device", name="Telefon A"), Device("BBBB", "device", name="Telefon B")
w.set_devices([phone_a])
pump(0.3)
check("one phone: a phone appearing while both sides show this computer takes the empty side", w.left.key == "pc" and w.right.key == "AAAA", f"{w.left.key} {w.right.key}")
check("one phone: this computer on one side, the phone on the other: one place each, no arrow on either", [w.left.combo.itemText(i) for i in range(w.left.combo.count())] == ["Bu bilgisayar"] and [w.right.combo.itemText(i) for i in range(w.right.combo.count())] == ["Telefon A"] and not w.left.combo._pick and not w.right.combo._pick)
w.set_devices([phone_a, phone_b])
pump(0.3)
left_list = [w.left.combo.itemText(i) for i in range(w.left.combo.count())]
right_list = [w.right.combo.itemText(i) for i in range(w.right.combo.count())]
check("two phones: each side offers the connected phones by name, never the one the other side shows", left_list == ["Bu bilgisayar", "Telefon B"] and right_list == ["Telefon A", "Telefon B"], f"{left_list} {right_list}")
check("... and both sides now show the arrow (something to choose)", w.left.combo._pick and w.right.combo._pick)
w.right.list.selectAll()
pump(0.1)
w.right.combo.activated.emit(1)
pump(0.3)
check("picking the other phone on the right shows its files, clears what was picked and keeps the left side as it was", w.right.key == "BBBB" and not w.right.list.selectedItems() and w.left.key == "pc" and not w.to_left.isEnabled(), f"{w.right.key}")
left_list = [w.left.combo.itemText(i) for i in range(w.left.combo.count())]
check("... the phone the right side left is offered on the left again, the one it took is not", left_list == ["Bu bilgisayar", "Telefon A"], str(left_list))
w.left.combo.activated.emit(1)
pump(0.3)
check("the left side chooses on its own (here the other phone): the two sides never show the same device", w.left.key == "AAAA" and w.right.key == "BBBB" and [w.right.combo.itemText(i) for i in range(w.right.combo.count())] == ["Bu bilgisayar", "Telefon B"], f"{w.left.key} {w.right.key}")
check("the arrows say where they send (to phone on both here)", w.to_right.text() == "Telefona" and w.to_left.text() == "Telefona" and "Telefon B" in w.to_right.toolTip() and "Telefon A" in w.to_left.toolTip(), f"{w.to_right.toolTip()} / {w.to_left.toolTip()}")
# a copy that runs keeps the target it was started with, whatever the sides show afterwards
from kasamirror.arms.transfer.endpoints import PhoneEndpoint  # noqa: E402
class StubJob:
    def __init__(self, src, dst, paths, folder):
        self.dst, self.folder = dst, folder
        self.progress = type("S", (), {"connect": lambda *_: None})()
        self.conflict = self.finished = self.progress
    def start(self):
        pass
import kasamirror.arms.transfer.window as window_module  # noqa: E402
real_job = window_module.TransferJob
window_module.TransferJob = StubJob
w.start(w.left.endpoint, ["x"], w.right.endpoint, "/sdcard/Download", w.right)
target_before = (w._job.dst.key, w._job.folder, w._dst_place)
w.right.combo.activated.emit(1)
pump(0.3)
check("a copy that is running keeps its target device and folder when a side's place is changed", w._job is not None and (w._job.dst.key, w._job.folder, w._dst_place) == target_before and target_before[0] == "BBBB", str(target_before))
w._job = None
window_module.TransferJob = real_job
w.set_devices([phone_b])
pump(0.3)
check("a phone that is unplugged leaves the lists and its side goes back to this computer (with a note)", w.left.key == "pc" and all("Telefon A" not in w.left.combo.itemText(i) and "Telefon A" not in w.right.combo.itemText(i) for i in range(w.left.combo.count())), f"{w.left.key} {w.right.key}")
w.set_devices([])
w.left.choose("pc", str(root))
w.right.choose("pc", str(root.parent))
pump(0.2)

# ---- the labels of the two arrows fit the 84 px buttons in every language (bold 12 px; the room for text is about 72 px)
from PySide6.QtGui import QFont, QFontMetrics  # noqa: E402
_f = QFont(app.font())
_f.setPixelSize(12)
_f.setBold(True)
_m = QFontMetrics(_f)
too_wide = [(c, k, _m.horizontalAdvance(catalog.load(c)[k])) for c in catalog.CODES for k in ("xfer.btn.phone", "xfer.btn.pc") if _m.horizontalAdvance(catalog.load(c)[k]) > 72]
check("the arrow labels fit the button in all 15 languages", not too_wide, str(too_wide))
check("the folder-access message names no operating system (it is shown for this computer and for the phone) in any language", all("Android" not in catalog.load(c)["xfer.err.denied"] and "Windows" not in catalog.load(c)["xfer.err.denied"] for c in catalog.CODES))

# ---- theme and language follow live
dark_sheet = look.sheet()
dark_up = look.tool_icon("up").pixmap(20, 20).toImage()
app.setPalette(theme._palette(theme._LIGHT, (150, 150, 158)))
pump(0.2)
check("the theme changes: the style sheet is made again from the new colours", look.sheet() != dark_sheet and w.styleSheet() == look.sheet() and not look.is_dark())
check("the icons are drawn again for the new theme (the page is white on both, the tool icons follow the text colour)", look.tool_icon("up").pixmap(20, 20).toImage() != dark_up)
app.setPalette(theme._palette(theme._DARK, (120, 120, 128)))
pump(0.2)
check("... and back", w.styleSheet() == dark_sheet and look.is_dark())
lang["code"] = "ja"
texts.changed.emit()
pump(0.2)
head = w.left.list.headerItem()
check("the language follows while the window is open (column titles, arrow kept)", head.text(0).startswith(catalog.load("ja")["xfer.col.name"]) and "▲" in head.text(0), head.text(0))
check("... and the new texts of the window too (ready line, arrow labels)", w.ready.text() == catalog.load("ja")["xfer.ready"] and w.to_right.text() == catalog.load("ja")["xfer.btn.pc"])
lang["code"] = "tr"
texts.changed.emit()

# ---- sideways resizing of the window (DOSYA-AKTARIMI-YATAY-RESIZE-01): no step comes up as a window of its own, the steps take their places at once and stay put
from PySide6.QtCore import QEvent, QObject  # noqa: E402
from PySide6.QtWidgets import QLabel  # noqa: E402


class Strays(QObject):
    """a button or an arrow shown as a window of its own: the ghost boxes of the report"""
    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and type(obj) in (QToolButton, QLabel) and obj.isWindow():
            self.seen.append(obj.text())
        return False


def steps_drawn(bar):
    """the buttons and arrows of a bar, with where each one is"""
    return sorted(((x.x(), x.width(), x.text(), x.toolTip(), x) for kind in (QToolButton, QLabel) for x in bar.findChildren(kind)), key=lambda s: s[:3])


w.resize(200, 560)
pump()
low = w.width()                                     # the narrowest the window allows
widths = list(range(low, low + 701, 7)) + list(range(low + 700, low - 1, -11))
strays = Strays()
app.installEventFilter(strays)
for width in widths:                                # a fast drag: one size after the other, no event loop in between
    w.resize(width, 560)
pump()
app.removeEventFilter(strays)
check("fast sideways resizing: no step comes up as a window of its own", not strays.seen, f"{len(strays.seen)} shown, e.g. {strays.seen[:3]}")
late, remade, moved, kinds, last = [], [], [], set(), {}
for width in widths:
    w.resize(width, 560)
    bars = (w.left.address, w.right.address)
    at_once = [[s[:3] for s in steps_drawn(b)] for b in bars]
    pump(0.02)
    for side, b in enumerate(bars):
        drawn = steps_drawn(b)
        if at_once[side] != [s[:3] for s in drawn]:
            late.append(width)
        folders = tuple(s[3] for s in drawn)
        kinds.add((side, folders))
        roomy = all(s[1] >= s[4].sizeHint().width() for s in drawn)         # (a bar too narrow for its steps shares the room out: they follow the width)
        if side in last and last[side][0] == folders:
            if {id(s[4]) for s in drawn} != {id(s[4]) for s in last[side][1]}:
                remade.append(width)
            if roomy and last[side][2] and [s[0] for s in drawn] != [s[0] for s in last[side][1]]:
                moved.append(width)
        last[side] = (folders, drawn, roomy)
check("... the sizes tried show both more and fewer folders", len(kinds) >= 4, str(len(kinds)))
check("each size change settles at once (the steps are not spread out first and pulled together after)", not late, str(late[:5]))
check("the same folders shown: the same buttons stay and do not move", not remade and not moved, f"remade at {remade[:3]}, moved at {moved[:3]}")
w.resize(1000, 560)
pump()

# ---- right to left
w.left.list.selectAll()
pump(0.1)
ltr_icon = w.to_right.icon().pixmap(26, 26, QIcon.Mode.Normal).toImage()
w.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
pump(0.1)
rtl_icon = w.to_right.icon().pixmap(26, 26, QIcon.Mode.Normal).toImage()
flipped = ltr_icon.flipped(Qt.Orientation.Horizontal)


def apart(one, other):
    """The largest difference of any pixel in any channel (edge smoothing may differ by a step or two between a drawn picture and its mirror)."""
    return max(abs(x - y) for i in range(one.width()) for j in range(one.height()) for x, y in zip(one.pixelColor(i, j).getRgb(), other.pixelColor(i, j).getRgb()))


check("right to left: the arrows turn round with the sides", rtl_icon != ltr_icon and rtl_icon.size() == flipped.size() and apart(rtl_icon, flipped) <= 8, f"{apart(rtl_icon, flipped)}")
w.left.address.set_folder(w.left.endpoint, str(root))
pump(0.1)
seps = [l.text() for l in w.left.address.findChildren(type(w.left.status)) if l.text() in ("›", "‹")]
check("right to left: the step arrows turn around", seps and set(seps) == {"‹"}, str(seps))
w.close()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
