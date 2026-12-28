"""Real Google ADK 2.0 graph Orchestrator built on `google.adk.workflow.Workflow`.

Explicit graph topology:
    START -> input_guard
    input_guard --[allow]--> auditor
    input_guard --[blocked]--> (end: status="blocked_input", 0 Writer calls)
    auditor -> writer
    writer -> output_guard
    output_guard --[allow]--> judge
    output_guard --[retry]--> writer        (shared retry_count < max_retries)
    output_guard --[escalate]--> (end: status="escalated_retry_cap")
    judge --[pass]--> (end: status="awaiting_human")
    judge --[retry]--> writer               (shared retry_count < max_retries)
    judge --[escalate]--> (end: status="escalated_retry_cap")
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncGenerator
from typing import Any, Protocol

from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.adk.workflow import START, BaseNode, Edge, Workflow
from google.genai import types
from pydantic import ConfigDict

from orchestrator.approval import enqueue_for_review
from shared.schemas import AuditReport, Draft, GuardResult, JudgeScore, RunState
from shared.tracing import TraceHandle, TracingClient


class AuditorProtocol(Protocol):
    def audit(
        self, *, page: str, page_html: str, questions: list[str], fact_sheet_yaml: str
    ) -> AuditReport: ...


class WriterProtocol(Protocol):
    def write(
        self,
        *,
        page: str,
        page_html: str,
        audit: AuditReport,
        fact_sheet_yaml: str,
        brand_voice: str,
        feedback: list[str] | None = None,
    ) -> Draft: ...


class GuardProtocol(Protocol):
    def check_input(self, *, page_html: str) -> GuardResult: ...
    def check_output(self, *, draft_html: str, fact_sheet_yaml: str) -> GuardResult: ...


class JudgeProtocol(Protocol):
    def score(self, *, draft: Draft, audit: AuditReport, fact_sheet_yaml: str) -> JudgeScore: ...


class _InputGuardNode(BaseNode):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    guard: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_impl(self, *, ctx: Any, node_input: Any) -> AsyncGenerator[Event, None]:
        res = self.guard.check_input(page_html=ctx.state["page_html"])
        self.run_state.input_guard = res
        self.run_state.history.append(
            {"step": "input_guard", "allowed": res.allowed, "flags": res.flags}
        )
        self.trace.span("input_guard", metadata=res.model_dump())
        if not res.allowed:
            self.run_state.status = "blocked_input"
            ctx.route = "blocked"
        else:
            ctx.route = "allow"
        if False:
            yield  # pragma: no cover - keeps method an AsyncGenerator for ADK Workflow


class _AuditorNode(BaseNode):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    auditor: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_impl(self, *, ctx: Any, node_input: Any) -> AsyncGenerator[Event, None]:
        report = self.auditor.audit(
            page=ctx.state["page"],
            page_html=ctx.state["page_html"],
            questions=ctx.state["questions"],
            fact_sheet_yaml=ctx.state["fact_sheet_yaml"],
        )
        self.run_state.audit = report
        ctx.state["audit"] = report.model_dump()
        self.run_state.history.append(
            {
                "step": "auditor",
                "seo_score": report.seo_score,
                "aeo_clarity_share": report.aeo_clarity_share,
            }
        )
        self.trace.span("auditor", metadata=report.model_dump())
        if False:
            yield  # pragma: no cover


class _WriterNode(BaseNode):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    writer: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_impl(self, *, ctx: Any, node_input: Any) -> AsyncGenerator[Event, None]:
        audit = AuditReport.model_validate(ctx.state["audit"])
        feedback = list(ctx.state.get("feedback", []))
        draft = self.writer.write(
            page=ctx.state["page"],
            page_html=ctx.state["page_html"],
            audit=audit,
            fact_sheet_yaml=ctx.state["fact_sheet_yaml"],
            brand_voice=ctx.state["brand_voice"],
            feedback=feedback,
        )
        self.run_state.draft = draft
        ctx.state["draft"] = draft.model_dump()
        attempt = self.run_state.retry_count + 1
        self.run_state.history.append(
            {"step": "writer", "attempt": attempt, "prompt_version": draft.prompt_version}
        )
        self.trace.span("writer", metadata={"attempt": attempt, "version": draft.prompt_version})
        if False:
            yield  # pragma: no cover


class _OutputGuardNode(BaseNode):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    guard: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_impl(self, *, ctx: Any, node_input: Any) -> AsyncGenerator[Event, None]:
        draft = Draft.model_validate(ctx.state["draft"])
        res = self.guard.check_output(
            draft_html=draft.proposed_html,
            fact_sheet_yaml=ctx.state["fact_sheet_yaml"],
        )
        self.run_state.output_guard = res
        attempt = self.run_state.retry_count + 1
        self.run_state.history.append(
            {
                "step": "output_guard",
                "attempt": attempt,
                "allowed": res.allowed,
                "flags": res.flags,
            }
        )
        self.trace.span("output_guard", metadata=res.model_dump())

        if res.allowed:
            ctx.route = "allow"
        elif self.run_state.retry_count < self.run_state.max_retries:
            self.run_state.retry_count += 1
            ctx.state["feedback"] = [
                f"Output Guard blocked draft: {flag}" for flag in res.flags
            ]
            ctx.route = "retry"
        else:
            self.run_state.status = "escalated_retry_cap"
            ctx.route = "escalate"
        if False:
            yield  # pragma: no cover


class _JudgeNode(BaseNode):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    judge: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_impl(self, *, ctx: Any, node_input: Any) -> AsyncGenerator[Event, None]:
        draft = Draft.model_validate(ctx.state["draft"])
        audit = AuditReport.model_validate(ctx.state["audit"])
        score = self.judge.score(
            draft=draft,
            audit=audit,
            fact_sheet_yaml=ctx.state["fact_sheet_yaml"],
        )
        self.run_state.judge = score
        attempt = self.run_state.retry_count + 1
        self.run_state.history.append(
            {
                "step": "judge",
                "attempt": attempt,
                "passed": score.passed,
                "feedback": score.feedback,
            }
        )
        self.trace.span("judge", metadata=score.model_dump())

        if score.passed:
            self.run_state.status = "awaiting_human"
            ctx.route = "pass"
        elif self.run_state.retry_count < self.run_state.max_retries:
            self.run_state.retry_count += 1
            ctx.state["feedback"] = score.feedback or [
                "Improve draft to satisfy rubric thresholds."
            ]
            ctx.route = "retry"
        else:
            self.run_state.status = "escalated_retry_cap"
            ctx.route = "escalate"
        if False:
            yield  # pragma: no cover


class CiteMeOrchestrator:
    """Runs the closed-loop CiteMe workflow via a real ADK 2.0 `Workflow` graph."""

    def __init__(
        self,
        *,
        auditor: AuditorProtocol,
        writer: WriterProtocol,
        guard: GuardProtocol,
        judge: JudgeProtocol,
        max_retries: int = 2,
        persist_queue: bool = True,
        tracer: TracingClient | None = None,
    ) -> None:
        self._auditor = auditor
        self._writer = writer
        self._guard = guard
        self._judge = judge
        self._max_retries = max_retries
        self._persist_queue = persist_queue
        self._tracer = tracer or TracingClient()

    def build_workflow(self, *, state: RunState, trace: TraceHandle) -> Workflow:
        input_guard = _InputGuardNode(
            name="input_guard", guard=self._guard, run_state=state, trace=trace
        )
        auditor = _AuditorNode(
            name="auditor", auditor=self._auditor, run_state=state, trace=trace
        )
        writer = _WriterNode(
            name="writer", writer=self._writer, run_state=state, trace=trace
        )
        output_guard = _OutputGuardNode(
            name="output_guard", guard=self._guard, run_state=state, trace=trace
        )
        judge = _JudgeNode(
            name="judge", judge=self._judge, run_state=state, trace=trace
        )
        return Workflow(
            name="citeme_orchestrator",
            description=(
                "ADK 2.0 graph: Input Guard -> Auditor -> Writer -> Output Guard -> Judge "
                "with shared retry counter routing back to Writer."
            ),
            edges=[
                Edge(from_node=START, to_node=input_guard),
                Edge(from_node=input_guard, to_node=auditor, route="allow"),
                Edge(from_node=auditor, to_node=writer),
                Edge(from_node=writer, to_node=output_guard),
                Edge(from_node=output_guard, to_node=judge, route="allow"),
                Edge(from_node=output_guard, to_node=writer, route="retry"),
                Edge(from_node=judge, to_node=writer, route="retry"),
            ],
        )

    async def _run_adk_async(
        self,
        *,
        state: RunState,
        page: str,
        page_html: str,
        questions: list[str],
        fact_sheet_yaml: str,
        brand_voice: str,
        trace: TraceHandle,
    ) -> None:
        workflow = self.build_workflow(state=state, trace=trace)
        runner = InMemoryRunner(node=workflow, app_name="citeme")
        session = await runner.session_service.create_session(
            app_name="citeme",
            user_id="citeme_operator",
            state={
                "page": page,
                "page_html": page_html,
                "questions": questions,
                "fact_sheet_yaml": fact_sheet_yaml,
                "brand_voice": brand_voice,
                "feedback": [],
            },
        )
        trigger = types.Content(role="user", parts=[types.Part.from_text(text=f"Optimize {page}")])
        async for _ in runner.run_async(
            user_id="citeme_operator",
            session_id=session.id,
            new_message=trigger,
        ):
            pass

    def run_page(
        self,
        *,
        page: str,
        page_html: str,
        questions: list[str],
        fact_sheet_yaml: str,
        brand_voice: str,
        run_id: str | None = None,
    ) -> RunState:
        rid = run_id or f"run_{uuid.uuid4().hex[:8]}"
        state = RunState(run_id=rid, page=page, max_retries=self._max_retries)

        with self._tracer.start_trace(
            name="adk_workflow.run_page",
            input_data={
                "page": page,
                "max_retries": self._max_retries,
                "orchestrator": "google-adk-workflow",
            },
        ) as trace:
            state.trace_id = trace.id
            asyncio.run(
                self._run_adk_async(
                    state=state,
                    page=page,
                    page_html=page_html,
                    questions=questions,
                    fact_sheet_yaml=fact_sheet_yaml,
                    brand_voice=brand_voice,
                    trace=trace,
                )
            )

            if self._persist_queue and state.status in {"awaiting_human", "escalated_retry_cap"}:
                note = (
                    "Escalated after reaching shared retry cap."
                    if state.status == "escalated_retry_cap"
                    else "Passed Output Guard and Judge; awaiting human approval."
                )
                enqueue_for_review(state, reviewer_note=note)

            trace.update(output={"status": state.status, "retry_count": state.retry_count})
            return state
