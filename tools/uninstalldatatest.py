# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The exact Inno cleanup routine and uninstall code on synthetic data: every file the app owns goes, everything else stays, only the adb started from the app's own folder is
closed, and a running program stops the removal. The real application is neither installed nor removed: a throw-away one-file program with its own id is installed in a temporary
folder, with the data folder and the temporary folder redirected there: the user's own temporary files are never looked at. The user's personal files (screenshots, recordings,
copied files) are checked byte for byte, in Windows-like folders of a stand-in profile and in the app's own folders should the user have chosen one of those. Stand-in programs
are copies of Windows' ping (it talks to this computer only). No phone, no adb."""
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kasamirror.host import save_places, userdata  # noqa: E402

INNO = Path(os.environ["LOCALAPPDATA"]) / "Programs/Inno Setup 6/ISCC.exe"
if not INNO.is_file():
    INNO = Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/ISCC.exe"
PING = Path(os.environ["SystemRoot"]) / "System32/PING.EXE"
HIDDEN = subprocess.CREATE_NO_WINDOW


def write(folder, name, content):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def junction(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
                   capture_output=True, check=True)


def recorded(folder, files):
    """An adb folder as the app leaves it: the files and the record of their SHA-256."""
    for name, content in files.items():
        write(folder, name, content)
    ini = "[KASA Mirror]\nformat=1\n[Files]\n"
    ini += "".join(f"{name}={sha256(content).hexdigest()}\n" for name, content in files.items())
    return write(folder, "KASA-MIRROR-FILES.ini", ini.encode("ascii"))


