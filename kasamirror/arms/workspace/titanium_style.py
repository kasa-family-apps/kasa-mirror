# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The shapes of the Retro Titanium 98 theme: ONE style for the whole program, on top of Fusion. Raised and sunken titanium with square corners and the light from the top left, a
button that moves down when pressed, sunken fields, a solid accent for what is picked. The bevels are the KEIS surface (ports.icons.bevel); the colours come from the palette
titanium.py made. Only looks: sizes of the layouts, clicks and keyboard behaviour stay Fusion's.

Widgets that are more than a plain control say what they are by their object name: card, sep, rule, cell, address, progress (surfaces), primary and dir (accent), overlay (a button
over the phone's picture), nav and netlist (lists whose picked row is pressed in), place (a quiet title drop-down)."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygon
from PySide6.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QApplication, QComboBox, QFrame, QProxyStyle, QPushButton, QStyle, QStyleFactory, QStyleOption, QStyleOptionButton, QStyleOptionComboBox,
                               QStyleOptionViewItem, QToolButton, QWidget)

from . import menu_size
from ...ports import icons

_R = QPalette.ColorRole
_P = QStyle.PrimitiveElement
_C = QStyle.ControlElement
_S = QStyle.StateFlag
SURFACES = {"card", "sep", "rule", "cell", "address", "progress"}
ACCENT_LISTS = {"nav", "netlist"}
SCROLL = 15                      # logical pixels of a scroll bar
CHECK = 15                       # logical pixels of a check box


def _theme(palette: QPalette) -> str:
    """The look in force: asked of the application's palette (a widget's own palette can be made see-through by its sheet and would then read as dark)."""
    return icons.look()


def _name(widget: QWidget | None) -> str:
    return widget.objectName() if widget is not None else ""


def _list_name(widget: QWidget | None) -> str:
    """The object name of the list a row is drawn for (the style is given the view or its viewport)."""
    while widget is not None and not isinstance(widget, QAbstractItemView):
        widget = widget.parentWidget()
    return _name(widget)


