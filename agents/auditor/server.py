"""Local A2A service entrypoint for Auditor (port 8102)."""

from __future__ import annotations

from agents.auditor.agent import AuditorAgent
from config.settings import PROJECT_ROOT
from shared.a2a_utils import serve_a2a


def _handle(payload: dict) -> dict:
    agent = AuditorAgent(llm=None)
    report = agent.audit(
        page=str(payload["page"]),
        page_html=str(payload["page_html"]),
        questions=list(payload.get("questions", [])),
        fact_sheet_yaml=str(payload.get("fact_sheet_yaml", "")),
    )
    return report.model_dump()


if __name__ == "__main__":
    serve_a2a(port=8102, card_path=PROJECT_ROOT / "registry/cards/auditor.card.json", task_fn=_handle)
