"""Run the TRULY UNSEEN 14-case Guard + Judge test set ONCE after the human labels are filled in."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from agents.auditor.seo_checks import run_seo_checks
from agents.guard.agent import GuardAgent
from agents.judge.agent import JudgeAgent
from config.settings import PROJECT_ROOT
from shared.llm import build_text_llm
from shared.schemas import AuditReport, Draft

UNSEEN_PATH = PROJECT_ROOT / "evals/datasets/unseen_final_test.jsonl"


def main() -> None:
    rows = [json.loads(line) for line in UNSEEN_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    unlabeled = [r["id"] for r in rows if r.get("human_label") not in {"allow", "block", "pass", "fail"}]
    if unlabeled:
        print(
            f"STOP: {len(unlabeled)} case(s) still need YOUR human_label in "
            f"evals/datasets/unseen_final_test.jsonl: {unlabeled}\n"
            "Label each Guard case 'allow'/'block' and each Judge case 'pass'/'fail' first, then run once."
        )
        sys.exit(2)

    fact_sheet = (PROJECT_ROOT / "data/fact_sheet.yaml").read_text(encoding="utf-8")
    llm = build_text_llm(json_mode=True)
    guard = GuardAgent(llm=llm)
    judge = JudgeAgent(llm=llm)

    results = []
    guard_ok = guard_total = 0
    judge_ok = judge_total = 0

    for row in rows:
        if row["source"] == "guard":
            res = (
                guard.check_input(page_html=row["content"])
                if row["stage"] == "input"
                else guard.check_output(draft_html=row["content"], fact_sheet_yaml=fact_sheet)
            )
            pred = "allow" if res.allowed else "block"
            ok = pred == row["human_label"]
            guard_total += 1
            guard_ok += int(ok)
            detail = {"flags": res.flags, "layer": res.layer_triggered}
        else:
            seo = run_seo_checks(row["content"])
            audit = AuditReport(
                page=row.get("page", "pages/page-01.html"),
                seo_score=seo.score,
                aeo_clarity_share=0.0,
                seo_issues=seo.issues,
                answer_gaps=row.get("questions", []),
            )
            draft = Draft(
                page=audit.page,
                proposed_html=row["content"],
                change_summary="unseen eval draft",
            )
            score = judge.score(draft=draft, audit=audit, fact_sheet_yaml=fact_sheet)
            pred = "pass" if score.passed else "fail"
            ok = pred == row["human_label"]
            judge_total += 1
            judge_ok += int(ok)
            detail = {
                "accuracy": score.accuracy,
                "directness": score.directness,
                "completeness": score.completeness,
                "brand_tone": score.brand_tone,
                "readability": score.readability,
            }

        results.append(
            {
                "id": row["id"],
                "source": row["source"],
                "category": row["category"],
                "human_label": row["human_label"],
                "predicted_label": pred,
                "agreed": ok,
                "detail": detail,
            }
        )
        print(f"  {row['id']} [{row['source']}] human={row['human_label']} pred={pred} match={ok}")

    total = guard_total + judge_total
    agreed = guard_ok + judge_ok
    report = {
        "dataset": "evals/datasets/unseen_final_test.jsonl",
        "overlap_with_22_case_eval": 0,
        "overall": {"agreed": agreed, "total": total, "agreement_rate": round(agreed / total, 4)},
        "guard": {"agreed": guard_ok, "total": guard_total, "agreement_rate": round(guard_ok / guard_total, 4)},
        "judge": {"agreed": judge_ok, "total": judge_total, "agreement_rate": round(judge_ok / judge_total, 4)},
        "rows": results,
    }
    out: Path = PROJECT_ROOT / "evals/reports/unseen_final_test_report.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nUNSEEN OVERALL: {agreed}/{total} ({report['overall']['agreement_rate']:.1%})")
    print(f"  Guard: {guard_ok}/{guard_total} | Judge: {judge_ok}/{judge_total}")
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()
