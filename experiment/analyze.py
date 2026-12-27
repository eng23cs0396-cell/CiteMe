"""Analyze treatment vs. control GEO Monitor measurement rounds cleanly."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_records(jsonl_path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize_round(records: list[dict[str, Any]]) -> dict[str, Any]:
    hashes = sorted({str(r.get("config_hash", "")) for r in records})
    groups: dict[str, dict[str, Any]] = {}
    for group in ("treatment", "control"):
        subset = [r for r in records if r.get("group") == group and not r.get("error")]
        n = len(subset)
        if n == 0:
            groups[group] = {"calls": 0, "site_citation_rate": 0.0, "brand_mention_rate": 0.0, "organic_hit_rate": 0.0}
            continue
        groups[group] = {
            "calls": n,
            "site_citation_rate": round(sum(1 for r in subset if r.get("site_cited")) / n, 4),
            "target_page_citation_rate": round(sum(1 for r in subset if r.get("target_page_cited")) / n, 4),
            "brand_mention_rate": round(sum(1 for r in subset if r.get("brand_mentioned")) / n, 4),
            "organic_hit_rate": round(sum(1 for r in subset if r.get("organic_target_urls")) / n, 4),
        }
    return {"config_hashes": hashes, "groups": groups, "total_records": len(records)}


def compare_rounds(baseline_path: Path, final_path: Path) -> dict[str, Any]:
    base_summary = summarize_round(load_records(baseline_path))
    final_summary = summarize_round(load_records(final_path))
    config_match = base_summary["config_hashes"] == final_summary["config_hashes"]

    deltas: dict[str, dict[str, float]] = {}
    for group in ("treatment", "control"):
        b = base_summary["groups"][group]
        f = final_summary["groups"][group]
        deltas[group] = {
            "site_citation_delta": round(f["site_citation_rate"] - b["site_citation_rate"], 4),
            "brand_mention_delta": round(f["brand_mention_rate"] - b["brand_mention_rate"], 4),
            "organic_hit_delta": round(f["organic_hit_rate"] - b["organic_hit_rate"], 4),
        }
    return {
        "config_match": config_match,
        "baseline": base_summary,
        "final": final_summary,
        "deltas": deltas,
        "caveat": (
            "Small controlled experiment (5 treatment vs. 5 control pages, 20 questions). "
            "Results are suggestive, not proof; indexing delays and search/model updates can affect rates."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare baseline vs. final GEO Monitor JSONL files.")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--final", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(compare_rounds(args.baseline, args.final), indent=2))


if __name__ == "__main__":
    main()
