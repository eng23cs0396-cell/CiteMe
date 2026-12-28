# Presentation Outline — CiteMe

1. **Why AI-Era Search Matters:** SEO vs. AEO vs. GEO vs. Agentic SEO.
2. **Closed Loop With Proof:** Deploy & index → measure baseline → diagnose → fix → verify → human approve → publish & deploy → re-measure.
3. **Testbed (`Cardamom Kiln`):** Fictional Bengaluru bakery live on Cloudflare (`https://citeme.pavanpyadav48.workers.dev`), 5 treatment vs. 5 control pages, 20 fixed questions, **Serper.dev + Groq Free Tier** (`openai/gpt-oss-20b` / `openai/gpt-oss-120b`).
4. **Architecture (Verified Exact Stack):**
   - **Orchestrator:** **Google ADK `2.17.1`** **`Workflow` graph** (`BaseNode` + `Edge` + conditional `route` edges + `InMemoryRunner`, shared `retry_count <= 2`).
   - **Agents & Protocol:** 5 agents exposed via **ADK `to_a2a()` + `a2a-sdk 1.4.1`** (official **A2A Protocol v1.0 JSON-RPC** + `/.well-known/agent-card.json`), running locally on `127.0.0.1:8101–8105`.
   - **Registry:** **AWS Agent Registry** (`citeme-registry`, `ap-southeast-2`) — all **5 A2A v1.0 Agent Cards** registered, **`APPROVED`**, and **discovered dynamically via `boto3`** (`REGISTRY_BACKEND=aws`). *(Chose AWS over GCP because GCP required a ₹1,000 Cloud Billing prepayment in India, while AWS Agent Registry covers 5,000 records/mo free; agents execute locally on `127.0.0.1:8101–8105`.)*
   - **Observability:** **Langfuse Cloud v5** traces & versioned prompts.
5. **Safety, Quality & Human-in-the-Loop Gates:** Layered Guard (context-aware hidden-text heuristic + fact-sheet contact allowlist), 5-dimension Judge, shared retry cap (`MAX_RETRIES=2`), and **proven human approval gate** (human review caught canonical-URL bugs on all 5 drafts — including `page-03` pointing to `/page-06.html` — plus duplicate JSON-LD key & *"We accept orders"* wording on `page-01`).
6. **Evals & Honest Audit:**
   - **22-case live Guard eval:** `22/22` passed (`0` critical escapes, `0` false positives).
   - **Unseen Guard + Judge test (0% overlap, `openai/gpt-oss-20b`):** **`13/14 (92.9%)`** — Guard **`7/7 (100%)`**, Judge **`6/7 (85.7%)`** *(1 conservative completeness fail on `UJ-01`; labels AI-drafted by Claude & human-reviewed; earlier overlapping `10/10` superseded)*.
7. **Safe Upgrading:** Prompt + Agent Card versioning gated by safety (`0` escapes), quality (`>= baseline`), and cost (`<= cap`) — `writer_v1` vs. `writer_v2` (`FAQPage` JSON-LD → `PROMOTE`; unsafe/over-budget sims → `REJECT`).
8. **Results & Honest Caveats:**
   - Treatment SEO jumped `26.0 → 100.0/100`; LLM AEO jumped `0.00 → 1.00`.
   - **Control ceiling effect:** Control started at SEO `73.0` and AEO **`1.00`**, so it could not improve on AEO. Results prove the pipeline turns thin pages into complete answer pages — **not** causal GEO lift.
   - **GEO baseline:** `0/38` site citations (indexing in progress; `Q20 r2` flagged a naive-regex echo caveat).
9. **Future Work (Real-Company Utility):**
   - Scheduled alerts when AI answers about the brand become inaccurate or outdated.
   - Proposed content changes delivered automatically as pull requests (PRs) for human review.
   - Registering & deploying the 5 A2A agents to Cloud Run + Google Cloud Agent Registry.
   - Matched weak-control experiment design & exact canonical-URL Guard check.
