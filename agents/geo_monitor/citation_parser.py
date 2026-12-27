"""Deterministic parsing of live-domain URLs, citations, and brand mentions."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from shared.schemas import SearchResult

# Matches Markdown links `[label](https://...)` or bare URLs in synthesized answers.
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\((https?://[^\s)]+)\)")
_BARE_URL_RE = re.compile(r"(https?://[^\s)\]>\"']+)")


def normalize_host(url_or_host: str) -> str:
    """Return lowercase hostname without leading `www.`."""
    raw = url_or_host.strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = parsed.netloc.lower().removeprefix("www.")
    return host


def normalize_url_path(url: str) -> str:
    """Normalize a URL to `host/path` without query string, fragment, or trailing slash."""
    parsed = urlparse(url.strip())
    host = normalize_host(parsed.netloc)
    path = parsed.path.rstrip("/")
    return f"{host}{path}".lower()


def extract_cited_urls(answer_text: str) -> list[str]:
    """Extract unique cited URLs from Markdown links and bare URLs, preserving order."""
    seen: set[str] = set()
    urls: list[str] = []
    for match in list(_MD_LINK_RE.findall(answer_text)) + list(_BARE_URL_RE.findall(answer_text)):
        cleaned = match.rstrip(".,;:")
        if cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)
    return urls


def find_organic_site_matches(
    search_results: list[SearchResult],
    site_base_url: str,
) -> tuple[list[str], int | None]:
    """Return matching organic URLs for `site_base_url` and the best (lowest) rank."""
    target_host = normalize_host(site_base_url)
    if not target_host:
        return [], None

    matches: list[str] = []
    best_rank: int | None = None
    for item in search_results:
        if normalize_host(item.url) == target_host:
            matches.append(item.url)
            if best_rank is None or item.position < best_rank:
                best_rank = item.position
    return matches, best_rank


def check_site_citations(
    cited_urls: list[str],
    site_base_url: str,
    target_page: str,
) -> tuple[bool, bool]:
    """Return `(site_cited, target_page_cited)`."""
    target_host = normalize_host(site_base_url)
    expected_url = f"{site_base_url.rstrip('/')}/{target_page.lstrip('/')}"
    expected_norm = normalize_url_path(expected_url)

    site_cited = False
    target_page_cited = False
    for url in cited_urls:
        if normalize_host(url) == target_host:
            site_cited = True
            if normalize_url_path(url) == expected_norm:
                target_page_cited = True
    return site_cited, target_page_cited


def check_brand_mention(answer_text: str, aliases: list[str]) -> bool:
    """Case-insensitive whole-phrase match for any configured brand alias."""
    haystack = answer_text.lower()
    for alias in aliases:
        term = alias.strip().lower()
        if not term:
            continue
        pattern = r"\b" + re.escape(term) + r"\b"
        if re.search(pattern, haystack):
            return True
    return False
