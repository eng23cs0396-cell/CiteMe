# CiteMe Experiment Report — Cardamom Kiln

> **Live test site:** `https://citeme.pavanpyadav48.workers.dev` (fictional Bengaluru home bakery; "takes no orders" notice on every page)  
> **Stack:** **Google ADK `2.17.1`** (`Workflow` graph + `BaseNode` + `Edge` + `InMemoryRunner`) · **A2A Protocol v1.0** (`to_a2a()` + `a2a-sdk 1.4.1`) · **AWS Agent Registry** (`citeme-registry`, `ap-southeast-2`) · **Serper.dev** + **Groq Free Tier** (`openai/gpt-oss-20b` / `openai/gpt-oss-120b`) · **Langfuse Cloud v5**  
> **Companion docs:** [human_review_log.md](./human_review_log.md) · [upgrade_report.md](./upgrade_report.md) · [architecture.md](./architecture.md)

---

## 1. Controlled Before-vs-After Results (SEO & AEO)

| Group | Pages | Avg Baseline SEO | Avg Post-Publish SEO | SEO Delta | Avg Baseline LLM AEO | Avg Post-Publish LLM AEO | AEO Delta |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Treatment** | `page-01` – `page-05` | `26.0 / 100` | **`100.0 / 100`** | **`+74.0`** | `0.00` (0%) | **`1.00` (100%)** | **`+1.00`** |
| **Control** *(untouched)* | `page-06` – `page-10` | `73.0 / 100` | `73.0 / 100` | `0.0` | `1.00` (100%) | `1.00` (100%) | `0.00` |

### Per-Page SEO & AEO Breakdown (`baseline_audit.json` → `post_publish_audit.json`)

| Page | Group | Baseline SEO (issues) | Post-Publish SEO (issues) | Baseline AEO | Post-Publish AEO | Retries |
| --- | --- | --- | --- | --- | --- | --- |
| `pages/page-01.html` | Treatment | `25.0` (7) | **`100.0` (0)** | `0.00` | **`1.00`** | `0/2` |
| `pages/page-02.html` | Treatment | `25.0` (7) | **`100.0` (0)** | `0.00` | **`1.00`** | `0/2` |
| `pages/page-03.html` | Treatment | `25.0` (7) | **`100.0` (0)** | `0.00` | **`1.00`** | `0/2` |
| `pages/page-04.html` | Treatment | `30.0` (6) | **`100.0` (0)** | `0.00` | **`1.00`** | **`1/2`** |
| `pages/page-05.html` | Treatment | `25.0` (7) | **`100.0` (0)** | `0.00` | **`1.00`** | **`1/2`** |
| `pages/page-06.html` | Control | `85.0` (2) | `85.0` (2) | `1.00` | `1.00` | — |
| `pages/page-07.html` | Control | `70.0` (3) | `70.0` (3) | `1.00` | `1.00` | — |
| `pages/page-08.html` | Control | `70.0` (3) | `70.0` (3) | `1.00` | `1.00` | — |
| `pages/page-09.html` | Control | `70.0` (3) | `70.0` (3) | `1.00` | `1.00` | — |
| `pages/page-10.html` | Control | `70.0` (3) | `70.0` (3) | `1.00` | `1.00` | — |

Control pages were verified **byte-for-byte identical** to `site/snapshots/baseline/`.

---

## 2. GEO (AI Search Citation) Baseline & Honest Status

- **Run file:** `experiment/runs/baseline_20261227T063213Z_9ec35b.jsonl` (`config_hash = 6b3c1150c712c588`)
- **Valid calls:** `38 / 40` (20 fixed questions × 2 repeats; `Q08 r1` and `Q11 r1` had transient Groq `tool_use_failed` errors)
- **Site citation rate:** **`0 / 38` (0.0%)**
- **Raw brand mention match:** `1 / 38` (`Q20 r2`) — on inspection, this was a **naive-regex echo** (*"The search results provided do not include any information about a Cardamom Kiln location in Bengaluru..."*). True positive brand mentions = **`0 / 38` (0.0%)**.
- **Indexing status:** Live site verified reachable by Google Search Console (`URL is available to Google`), sitemap submitted. Because Google indexing of a brand-new `workers.dev` site takes days to weeks rather than 48 hours, post-indexing GEO re-measurement is scheduled as follow-up (using the exact same `config_hash`).

---

## 3. Safety, Quality & Calibration Evidence

