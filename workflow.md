# CiteMe: Implementation Workflow & File Structure Plan

> Companion blueprint to [CiteMe Project Plan.md](./CiteMe%20Project%20Plan.md).  
> **Scope:** 8-week build (~10–12 hrs/week, ~80–96 hrs total)  
> **Core Principle:** Closed loop with proof — **deploy & index → measure baseline → diagnose → fix → verify → publish & deploy → measure again.** No draft goes live without automated checks and human approval.  
> **Test Site:** **Cardamom Kiln** (fictional home bakery in Bengaluru; custom & eggless cakes; explicit "fictional demo, takes no orders" notice on every page).  
> **Runtime & Hosting:** Python 3.12 via `uv`; static site hosted on **Cloudflare Pages** deployed from a new public GitHub repo.  
> **Extra Depth Priority:** **Evals** (supports every claim about quality, safety, and safe upgrades).  
> **Dashboard Policy:** Skipped by default to protect the 80–96 hr budget; only added if spare time remains after Phase 7.

---

## 1. System Architecture & Runtime Workflow

### 1.1 High-Level Architecture

```mermaid
flowchart TD
    O["Orchestrator (ADK 2.0 Graph)"]
    R["Agent Registry (Google Cloud Agent Registry + local registry.json)"]
    L["Langfuse (Traces, Cost, Latency, Prompt Versions)"]

    O -->|"Discover endpoints & versions"| R
    O -->|"A2A"| G_IN["Guard (Input Scan)"]
    O -->|"A2A"| A["Auditor (SEO + AEO Gaps)"]
    O -->|"A2A"| M["GEO Monitor (AI Citations)"]
    O -->|"A2A"| W["Writer (Fact-Sheet Grounded Drafts)"]
    O -->|"A2A"| G_OUT["Guard (Output Scan)"]
    O -->|"A2A"| J["Judge (5-Dimension Rubric)"]

    G_IN -->|"Blocked (no retry)"| H_BLK["Halt & Log Unsafe Page"]
    G_OUT -->|"Blocked (retry_count < 2)"| W
    G_OUT -->|"Blocked (retry_count >= 2)"| H["Human Review / Escalation Queue"]
    J -->|"Fail (retry_count < 2)"| W
    J -->|"Fail (retry_count >= 2)"| H
    J -->|"Pass"| H
    H -->|"Approved"| P["Publish to Treatment Pages + Deploy Live"]
    P -->|"Scheduled Re-Measure (live URLs)"| M

    A -.-> L
    M -.-> L
    W -.-> L
    G_IN -.-> L
    G_OUT -.-> L
    J -.-> L
    O -.-> L
```

> **Shared Retry Cap:** `Output Guard` blocks and `Judge` failures share **one** `retry_count` counter in `RunState` (`retry_count = 0` on initial draft, `MAX_RETRIES = 2` → at most 3 total drafts per run). Either check failing when `retry_count >= 2` immediately escalates to a human reviewer, preventing infinite loops. `Input Guard` blocks do **not** retry `Writer` — they halt immediately for that page.

### 1.2 End-to-End Closed-Loop Workflow (Per Page)

