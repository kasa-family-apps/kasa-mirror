# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The privacy policy web page (GIZLILIK-WEB-01): English and Turkish only, same text as the program, no external resources, no tracking,
nothing but the language script. Run: python tools/privacypagetest.py   (builds into a temporary folder, publishes nothing)"""
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_privacy_page as bp  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


class Scan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs, self.sections, self.options = [], [], [], []
        self._h = None
        self.current = None
        self.blocks = {}

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.tags.append(tag)
        self.attrs.append((tag, d))
        if tag == "section":
            self.current = d.get("data-lang")
            self.sections.append(self.current)
            self.blocks[self.current] = []
        if tag == "option":
            self.options.append(d.get("value"))
        if self.current and tag in ("h1", "h2", "p"):
            self._h = [tag, ""]

    def handle_data(self, data):
        if self._h:
            self._h[1] += data

    def handle_endtag(self, tag):
        if self._h and tag == self._h[0]:
            self.blocks[self.current].append(self._h[1])
            self._h = None
        if tag == "section":
            self.current = None


out = Path(tempfile.mkdtemp())
(out / "index.html").write_text(bp.build(), encoding="utf-8")
text = (out / "index.html").read_text(encoding="utf-8")
s = Scan()
s.feed(text)
check("exactly two languages: English and Turkish", s.sections == ["en", "tr"] and s.options == ["en", "tr"], f"{s.sections} {s.options}")
check("no other language is present (no German etc.)", not re.search(r'data-lang="(?!en"|tr")|value="(?!en"|tr")[a-z]{2}"', text))
check("no external resource: no src/href except the e-mail link", all(not (k in ("src",)) for _t, d in s.attrs for k in d) and all(d.get("href", "mailto:").startswith("mailto:") for t, d in s.attrs if t == "a"))
check("no stylesheet link, image, frame, font or tracker", not {"link", "img", "iframe", "object", "embed", "audio", "video"} & set(s.tags))
check("exactly one script and it is the inline language switch", s.tags.count("script") == 1 and "kasaMirrorPrivacyLanguage" in text and "fetch(" not in text and "XMLHttpRequest" not in text)
check("no web address written anywhere in the policy text", not re.search(r"https?://", re.sub(r"<style>.*?</style>", "", text, flags=re.S)))
for code, date in (("en", "Effective upon publication of KASA Mirror 1.2.0"), ("tr", "KASA Mirror 1.2.0 yayımlandığında yürürlüğe girer")):
    md = (bp.SRC / f"privacy.{code}.md").read_text(encoding="utf-8")
    paragraphs = [line.lstrip("# ") for line in md.splitlines() if line]
    check(f"[{code}] every approved paragraph and heading appears once, in order", s.blocks[code] == paragraphs)
    check(f"[{code}] seven sections and no effective date before approval", re.findall(r"^## (\d+)\. ", md, re.M) == list("1234567") and date in paragraphs[1])
check("the checked-in draft matches the generator", (bp.ROOT / "docs/privacy-site/index.html").read_text(encoding="utf-8") == text)
check("the script stores only the language choice", bp.JS.count("localStorage.setItem(") == 1 and "setItem(storageKey, selected)" in bp.JS)
check("English is the default section", s.sections[0] == "en")
check("Turkish section is hidden until chosen", re.search(r'data-lang="tr" hidden', text) is not None)
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
