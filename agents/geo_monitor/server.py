"""Local A2A service entrypoint for GEO Monitor (port 8101)."""

from __future__ import annotations

from agents.geo_monitor.agent import GeoMonitorAgent
from agents.geo_monitor.providers import (
    GeminiSynthesisProvider,
    GroqSynthesisProvider,
    SerperSearchProvider,
    SynthesisProvider,
)
from config.settings import PROJECT_ROOT, get_settings
from shared.a2a_utils import serve_a2a


def _handle(payload: dict) -> dict:
    s = get_settings()
    if s.llm_provider.strip().lower() == "groq":
        model_id = s.groq_model
        synth: SynthesisProvider = GroqSynthesisProvider(api_key=s.groq_api_key, model=model_id)
    else:
        model_id = s.gemini_model
        synth = GeminiSynthesisProvider(api_key=s.gemini_api_key, model=model_id)
    agent = GeoMonitorAgent(
        search_provider=SerperSearchProvider(api_key=s.serper_api_key, gl=s.serper_gl, hl=s.serper_hl),
        synthesis_provider=synth,
        prompt_template_path=PROJECT_ROOT / "prompts/geo_monitor_v1.md",
        prompt_version="geo_monitor_v1",
        site_base_url=s.site_base_url,
        brand_aliases=["Cardamom Kiln"],
        synthesis_model=model_id,
    )
    rec = agent.measure_once(
        run_id=str(payload.get("run_id", "a2a_probe")),
        round_tag=str(payload.get("round_tag", "ad_hoc")),
        config_hash=str(payload.get("config_hash", "a2a")),
        question_id=str(payload["question_id"]),
        question_text=str(payload["question_text"]),
        page=str(payload["page"]),
        group=str(payload.get("group", "treatment")),
        query_type=str(payload.get("query_type", "non_branded")),
        repeat_index=int(payload.get("repeat_index", 1)),
    )
    return rec.model_dump()


if __name__ == "__main__":
    serve_a2a(port=8101, card_path=PROJECT_ROOT / "registry/cards/geo_monitor.card.json", task_fn=_handle)
