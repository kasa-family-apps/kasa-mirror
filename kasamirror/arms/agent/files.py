# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""This computer's folders for an agent, no further than the program's own file window takes a person: list a folder, open it in one side of the file window, and answer the
folder or file chooser a function of the program is about to open. Nothing is read, written, copied or deleted here."""
from __future__ import annotations

import os

from . import guards
from ...host import agent_wire as wire
from .registry import command

LIMIT = 300


@command("files.list", "read", "List one folder of this computer (names, sizes, kinds).", {"path": "string", "offset": "integer?"}, gui=False)
def files_list(call, a):
    real = os.path.realpath(str(a["path"]))
    names = sorted(os.listdir(real))
    first = max(0, int(a.get("offset", 0) or 0))
    entries = []
    for name in names[first:first + LIMIT]:
        full = os.path.join(real, name)
        try:
            st = os.stat(full)
            entries.append({"name": name, "dir": os.path.isdir(full), "bytes": 0 if os.path.isdir(full) else st.st_size})
        except OSError:
            continue
    return {"path": real, "entries": entries, "total": len(names)}


@command("files.answer_dialog", "ui", "Prepare the answer of the next file or folder chooser the program opens for you (give it before the click that opens it).", {"path": "string"})
def answer_dialog(call, a):
    guards.Guard.dialog_answer = os.path.realpath(str(a["path"]))
    return {"prepared": guards.Guard.dialog_answer}


@command("files.goto", "ui", "Open a folder in one side of the file window: give the ref of that side's list and the folder.", {"ref": "string", "path": "string"})
def goto(call, a):
    view = call.s.obj_of(a["ref"])
    call.scoped(view)
    pane = view
    while pane is not None and not hasattr(pane, "show_folder"):
        pane = pane.parentWidget()
    if pane is None:
        raise PermissionError(wire.REFUSED)
    path = str(a["path"])
    guards.deferred(lambda: pane.show_folder(path))
    return {"dispatched": True, "path": path}
