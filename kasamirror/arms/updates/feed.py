# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""What an update check reads and decides. The program asks ONE official address, GitHub's "latest release" of the official repository, with a plain anonymous GET
(no cookie, no access key, no version number, no identifier, an anonymous client name) and reads the answer:

    {"tag_name": "v1.2.3", "draft": false, "prerelease": false, "html_url": "https://github.com/<official repository>/releases/tag/v1.2.3", ...}

Only a published (not draft), stable (not pre-release, no -beta / -rc) version that is newer than this one is news. A query that FAILS (no network, an error code such
as 404, 403 or 429, a time-out, an answer that is not what GitHub sends, a link outside the official repository, a redirect elsewhere) raises FeedError: it is never
read as "there is no update". Nothing in the answer is ever opened or run: the "Update" button goes to the fixed official page."""
from __future__ import annotations

import json
import re

from dataclasses import dataclass
from pathlib import Path

from ...host import winhttp
from . import endpoints

TIMEOUT = 8
TOTAL_TIMEOUT = 20                       # the whole check, whatever its phases add up to
MAX_BYTES = 512 * 1024
_STABLE = re.compile(r"^\d+(\.\d+){0,3}$")
_PRE = re.compile(r"^\d+(\.\d+){0,3}[-+]")


class FeedError(Exception):
    """The query failed or the answer cannot be trusted. kind: "http" (code in .code), "network", "timeout", "bad_answer", "untrusted"."""

    def __init__(self, kind: str, code: int = 0):
        super().__init__(f"{kind} {code or ''}".strip())
        self.kind = kind
        self.code = code


@dataclass(frozen=True)
class Release:
    version: str
    page: str            # the official page to go to


def parse_version(text: str) -> tuple[int, ...] | None:
    """"v1.2.3" -> (1, 2, 3); anything that is not a plain stable number (1.2.3-beta, empty, text) -> None."""
    text = (text or "").strip().lstrip("vV")
    if not _STABLE.match(text):
        return None
    return tuple(int(p) for p in text.split("."))


def newer(candidate: tuple[int, ...], current: tuple[int, ...]) -> bool:
    n = max(len(candidate), len(current))
    pad = lambda v: v + (0,) * (n - len(v))
    return pad(candidate) > pad(current)


def read_release(document, current: str) -> Release | None:
    """The release worth telling the user about, or None when it is not news (draft, pre-release, not newer). A document that is not a GitHub release, or
    that points outside the official repository, raises FeedError("bad_answer" / "untrusted") instead: that is a failed check, not "up to date"."""
    if not isinstance(document, dict) or not isinstance(document.get("tag_name"), str) or not document["tag_name"].strip():
        raise FeedError("bad_answer")
    for flag in ("draft", "prerelease"):
        if flag in document and not isinstance(document[flag], bool):
            raise FeedError("bad_answer")
    url = document.get("html_url", "")
    if url and (not isinstance(url, str) or not endpoints.is_official_page(url)):
        raise FeedError("untrusted")
    tag = document["tag_name"].strip().lstrip("vV")
    if document.get("draft") or document.get("prerelease"):
        return None
    if _PRE.match(tag):
        return None                                           # 1.2.3-beta and the like are not stable, whatever GitHub's flag says
    found = parse_version(tag)
    now = parse_version(current)
    if found is None:
        raise FeedError("bad_answer")                         # a tag that is not a version at all: cannot be judged
    if now is None or not newer(found, now):
        return None
    return Release(".".join(str(p) for p in found), endpoints.RELEASES_PAGE)


def _redirect_rule(allowed: tuple[str, ...]):
    """A redirect (GitHub sends one after a repository is renamed or moved) is followed only inside GitHub's own API host, never anywhere else."""
    def accept(address: str) -> bool:
        if not address.startswith(allowed):
            raise FeedError("untrusted")
        return True
    return accept


def fetch(address: str):
    """The answer of the query as parsed JSON (a file or a localhost address only for the controlled tests). Raises FeedError when it cannot be had."""
    try:
        if address.lower().startswith("file:") or (len(address) > 1 and address[1] == ":" and "\\" in address):
            raw = Path(address.replace("file:///", "").replace("file://", "")).read_bytes()
        else:
            allowed = (endpoints.OFFICIAL_API_HOST_PREFIX,) if address.startswith(endpoints.OFFICIAL_API_HOST_PREFIX) else (address.split("/", 3)[0] + "//" + address.split("/", 3)[2] + "/",)
            raw = winhttp.fetch(address, headers={"User-Agent": "KASA-Mirror-update-check", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
                                timeout=TIMEOUT, total_timeout=TOTAL_TIMEOUT, max_bytes=MAX_BYTES, accept_redirect=_redirect_rule(allowed)).data
    except FeedError:
        raise
    except winhttp.HttpStatusError as e:
        raise FeedError("http", e.code) from None
    except winhttp.TooLargeError:
        raise FeedError("bad_answer") from None
    except TimeoutError:
        raise FeedError("timeout") from None
    except OSError:
        raise FeedError("network") from None
    if len(raw) > MAX_BYTES:
        raise FeedError("bad_answer")
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise FeedError("bad_answer") from None
