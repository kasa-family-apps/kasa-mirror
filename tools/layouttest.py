# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The size arithmetic of the window (window_layout.py), without a phone and without a window: python tools/layouttest.py
Many phones x many monitors x several Windows display scales, including a made-up monitor size, a foldable, a tablet and a sideways picture.
The rules that must hold in every one of them:
  - the picture is the phone's own shape, in whole pixels (never stretched)
  - Ekrana sığdır keeps the margin on every side of the free screen area
  - 100 % is the phone's real size on that monitor and the shares are different sizes; a size that does not fit is never returned as if it did
  - a monitor or a phone that reports nonsense gets an honest comfortable size, not an invented real one"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QRect, QSize  # noqa: E402

from kasamirror.arms.workspace import window_layout as wl  # noqa: E402

fails = []


def shaped(size, rw, rh) -> bool:
    """The size has the phone's shape to the pixel: its shorter side is the longer side's share, rounded to a whole pixel (half a pixel off at most)."""
    if size.width() >= size.height():
        longer, shorter, ratio = size.width(), size.height(), min(rw, rh) / max(rw, rh)
    else:
        longer, shorter, ratio = size.height(), size.width(), min(rw, rh) / max(rw, rh)
    return abs(shorter - longer * ratio) <= 0.5001


def check(name, ok, detail=""):
    if not ok:
        fails.append(name)
        print("FAIL  " + name + (f"  {detail}" if detail else ""))


class Screen:
    """What the layout asks a QScreen for: logical size, physical size in mm, device pixel ratio."""

    def __init__(self, px_w, px_h, mm_w, mm_h, dpr):
        self._p = (px_w, px_h, mm_w, mm_h, dpr)

    def size(self):
        return QSize(round(self._p[0] / self._p[4]), round(self._p[1] / self._p[4]))

    def physicalSize(self):
        return QSize(self._p[2], self._p[3]) if self._p[2] and self._p[3] else QSize(0, 0)

    def devicePixelRatio(self):
        return self._p[4]


# (name, pixels, mm, ) monitors: 1080p 24", 1440p 27", 4K 27", laptop 1366x768 14", laptop 1920x1080 14", a made-up report, an ultrawide
MONITORS = [("1080p 24in", 1920, 1080, 531, 299), ("1440p 27in", 2560, 1440, 597, 336), ("4K 27in", 3840, 2160, 597, 336),
            ("laptop 768p", 1366, 768, 309, 174), ("laptop 1080p 14in", 1920, 1080, 310, 174), ("no size reported", 1920, 1080, 0, 0),
            ("absurd size", 1920, 1080, 20, 12), ("ultrawide", 3440, 1440, 800, 335)]
SCALES = [1.0, 1.25, 1.5, 2.0]
# phones: panel pixels w x h and real dpi (x, y) as Android reports them
PHONES = [("S22 Ultra", 1440, 3088, 501.0, 499.6), ("Redmi Note 8", 1080, 2340, 409.4, 409.4), ("tablet 11in", 1600, 2560, 275.0, 275.0),
          ("foldable inner", 1812, 2176, 373.0, 373.0), ("small old phone", 720, 1280, 294.0, 294.0), ("bad dpi", 1080, 2340, 12.0, 12.0)]
CHROME = QSize(4, 172)               # a window around the picture (menu, tabs, toolbar, status, borders)

