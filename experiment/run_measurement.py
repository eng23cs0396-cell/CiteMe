"""Production GEO Monitor batch runner (used identically across baseline, mid, and final rounds)."""

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from agents.geo_monitor.agent import GeoMonitorAgent
from agents.geo_monitor.providers import (
    GeminiSynthesisProvider,
    GroqSynthesisProvider,
    SerperSearchProvider,
    SynthesisProvider,
)
from config.settings import PROJECT_ROOT, get_settings
from shared.tracing import TracingClient


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def compute_config_hash(exp_cfg: dict[str, Any], prompt_text: str, site_base_url: str) -> str:
    """Stable SHA-256 fingerprint verifying identical measurement config across rounds."""
    m = exp_cfg.get("measurement", {})
    payload = {
        "site_base_url": site_base_url.rstrip("/"),
        "search_provider": m.get("search_provider"),
        "synthesis_provider": m.get("synthesis_provider"),
        "synthesis_model": m.get("synthesis_model"),
        "synthesis_temperature": m.get("synthesis_temperature"),
        "prompt_version": m.get("prompt_version"),
        "serper_gl": m.get("serper_gl"),
        "serper_hl": m.get("serper_hl"),
        "serper_num_results": m.get("serper_num_results"),
        "prompt_sha256": hashlib.sha256(prompt_text.encode("utf-8")).hexdigest(),
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def run_batch(
    *,
    round_tag: str,
    limit: int | None = None,
    repeats_override: int | None = None,
    output_path: Path | None = None,
) -> Path:
    settings = get_settings()
    exp_cfg = load_yaml(settings.experiment_config_path)
    questions_data = load_yaml(settings.data_dir / "questions.yaml")
    questions: list[dict[str, Any]] = list(questions_data.get("questions", []))

    if limit is not None:
        questions = questions[:limit]

    m_cfg = exp_cfg.get("measurement", {})
    repeats = repeats_override or int(m_cfg.get("repeats_per_question", 5))
    prompt_path = PROJECT_ROOT / str(m_cfg.get("prompt_file", "prompts/geo_monitor_v1.md"))
    prompt_text = prompt_path.read_text(encoding="utf-8")
    site_base_url = settings.site_base_url or str(exp_cfg["hosting"]["base_url"])
    provider_name = settings.llm_provider.strip().lower()
    temperature = float(m_cfg.get("synthesis_temperature", 0.2))
    if provider_name == "groq":
        model_id = settings.groq_model or str(m_cfg.get("synthesis_model", "openai/gpt-oss-20b"))
        synthesis_provider: SynthesisProvider = GroqSynthesisProvider(
            api_key=settings.groq_api_key,
            model=model_id,
            temperature=temperature,
        )
    elif provider_name == "gemini":
        model_id = settings.gemini_model or str(m_cfg.get("synthesis_model", "gemini-2.5-flash"))
        synthesis_provider = GeminiSynthesisProvider(
            api_key=settings.gemini_api_key,
            model=model_id,
            temperature=temperature,
        )
    else:
        raise ValueError(f"Unsupported LLM_PROVIDER={settings.llm_provider!r}. Use 'groq' or 'gemini'.")

    brand_aliases = list(exp_cfg.get("brand", {}).get("aliases", ["Cardamom Kiln"]))

    config_hash = compute_config_hash(exp_cfg, prompt_text, site_base_url)
    run_id = f"{round_tag}_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:6]}"

    search_provider = SerperSearchProvider(
        api_key=settings.serper_api_key,
        gl=str(m_cfg.get("serper_gl", settings.serper_gl)),
        hl=str(m_cfg.get("serper_hl", settings.serper_hl)),
        num_results=int(m_cfg.get("serper_num_results", settings.serper_num_results)),
    )
    agent = GeoMonitorAgent(
        search_provider=search_provider,
        synthesis_provider=synthesis_provider,
        prompt_template_path=prompt_path,
        prompt_version=str(m_cfg.get("prompt_version", "geo_monitor_v1")),
        site_base_url=site_base_url,
        brand_aliases=brand_aliases,
        search_provider_name=str(m_cfg.get("search_provider", "serper")),
        synthesis_model=model_id,
    )

    settings.experiment_runs_dir.mkdir(parents=True, exist_ok=True)
    out_file = output_path or (settings.experiment_runs_dir / f"{run_id}.jsonl")
    meta_file = out_file.with_suffix(".meta.json")

    tracer = TracingClient()
    total_calls = len(questions) * repeats
    print(f"Starting GEO Monitor run={run_id} calls={total_calls} config_hash={config_hash}")

    meta = {
        "run_id": run_id,
        "round_tag": round_tag,
        "config_hash": config_hash,
        "site_base_url": site_base_url,
        "search_provider": m_cfg.get("search_provider", "serper"),
        "synthesis_model": model_id,
        "synthesis_temperature": m_cfg.get("synthesis_temperature", 0.2),
        "prompt_version": m_cfg.get("prompt_version", "geo_monitor_v1"),
        "questions_count": len(questions),
        "repeats_per_question": repeats,
        "total_calls": total_calls,
        "started_at": datetime.now(UTC).isoformat(),
    }

    records_written = 0
    errors = 0
    site_citations = 0
    brand_mentions = 0

    with (
        out_file.open("w", encoding="utf-8") as fh,
        tracer.start_trace(name=f"geo_monitor.{round_tag}", metadata=meta) as trace,
    ):
        for q in questions:
            for rep in range(1, repeats + 1):
                rec = agent.measure_once(
                    run_id=run_id,
                    round_tag=round_tag,
                    config_hash=config_hash,
                    question_id=str(q["id"]),
                    question_text=str(q["text"]),
                    page=str(q["page"]),
                    group=str(q["group"]),
                    query_type=str(q["type"]),
                    repeat_index=rep,
                )
                fh.write(rec.model_dump_json() + "\n")
                records_written += 1
                errors += int(rec.error is not None)
                site_citations += int(rec.site_cited)
                brand_mentions += int(rec.brand_mentioned)
                status = (
                    "ERR" if rec.error else f"cited={rec.site_cited} brand={rec.brand_mentioned}"
                )
                print(f"  [{records_written}/{total_calls}] {rec.question_id} r{rep}: {status}")
        trace.update(
            output={
                "records_written": records_written,
                "errors": errors,
                "site_citations": site_citations,
                "brand_mentions": brand_mentions,
            }
        )

    meta["finished_at"] = datetime.now(UTC).isoformat()
    meta["summary"] = {
        "records_written": records_written,
        "errors": errors,
        "site_citations": site_citations,
        "brand_mentions": brand_mentions,
    }
    meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Saved results to {out_file} and metadata to {meta_file}")
    return out_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CiteMe GEO Monitor measurement batch.")
    parser.add_argument("--tag", default="dry_run", help="Round tag: dry_run, baseline, mid_window, final")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of questions (for dry runs)")
    parser.add_argument("--repeats", type=int, default=None, help="Override repeats per question")
    args = parser.parse_args()
    run_batch(round_tag=args.tag, limit=args.limit, repeats_override=args.repeats)


if __name__ == "__main__":
    main()
