# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Numbers shown in the selected language's own format. A whole number is written without a thousands separator (screen
sizes, counts, milliseconds); a decimal number has one decimal place with the language's decimal separator (7,4 in
German, French, Turkish...; 7.4 in English, Japanese...). Arabic uses the United Arab Emirates format: Western digits
and a dot, which keeps pixel sizes and units readable next to Latin technical names."""
from __future__ import annotations

from PySide6.QtCore import QLocale

LOCALES = {"en": "en_US", "tr": "tr_TR", "de": "de_DE", "fr": "fr_FR", "es": "es_ES", "it": "it_IT", "pt-BR": "pt_BR",
           "pl": "pl_PL", "nl": "nl_NL", "ru": "ru_RU", "ar": "ar_AE", "ja": "ja_JP", "ko": "ko_KR", "zh-Hans": "zh_CN",
           "id": "id_ID"}
_cache: dict[str, QLocale] = {}


def locale(code: str) -> QLocale:
    if code not in _cache:
        loc = QLocale(LOCALES.get(code, "en_US"))
        loc.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
        _cache[code] = loc
    return _cache[code]


def localize(code: str, values: dict) -> dict:
    """`values` with its int and float entries turned into text in the language's number format; others stay as they are."""
    out = {}
    for k, v in values.items():
        if isinstance(v, bool):
            out[k] = v
        elif isinstance(v, int):
            out[k] = locale(code).toString(v)
        elif isinstance(v, float):
            out[k] = locale(code).toString(v, "f", 1)
        else:
            out[k] = v
    return out
