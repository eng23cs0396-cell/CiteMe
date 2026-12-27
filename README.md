# CiteMe

A multi-agent system for AI-era search visibility (SEO, AEO, and GEO), built around a closed loop with proof: **deploy & index → measure baseline → diagnose → fix → verify → publish & deploy → measure again.**

- Original proposal: [CiteMe Project Plan.md](./CiteMe%20Project%20Plan.md)
- Implementation blueprint: [workflow.md](./workflow.md)

## Controlled Testbed: Cardamom Kiln
The `site/` folder contains **Cardamom Kiln**, a 10-page **fictional** home bakery in Bengaluru specializing in custom and eggless cakes (explicitly marked as a fictional demo that takes no orders).

- **Treatment group (`page-01` – `page-05`):** Intentionally thin/weak at baseline; improved via the agent loop after the Week 4 baseline.
- **Control group (`page-06` – `page-10`):** Kept unchanged throughout the experiment.
- **Public host:** Cloudflare Pages deployed from a public GitHub repo.

## Quick Setup (Phase 1)

Requires **Python 3.12** managed via `uv`.

```powershell
# Create Python 3.12 venv and install deps (including dev tools)
uv venv --python 3.12
uv pip install -e ".[dev,observability]"

# Copy env template and fill in GEMINI_API_KEY and SERPER_API_KEY
Copy-Item .env.example .env

# Run deterministic unit tests
uv run pytest
```

## Phase 1 Commands

```powershell
# Tiny 1-2 question dry run (uses ~2 Serper queries — NOT the official 100-call baseline)
uv run python -m experiment.run_measurement --limit 2 --repeats 1 --tag dry_run

# Full 100-call measurement round (official baseline is scheduled for Week 4 after indexing)
uv run python -m experiment.run_measurement --tag baseline

# Verify live public URLs (and optionally commit/push site/ to trigger Cloudflare Pages deploy)
uv run python -m scripts.deploy_site --verify-only
```

## Key Design Decisions
- **Zero-deposit stack:** `GEO Monitor` pairs **Serper.dev** (live Google Search JSON, 2,500 free queries) with **Gemini API Free Tier** synthesis (no ₹2,500 Cloud Billing prepayment needed).
- **Fair cross-round comparison:** Identical `GEO Monitor` code, model ID, prompt (`prompts/geo_monitor_v1.md`), and settings across baseline (Week 4), mid-window (Week 7), and final (Week 8) runs, tracked via a config hash.
- **Shared retry cap:** `Output Guard` blocks and `Judge` failures share one `retry_count` (`MAX_RETRIES=2`).
- **Held-out eval split:** Human labels are split into `dev` (tuning) and locked `test` (final reported agreement).