cases = 0
for mname, mw, mh, mmw, mmh in MONITORS:
    for scale in SCALES:
        screen = Screen(mw, mh, mmw, mmh, scale)
        lw, lh = round(mw / scale), round(mh / scale)
        if lw < 1000 or lh < 600:
            continue                                                  # Windows does not offer a scale that leaves so little room
        free = QRect(0, 0, lw, lh - round(40 / scale * 1.0))        # a taskbar at the bottom
        for pname, pw, ph, xd, yd in PHONES:
            panels = ((pw, ph, xd, yd),)
            for sideways in (False, True):
                rw, rh = (ph, pw) if sideways else (pw, ph)
                tag = f"{pname}{' sideways' if sideways else ''} on {mname} @{int(scale * 100)}%"
                cases += 1
                fit = wl.fit_limit(free, CHROME, rw, rh)
                check(f"{tag}: fit has the phone's shape", shaped(fit, rw, rh), str(fit))
                check(f"{tag}: fit leaves the margin on every side (picture+chrome <= free - 2*margin)",
                      fit.width() + CHROME.width() <= free.width() - 2 * wl.MARGIN + 2 and fit.height() + CHROME.height() <= free.height() - 2 * wl.MARGIN + 2, f"{fit} in {free}")
                ref, basis = wl.reference_size(screen, free, CHROME, rw, rh, panels)
                check(f"{tag}: the reference has the phone's shape", shaped(ref, rw, rh), str(ref))
                real_basis = wl.real_size(screen, rw, rh, panels)
                real = real_basis[0] if real_basis else None
                if pname == "bad dpi" or mname in ("no size reported", "absurd size"):
                    check(f"{tag}: nonsense reports give no 'real' size", real is None and basis == "comfortable", f"{real} {basis}")
                else:
                    check(f"{tag}: a believable phone and monitor give a real size", real is not None and basis == "real", f"{real} {basis}")
                    if real is not None:
                        dpi = wl.monitor_dpi(screen)
                        long_in = max(pw / xd, ph / yd)
                        check(f"{tag}: real size = phone inches x monitor dpi (within 1.5 %)", abs(max(real.width(), real.height()) - long_in * dpi / scale) / max(real.width(), real.height()) < 0.015,
                              f"{real} vs {long_in * dpi / scale:.0f}")
                first, _basis = wl.picture_size(screen, free, CHROME, rw, rh, panels)
                if real is not None:
                    want = min(max(real.width(), real.height()), max(fit.width(), fit.height()))
                    check(f"{tag}: the first size is 100 % (the real size), or the largest that fits when the real size does not fit",
                          abs(max(first.width(), first.height()) - want) <= 1, f"{first} want long side {want}")
                # the user's own diagonals take the place of what is reported
                if pname != "bad dpi":
                    me = wl.real_size(screen, rw, rh, panels, monitor_diag=24.0)
                    check(f"{tag}: a typed monitor diagonal gives a real size with basis user", me is not None and me[1] == "user", str(me))
                    pe = wl.real_size(screen, rw, rh, (), monitor_diag=24.0, phone_diag=6.5)
                    check(f"{tag}: typed diagonals work without any report", pe is not None and pe[1] == "user", str(pe))
                    if pe is not None:
                        d = wl.monitor_dpi(screen, 24.0) / screen.devicePixelRatio()
                        check(f"{tag}: typed phone diagonal 6.5 in on a typed 24 in monitor = 6.5 in x its dpi", abs((pe[0].width() ** 2 + pe[0].height() ** 2) ** 0.5 - 6.5 * d) / (6.5 * d) < 0.01,
                              f"{pe[0]} vs {6.5 * d:.0f}")
                check(f"{tag}: first size has the phone's shape and fits", shaped(first, rw, rh)
                      and first.width() + CHROME.width() <= free.width() and first.height() + CHROME.height() <= free.height(), str(first))
                for share in (1.0, 0.75, 0.5, 0.25):
                    s = wl.exact_size(max(ref.width(), ref.height()) * share, rw, rh)
                    check(f"{tag}: {int(share * 100)}% has the phone's shape", shaped(s, rw, rh), str(s))

# exact_size: whole pixels, the long side as asked
for lw_, rw_, rh_ in ((632, 1440, 3088), (860, 1080, 2340), (900, 3088, 1440), (333, 1812, 2176)):
    s = wl.exact_size(lw_, rw_, rh_)
    check(f"exact_size {lw_} for {rw_}x{rh_}", max(s.width(), s.height()) == lw_ and shaped(s, rw_, rh_), str(s))
# a frame is brought inside; a bigger one keeps the top-left of the free area
free = QRect(0, 0, 1920, 1032)
check("clamp_into pulls a frame back from the bottom", wl.clamp_into(QRect(500, 900, 400, 400), free).y() == 1032 - 400)
check("clamp_into keeps the top-left for a frame bigger than the area", wl.clamp_into(QRect(500, 900, 3000, 3000), free).x() == 0)

print(f"{cases} phone x monitor x scale cases")
print("ALL OK" if not fails else f"FAILED {len(fails)}: {fails[:8]}")
sys.exit(1 if fails else 0)