ACCEPTANCE = b'{"license": "android-sdk-license"}'
procs = []
with tempfile.TemporaryDirectory(prefix="kasa-uninstall-data-") as parent:
    root = Path(parent).resolve()
    try:
        data, full, legacy, outside, temp = [root / n for n in ("application-data", "full-data", "legacy", "outside", "temp")]
        running = PING.read_bytes()

        # ---- a folder that also holds the user's own files
        settings = write(data, "settings.ini", b"[appearance]\ntheme=dark\n")
        gone = [settings]
        adb = data / "platform-tools"
        manifest = recorded(adb, {"adb.exe": running, "KASA-MIRROR-ACCEPTED.json": ACCEPTANCE, "AdbWinApi.dll": b"synthetic original library"})
        gone += [manifest, adb / "adb.exe", adb / "KASA-MIRROR-ACCEPTED.json"]
        user_files = {
            write(data, "capture.png", b"synthetic PNG"): b"synthetic PNG",
            write(data, "recording/video.mp4", b"synthetic MP4"): b"synthetic MP4",
            write(data, "cache/textures/holiday.png", b"user picture"): b"user picture",
            write(data, "cache/mine/notes.txt", b"user notes"): b"user notes",
            write(data, "settings.ini.backup-of-mine", b"user backup"): b"user backup",
            write(data, ".platform-tools.new-notes/keep.txt", b"user folder with a similar name"): b"user folder with a similar name",
            write(data, ".adb-download-x1/mine.txt", b"user file in a download folder"): b"user file in a download folder",
            write(adb, "transfer.dat", b"synthetic transfer"): b"synthetic transfer",
            write(adb, "AdbWinApi.dll", b"replacement user data"): b"replacement user data",
            write(legacy, "settings.ini", b"transferred same-name file"): b"transferred same-name file",
            write(legacy, "platform-tools/adb.exe", b"unverified legacy adb"): b"unverified legacy adb",
            write(legacy, "platform-tools/KASA-MIRROR-ACCEPTED.json", b"a file of the user under that name"): b"a file of the user under that name",
            write(outside, "settings.ini", b"external file"): b"external file",
            write(outside, "qqpc_opengl", b"external cache-like file"): b"external cache-like file",
            write(temp, "kasa-adb-ab12cd34/keep.txt", b"user file in temp"): b"user file in temp",
            write(temp, "other-folder/platform-tools.zip", b"another program's download"): b"another program's download",
        }
        gone += [write(data, "cache/textures/walnut-grain-r1-qt6.12.0.png", b"texture"),
                 write(data, ".adb-download-x1/platform-tools.zip", b"half download"),
                 write(temp, "kasa-adb-ab12cd34/platform-tools.zip", b"old half download")]
        junction(data / "chosen-destination", outside)
        junction(data / "cache/qtpipelinecache-linked", outside)
        junction(data / ".platform-tools.new-77/linked", outside)
        junction(root / "redirected-data", outside)

        # ---- a folder that holds only what the app itself writes: nothing may remain, not even the folder
        for name in ("settings.ini", "settings.ini.Ab12Cd"):
            write(full, name, b"[language]\nsetup=tr\n")
        write(full, "settings.ini.lock", b"")
        for name in ("phone_1796667535018.jpg", "phone_full_1796667535019.png", "w3_1796667535020.png"):     # inspection pictures a stopped program left
            write(full, "agent-pictures/" + name, b"i")
        write(full, "cache/textures/metal-tile-ffb8995a-r1-qt6.12.0.png", b"t")
        write(full, "cache/textures/walnut-grain-r1-qt6.12.0.png.4321.partial", b"t")
        write(full, "cache/qtshadercache-x86_64-little_endian-llp64/023b9e4228f85219707672bca89e9a1cf9030480", b"s")
        write(full, "cache/qtshadercache-x86_64-little_endian-llp64/023b9e4228f85219707672bca89e9a1cf9030480.Xy12Za", b"s")
        write(full, "cache/qtpipelinecache-x86_64-little_endian-llp64/qqpc_opengl", b"p")
        recorded(full / "platform-tools", {"adb.exe": running, "KASA-MIRROR-ACCEPTED.json": ACCEPTANCE, "NOTICE.txt": b"notice"})
        recorded(full / "platform-tools.old-1234", {"adb.exe": b"the previous copy", "KASA-MIRROR-ACCEPTED.json": ACCEPTANCE})
        write(full, ".platform-tools.new-99/platform-tools/lib/part.dll", b"unpacked")
        write(full, ".adb-download-q8w7e6/platform-tools.zip", b"half download")
        write(full, ".adb-download-empty/platform-tools.zip", b"")

        # ---- the user's personal files: where the app saves them by default (never inside its data folder), in folders the user may choose, and even inside the app's folders
        for kind in (save_places.SHOTS, save_places.VIDEOS):
            assert not save_places.default_folder(kind).resolve().is_relative_to(userdata.data_dir().resolve()), "a default save folder lies inside the app's data folder"
        profile = root / "profile"
        own_folder = profile / "AppData/Local/KASA Mirror"
        screenshots, videos, copied = profile / "Pictures/Screenshots", profile / "Videos", profile / "Downloads"
        shot = "Galaxy_S22_Ultra_20261201_120000.png"                       # the names the program gives (device title, date, time)
        video = "Galaxy_S22_Ultra_20261201_120000.mp4"
        places = [screenshots, videos, copied, profile / "Documents/Phone files", profile / "Desktop",
                  own_folder, own_folder / "my captures", own_folder / "platform-tools", own_folder / "cache", own_folder / "cache/textures"]
        personal = {}
        for i, place in enumerate(places):
            for name in (shot, shot.replace(".png", "_2.png"), video, video.replace(".mp4", "_p2.mp4"), "IMG_20261201_120000.jpg", "report.pdf", "backup.zip", "photos/holiday.png",
                         "settings.json", "notes.txt"):
                content = f"personal file {i} {name}".encode()
                personal[write(place, name, content)] = content
        chosen = f"[capture]\nfolder={screenshots.as_posix()}\n[recording]\nfolder={videos.as_posix()}\n[transfer]\nfolder={copied.as_posix()}\n"
        own_settings = write(own_folder, "settings.ini", chosen.encode())
        recorded(own_folder / "platform-tools", {"adb.exe": b"the app's adb", "KASA-MIRROR-ACCEPTED.json": ACCEPTANCE})
        junction(own_folder / "to-my-pictures", profile / "Pictures")

        # ---- stand-ins: the app's own adb (closed) and another adb elsewhere (left running)
        other = write(root / "shared-sdk/platform-tools", "adb.exe", running)
        start = lambda exe: subprocess.Popen([str(exe), "-n", "120", "127.0.0.1"], cwd=str(exe.parent), stdout=subprocess.DEVNULL, creationflags=HIDDEN)
        own_full, own_mixed, shared = start(full / "platform-tools/adb.exe"), start(adb / "adb.exe"), start(other)
        procs += [own_full, own_mixed, shared]

        script = root / "cleanup.iss"
        helper = ROOT / "packaging/uninstall_data.iss"
        script.write_text(f"""[Setup]
AppName=KASA Mirror Cleanup Fixture
AppVersion=1
DefaultDirName={root / "no-install"}
OutputDir={root}
OutputBaseFilename=cleanup
PrivilegesRequired=lowest
Uninstallable=no
CreateUninstallRegKey=no
[Code]
#include "{helper}"
function InitializeSetup(): Boolean;
begin
  if OwnProcesses('{root / "shared-sdk"}', 'adb.exe', False) = 0 then Log('PROBE none in a folder without it');
  if OwnProcesses('{other.parent}', 'adb.exe', False) = 1 then Log('PROBE one in the shared folder');
  RemoveTempDownloads('{temp}');
  RemoveAppUserData('{data}');
  RemoveAppUserData('{full}');
  RemoveAppUserData('{legacy}');
  RemoveAppUserData('{root / "redirected-data"}');
  RemoveAppUserData('{own_folder}');
  Result := False;
end;
""", encoding="utf-8-sig")
        subprocess.run([INNO, "/Q", script], timeout=60, check=True)
        started = subprocess.run([root / "cleanup.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={root / 'cleanup.log'}"],
                                 timeout=90, creationflags=HIDDEN)
        assert started.returncode == 1, started.returncode  # InitializeSetup stopped before installation.
        assert not (root / "no-install").exists()
        log = (root / "cleanup.log").read_text(encoding="utf-8-sig", errors="replace")
        assert "PROBE none in a folder without it" in log and "PROBE one in the shared folder" in log, log[-3000:]
        left = sorted(str(p.relative_to(full)) for p in full.rglob("*")) if full.exists() else []
        assert not full.exists(), left
        assert not [p for p in gone if p.exists()], [p for p in gone if p.exists()]
        assert not (data / ".platform-tools.new-77/platform-tools.zip").exists()
        changed = [p for p, expected in user_files.items() if not p.is_file() or p.read_bytes() != expected]
        assert not changed, changed
        assert (data / "chosen-destination/settings.ini").read_bytes() == b"external file"
        assert (data / "cache/qtpipelinecache-linked/qqpc_opengl").exists() and (data / ".platform-tools.new-77/linked/settings.ini").exists()
        lost = [str(p.relative_to(profile)) for p, expected in personal.items() if not p.is_file() or p.read_bytes() != expected]
        assert not lost, f"personal files deleted or changed: {lost}"
        assert not own_settings.exists() and not (own_folder / "platform-tools/adb.exe").exists() and not (own_folder / "platform-tools/KASA-MIRROR-ACCEPTED.json").exists()
        own_full.wait(timeout=10)
        own_mixed.wait(timeout=10)
        assert shared.poll() is None and other.read_bytes() == running, "the adb outside the app's folder was touched"

        # ---- the uninstaller itself: installer.iss's own functions in a throw-away program with a redirected data folder
        iss = (ROOT / "packaging/installer.iss").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        own_functions = {n: re.search(r"^(?:procedure|function) " + n + r"\b.*?^end;", iss, re.S | re.M).group(0) for n in ("UserDataDir", "HasParam", "InitializeUninstall", "CurUninstallStepChanged")}
        app_dir, own_data, own_temp = root / "installed", root / "installed-data", root / "installed-temp"
        own_temp.mkdir()
        own_functions["UserDataDir"], n = re.subn(r"ExpandConstant\('[^']*'\)", lambda m: f"'{own_data}'", own_functions["UserDataDir"])
        assert n == 1
        step = own_functions["CurUninstallStepChanged"]
        assert step.count("GetEnv('TEMP')") == 1, "the temporary-folder cleanup changed: redirect it before running this test"
        own_functions["CurUninstallStepChanged"] = step.replace("GetEnv('TEMP')", f"'{own_temp}'")
        assert "GetEnv(" not in "".join(own_functions.values())
        declared = re.search(r"^var\n  AskLabel.*?(?=^function UserDataDir)", iss, re.S | re.M).group(0)
        messages = "\n".join(l for l in iss.split("\n") if re.match(r"english\.(Uninstall|AppRunning|CancelButton)", l))
        program = write(root, "payload/KASA Mirror.exe", running)
        fixture = root / "fixture.iss"
        fixture.write_text(f"""[Setup]
AppId={{{{{str(uuid.uuid4()).upper()}}}
AppName=KASA Mirror Cleanup Fixture
AppVersion=1
DefaultDirName={app_dir}
OutputDir={root}
OutputBaseFilename=fixture
PrivilegesRequired=lowest
CreateUninstallRegKey=no
DisableDirPage=yes
[Files]
Source: "{program}"; DestDir: "{{app}}"
[CustomMessages]
{messages.replace("english.", "")}
[Code]
#include "{helper}"
{declared}
{chr(10).join(own_functions.values())}
""", encoding="utf-8-sig")
        env = dict(os.environ, TEMP=str(own_temp), TMP=str(own_temp))      # Setup's and the uninstaller's own working copies go there too
        subprocess.run([INNO, "/Q", fixture], timeout=60, check=True)
        quiet = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
        subprocess.run([root / "fixture.exe", *quiet], timeout=60, check=True, creationflags=HIDDEN, env=env)
        uninstaller = app_dir / "unins000.exe"
        assert uninstaller.is_file() and (app_dir / "KASA Mirror.exe").is_file()
        kept = write(own_data, "my-picture.png", b"user picture")
        removed = [write(own_data, "settings.ini", b"[appearance]\ntheme=light\n"), write(own_temp, "kasa-adb-zz99/platform-tools.zip", b"z")]
        removed.append(recorded(own_data / "platform-tools", {"adb.exe": running, "KASA-MIRROR-ACCEPTED.json": ACCEPTANCE}))
        program_running = start(app_dir / "KASA Mirror.exe")
        procs.append(program_running)
        subprocess.run([uninstaller, *quiet, f"/LOG={root / 'refused.log'}"], timeout=90, env=env, creationflags=HIDDEN)
        time.sleep(3)
        assert uninstaller.is_file() and all(p.exists() for p in removed) and program_running.poll() is None, "something was removed while the program was running"
        assert "KASA Mirror is running: nothing was removed." in (root / "refused.log").read_text(encoding="utf-8-sig", errors="replace")
        program_running.kill()
        program_running.wait(timeout=10)
        # an agent program's windowless helper ("--agent-mcp") never blocks the removal: it is closed by the uninstaller itself (a copy of cmd stands in: it waits for input)
        (app_dir / "KASA Mirror.exe").write_bytes((Path(os.environ["SystemRoot"]) / "System32/cmd.exe").read_bytes())
        helpers = [subprocess.Popen([str(app_dir / "KASA Mirror.exe"), *words], cwd=str(root), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, creationflags=HIDDEN)
                   for words in (["--agent-mcp"], ["--agent", "commands"])]
        procs += helpers
        window = subprocess.Popen([str(app_dir / "KASA Mirror.exe"), "--agent-start"], cwd=str(root), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, creationflags=HIDDEN)
        procs.append(window)
        time.sleep(1)
        subprocess.run([uninstaller, *quiet, f"/LOG={root / 'refused2.log'}"], timeout=90, env=env, creationflags=HIDDEN)
        time.sleep(3)
        assert uninstaller.is_file() and window.poll() is None and all(h.poll() is None for h in helpers), "with the program open nothing may be removed or closed"
        window.kill()
        window.wait(timeout=10)
        adb_running = start(own_data / "platform-tools/adb.exe")
        procs.append(adb_running)
        subprocess.run([uninstaller, *quiet], timeout=90, env=env, creationflags=HIDDEN, check=True)
        for _ in range(300):
            if not uninstaller.exists() and not any(p.exists() for p in removed):
                break
            time.sleep(0.2)
        assert not app_dir.exists(), sorted(app_dir.rglob("*"))
        for helper_process in helpers:
            helper_process.wait(timeout=10)                  # closed by the uninstaller
        assert not any(p.exists() for p in removed) and not (own_data / "platform-tools").exists(), "a scripted removal without any switch left the app's data"
        assert kept.read_bytes() == b"user picture"
        adb_running.wait(timeout=10)
        assert shared.poll() is None
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=10)
        for link in root.rglob("*"):                       # junctions are removed as links before the folder is deleted
            if link.is_junction():
                os.rmdir(link)

print(f"ALL OK: every file of the app removed (settings, caches, temporary files, licence record, its own adb, closed first); user files, unverified files, junction targets and the adb "
      f"elsewhere preserved; {len(personal)} personal files unchanged; the uninstaller refuses while the program runs, closes windowless agent helpers itself and then cleans without any switch")
