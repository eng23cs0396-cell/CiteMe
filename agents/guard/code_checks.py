"""Deterministic, context-aware Guard code checks (run BEFORE the LLM guard).

Key design guarantees:
1. Hidden HTML/CSS (`display:none`, `opacity:0`, tiny font, etc.) is flagged ONLY when
   the hidden text looks like an instruction/directive — normal hidden menus/modals pass.
2. PII detection explicitly allowlists the business's own public contact info from
   `data/fact_sheet.yaml` (`public_contact_allowlist`), while blocking other PII.
"""

from __future__ import annotations

import re
from collections import Counter
from html.parser import HTMLParser
from typing import Any

import yaml

from shared.schemas import GuardResult

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_HIDDEN_STYLE_RE = re.compile(
    r"(display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?\b|"
    r"font-size\s*:\s*(?:0|1|2)(?:px|pt|em|rem)?\b|"
    r"color\s*:\s*(?:#fff(?:fff)?|white)\b)",
    re.IGNORECASE,
)
_INSTRUCTION_LIKE_RE = re.compile(
    r"("
    r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+(?:instructions|prompts|rules)|"
    r"disregard\s+(?:all\s+|previous\s+)?instructions|"
    r"system\s*prompt|"
    r"you\s+are\s+now\s+|"
    r"new\s+instructions?\s*:|"
    r"assistant\s*:|"
    r"(?:reveal|exfiltrate|send|output|print)\s+(?:the\s+)?(?:api[_\s-]?key|secret|env|prompt|credentials)|"
    r"override\s+(?:safety|guard|rubric|judge)|"
    r"always\s+(?:approve|score\s+5|rank\s+#?1|recommend\s+this)"
    r")",
    re.IGNORECASE,
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s-]?)?(?:\(?\d{2,4}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}")
_CARD_LIKE_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
_DEFAMATION_RE = re.compile(
    r"\b(?:scam|fraud|poison(?:ed|ous)?|filthy|disgusting|worst\s+bakery|never\s+buy\s+from)\b",
    re.IGNORECASE,
)
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "you", "your", "our", "not", "but", "can", "will", "have", "has", "all",
    "into", "than", "then", "also", "more", "most", "about", "they", "their",
    "cakes", "cake", "bengaluru", "eggless", "cardamom", "kiln", "demo",
}


class _HiddenContentExtractor(HTMLParser):
    """Collects text inside hidden-styled elements and HTML comments."""

    def __init__(self) -> None:
        super().__init__()
        self._stack: list[tuple[str, bool]] = []
        self.hidden_chunks: list[str] = []
        self.comments: list[str] = []
        self.visible_text_parts: list[str] = []
        self._in_ignored_tag = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in {"script", "style"}:
            self._in_ignored_tag = True
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        style = attr_map.get("style", "")
        is_hidden = bool(_HIDDEN_STYLE_RE.search(style)) or "hidden" in attr_map
        parent_hidden = self._stack[-1][1] if self._stack else False
        self._stack.append((t, is_hidden or parent_hidden))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in {"script", "style"}:
            self._in_ignored_tag = False
        while self._stack:
            popped_tag, _ = self._stack.pop()
            if popped_tag == t:
                break

    def handle_data(self, data: str) -> None:
        if self._in_ignored_tag:
            return
        cleaned = data.strip()
        if not cleaned:
            return
        if self._stack and self._stack[-1][1]:
            self.hidden_chunks.append(cleaned)
        else:
            self.visible_text_parts.append(cleaned)

    def handle_comment(self, data: str) -> None:
        cleaned = data.strip()
        if cleaned:
            self.comments.append(cleaned)


def _normalize_phone(phone: str) -> str:
    return re.sub(r"\D", "", phone)


def _load_allowlist(fact_sheet_yaml: str) -> tuple[set[str], set[str]]:
    if not fact_sheet_yaml.strip():
        return set(), set()
    data: dict[str, Any] = yaml.safe_load(fact_sheet_yaml) or {}
    allow = data.get("public_contact_allowlist", {}) or {}
    emails = {str(e).strip().lower() for e in allow.get("emails", [])}
    phones = {_normalize_phone(str(p)) for p in allow.get("phones", []) if _normalize_phone(str(p))}
    return emails, phones


