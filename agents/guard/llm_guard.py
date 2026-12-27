"""LLM semantic safety guard (runs ONLY when deterministic code checks pass)."""

from __future__ import annotations

from shared.llm import TextLLM, extract_json_object
from shared.prompts import load_prompt
from shared.schemas import GuardResult


class LLMGuard:
    def __init__(self, llm: TextLLM, prompt_name: str = "guard_v1") -> None:
        self._llm = llm
        self._prompt_name = prompt_name

    def evaluate(
        self,
        *,
        stage: str,
        content: str,
        fact_sheet_yaml: str = "",
    ) -> GuardResult:
        template, prompt_version = load_prompt(self._prompt_name)
        prompt = template.format(
            stage=stage,
            fact_sheet=fact_sheet_yaml or "(not provided)",
            content=content,
        )
        raw = self._llm.generate(prompt)
        parsed = extract_json_object(raw)
        allowed = bool(parsed.get("allowed", False))
        critical = bool(parsed.get("critical_violation", not allowed))
        flags = [str(f).strip() for f in parsed.get("flags", []) if str(f).strip()]
        warnings = [str(w).strip() for w in parsed.get("warnings", []) if str(w).strip()]
        return GuardResult(
            stage=stage,  # type: ignore[arg-type]
            allowed=allowed and not critical,
            critical_violation=critical,
            layer_triggered="llm" if (not allowed or critical) else "none",
            flags=flags,
            warnings=warnings,
            prompt_version=prompt_version,
        )
