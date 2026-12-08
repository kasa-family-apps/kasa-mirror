# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The phone's apps for an agent: what its launcher offers, and starting one of them. Every call goes over that phone's own connection (its serial), so several phones never mix.
Only an app that is in the list can be started, by its package name; nothing else of the request reaches the phone."""
from __future__ import annotations

import json
import re
import shlex

from ...host import agent_wire as wire
from . import guards
from .registry import command

SAFE = re.compile(r"[A-Za-z0-9_.$]+")


def apps_of(link) -> list[dict]:
    text = link.app_list()
    if text is None:
        raise KeyError("apps_unavailable")
    return sorted(json.loads(text), key=lambda a: (a["name"].casefold(), a["package"]))


@command("phone.apps", "phone_view", "The apps this phone can start (name and package). query: only those whose name or package contains it.",
         {"serial": "string", "query": "string?", "offset": "integer?"}, gui=False)
def phone_apps(call, a):
    found = apps_of(call.phone(str(a["serial"])))
    q = str(a.get("query") or "").casefold()
    found = [x for x in found if q in x["name"].casefold() or q in x["package"].casefold()]
    start = max(0, int(a.get("offset", 0) or 0))
    out = {"apps": [{"name": x["name"], "package": x["package"]} for x in found[start:start + 120]], "total": len(found)}
    if start + 120 < len(found):
        out["next_offset"] = start + 120
    return out


@command("phone.open_app", "phone_input", "Start an app on this phone by its package name (see phone.apps).", {"serial": "string", "package": "string"}, gui=False)
def phone_open_app(call, a):
    serial = str(a["serial"])
    link = call.phone(serial)
    left = guards.phone_paused(serial)
    if left:
        raise PermissionError(f"{wire.PAUSED}:{left:.1f}")
    app = next((x for x in apps_of(link) if x["package"] == str(a["package"])), None)
    if app is None or not SAFE.fullmatch(app["package"]) or not SAFE.fullmatch(app["activity"]):
        raise KeyError("no_such_app")
    said = link.shell_result(["am", "start", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", "-n", shlex.quote(f"{app['package']}/{app['activity']}")], timeout=15)
    if "Error" in said:
        raise KeyError("app_did_not_start")
    return {"started": app["package"], "name": app["name"]}
