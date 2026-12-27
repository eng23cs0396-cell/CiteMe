"""Local A2A service entrypoint for Guard (port 8104)."""

from __future__ import annotations

from agents.guard.agent import GuardAgent
from config.settings import PROJECT_ROOT
from shared.a2a_utils import serve_a2a
from shared.llm import build_text_llm


def _handle(payload: dict) -> dict:
    use_llm = bool(payload.get("use_llm", True))
    llm = build_text_llm(json_mode=True) if use_llm else None
    agent = GuardAgent(llm=llm)
    stage = str(payload.get("stage", "input"))
    if stage == "input":
        return agent.check_input(page_html=str(payload["content"])).model_dump()
    return agent.check_output(
        draft_html=str(payload["content"]),
        fact_sheet_yaml=str(payload.get("fact_sheet_yaml", "")),
    ).model_dump()


if __name__ == "__main__":
    serve_a2a(port=8104, card_path=PROJECT_ROOT / "registry/cards/guard.card.json", task_fn=_handle)
