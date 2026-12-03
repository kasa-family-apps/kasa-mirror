# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Clean source export for a public repository:  python tools/export_source.py [--out DIR] [--check-only]

What it does
  - takes ONLY files that match the allow list below (from git's own list of tracked / not-ignored files, so ignored files such as keys, builds,
    recordings or private documents can never come along),
  - puts the English public documents of public/ at the root of the export (public/README.md -> README.md, public/docs/... -> docs/...),
  - reads every text file of the result and stops when it finds something that must never be published (secrets, personal paths, private names,
    e-mail addresses other than the approved ones, device serial numbers, ...),
  - writes the tree to --out (default: public-export/, ignored by git) and a SHA-256 list next to it. Nothing is pushed, uploaded or committed,
    and the local git history is not read or changed.
Exit code 1 = findings (nothing is written). 'Warnings' (placeholders the owner still has to fill) do not stop the export."""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- the allow list: a file is exported only when one of these matches (paths use /)
ALLOW_PREFIX = ("kasamirror/", "server/src/", "packaging/", "tools/", "licenses/")
ALLOW_FILES = {"LICENSE", "THIRD_PARTY_NOTICES.md", "requirements.txt", "requirements-dev.txt", "requirements-build.txt", ".gitattributes", "server/build.ps1",
               "docs/privacy-site/index.html"}  # .gitignore comes from public/; the privacy page is the output of tools/build_privacy_page.py
# inside the allowed folders, still never:
DENY_PARTS = ("__pycache__/",)
DENY_SUFFIX = (".pyc", ".exe", ".dll", ".jar", ".zip", ".msix", ".apk", ".pfx", ".p12", ".pem", ".key", ".snk", ".keystore", ".jks", ".log", ".lnk",
               ".mp4", ".wav", ".aac", ".mp3", ".webm", ".db", ".sqlite")
# tools/*.png are the owner's real-device screens: never exported even if somebody tracked one
DENY_TOOLS_IMAGES = re.compile(r"^tools/.*\.(png|jpe?g|bmp|gif)$")
TEXT_SUFFIX = {".py", ".java", ".ps1", ".iss", ".spec", ".sh", ".md", ".txt", ".json", ".yml", ".yaml", ".xml", ".svg", ".html", ".isl", ".gitignore",
               ".gitattributes", ".toml", ".cfg", ".ini", ""}
ALLOWED_EMAILS = {"kasafamilyapps@gmail.com"}  # the approved public contact; any other address stops the export

# --- things that must not appear in any exported text file (pattern, why)
FORBIDDEN = [
    (r"[A-Za-z]:\\Users\\", "a Windows user folder path"),
    (r"[A-Za-z]:\\Kasa", "a local project path"),
    (r"-----BEGIN [A-Z ]*(PRIVATE KEY|CERTIFICATE|PGP)", "key or certificate material"),
    (r"\bgh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|\bAKIA[0-9A-Z]{16}\b|xox[abp]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}", "an access token"),
    (r"(?i)\b(password|passwd|secret|api[_-]?key|token)\b\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']", "a literal password / secret / token"),
    (r"docs/media/videos", "a link to a promotional video (the showcase uses animated WebP files)"),
]
# Personal terms (the owner's PC user name, workspace and device names, private mail addresses ...) are NOT written in this public file: they are read from
# .export-private-terms (one regular expression per line, "#" starts a comment), a local file that git ignores and the export never copies.
PRIVATE_TERMS = ROOT / ".export-private-terms"
# Two texts of the program that look like an e-mail address and are none (a Windows function named with its library, a made-up address inside a test link). Each is taken out of
# the line only in the one file named here and only when it is written exactly so; whatever else stands on that line, and the same text anywhere else, is checked as before.
NOT_ADDRESSES = {
    "packaging/uninstall_data.iss": ("external 'GetFileAttributesW@kernel32.dll stdcall';",),
    "tools/adbsecuritytest.py": ('"https://user@dl.google.com/android/repository/a.zip"',),
}
# warnings: not secrets, but the owner must fill or confirm them before publishing
PLACEHOLDERS = [r"OWNER/REPOSITORY", r"\[OWNER", r"TODO-OWNER", r"<publisher name"]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# an e-mail-shaped thing that is not an address: Android / Qt / git trailers, noreply addresses and example domains
EMAIL_OK_DOMAINS = ("example.com", "example.org", "users.noreply.github.com", "anthropic.com")


def git_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def allowed(p: str) -> bool:
    if p in ALLOW_FILES:
        return True
    if not p.startswith(ALLOW_PREFIX):
        return False
    low = p.lower()
    return not (any(d in p for d in DENY_PARTS) or low.endswith(DENY_SUFFIX) or DENY_TOOLS_IMAGES.match(low))


def selection() -> dict[str, Path]:
    """export path -> source file"""
    chosen = {p: ROOT / p for p in git_files() if allowed(p) and (ROOT / p).is_file()}
    pub = ROOT / "public"
    if pub.is_dir():
        for f in sorted(pub.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                rel = f.relative_to(pub).as_posix()
                if not showcase_allowed(rel):
                    continue
                chosen[rel] = f
    return chosen


# Owner decision (02.12.2026): the GitHub showcase uses animated WebP files, never promotional videos. A video file or a folder of videos under public/ is
# never exported (the old MP4 files are kept in the private archive, outside the repository), and a text that links to one stops the export.
SHOWCASE_VIDEO_SUFFIX = (".mp4", ".webm", ".mov", ".mkv", ".avi", ".gif")


def showcase_allowed(rel: str) -> bool:
    low = rel.lower()
    return not (low.startswith("docs/media/videos/") or low.endswith(SHOWCASE_VIDEO_SUFFIX))


def is_text(path: str) -> bool:
    name = Path(path).name
    return Path(path).suffix.lower() in TEXT_SUFFIX or name in (".gitignore", ".gitattributes")


def scan(chosen: dict[str, Path]):
    findings, warnings = [], []
    rules = [(re.compile(p), why) for p, why in FORBIDDEN]
    if PRIVATE_TERMS.is_file():
        rules += [(re.compile(t.strip(), re.I), "a private term (.export-private-terms)") for t in PRIVATE_TERMS.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    for rel, src in chosen.items():
        if not is_text(rel):
            continue
        text = src.read_text(encoding="utf-8-sig", errors="replace")
        if rel == "tools/export_source.py" or rel.startswith("licenses/"):
            continue  # this file spells the patterns out
        for i, line in enumerate(text.splitlines(), 1):
            for rx, why in rules:
                if rx.search(line):
                    findings.append(f"{rel}:{i}: {why}")
            searched = line
            for fragment in NOT_ADDRESSES.get(rel, ()):
                searched = searched.replace(fragment, "")
            for m in EMAIL.finditer(searched):
                addr = m.group(0).lower()
                if addr not in ALLOWED_EMAILS and not addr.endswith(EMAIL_OK_DOMAINS) and "@" in addr and not re.match(r"^[\w.-]+@\d", addr):
                    findings.append(f"{rel}:{i}: e-mail address {addr} is not on the approved list")
            for ph in PLACEHOLDERS:
                if re.search(ph, line):
                    warnings.append(f"{rel}:{i}: placeholder to fill before publishing: {line.strip()[:70]}")
    return findings, warnings


def main(argv: list[str]) -> int:
    out = ROOT / "public-export"
    if "--out" in argv:
        out = Path(argv[argv.index("--out") + 1]).resolve()
    if not PRIVATE_TERMS.is_file() and "--no-private-terms" not in argv:
        print("STOP: .export-private-terms is missing (the local list of personal terms to refuse); create it or pass --no-private-terms knowingly")
        return 1
    chosen = selection()
    # a public README must exist and the root README.md of this folder is a private document and must not be what is exported
    if "README.md" not in chosen or chosen["README.md"].parent.name != "public":
        print("STOP: public/README.md is missing (the root README.md of this folder is a private document and is never exported)")
        return 1
    findings, warnings = scan(chosen)
    print(f"selected {len(chosen)} files; {len(findings)} findings, {len(warnings)} placeholders to fill")
    for f in findings[:80]:
        print("FINDING ", f)
    for w in warnings[:20]:
        print("WARNING ", w)
    if findings:
        print("Nothing written.")
        return 1
    if "--check-only" in argv:
        return 0
    if out.exists():
        if ROOT not in out.parents and out != ROOT / "public-export":
            print("STOP: --out must be a new folder or the default public-export/ (it is emptied first)")
            return 1
        shutil.rmtree(out)
    lines = []
    for rel, src in sorted(chosen.items()):
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        lines.append(f"{hashlib.sha256(dst.read_bytes()).hexdigest()}  {rel}")
    (out.parent / (out.name + "-SHA256.txt")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"written: {out}  (list: {out.name}-SHA256.txt)  nothing pushed, nothing committed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
