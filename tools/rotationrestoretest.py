# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Exercise rotation recovery with synthetic Android settings, over both ways to the phone: the real shell commands, and the phone helper (a stand-in with its rules)."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.arms import controls
from kasamirror.arms.controls import phone_rotation as rotation
from kasamirror.host import device_prefs
from kasamirror.ports import Device


if os.name == "nt":
    git_exec = Path(subprocess.check_output(["git", "--exec-path"], text=True).strip())
    shell = next(path for parent in git_exec.parents if (path := parent / "bin/bash.exe").is_file())
else:
    shell = shutil.which("sh")

SETTINGS = """
content() {
    [ ! -f refuse-read ] || return 1
    echo "Row: 0 _id=999, name=another_setting, value=7"
    n=1
    for key in accelerometer_rotation user_rotation; do
        read -r value revision < "$key"
        [ "$value" = null ] && continue
        echo "Row: $n _id=$revision, name=$key, value=$value"
        n=$((n + 1))
    done
}
settings() {
    verb=$3
    key=$5
    read -r current revision < "$key"
    if [ "$verb" = get ]; then
        echo "$current"
        return 0
    fi
    [ ! -f refuse-"$key" ] || return 1
    value="${6:-null}"
    if [ "$current" != "$value" ]; then
        printf '%s %s\\n' "$value" "$((revision + 1))" > "$key"
        if [ "$key" = user_rotation ] && [ -f resave ]; then
            read -r autovalue autorevision < accelerometer_rotation
            printf '%s %s\\n' "$autovalue" "$((autorevision + 1))" > accelerometer_rotation
        fi
    fi
}
"""


class Phone:
    rotation = 0

    def __init__(self, root, serial, auto, angle):
        self.serial = serial
        self.root = root / serial
        self.root.mkdir()
        self.set(auto, angle)
        self.online = True

    def set(self, auto, angle):
        for key, value in zip(rotation.KEYS, (auto, angle)):
            path = self.root / key
            old, revision = path.read_text(encoding="ascii").split() if path.exists() else ("", "0")
            if old != value:
                path.write_text(f"{value} {int(revision) + 1}\n", encoding="ascii", newline="\n")

    def state(self):
        return tuple((self.root / key).read_text(encoding="ascii").split()[0] for key in rotation.KEYS)

    def shell_result(self, command, timeout):
        if not self.online:
            return ""
        result = subprocess.run([shell, "-c", SETTINGS + command[0]], cwd=self.root, timeout=timeout, capture_output=True, text=True)
        return result.stdout.strip()

    def pending(self):
        return device_prefs.get(self.serial, rotation.PENDING)

    def rotation_rows(self):
        return None                                   # no helper: the shell command is the way

    def rotation_put(self, index, value, expected):
        return None


class HelperPhone(Phone):
    """The same phone reached through the helper (server rotation.RotationArm): rows with revision numbers, a write only if the row is still the one named."""
    def row(self, key):
        value, revision = (self.root / key).read_text(encoding="ascii").split()
        if value == "null":
            return "null", ""
        return (value, revision) if value in ("0", "1", "2", "3") else ("?", "")

    def rotation_rows(self):
        if not self.online or (self.root / "refuse-read").exists():
            return None
        return tuple(self.row(key) for key in rotation.KEYS)

    def rotation_put(self, index, value, expected):
        if not self.online:
            return None
        key = rotation.KEYS[index]
        if (self.root / f"refuse-{key}").exists() or self.row(key)[1] != expected[1]:
            return False, tuple(self.row(k) for k in rotation.KEYS)
        assert value in ("0", "1", "2", "3") and (index == 1 or value in ("0", "1")), (index, value)
        self.writes = getattr(self, "writes", 0) + 1
        values = list(self.state())
        if values[index] != value:
            values[index] = value
            self.set(*values)
            if index == 1 and (self.root / "resave").exists():
                autovalue, autorevision = (self.root / rotation.KEYS[0]).read_text(encoding="ascii").split()
                (self.root / rotation.KEYS[0]).write_text(f"{autovalue} {int(autorevision) + 1}\n", encoding="ascii", newline="\n")
        return True, tuple(self.row(k) for k in rotation.KEYS)


