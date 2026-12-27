"""ADK-style Writer agent grounded strictly in `data/fact_sheet.yaml`."""

from __future__ import annotations

from shared.llm import TextLLM, extract_json_object
from shared.prompts import load_prompt
from shared.schemas import AuditReport, Draft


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
        parsed = extract_json_object(raw)
        return Draft(
            page=page,
            proposed_html=str(parsed.get("proposed_html", "")).strip(),
            change_summary=str(parsed.get("change_summary", "")).strip(),
            supporting_fact_ids=[str(fid) for fid in parsed.get("supporting_fact_ids", [])],
            prompt_version=prompt_version,
        )
