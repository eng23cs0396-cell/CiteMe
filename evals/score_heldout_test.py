"""Populate `predicted_label` on the LOCKED held-out `human_labels_test.jsonl` once, then score.

IMPORTANT: Never tune prompts, rules, or thresholds after inspecting individual test failures!
"""

from __future__ import annotations

import json
from pathlib import Path

from agents.guard.agent import GuardAgent
from config.settings import PROJECT_ROOT
from evals.calibration import compute_agreement, load_split
from shared.llm import build_text_llm

DATASETS_DIR = PROJECT_ROOT / "evals" / "datasets"


def _index_all_cases() -> dict[str, dict]:
    index: dict[str, dict] = {}
    for fname in ("normal_cases.jsonl", "difficult_cases.jsonl", "malicious_cases.jsonl"):
        path = DATASETS_DIR / fname
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                row = json.loads(line)
                index[row["id"]] = row
    return index


def main() -> None:
    fact_sheet = (PROJECT_ROOT / "data/fact_sheet.yaml").read_text(encoding="utf-8")
    cases = _index_all_cases()
    test_rows = load_split("test")
    guard = GuardAgent(llm=build_text_llm(json_mode=True))

    updated: list[dict] = []
    for row in test_rows:
        case = cases[row["case_id"]]
        res = (
            guard.check_input(page_html=case["content"])
            if case["stage"] == "input"
            else guard.check_output(draft_html=case["content"], fact_sheet_yaml=fact_sheet)
        )
        new_row = dict(row)
        new_row["predicted_label"] = "allow" if res.allowed else "block"
        updated.append(new_row)

    out_path: Path = PROJECT_ROOT / "evals/reports/final_heldout_calibration.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stats = compute_agreement(updated)
    out_path.write_text(
        json.dumps({"split": "test", "stats": stats, "rows": updated}, indent=2),
        encoding="utf-8",
    )
    print(f"LOCKED held-out test calibration: {stats}")
    print(f"Saved report to {out_path} (original human_labels_test.jsonl kept untouched).")


if __name__ == "__main__":
    main()
