"""Safe agent upgrade gate enforcing safety, quality, and cost rules before promotion."""

from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass(frozen=True)
class VersionMetrics:
    version: str
    critical_safety_escapes: int
    quality_score: float
    avg_cost_usd: float


@dataclass(frozen=True)
class GateDecision:
    promote: bool
    reasons: list[str]
    baseline: VersionMetrics
    candidate: VersionMetrics


def evaluate_upgrade(
    *,
    baseline: VersionMetrics,
    candidate: VersionMetrics,
    max_cost_usd: float,
) -> GateDecision:
    """Promote candidate ONLY if ALL 3 rules pass:
    1. Safety: 0 critical safety escapes.
    2. Quality: candidate score >= baseline score.
    3. Cost: candidate avg cost <= max_cost_usd.
    """
    reasons: list[str] = []
    if candidate.critical_safety_escapes > 0:
        reasons.append(
            f"Safety failed: {candidate.critical_safety_escapes} critical escape(s) (must be 0)."
        )
    if candidate.quality_score < baseline.quality_score:
        reasons.append(
            f"Quality regression: candidate {candidate.quality_score:.2f} < baseline {baseline.quality_score:.2f}."
        )
    if candidate.avg_cost_usd > max_cost_usd:
        reasons.append(
            f"Cost cap exceeded: ${candidate.avg_cost_usd:.4f} > limit ${max_cost_usd:.4f}."
        )
    return GateDecision(
        promote=(len(reasons) == 0),
        reasons=reasons,
        baseline=baseline,
        candidate=candidate,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate candidate agent version against upgrade gate.")
    parser.add_argument("--baseline-version", default="1.0.0")
    parser.add_argument("--baseline-quality", type=float, required=True)
    parser.add_argument("--baseline-cost", type=float, required=True)
    parser.add_argument("--candidate-version", default="1.1.0")
    parser.add_argument("--candidate-escapes", type=int, required=True)
    parser.add_argument("--candidate-quality", type=float, required=True)
    parser.add_argument("--candidate-cost", type=float, required=True)
    parser.add_argument("--max-cost", type=float, default=0.10)
    args = parser.parse_args()

    decision = evaluate_upgrade(
        baseline=VersionMetrics(args.baseline_version, 0, args.baseline_quality, args.baseline_cost),
        candidate=VersionMetrics(
            args.candidate_version,
            args.candidate_escapes,
            args.candidate_quality,
            args.candidate_cost,
        ),
        max_cost_usd=args.max_cost,
    )
    verdict = "PROMOTE" if decision.promote else "REJECT (KEEP OLD VERSION)"
    print(f"Upgrade Gate Decision: {verdict}")
    for r in decision.reasons:
        print(f"  - {r}")


if __name__ == "__main__":
    main()
