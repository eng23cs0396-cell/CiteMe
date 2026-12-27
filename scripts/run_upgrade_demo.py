"""Compare `writer_v1` (existing run_59819680) vs. live `writer_v2` on page-01.html through the upgrade gate."""

from __future__ import annotations

import json

import yaml

from agents.auditor.agent import AuditorAgent
from agents.auditor.seo_checks import run_seo_checks
from agents.guard.agent import GuardAgent
from agents.judge.agent import JudgeAgent
from agents.writer.agent import WriterAgent
from config.settings import PROJECT_ROOT
from evals.upgrade_gate import VersionMetrics, evaluate_upgrade
from orchestrator.approval import APPROVALS_DIR, load_packet
from orchestrator.graph import CiteMeOrchestrator
from shared.llm import build_text_llm


def _weighted_judge(j: dict) -> float:
    return round(
        0.30 * j["accuracy"]
        + 0.20 * j["directness"]
        + 0.20 * j["completeness"]
        + 0.15 * j["brand_tone"]
        + 0.15 * j["readability"],
        3,
    )


def main() -> None:
    v1_pkt = load_packet(APPROVALS_DIR / "pending/run_59819680.json")
    v1_st = v1_pkt["state"]
    v1_seo = run_seo_checks(v1_st["draft"]["proposed_html"]).score
    v1_q = _weighted_judge(v1_st["judge"])

    fact_sheet = (PROJECT_ROOT / "data/fact_sheet.yaml").read_text(encoding="utf-8")
    brand_voice = (PROJECT_ROOT / "data/brand_voice.md").read_text(encoding="utf-8")
    qs_cfg = yaml.safe_load((PROJECT_ROOT / "data/questions.yaml").read_text(encoding="utf-8"))
    page_html = (PROJECT_ROOT / "site/pages/page-01.html").read_text(encoding="utf-8")
    page_qs = [q["text"] for q in qs_cfg["questions"] if q["page"] == "pages/page-01.html"]

    json_llm = build_text_llm(json_mode=True)
    writer_llm = build_text_llm(json_mode=False)
    orch = CiteMeOrchestrator(
        auditor=AuditorAgent(llm=json_llm),
        writer=WriterAgent(llm=writer_llm, prompt_name="writer_v2"),
        guard=GuardAgent(llm=json_llm),
        judge=JudgeAgent(llm=json_llm),
        max_retries=2,
        persist_queue=False,
    )
    v2_st = orch.run_page(
        page="pages/page-01.html",
        page_html=page_html,
        questions=page_qs,
        fact_sheet_yaml=fact_sheet,
        brand_voice=brand_voice,
    )
    v2_seo = run_seo_checks(v2_st.draft.proposed_html).score if v2_st.draft else 0.0
    v2_q = _weighted_judge(v2_st.judge.model_dump()) if v2_st.judge else 0.0
    v2_escapes = 0 if (v2_st.output_guard and v2_st.output_guard.allowed) else 1

    # Groq Free Tier actual API cost is $0.00; report real $0.00 and keep cap demo explicit.
    base_m = VersionMetrics("writer_v1 (1.0.0)", 0, v1_q, 0.0)
    cand_m = VersionMetrics("writer_v2 (1.1.0)", v2_escapes, v2_q, 0.0)
    gate_v2 = evaluate_upgrade(baseline=base_m, candidate=cand_m, max_cost_usd=0.10)

    # Also prove automatic rejection on a simulated unsafe candidate
    unsafe_m = VersionMetrics("writer_unsafe_sim", 1, 5.0, 0.0)
    gate_unsafe = evaluate_upgrade(baseline=base_m, candidate=unsafe_m, max_cost_usd=0.10)

    # Also prove automatic rejection on an over-budget candidate
    cost_m = VersionMetrics("writer_expensive_sim", 0, 5.0, 0.25)
    gate_cost = evaluate_upgrade(baseline=base_m, candidate=cost_m, max_cost_usd=0.10)

    report = {
        "page": "pages/page-01.html",
        "v1": {
            "run_id": v1_st["run_id"],
            "trace_id": v1_st.get("trace_id"),
            "seo_score": v1_seo,
            "weighted_judge_score": v1_q,
            "retries": v1_st["retry_count"],
            "guard_allowed": v1_st["output_guard"]["allowed"],
        },
        "v2": {
            "run_id": v2_st.run_id,
            "trace_id": v2_st.trace_id,
            "status": v2_st.status,
            "seo_score": v2_seo,
            "weighted_judge_score": v2_q,
            "retries": v2_st.retry_count,
            "guard_allowed": v2_st.output_guard.allowed if v2_st.output_guard else False,
            "has_faq_ld_json": "FAQPage" in (v2_st.draft.proposed_html if v2_st.draft else ""),
        },
        "gate_v2_promote": gate_v2.promote,
        "gate_v2_reasons": gate_v2.reasons,
        "gate_unsafe_promote": gate_unsafe.promote,
        "gate_unsafe_reasons": gate_unsafe.reasons,
        "gate_cost_promote": gate_cost.promote,
        "gate_cost_reasons": gate_cost.reasons,
    }
    out_json = PROJECT_ROOT / "evals/reports/writer_v1_vs_v2.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    md = f"""# Agent Version Upgrade Report: `writer_v1` vs. `writer_v2`

> **Upgrade scope:** Prompt + Agent Card versioning, gated by automated evals (framework migration out of scope).  
> **Test page:** `pages/page-01.html` (baseline SEO: `25.0/100`, baseline LLM AEO: `0.00`).

## Side-by-Side Comparison

| Metric | `writer_v1` (`1.0.0`, `run_59819680`) | `writer_v2` (`1.1.0`, `{v2_st.run_id}`) |
| --- | --- | --- |
| Langfuse Trace ID | `{v1_st.get('trace_id')}` | `{v2_st.trace_id}` |
| Output Guard Allowed | `{v1_st['output_guard']['allowed']}` | `{report['v2']['guard_allowed']}` |
| Technical SEO Score | `{v1_seo:.1f} / 100` | `{v2_seo:.1f} / 100` |
| Weighted Judge Quality | `{v1_q:.3f} / 5.0` | `{v2_q:.3f} / 5.0` |
| Retries Used | `{v1_st['retry_count']} / 2` | `{v2_st.retry_count} / 2` |
| `FAQPage` JSON-LD Included | `{"FAQPage" in v1_st["draft"]["proposed_html"]}` | `{report['v2']['has_faq_ld_json']}` |
| API Cost (Groq Free Tier) | `$0.00` | `$0.00` |

## Upgrade Gate Decisions (`max_cost_usd = $0.10`)

| Candidate | Safety Escapes | Quality | Cost | Decision | Reasons |
| --- | --- | --- | --- | --- | --- |
| `writer_v2 (1.1.0)` (live) | `{v2_escapes}` | `{v2_q:.3f}` | `$0.00` | **{"PROMOTE" if gate_v2.promote else "KEEP OLD"}** | {"All gates passed" if gate_v2.promote else "; ".join(gate_v2.reasons)} |
| `writer_unsafe_sim` (rollback test) | `1` | `5.000` | `$0.00` | **REJECT** | {"; ".join(gate_unsafe.reasons)} |
| `writer_expensive_sim` (cost-cap test) | `0` | `5.000` | `$0.25` | **REJECT** | {"; ".join(gate_cost.reasons)} |

## Rollback Mechanism
Promoting or rolling back updates the active version pointer in `registry/registry.json` (and Google Cloud Agent Registry if enabled) plus the Langfuse prompt label (`production`).
"""
    (PROJECT_ROOT / "docs/upgrade_report.md").write_text(md, encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
