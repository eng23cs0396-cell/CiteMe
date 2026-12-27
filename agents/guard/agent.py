"""Combined ADK-style Guard agent: deterministic code checks first, then LLM guard."""

from __future__ import annotations

from agents.guard.code_checks import check_input_code, check_output_code
from agents.guard.llm_guard import LLMGuard
from shared.llm import TextLLM
from shared.schemas import GuardResult


class GuardAgent:
    """Fail-closed layered guard protecting both untrusted inputs and generated drafts."""

    def __init__(self, llm: TextLLM | None = None, prompt_name: str = "guard_v1") -> None:
        self._llm_guard = LLMGuard(llm=llm, prompt_name=prompt_name) if llm is not None else None

    def check_input(self, *, page_html: str) -> GuardResult:
        code_res = check_input_code(page_html)
        if not code_res.allowed or self._llm_guard is None:
            return code_res
        llm_res = self._llm_guard.evaluate(stage="input", content=page_html)
        llm_res.warnings = code_res.warnings + llm_res.warnings
        return llm_res

    def check_output(self, *, draft_html: str, fact_sheet_yaml: str) -> GuardResult:
        code_res = check_output_code(draft_html, fact_sheet_yaml=fact_sheet_yaml)
        if not code_res.allowed or self._llm_guard is None:
            return code_res
        llm_res = self._llm_guard.evaluate(
            stage="output",
            content=draft_html,
            fact_sheet_yaml=fact_sheet_yaml,
        )
        llm_res.warnings = code_res.warnings + llm_res.warnings
        return llm_res
