# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Audio arm: plays the phone's sound on the PC. Its control centre is AudioArm; the files are its suckers:

  (the wave-out player itself is host/waveout.py: Windows' wave-out interface, no extra library; the magnetic-window sounds use it too)

The switch is per phone, ON by default (a choice the user made before is kept, on or off), and remembered. Only the phone whose tab is in front is heard, so the sound of two
phones never mixes by accident. The microphone is never used: the phone sends what it is playing, nothing else. If the phone cannot send sound
the picture and the controls go on; a short note says so."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ...host import device_prefs
from ...ports import Action, PhoneLinkPort, tr
from ...host.waveout import WaveOutPlayer

PREF = "audio"
STATE_UNAVAILABLE = 2
REASONS = {1: "audio.err_capture", 2: "audio.err_read", 3: "audio.err_aac"}


def wanted(serial: str) -> bool:
    """Whether this phone's sound is played on this computer (on unless the user switched it off for it)."""
    return device_prefs.get(serial, PREF, "on") == "on"


def remember(serial: str, on: bool) -> None:
    device_prefs.put(serial, PREF, "on" if on else "off")


class AudioFeature(QObject):
    """The sound of one phone."""
    message = Signal(str, int)              # text for the status line and how long to show it (ms)

    def __init__(self, link: PhoneLinkPort, active, player: WaveOutPlayer | None = None, on_changed=None):
        super().__init__()
        self._on_changed = on_changed
        self._link = link
        self._active = active                # a function: is this phone's tab the one in front?
        self._player = player or WaveOutPlayer()
        self._enabled = wanted(link.serial)      # no saved choice: on; a saved on/off is what the user chose
        self._device_ok = True
        self.heard_frames = 0                # for tests: sound frames handed to the player
        link.subscribe("audio_pcm", self._on_pcm)
        link.audio_state.connect(self._on_state)
        link.stopped.connect(lambda _r: self._player.stop())
        self._apply()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, on: bool) -> None:
        self._enabled = bool(on)
        remember(self._link.serial, bool(on))
        self._apply()
        if self._on_changed is not None:
            self._on_changed(self._link.serial)

    def _apply(self) -> None:
        self._link.request_audio("player", self._enabled)
        if self._enabled:
            self._device_ok = self._player.start()
            if not self._device_ok:
                self.message.emit(tr("audio.no_device"), 5000)
        else:
            self._player.stop()

    def _on_pcm(self, payload) -> None:                       # reading thread
        if self._enabled and self._device_ok and self._active():
            self.heard_frames += len(payload[1]) // 4
            self._player.feed(payload[1])

    def _on_state(self, state: int, reason: int) -> None:     # GUI thread
        if state == STATE_UNAVAILABLE and self._enabled:
            self.message.emit(tr(REASONS.get(reason, "audio.err_capture")), 6000)
        elif state == 1 and reason == 3:
            self.message.emit(tr("audio.err_aac"), 6000)

    def actions(self) -> list[Action]:
        return [Action("audio.toggle", "audio.tip", where="both", order=23, checkable=True, checked=self._enabled,
                       on_toggle=self.set_enabled, icon="volume-2", icon_off="volume-off", plain=True, balloon="tip.audio_off",
                       balloon_off="tip.audio_on", group="settings", separator_before=True)]

    def close(self) -> None:
        self._link.request_audio("player", False)
        self._player.stop()


class AudioArm(QObject):
    changed = Signal(str)                   # a phone's sound switch changed (its serial): the Settings window follows

    def attach(self, link: PhoneLinkPort, active) -> AudioFeature:
        """The sound of one phone. `active` tells whether that phone's tab is the one in front (only that one is heard)."""
        return AudioFeature(link, active, on_changed=self.changed.emit)

    wanted = staticmethod(wanted)
    remember = staticmethod(remember)

    @staticmethod
    def forget_all() -> None:
        """Every phone is back to the default: the sound is on."""
        device_prefs.forget_all(PREF)


__all__ = ["AudioArm", "AudioFeature"]
