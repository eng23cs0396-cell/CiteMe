"""Judge & Guard calibration against disjoint `dev` and LOCKED held-out `test` human labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from config.settings import PROJECT_ROOT

DATASETS_DIR = PROJECT_ROOT / "evals" / "datasets"


def compute_agreement(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute exact agreement % on rows that have both `human_label` and `predicted_label`."""
    scored = [r for r in rows if r.get("predicted_label") is not None]
    if not scored:
        return {"total": len(rows), "scored": 0, "agreed": 0, "agreement_rate": None, "meets_80pct": None}
    agreed = sum(1 for r in scored if str(r["human_label"]).lower() == str(r["predicted_label"]).lower())
    rate = agreed / len(scored)
    return {
        "total": len(rows),
        "scored": len(scored),
        "agreed": agreed,
        "agreement_rate": round(rate, 4),
        "meets_80pct": rate >= 0.80,
    }


def load_split(split: str) -> list[dict[str, Any]]:
    if split not in {"dev", "test"}:
        raise ValueError("split must be 'dev' or 'test'")
    path: Path = DATASETS_DIR / f"human_labels_{split}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute human agreement on dev or locked test split.")
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    args = parser.parse_args()

    rows = load_split(args.split)
    stats = compute_agreement(rows)
    if args.split == "test":
        print("NOTE: Reporting on LOCKED held-out test split (do NOT tune prompts/rules on these errors).")
    print(f"Split={args.split} | {stats}")


if __name__ == "__main__":
    main()
