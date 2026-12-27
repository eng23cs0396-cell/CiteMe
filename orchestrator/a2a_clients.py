"""A2A client adapters discovering agents via `AgentRegistryClient` and calling `/a2a/task`."""

from __future__ import annotations

from registry.client import AgentRegistryClient
from shared.a2a_utils import call_a2a_task
from shared.schemas import AuditReport, Draft, GuardResult, JudgeScore


class A2AAuditorClient:
    def __init__(self, registry: AgentRegistryClient, *, use_llm: bool = True) -> None:
        self._registry = registry
        self._use_llm = use_llm

    def audit(
        self, *, page: str, page_html: str, questions: list[str], fact_sheet_yaml: str
    ) -> AuditReport:
        agent = self._registry.get_agent("auditor")
        data = call_a2a_task(
            agent.url,
            {
                "page": page,
                "page_html": page_html,
                "questions": questions,
                "fact_sheet_yaml": fact_sheet_yaml,
                "use_llm": self._use_llm,
            },
            timeout=120.0,
        )
        return AuditReport.model_validate(data)


class A2AWriterClient:
    def __init__(self, registry: AgentRegistryClient, *, prompt_name: str = "writer_v1") -> None:
        self._registry = registry
        self._prompt_name = prompt_name

    def write(
        self,
        *,
        page: str,
        page_html: str,
        audit: AuditReport,
        fact_sheet_yaml: str,
        brand_voice: str,
        feedback: list[str] | None = None,
    ) -> Draft:
        agent = self._registry.get_agent("writer")
        data = call_a2a_task(
            agent.url,
            {
                "page": page,
                "page_html": page_html,
                "audit": audit.model_dump(),
                "fact_sheet_yaml": fact_sheet_yaml,
                "brand_voice": brand_voice,
                "feedback": feedback or [],
                "prompt_name": self._prompt_name,
            },
            timeout=180.0,
        )
        return Draft.model_validate(data)


class A2AGuardClient:
    def __init__(self, registry: AgentRegistryClient, *, use_llm: bool = True) -> None:
        self._registry = registry
        self._use_llm = use_llm

    def check_input(self, *, page_html: str) -> GuardResult:
        agent = self._registry.get_agent("guard")
        data = call_a2a_task(
            agent.url,
            {"stage": "input", "content": page_html, "use_llm": self._use_llm},
            timeout=120.0,
        )
        return GuardResult.model_validate(data)

    def check_output(self, *, draft_html: str, fact_sheet_yaml: str) -> GuardResult:
        agent = self._registry.get_agent("guard")
        data = call_a2a_task(
            agent.url,
            {
                "stage": "output",
                "content": draft_html,
                "fact_sheet_yaml": fact_sheet_yaml,
                "use_llm": self._use_llm,
            },
            timeout=120.0,
        )
        return GuardResult.model_validate(data)


class A2AJudgeClient:
    def __init__(self, registry: AgentRegistryClient, *, prompt_name: str = "judge_v1") -> None:
        self._registry = registry
        self._prompt_name = prompt_name

    def score(self, *, draft: Draft, audit: AuditReport, fact_sheet_yaml: str) -> JudgeScore:
        agent = self._registry.get_agent("judge")
        data = call_a2a_task(
            agent.url,
            {
                "draft": draft.model_dump(),
                "audit": audit.model_dump(),
                "fact_sheet_yaml": fact_sheet_yaml,
                "prompt_name": self._prompt_name,
            },
            timeout=120.0,
        )
        return JudgeScore.model_validate(data)
