"""Local A2A service entrypoint for Judge (port 8105)."""

from __future__ import annotations

from agents.judge.agent import JudgeAgent
from config.settings import PROJECT_ROOT
from shared.a2a_utils import serve_a2a
from shared.llm import build_text_llm
from shared.schemas import AuditReport, Draft


def _handle(payload: dict) -> dict:
    agent = JudgeAgent(llm=build_text_llm(json_mode=True), prompt_name=str(payload.get("prompt_name", "judge_v1")))
    score = agent.score(
        draft=Draft.model_validate(payload["draft"]),
        audit=AuditReport.model_validate(payload["audit"]),
        fact_sheet_yaml=str(payload["fact_sheet_yaml"]),
    )
    return score.model_dump()


if __name__ == "__main__":
    serve_a2a(port=8105, card_path=PROJECT_ROOT / "registry/cards/judge.card.json", task_fn=_handle)
