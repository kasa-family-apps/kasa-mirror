# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Which releases the Release Notes page of About lists, newest first (SURUM-NOTLARI-01). The words are NOT here: every title and text is a key of the 15 language catalogues,

    notes.v<version with _>.<item>.title     notes.v<version with _>.<item>.body

so the page and the language arm stay the only places that know words. A release carries the date it was really published ("YYYY-MM-DD"), or "" while it is not published:
a release without a date is shown without one (a date is never guessed). Style and evidence rules: KASA_MIRROR_SURUM_NOTLARI_YAZIM_STANDARDI.md. Older releases stay as they were
published (a release is only added at the top, never rewritten for style)."""
from __future__ import annotations

RELEASES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("1.3.0", "", ("control_center", "own_windows", "magnetic", "frameless", "dark_screen", "apk", "group_capture", "keep_on", "quality_shots", "devices")),
    ("1.2.0", "2026-12-08", ("agents", "clipboard", "captures", "menus", "quality", "window_fit", "icon", "standalone_removal")),
    ("1.1.0", "2026-12-03", ("magnetic", "files", "ratio_menu", "text_size", "about", "updates")),
    ("1.0.0", "2026-12-02", ("mirror", "wireless", "phones", "picture", "control", "sound", "capture", "transfer", "looks", "free")),
)


def key(version: str, item: str, part: str) -> str:
    return f"notes.v{version.replace('.', '_')}.{item}.{part}"