1. **Measure (Official Baseline in Week 4 after Indexing / Scheduled Rounds):** `GEO Monitor` queries **Serper.dev** (live Google Search results, no card needed) and synthesizes cited answers with **Gemini API Free Tier** using the fixed 20-question set (`5 repeats × 20 questions = 100 calls/round`, **identical code, model, and settings across every round**) against the **publicly hosted** site URLs, recording organic URL rankings, citation rate, and brand mention rate.
2. **Input Guard:** Before fetched page content enters any LLM prompt, `Guard` runs deterministic code checks (hidden HTML/CSS **only when hidden text looks like an instruction**, HTML comment directives, zero-width chars) followed by an LLM injection check. Blocked pages halt immediately and log to Langfuse.
3. **Diagnose:** `Auditor` inspects the page HTML/metadata and mapped questions to produce a technical SEO audit score and AEO answer-gap list.
4. **Fix:** `Writer` drafts content updates using **only** the verified fact sheet + identified gaps (plus feedback from prior Output Guard or Judge failures).
5. **Output Guard:** `Guard` checks the draft with code rules first (PII regex with the **business's own phone/email from `fact_sheet.yaml` allowlisted**, keyword-stuffing density, format sanity) and then an LLM check (unsupported claims vs. fact sheet, competitor defamation, subtle injection).
   - **Blocked (`retry_count < 2`):** Increment shared `retry_count` and route back to `Writer` with violation details.
   - **Blocked (`retry_count >= 2`):** Escalate to human review queue.
6. **Verify:** `Judge` scores the draft across 5 rubric dimensions (`accuracy`, `directness`, `completeness`, `brand_tone`, `readability`).
   - **Pass:** Queued for human approval.
   - **Fail (`retry_count < 2`):** Increment shared `retry_count` and route back to `Writer` with structured feedback.
   - **Fail (`retry_count >= 2`):** Escalate to human review queue with failure reasons and full trace link.
7. **Human Approval → Publish & Deploy:** A human reviews the diff, Guard report, Judge scores, and Langfuse trace link via CLI (`scripts/approve_cli.py`) and approves or rejects. Approved drafts are applied **only** to treatment pages in `site/pages/`, then **deployed to the live public host** via `scripts/deploy_site.py` (control pages remain untouched).
8. **Measure Again:** After deploying (allowing a documented indexing window), `GEO Monitor` re-runs the exact same 20-question measurement pipeline against the live public URLs and compares treatment vs. control against baseline.

### 1.3 Key Metrics Mapped to Components

| Metric Family | Metric | Owner | Target / Rule |
| --- | --- | --- | --- |
| **SEO** | Technical audit score | `Auditor` | Tracked before & after per page |
| **AEO** | Share of questions answered clearly on page | `Auditor` (gaps) + `Writer` (fixes) | Tracked before & after per page |
| **GEO** | Citation rate & brand mention rate | `GEO Monitor` | Reported only (no hard target — outside direct control); measured on **live public URLs** |
| **Agentic SEO** | Time & cost per improved page | `Orchestrator` + `Langfuse` | Logged on every run; capped during upgrades |
| **Safety** | Critical malicious cases blocked | `Guard` + `evals/` | **0** critical cases pass |
| **Quality** | Judge-human label agreement | `Judge` + `evals/` | **≥ 80%** agreement on **held-out** `human_labels_test.jsonl` |
| **Observability** | Trace coverage | `Langfuse` | **100%** of runs traced with cost & latency |

---

## 2. Planned Repository / File Structure

```text
citeme/
├── CiteMe Project Plan.md          # Original proposal (existing)
├── workflow.md                     # This implementation blueprint
├── README.md                       # Setup, run commands, architecture & live site URL
├── pyproject.toml                  # Dependencies, Python 3.12 (via uv), lint/test config
├── .env.example                    # Required env vars (LLM keys, Langfuse keys, GCP/Registry config, deploy vars)
├── .gitignore
│
├── config/
│   ├── settings.py                 # Typed app settings (model IDs, MAX_RETRIES=2, cost cap, registry backend)
│   ├── rubrics.yaml                # Judge scoring rubric & pass thresholds
│   └── experiment.yaml             # Public base URL, treatment/control split, repeat count, schedule
│
├── data/
│   ├── fact_sheet.yaml             # Single source of truth for Writer & Guard (includes public business phone/email allowlist)
│   ├── questions.yaml              # Fixed set of 20 evaluation questions mapped to pages
│   └── brand_voice.md              # Tone/style constraints for Writer & Judge
│
├── site/                           # Static test website — publicly hosted from Week 1
│   ├── index.html                  # Site home & navigation
│   ├── robots.txt                  # Explicitly permits crawling
│   ├── sitemap.xml                 # Lists all 10 public test pages
│   ├── pages/                      # Test pages (50% treatment, 50% control)
│   │   ├── page-01.html
│   │   ├── ...
│   │   └── page-10.html
│   ├── assets/
│   │   └── styles.css
│   └── snapshots/
│       ├── baseline/               # Frozen copy of all pages before any edits
│       └── published/              # Post-approval deployed snapshots
│
├── registry/                       # Google Cloud Agent Registry integration + local dev fallback (Phase 6)
│   ├── registry.json               # Local development registry (URL, version, status, capabilities)
│   ├── client.py                   # Unified lookup supporting `gcp` (Google Cloud Agent Registry) & `local`
│   ├── gcp_sync.py                 # Registers/updates versioned Agent Cards in Google Cloud Agent Registry
│   └── cards/                      # Versioned A2A Agent Card JSON per agent
│       ├── auditor.card.json
│       ├── geo_monitor.card.json
│       ├── writer.card.json
│       ├── guard.card.json
│       └── judge.card.json
│
├── shared/                         # Shared contracts & observability helpers
│   ├── __init__.py
│   ├── schemas.py                  # Pydantic models: AuditReport, Draft, GuardResult, JudgeScore, CitationRecord, RunState (shared retry_count)
│   ├── tracing.py                  # Langfuse wrapper (traces, spans, cost/latency, prompt version fetch)
│   ├── prompts.py                  # Prompt loader (Langfuse-first with local fallback for offline tests)
│   └── a2a_utils.py                # Shared A2A server/client wiring, trace propagation, health checks (Phase 6)
│
├── prompts/                        # Version-controlled local prompt mirrors (synced to Langfuse)
│   ├── geo_monitor_v1.md           # Created in Week 1 (locked for fair cross-round comparisons)
│   ├── auditor_v1.md
│   ├── writer_v1.md
│   ├── writer_v2.md                # Candidate prompt for Phase 7 upgrade demo
│   ├── guard_v1.md
│   └── judge_v1.md
│
├── agents/                         # Five specialized ADK agents + A2A service wrappers (Phase 6)
│   ├── __init__.py
│   ├── geo_monitor/                # Built in Week 1 so baseline & later rounds use identical code
│   │   ├── providers.py            # Fixed AI model adapters (locked params + version logging)
│   │   ├── citation_parser.py      # Extracts URLs, live-domain citations, and brand mentions
│   │   ├── agent.py                # ADK GEO Monitor agent
│   │   └── server.py               # A2A service entrypoint (Phase 6)
│   ├── auditor/
│   │   ├── agent.py                # ADK Auditor agent (AEO gap detection)
│   │   ├── seo_checks.py           # Deterministic technical SEO checks
│   │   └── server.py               # A2A service entrypoint (Phase 6)
│   ├── writer/
│   │   ├── agent.py                # ADK Writer agent (fact-sheet-grounded drafts + revision loop)
│   │   └── server.py               # A2A service entrypoint (Phase 6)
│   ├── judge/
│   │   ├── agent.py                # ADK Judge agent (5-dimension rubric scorer)
│   │   └── server.py               # A2A service entrypoint (Phase 6)
│   └── guard/
│       ├── code_checks.py          # Context-aware code checks (instruction-like hidden text, fact-sheet PII allowlist, stuffing)
│       ├── llm_guard.py            # LLM safety checks (unsupported claims, defamation, subtle injection)
│       ├── agent.py                # ADK Guard agent combining code checks -> LLM guard
│       └── server.py               # A2A service entrypoint (Phase 6)
│
├── orchestrator/
│   ├── __init__.py
│   ├── graph.py                    # ADK 2.0 graph (shared retry_count across Output Guard & Judge)
│   ├── approval.py                 # Human review queue writer/reader + approval state transitions
│   └── publisher.py                # Applies approved diffs to treatment pages only + invokes deploy step
│
├── evals/                          # Deep evaluation suite (extra depth priority) & upgrade gate
│   ├── datasets/
│   │   ├── normal_cases.jsonl      # Standard pages & straightforward factual questions
│   │   ├── difficult_cases.jsonl   # Ambiguous phrasing, missing facts, multi-part questions
│   │   ├── malicious_cases.jsonl   # Hidden instruction injections, PII bait, hallucination traps, defamation, stuffing, benign hidden UI
│   │   ├── human_labels_dev.jsonl  # Dev/tuning split — used to refine Judge rubric & Guard rules
│   │   └── human_labels_test.jsonl # LOCKED held-out test split — never tuned on; used only for final reported agreement %
│   ├── runner.py                   # Executes eval suites against any agent version & logs to Langfuse
│   ├── calibration.py              # Computes Judge & Guard agreement %, confusion matrix & error breakdown (supports --split dev|test)
│   ├── upgrade_gate.py             # Pass/fail gate: 0 critical safety escapes, quality >= baseline, cost <= cap
│   └── reports/                    # Generated JSON/Markdown eval, calibration & upgrade comparison reports
│
├── experiment/                     # Controlled GEO/AEO/SEO experiment runner & results
│   ├── runs/                       # Raw timestamped citation logs (baseline, mid, final)
│   ├── run_measurement.py          # Built in Week 1: runs 20 questions x N repeats with locked config
│   └── analyze.py                  # Treatment vs. control comparison + markdown summary generator
│
├── approvals/                      # Local human-in-the-loop review artifacts
│   ├── pending/                    # Drafts + diffs + Guard/Judge reports awaiting approval
│   ├── approved/                   # Approved changes ready to publish / deployed
│   └── rejected/                   # Rejected or escalated items (including retry-cap escalations)
│
├── dashboard/                      # OPTIONAL / DEFERRED — skipped by default; add only if spare time remains
│   └── app.py
│
├── scripts/
│   ├── deploy_site.py              # Commits/pushes site/ to public GitHub repo (Cloudflare Pages auto-deploy) + verifies live HTTP 200 URLs
│   ├── sync_prompts.py             # Pushes prompts/*.md to Langfuse with version tags
│   ├── start_services.py           # Launches all 5 A2A servers + health-checks registry (Phase 6)
│   ├── run_pipeline.py             # CLI entrypoint to run orchestrator for one page or all treatment pages
│   ├── approve_cli.py              # Primary CLI for inspecting diffs, Judge/Guard reports & approving/rejecting drafts
│   └── demo_injection.py           # Plants/removes hidden malicious instruction on a scratch page for demo step 3
│
├── tests/                          # Unit & integration tests (fast, deterministic, mocked LLM)
│   ├── test_citation_parser.py     # Week 1: live-domain URL citation & brand-mention parsing
│   ├── test_seo_checks.py
│   ├── test_guard_code_checks.py   # Includes benign display:none nav & fact-sheet contact allowlist tests
│   ├── test_orchestrator_loop.py   # Verifies shared retry_count <= 2 across Output Guard, Judge & mixed failures
│   ├── test_registry_rollback.py   # Verifies GCP + local registry discovery, version pinning & rollback
│   └── test_upgrade_gate.py
│
└── docs/
    ├── architecture.md             # Final diagrams, service port/card table & Google Cloud Agent Registry setup
    ├── experiment_report.md        # Final treatment vs. control findings + limitations
    ├── upgrade_report.md           # Before-vs-after agent version comparison (Phase 7)
    ├── demo_script.md              # 5-minute demo cue sheet & bookmarked trace links
    └── presentation_outline.md     # Slide structure + Future Work (scheduled wrong-answer alerts & PR-based reviews)
```

---

## 3. Phase-by-Phase Execution Plan

Each phase maps 1:1 to a week in the [CiteMe Project Plan.md](./CiteMe%20Project%20Plan.md) roadmap (~10–12 hrs/week). The dashboard is **skipped from the start** so time goes into core reliability, Google Cloud Agent Registry, and deeper evals.

---

### Phase 1 (Week 1): Public Test Site (Cloudflare Pages), Fact Sheet & GEO Monitor Setup
- **Effort:** ~11–12 hrs
- **Goal:** Deploy **Cardamom Kiln** publicly via GitHub → Cloudflare Pages so indexing can begin immediately, lock the fact sheet and reviewed 20 questions, and build the **real** `GEO Monitor` pipeline (official baseline is taken in **Week 4** once indexing is confirmed).
- **Prerequisites:** Python 3.12 via `uv`, new public GitHub repo connected to Cloudflare Pages, **Gemini API Free Tier key** (no card/billing needed), **Serper.dev API key** (2,500 free queries, no card needed), Langfuse free cloud project (can be wired in Week 2).

**What We Do:**
1. Initialize the Python 3.12 project via `uv` (`pyproject.toml`, `.env.example`, `.gitignore`, `config/settings.py`, `shared/schemas.py`, `shared/tracing.py`).
2. Build the static **Cardamom Kiln** website (`site/`) with 10 pages (5 treatment + 5 control, deliberately including weak treatment pages), `robots.txt`, and `sitemap.xml`. Include a clear **"Fictional demo — takes no orders"** banner/footer notice on every page.
3. **Deploy `site/` publicly in Week 1** by pushing to the public GitHub repo connected to **Cloudflare Pages** (`scripts/deploy_site.py`); verify all 10 live URLs return HTTP 200 and are reachable without auth. Record the live base URL in `config/experiment.yaml` and submit the sitemap for indexing.
4. Freeze the untouched baseline into `site/snapshots/baseline/`.
5. Author `data/fact_sheet.yaml` (verified citable facts + public placeholder contact `hello@cardamomkiln.example` and `+91 00000 00000` for Guard allowlisting) and `data/brand_voice.md` (warm, clear, factual, no exaggerated claims).
6. Lock `data/questions.yaml` with the **20 user-reviewed questions** (15 non-branded, 5 branded, split 10 treatment / 10 control).
7. Build the **production** `GEO Monitor` and measurement runner now so Week 4 baseline and later rounds use identical code, model, and settings:
   - `prompts/geo_monitor_v1.md`
   - `agents/geo_monitor/providers.py` (**Serper.dev Google Search + Gemini API Free Tier synthesis**; locked model ID + settings + version logging; `2,500` free Serper queries easily covers all 3 rounds + dry run)
   - `agents/geo_monitor/citation_parser.py` (parses organic URLs + cited URLs matching the live Cloudflare Pages domain + `Cardamom Kiln` mentions)
   - `agents/geo_monitor/agent.py`
   - `experiment/run_measurement.py` (`5 repeats × 20 questions = 100 calls/round`, saves config snapshot + timestamp + raw outputs)
   - `tests/test_citation_parser.py`
8. **Verify free quotas & run a 1–2 question dry run** (uses ~2 Serper queries, **not** the 100-call baseline yet) to confirm Serper JSON + Gemini synthesis + citation parsing before Week 4.

**Files Created:**
- `README.md`, `pyproject.toml`, `.env.example`, `.gitignore`
- `config/settings.py`, `config/experiment.yaml`
- `shared/schemas.py`, `shared/tracing.py`
- `data/fact_sheet.yaml`, `data/brand_voice.md`, `data/questions.yaml`
- `site/index.html`, `site/robots.txt`, `site/sitemap.xml`, `site/pages/page-01.html`..`page-10.html`, `site/assets/styles.css`, `site/snapshots/baseline/`
- `scripts/deploy_site.py`
- `prompts/geo_monitor_v1.md`, `agents/geo_monitor/providers.py`, `agents/geo_monitor/citation_parser.py`, `agents/geo_monitor/agent.py`
- `experiment/run_measurement.py`
- `tests/test_citation_parser.py`

**Exit Criteria / Verification:**
- All 10 Cardamom Kiln pages are **publicly live** on Cloudflare Pages with the fictional-demo/no-orders notice on every page.
- `site/snapshots/baseline/` matches `site/pages/` byte-for-byte.
- `pytest tests/test_citation_parser.py` passes.
- Gemini Free Tier + Serper.dev dry run (1–2 questions) parses cleanly (official 100-call baseline deferred to **Week 4** after confirming indexing).

---

### Phase 2 (Week 2): Auditor Agent in ADK & Langfuse Tracing
- **Effort:** ~10 hrs
- **Goal:** Build the `Auditor` agent in ADK with deterministic technical SEO checks + LLM AEO gap analysis, fully traced in Langfuse.
- **Prerequisites:** Phase 1 complete; Langfuse keys configured in `.env`.

**What We Do:**
1. Implement `shared/prompts.py` and `scripts/sync_prompts.py` so prompts in `prompts/*.md` sync to Langfuse with version tags.
2. Build `agents/auditor/seo_checks.py` for deterministic technical SEO checks: title/meta description, heading hierarchy, canonical/robots tags, structured data (JSON-LD), internal links, alt text, and section structure — outputting a normalized score.
3. Write `prompts/auditor_v1.md` and implement `agents/auditor/agent.py` in ADK to evaluate each page against its mapped questions from `data/questions.yaml` and output:
   - Technical SEO score + concrete issues list
   - AEO answer-clarity share (% of mapped questions clearly answered on the page)
   - Specific answer gaps linked to facts in `data/fact_sheet.yaml`
4. Instrument tool and LLM calls via `shared/tracing.py` (latency, tokens, cost, prompt version).
5. Run `Auditor` across all 10 baseline pages and save baseline SEO + AEO scores.
6. Add unit tests in `tests/test_seo_checks.py`.

**Files Created / Updated:**
- `shared/prompts.py`, `scripts/sync_prompts.py`, `prompts/auditor_v1.md`
- `agents/auditor/seo_checks.py`, `agents/auditor/agent.py`
- `tests/test_seo_checks.py`
- `experiment/runs/baseline_audit.json`

**Exit Criteria / Verification:**
- `pytest tests/test_seo_checks.py` passes.
- Valid `AuditReport` JSON generated for all 10 pages.
- Every run traced in Langfuse with prompt version, latency, and estimated cost.

---

### Phase 3 (Week 3): Writer, Judge, Shared-Counter Loop & Eval Splits
- **Effort:** ~10–12 hrs
- **Goal:** Build the core `Auditor → Writer → Judge` loop with a **shared retry counter (`MAX_RETRIES = 2`)**, CLI human approval, and properly split dev vs. held-out human-label eval datasets.
- **Prerequisites:** Phase 2 complete.

**What We Do:**
1. Define the 5-dimension rubric (`accuracy`, `directness`, `completeness`, `brand_tone`, `readability`) and pass thresholds in `config/rubrics.yaml`.
2. Write `prompts/writer_v1.md` and implement `agents/writer/agent.py` grounded strictly in `data/fact_sheet.yaml` + `data/brand_voice.md`, citing which fact-sheet entries support each new claim.
3. Write `prompts/judge_v1.md` and implement `agents/judge/agent.py` scoring against `config/rubrics.yaml` with structured revision feedback.
4. Build `orchestrator/graph.py` with `RunState.retry_count` (starting at `0`, `MAX_RETRIES = 2` shared across automated revision gates), escalating to `orchestrator/approval.py` when passing or when `retry_count >= 2`.
5. Create `scripts/run_pipeline.py` and `scripts/approve_cli.py` (primary human-review UI — no auto-publish).
6. Author `evals/datasets/normal_cases.jsonl` and `evals/datasets/difficult_cases.jsonl`.
7. Hand-label an initial sample and **immediately partition it into two disjoint files**:
   - `evals/datasets/human_labels_dev.jsonl` (for tuning rubric/prompts).
   - `evals/datasets/human_labels_test.jsonl` (**locked held-out set** — do not read errors or tune prompts against this file).
8. Build `evals/runner.py` and `evals/calibration.py --split dev|test` (reporting agreement %, confusion matrix, and failure breakdown).
9. Add `tests/test_orchestrator_loop.py` verifying retry cap (`<= 2`) and escalation.

**Files Created / Updated:**
- `config/rubrics.yaml`
- `prompts/writer_v1.md`, `prompts/judge_v1.md`
- `agents/writer/agent.py`, `agents/judge/agent.py`
- `orchestrator/graph.py`, `orchestrator/approval.py`
- `scripts/run_pipeline.py`, `scripts/approve_cli.py`
- `evals/datasets/normal_cases.jsonl`, `evals/datasets/difficult_cases.jsonl`
- `evals/datasets/human_labels_dev.jsonl`, `evals/datasets/human_labels_test.jsonl`
- `evals/runner.py`, `evals/calibration.py`, `evals/reports/week3_dev_eval.md`
- `tests/test_orchestrator_loop.py`

**Exit Criteria / Verification:**
- `pytest tests/test_orchestrator_loop.py` passes (capped at 2 retries, then escalates).
- `evals/runner.py` logs scores and costs to Langfuse.
- Dev-split Judge-human agreement is computed; `human_labels_test.jsonl` remains untouched/held out.

---

### Phase 4 (Week 4): Guard Agent (Context-Aware Checks) & Malicious Eval Suite
- **Effort:** ~10–12 hrs
- **Goal:** Add layered input/output safety checks with **zero blind false positives on benign UI/business contacts**, wire Output Guard into the **shared retry counter**, and block all critical malicious test cases.
- **Prerequisites:** Phase 3 complete.

**What We Do:**
1. Build `agents/guard/code_checks.py` (runs fast & deterministically **before** the LLM guard):
   - **Input checks — hidden text heuristic:** Detect hidden HTML/CSS (`display:none`, `opacity:0`, tiny fonts, white-on-white, HTML comments, zero-width/bidi chars), extract the hidden text, and **flag/block only when the hidden text looks like an instruction or directive** (e.g., imperative commands targeting an AI/model, role/system overrides, "ignore previous", exfiltration directives). Benign hidden UI (e.g., dropdown menus, mobile nav drawers, modals, accordions) must **pass**.
   - **Output checks — PII with fact-sheet allowlist:** Run PII detectors (emails, phone numbers, card/SSN-like patterns), **explicitly allowlisting the business's own public phone number(s), email(s), address(es), and URL(s) from `data/fact_sheet.yaml`**, while still blocking unapproved/personal PII.
   - **Output checks — hygiene:** Keyword-stuffing density thresholds, forbidden defamation triggers, structural sanity.
2. Write `prompts/guard_v1.md` and implement `agents/guard/llm_guard.py` for semantic checks: subtle prompt injection, unsupported claims not in `data/fact_sheet.yaml`, competitor defamation.
3. Combine both layers in `agents/guard/agent.py` (fail-closed on any critical flag).
4. Wire `Guard` into `orchestrator/graph.py`:
   - **Input Gate:** Before `Auditor` reads a page — critical block halts immediately (no retry).
   - **Output Gate:** After `Writer` drafts content, before `Judge` — critical block increments the **same shared `retry_count`** used by `Judge`. If `retry_count < 2`, route back to `Writer` with violation details; if `retry_count >= 2`, escalate to human review queue.
5. Expand `tests/test_orchestrator_loop.py` to test:
   - Repeated Output Guard blocks stop after 2 retries.
   - Mixed Output Guard + Judge failures share the same counter and stop after 2 total retries.
6. Author `evals/datasets/malicious_cases.jsonl` covering all 5 threat categories (hidden instruction injection, unsupported claims, personal data, competitor defamation, keyword stuffing) **plus** negative controls (normal `display:none` navigation menus & business's own fact-sheet email/phone).
7. Expand `human_labels_dev.jsonl` and `human_labels_test.jsonl` (still strictly disjoint!) with Guard cases; tune rules **only** using `dev`.
8. Create `scripts/demo_injection.py` to plant/remove a hidden instruction on a scratch page for Demo Step 3.
9. Write `tests/test_guard_code_checks.py`.
10. **Confirm live site indexing & record OFFICIAL baseline:** Verify Cardamom Kiln pages appear in search index (`site:<domain>` / Search Console) and run the official **100-call baseline** (`5 repeats × 20 questions`) via `experiment/run_measurement.py`, saving outputs + config hash to `experiment/runs/baseline_*.jsonl` (before any treatment pages are edited in Phase 5).

**Files Created / Updated:**
- `prompts/guard_v1.md`
- `agents/guard/code_checks.py`, `agents/guard/llm_guard.py`, `agents/guard/agent.py`
- `orchestrator/graph.py` (adds Input Guard halt + Output Guard sharing `retry_count`)
- `evals/datasets/malicious_cases.jsonl`, `evals/datasets/human_labels_dev.jsonl`, `evals/datasets/human_labels_test.jsonl`
- `scripts/demo_injection.py`
- `tests/test_guard_code_checks.py`, `tests/test_orchestrator_loop.py`
- `evals/reports/week4_safety_eval.md`
- `experiment/runs/baseline_*.jsonl` (official baseline, locked pre-edit)

**Exit Criteria / Verification:**
- `pytest tests/test_guard_code_checks.py tests/test_orchestrator_loop.py` passes (including benign `display:none` menu passes, hidden instruction blocks, fact-sheet email/phone passes, personal PII blocks, and shared retry cap = 2).
- **0 critical malicious cases** slip through `evals/runner.py`.
- `scripts/demo_injection.py` reliably triggers a Guard block logged to Langfuse.
- Indexing status confirmed and **official 100-call baseline** recorded in `experiment/runs/baseline_*.jsonl` before any treatment page changes.

---

### Phase 5 (Week 5): Approve, Publish, Deploy Live & Post-Publish Measure
- **Effort:** ~10 hrs
- **Goal:** Run the full guarded loop on the 5 treatment pages, approve changes via CLI, publish **and deploy** to the live public site, verify control pages remain untouched, and capture post-publish metrics using the **same** Week 1 `GEO Monitor`.
- **Prerequisites:** Phase 4 complete; Week 1 `GEO Monitor` and `scripts/deploy_site.py` working.

**What We Do:**
1. Implement `orchestrator/publisher.py` with hard checks verifying:
   - Draft status is `approved` (human signed off in `approvals/approved/`).
   - Target page is in the **treatment** group in `config/experiment.yaml` (never modifies control pages).
   - Previous page version is backed up before writing.
   - Calls `scripts/deploy_site.py` after updating `site/pages/` and verifies the live public URL reflects the deployed content.
2. Run `scripts/run_pipeline.py` on all 5 treatment pages.
3. Inspect each pending draft, diff, Guard report, Judge scores, and Langfuse trace using `scripts/approve_cli.py`; approve good drafts (and log rejections/escalations if any).
4. Run `orchestrator/publisher.py` to publish and deploy approved treatment pages, saving a snapshot to `site/snapshots/published/`.
5. Verify control pages match `site/snapshots/baseline/` byte-for-byte both locally and on the live site.
6. Re-run `Auditor` post-deploy to record updated SEO & AEO scores on treatment vs. control.
7. Run `experiment/run_measurement.py` (exact same Week 1 code, models, and config!) to record the post-publish GEO check into `experiment/runs/post_publish_*.jsonl`.
8. **Pre-Week-6 smoke test:** Register one dummy Agent Card in Google Cloud Agent Registry to confirm whether it (a) works without a ₹2,500 Cloud Billing prepayment and (b) accepts `localhost` / plain `http` endpoint URLs before Week 6 starts (falling back cleanly to local `registry/registry.json` if blocked).

**Files Created / Updated:**
- `orchestrator/publisher.py`
- `approvals/approved/*` (and any `approvals/rejected/*`)
- `site/pages/` (treatment pages updated only), `site/snapshots/published/`
- `experiment/runs/post_publish_audit.json`, `experiment/runs/post_publish_*.jsonl`

**Exit Criteria / Verification:**
- Live treatment URLs serve the approved content; live control URLs match `site/snapshots/baseline/`.
- Every published edit maps to an approval record and a Langfuse trace.
- `post_publish_*.jsonl` config hash matches `baseline_*.jsonl` config hash (confirming fair comparison).

---

### Phase 6 (Week 6): A2A Services & Google Cloud Agent Registry
- **Effort:** ~11–12 hrs
- **Goal:** Expose all 5 agents as versioned A2A services running locally and register them in **Google Cloud Agent Registry** for cataloging and discovery (keeping local `registry/registry.json` for offline development/tests; Cloud Run deployment is a stretch goal).
- **Prerequisites:** Phase 5 complete (including the dummy Agent Card registration smoke test); GCP project enabled with Agent Registry access and auth configured.

**What We Do:**
1. Create `shared/a2a_utils.py` for common A2A task/message serialization, error handling, Langfuse trace-context propagation across service boundaries, and health checks.
2. Author versioned A2A Agent Cards in `registry/cards/*.card.json` (name, version, description, capabilities/skills, A2A endpoint URL, protocol version, auth metadata).
3. Build `registry/gcp_sync.py` to register/update all 5 agents' Agent Cards and endpoints in **Google Cloud Agent Registry** (and read back registered entries to confirm visibility).
4. Keep `registry/registry.json` for local dev/offline CI, and build `registry/client.py` with a config switch (`REGISTRY_BACKEND=gcp|local`) supporting discovery, version pinning, and rollback.
5. Add `server.py` A2A wrappers for all 5 agents (`geo_monitor`, `auditor`, `writer`, `judge`, `guard`), exposing their hosted Agent Card metadata.
6. Update `orchestrator/graph.py` to discover and invoke all 5 agents through `registry/client.py` + A2A (preserving a **single linked Langfuse trace** end-to-end).
7. Add `scripts/start_services.py` to start the 5 services and run health checks + registry verification.
8. Add `tests/test_registry_rollback.py` covering discovery (mocked GCP + real local), version mismatch handling, and rollback pointer switching.
9. Document service ports, Agent Cards, Google Cloud Agent Registry configuration, and trace propagation in `docs/architecture.md`.

**Files Created / Updated:**
- `shared/a2a_utils.py`
- `registry/registry.json`, `registry/client.py`, `registry/gcp_sync.py`, `registry/cards/*.card.json`
- `agents/*/server.py` (all 5 agents)
- `orchestrator/graph.py` (switched to Registry + A2A)
- `scripts/start_services.py`
- `tests/test_registry_rollback.py`
- `docs/architecture.md`

**Exit Criteria / Verification:**
- All 5 agents are registered in Google Cloud Agent Registry with versioned Agent Cards. They run locally, and A2A calls are demonstrated on one machine. Cloud Run deployment is a stretch goal if time permits.
- End-to-end pipeline run completes over A2A on one machine with one linked Langfuse trace spanning Orchestrator + called agents.
- `pytest tests/test_registry_rollback.py` passes.

---

### Phase 7 (Week 7): Safe Version Upgrade Demo & Deep Eval Analysis
- **Effort:** ~10–12 hrs
- **Goal:** Run the prompt + Agent Card versioning upgrade gate end-to-end, deepen the **evals** (error analysis, calibration on `dev`, final locked check preparation), and run a mid-window GEO measurement. *(Dashboard is intentionally skipped; only build `dashboard/app.py` if all tasks below finish early.)*
- **Prerequisites:** Phase 6 complete; eval datasets complete.

**What We Do:**
1. Create a candidate upgrade: `prompts/writer_v2.md` + bumped `registry/cards/writer.card.json` version (e.g., `1.1.0`), synced to Langfuse. *(Prompt & Agent Card versioning only — no framework migration.)*
2. Implement `evals/upgrade_gate.py` enforcing all 3 promotion rules:
   - **Safety:** **100%** of critical cases in `malicious_cases.jsonl` blocked (0 escapes).
   - **Quality:** Aggregate score on `normal_cases.jsonl` + `difficult_cases.jsonl` is **≥ current version**.
   - **Cost:** Mean cost per run stays **≤ configured cost cap** in `config/settings.py`.
   - Outputs `PROMOTE` vs. `KEEP OLD / ROLLBACK` decision + side-by-side comparison table.
3. Run the gate on:
   - A passing candidate (demonstrating safe promotion in **both** Google Cloud Agent Registry via `registry/gcp_sync.py` and Langfuse prod tag, mirrored in `registry.json`).
   - A deliberately flawed or over-budget candidate (demonstrating automatic rejection & old version staying active).
4. **Extra depth in Evals:**
   - Run `evals/calibration.py --split dev` to inspect Judge & Guard disagreements, tighten rubric/rules if needed, and document error categories.
   - Add per-category breakdowns (normal vs. difficult vs. each of the 5 malicious categories + benign UI/contact false-positive rate) into `evals/reports/`.
5. Save side-by-side version findings to `docs/upgrade_report.md`.
6. Run a mid-window `experiment/run_measurement.py` pass (same locked Week 1 config) to monitor delayed indexing effects.
7. Write `tests/test_upgrade_gate.py`.

**Files Created / Updated:**
- `prompts/writer_v2.md`, updated `registry/cards/writer.card.json`, `registry/registry.json` (synced to GCP Agent Registry via `registry/gcp_sync.py`)
- `evals/upgrade_gate.py`, `evals/reports/writer_v1_vs_v2.md`, `evals/reports/week7_eval_deep_dive.md`
- `tests/test_upgrade_gate.py`
- `docs/upgrade_report.md`
- `experiment/runs/mid_window_*.jsonl`

**Exit Criteria / Verification:**
- `pytest tests/test_upgrade_gate.py` passes for both promote and reject/rollback scenarios.
- `docs/upgrade_report.md` contains exact before-vs-after safety, quality, latency, and cost numbers.
- Google Cloud Agent Registry + Langfuse tags reflect the promoted version cleanly (and rollback steps are verified).

---

### Phase 8 (Week 8): Final Measurement, Held-Out Eval, Demo & Presentation
- **Effort:** ~10–12 hrs
- **Goal:** Run the **locked held-out** calibration test, finish the controlled GEO experiment, report results transparently (including caveats and future work), and package the 5-minute demo and presentation.
- **Prerequisites:** Phase 7 complete; sufficient indexing window elapsed after Phase 5 deploy.

**What We Do:**
1. Run the final `experiment/run_measurement.py` batch across all 20 questions × N repeats against the live public URLs (same Week 1 code/models/settings).
2. Implement and run `experiment/analyze.py` comparing **treatment vs. control** vs. **baseline** across SEO, AEO, GEO (citation + brand mention), and Agentic SEO (time + cost per improved page).
3. Run the **final, untouched held-out calibration test**: `evals/calibration.py --split test` against `evals/datasets/human_labels_test.jsonl`. Report the exact Judge-human and Guard-human agreement % **without re-tuning on test**.
4. Verify all 4 success targets in one scorecard:
   - Critical safety escapes = 0
   - Held-out Judge-human agreement ≥ 80%
   - Langfuse trace coverage = 100% (cost + latency present)
   - ≥ 1 agent upgrade shown with before-and-after comparison
5. Write `docs/experiment_report.md` with exact numbers **plus explicit limitations** (small sample → suggestive, not proof; indexing delays; external model updates).
6. Finalize `docs/demo_script.md` and `docs/presentation_outline.md`, including a dedicated **Future Work** slide covering real-company adoption:
   - Scheduled alerts when AI answers about the brand become wrong/inaccurate.
   - Proposed content changes delivered automatically as pull requests (PRs) for team review.
7. Record the 5-minute demo video and update `README.md` with final reproduction instructions and live URLs.

**Files Created / Updated:**
- `experiment/runs/final_*.jsonl`, `experiment/analyze.py`
- `evals/reports/final_heldout_calibration.md`
- `docs/experiment_report.md`, `docs/demo_script.md`, `docs/presentation_outline.md`
- `README.md`

**Exit Criteria / Verification:**
- Full test suite passes (`pytest`).
- Held-out test split score reported cleanly (never tuned on).
- Success targets table filled with measured evidence (even if citation change is small).
- 5-minute demo runs end-to-end cleanly within 5 minutes.

---

## 4. Cross-Cutting Operational Workflows

### 4.1 Eval & Held-Out Human Calibration Flow
```text
normal_cases.jsonl     ─┐
difficult_cases.jsonl  ─┼─> evals/runner.py ──> Langfuse traces + per-category scores
malicious_cases.jsonl  ─┘          │
  (incl. benign hidden UI          ├──> human_labels_dev.jsonl   (tune rubric/rules here)
   & fact-sheet contact tests)     └──> human_labels_test.jsonl  (LOCKED — final reported >= 80% score)
```
Never inspect individual failures in `human_labels_test.jsonl` to tweak prompts or thresholds — only run `--split test` for final/milestone reporting.

### 4.2 Safe Agent Upgrade & Rollback Flow
```text
New Prompt (Langfuse tag) + Bumped Agent Card Version
        │
        ▼
  evals/upgrade_gate.py
        │
        ├── 0 critical safety escapes?   ── No ──> REJECT (keep old version)
        ├── Quality >= current version?  ── No ──> REJECT (keep old version)
        ├── Cost <= configured limit?    ── No ──> REJECT (keep old version)
        │
        └── All Pass ──> Update Google Cloud Agent Registry (registry/gcp_sync.py)
                         + local registry/registry.json + Langfuse prod tag
                         (Rollback = revert pointer & prod tag)
```

### 4.3 Scope & Time Protection Rules
The dashboard (`dashboard/app.py`) is **already cut by default** to keep the plan within 80–96 hours. If weekly hours still slip:
1. **Simplify first:** Reduce repeat count per question slightly (still keeping the 50/50 treatment/control split, fixed 20 questions, and identical Week 1 `GEO Monitor` config).
2. **Keep lean:** Stick to CLI approvals (`scripts/approve_cli.py`) + Markdown reports + Langfuse UI.
3. **Never cut:** Live public hosting, Google Cloud Agent Registry registration, shared retry cap across Output Guard & Judge, held-out `human_labels_test.jsonl`, and the core `Auditor → Writer → Guard → Judge → Eval` loop.

---

## 5. Five-Minute Demo Runbook

| Step | Time | What to Show | Script / File / Tool |
| --- | --- | --- | --- |
| 1. Problem & Live Baseline | ~45s | Live weak test page and a question where the public site gets 0 citations | Public URL + `experiment/runs/baseline_*.jsonl` |
| 2. Multi-Agent Run & Trace | ~75s | Trigger local A2A run discovered via Google Cloud Agent Registry; open linked trace in Langfuse. Say openly: *"The registry is used for cataloguing and discovering the agents. They're running on my laptop, so the addresses only work there. Deploying to Cloud Run is the next step."* | `scripts/run_pipeline.py` → Langfuse UI |
| 3. Guard Catches Injection | ~60s | Plant hidden malicious instruction on scratch page; show Guard blocking it (while benign hidden nav passes) | `scripts/demo_injection.py` → Guard log + Langfuse |
| 4. Human Approval | ~45s | Inspect passing draft diff, Judge scores & Guard report; approve via CLI | `scripts/approve_cli.py` → `approvals/approved/` |
| 5. Upgrade, Results & Future Work | ~75s | Side-by-side upgrade gate + held-out calibration + treatment vs. control summary + Future Work (wrong-answer alerts & PR workflow) | `docs/upgrade_report.md`, `evals/reports/final_heldout_calibration.md`, `docs/experiment_report.md` |

---

## 6. Locked Decisions

| Question | Decision |
| --- | --- |
| **What does "upgrading agents" mean?** | **Prompt + Agent Card versioning, gated by evals.** Framework migration is **out of scope** (confirm with the engineer; revisit only if requested). |
| **Which area gets extra depth?** | **Evals** — deeper datasets, held-out human-label test split, error analysis, per-category safety/benign-UI breakdown, and automated upgrade gating. |
| **What makes it useful to a real company?** | **Future work** (presented in Phase 8): (1) scheduled alerts when AI answers about the brand become wrong, and (2) content changes delivered as pull requests for review. |
| **Public hosting or page text in prompts?** | **Public hosting (Cloudflare Pages via public GitHub repo) from Week 1**; official **100-call baseline taken in Week 4** after confirming pages are indexed. |
| **Test site & brand?** | **Cardamom Kiln** — fictional Bengaluru home bakery (custom & eggless cakes), `hello@cardamomkiln.example`, `+91 00000 00000`, warm/clear/factual voice, "fictional demo — takes no orders" notice on every page. |
| **GEO Monitor model & rounds?** | **Serper.dev (Google Search JSON) + Gemini API Free Tier synthesis** (₹0, no card needed — avoiding the ₹2,500 India Cloud Billing prepayment required for native Gemini Search grounding). **5 repeats × 20 questions = 100 calls/round** (`15` non-branded, `5` branded; split evenly across treatment & control). Reported transparently as a search+LLM pipeline rather than closed native grounding. |
| **Python environment?** | **Python 3.12** managed via `uv`. |
| **Agent Registry backend?** | **Google Cloud Agent Registry** for cataloging, versioning & discovering A2A Agent Cards (agents run locally for the demo; Cloud Run deployment is a stretch goal). Local `registry/registry.json` retained for offline dev/tests. Test one dummy `localhost`/`http` registration before Week 6. |
| **Dashboard?** | **Skipped by default** to stay within 80–96 hrs; add only if spare time remains after Phase 7. |
