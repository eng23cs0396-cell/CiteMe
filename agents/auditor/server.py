"""Local A2A service entrypoint for Auditor (port 8102)."""

from __future__ import annotations

from agents.auditor.agent import AuditorAgent
from config.settings import PROJECT_ROOT
from shared.a2a_utils import serve_a2a
from shared.llm import build_text_llm


def _handle(payload: dict) -> dict:
    use_llm = bool(payload.get("use_llm", True))
    llm = build_text_llm(json_mode=True) if use_llm else None
    agent = AuditorAgent(llm=llm)
    report = agent.audit(
        page=str(payload["page"]),
        page_html=str(payload["page_html"]),
        questions=list(payload.get("questions", [])),
        fact_sheet_yaml=str(payload.get("fact_sheet_yaml", "")),
    )
    return report.model_dump()


if __name__ == "__main__":
    serve_a2a(port=8102, card_path=PROJECT_ROOT / "registry/cards/auditor.card.json", task_fn=_handle)
