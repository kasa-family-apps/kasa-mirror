# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The symbols of KASA Engraved Icon Set (KEIS): ONE drawing of each, on a 24 x 24 box, sharp corners and square line ends. Every icon of the program is one of these (a key, a bare
glyph in a menu or a button, an information mark): the symbol is the single source of the geometry; surface.py engraves it into a key, glyph.py draws it bare. The names that older
code used for icons (flat icon file names) are mapped here in ALIASES, so nothing needs to know two names for one picture. The symbols are KASA Mirror's own line drawings
(GPL-3.0-or-later); the red mark belongs to the two that say "record".

KEIS - KASA Engraved Icon Set, owned by KASA Family Apps. Copyright (C) 2026 KASA Family Apps. These drawings are part of the GPL-3.0-or-later source of KASA Mirror; no further restriction
applies to them. Unpublished parts of the shared KEIS library are not part of this source. Ownership check 29.11.2026: every drawing was made in this repository (git history); 17 pictograms whose
drawing was close to well-known stock icons were redrawn with their own construction (same permanent ids); later that day seven more (the four speaker symbols, wifi,
expand and shrink) were redrawn the same way."""
from __future__ import annotations

SYMBOLS: dict[str, str] = {
    "camera": "M2.5 8.5H21.5V20.5H2.5Z M6.5 8.5V5.5H11V8.5 M16.5 14.5A4.5 4.5 0 1 1 7.5 14.5A4.5 4.5 0 1 1 16.5 14.5Z",
    "scissors": "M8.5 17.5A3 3 0 1 1 2.5 17.5A3 3 0 1 1 8.5 17.5Z M21.5 17.5A3 3 0 1 1 15.5 17.5A3 3 0 1 1 21.5 17.5Z M7.6 15L17 3 M16.4 15L7 3",
    "power": "M12 2.5V12 M8.75 5.15L4.15 9.75V16.25L8.75 20.85H15.25L19.85 16.25V9.75L15.25 5.15",
    "rot_l": "M12 4.5A7.5 7.5 0 1 0 19.5 12 M22.3 11.5H16.7L19.5 7.4Z",
    "rot_r": "M12 4.5A7.5 7.5 0 1 1 4.5 12 M1.7 11.5H7.3L4.5 7.4Z",
    "vol_minus": "M2.5 9H6.5V15H2.5Z M4.5 10V14 M10 8.5L14 4.5V19.5L10 15.5Z M17 12H22",
    "vol_plus": "M2.5 9H6.5V15H2.5Z M4.5 10V14 M10 8.5L14 4.5V19.5L10 15.5Z M17 12H22 M19.5 9.5V14.5",
    "vol_on": "M2.5 9H6.5V15H2.5Z M4.5 10V14 M10 8.5L14 4.5V19.5L10 15.5Z M16.5 10L18.5 12L16.5 14 M20 7L22.5 12L20 17",
    "vol_off": "M2.5 9H6.5V15H2.5Z M4.5 10V14 M10 8.5L14 4.5V19.5L10 15.5Z M17 16L22 8",
    "record": "M21.5 12A9.5 9.5 0 1 1 2.5 12A9.5 9.5 0 1 1 21.5 12Z",              # the ring; the dot is added by the surface
    "stop": "M3 3H21V21H3Z",                                                     # the frame; the square is added by the surface
    "open_all": "M3 9H21V20H3Z M3 9V4H10V9 M14 4H20V9 M10 12L15 14.5L10 17Z",
    "open_windows": "M3 3H14V8 M3 3V15H9 M9 9H21V21H9Z M9 12.5H21",
    "grid": "M3 3H10.5V10.5H3Z M13.5 3H21V10.5H13.5Z M3 13.5H10.5V21H3Z M13.5 13.5H21V21H13.5Z",
    "expand": "M3 3H9L3 9Z M21 3V9L15 3Z M3 21V15L9 21Z M21 21H15L21 15Z",
    "shrink": "M9.5 9.5H3.5L9.5 3.5Z M14.5 9.5V3.5L20.5 9.5Z M9.5 14.5V20.5L3.5 14.5Z M14.5 14.5H20.5L14.5 20.5Z",
    "close": "M4 4L20 20 M20 4L4 20",
    "usb": "M12 3V17 M9 6L12 3L15 6 M15 20A3 3 0 1 1 9 20A3 3 0 1 1 15 20Z M12 13L6.5 10.5V8 M4.5 4.5H8.5V8H4.5Z M12 10L17.5 8V6.5 M19.5 4.5A2 2 0 1 1 15.5 4.5A2 2 0 1 1 19.5 4.5Z",
    "refresh": "M5.5 8.5A6.5 6.5 0 0 1 18.5 8.5 M15.7 8.8H21.3L18.5 12.5Z M18.5 15.5A6.5 6.5 0 0 1 5.5 15.5 M2.7 15.2H8.3L5.5 11.5Z",
    "wifi": "M2 10L6.5 6H17.5L22 10 M6 14.5L9 12H15L18 14.5 M11 17.5H13V19.5H11Z",
    "phone": "M6.5 2.5H17.5V21.5H6.5Z M10 5.5H14 M10.5 18.5H13.5",
    "screen_off": "M6.5 2.5H17.5V21.5H6.5Z M10.5 18.5H13.5 M3.5 3.5L20.5 20.5",        # a phone crossed out: its physical screen dark while the picture goes on (FIZIKSEL-EKRAN-01)
    "tablet": "M2.5 5.5H21.5V18.5H2.5Z M18.5 9V15",
    "monitor": "M2.5 4H21.5V16H2.5Z M2.5 12.5H21.5 M8 20.5H16 M12 16V20.5",
    "tv": "M2.5 8.5H21.5V21H2.5Z M7 2.5L12 8.5L17 2.5",
    "chevron_down": "M5 8.5L12 15.5L19 8.5",
    "chevron_up": "M5 15.5L12 8.5L19 15.5",
    "chevron_left": "M15.5 5L8.5 12L15.5 19",
    "chevron_right": "M8.5 5L15.5 12L8.5 19",
    "arrow_up": "M12 20.5V10 M6.5 10.5L12 3.5L17.5 10.5Z",
    "arrow_right": "M3.5 12H14 M13.5 6.5L20.5 12L13.5 17.5Z",
    "arrow_left": "M20.5 12H10 M10.5 6.5L3.5 12L10.5 17.5Z",
    "check": "M4 12.5L9.5 18L20 6.5",
    "plus": "M12 4V20 M4 12H20",
    "bolt": "M13.5 2.5L5 13.5H11.5L10.5 21.5L19 10.5H12.5Z",      # a lightning bolt (KASA Control Center: the magnetic window effects)
    "folder_shot": "M2.5 7H21.5V20H2.5Z M2.5 7V4H9L11 7 M14.6 13.5A2.6 2.6 0 1 1 9.4 13.5A2.6 2.6 0 1 1 14.6 13.5Z",
    "folder_video": "M2.5 7H21.5V20H2.5Z M2.5 7V4H9L11 7 M10 10.5L15.5 13.5L10 16.5Z",
    "folder": "M2.5 7H21.5V20H2.5Z M2.5 7V4H9L11 7",
    "sliders": "M3 6H21 M3 12H21 M3 18H21 M8 3V9 M16 9V15 M10 15V21",
    "contrast": "M21.5 12A9.5 9.5 0 1 1 2.5 12A9.5 9.5 0 1 1 21.5 12Z M12 2.5A9.5 9.5 0 0 0 12 21.5Z",
    "info": "M21.5 12A9.5 9.5 0 1 1 2.5 12A9.5 9.5 0 1 1 21.5 12Z M12 11V17 M12 7.5H12.01",
    "mail": "M2.5 5.5H21.5V18.5H2.5Z M2.5 5.5L12 13.5L21.5 5.5",                    # an envelope (the Support line of About)
    "shield_check": "M12 2.5L20 5.5V13L12 21.5L4 13V5.5Z M8.5 12L11 14.5L15.5 9.5",     # the privacy policy
    "document": "M5.5 2.5H14.5L19.5 7.5V21.5H5.5Z M14.5 2.5V7.5H19.5 M9 12.5H16 M9 16.5H16",   # a page: the licence notices
    "plug": "M8.5 2.5V8 M15.5 2.5V8 M5 8H19V12.5L15.5 16H8.5L5 12.5Z M12 16V18.5H17.5V21.5",   # a plug with its own bent cable: agent integration
    "release_notes": "M4.5 2.5H19.5V21.5H4.5Z M7.5 7H9 M11.5 7H16.5 M7.5 12H9 M11.5 12H16.5 M7.5 17H9 M11.5 17H16.5",   # a page of list lines: the release notes of About
}
# solid marks (filled shapes on their own grid): (grid size, path). The GitHub mark (the Octicons "mark-github" drawing, MIT licence, GitHub Inc.) is the mark of the source repository on the About page.
FILLED: dict[str, tuple[int, str]] = {
    "github": (16, "M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"),
}
# the names older code used for icons (the flat icon file names, the transfer and settings drawing names) -> the KEIS symbol
ALIASES = {
    "camera": "camera", "scissors": "scissors", "power": "power", "rotate-ccw": "rot_l", "rotate-cw": "rot_r", "volume-minus": "vol_minus", "volume-plus": "vol_plus",
    "volume-2": "vol_on", "volume-off": "vol_off", "circle-dot": "record", "square": "stop", "layout-grid": "grid", "maximize-2": "expand", "minimize-2": "shrink", "x": "close", "refresh-cw": "refresh", "usb": "usb",
    "chevron-down": "chevron_down", "chevron-up": "chevron_up", "chevron-left": "chevron_left", "chevron-right": "chevron_right", "arrow-up": "arrow_up", "arrow-right": "arrow_right", "arrow-left": "arrow_left",
    "check": "check", "plus": "plus", "zap": "bolt", "folder": "folder", "sliders": "sliders", "contrast": "contrast", "info": "info", "pc": "monitor",
    "wifi": "wifi", "smartphone": "phone", "smartphone-off": "screen_off", "tablet": "tablet", "monitor": "monitor", "tv": "tv",
    "mail": "mail", "shield-check": "shield_check", "file-text": "document", "release-notes": "release_notes",
}
RED = frozenset({"record", "stop"})                 # the symbols that carry the one red mark (a recording)


def symbol_of(icon_name: str) -> str | None:
    """The KEIS symbol for one of the program's icon names, or None when there is none (the caller then keeps the flat icon)."""
    return ALIASES.get(icon_name)
