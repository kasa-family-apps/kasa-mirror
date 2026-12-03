# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The logo behind the device cards, drawn into the page surface the way Windows 95/98 drew sunken things: the master logo and the
name "KASA Mirror" under it, as strokes and letters together, with a hard 1-bit bevel made from that mask only (dark inside the top and
left edges, white just outside the bottom and right edges). Nothing is redrawn, nothing glows.

The two finished pictures (dark and light page) are shipped as lossless PNG files in assets (engraved-dark.png, engraved-light.png) instead of
being computed at start-up, so the program needs no numpy for them and starts faster. They were made by tools/make_engraved.py from the
master logo; tools/engravetest.py checks that they are exactly what the original computation (tools/engrave_reference.py) produces."""
from __future__ import annotations

from ...host.engraving import engraved  # noqa: F401  (the pictures and their loading live in the host: the Settings arm uses them too)
