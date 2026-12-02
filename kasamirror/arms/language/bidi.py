# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Mixed-direction safety for right-to-left languages (Arabic). A line such as "Enter: ..." or "{w}×{h} · ..." mixes
Latin letters and numbers into Arabic; without help the Unicode bidirectional algorithm can reorder the pieces. Each
Latin/number piece is wrapped in invisible Unicode isolates, which changes only how the line is laid out, never the
visible characters:

  static Latin runs in the catalogue text   -> LRI ... PDI  (always left-to-right: "Android TV", "Esc", "adb", "100")
  values filled into {placeholders}         -> FSI ... PDI  (direction follows the value: a device name, a path, a number)

HTML tags and {placeholders} of the catalogue text itself are left untouched."""
from __future__ import annotations

import re

LRI, FSI, PDI = "⁦", "⁨", "⁩"
_TAG = re.compile(r"(<[^>]*>)")
_ATOM = r"(?:[A-Za-z0-9][A-Za-z0-9._\\-]*|\{\w+\})"           # a Latin/number word, or a {placeholder}
_RUN = re.compile(_ATOM + r"(?:[ ×]" + _ATOM + r")*")
_PLACEHOLDER = re.compile(r"\{\w+\}")


def isolate_static(text: str) -> str:
    """Wrap every Latin/number run of the catalogue text in LRI..PDI. A run may contain {placeholders} ("API {api}",
    "{w}×{h}") so a unit and its number, or a width and height, stay together in reading order. A run that is only a
    placeholder with no Latin word and no × is left alone (its value is isolated on its own when it is filled in)."""
    parts = _TAG.split(text)
    for i in range(0, len(parts), 2):             # even parts are plain text, odd parts are HTML tags
        def wrap(m):
            run = m.group(0)
            lone_placeholder = _PLACEHOLDER.fullmatch(run) is not None
            only_placeholders = not re.sub(r"\{\w+\}|[ ×]", "", run)
            if lone_placeholder or (only_placeholders and "×" not in run and " " in run):
                return run
            return LRI + run + PDI
        parts[i] = _RUN.sub(wrap, parts[i])
    return "".join(parts)


def isolate_value(value) -> str:
    return FSI + str(value) + PDI
