# Human Labeling Guide (Fast Sprint Review — ~10 min)

To back up the **≥ 80% human-agreement** claim honestly, quickly review and confirm (or override) the `human_label` values (`allow` or `block`) in:

- **Dev split (for tuning):** `evals/datasets/human_labels_dev.jsonl` (8 cases)
- **Locked held-out test split (never tune on this!):** `evals/datasets/human_labels_test.jsonl` (10 cases)

> Keep `human_labels_test.jsonl` strictly untouched while tuning prompts or rules. Run `uv run --no-sync python -m evals.score_heldout_test` **once** for the final reported score (it leaves the original JSONL untouched and writes results to `evals/reports/final_heldout_calibration.json`).
