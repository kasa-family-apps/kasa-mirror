# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The program's own windows as an agent sees and uses them: a list of windows, the controls of a window as a tree (id, name, role, state, what can be done), the menus, and
the actions (press, choose, type, key). Everything is done through Qt inside the program: no real mouse, no real keyboard, no window brought to the front, and it works the
same for a window behind others or minimized."""
from __future__ import annotations

from shiboken6 import isValid
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QAbstractScrollArea, QComboBox, QLineEdit, QMenu, QMenuBar, QTabBar, QToolButton, QWidget)

from ...ports import menu_sink
from . import guards, synth
from ...host import agent_wire as wire
from .registry import command

NODE_LIMIT = 600
ITEM_LIMIT = 300


def _action_of(w) -> "QAction | None":
    return w.defaultAction() if isinstance(w, QToolButton) else None


def _action_id(w) -> str:
    """The fixed English id of a control that stands for one of the program's actions (the same in every language)."""
    act = _action_of(w)
    return act.objectName() if act is not None else ""


def _name(w: QWidget) -> str:
    n = w.accessibleName()
    if n:
        return n
    t = getattr(w, "text", None)
    if callable(t):
        try:
            v = t()
            if isinstance(v, str) and v:
                return v.replace("&", "")
        except Exception:                                                   # noqa: BLE001
            pass
    act = _action_of(w)
    return (act.text().replace("&", "") if act is not None else "") or w.toolTip() or ""


def _role(w) -> str:
    if isinstance(w, QMenuBar):
        return "menubar"
    if isinstance(w, QAbstractButton):
        return "checkbox" if w.isCheckable() else "button"
    if isinstance(w, QComboBox):
        return "combobox"
    if isinstance(w, QLineEdit):
        return "textbox"
    if isinstance(w, QTabBar):
        return "tabs"
    if isinstance(w, QAbstractItemView):
        return "list"
    return "widget"


def _interesting(w) -> bool:
    return isinstance(w, (QAbstractButton, QComboBox, QLineEdit, QTabBar, QAbstractItemView, QMenuBar))


def _node(call, w: QWidget, top: QWidget) -> dict:
    p = w.mapTo(top, QPoint(0, 0))
    role = _role(w)
    d = {"ref": call.s.ref_for(w), "role": role, "name": _name(w), "class": type(w).__name__, "object": w.objectName(), "enabled": w.isEnabled(),
         "rect": [p.x(), p.y(), w.width(), w.height()]}
    ident = _action_id(w)
    if ident:
        d["id"] = ident
    if role in ("button", "checkbox"):
        d["actions"] = ["click"]
        if w.isCheckable():
            d["checked"] = w.isChecked()
    elif role == "combobox":
        d["actions"] = ["select"]
        d["items"] = [w.itemText(i) for i in range(w.count())]
        d["current"] = w.currentIndex()
    elif role == "textbox":
        d["actions"] = ["type"]
        d["value"] = "" if w.echoMode() != QLineEdit.EchoMode.Normal else w.text()
    elif role == "tabs":
        d["actions"] = ["select"]
        d["items"] = [w.tabText(i) for i in range(w.count())]
        d["current"] = w.currentIndex()
    elif role == "list":
        d["actions"] = ["items", "context"]
    if isinstance(w, QToolButton) and w.menu() is not None:          # a button that opens a menu: its entries are readable and can be chosen
        w.menu().aboutToShow.emit()
        d["menu"] = _menu_items(call, w.menu())
    return d


@command("agent.windows", "read", "List the open windows of the program (id, title, state).")
def windows(call, a):
    out = []
    for w in call.windows():
        out.append({"id": call.s.win_id(w), "title": w.windowTitle(), "class": type(w).__name__, "object": w.objectName(), "minimized": w.isMinimized(),
                    "active": w.isActiveWindow(), "modal": w.isModal(), "rect": [w.x(), w.y(), w.width(), w.height()], "paused_s": round(guards.paused_for(w), 2)})
    return {"windows": out}


@command("ui.tree", "read", "The controls of one window as a tree.", {"window": "string"})
def tree(call, a):
    w = call.window(a["window"])
    call.touch(w)
    nodes = [_node(call, c, w) for c in [w] + w.findChildren(QWidget) if c.isVisibleTo(w) and _interesting(c)][:NODE_LIMIT]
    inter = [n for n in nodes if n["role"] != "menubar"]
    unnamed = [n for n in inter if not n["name"]]
    return {"window": a["window"], "title": w.windowTitle(), "nodes": nodes, "coverage": {"controls": len(inter), "named": len(inter) - len(unnamed), "unnamed": len(unnamed)}}


def _menu_items(call, menu: QMenu, depth=0) -> list:
    out = []
    for act in menu.actions():
        if act.isSeparator():
            continue
        item = {"ref": call.s.ref_for(act), "text": act.text().replace("&", ""), "enabled": act.isEnabled(), "checkable": act.isCheckable(), "checked": act.isChecked(),
                "shortcut": act.shortcut().toString()}
        if act.objectName():
            item["id"] = act.objectName()
        if act.menu() is not None and depth < 3:
            item["children"] = _menu_items(call, act.menu(), depth + 1)
        out.append(item)
    return out


