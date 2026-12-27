# CiteMe Architecture & Registry Notes

## Local A2A Service Table

| Agent | Port | Card File | Primary Responsibility |
| --- | --- | --- | --- |
| `geo_monitor` | `8101` | `registry/cards/geo_monitor.card.json` | Serper.dev search + Gemini Free Tier synthesis & citation parsing |
| `auditor` | `8102` | `registry/cards/auditor.card.json` | Deterministic SEO checks + LLM AEO answer-gap detection |
| `writer` | `8103` | `registry/cards/writer.card.json` | Fact-sheet-grounded HTML drafting & revision |
| `guard` | `8104` | `registry/cards/guard.card.json` | Context-aware code checks → LLM semantic safety guard |
| `judge` | `8105` | `registry/cards/judge.card.json` | 5-dimension rubric scoring & actionable feedback |

## Agent Registry Honesty Note
- **Demo setup:** All 5 Agent Cards are versioned for **Google Cloud Agent Registry** cataloging and discovery (mirrored locally in `registry/registry.json` for offline development/tests).
- **Execution:** The agents run locally (`http://127.0.0.1:8101–8105`) on one machine during the demo. Cloud Run deployment is a stretch goal if time permits.
- **Pre-Week-6 smoke test:** Run `uv run --no-sync python -m registry.gcp_sync --smoke-test` to verify whether GCP Agent Registry accepts entries without the ₹2,500 billing prepayment and allows `localhost` / plain `http` endpoints.

## Safety & Loop Guarantees
- **Shared retry cap:** `Output Guard` blocks and `Judge` failures share ONE `RunState.retry_count` counter (`MAX_RETRIES=2`, max 3 total drafts per page).
- **Input Guard:** Critical prompt-injection blocks halt immediately (no Writer retry).
- **Human gate:** `orchestrator/publisher.py` refuses unapproved runs and refuses modifying control pages (`page-06`–`page-10`).
