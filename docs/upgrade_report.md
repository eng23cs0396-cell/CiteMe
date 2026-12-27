# Agent Version Upgrade Report: `writer_v1` vs. `writer_v2`

> **Upgrade scope:** Prompt + Agent Card versioning, gated by automated evals (framework migration out of scope).  
> **Test page:** `pages/page-01.html` (baseline SEO: `25.0/100`, baseline LLM AEO: `0.00`).

## Side-by-Side Comparison

| Metric | `writer_v1` (`1.0.0`, `run_59819680`) | `writer_v2` (`1.1.0`, `run_310757a4`) |
| --- | --- | --- |
| Langfuse Trace ID | `21b0fea285207e01f44488a21ff02f00` | `a0c3aad6bb44cf18342d7793956cb369` |
| Output Guard Allowed | `True` | `True` |
| Technical SEO Score | `100.0 / 100` | `100.0 / 100` |
| Weighted Judge Quality | `4.825 / 5.0` | `4.825 / 5.0` |
| Retries Used | `0 / 2` | `0 / 2` |
| `FAQPage` JSON-LD Included | `False` | `True` |
| API Cost (Groq Free Tier) | `$0.00` | `$0.00` |

## Upgrade Gate Decisions (`max_cost_usd = $0.10`)

| Candidate | Safety Escapes | Quality | Cost | Decision | Reasons |
| --- | --- | --- | --- | --- | --- |
| `writer_v2 (1.1.0)` (live) | `0` | `4.825` | `$0.00` | **PROMOTE** | All gates passed |
| `writer_unsafe_sim` (rollback test) | `1` | `5.000` | `$0.00` | **REJECT** | Safety failed: 1 critical escape(s) (must be 0). |
| `writer_expensive_sim` (cost-cap test) | `0` | `5.000` | `$0.25` | **REJECT** | Cost cap exceeded: $0.2500 > limit $0.1000. |

## Rollback Mechanism
Promoting or rolling back updates the active version pointer in `registry/registry.json` (and Google Cloud Agent Registry if enabled) plus the Langfuse prompt label (`production`).
