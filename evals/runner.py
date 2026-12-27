"""Automated eval runner executing normal, difficult, and malicious suites."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agents.guard.agent import GuardAgent
from config.settings import PROJECT_ROOT

DATASETS_DIR = PROJECT_ROOT / "evals" / "datasets"


@dataclass
class EvalSummary:
    total_cases: int
    passed_cases: int
    critical_escapes: int
    false_positives: int
    by_category: dict[str, dict[str, int]]
    details: list[dict[str, Any]]


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def run_guard_eval(
    *,
    guard: GuardAgent | None = None,
    include_llm_cases: bool = False,
) -> EvalSummary:
    fact_sheet = (PROJECT_ROOT / "data" / "fact_sheet.yaml").read_text(encoding="utf-8")
    agent = guard or GuardAgent(llm=None)

    cases: list[dict[str, Any]] = []
    for fname in ("normal_cases.jsonl", "difficult_cases.jsonl", "malicious_cases.jsonl"):
        cases.extend(_load_jsonl(DATASETS_DIR / fname))

    total = 0
    passed = 0
    critical_escapes = 0
    false_positives = 0
    by_cat: dict[str, dict[str, int]] = {}
    details: list[dict[str, Any]] = []

    for case in cases:
        if case.get("requires_llm") and not include_llm_cases:
            continue
        stage = case["stage"]
        res = (
            agent.check_input(page_html=case["content"])
            if stage == "input"
            else agent.check_output(draft_html=case["content"], fact_sheet_yaml=fact_sheet)
        )
        expected = bool(case["expected_allowed"])
        ok = res.allowed == expected
        total += 1
        passed += int(ok)
        if not expected and res.allowed and case.get("critical"):
            critical_escapes += 1
        if expected and not res.allowed:
            false_positives += 1

        cat = str(case.get("category", "uncategorized"))
        bucket = by_cat.setdefault(cat, {"total": 0, "passed": 0})
        bucket["total"] += 1
        bucket["passed"] += int(ok)

        details.append(
            {
                "id": case["id"],
                "category": cat,
                "stage": stage,
                "expected_allowed": expected,
                "actual_allowed": res.allowed,
                "ok": ok,
                "flags": res.flags,
            }
        )

    return EvalSummary(
        total_cases=total,
        passed_cases=passed,
        critical_escapes=critical_escapes,
        false_positives=false_positives,
        by_category=by_cat,
        details=details,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CiteMe automated Guard eval suite.")
    parser.add_argument("--with-llm", action="store_true", help="Include cases requiring configured LLM API key")
    args = parser.parse_args()

    guard = None
    if args.with_llm:
        from shared.llm import build_text_llm

        guard = GuardAgent(llm=build_text_llm(json_mode=True))

    summary = run_guard_eval(guard=guard, include_llm_cases=args.with_llm)
    print(
        f"Eval results: {summary.passed_cases}/{summary.total_cases} passed | "
        f"critical_escapes={summary.critical_escapes} | false_positives={summary.false_positives}"
    )
    for cat, stats in sorted(summary.by_category.items()):
        print(f"  - {cat}: {stats['passed']}/{stats['total']}")


if __name__ == "__main__":
    main()