class TitaniumStyle(QProxyStyle):
    accent_words = _R.HighlightedText                 # the palette role of the words on a main button

    def __init__(self):
        super().__init__(QStyleFactory.create("Fusion"))

    # ---- helpers

    def _bevel(self, p: QPainter, rect: QRect, palette: QPalette, sunken: bool = False, face=None, outline: bool = False, depth: int = 2) -> QRect:
        return icons.bevel(p, rect, sunken, face, outline, depth, _theme(palette))

    # ---- the places another material may differ (walnut_style.py); here: brass everywhere

    def _panel_bevel(self, p: QPainter, rect: QRect, palette: QPalette, sunken: bool = False, face=None, outline: bool = False, depth: int = 2) -> QRect:
        """The edge of something that is not a key: a panel, a card, a field, a menu."""
        return self._bevel(p, rect, palette, sunken, face, outline, depth)

    def _accent_button(self, p: QPainter, option, rect: QRect, down: bool, hover: bool, flat: bool):
        pal = option.palette
        face = self._face(pal, down, hover, True)
        inner = self._bevel(p, rect, pal, down, outline=not flat, depth=1 if flat else 2)      # the teal is enamel, not mirror: the light lies quietly on it
        p.fillRect(inner, face)
        icons.shine(p, inner, down, 0.22)

    def _focus_colour(self, name: str, palette: QPalette) -> QColor:
        return palette.color(_R.HighlightedText if name in ("primary", "dir") else _R.WindowText)

    def _menu_face(self, p: QPainter, rect: QRect):
        p.fillRect(rect, icons.brushed(QColor(icons.metal(icons.look())["f0"])))
        icons.shine(p, rect)

    def _card_face(self, p: QPainter, rect: QRect, palette: QPalette, selected: bool) -> QRect:
        m = icons.metal(_theme(palette))
        return self._bevel(p, rect, palette, False, icons.brushed(QColor(m["hi2"] if selected else m["f0"])), outline=False, depth=2)

    def _tab_face(self, palette: QPalette, hover: bool):
        return icons.brushed(QColor(icons.metal(_theme(palette))["f0" if hover else "f2"]))

    def _groove_face(self):
        return icons.brushed(QColor(icons.metal(icons.look())["f2"]))

    def _etched(self, p: QPainter, rect: QRect, palette: QPalette, vertical: bool = False):
        shade, lit = palette.color(_R.Dark), palette.color(_R.Light)
        if vertical:
            x = rect.center().x()
            p.fillRect(x, rect.top(), 1, rect.height(), shade)
            p.fillRect(x + 1, rect.top(), 1, rect.height(), lit)
        else:
            y = rect.center().y()
            p.fillRect(rect.left(), y, rect.width(), 1, shade)
            p.fillRect(rect.left(), y + 1, rect.width(), 1, lit)

    def _focus(self, p: QPainter, rect: QRect, color: QColor):
        p.save()
        p.setPen(QPen(color, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(rect.adjusted(1, 1, -1, -1))
        p.restore()

    def _face(self, palette: QPalette, down: bool, hover: bool, accent: bool):
        if accent:
            c = palette.color(_R.Highlight)
            return c.darker(112) if down else (c.lighter(110) if hover else c)
        look = _theme(palette)
        m = icons.metal(look)
        pressed, lifted = "f1", "hi"
        if down:
            return icons.brushed(QColor(m[pressed]))
        if hover:
            return icons.brushed(QColor(m[lifted]))
        return palette.brush(_R.Button)

    def _button(self, option: QStyleOption, p: QPainter, widget, flat: bool):
        r, pal = option.rect, option.palette
        on = bool(option.state & _S.State_On)
        down = bool(option.state & _S.State_Sunken) or on
        enabled = bool(option.state & _S.State_Enabled)
        hover = enabled and bool(option.state & _S.State_MouseOver)
        name = _name(widget)
        if name == "overlay":                                              # a button lying on the phone's picture: the darkest metal of the theme
            m = icons.metal(_theme(pal))
            icons.bevel(p, r, down, QColor(m["out" if hover else "sh"]), True, 2, _theme(pal))
        else:
            accent = enabled and name in ("primary", "dir")
            if flat and not (down or hover):
                pass
            else:
                if accent:
                    self._accent_button(p, option, r, down, hover, flat)
                else:
                    self._bevel(p, r, pal, down, self._face(pal, down, hover, False), outline=not flat, depth=1 if flat else 2)
        if option.state & _S.State_HasFocus and option.state & _S.State_KeyboardFocusChange or (widget is not None and widget.hasFocus() and isinstance(widget, QPushButton)
                                                                                              and option.state & _S.State_KeyboardFocusChange):
            self._focus(p, r.adjusted(3, 3, -3, -3), self._focus_colour(name, pal))

    def _field(self, p: QPainter, r: QRect, pal: QPalette, enabled: bool, focus: bool):
        inner = self._panel_bevel(p, r, pal, True, pal.color(_R.Base) if enabled else pal.brush(_R.Window))
        if focus:
            self._focus(p, inner.adjusted(-1, -1, 1, 1), pal.color(_R.Highlight))

    def _check_box(self, option, p: QPainter, widget):
        pal = option.palette
        enabled = bool(option.state & _S.State_Enabled)
        side = min(option.rect.width(), option.rect.height())
        r = QRect(0, 0, side, side)
        r.moveCenter(option.rect.center())
        inner = self._panel_bevel(p, r, pal, True, pal.color(_R.Base) if enabled else pal.brush(_R.Window))
        if option.state & (_S.State_On | _S.State_NoChange):
            size = inner.width()
            if option.state & _S.State_NoChange:
                p.fillRect(inner.adjusted(2, size // 2 - 1, -2, -(size // 2 - 1)), pal.color(_R.Text))
            else:
                dpr = p.device().devicePixelRatioF() if p.device() is not None else 1.0
                p.drawPixmap(inner.topLeft(), icons.glyph_pixmap("check", size, "text" if enabled else "muted", dpr))

    def _radio(self, option, p: QPainter):
        pal = option.palette
        enabled = bool(option.state & _S.State_Enabled)
        side = min(option.rect.width(), option.rect.height()) - 1
        r = QRect(0, 0, side, side)
        r.moveCenter(option.rect.center())
        dot = (pal.color(_R.Text) if enabled else pal.color(_R.PlaceholderText)) if option.state & _S.State_On else None
        icons.round_bevel(p, r, pal.color(_R.Base) if enabled else pal.color(_R.Window), dot, _theme(pal))

    def _tab_close(self, option, painter: QPainter):
        """The × of a tab: the KEIS close symbol, on a small raised key while the mouse is on it."""
        pal = option.palette
        r = option.rect
        down = bool(option.state & _S.State_Sunken)
        if down or option.state & (_S.State_Raised | _S.State_MouseOver):
            self._bevel(painter, r, pal, down, pal.brush(_R.Button), depth=1)
        size = max(8, min(r.width(), r.height()) - 4)
        dpr = painter.device().devicePixelRatioF() if painter.device() is not None else 1.0
        tone = "button" if down or option.state & (_S.State_Raised | _S.State_MouseOver) else "text"
        c = r.center()
        painter.drawPixmap(c.x() - size // 2 + int(down), c.y() - size // 2 + int(down), icons.glyph_pixmap("close", size, tone, dpr))

    def _arrow(self, p: QPainter, rect: QRect, color: QColor, way: str, size: int = 4):
        """A small solid triangle ('up', 'down', 'left', 'right'): the arrow of a scroll bar and of a drop-down."""
        c = rect.center()
        s = size
        h = (s + 1) // 2
        points = {"up": [(-s, h), (s, h), (0, -h)], "down": [(-s, -h), (s, -h), (0, h)], "left": [(h, -s), (h, s), (-h, 0)], "right": [(-h, -s), (-h, s), (h, 0)]}[way]
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawPolygon(QPolygon([QPoint(c.x() + x, c.y() + y) for x, y in points]))
        p.restore()

    # ---- primitives

    def drawPrimitive(self, element, option, painter, widget=None):                    # noqa: N802
        pal = option.palette
        r = option.rect
        if element == _P.PE_PanelButtonCommand:
            flat = isinstance(option, QStyleOptionButton) and bool(option.features & QStyleOptionButton.ButtonFeature.Flat)
            return self._button(option, painter, widget, flat)
        if element == _P.PE_PanelButtonTool:
            return self._button(option, painter, widget, bool(option.state & _S.State_AutoRaise) and _name(widget) != "dir")
        if element == _P.PE_PanelScrollAreaCorner:
            painter.fillRect(r, pal.brush(_R.Window))
            return None
        if element == _P.PE_IndicatorTabClose:
            return self._tab_close(option, painter)
        if element in (_P.PE_FrameDefaultButton, _P.PE_FrameButtonBevel):
            return None
        if element == _P.PE_PanelLineEdit:
            if getattr(option, "lineWidth", 1) > 0:
                self._field(painter, r, pal, bool(option.state & _S.State_Enabled), bool(option.state & _S.State_HasFocus))
            else:
                painter.fillRect(r, pal.color(_R.Base))
            return None
        if element == _P.PE_FrameLineEdit:
            self._panel_bevel(painter, r, pal, True)
            return None
        if element == _P.PE_Frame:
            if isinstance(widget, (QAbstractScrollArea, QFrame)):
                self._panel_bevel(painter, r, pal, bool(option.state & _S.State_Sunken) or isinstance(widget, QAbstractScrollArea), depth=2)
                return None
        if element == _P.PE_FrameGroupBox:
            inner = self._panel_bevel(painter, r, pal, True, depth=1)
            self._panel_bevel(painter, inner, pal, False, depth=1)
            return None
        if element in (_P.PE_FrameTabWidget, _P.PE_FrameWindow):
            self._panel_bevel(painter, r, pal, False)
            return None
        if element == _P.PE_PanelMenu:
            self._menu_face(painter, r)
            self._panel_bevel(painter, r, pal, False, outline=True, depth=1)
            return None
        if element == _P.PE_FrameMenu:
            return None
        if element == _P.PE_PanelTipLabel:
            painter.fillRect(r, pal.color(QPalette.ColorGroup.Active, _R.ToolTipBase))
            self._panel_bevel(painter, r, pal, False, outline=True, depth=1)
            return None
        if element in (_P.PE_IndicatorCheckBox, _P.PE_IndicatorItemViewItemCheck):
            return self._check_box(option, painter, widget)
        if element == _P.PE_IndicatorRadioButton:
            return self._radio(option, painter)
        if element == _P.PE_FrameFocusRect:
            if isinstance(widget, QPushButton):
                return None                     # a button shows keyboard focus with its own ring (_button); a second frame around the words was a stray white box
            if isinstance(widget, QAbstractItemView) or _list_name(widget):
                painter.save()
                painter.setPen(QPen(pal.color(_R.Text), 1, Qt.PenStyle.DotLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(r.adjusted(0, 0, -1, -1))
                painter.restore()
            else:
                self._focus(painter, r, pal.color(_R.WindowText))
            return None
        if element == _P.PE_PanelItemViewItem:
            name = _list_name(widget)
            selected, hover = bool(option.state & _S.State_Selected), bool(option.state & _S.State_MouseOver)
            if name in ACCENT_LISTS:                                          # the chosen page / phone is a pressed-in field with the accent bar at its leading edge
                if selected:
                    inner = self._panel_bevel(painter, r, pal, True, QApplication.palette().color(_R.Base))
                    x = inner.right() - 3 if option.direction == Qt.LayoutDirection.RightToLeft else inner.left()
                    painter.fillRect(x, inner.top(), 4, inner.height(), pal.color(_R.Highlight))
                elif hover:
                    self._panel_bevel(painter, r, pal, False, depth=1)
                return None
            if selected:
                painter.fillRect(r, pal.color(_R.Highlight))
                return None
            if hover and option.state & _S.State_Enabled:
                tint = QColor(pal.color(_R.Highlight))
                tint.setAlpha(40)
                painter.fillRect(r, tint)
                return None
        if element in (_P.PE_PanelStatusBar, _P.PE_FrameStatusBarItem, _P.PE_PanelToolBar):
            return None
        return super().drawPrimitive(element, option, painter, widget)

    # ---- controls

    def drawControl(self, element, option, painter, widget=None):                      # noqa: N802
        pal = option.palette
        r = option.rect
        name = _name(widget)
        if element == _C.CE_ComboBoxLabel:                                    # the words of a drop-down lie on a field, not on a key
            o = QStyleOptionComboBox(option)
            o.palette.setColor(_R.ButtonText, QApplication.palette().color(_R.Text if option.state & _S.State_Enabled else _R.PlaceholderText))
            return super().drawControl(element, o, painter, widget)
        if element == _C.CE_ShapedFrame and isinstance(widget, QFrame):
            return self._surface(option, painter, widget)
        if element == _C.CE_PushButtonLabel and name in ("primary", "overlay") and option.state & _S.State_Enabled:
            o = QStyleOptionButton(option)
            o.palette.setColor(_R.ButtonText, pal.color(self.accent_words) if name == "primary" else QColor(icons.metal(_theme(pal))["hi"]))
            return super().drawControl(element, o, painter, widget)
        if element == _C.CE_ToolButtonLabel and name != "dir" and option.state & _S.State_AutoRaise and not (
                option.state & (_S.State_Sunken | _S.State_On) or option.state & _S.State_MouseOver and option.state & _S.State_Enabled):
            # a flat button that shows no key face right now: its words lie on the window (or a menu), so they take the window's text colour, not the engraved key colour
            group = QPalette.ColorGroup.Active if option.state & _S.State_Enabled else QPalette.ColorGroup.Disabled
            option.palette.setColor(_R.ButtonText, QApplication.palette().color(group, _R.WindowText))
            return super().drawControl(element, option, painter, widget)
        if element == _C.CE_ToolButtonLabel and name == "dir" and option.state & _S.State_Enabled:
            option.palette.setColor(_R.ButtonText, pal.color(self.accent_words))
            return super().drawControl(element, option, painter, widget)
        if element == _C.CE_ItemViewItem and _list_name(widget) in ACCENT_LISTS and isinstance(option, QStyleOptionViewItem):
            o = QStyleOptionViewItem(option)
            for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
                o.palette.setColor(group, _R.HighlightedText, pal.color(_R.Text))
            return super().drawControl(element, o, painter, widget)
        if element == _C.CE_MenuBarEmptyArea:
            painter.fillRect(r, pal.brush(_R.Window))
            self._etched(painter, QRect(r.left(), r.bottom() - 2, r.width(), 2), pal)
            return None
        if element == _C.CE_MenuBarItem:
            painter.fillRect(r, pal.brush(_R.Window))
            self._etched(painter, QRect(r.left(), r.bottom() - 2, r.width(), 2), pal)
            enabled = bool(option.state & _S.State_Enabled)
            open_ = bool(option.state & _S.State_Sunken)
            if enabled and (open_ or option.state & _S.State_Selected):
                self._panel_bevel(painter, r.adjusted(1, 1, -1, -2), pal, open_, depth=1)
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextShowMnemonic | Qt.TextFlag.TextDontClip | Qt.TextFlag.TextSingleLine
            if not super().styleHint(QStyle.StyleHint.SH_UnderlineShortcut, option, widget):
                flags |= Qt.TextFlag.TextHideMnemonic
            box = r.translated(1, 1) if open_ else r
            self.drawItemText(painter, box, int(flags), pal, enabled, option.text, _R.WindowText)
            return None
        if element == _C.CE_TabBarTabShape:
            return self._tab(option, painter)
        if element == _C.CE_HeaderSection:
            down = bool(option.state & _S.State_Sunken)
            self._bevel(painter, r, pal, down, self._face(pal, down, bool(option.state & _S.State_MouseOver), False), outline=False, depth=2)
            return None
        if element == _C.CE_HeaderEmptyArea:
            self._bevel(painter, r, pal, False, pal.brush(_R.Button), depth=2)
            return None
        if element == _C.CE_ProgressBarGroove:
            self._panel_bevel(painter, r, pal, True, pal.color(_R.Base), depth=1)
            return None
        if element == _C.CE_ProgressBarContents:
            return self._progress(option, painter)
        if element == _C.CE_ToolBar:
            self._etched(painter, QRect(r.left(), r.bottom() - 1, r.width(), 2), pal)
            return None
        return super().drawControl(element, option, painter, widget)

    def _surface(self, option, painter: QPainter, widget: QFrame):
        pal = option.palette
        r = option.rect
        name = _name(widget)
        shape = widget.frameShape()
        if name in ("sep", "rule") or shape in (QFrame.Shape.HLine, QFrame.Shape.VLine):
            self._etched(painter, r, pal, shape == QFrame.Shape.VLine)
        elif name == "card":
            selected, open_ = bool(widget.property("selected")), bool(widget.property("open"))
            inner = self._card_face(painter, r, pal, selected)
            if open_:                                                           # the accent bar says "being mirrored"
                x = inner.right() - 3 if widget.layoutDirection() == Qt.LayoutDirection.RightToLeft else inner.left()
                painter.fillRect(x, inner.top(), 4, inner.height(), pal.color(_R.Highlight))
            if selected:
                self._focus(painter, r.adjusted(1, 1, -1, -1), pal.color(_R.Highlight))
        elif name == "cell":
            dropping, selected = bool(widget.property("dropping")), bool(widget.property("selected"))
            if dropping or selected:
                painter.save()
                pen = QPen(pal.color(_R.Highlight), 2, Qt.PenStyle.DashLine if dropping else Qt.PenStyle.SolidLine)
                pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(r.adjusted(1, 1, -1, -1))
                painter.restore()
        elif name == "address":
            self._panel_bevel(painter, r, pal, True, pal.color(_R.Base))
        elif name == "progress":
            self._panel_bevel(painter, r, pal, True, depth=1)
        elif shape in (QFrame.Shape.Panel, QFrame.Shape.StyledPanel, QFrame.Shape.WinPanel, QFrame.Shape.Box):
            self._panel_bevel(painter, r, pal, widget.frameShadow() == QFrame.Shadow.Sunken or isinstance(widget, QAbstractScrollArea))
        else:
            super().drawControl(_C.CE_ShapedFrame, option, painter, widget)
        return None

    def _tab(self, option, painter: QPainter):
        """A folder tab of metal: the chosen one stands out and joins the page below it; the others are a shade deeper."""
        pal = option.palette
        selected = bool(option.state & _S.State_Selected)
        hover = bool(option.state & _S.State_MouseOver)
        r = option.rect.adjusted(0, 0 if selected else 2, 0, 0)
        painter.fillRect(r, pal.brush(_R.Window) if selected else self._tab_face(pal, hover))
        self._tab_light(painter, r)
        lit, shade, lit2 = pal.color(_R.Light), pal.color(_R.Dark), pal.color(_R.Midlight)
        painter.fillRect(r.left(), r.top() + 1, 1, r.height() - 1, lit)
        painter.fillRect(r.left() + 1, r.top(), r.width() - 2, 1, lit)
        painter.fillRect(r.left() + 1, r.top() + 1, r.width() - 3, 1, lit2)
        painter.fillRect(r.right(), r.top() + 1, 1, r.height() - 1, shade)
        if selected:
            painter.fillRect(r.left() + 2, r.top() + 2, r.width() - 4, 2, pal.color(_R.Highlight))          # the chosen tab also says so by a bar: never by shade alone
        else:
            painter.fillRect(r.left(), r.bottom(), r.width(), 1, lit)

    def _tab_light(self, painter: QPainter, r: QRect):
        icons.shine(painter, r)

    def _progress(self, option, painter: QPainter):
        span = max(1, option.maximum - option.minimum)
        share = max(0.0, min(1.0, (option.progress - option.minimum) / span))
        inner = option.rect.adjusted(2, 2, -2, -2)
        width = int(inner.width() * share)
        reverse = (option.direction == Qt.LayoutDirection.RightToLeft) != bool(option.invertedAppearance)
        block, gap, x = 8, 2, 0
        while x < width:                                                     # the classic row of blocks
            w = min(block, width - x)
            left = inner.right() - x - w + 1 if reverse else inner.left() + x
            painter.fillRect(left, inner.top(), w, inner.height(), option.palette.color(_R.Highlight))
            icons.shine(painter, QRect(left, inner.top(), w, inner.height()))
            x += block + gap

    # ---- complex controls

    def drawComplexControl(self, control, option, painter, widget=None):               # noqa: N802
        if control == QStyle.ComplexControl.CC_ScrollBar:
            return self._scroll_bar(option, painter, widget)
        if control == QStyle.ComplexControl.CC_ComboBox and not getattr(option, "editable", False):
            return self._combo(option, painter, widget)
        return super().drawComplexControl(control, option, painter, widget)

    def _combo(self, option, painter: QPainter, widget):
        pal = option.palette
        r = option.rect
        enabled = bool(option.state & _S.State_Enabled)
        hover = enabled and bool(option.state & _S.State_MouseOver)
        focus = bool(option.state & _S.State_HasFocus) and bool(option.state & _S.State_KeyboardFocusChange)
        if _name(widget) == "place":                                          # the title of a side of the file window: flat until the mouse is on it
            if hover:
                self._panel_bevel(painter, r, pal, False, depth=1)
        else:
            self._panel_bevel(painter, r, pal, True, pal.color(_R.Base) if enabled else pal.brush(_R.Window))
        if focus:
            self._focus(painter, r.adjusted(2, 2, -2, -2), pal.color(_R.Highlight))
        if isinstance(widget, QComboBox) and widget.property("ownArrow"):     # (Settings draws the owner-approved plain arrow itself)
            return None
        if _name(widget) == "place" and not widget.property("pick"):
            return None
        side = 20
        box = QRect(r.left() + 2 if option.direction == Qt.LayoutDirection.RightToLeft else r.right() - side - 1, r.top(), side, r.height())
        self._arrow(painter, box, pal.color(_R.Text if enabled else _R.PlaceholderText), "down")
        return None

    def _scroll_bar(self, option, painter: QPainter, widget):
        pal = option.palette
        sub = lambda part: self.subControlRect(QStyle.ComplexControl.CC_ScrollBar, option, part, widget)          # noqa: E731
        painter.fillRect(option.rect, self._groove_face())
        horizontal = option.orientation == Qt.Orientation.Horizontal
        enabled = bool(option.state & _S.State_Enabled) and option.maximum > option.minimum
        SC = QStyle.SubControl
        ways = (("left", "right") if option.direction != Qt.LayoutDirection.RightToLeft else ("right", "left")) if horizontal else ("up", "down")
        for part, way in ((SC.SC_ScrollBarSubLine, ways[0]), (SC.SC_ScrollBarAddLine, ways[1])):
            r = sub(part)
            if r.width() < 4 or r.height() < 4:
                continue
            down = enabled and bool(option.activeSubControls & part) and bool(option.state & _S.State_Sunken)
            self._bevel(painter, r, pal, down, pal.brush(_R.Button), outline=False, depth=2)
            self._arrow(painter, r.translated(1, 1) if down else r, pal.color(QPalette.ColorGroup.Active if enabled else QPalette.ColorGroup.Disabled, _R.ButtonText), way, 3)
        if enabled:
            r = sub(SC.SC_ScrollBarSlider)
            hover = bool(option.activeSubControls & SC.SC_ScrollBarSlider)
            self._bevel(painter, r, pal, False, self._face(pal, False, hover, False), outline=False, depth=2)

    # ---- measures

    def sizeFromContents(self, element, option, size, widget=None):                    # noqa: N802
        return menu_size.grow(element, option, super().sizeFromContents(element, option, size, widget))

    def pixelMetric(self, metric, option=None, widget=None):                           # noqa: N802
        PM = QStyle.PixelMetric
        if metric in (PM.PM_ButtonShiftHorizontal, PM.PM_ButtonShiftVertical):
            return 1                                                           # the mechanical press: what is on the key moves with it
        if metric == PM.PM_ScrollBarExtent:
            return SCROLL
        if metric in (PM.PM_IndicatorWidth, PM.PM_IndicatorHeight, PM.PM_ExclusiveIndicatorWidth, PM.PM_ExclusiveIndicatorHeight):
            return CHECK
        if metric == PM.PM_DefaultFrameWidth and _name(widget) in ("card", "cell"):
            return 2 if _name(widget) == "cell" else 1          # the widths the screens were laid out with
        return super().pixelMetric(metric, option, widget)

    def polish(self, target):
        super().polish(target)
        if isinstance(target, QFrame) and target.objectName() in SURFACES:
            shape = QFrame.Shape.StyledPanel
            if target.frameShape() != shape:
                if target.property("kasaShape") is None:
                    target.setProperty("kasaShape", target.frameShape().value)          # put back when the theme is taken off
                target.setFrameShape(shape)                                    # so that Qt asks the style to draw it
        if isinstance(target, (QPushButton, QToolButton, QComboBox)):
            target.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def unpolish(self, target):
        if isinstance(target, QFrame) and target.property("kasaShape") is not None:
            target.setFrameShape(QFrame.Shape(target.property("kasaShape")))
            target.setProperty("kasaShape", None)
        super().unpolish(target)
