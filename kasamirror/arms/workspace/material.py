# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What every theme that draws everything itself shares: how its named colours ("roles") become the application palette and the one style sheet. A theme brings only its roles and
its two faces (the window's and the buttons'); nothing here knows a theme by its name, and the original looks (theme.py) do not use this file. The shapes are drawn by the theme's
style; the sheet only sizes things and edges the few plain widgets a style cannot reach. A screen takes part by its object name."""
from __future__ import annotations

from PySide6.QtGui import QBrush, QColor, QPalette

from .scale import px

_R = QPalette.ColorRole


def palette(c: dict, window_face: QBrush, button_face: QBrush) -> QPalette:
    """The palette of the roles `c`; the window and the buttons wear their textured faces (a brush keeps the flat colour for code that asks for it)."""
    p = QPalette()
    table = {_R.Window: c["window"], _R.WindowText: c["text"], _R.Base: c["field"], _R.AlternateBase: c["alt"], _R.Text: c["text"], _R.Button: c["button"],
             _R.ButtonText: c["button_text"], _R.BrightText: c["hi"], _R.ToolTipBase: c["field"], _R.ToolTipText: c["text"], _R.Highlight: c["accent"],
             _R.HighlightedText: c["on_accent"], _R.PlaceholderText: c["muted"], _R.Link: c["link"], _R.Mid: c["mid"], _R.Light: c["hi"], _R.Midlight: c["hi2"],
             _R.Dark: c["sh"], _R.Shadow: c["out"]}
    for role, value in table.items():
        p.setColor(role, QColor(value))
    p.setBrush(_R.Window, window_face)
    p.setBrush(_R.Button, button_face)
    for role, value in ((_R.Text, c["disabled"]), (_R.WindowText, c["disabled"]), (_R.ButtonText, c["disabled_button"])):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor(value))
    for group in (QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):      # a picked row keeps the highlight pair in every state
        p.setColor(group, _R.Highlight, QColor(c["accent"]))
        p.setColor(group, _R.HighlightedText, QColor(c["on_accent"]))
    return p


def sheet(c: dict, accent_words: str = "highlighted-text", overlay_words: "str | None" = None) -> str:
    """The style sheet of the roles `c`: sizes and weights, and the edges of the plain widgets (a QWidget or a label has no frame a style could draw). The measures are the ones the
    screens already had: nothing grows. `accent_words`: the palette word for the words on a main button; `overlay_words`: the colour of the words on the button over the picture."""
    sunken = f"border-style: solid; border-width: 2px; border-color: {c['sh']} {c['hi']} {c['hi']} {c['sh']};"
    raised = f"border-style: solid; border-width: 1px; border-color: {c['hi']} {c['sh']} {c['sh']} {c['hi']};"
    pressed = f"border-style: solid; border-width: 1px; border-color: {c['sh']} {c['hi']} {c['hi']} {c['sh']};"
    return f"""
/* the balloons: the look's own panel, words and edge (one place for every balloon of the program) */
QToolTip {{ background: {c['panel']}; color: {c['text']}; {raised} padding: 4px 7px; }}
QComboBox {{ color: palette(text); }}
QComboBox QAbstractItemView {{ selection-background-color: palette(highlight); selection-color: palette(highlighted-text); }}
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected {{ background: palette(highlight); color: palette(highlighted-text); }}

/* the words on an accent key and on the dark key over the picture */
QPushButton#primary:enabled, QToolButton#dir:enabled {{ color: palette({accent_words}); }}
QPushButton#overlay {{ color: {overlay_words or c["alt"]}; }}

/* the first screen */
#picker QListWidget {{ background: transparent; border: none; outline: none; }}
#picker QListWidget::item, #picker QListWidget::item:selected, #picker QListWidget::item:hover {{ background: transparent; border: none; }}
#picker QLabel#muted {{ color: palette(placeholder-text); }}
#picker QLabel#strong {{ font-weight: 600; }}
#picker QLabel#heading {{ font-weight: 700; }}
#picker QPushButton#primary {{ padding: 6px 16px; font-weight: 600; }}
#picker QPushButton#secondary {{ padding: 6px 14px; font-weight: 600; }}
#picker QPushButton#secondary[menuKey="true"] {{ padding-right: 34px; }}
#picker QPushButton#secondary::menu-indicator {{ image: none; width: 0px; }}
QLabel#pill {{ background: {c['field']}; {pressed} padding: 1px 8px; font-weight: 600; }}

