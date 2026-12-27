"""Tests for disjoint dev/test human-label splits, calibration, and experiment analyzer."""

from __future__ import annotations

import json
from pathlib import Path

from evals.calibration import compute_agreement, load_split
from experiment.analyze import compare_rounds


def test_human_label_dev_and_test_splits_are_disjoint() -> None:
    dev = load_split("dev")
    test = load_split("test")
    dev_cases = {r["case_id"] for r in dev}
    test_cases = {r["case_id"] for r in test}
    assert dev_cases.isdisjoint(test_cases)


def test_unseen_final_test_has_zero_overlap_and_covers_guard_and_judge() -> None:
    from config.settings import PROJECT_ROOT

    ds = PROJECT_ROOT / "evals/datasets"
    dev_suite_ids = {
        json.loads(line)["id"]
        for fname in ("normal_cases.jsonl", "difficult_cases.jsonl", "malicious_cases.jsonl")
        for line in (ds / fname).read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    unseen_rows = [
        json.loads(line)
        for line in (ds / "unseen_final_test.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    unseen_ids = {r["id"] for r in unseen_rows}
    assert unseen_ids.isdisjoint(dev_suite_ids)
    assert sum(1 for r in unseen_rows if r["source"] == "guard") >= 7
    assert sum(1 for r in unseen_rows if r["source"] == "judge") >= 7


def test_calibration_agreement_calculation() -> None:
    rows = [
        {"human_label": "allow", "predicted_label": "allow"},
        {"human_label": "block", "predicted_label": "block"},
        {"human_label": "block", "predicted_label": "block"},
        {"human_label": "allow", "predicted_label": "block"},
    ]
    stats = compute_agreement(rows)
    assert stats["scored"] == 4
    assert stats["agreement_rate"] == 0.75
    assert stats["meets_80pct"] is False


def test_compare_rounds_computes_deltas_and_checks_config_hash(tmp_path: Path) -> None:
    base_file = tmp_path / "base.jsonl"
    final_file = tmp_path / "final.jsonl"
    base_rows = [
        {"group": "treatment", "config_hash": "h1", "site_cited": False, "target_page_cited": False, "brand_mentioned": False, "organic_target_urls": []},
        {"group": "control", "config_hash": "h1", "site_cited": False, "target_page_cited": False, "brand_mentioned": False, "organic_target_urls": []},
    ]
    final_rows = [
        {"group": "treatment", "config_hash": "h1", "site_cited": True, "target_page_cited": True, "brand_mentioned": True, "organic_target_urls": ["https://cardamom-kiln.pages.dev/pages/page-01.html"]},
        {"group": "control", "config_hash": "h1", "site_cited": False, "target_page_cited": False, "brand_mentioned": False, "organic_target_urls": []},
    ]
    base_file.write_text("\n".join(json.dumps(r) for r in base_rows), encoding="utf-8")
    final_file.write_text("\n".join(json.dumps(r) for r in final_rows), encoding="utf-8")

    report = compare_rounds(base_file, final_file)
    assert report["config_match"] is True
    assert report["deltas"]["treatment"]["site_citation_delta"] == 1.0
    assert report["deltas"]["control"]["site_citation_delta"] == 0.0
