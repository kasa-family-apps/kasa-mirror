# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Mutantopus rules, checked from the source (Python imports and Java imports). Exit code 1 on any violation.

Python:  arms/<a> may not import arms/<b>; arms may not import brain; host and ports import no arm and no brain;
         only the brain imports arms; a file inside an arm may not import a sibling arm's internals.
Java:    arms (security, video, control) may not import each other; platform and ports import no arm;
         only Server (the brain) imports arms.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "kasamirror"
JAVA = ROOT / "server" / "src" / "dev" / "kasamirror" / "server"
problems: list[str] = []


def py_targets(path: Path, node: ast.AST) -> list[str]:
    """Absolute dotted names a file imports (relative imports resolved), restricted to the kasamirror package."""
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
        base = parts
    else:
        base = parts[:-1]
    out = []
    if isinstance(node, ast.Import):
        out += [a.name for a in node.names if a.name.startswith("kasamirror")]
    elif isinstance(node, ast.ImportFrom):
        if node.level:
            anchor = base[: len(base) - (node.level - 1)]
            mod = ".".join(anchor + ([node.module] if node.module else []))
            names = [a.name for a in node.names]
            out.append(mod)
            out += [f"{mod}.{n}" for n in names]
        elif node.module and node.module.startswith("kasamirror"):
            out.append(node.module)
            out += [f"{node.module}.{a.name}" for a in node.names]
    return out


def layer(dotted: str) -> tuple[str, str | None]:
    p = dotted.split(".")
    if len(p) >= 3 and p[1] == "arms":
        return "arm", p[2]
    if len(p) >= 2 and p[1] in ("brain", "host", "ports"):
        return p[1], None
    return "root", None


for f in PKG.rglob("*.py"):
    mine = layer(".".join(f.relative_to(ROOT).with_suffix("").parts))
    tree = ast.parse(f.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        for target in set(py_targets(f, node)):
            kind, arm = layer(target)
            where = f"{f.relative_to(ROOT)}:{node.lineno} imports {target}"
            if mine[0] == "arm" and kind == "arm" and arm != mine[1]:
                problems.append(f"arm->arm: {where}")
            elif kind == "brain" and mine[0] not in ("brain", "root"):
                problems.append(f"imports the brain: {where}")
            elif mine[0] in ("host", "ports") and kind in ("arm", "brain"):
                problems.append(f"{mine[0]} depends on an arm/brain: {where}")
            elif kind == "arm" and mine[0] not in ("arm", "brain"):
                problems.append(f"only the brain may import an arm: {where}")

ARMS = {"security", "video", "control", "rotation", "audio", "screenshot", "awake"}
LOW = {"platform", "ports"}
for f in JAVA.rglob("*.java"):
    rel = f.relative_to(JAVA).parts
    mine = rel[0] if len(rel) > 1 else "brain"
    for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"\s*import\s+dev\.kasamirror\.server\.(\w+)", line)
        if not m:
            continue
        target = m.group(1)
        if mine in ARMS and target in ARMS and target != mine:
            problems.append(f"java arm->arm: {f.name}:{n} {line.strip()}")
        elif mine in LOW and target in ARMS:
            problems.append(f"java {mine} depends on an arm: {f.name}:{n}")
        elif mine in ARMS | LOW and target == "Server":
            problems.append(f"java imports the brain: {f.name}:{n}")

# balloons have ONE centre: the words go in through ports.balloons, and only arms/balloons draws them
for f in PKG.rglob("*.py"):
    rel = f.relative_to(PKG).as_posix()
    if rel == "ports.py" or rel.startswith("arms/balloons/"):
        continue
    for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if re.search(r"\.setToolTip\(|\.setTabToolTip\(|\bQToolTip\.", line):
            problems.append(f"balloon outside ports.balloons: {rel}:{n} {line.strip()[:90]}")

if problems:
    print("\n".join(problems))
    print(f"\n{len(problems)} violation(s)")
    sys.exit(1)
print("architecture OK: no arm imports another arm, host/ports/platform import no arm, only the brain wires arms")
