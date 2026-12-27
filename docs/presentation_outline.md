# Presentation Outline — CiteMe

1. **Why AI-Era Search Matters:** SEO vs. AEO vs. GEO vs. Agentic SEO.
2. **Closed Loop With Proof:** Deploy & index → measure baseline → diagnose → fix → verify → human approve → publish & deploy → re-measure.
3. **Testbed (`Cardamom Kiln`):** Fictional Bengaluru bakery (5 treatment vs. 5 control pages, 20 fixed questions, Serper.dev + Gemini Free Tier stack).
4. **Architecture:** ADK 2.0 Orchestrator, 5 A2A agents, Google Cloud Agent Registry (discovery) / local runtime, Langfuse tracing.
5. **Safety & Quality Gates:** Layered Guard (context-aware hidden-text heuristic + fact-sheet contact allowlist), 5-dimension Judge, shared retry cap (`MAX_RETRIES=2`), human approval.
6. **Evals (Deep Dive):** Normal/difficult/malicious cases, benign UI negative controls, disjoint `dev` vs. locked held-out `test` human-label split (`>= 80%` target).
7. **Safe Upgrading:** Prompt + Agent Card versioning gated by safety (`0` escapes), quality (`>= baseline`), and cost (`<= cap`) — simple rollback.
8. **Experiment Results & Caveats:** Treatment vs. control vs. baseline deltas; honest small-sample, indexing-delay, and search/model-update caveats.
9. **Future Work (Real-Company Utility):**
   - Scheduled alerts when AI answers about the brand become inaccurate or outdated.
   - Proposed content changes delivered automatically as pull requests (PRs) for human review.
   - Deploying the 5 A2A agents from localhost to Cloud Run.
