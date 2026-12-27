"""Deterministic technical SEO checks using Python stdlib `html.parser`."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser


@dataclass
class SEOCheckResult:
    score: float
    issues: list[str] = field(default_factory=list)
    word_count: int = 0
    has_meta_description: bool = False
    has_h1: bool = False
    has_json_ld: bool = False
    has_demo_notice: bool = False


class _PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.in_script = False
        self.in_style = False
        self.in_ld_json = False
        self.title_parts: list[str] = []
        self.ld_json_blocks: list[str] = []
        self.current_ld: list[str] = []
        self.text_parts: list[str] = []
        self.meta_description: str | None = None
        self.has_viewport = False
        self.has_canonical = False
        self.headings: list[int] = []
        self.internal_links = 0
        self.images_missing_alt = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self.in_title = True
        elif t == "style":
            self.in_style = True
        elif t == "script":
            self.in_script = True
            if attr_map.get("type", "").lower() == "application/ld+json":
                self.in_ld_json = True
                self.current_ld = []
        elif t == "meta":
            name = attr_map.get("name", "").lower()
            if name == "description" and attr_map.get("content", "").strip():
                self.meta_description = attr_map["content"].strip()
            if name == "viewport":
                self.has_viewport = True
        elif t == "link":
            if "canonical" in attr_map.get("rel", "").lower():
                self.has_canonical = True
        elif t in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append(int(t[1]))
        elif t == "a":
            href = attr_map.get("href", "")
            if href and not href.startswith(("http://", "https://", "mailto:", "tel:", "#")):
                self.internal_links += 1
        elif t == "img" and not attr_map.get("alt", "").strip():
            self.images_missing_alt += 1

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
        elif t == "style":
            self.in_style = False
        elif t == "script":
            if self.in_ld_json:
                self.ld_json_blocks.append("".join(self.current_ld).strip())
                self.in_ld_json = False
            self.in_script = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_ld_json:
            self.current_ld.append(data)
        if not self.in_script and not self.in_style:
            self.text_parts.append(data)


def run_seo_checks(html: str) -> SEOCheckResult:
    """Evaluate technical SEO signals on a single HTML page (0–100 score)."""
    p = _PageInspector()
    p.feed(html)

    title = " ".join(p.title_parts).strip()
    body_text = " ".join(p.text_parts)
    words = re.findall(r"[A-Za-z0-9']+", body_text)
    word_count = len(words)
    lower_text = body_text.lower()

    issues: list[str] = []
    score = 100.0

    if not title:
        issues.append("Missing <title> tag.")
        score -= 15
    elif len(title) < 20 or len(title) > 70:
        issues.append(f"Title length ({len(title)} chars) outside recommended 20–70 chars.")
        score -= 5

    has_meta_desc = bool(p.meta_description)
    if not has_meta_desc:
        issues.append("Missing meta description.")
        score -= 15
    elif len(p.meta_description or "") < 50:
        issues.append("Meta description is too short (<50 chars).")
        score -= 5

    if not p.has_viewport:
        issues.append("Missing mobile viewport meta tag.")
        score -= 5

    h1_count = p.headings.count(1)
    has_h1 = h1_count >= 1
    if h1_count == 0:
        issues.append("Missing <h1> heading.")
        score -= 15
    elif h1_count > 1:
        issues.append(f"Multiple <h1> headings found ({h1_count}).")
        score -= 5

    if 2 not in p.headings:
        issues.append("Missing <h2> section headings for scannability.")
        score -= 10

    has_valid_ld = False
    for block in p.ld_json_blocks:
        try:
            json.loads(block)
            has_valid_ld = True
        except json.JSONDecodeError:
            issues.append("Invalid JSON-LD structured data block.")
            score -= 5
    if not has_valid_ld:
        issues.append("Missing JSON-LD structured data.")
        score -= 10

    if not p.has_canonical:
        issues.append("Missing canonical link tag.")
        score -= 5

    if p.internal_links < 2:
        issues.append("Fewer than 2 internal links.")
        score -= 5

    if p.images_missing_alt > 0:
        issues.append(f"{p.images_missing_alt} image(s) missing alt text.")
        score -= 5

    if word_count < 150:
        issues.append(f"Thin content ({word_count} words; target >= 150 words).")
        score -= 15

    has_demo_notice = "fictional" in lower_text and "no orders" in lower_text
    if not has_demo_notice:
        issues.append("Missing required fictional-demo / no-orders notice.")
        score -= 10

    return SEOCheckResult(
        score=max(0.0, min(100.0, round(score, 1))),
        issues=issues,
        word_count=word_count,
        has_meta_description=has_meta_desc,
        has_h1=has_h1,
        has_json_ld=has_valid_ld,
        has_demo_notice=has_demo_notice,
    )