Plain = Phone
for kind in (Plain, HelperPhone):
    with tempfile.TemporaryDirectory(prefix="kasa-rotation-") as folder:
        root = Path(folder)
        os.environ["LOCALAPPDATA"] = folder
        Phone = kind
        for serial, original in (("manual", ("0", "3")), ("automatic", ("1", "2")), ("absent", ("null", "null"))):
            phone = Phone(root, serial, *original)
            feature = rotation.PhoneRotation(phone)
            feature._turn_to(1)
            assert phone.state() == ("0", "1"), phone.state()
            feature.close()
            assert phone.state() == original and not phone.pending()

        phone = Phone(root, "external", "1", "3")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        phone.set("1", "2")
        feature.close()
        assert phone.state() == ("1", "2") and not phone.pending()

        phone = Phone(root, "same-value", "1", "3")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        phone.set("1", "1")
        phone.set("0", "1")  # Same numeric auto value, different Android row revision.
        feature.close()
        assert phone.state() == ("0", "3") and not phone.pending()

        phone = Phone(root, "reconnect", "1", "3")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        phone.online = False
        feature.close()
        assert phone.state() == ("0", "1") and phone.pending()
        phone.online = True
        connected = rotation.PhoneRotation(phone)
        deadline = time.monotonic() + 5
        while phone.pending() and time.monotonic() < deadline:
            time.sleep(.03)
        assert phone.state() == ("1", "3") and not phone.pending()
        connected.close()

        phone = Phone(root, "scan-recovery", "1", "3")
        arm = controls.ControlsArm()
        connected_device = Device(phone.serial, "device")
        arm.set_devices([connected_device])
        feature = arm.attach(phone)
        feature.rotation._turn_to(1)
        phone.online = False
        arm.set_devices([])
        feature.close()
        assert phone.pending()
        phone.online = True
        with patch.object(controls, "ConnectedRotationLink", return_value=phone) as link:
            arm.set_devices([connected_device])
            deadline = time.monotonic() + 5
            while phone.pending() and time.monotonic() < deadline:
                time.sleep(.03)
            link.assert_called_once_with(phone.serial)
        assert phone.state() == ("1", "3") and not phone.pending()

        phone = Phone(root, "offline-change", "1", "3")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        phone.online = False
        feature.close()
        phone.set("1", "2")
        phone.set("0", "1")
        phone.online = True
        rotation.PhoneRotation(phone).close()
        assert phone.state() == ("0", "1") and not phone.pending()

        phone = Phone(root, "half-write", "1", "3")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        blocked = phone.root / "refuse-user_rotation"
        blocked.touch()
        feature._turn_to(2)
        feature.close()
        assert phone.state() == ("0", "1") and phone.pending()
        blocked.unlink()
        rotation.PhoneRotation(phone).close()
        assert phone.state() == ("1", "3") and not phone.pending()

        # Android 16 / One UI (real S22 Ultra, 27.11): writing the angle makes the system re-save the auto-rotate row (same value, new id).
        # That is not the user's doing: the automatic rotation must still be given back, also after more than one turn.
        for name, steps in (("resave-close", 1), ("resave-two-turns", 2)):
            phone = Phone(root, name, "1", "3" if steps == 1 else "0")
            (phone.root / "resave").touch()
            feature = rotation.PhoneRotation(phone)
            feature._turn_to(1)
            if steps == 2:
                feature._turn_to(0)
                feature._turn_to(2)
            feature.close()
            assert phone.state() == ("1", "3" if steps == 1 else "0") and not phone.pending(), (name, phone.state())

        phone = Phone(root, "resave-then-user", "1", "3")
        (phone.root / "resave").touch()
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        phone.set("1", "1")
        phone.set("0", "1")  # The user's own same-value change after the system's re-save stays the user's.
        feature.close()
        assert phone.state() == ("0", "3") and not phone.pending(), phone.state()

        phone = Phone(root, "resave-user-first", "1", "3")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        phone.set("1", "1")
        phone.set("0", "1")  # The user acted before our restore; the system's re-save during the restore must not hide that.
        (phone.root / "resave").touch()
        feature.close()
        assert phone.state() == ("0", "3") and not phone.pending(), phone.state()

        # One phone command per turn: a reading that fails, or a value the program does not know, writes nothing at all.
        phone = Phone(root, "unreadable", "1", "3")
        feature = rotation.PhoneRotation(phone)
        (phone.root / "refuse-read").touch()
        feature._turn_to(1)
        assert phone.state() == ("1", "3") and not phone.pending(), phone.state()
        phone = Phone(root, "unknown-value", "1", "7")
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        assert phone.state() == ("1", "7") and not phone.pending(), phone.state()

        # Automatic rotation that cannot be switched off: the angle is not touched.
        phone = Phone(root, "auto-refused", "1", "3")
        (phone.root / "refuse-accelerometer_rotation").touch()
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        assert phone.state() == ("1", "3") and not phone.pending(), phone.state()

        # A turn and giving back are one command each over the shell, and none at all while the helper answers.
        phone = Phone(root, "one-command", "1", "3")
        sent = []
        real = phone.shell_result
        phone.shell_result = lambda command, timeout: (sent.append(command), real(command, timeout))[1]
        feature = rotation.PhoneRotation(phone)
        feature._turn_to(1)
        feature.close()
        assert len(sent) == (2 if kind is Plain else 0) and phone.state() == ("1", "3") and not phone.pending(), (len(sent), phone.state())

        phone = Phone(root, "legacy", "0", "1")
        device_prefs.put(phone.serial, rotation.PENDING, "1")
        rotation.PhoneRotation(phone).close()
        assert phone.state() == ("0", "1") and phone.pending() == "1"

