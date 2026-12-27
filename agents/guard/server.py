"""Local A2A service entrypoint for Guard (port 8104)."""

from __future__ import annotations

from agents.guard.agent import GuardAgent
from config.settings import PROJECT_ROOT
from shared.a2a_utils import serve_a2a


def _handle(payload: dict) -> dict:
    agent = GuardAgent(llm=None)
    stage = str(payload.get("stage", "input"))
    if stage == "input":
        return agent.check_input(page_html=str(payload["content"])).model_dump()
    return agent.check_output(
        draft_html=str(payload["content"]),
        fact_sheet_yaml=str(payload.get("fact_sheet_yaml", "")),
    ).model_dump()


if __name__ == "__main__":
    serve_a2a(port=8104, card_path=PROJECT_ROOT / "registry/cards/guard.card.json", task_fn=_handle)
