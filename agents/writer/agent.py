"""ADK-style Writer agent grounded strictly in `data/fact_sheet.yaml`."""

from __future__ import annotations

import re

from shared.llm import TextLLM, extract_json_object
from shared.prompts import load_prompt
from shared.schemas import AuditReport, Draft

_DELIM_RE = re.compile(
    r"===HTML===\s*(?P<html>.*?)\s*===SUMMARY===\s*(?P<summary>.*?)\s*===FACT_IDS===\s*(?P<facts>.*)",
    re.DOTALL | re.IGNORECASE,
)


def _strip_code_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_writer_output(raw: str) -> tuple[str, str, list[str]]:
    """Parse delimited sections (preferred for HTML) with JSON fallback for compatibility."""
    match = _DELIM_RE.search(raw)
    if match:
        html = _strip_code_fence(match.group("html"))
        summary = match.group("summary").strip()
        raw_facts = match.group("facts").strip()
        fact_ids = [
            item.strip(" -*\t`'\"")
            for item in re.split(r"[,\n]+", raw_facts)
            if item.strip(" -*\t`'\"")
        ]
        return html, summary, fact_ids

    parsed = extract_json_object(raw)
    return (
        str(parsed.get("proposed_html", "")).strip(),
        str(parsed.get("change_summary", "")).strip(),
        [str(fid) for fid in parsed.get("supporting_fact_ids", [])],
    )


class WriterAgent:
    """Drafts improved HTML pages addressing Auditor SEO issues and AEO gaps."""

    def __init__(self, llm: TextLLM, prompt_name: str = "writer_v1") -> None:
        self._llm = llm
        self._prompt_name = prompt_name

    def write(
        self,
        *,
        page: str,
        page_html: str,
        audit: AuditReport,
        fact_sheet_yaml: str,
        brand_voice: str,
        feedback: list[str] | None = None,
    ) -> Draft:
        template, prompt_version = load_prompt(self._prompt_name)
        prompt = template.format(
            seo_issues="\n".join(f"- {i}" for i in audit.seo_issues) or "- None",
            answer_gaps="\n".join(f"- {g}" for g in audit.answer_gaps) or "- None",
            feedback="\n".join(f"- {f}" for f in (feedback or [])) or "- None",
            fact_sheet=fact_sheet_yaml,
            brand_voice=brand_voice,
            page_html=page_html,
        )
        raw = self._llm.generate(prompt)
        proposed_html, change_summary, fact_ids = _parse_writer_output(raw)
        return Draft(
            page=page,
            proposed_html=proposed_html,
            change_summary=change_summary,
            supporting_fact_ids=fact_ids,
            prompt_version=prompt_version,
        )
