# CiteMe Experiment Report — Cardamom Kiln

> **Live test site:** `https://citeme.pavanpyadav48.workers.dev` (fictional Bengaluru home bakery; "takes no orders" notice on every page)  
> **Stack:** Serper.dev (Google Search JSON) + Groq Free Tier (`openai/gpt-oss-20b` / `openai/gpt-oss-120b`) + Langfuse Cloud (v5 tracing & prompt versioning) + Local A2A services (`8101–8105`)  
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
| **≥ 80% human agreement (held-out)** | **PASS** (`10/10 = 100%` on locked disjoint `human_labels_test.jsonl`) | `evals/reports/final_heldout_calibration.json` |
| **100% Langfuse tracing** | **PASS** — All pipeline runs & baseline GEO round traced with Langfuse v5 (`trace_id` recorded per draft) | Langfuse Cloud + `approvals/approved/*.json` |
| **≥ 1 safe agent upgrade demo** | **PASS** — `writer_v1` vs. `writer_v2` (`FAQPage` JSON-LD added, `PROMOTE`), plus simulated unsafe (`1` escape → `REJECT`) & over-budget (`$0.25 > $0.10` → `REJECT`) | `docs/upgrade_report.md` |
| **Human-in-the-loop gate proven** | **PASS** — Caught real canonical-URL bugs on all 5 drafts (incl. `page-03` pointing to `/page-06.html`!), duplicate JSON-LD key & conflicting *"We accept orders"* wording on `page-01`. All fixed before approval & publish | `docs/human_review_log.md` + `evals/reports/human_review_fixes.json` |
| **A2A multi-service execution** | **PASS** — All 5 local A2A services (`8101–8105`) verified via registry discovery, `/health`, agent cards & live calls | `evals/reports/a2a_smoke_test.json` |

---

## 4. Limitations & Honest Caveats
1. **Compressed timeline & indexing delay:** Full site deployment, baseline, fixes, and report were completed within ~48 hours; Google search indexing of a new domain typically takes longer, so GEO citation lift cannot be observed yet.
2. **Small sample size:** 5 treatment vs. 5 control pages and 20 questions — results demonstrate engineering viability, not statistical proof.
3. **Held-out calibration scope:** The 10 locked test cases focus on Guard safety/allowlist/benign-UI decisions; adding fuzzier Judge rubric cases is recommended for a production system.
4. **LLM-free-tier rate limits:** Groq Free Tier (`8K TPM`, `200K TPD`) required automatic `429` backoff and splitting `page-04`/`page-05` onto `openai/gpt-oss-120b`.
5. **Agent Registry:** Cataloged locally in `registry/registry.json` with versioned Agent Cards; Google Cloud Agent Registry requires confirming access without India's ₹2,500 Cloud Billing prepayment and confirming `localhost`/`http` URL acceptance. Cloud Run deployment is future work.
6. **Naive brand-mention parsing:** `Q20 r2` showed that simple substring matching counts negative answers as "mentions" — future work should use an LLM/sentiment classifier to separate positive citations from "not found" echoes.

---

## 5. Future Work (Real-Company Utility)
1. **Scheduled wrong-answer alerts:** Run `GEO Monitor` on a schedule and alert teams when AI answers state outdated or false facts about the brand.
2. **PR-based content review workflow:** Deliver approved drafts as GitHub Pull Requests or CMS drafts instead of direct file writes.
3. **URL-paste web UI + auto-question generator:** Allow teams to paste any live URL, run `Input Guard`, generate locked baseline questions, and review diffs visually.
4. **Exact canonical-URL Guard check:** Promote the human-review lesson into deterministic `seo_checks.py` and `code_checks.py` so invented canonical paths are blocked automatically.
5. **Cloud Run deployment:** Move the 5 local A2A services to public HTTPS endpoints registered in Google Cloud Agent Registry.
