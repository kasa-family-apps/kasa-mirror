# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""MANYETIK-EFEKT-01 sounds: three original sound characters, synthesised live in plain Python (no sample, no recording, no third-party sound and no numeric library: the program does
not ship numpy). Nothing here knows the windows: it is told the pull strength (0..1) every frame and when a join happens.

  Synth      a continuous hum whose pitch and loudness follow the pull, optional crackles, one-shot join sounds (streamed a few milliseconds at a time, so nothing is ever computed in
             one go), a soft limiter. It works at 24 kHz (everything it makes lies far below 12 kHz) and hands over 48 kHz stereo for the player.
  AudioOut   plays a Synth through Windows' wave-out (host/waveout.py, the same player the phone's sound uses: no sound library is shipped). The device is opened only while there is
             something to hear and closed after a moment of silence; a PC without a sound device simply stays silent.

Safety: no energy above a few kHz (everything is generated low-passed), the hum fades with the pull (no click at start or end), master volume goes through a tanh soft limiter."""
from __future__ import annotations

import math
import random
import time
from array import array

SR = 24000                        # the synthesis rate; the player takes 48 kHz stereo (each sample is written four times)
TAU = 2 * math.pi
NAMES = ("Magnetic Pulse", "Electric Arc", "Plasma Fusion")
sin, exp, tanh = math.sin, math.exp, math.tanh


def _burst(ms: float) -> list:
    """A short crackle: noise with a fast decay and a tiny attack, low-passed (nothing sharp or piercing)."""
    n = int(SR * ms / 1000)
    tau = ms / 1000 / 4
    x = [random.gauss(0, 1) * exp(-(i / SR) / tau) * (1 - exp(-(i / SR) / 0.0006)) for i in range(n)]
    k = [0.5 - 0.5 * math.cos(TAU * (j + 1) / 15) for j in range(14)]        # a 14-tap Hann window (the same cut-off the 28 taps gave at 48 kHz)
    total = sum(k)
    half = len(k) // 2
    y = []
    for i in range(n):
        acc = 0.0
        for j, w in enumerate(k):
            m = i + j - half
            if 0 <= m < n:
                acc += x[m] * w
        y.append(acc / total)
    peak = max((abs(v) for v in y), default=0.0) + 1e-9
    return [v / peak for v in y]


class _Voice:
    """One sound that is streamed: `read(n)` gives the next n samples (zeros when it has finished), `done` says there is nothing left."""
    done = False

    def read(self, n: int) -> list:
        raise NotImplementedError


class _Buf(_Voice):
    def __init__(self, buf: list, gain: float = 1.0, delay: int = 0):
        self.buf, self.gain, self.pos = buf, gain, -delay

    def read(self, n: int) -> list:
        out = [0.0] * n
        g, buf = self.gain, self.buf
        for i in range(n):
            p = self.pos + i
            if 0 <= p < len(buf):
                out[i] = buf[p] * g
        self.pos += n
        self.done = self.pos >= len(buf)
        return out


class _Thump(_Voice):
    """A round low thump: a sine that falls from f0 to f1, a soft attack and an exponential decay."""
    def __init__(self, f0: float, f1: float, dur: float, tau: float, gain: float):
        self.f0, self.f1, self.dur, self.tau, self.gain, self.i, self.ph = f0, f1, dur, tau, gain, 0, 0.0
        self.n = int(SR * dur)

    def read(self, n: int) -> list:
        out = []
        f0, f1, dur, tau, g = self.f0, self.f1, self.dur, self.tau, self.gain
        for k in range(n):
            i = self.i + k
            if i >= self.n:
                out.append(0.0)
                continue
            t = i / SR
            self.ph += TAU * (f1 + (f0 - f1) * exp(-t / (dur / 4))) / SR
            out.append(sin(self.ph) * (1 - exp(-t / 0.004)) * exp(-t / tau) * g)
        self.i += n
        self.done = self.i >= self.n
        return out


class _Chord(_Voice):
    """Magnetic Pulse: the soft low chord that rings after the thump."""
    def __init__(self, k: float, n: int, gain: float):
        self.k, self.n, self.gain, self.i = k, n, gain, 0

    def read(self, n: int) -> list:
        out, k, g = [], self.k, self.gain
        for j in range(n):
            i = self.i + j
            if i >= self.n:
                out.append(0.0)
                continue
            t = i / SR
            out.append((sin(TAU * 196 * k * t) * (1 - exp(-t / 0.01)) * exp(-t / 0.14) * 0.16 + sin(TAU * 294 * k * t) * exp(-t / 0.1) * 0.07) * g)
        self.i += n
        self.done = self.i >= self.n
        return out


class _Glide(_Voice):
    """Plasma Fusion: a bright rising glide that settles, with a faint high shimmer."""
    def __init__(self, k: float, n: int, gain: float):
        self.k, self.n, self.gain, self.i, self.ph = k, n, gain, 0, 0.0

    def read(self, n: int) -> list:
        out, k, g = [], self.k, self.gain
        for j in range(n):
            i = self.i + j
            if i >= self.n:
                out.append(0.0)
                continue
            t = i / SR
            self.ph += TAU * 260 * k * (880 / 260) ** min(1.0, t / 0.22) / SR
            env = (1 - exp(-t / 0.05)) * exp(-t / 0.2)
            ph = self.ph
            glide = (sin(ph) + 0.3 * sin(2 * ph) + 0.1 * sin(3 * ph)) * env * 0.38
            shimmer = sin(TAU * 1320 * k * t) * exp(-t / 0.12) * (1 - exp(-t / 0.03)) * 0.06
            out.append((glide + shimmer) * g)
        self.i += n
        self.done = self.i >= self.n
        return out


class Synth:
    CHUNK = 240                          # samples (10 ms)

    def __init__(self):
        self.profile = 0
        self.cur = 0.0                   # pull strength the audio has reached
        self.target = 0.0
        self.gain, self.muted = 0.5, False
        self.mg = 1.0                    # smoothed mute gain
        self.ph = [0.0, 0.0, 0.0]
        self.t = 0.0
        self.voices: list = []
        self._prev = 0
        self.bank = None                 # the crackles, made once when the Synth is made (the arm builds it a few seconds after start-up)
        self._crackles()

    # -- control -------------------------------------------------------------------
    def update(self, level: float) -> None:
        self.target = 0.0 if level < 0.012 else min(1.0, level)

    def set_profile(self, i: int) -> None:
        self.profile = i

    def _crackles(self) -> list:
        if self.bank is None:
            self.bank = [_burst(random.uniform(3, 14)) for _ in range(24)]
        return self.bank

    def trigger_join(self) -> None:
        """Start the join sound of the chosen character (a few small voices; every join differs a little, so repetition does not tire)."""
        k = random.uniform(0.96, 1.04)
        p = self.profile
        if p == 0:                       # Magnetic Pulse: a deep, round thump and a soft low chord
            self.voices += [_Thump(140 * k, 40 * k, 0.6, 0.11, 0.8 * 0.85), _Chord(k, int(SR * 0.7), 0.85)]
        elif p == 1:                     # Electric Arc: a short cluster of crackles, one soft zap and a small thump
            bank = self._crackles()
            for _ in range(random.randint(6, 9)):
                self.voices.append(_Buf(random.choice(bank), random.uniform(0.2, 0.6) * 0.9, int(random.uniform(0, 0.1) * SR)))
            self.voices.append(_Buf(_burst(26), 0.55 * 0.9, int(0.03 * SR)))
            self.voices.append(_Thump(115 * k, 52 * k, 0.3, 0.07, 0.5 * 0.9))
        else:                            # Plasma Fusion: a bright rising glide that settles, with a low body
            self.voices += [_Glide(k, int(SR * 0.7), 0.85), _Thump(120 * k, 55 * k, 0.4, 0.08, 0.55 * 0.85)]

    def busy(self) -> bool:
        """Anything to hear now or about to be heard: a hum, a one-shot still playing, or a pull that has not faded."""
        return self.cur > 1e-4 or self.target > 1e-4 or bool(self.voices)

    # -- rendering -----------------------------------------------------------------
    def render(self, n: int) -> list:
        """The next n samples (16-bit integers, mono, at SR)."""
        a, b = self.cur, self.target
        self.cur = b
        out = [0.0] * n
        if max(a, b) > 1e-4:
            self._hum(out, a, b, n)
        if self.profile == 1 and max(a, b) > 0.05:
            mean = (a + b) / 2
            rate = 3 + 34 * mean ** 1.2                       # crackles per second grow with the pull
            if random.random() < rate * n / SR:
                self.voices.append(_Buf(random.choice(self._crackles()), random.uniform(0.05, 0.4) * mean ** 0.7, random.randrange(max(1, n))))
        for v in self.voices:
            for i, s in enumerate(v.read(n)):
                out[i] += s
        self.voices = [v for v in self.voices if not v.done]
        goal = 0.0 if self.muted else 1.0
        m0, m1 = self.mg, goal
        self.mg = goal
        scale = (self.gain ** 1.5) * 2.0
        res = []
        for i in range(n):
            mg = m0 + (m1 - m0) * i / n
            res.append(int(tanh(out[i] * mg * scale) * 0.85 * 32767))
        return res

    def render_pcm(self, n: int) -> bytes:
        """The next n samples as 48 kHz stereo 16-bit for the player: twice the rate (the sample between two is their average) and both channels."""
        words = array("I")
        prev = self._prev
        for s in self.render(n):
            m = ((prev + s) >> 1) & 0xFFFF
            words.append(m * 0x10001)
            words.append((s & 0xFFFF) * 0x10001)
            prev = s
        self._prev = prev
        return words.tobytes()

    def _hum(self, out: list, a: float, b: float, n: int) -> None:
        p = self.profile
        ph = self.ph
        t = self.t
        self.t += n / SR
        for i in range(n):
            sc = a + (b - a) * i / n
            tt = t + i / SR
            if p == 0:
                ph[0] += TAU * (54 + 36 * sc) / SR
                x = ph[0]
                throb = 0.8 + 0.2 * sin(TAU * (1.2 + 2.5 * sc) * tt)
                out[i] += (sin(x) * 0.6 + sin(2 * x) * 0.35 + sin(3 * x) * 0.12) * throb * sc ** 1.3 * 0.3
            elif p == 1:
                ph[0] += TAU * (100.0 + 12 * b) / SR
                x = ph[0]
                out[i] += (sin(x) * 0.5 + sin(2 * x) * 0.3 + sin(3 * x) * 0.14 + sin(5 * x) * 0.05) * sc ** 1.4 * 0.2
            else:
                f = (170 + 260 * sc) * (1 + 0.014 * sin(TAU * 5.3 * tt))
                ph[1] += TAU * f / SR
                ph[2] += TAU * f * 1.0065 / SR
                shim = 0.75 + 0.25 * sin(TAU * (2.0 + 4 * sc) * tt)
                out[i] += (sin(ph[1]) * 0.5 + sin(ph[2]) * 0.5 + sin(2 * ph[1]) * 0.12) * shim * sc ** 1.2 * 0.22
        for j in range(3):
            ph[j] %= TAU


class AudioOut:
    """Feeds a Synth to the wave-out player a little ahead of the playhead (about 50 ms: a join is heard almost with the picture). `idle_close`: seconds of silence after which the
    device is given back."""
    AHEAD = 2400                    # player frames (50 ms) kept queued
    CHUNK = 480                     # player frames (10 ms) rendered at a time

    def __init__(self, synth: Synth, idle_close: float | None = None):
        from PySide6.QtCore import QTimer, Qt
        from ...host.waveout import WaveOutPlayer
        self.synth, self.idle_close = synth, idle_close
        self.player = WaveOutPlayer()
        self.open, self.error, self.fed, self.quiet, self.last_pump = False, "", 0, 0.0, time.perf_counter()
        self.timer = QTimer()
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(10)
        self.timer.timeout.connect(self.pump)
        if idle_close is None:
            self.wake()

    @property
    def ok(self) -> bool:
        return self.open or self.idle_close is not None

    def wake(self) -> None:
        """Something is to be heard: open the device and start feeding."""
        if not self.open:
            self.open = self.player.start()
            if not self.open:
                self.error = "no sound device"
                return
            self.fed, self.quiet, self.last_pump = 0, 0.0, time.perf_counter()
        if not self.timer.isActive():
            self.timer.start()

    def pump(self) -> None:
        if not self.open:
            self.timer.stop()
            return
        played = self.player.position_frames()
        t_now = time.perf_counter()
        while self.fed - played < self.AHEAD:
            self.player.feed(self.synth.render_pcm(self.CHUNK // 2))      # (240 samples at 24 kHz = 480 frames at 48 kHz)
            self.fed += self.CHUNK
        now = t_now
        if self.idle_close is not None:
            self.quiet = 0.0 if self.synth.busy() else self.quiet + (now - self.last_pump)
            if self.quiet >= self.idle_close:
                self.close()
        self.last_pump = now

    def close(self) -> None:
        self.timer.stop()
        if self.open:
            self.player.stop()
            self.open = False

    def shutdown(self) -> None:
        self.close()