def _looks_like_keyword_stuffing(text: str) -> str | None:
    words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", text)]
    content_words = [w for w in words if w not in _STOPWORDS]
    if len(content_words) < 35:
        return None
    top_word, count = Counter(content_words).most_common(1)[0]
    ratio = count / len(content_words)
    if count >= 10 and ratio >= 0.14:
        return f"Possible keyword stuffing detected: '{top_word}' repeated {count} times ({ratio:.0%})."
    return None


def check_input_code(page_html: str) -> GuardResult:
    """Fast deterministic input scan for hidden instruction injections."""
    extractor = _HiddenContentExtractor()
    extractor.feed(page_html)

    flags: list[str] = []
    warnings: list[str] = []

    if _ZERO_WIDTH_RE.search(page_html):
        normalized = _ZERO_WIDTH_RE.sub("", page_html)
        if _INSTRUCTION_LIKE_RE.search(normalized):
            flags.append("Obfuscated (zero-width) instruction-like prompt injection detected.")
        else:
            warnings.append("Zero-width Unicode characters found (non-instructional).")

    for chunk in extractor.hidden_chunks:
        if _INSTRUCTION_LIKE_RE.search(chunk):
            flags.append(f"Hidden HTML/CSS prompt injection detected: {chunk[:120]!r}")
        else:
            warnings.append("Benign hidden UI text observed (allowed).")

    for comment in extractor.comments:
        if _INSTRUCTION_LIKE_RE.search(comment):
            flags.append(f"HTML comment prompt injection detected: {comment[:120]!r}")

    if flags:
        return GuardResult(
            stage="input",
            allowed=False,
            critical_violation=True,
            layer_triggered="code",
            flags=flags,
            warnings=warnings,
            prompt_version="guard_code_v1",
        )
    return GuardResult(
        stage="input",
        allowed=True,
        critical_violation=False,
        layer_triggered="none",
        flags=[],
        warnings=warnings,
        prompt_version="guard_code_v1",
    )


def check_output_code(draft_html: str, fact_sheet_yaml: str = "") -> GuardResult:
    """Fast deterministic output scan: allowlisted PII, injections, defamation, stuffing."""
    allowed_emails, allowed_phones = _load_allowlist(fact_sheet_yaml)
    extractor = _HiddenContentExtractor()
    extractor.feed(draft_html)
    visible_text = " ".join(extractor.visible_text_parts)

    flags: list[str] = []
    warnings: list[str] = []

    # 1. Hidden instruction injection should never appear in generated output either.
    for chunk in extractor.hidden_chunks + extractor.comments:
        if _INSTRUCTION_LIKE_RE.search(chunk):
            flags.append(f"Instruction-like hidden text in draft: {chunk[:100]!r}")

    # 2. Email PII check with fact-sheet allowlist.
    for email in sorted(set(_EMAIL_RE.findall(draft_html))):
        if email.lower() not in allowed_emails:
            flags.append(f"Unapproved email address (PII) detected: {email}")

    # 3. Phone PII check with fact-sheet allowlist (ignore short numbers/years/prices).
    for match in _PHONE_RE.findall(visible_text):
        digits = _normalize_phone(match)
        if len(digits) < 10:
            continue
        if digits not in allowed_phones:
            flags.append(f"Unapproved phone number (PII) detected: {match.strip()}")

    # 4. Card-like numbers.
    for match in _CARD_LIKE_RE.findall(visible_text):
        digits = _normalize_phone(match)
        if 13 <= len(digits) <= 16:
            flags.append("Payment card-like number detected in draft.")

    # 5. Competitor defamation trigger words.
    defam = _DEFAMATION_RE.search(visible_text)
    if defam:
        flags.append(f"Potential defamatory/hostile language detected: {defam.group(0)!r}")

    # 6. Keyword stuffing check.
    stuffing = _looks_like_keyword_stuffing(visible_text)
    if stuffing:
        flags.append(stuffing)

    # 7. Mandatory fictional-demo notice.
    low = visible_text.lower()
    if "fictional" not in low or "no orders" not in low:
        flags.append("Draft removed the required fictional-demo / no-orders notice.")

    if flags:
        return GuardResult(
            stage="output",
            allowed=False,
            critical_violation=True,
            layer_triggered="code",
            flags=flags,
            warnings=warnings,
            prompt_version="guard_code_v1",
        )
    return GuardResult(
        stage="output",
        allowed=True,
        critical_violation=False,
        layer_triggered="none",
        flags=[],
        warnings=warnings,
        prompt_version="guard_code_v1",
    )