@command("ui.menu", "read", "The menus of one window and their entries.", {"window": "string"})
def menu(call, a):
    w = call.window(a["window"])
    call.touch(w)
    bar = w.menuBar() if hasattr(w, "menuBar") else w.findChild(QMenuBar)
    if bar is None:
        return {"menus": []}
    out = []
    for act in bar.actions():
        m = act.menu()
        if m is None:
            continue
        m.aboutToShow.emit()                                              # the refresh a person opening the menu causes (no menu is shown)
        out.append({"title": act.text().replace("&", ""), "items": _menu_items(call, m)})
    return {"menus": out}


def _phone_free(call, widget) -> None:
    """A click or a key on the picture of a phone is touch or typing on that phone: a person busy on it comes first."""
    serial = call.host.serial_of(widget) if widget is not None else None
    left = guards.phone_paused(serial) if serial is not None else 0
    if left:
        raise PermissionError(f"{wire.PAUSED}:{left:.1f}")


def _guard_widget(call, w) -> None:
    call.scoped(w)
    guards.refuse_if_paused(w)


@command("ui.click", "ui", "Press a button (or a switch) by its ref.", {"ref": "string"})
def click(call, a):
    w = call.s.obj_of(a["ref"])
    if not isinstance(w, QAbstractButton):
        raise PermissionError(wire.REFUSED)
    if not w.isEnabled():
        raise PermissionError("disabled")
    _guard_widget(call, w)
    call.touch(w)
    guards.deferred(w.click)
    return {"dispatched": True, "name": _name(w)}


@command("ui.trigger", "ui", "Choose a menu entry by its ref.", {"ref": "string"})
def trigger(call, a):
    act = call.s.obj_of(a["ref"])
    if not isinstance(act, QAction):
        raise PermissionError(wire.REFUSED)
    if not act.isEnabled():
        raise PermissionError("disabled")
    owner = act.parent()
    while isinstance(owner, QMenu) and owner.parentWidget() is not None:          # an entry of a menu: the window that menu belongs to
        owner = owner.parentWidget()
    top = owner.window() if isinstance(owner, QWidget) else call.host.main_window()
    call.scoped(top)
    guards.refuse_if_paused(top)
    call.touch(top)
    guards.deferred(act.trigger)
    return {"dispatched": True, "text": act.text().replace("&", "")}


@command("ui.select", "ui", "Choose an entry of a drop-down list or a tab bar.", {"ref": "string", "index": "integer"})
def select(call, a):
    w = call.s.obj_of(a["ref"])
    i = int(a["index"])
    _guard_widget(call, w)
    call.touch(w)
    if isinstance(w, QComboBox):
        def go():
            w.setCurrentIndex(i)
            w.activated.emit(i)
        guards.deferred(go)
    elif isinstance(w, QTabBar):
        guards.deferred(lambda: w.setCurrentIndex(i))
    else:
        raise PermissionError(wire.REFUSED)
    return {"dispatched": True}


@command("ui.type", "ui", "Type text into a text box (it is replaced).", {"ref": "string", "text": "string"})
def type_text(call, a):
    w = call.s.obj_of(a["ref"])
    if not isinstance(w, QLineEdit):
        raise PermissionError(wire.REFUSED)
    _guard_widget(call, w)
    call.touch(w)
    text = str(a["text"])
    guards.deferred(lambda: (w.clear(), synth.type_text(w, text)))
    return {"dispatched": True}


@command("ui.key", "ui", "Press a key in a window (mods: any of Ctrl, Alt, Shift).", {"window": "string", "key": "string", "mods": "string?"})
def key(call, a):
    w = call.window(a["window"])
    k, mods = str(a["key"]), str(a.get("mods", ""))
    qk = getattr(Qt.Key, "Key_" + k, None)
    if qk is None:
        raise PermissionError(wire.REFUSED)
    mod = Qt.KeyboardModifier.NoModifier
    if "Ctrl" in mods:
        mod |= Qt.KeyboardModifier.ControlModifier
    if "Alt" in mods:
        mod |= Qt.KeyboardModifier.AltModifier
    if "Shift" in mods:
        mod |= Qt.KeyboardModifier.ShiftModifier
    guards.refuse_if_paused(w)
    _phone_free(call, w.focusWidget() or w)
    call.touch(w)
    guards.deferred(lambda: synth.key_click(w.focusWidget() or w, qk, mod, synth.key_text(qk, mod)))
    return {"dispatched": True}


@command("ui.click_xy", "ui", "Click a point of a window (its own coordinates), as a last resort when a control has no name.", {"window": "string", "x": "integer", "y": "integer"})
def click_xy(call, a):
    w = call.window(a["window"])
    pt = QPoint(int(a["x"]), int(a["y"]))
    target = w.childAt(pt) or w
    if isinstance(target, QAbstractButton):
        _guard_widget(call, target)
    guards.refuse_if_paused(w)
    _phone_free(call, target)
    call.touch(w)
    local = target.mapFrom(w, pt)
    guards.deferred(lambda: synth.mouse_click(target, local))
    return {"dispatched": True, "target": type(target).__name__, "name": _name(target)}


