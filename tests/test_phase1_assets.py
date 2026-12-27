"""Sanity tests for Phase 1 assets: questions split, baseline/control integrity, disclaimers, fact sheet."""

from __future__ import annotations

import yaml

from config.settings import PROJECT_ROOT
from experiment.run_measurement import compute_config_hash


def test_questions_split_matches_plan() -> None:
    data = yaml.safe_load((PROJECT_ROOT / "data" / "questions.yaml").read_text(encoding="utf-8"))
    qs = data["questions"]
    assert len(qs) == 20
    assert sum(1 for q in qs if q["type"] == "non_branded") == 15
    assert sum(1 for q in qs if q["type"] == "branded") == 5
    assert sum(1 for q in qs if q["group"] == "treatment") == 10
    assert sum(1 for q in qs if q["group"] == "control") == 10
    pages = {q["page"] for q in qs}
    assert len(pages) == 10
    for p in pages:
        assert sum(1 for q in qs if q["page"] == p) == 2


def test_all_pages_have_fictional_demo_notice_and_control_matches_baseline() -> None:
    site = PROJECT_ROOT / "site"
    baseline = site / "snapshots" / "baseline"
    published = site / "snapshots" / "published"
    cfg = yaml.safe_load((PROJECT_ROOT / "config" / "experiment.yaml").read_text(encoding="utf-8"))
    treatment_set = set(cfg["groups"]["treatment"])

    for rel in [
        "index.html",
        "robots.txt",
        "sitemap.xml",
        "assets/styles.css",
        *[f"pages/page-{i:02d}.html" for i in range(1, 11)],
    ]:
        live_file = site / rel
        base_file = baseline / rel
        assert live_file.exists(), f"Missing {live_file}"
        assert base_file.exists(), f"Missing baseline {base_file}"
        if rel in treatment_set and (published / rel).exists():
            # Published treatment pages must match the approved published snapshot
            assert live_file.read_bytes() == (published / rel).read_bytes(), f"Published drift in {rel}"
        else:
            # Control pages & core static assets must stay byte-for-byte identical to baseline
            assert live_file.read_bytes() == base_file.read_bytes(), f"Baseline drift in {rel}"
        if rel.endswith(".html"):
            text = live_file.read_text(encoding="utf-8").lower()
            assert "fictional" in text, f"Missing fictional notice in {rel}"
            assert "no orders" in text, f"Missing no-orders notice in {rel}"


def test_fact_sheet_contains_contact_allowlist() -> None:
    fs = yaml.safe_load((PROJECT_ROOT / "data" / "fact_sheet.yaml").read_text(encoding="utf-8"))
    allow = fs["public_contact_allowlist"]
    assert "hello@cardamomkiln.example" in allow["emails"]
    assert "+91 00000 00000" in allow["phones"]
    assert fs["business"]["takes_real_orders"] is False


def test_config_hash_is_stable_and_sensitive_to_prompt_changes() -> None:
    cfg = yaml.safe_load((PROJECT_ROOT / "config" / "experiment.yaml").read_text(encoding="utf-8"))
    h1 = compute_config_hash(cfg, "prompt A", "https://citeme.pavanpyadav48.workers.dev")
    h2 = compute_config_hash(cfg, "prompt A", "https://citeme.pavanpyadav48.workers.dev/")
    h3 = compute_config_hash(cfg, "prompt B", "https://citeme.pavanpyadav48.workers.dev")
    assert h1 == h2
    assert h1 != h3
