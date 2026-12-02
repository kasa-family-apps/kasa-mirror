# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Builds the KASA Mirror privacy policy web page (English + Turkish) from the SAME Markdown texts the application ships
(kasamirror/assets/privacy), so the web page and the offline text in the program can never drift apart. The page follows the
structure of the other KASA privacy pages (language selector, one section per language) and preserves all seven approved sections. Output: docs/privacy-site/index.html (static; nothing is published by this script).
Run: python tools/build_privacy_page.py [output folder]"""
import html
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "kasamirror" / "assets" / "privacy"
LANGS = (("en", "English"), ("tr", "Türkçe"))

TITLE = "KASA Mirror – Privacy Policy V3.2 (draft) / Gizlilik Politikası V3.2 (taslak)"

CSS = """body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;max-width:900px;margin:0 auto;padding:40px 20px;line-height:1.6;color:#222;background:#fff;}
h1,h2{color:#111;}
.container{margin:auto;}
.language-bar{display:flex;justify-content:flex-end;align-items:center;gap:8px;margin-bottom:24px;}
.language-bar label{font-size:14px;color:#555;}
.language-bar select{font-size:14px;padding:8px 10px;border:1px solid #ccc;border-radius:8px;background:#fff;color:#222;}
ul{padding-left:24px;}
.policy-content[hidden]{display:none;}
a{color:#0b57d0;}
@media(max-width:600px){body{padding:24px 16px;}.language-bar{justify-content:flex-start;margin-bottom:20px;}.language-bar select{width:100%;}}
"""

JS = """(function(){
  const select = document.getElementById("languageSelect");
  const sections = document.querySelectorAll(".policy-content");
  const storageKey = "kasaMirrorPrivacyLanguage";
  function setLanguage(lang){
    const selected = ["en", "tr"].includes(lang) ? lang : "en";
    sections.forEach(function(s){ s.hidden = s.getAttribute("data-lang") !== selected; });
    select.value = selected;
    document.documentElement.lang = selected;
    try { localStorage.setItem(storageKey, selected); } catch (e) {}
  }
  let saved = null;
  try { saved = localStorage.getItem(storageKey); } catch (e) {}
  setLanguage(saved || ((navigator.language || "en").toLowerCase().startsWith("tr") ? "tr" : "en"));
  select.addEventListener("change", function(){ setLanguage(this.value); });
})();"""


def page_text(code: str) -> str:
    """The web draft uses the approved offline text without changing its wording or numbering."""
    return (SRC / f"privacy.{code}.md").read_text(encoding="utf-8")


def build() -> str:
    sections = []
    for i, (code, _name) in enumerate(LANGS):
        body = markdown.markdown(page_text(code), extensions=["sane_lists"])
        email = "kasafamilyapps@gmail.com"
        body = body.replace(email, f'<a href="mailto:{email}">{email}</a>')
        hidden = "" if i == 0 else " hidden"
        sections.append(f'<section class="policy-content" data-lang="{code}"{hidden}>\n{body}\n</section>')
    options = "\n".join(f'    <option value="{c}">{html.escape(n)}</option>' for c, n in LANGS)
    return (f'<!DOCTYPE html><html lang="en">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
            f'<title>{TITLE}</title>\n<style>\n{CSS}</style>\n</head>\n<body>\n<div class="container"><div class="language-bar">\n'
            f'  <label for="languageSelect">Language / Dil:</label>\n  <select id="languageSelect" aria-label="Select language / Dil seçin">\n{options}\n  </select>\n</div>'
            + "\n".join(sections) + f'</div><script>\n{JS}\n</script></body>\n</html>\n')


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "privacy-site"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(build(), encoding="utf-8", newline="\n")
    print("written", out / "index.html")
