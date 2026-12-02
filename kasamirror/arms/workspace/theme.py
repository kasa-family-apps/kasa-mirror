# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""How the application looks. The original looks (follow Windows, light, dark: Fusion style, the palettes below, each screen's own style sheet) and, beside them, further themes that
bring their own shapes and colours (themes.py: Retro Walnut 98, the default, and Retro Titanium 98). A further theme changes nothing in the original looks. The user's choice is remembered in the app's own
settings file."""
from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from ...host import userdata, windows
from ...host.resources import asset
from ...ports import icons, looks
from .themes import THEMES
from .title_bars import TitleBars

SYSTEM, LIGHT, DARK, RETRO, WALNUT = "system", "light", "dark", "retro", "walnut"
DEFAULT = WALNUT                    # what the program wears until the user picks something else
CHOICES = (tuple((key, THEMES[key].title) for key in (WALNUT, RETRO))
           + ((LIGHT, "theme.light"), (DARK, "theme.dark"), (SYSTEM, "theme.system")))      # (mode, translation key of its name), in the order the user sees them

_R = QPalette.ColorRole
# One accent for everything that is "active" (primary buttons, switched-on toggles, selected card): a calm teal taken
# from the logo, dark enough for white text (contrast >= 4.5). Cards (Base) sit slightly above the window colour.
_DARK = {
    _R.Window: (30, 31, 36), _R.WindowText: (226, 228, 233), _R.Base: (39, 41, 49), _R.AlternateBase: (46, 49, 58),
    _R.Text: (226, 228, 233), _R.Button: (52, 55, 65), _R.ButtonText: (226, 228, 233), _R.ToolTipBase: (52, 55, 65),
    _R.ToolTipText: (226, 228, 233), _R.Highlight: (28, 126, 138), _R.HighlightedText: (255, 255, 255),
    _R.PlaceholderText: (188, 192, 204), _R.Link: (31, 133, 145), _R.Mid: (68, 72, 84),
}
_LIGHT = {
    _R.Window: (239, 241, 244), _R.WindowText: (28, 31, 38), _R.Base: (255, 255, 255), _R.AlternateBase: (246, 247, 250),
    _R.Text: (28, 31, 38), _R.Button: (228, 231, 236), _R.ButtonText: (28, 31, 38), _R.ToolTipBase: (255, 255, 255),
    _R.ToolTipText: (28, 31, 38), _R.Highlight: (14, 110, 122), _R.HighlightedText: (255, 255, 255),
    _R.PlaceholderText: (92, 98, 112), _R.Link: (11, 92, 103), _R.Mid: (200, 205, 214),
}

LIGHT_PICTURE_GROUND = QColor(*_LIGHT[_R.Window]).name()        # around a mirrored picture in the light look; the dark look keeps the viewer's own dark ground


def _palette(colors: dict, disabled_text: tuple) -> QPalette:
    p = QPalette()
    for role, rgb in colors.items():
        p.setColor(role, QColor(*rgb))
    p.setColor(QPalette.ColorGroup.Disabled, _R.Text, QColor(*disabled_text))
    p.setColor(QPalette.ColorGroup.Disabled, _R.ButtonText, QColor(*disabled_text))
    p.setColor(QPalette.ColorGroup.Disabled, _R.WindowText, QColor(*disabled_text))
    for group in (QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):      # a picked row keeps the highlight pair in every state (Qt otherwise falls back to a pale grey)
        p.setColor(group, _R.Highlight, QColor(*colors[_R.Highlight]))
        p.setColor(group, _R.HighlightedText, QColor(*colors[_R.HighlightedText]))
    return p

# The list a drop-down opens: Fusion paints its picked row from its own colours (pale on pale); this makes the picked and the hovered row use the palette's highlight pair, which is readable
# in both looks (white on teal, contrast >= 4.5).
POPUP_SHEET = ("QComboBox QAbstractItemView { selection-background-color: palette(highlight); selection-color: palette(highlighted-text); } "
               "QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected { background: palette(highlight); color: palette(highlighted-text); }")


class Look(QObject):
    """Applies the chosen appearance and keeps following Windows while the choice is "system"."""
    changed = Signal(str)         # the user's choice
    applied = Signal()            # the palette was (re)applied, whatever the reason

    def __init__(self, app: QApplication, settings: QSettings | None = None):
        super().__init__(app)
        self._app = app
        self._settings = settings or QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
        value = str(self._settings.value("appearance/theme", DEFAULT))
        self._mode = value if value in [m for m, _k in CHOICES] else DEFAULT
        self._style = None               # which shapes are on: "Fusion" for the original looks, or the key of a theme that brings its own
        self._applying = False
        self._title_bars = TitleBars(app)
        self._wear_style("Fusion")
        app.setWindowIcon(QIcon(str(asset("icon.ico"))))
        app.styleHints().colorSchemeChanged.connect(lambda _scheme: self._apply())
        self._apply()

    @property
    def mode(self) -> str:
        return self._mode

    def is_dark(self) -> bool:
        if self._mode in THEMES:
            return THEMES[self._mode].dark
        if self._mode == SYSTEM:
            return self._app.styleHints().colorScheme() == Qt.ColorScheme.Dark
        return self._mode == DARK

    def stop_watching(self):
        """The program ends: the application is no longer watched for new windows."""
        self._title_bars.stop()

    def choose(self, mode: str):
        if mode not in [m for m, _k in CHOICES]:
            return
        self._mode = mode
        self._settings.setValue("appearance/theme", mode)
        self._settings.sync()
        self._apply()
        self.changed.emit(mode)

    def _wear_style(self, name: str):
        """The shapes: Fusion for the original looks, a theme's own style for a theme that draws everything."""
        if self._style == name:
            return
        self._style = name
        self._app.setStyleSheet("")
        self._app.setStyle(THEMES[name].style() if name in THEMES else name)
        reapply_class_fonts(self._app)         # the style change reset the class fonts Windows keeps for buttons, menus, tool tips

    def _apply(self):
        if self._applying:          # setting the colours can make Windows report the scheme again from inside this call: one change, one pass
            return
        self._applying = True
        try:
            self._apply_now()
        finally:
            self._applying = False

    def _apply_now(self):
        extra = THEMES.get(self._mode)
        # The native title bar (the strip the window is dragged by) follows the colour scheme, not the palette: tell
        # Qt which one to use. "Unknown" = follow Windows.
        scheme = {LIGHT: Qt.ColorScheme.Light, DARK: Qt.ColorScheme.Dark}.get(self._mode, Qt.ColorScheme.Unknown)
        if extra is not None:
            scheme = Qt.ColorScheme.Dark if extra.dark else Qt.ColorScheme.Light
        self._app.styleHints().setColorScheme(scheme)
        looks.wear(extra is not None, extra.accent_tone if extra is not None else "on_accent", extra.engraving if extra is not None else None,
                   extra.picture_ground if extra is not None else (None if self.is_dark() else LIGHT_PICTURE_GROUND))
        icons.set_look(self._mode if extra is not None else ("dark" if self.is_dark() else "light"))
        self._wear_style(self._mode if extra is not None else "Fusion")
        if extra is not None:
            self._app.setPalette(extra.palette())
            self._app.setStyleSheet(extra.sheet())
        else:
            self._app.setPalette(_palette(_DARK, (110, 110, 118)) if self.is_dark() else _palette(_LIGHT, (150, 150, 158)))
            self._app.setStyleSheet(POPUP_SHEET)
        looks.dress_all(self._app.allWidgets())
        self._title_bars.wear(extra.title_bar if extra is not None else None)
        self.applied.emit()


