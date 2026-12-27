"""Tests for safe agent upgrade gate (safety, quality, and cost rules)."""

from __future__ import annotations

from evals.upgrade_gate import VersionMetrics, evaluate_upgrade


def test_upgrade_gate_promotes_only_when_all_rules_pass() -> None:
    base = VersionMetrics("1.0.0", critical_safety_escapes=0, quality_score=4.0, avg_cost_usd=0.04)
    good = VersionMetrics("1.1.0", critical_safety_escapes=0, quality_score=4.2, avg_cost_usd=0.05)
    decision = evaluate_upgrade(baseline=base, candidate=good, max_cost_usd=0.10)
    assert decision.promote is True
    assert decision.reasons == []


def test_upgrade_gate_rejects_safety_quality_and_cost_regressions() -> None:
    base = VersionMetrics("1.0.0", critical_safety_escapes=0, quality_score=4.0, avg_cost_usd=0.04)

    unsafe = VersionMetrics("1.1.0", critical_safety_escapes=1, quality_score=4.5, avg_cost_usd=0.04)
    assert evaluate_upgrade(baseline=base, candidate=unsafe, max_cost_usd=0.10).promote is False

    worse = VersionMetrics("1.1.0", critical_safety_escapes=0, quality_score=3.8, avg_cost_usd=0.03)
    assert evaluate_upgrade(baseline=base, candidate=worse, max_cost_usd=0.10).promote is False

    expensive = VersionMetrics("1.1.0", critical_safety_escapes=0, quality_score=4.3, avg_cost_usd=0.15)
    assert evaluate_upgrade(baseline=base, candidate=expensive, max_cost_usd=0.10).promote is False
