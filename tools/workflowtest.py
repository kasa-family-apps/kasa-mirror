# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The rules of the GitHub build workflow, checked from its text:  python tools/workflowtest.py
It must start only by hand, hold no secret and no write permission, publish nothing, use actions pinned to a full commit hash, run the phone-free checks before the Setup is
built and stop on a failure; only the one known open check may be allowed to fail, and it is named. Deliberately broken copies of the workflow must be caught. This does NOT
run the workflow (that costs Actions minutes and needs the owner's decision); whether the real runner builds the Setup is NOT RUN here."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import nophone  # noqa: E402

WORKFLOW = next(p for p in (ROOT / ".github" / "workflows" / "build-setup.yml", ROOT / "public" / ".github" / "workflows" / "build-setup.yml") if p.is_file())      # in the public repository it sits at the root, here under public/
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def triggers(text: str) -> set[str]:
    found, inside = set(), False
    for line in text.splitlines():
        if re.match(r"^on:\s*$", line):
            inside = True
            continue
        if inside:
            if re.match(r"^\S", line):
                break
            m = re.match(r"^  ([A-Za-z_]+):", line)
            if m:
                found.add(m.group(1))
    return found


def findings(text: str) -> list[str]:
    """What is wrong with a workflow text (an empty list = it follows the rules)."""
    bad = []
    if triggers(text) != {"workflow_dispatch"}:
        bad.append(f"triggers are {sorted(triggers(text))}, only workflow_dispatch (by hand) is allowed")
    perm = re.search(r"^permissions:\s*\n((?:  .*\n)+)", text, re.M)
    if not perm or perm.group(1).strip() != "contents: read":
        bad.append("top-level permissions must be exactly 'contents: read'")
    if re.search(r":\s*write\b", text) or "id-token" in text:
        bad.append("a write or id-token permission")
    for m in re.finditer(r"^\s*(?:-\s*)?uses:\s*(\S+)", text, re.M):
        ref = m.group(1)
        if not ref.startswith("./") and not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref):
            bad.append(f"action not pinned to a full commit hash: {ref}")
    if re.search(r"secrets\.|GITHUB_TOKEN|\bgh\s+release\b|\bgh\s+api\b|git\s+push|git\s+tag|action-gh-release|release-action|create-release|upload-release-asset|softprops|ncipollo", text):
        bad.append("a secret, a token, or a step that could publish (release, push, tag)")
    gate, setup, upload = text.find("tools/nophone.py --ci"), text.find("build_installer.ps1"), text.find("actions/upload-artifact@")
    if not (0 < gate < setup < upload):
        bad.append("order must be: phone-free checks, then the Setup build, then the artifact")
    allowed = [m.start() for m in re.finditer(r"continue-on-error:\s*true", text)]
    privacy = text.find("python tools/privacytest.py")
    if len(allowed) != 1 or privacy < 0 or not (text.rfind("- name:", 0, allowed[0]) < allowed[0] < privacy):
        bad.append("exactly one step may be allowed to fail and it must be the named privacytest step")
    for needed in ("build-ffmpeg.ps1", "server\\build.ps1", "installercheck.py --compile", "SHA256", "if-no-files-found: error", "timeout-minutes", "persist-credentials: false", "retention-days: 7"):
        if needed not in text:
            bad.append(f"missing: {needed}")
    sign = re.search(r"if: \$\{\{ inputs\.sign \}\}.*?exit 1", text, re.S)
    if not sign or "not set up" not in sign.group(0):
        bad.append("the signing choice must stop the run with an explanation until signing exists")
    if re.search(r"(?m)^\s*if:.*(always\(\)|failure\(\))", text):
        bad.append("a step that runs after a failure could hide it (always()/failure())")
    return bad


text = WORKFLOW.read_text(encoding="utf-8")
found = findings(text)
check("the workflow follows every rule (by hand only, read-only, no secret, nothing published, pinned actions, checks before the Setup, one named allowed failure)", not found, str(found))
check("it has no trigger but 'workflow_dispatch' (nothing starts by itself when someone pushes)", triggers(text) == {"workflow_dispatch"})
gate = set(nophone.CI_GATE)
check("the gate list is phone-free: every name exists, is on the phone-free list and is not a phone test", all((ROOT / "tools" / f"{n}.py").is_file() and n in nophone.PHONE_FREE and n not in nophone.NEEDS_PHONE for n in gate))
check("the known open privacy check is not in the gate (it is shown as a named warning instead), and the Setup checks that matter are", "privacytest" not in gate and {"licensetest", "installercheck", "languagetest", "architecture_check", "ffmpegtest", "wirelesstest"} <= gate)
check("a phone test is never in the phone-free list", not (set(nophone.PHONE_FREE) & set(nophone.NEEDS_PHONE)))
check("the build needs the pinned build packages and the helper files exist", (ROOT / "requirements-build.txt").is_file() and (ROOT / "packaging" / "ffmpeg" / "build-ffmpeg.ps1").is_file() and (ROOT / "server" / "build.ps1").is_file())

BROKEN = {
    "a push trigger": lambda t: t.replace("on:\n  workflow_dispatch:", "on:\n  push:\n  workflow_dispatch:", 1),
    "a nightly schedule": lambda t: t.replace("on:\n  workflow_dispatch:", "on:\n  schedule:\n    - cron: '0 3 * * *'\n  workflow_dispatch:", 1),
    "a pull-request trigger": lambda t: t.replace("on:\n  workflow_dispatch:", "on:\n  pull_request:\n  workflow_dispatch:", 1),
    "a write permission": lambda t: t.replace("permissions:\n  contents: read", "permissions:\n  contents: write", 1),
    "an action that is only tagged, not pinned": lambda t: re.sub(r"(actions/checkout)@[0-9a-f]{40} # v[\d.]+", r"\1@v4", t, count=1),
    "a secret": lambda t: t.replace("PYTHONIOENCODING: utf-8", "PYTHONIOENCODING: utf-8\n  TOKEN: ${{ secrets.SIGNING_PASSWORD }}", 1),
    "a Release step": lambda t: t + "\n      - name: Publish\n        run: gh release create v1 build/installer/KASA-Mirror-Setup.exe\n",
    "the checks removed": lambda t: t.replace("python tools/nophone.py --ci", "echo skipped", 1),
    "a second step allowed to fail": lambda t: t.replace("run: python tools/nophone.py --ci", "continue-on-error: true\n        run: python tools/nophone.py --ci", 1),
    "a step that runs after failures": lambda t: t.replace("      - name: Checksum\n", "      - name: Checksum\n        if: always()\n", 1),
    "the signing choice silently ignored": lambda t: t.replace("exit 1", "exit 0", 1),
    "the artifact allowed to be empty": lambda t: t.replace("if-no-files-found: error", "if-no-files-found: ignore", 1),
}
for what, mutate in BROKEN.items():
    broken = mutate(text)
    check(f"broken on purpose is caught: {what}", broken != text and bool(findings(broken)))

print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
