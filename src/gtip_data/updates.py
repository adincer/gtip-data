"""Look for a yearly tariff file that is not in ``sources.toml`` yet."""

from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request

from .build import USER_AGENT

LISTING = "https://ticaret.gov.tr/gumruk-islemleri/mevzuat/cumhurbaskanligi-karari-bkk"
TARIFF_FILE = re.compile(r'href="([^"]*/(\d{4})(?:\s|%20)TGTC[^"]*\.(?:zip|rar|7z|xlsx?))"', re.I)


def fetch(url: str = LISTING, timeout: float = 60) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def published(page: str) -> dict[str, str]:
    """Year to download address, as listed on the Ministry's page."""
    found: dict[str, str] = {}
    for address, year in TARIFF_FILE.findall(page):
        absolute = urllib.parse.urljoin(LISTING, html.unescape(address))
        found.setdefault(year, urllib.parse.quote(absolute, safe=":/%"))
    return found


def missing(page: str, known: list[str]) -> dict[str, str]:
    """Editions newer than the newest one we have. Fails if the page lists none at all."""
    listed = published(page)
    if not listed:
        raise RuntimeError(f"found no tariff files on {LISTING}; has the page changed?")
    return {year: url for year, url in sorted(listed.items()) if year > max(known)}