/* a phone's tab, the multi view, full screen */
QToolBar#phonebar QToolButton {{ padding: 1px 3px; }}
QToolBar#phonebar QToolButton::menu-indicator {{ image: none; width: 0px; }}
QLabel#phonestatus {{ color: palette(placeholder-text); padding: 2px 8px; }}
QLabel#recbadge {{ color: white; background: #bd3427; border-style: solid; border-width: 2px; border-color: #ff6a57 #4f1c16 #4f1c16 #ff6a57; padding: 1px 8px; font-weight: 700; }}
QWidget#cellHeader {{ background: {c['panel']}; {raised} }}
QWidget#cellHeader QToolButton {{ padding: 0px; }}
QLabel#multinote {{ color: palette(placeholder-text); padding: 24px; }}
QPushButton#overlay {{ padding: 6px 14px; }}

/* Settings and the folder dialog that shares its look */
#settingswin QListWidget#nav {{ background: transparent; border: none; outline: 0; padding: 8px 6px; }}
#settingswin QListWidget#nav::item {{ min-height: 44px; padding-left: 8px; margin: 2px 0; }}
#settingswin QScrollArea {{ background: transparent; border: none; }}
#settingswin QScrollArea > QWidget > QWidget#pagebody {{ background: transparent; }}
#settingswin QLabel#pagetitle {{ padding-bottom: 4px; }}
#settingswin QLabel#grouptitle {{ padding: 14px 2px 2px 2px; }}
#settingswin QFrame#sep {{ max-height: 2px; min-height: 2px; }}
#settingswin QLabel#rowtitle {{ font-weight: 600; }}
#settingswin QLabel#rowdesc {{ color: palette(placeholder-text); }}
#settingswin QLineEdit {{ padding: 4px 8px; min-height: 24px; }}
#settingswin QListWidget#netlist {{ background: palette(base); {sunken} padding: 1px; outline: 0; }}
#settingswin QLabel#warn {{ color: {c['warn']}; }}
#settingswin QComboBox {{ padding: 4px 10px; min-height: 24px; combobox-popup: 0; }}
#settingswin QPushButton {{ padding: 6px 16px; min-height: 24px; }}
#settingswin QPushButton#primary {{ font-weight: 600; }}

/* the file window */
QWidget#pane {{ background: palette(base); {sunken} }}
#pane QTreeWidget, #pane QListWidget {{ background: transparent; border: 2px solid transparent; outline: 0; padding: 1px; }}
#pane QTreeWidget[dropping="true"], #pane QListWidget[dropping="true"] {{ border: 2px solid palette(highlight); }}
#pane QTreeWidget::item {{ min-height: 30px; padding-right: 6px; }}
#pane QListWidget::item {{ padding: 1px; margin: 0px; }}
#pane QToolButton#viewbtn {{ padding: 4px 8px; color: palette(button-text); }}
#pane QFrame#address QToolButton {{ color: palette(button-text); }}
#pane QToolButton#viewbtn::menu-indicator {{ image: none; width: 0px; }}
#pane QFrame#address QToolButton {{ padding: 3px 6px; }}
#pane QFrame#address QToolButton::menu-indicator {{ image: none; }}
#pane QToolButton#nav {{ padding: 4px; }}
#pane QComboBox#place {{ padding: 4px 8px; font-weight: 600; font-size: {px(15)}px; min-height: 22px; }}
#pane QComboBox#place[pick="true"] {{ padding-right: 24px; }}
#pane QPushButton#flat {{ padding: 4px 10px; }}
#pane QLabel#status, #pane QLabel#count {{ color: palette(placeholder-text); padding: 0 2px; }}
#xferwin QToolButton#dir {{ font-size: {px(12)}px; font-weight: 600; }}
#xferwin QToolButton#dir:disabled {{ font-size: {px(11)}px; font-weight: 400; }}
#xferwin QLabel#route {{ font-weight: 600; }}
#xferwin QLabel#hint, #xferwin QLabel#note, #xferwin QLabel#result {{ color: palette(placeholder-text); }}
#xferwin QFrame#rule {{ max-height: 2px; min-height: 2px; }}
#xferwin QProgressBar {{ max-height: 12px; min-height: 12px; }}
"""