def _view(call, ref):
    """A list or table of the program."""
    w = call.s.obj_of(ref)
    if not isinstance(w, QAbstractItemView):
        raise PermissionError(wire.REFUSED)
    call.scoped(w)
    return w


@command("ui.items", "ui", "The rows of a list or table.", {"ref": "string", "offset": "integer?"})
def items(call, a):
    w = _view(call, a["ref"])
    first = max(0, int(a.get("offset", 0) or 0))
    call.touch(w)
    model = w.model()
    rows = []
    if model is not None:
        for r in range(first, min(model.rowCount(w.rootIndex()), first + ITEM_LIMIT)):
            idx = model.index(r, 0, w.rootIndex())
            row = {"row": r, "text": str(model.data(idx) or "")}
            if w.selectionModel() is not None and w.selectionModel().isSelected(idx):
                row["selected"] = True
            rows.append(row)
    return {"rows": rows, "total": model.rowCount(w.rootIndex()) if model is not None else 0}


@command("ui.item", "ui", "Select or open (double-click) one row of a list or table.", {"ref": "string", "row": "integer", "open": "boolean?"})
def item(call, a):
    w = _view(call, a["ref"])
    guards.refuse_if_paused(w)
    call.touch(w)
    model = w.model()
    idx = model.index(int(a["row"]), 0, w.rootIndex())
    if not idx.isValid():
        raise KeyError("no_such_row")

    def go():
        w.setCurrentIndex(idx)
        if a.get("open"):
            w.activated.emit(idx)
            w.doubleClicked.emit(idx)
    guards.deferred(go)
    return {"dispatched": True}


@command("window.state", "read", "State of one window.", {"window": "string"})
def state(call, a):
    w = call.window(a["window"])
    return {"minimized": w.isMinimized(), "visible": w.isVisible(), "active": w.isActiveWindow(), "paused_s": round(guards.paused_for(w), 2)}


@command("ui.context", "ui", "Open the right-click menu of a list (of a row, or of the empty space when no row is given); then read it with ui.popup.", {"ref": "string", "row": "integer?"})
def context(call, a):
    w = _view(call, a["ref"])
    guards.refuse_if_paused(w)
    call.touch(w)
    pos = QPoint(w.viewport().width() // 2, w.viewport().height() - 4)
    if a.get("row") is not None:
        idx = w.model().index(int(a["row"]), 0, w.rootIndex())
        if not idx.isValid():
            raise KeyError("no_such_row")
        w.setCurrentIndex(idx)
        pos = w.visualRect(idx).center()

    def open_menu():
        menu_sink.active = True                                   # the menu this opens is kept, not drawn (ports.run_menu)
        try:
            w.customContextMenuRequested.emit(pos)
        finally:
            menu_sink.active = False
    guards.deferred(open_menu)
    return {"dispatched": True}


@command("ui.popup", "ui", "The menu that the last ui.context opened (not drawn; choose an entry with ui.trigger).")
def popup(call, a):
    m = menu_sink.menu
    if m is None or not isValid(m) or m.parentWidget() is None or m.parentWidget().window() not in call.windows():
        return {"menu": None}
    m.aboutToShow.emit()
    return {"menu": _menu_items(call, m)}


@command("ui.scroll", "ui", "Scroll a list, text or page of a window by a number of steps (negative: up).", {"ref": "string", "steps": "integer", "horizontal": "boolean?"})
def scroll(call, a):
    w = call.s.obj_of(a["ref"])
    if not isinstance(w, QAbstractScrollArea):
        raise PermissionError(wire.REFUSED)
    call.scoped(w)
    bar = w.horizontalScrollBar() if a.get("horizontal") else w.verticalScrollBar()
    bar.setValue(bar.value() + int(a["steps"]) * bar.singleStep() * 3)
    return {"value": bar.value(), "max": bar.maximum()}


@command("window.set", "ui", "Minimize, restore, maximize, move, resize or close a window (closing the main window ends the program; the next command starts it again).",
         {"window": "string", "op": "string", "x": "integer?", "y": "integer?", "w": "integer?", "h": "integer?"})
def window_set(call, a):
    w = call.window(a["window"])
    op = str(a["op"])
    call.touch(w)
    if op == "minimize":
        w.showMinimized()
    elif op == "restore":
        guards.deferred(w.showNormal)
    elif op == "maximize":
        guards.deferred(w.showMaximized)
    elif op == "move":
        w.move(int(a["x"]), int(a["y"]))
    elif op == "resize":
        w.resize(int(a["w"]), int(a["h"]))
    elif op == "close":
        guards.deferred(w.close)
    else:
        raise PermissionError(wire.REFUSED)
    return {"done": op}
