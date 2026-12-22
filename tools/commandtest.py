# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The `kasamirror` command from a shell:  python tools/commandtest.py   (no phone, no window)
What an agent writes in PowerShell 5, PowerShell 7 or cmd arrives in the program letter for letter, and nothing in it is run by Windows. The real command (packaging/command/kasamirror.cs) is
compiled and used; in place of KASA Mirror.exe stands a small program that starts this file, which reads the command line with the program's own reader (agent_client.json_argument)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "packaging" / "command")]
from kasamirror.agent_client import command_line, json_argument  # noqa: E402

if "--agent" in sys.argv:                                    # started as the program: say what arrived
    given = sys.argv[sys.argv.index("--agent") + 1:]
    print(json.dumps({"cmd": given[0], "args": json_argument(given[1], command_line()), "in": sys.stdin.read()}))
    print("to the error stream", file=sys.stderr)
    sys.exit(7)

from build_command import CSC, build  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail and not ok else ""), flush=True)
    if not ok:
        fails.append(name)


home = Path(tempfile.mkdtemp(prefix="kasa command "))        # (a folder with a space, as the installed one)
(home / "bin").mkdir()
command = shutil.copy(build(home / "work", "1.2.3"), home / "bin")
stand = home / "stand.cs"                                     # KASA Mirror.exe for this test: the same hand-over, to Python and this file
source = (ROOT / "packaging/command/kasamirror.cs").read_text(encoding="utf-8")
source = source.replace(r'Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"..\KASA Mirror.exe"))', f'@"{sys.executable}"')
source = source.replace('"\\"" + Rest(', f'"\\" -X utf8 \\"" + @"{Path(__file__).resolve()}" + "\\"" + Rest(')
stand.write_text(source, encoding="utf-8")
subprocess.run([str(CSC), "/nologo", "/target:exe", "/platform:x64", "/codepage:65001", f"/out:{home / 'KASA Mirror.exe'}", str(stand)], check=True)

marker = home / "injected.txt"
TEXTS = ["hello", "a & b", f"x & echo no> \"{marker}\"", "a|b", "1 < 2 > 0", "^caret^ ^& &&", "50% off %PATH% %1", "!bang!", 'say "hi" now', '"', "back\\slash \\", 'C:\\dir\\ "q\\"', "it's 'fine'",
         "two  spaces ", "(a) [b] {c}; d, e = f", "$env:PATH `tick @x #y ~", "ğüşiöç İı € 日本語 🙂 ✓", "line\nnext\ttab", ""]


def powershell(shell, form):
    """Every text through one PowerShell (one file of commands), with the JSON in single quotes as the guide says."""
    lines = ["$OutputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)"]
    for t in TEXTS:
        given = form({"serial": "S 1", "text": t}).replace("'", "''")
        lines.append(f"'' | & '{command}' --agent phone.text '{given}' 2>$null; \"exit $LASTEXITCODE\"")
    script = home / f"{shell}{form.__name__}.ps1"
    script.write_text("\n".join(lines), encoding="utf-8-sig")
    r = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)], capture_output=True, encoding="utf-8", errors="replace", timeout=100, cwd=home)
    return [x for x in r.stdout.splitlines() if x.strip()], r.stderr


def spaced(o):
    return json.dumps(o, ensure_ascii=False)


def tight(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


shells = [s for s in ("powershell", "pwsh") if shutil.which(s)]
check("PowerShell 5 and PowerShell 7 are both on this computer", len(shells) == 2, str(shells))
with ThreadPoolExecutor(4) as pool:
    jobs = {(s, f): pool.submit(powershell, s, f) for s in shells for f in (spaced, tight)}
for (shell, form), job in jobs.items():
    lines, err = job.result()
    got = [json.loads(x) for x in lines if x.startswith("{")]
    wrong = [(t, g["args"].get("text")) for t, g in zip(TEXTS, got) if g["args"] != {"serial": "S 1", "text": t} or g["cmd"] != "phone.text"]
    check(f"{shell}, {form.__name__} JSON: all {len(TEXTS)} texts arrive letter for letter", len(got) == len(TEXTS) and not wrong, f"{len(got)} {wrong} {lines[:4]} {err[-300:]}")
    check(f"{shell}, {form.__name__} JSON: the program's exit code comes back", lines.count("exit 7") == len(TEXTS), str(lines[:4]))
check("nothing in a text was run by Windows", not marker.exists() and not list((home / "bin").glob("*.txt")))

r = subprocess.run(f'"{command}" --agent phone.text {{"text":"a & b | c"}}', capture_output=True, encoding="utf-8", input="from the caller ş", shell=True)
got = json.loads(r.stdout) if r.stdout.strip() else {}
check("cmd: the text, standard input, output, error stream and exit code are handed over", got.get("args") == {"text": "a & b | c"} and got.get("in") == "from the caller ş" and r.stderr.strip() == "to the error stream"
      and r.returncode == 7, f"{r}")
os.remove(home / "KASA Mirror.exe")
r = subprocess.run([command, "--agent", "commands"], capture_output=True, text=True)
check("no program beside it: said in words, exit code 2", r.returncode == 2 and "could not be started" in r.stderr, str(r))
shutil.rmtree(home, ignore_errors=True)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
