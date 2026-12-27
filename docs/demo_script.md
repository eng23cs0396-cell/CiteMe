# Five-Minute Demo Script — CiteMe (Cardamom Kiln)

1. **Problem & Live Baseline (~45s):** Open a live weak Cardamom Kiln treatment page (`page-01.html` on Cloudflare Pages) and show a baseline question from `experiment/runs/baseline_*.jsonl` where the site is not cited.
2. **Multi-Agent Run & Trace (~75s):** Start local A2A services (`scripts/start_services.py`), run `scripts/run_pipeline.py`, and open the Langfuse trace. Say openly: *"The registry is used for cataloguing and discovering the agents. They're running on my laptop, so the addresses only work there. Deploying to Cloud Run is the next step."*
3. **Guard Catches Injection (~60s):** Run `uv run --no-sync python -m scripts.demo_injection` to show hidden instruction injection blocked while a benign `display:none` nav menu passes.
4. **Human Approval (~45s):** Review a passing draft, Guard report, and Judge rubric scores via `scripts/approve_cli.py`, then approve it.
5. **Upgrade Gate, Experiment Results & Future Work (~75s):** Show `evals/upgrade_gate.py` comparing `writer_v1` vs. `writer_v2`, held-out calibration on `human_labels_test.jsonl`, treatment vs. control summary from `experiment/analyze.py`, and Future Work (scheduled wrong-answer alerts + PR-based content reviews).
