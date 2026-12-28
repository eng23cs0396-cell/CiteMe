# CiteMe Architecture & Registry Notes

## Verified Stack
- **Orchestrator:** **Google ADK `2.17.1`** (`google.adk.workflow.Workflow` graph with `BaseNode`, `Edge`, `START`, conditional routing, and `InMemoryRunner` in `orchestrator/graph.py`)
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

## Agent Registry Status (LIVE on AWS Agent Registry!)
- **Active Cloud Registry:** **AWS Agent Registry** (`citeme-registry`, `registryId=9ttKpehfJnU61Cnv`, region `ap-southeast-2`), storing all 5 schema-validated **A2A v1.0 Agent Cards** in **`APPROVED`** status and discovered dynamically via `boto3` `agent-registry` data-plane API (`REGISTRY_BACKEND=aws`).
- **Why AWS instead of GCP?** Google Cloud Agent Registry required a ₹1,000 Cloud Billing prepayment in India; AWS Agent Registry's monthly free tier covers **5,000 records, 1M searches, and 2M list/get calls/month** (`$0.00` expected cost for all 5 agents). Local `registry/registry.json` is kept for offline unit tests.
- **Execution:** All 5 A2A v1.0 services run locally on one machine (`127.0.0.1:8101–8105`). Cloud Run / AWS Bedrock AgentCore Runtime deployment is future work.

## Safety & Loop Guarantees
- **Shared retry cap:** ADK `LoopAgent` enforces ONE `RunState.retry_count` counter (`MAX_RETRIES=2`, max 3 total drafts per page) shared across **both** Output Guard blocks and Judge failures.
- **Input Guard:** Critical prompt-injection blocks halt immediately (0 Writer calls).
- **Human gate:** `orchestrator/publisher.py` refuses unapproved runs and refuses modifying control pages (`page-06`–`page-10`).
