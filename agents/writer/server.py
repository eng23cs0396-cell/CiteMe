"""Local A2A service entrypoint for Writer (port 8103)."""

from __future__ import annotations

from agents.writer.agent import WriterAgent
from config.settings import PROJECT_ROOT
from shared.a2a_utils import serve_a2a
from shared.llm import build_text_llm
from shared.schemas import AuditReport


def _handle(payload: dict) -> dict:
    agent = WriterAgent(llm=build_text_llm(json_mode=False), prompt_name=str(payload.get("prompt_name", "writer_v1")))
    draft = agent.write(
        page=str(payload["page"]),
        page_html=str(payload["page_html"]),
        audit=AuditReport.model_validate(payload["audit"]),
        fact_sheet_yaml=str(payload["fact_sheet_yaml"]),
        brand_voice=str(payload.get("brand_voice", "")),
        feedback=list(payload.get("feedback", [])),
    )
    return draft.model_dump()


if __name__ == "__main__":
    serve_a2a(port=8103, card_path=PROJECT_ROOT / "registry/cards/writer.card.json", task_fn=_handle)
