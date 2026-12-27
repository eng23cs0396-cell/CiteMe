# CiteMe Architecture & Registry Notes

## Verified Stack
- **Orchestrator:** **Google ADK `2.17.1`** (`SequentialAgent` + `LoopAgent` + `InMemoryRunner` in `orchestrator/graph.py`)
- **A2A Protocol:** **Google ADK `to_a2a()` + `a2a-sdk 1.4.1`** (official **A2A v1.0 JSON-RPC** at `POST /` with `A2A-Version: 1.0`, Agent Card at `GET /.well-known/agent-card.json`, served via `uvicorn`)
- **LLM & Search:** **Serper.dev** (Google Search JSON) + **Groq Free Tier** (`openai/gpt-oss-20b` / `openai/gpt-oss-120b`) — avoiding the ₹2,500 India Cloud Billing prepayment required for Gemini API Search grounding
- **Observability:** **Langfuse Cloud (`langfuse 5.3.0`)** traces, spans, and prompt versioning

## Local A2A v1.0 Service Table

| Agent | Port | Card File | Primary Responsibility |
| --- | --- | --- | --- |
| `geo_monitor` | `8101` | `registry/cards/geo_monitor.card.json` | Serper.dev search + Groq synthesis & citation parsing |
| `auditor` | `8102` | `registry/cards/auditor.card.json` | Deterministic SEO checks + LLM AEO answer-gap detection |
| `writer` | `8103` | `registry/cards/writer.card.json` | Fact-sheet-grounded HTML drafting & revision |
| `guard` | `8104` | `registry/cards/guard.card.json` | Context-aware code checks → LLM semantic safety guard |
| `judge` | `8105` | `registry/cards/judge.card.json` | 5-dimension rubric scoring & actionable feedback |

## Agent Registry Status (Honest Disclosure)
- **Currently active:** Local `registry/registry.json` cataloging versioned A2A v1.0 Agent Cards.
- **Not yet registered:** **Google Cloud Agent Registry** (`backend="gcp"` is currently a guarded stub pending verification of whether GCP allows registration without India's ₹2,500 Cloud Billing prepayment and accepts `http://127.0.0.1` URLs).
- **Execution:** All 5 A2A v1.0 services run locally on one machine (`127.0.0.1:8101–8105`). Cloud Run deployment is a stretch goal / future work.

## Safety & Loop Guarantees
- **Shared retry cap:** ADK `LoopAgent` enforces ONE `RunState.retry_count` counter (`MAX_RETRIES=2`, max 3 total drafts per page) shared across **both** Output Guard blocks and Judge failures.
- **Input Guard:** Critical prompt-injection blocks halt immediately (0 Writer calls).
- **Human gate:** `orchestrator/publisher.py` refuses unapproved runs and refuses modifying control pages (`page-06`–`page-10`).
