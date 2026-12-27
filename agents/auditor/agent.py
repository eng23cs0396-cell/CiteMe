"""ADK-style Auditor agent combining deterministic SEO checks and LLM AEO gap analysis."""

from __future__ import annotations

from agents.auditor.seo_checks import run_seo_checks
from shared.llm import TextLLM, extract_json_object
from shared.prompts import load_prompt
from shared.schemas import AuditReport


class AuditorAgent:
    """Audits one HTML page against technical SEO checks and mapped AEO questions."""

    def __init__(self, llm: TextLLM | None = None, prompt_name: str = "auditor_v1") -> None:
        self._llm = llm
        self._prompt_name = prompt_name

    def audit(
        self,
        *,
        page: str,
        page_html: str,
        questions: list[str],
        fact_sheet_yaml: str,
    ) -> AuditReport:
        seo = run_seo_checks(page_html)
        aeo_clarity = 0.0
        answer_gaps: list[str] = []
        prompt_version = self._prompt_name

        if self._llm is not None and questions:
            template, prompt_version = load_prompt(self._prompt_name)
            q_block = "\n".join(f"- {q}" for q in questions)
            prompt = template.format(
                questions=q_block,
                fact_sheet=fact_sheet_yaml,
                page_html=page_html,
            )
            raw = self._llm.generate(prompt)
            parsed = extract_json_object(raw)
            aeo_clarity = max(0.0, min(1.0, float(parsed.get("aeo_clarity_share", 0.0))))
            answer_gaps = [str(g).strip() for g in parsed.get("answer_gaps", []) if str(g).strip()]
        elif questions:
            # Deterministic offline fallback: estimate question-keyword coverage
            lower_html = page_html.lower()
            covered = 0
            for q in questions:
                keywords = [w.strip("?,.").lower() for w in q.split() if len(w) >= 6]
                hits = sum(1 for kw in keywords if kw in lower_html)
                if keywords and (hits / len(keywords)) >= 0.4:
                    covered += 1
                else:
                    answer_gaps.append(f"Question may be weakly answered on page: {q}")
            aeo_clarity = round(covered / len(questions), 2)

        return AuditReport(
            page=page,
            seo_score=seo.score,
            aeo_clarity_share=aeo_clarity,
            seo_issues=seo.issues,
            answer_gaps=answer_gaps,
            prompt_version=prompt_version,
        )
