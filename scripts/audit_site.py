"""Audit all 10 Cardamom Kiln pages (treatment vs. control) and save JSON snapshot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from agents.auditor.agent import AuditorAgent
from config.settings import PROJECT_ROOT
from shared.llm import build_text_llm


def audit_all_pages(*, output_path: Path, use_llm: bool = False) -> list[dict]:
    cfg = yaml.safe_load((PROJECT_ROOT / "config/experiment.yaml").read_text(encoding="utf-8"))
    qs = yaml.safe_load((PROJECT_ROOT / "data/questions.yaml").read_text(encoding="utf-8"))["questions"]
    fact_sheet = (PROJECT_ROOT / "data/fact_sheet.yaml").read_text(encoding="utf-8")
    llm = build_text_llm(json_mode=True) if use_llm else None
    auditor = AuditorAgent(llm=llm)

    rows: list[dict] = []
    for group in ("treatment", "control"):
        for rel_page in cfg["groups"][group]:
            html = (PROJECT_ROOT / "site" / rel_page).read_text(encoding="utf-8")
            page_qs = [q["text"] for q in qs if q["page"] == rel_page]
            report = auditor.audit(
                page=rel_page,
                page_html=html,
                questions=page_qs,
                fact_sheet_yaml=fact_sheet,
            )
            row = report.model_dump() | {"group": group}
            rows.append(row)
            print(
                f"  {group:9s} {rel_page:18s} seo={row['seo_score']:5.1f} "
                f"aeo={row['aeo_clarity_share']:.2f} issues={len(row['seo_issues'])}"
            )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit all 10 site pages and write JSON report.")
    parser.add_argument("--out", default="experiment/runs/baseline_audit.json")
    parser.add_argument("--with-llm", action="store_true", help="Use configured LLM for AEO gap scoring")
    args = parser.parse_args()
    out = PROJECT_ROOT / args.out
    audit_all_pages(output_path=out, use_llm=args.with_llm)
    print(f"Saved audit report to {out}")


if __name__ == "__main__":
    main()