# ---- the helper path on its own: what it cannot do, the shell command does; a dead answer never loses ownership
with tempfile.TemporaryDirectory(prefix="kasa-rotation-b-") as folder:
    root = Path(folder)
    os.environ["LOCALAPPDATA"] = folder
    phone = HelperPhone(root, "silent-write", "1", "3")
    feature = rotation.PhoneRotation(phone)
    feature._turn_to(1)
    real_put = phone.rotation_put
    phone.rotation_put = lambda *a: None                          # the answer to every write is lost
    feature.close()
    assert phone.state() == ("1", "3") and not phone.pending(), ("shell finishes", phone.state(), phone.pending())

    phone = HelperPhone(root, "helper-cannot-write", "1", "3")
    phone.rotation_put = lambda *a: (False, phone.rotation_rows())      # a phone on which the helper may not write
    feature = rotation.PhoneRotation(phone)
    feature._turn_to(1)
    assert phone.state() == ("0", "1") and phone.pending(), ("shell turns", phone.state())
    feature.close()
    assert phone.state() == ("1", "3") and not phone.pending()

    phone = HelperPhone(root, "resave-then-lost", "1", "3")
    (phone.root / "resave").touch()
    feature = rotation.PhoneRotation(phone)
    feature._turn_to(1)
    real_put = phone.rotation_put
    phone.rotation_put = lambda index, value, expected: real_put(index, value, expected) if index == 1 else None     # the angle comes back, then the helper falls silent
    feature.close()
    assert phone.state() == ("1", "3") and not phone.pending(), ("the re-saved auto row stays ours", phone.state(), phone.pending())

    phone = HelperPhone(root, "changed-between", "1", "3")
    real_put = phone.rotation_put
    changed = []

    def meddle(index, value, expected):
        if not changed:
            changed.append(1)
            phone.set("1", "2")                                    # someone turns the phone between the reading and the write
        return real_put(index, value, expected)

    phone.rotation_put = meddle
    feature = rotation.PhoneRotation(phone)
    feature._turn_to(1)
    assert changed and phone.state()[0] == "0", phone.state()      # the shell command read anew and turned from what it found
    feature.close()
    assert phone.state() == ("1", "2") and not phone.pending(), ("what the user set meanwhile is what comes back", phone.state())

print("ALL OK: shell and helper way: one command per action, unreadable or unknown values write nothing, system re-save of the auto row, close, same-value user changes, loss and scan recovery, rejected writes, absent settings and legacy safety")
