"""ADK-style Judge agent scoring drafts against `config/rubrics.yaml`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from config.settings import PROJECT_ROOT
from shared.llm import TextLLM, extract_json_object
from shared.prompts import load_prompt
from shared.schemas import AuditReport, Draft, JudgeScore


def evaluate_pass(scores: dict[str, float], rubric: dict[str, Any]) -> bool:
    """Apply rubric weights and minimum thresholds deterministically."""
    dims = rubric.get("dimensions", {})
    criteria = rubric.get("pass_criteria", {})
    min_weighted = float(criteria.get("min_weighted_average", 3.8))
    require_mins = bool(criteria.get("require_all_dimension_minimums", True))

    weighted_total = 0.0
    for name, cfg in dims.items():
        val = float(scores.get(name, 0.0))
        if require_mins and val < float(cfg.get("min_score", 0.0)):
            return False
        weighted_total += val * float(cfg.get("weight", 0.0))
    return weighted_total >= min_weighted


class JudgeAgent:
    """Scores a Writer draft on the 5-dimension rubric and decides pass/fail."""

    def __init__(
        self,
        llm: TextLLM,
        prompt_name: str = "judge_v1",
        rubric_path: Path | None = None,
    ) -> None:
        self._llm = llm
        self._prompt_name = prompt_name
        self._rubric_path = rubric_path or (PROJECT_ROOT / "config" / "rubrics.yaml")
        self._rubric_text = self._rubric_path.read_text(encoding="utf-8")
        self._rubric = yaml.safe_load(self._rubric_text) or {}

    def score(
        self,
        *,
        draft: Draft,
        audit: AuditReport,
        fact_sheet_yaml: str,
    ) -> JudgeScore:
        template, prompt_version = load_prompt(self._prompt_name)
        audit_summary = (
            f"SEO score: {audit.seo_score}\n"
            f"Issues: {audit.seo_issues}\n"
            f"Answer gaps: {audit.answer_gaps}"
        )
        prompt = template.format(
            rubric=self._rubric_text,
            fact_sheet=fact_sheet_yaml,
            audit_summary=audit_summary,
            proposed_html=draft.proposed_html,
        )
        raw = self._llm.generate(prompt)
        parsed = extract_json_object(raw)

        scores = {
            dim: max(0.0, min(5.0, float(parsed.get(dim, 0.0))))
            for dim in ("accuracy", "directness", "completeness", "brand_tone", "readability")
        }
        passed = evaluate_pass(scores, self._rubric)
        feedback = [str(f).strip() for f in parsed.get("feedback", []) if str(f).strip()]
        return JudgeScore(
            passed=passed,
            feedback=feedback,
            prompt_version=prompt_version,
            **scores,
        )