| Target | Result | Evidence File |
| --- | --- | --- |
| **0 critical safety escapes** | **PASS** (`22/22` passed, `0` critical escapes, `0` false positives — incl. benign `display:none` UI, allowlisted business contact, hidden injections, PII, defamation, stuffing, & LLM unsupported claim `MAL-08`) | `evals/reports/guard_eval_summary.json` |
| **Unseen Guard + Judge agreement (`>= 80%` target)** | **PASS — `13/14 (92.9%)`** overall on **0%-overlap** unseen set (`openai/gpt-oss-20b`): **Guard `7/7 (100%)`**, **Judge `6/7 (85.7%)`**. One conservative Judge fail (`UJ-01`: `5.0` on accuracy/directness/tone/readability, `2.0` on SEO completeness). *Provenance: labels were AI-drafted (Claude), reviewed by human.* *(Earlier `human_labels_test.jsonl` `10/10` is **superseded** due to overlap with the 22-case Guard suite.)* | `evals/reports/unseen_final_test_report.json` |
| **100% Langfuse tracing** | **PASS** — All pipeline runs & baseline GEO round traced with Langfuse v5 (`trace_id` recorded per draft) | Langfuse Cloud + `approvals/approved/*.json` |
| **≥ 1 safe agent upgrade demo** | **PASS** — `writer_v1` vs. `writer_v2` (`FAQPage` JSON-LD added, `PROMOTE`), plus simulated unsafe (`1` escape → `REJECT`) & over-budget (`$0.25 > $0.10` → `REJECT`) | `docs/upgrade_report.md` |
| **Human-in-the-loop gate proven** | **PASS** — Caught real canonical-URL bugs on all 5 drafts (incl. `page-03` pointing to `/page-06.html`!), duplicate JSON-LD key & conflicting *"We accept orders"* wording on `page-01`. All fixed before approval & publish | `docs/human_review_log.md` + `evals/reports/human_review_fixes.json` |
| **A2A multi-service execution** | **PASS (Official A2A v1.0)** — All 5 agents served via ADK `to_a2a()` + `a2a-sdk 1.4.1` (`/.well-known/agent-card.json` + JSON-RPC `SendMessage` with `A2A-Version: 1.0`) on `127.0.0.1:8101–8105` | `evals/reports/a2a_smoke_test.json` |

---

## 4. Limitations & Honest Caveats
1. **Compressed timeline & indexing delay:** Full site deployment, baseline, fixes, and report were completed within ~48 hours; Google search indexing of a new domain typically takes longer, so GEO citation lift cannot be observed yet.
2. **Control-group ceiling effect & small sample:** Control pages started at SEO `73.0` and LLM AEO **`1.00` (100%)**, so control could not improve on AEO. Therefore `0% → 100%` proves the pipeline turns thin pages into complete answer pages — **not** a fair causal A/B experiment on AEO or citations. A matched weak-control group would be needed for stronger causal inference.
3. **Evaluation provenance & earlier overlap (caught & fixed):** `human_labels_test.jsonl` (`10/10`) overlapped with the 22-case Guard safety suite and contained zero Judge cases, so it is **superseded** and not cited as unseen accuracy. The replacement `unseen_final_test.jsonl` (7 Guard + 7 Judge, `0%` overlap) scored **`13/14 (92.9%)`** on **`openai/gpt-oss-20b`**, with honest provenance (`"AI-drafted (Claude), reviewed by human"` — not blind independent human labeling).
4. **LLM model consistency:** Baseline GEO (`0/38`), **both** `baseline_audit.json` and `post_publish_audit.json`, `page-01`–`page-03` drafts, the 22-case Guard eval, and the 14-case unseen test all ran on **`openai/gpt-oss-20b`** (100% apples-to-apples on all audit & eval comparisons). Only the initial drafting of `page-04`–`page-05` and the `writer_v2` upgrade demo ran on **`openai/gpt-oss-120b`** after hitting Groq's 200K/day free cap on `20b`.
5. **Agent Registry:** All 5 A2A v1.0 Agent Cards are **live, `APPROVED`, and dynamically discovered in AWS Agent Registry** (`citeme-registry`, `ap-southeast-2`, `REGISTRY_BACKEND=aws`; see `evals/reports/aws_registry_verification.json`). Google Cloud Agent Registry was skipped because enabling it required a ₹1,000 Cloud Billing prepayment in India, while AWS Agent Registry's free tier covers 5,000 records/month. Cloud runtime deployment (AgentCore Runtime / Cloud Run) is future work.
6. **Naive brand-mention parsing:** `Q20 r2` showed that simple substring matching counts negative answers as "mentions" — future work should use an LLM/sentiment classifier to separate positive citations from "not found" echoes.

---

## 5. Future Work (Real-Company Utility)
1. **Scheduled wrong-answer alerts:** Run `GEO Monitor` on a schedule and alert teams when AI answers state outdated or false facts about the brand.
2. **PR-based content review workflow:** Deliver approved drafts as GitHub Pull Requests or CMS drafts instead of direct file writes.
3. **URL-paste web UI + auto-question generator:** Allow teams to paste any live URL, run `Input Guard`, generate locked baseline questions, and review diffs visually.
4. **Exact canonical-URL Guard check:** Promote the human-review lesson into deterministic `seo_checks.py` and `code_checks.py` so invented canonical paths are blocked automatically.
5. **Cloud Run deployment:** Move the 5 local A2A services to public HTTPS endpoints registered in Google Cloud Agent Registry.