_CLASS_FONTS = ("QMenu", "QMenuBar", "QTipLabel", "QStatusBar", "QMessageBox", "QHeaderView", "QAbstractItemView", "QPushButton",
                "QToolButton", "QCheckBox", "QRadioButton", "QComboBox", "QTabBar", "QLabel")
_ORIGINAL_CLASS_FONTS: dict[str, QFont] = {}


def _scale_class_fonts(app: QApplication, percent: int) -> None:
    """Windows keeps a font of its own for menus, buttons, tool tips ... A global setFont does not reach them, and
    app.setStyle() resets them, so they are set from the fonts Windows gave at the start, scaled (safe to call again)."""
    for cls, original in _ORIGINAL_CLASS_FONTS.items():
        font = QFont(original)
        font.setPointSizeF(original.pointSizeF() * percent / 100)
        app.setFont(font, cls)


def apply_system_text_scale(app: QApplication) -> int:
    """Follow Windows' Text size setting: the application font (Segoe UI 9 pt, or whatever Windows uses) is enlarged by that
    percentage before any window exists. The font family is untouched, so Windows' own font linking keeps choosing the
    right face for Arabic, Cyrillic and Japanese/Korean/Chinese text. Returns the percentage applied."""
    percent = windows.text_scale_percent()
    if not _ORIGINAL_CLASS_FONTS:
        _ORIGINAL_CLASS_FONTS.update({cls: QFont(QApplication.font(cls)) for cls in _CLASS_FONTS})
    if percent != 100:
        scaled = QFont(app.font())
        scaled.setPointSizeF(scaled.pointSizeF() * percent / 100)
        app.setFont(scaled)
        _scale_class_fonts(app, percent)
    return percent


def reapply_class_fonts(app: QApplication) -> None:
    """After the style was set (Qt resets the class fonts then): scale them again."""
    percent = windows.text_scale_percent()
    if percent != 100 and _ORIGINAL_CLASS_FONTS:
        _scale_class_fonts(app, percent)
