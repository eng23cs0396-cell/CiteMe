"""CLI entrypoint to run the CiteMe Orchestrator on one page or all treatment pages."""

from __future__ import annotations

import argparse

import yaml

from agents.auditor.agent import AuditorAgent
from agents.guard.agent import GuardAgent
from agents.judge.agent import JudgeAgent
from agents.writer.agent import WriterAgent
from config.settings import get_settings
from orchestrator.a2a_clients import (
    A2AAuditorClient,
    A2AGuardClient,
    A2AJudgeClient,
    A2AWriterClient,
)
from orchestrator.graph import CiteMeOrchestrator
from registry.client import AgentRegistryClient
from shared.llm import build_text_llm


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CiteMe Orchestrator pipeline.")
    parser.add_argument("--page", default=None, help="Single relative page path, e.g. pages/page-01.html")
    parser.add_argument("--all-treatment", action="store_true", help="Run all 5 treatment pages")
    parser.add_argument("--writer-prompt", default="writer_v1", help="Writer prompt version name")
    parser.add_argument(
        "--via-a2a",
        action="store_true",
        help="Discover and call agents over local A2A HTTP endpoints via AgentRegistryClient",
    )
    args = parser.parse_args()

    settings = get_settings()
    exp_cfg = yaml.safe_load(settings.experiment_config_path.read_text(encoding="utf-8"))
    questions_cfg = yaml.safe_load((settings.data_dir / "questions.yaml").read_text(encoding="utf-8"))
    fact_sheet_yaml = (settings.data_dir / "fact_sheet.yaml").read_text(encoding="utf-8")
    brand_voice = (settings.data_dir / "brand_voice.md").read_text(encoding="utf-8")

    pages: list[str]
    if args.page:
        pages = [args.page]
    elif args.all_treatment:
        pages = list(exp_cfg["groups"]["treatment"])
    else:
        raise SystemExit("Pass either --page <path> or --all-treatment.")

    if args.via_a2a:
        registry = AgentRegistryClient()
        print(f"Using A2A discovery via registry backend={registry.backend}")
        orchestrator = CiteMeOrchestrator(
            auditor=A2AAuditorClient(registry, use_llm=True),
            writer=A2AWriterClient(registry, prompt_name=args.writer_prompt),
            guard=A2AGuardClient(registry, use_llm=True),
            judge=A2AJudgeClient(registry, prompt_name="judge_v1"),
            max_retries=settings.max_retries,
        )
    else:
        json_llm = build_text_llm(json_mode=True)
        writer_llm = build_text_llm(json_mode=False)
        orchestrator = CiteMeOrchestrator(
            auditor=AuditorAgent(llm=json_llm),
            writer=WriterAgent(llm=writer_llm, prompt_name=args.writer_prompt),
            guard=GuardAgent(llm=json_llm),
            judge=JudgeAgent(llm=json_llm),
            max_retries=settings.max_retries,
        )

    for rel_page in pages:
        page_path = settings.site_dir / rel_page
        page_html = page_path.read_text(encoding="utf-8")
        page_qs = [q["text"] for q in questions_cfg["questions"] if q["page"] == rel_page]
        state = orchestrator.run_page(
            page=rel_page,
            page_html=page_html,
            questions=page_qs,
            fact_sheet_yaml=fact_sheet_yaml,
            brand_voice=brand_voice,
        )
        print(
            f"{rel_page} -> status={state.status} retries={state.retry_count}/{state.max_retries} "
            f"run_id={state.run_id}"
        )


if __name__ == "__main__":
    main()
