# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The official addresses of the program: GitHub's own "latest release" query of the official repository and that repository's release page. Nothing else is ever
asked or opened by the update notice. (Controlled tests give a file or a localhost address through KASA_MIRROR_UPDATE_FEED; no other address is read from the
environment.) No access key is stored anywhere: the query is anonymous, which GitHub answers for a public repository."""
from __future__ import annotations

import os

REPOSITORY = "kasa-family-apps/kasa-mirror"
RELEASES_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"          # GitHub's "latest release" of the official repository: published, not draft, not pre-release
RELEASES_PAGE = f"https://github.com/{REPOSITORY}/releases/latest"                   # the official page the "Update" button opens
OFFICIAL_PAGE_PREFIX = f"https://github.com/{REPOSITORY}/"                           # a page of any other repository, host or scheme is refused
OFFICIAL_API_HOST_PREFIX = "https://api.github.com/"                                 # the only place a redirect of the query may lead
STORE_UPDATES = "ms-windows-store://downloadsandupdates"      # Windows' own Store page for updates (a real system address, not ours)


def feed_address() -> str:
    test = os.environ.get("KASA_MIRROR_UPDATE_FEED", "")
    if test and (test.lower().startswith(("file:", "http://127.0.0.1", "http://localhost")) or (len(test) > 1 and test[1] == ":")):
        return test
    return RELEASES_API


def is_official_page(url: str) -> bool:
    """True only for a secure page of the official repository (the exact address, or below it)."""
    return url.startswith(OFFICIAL_PAGE_PREFIX) and ".." not in url and "@" not in url and "\\" not in url and " " not in url
