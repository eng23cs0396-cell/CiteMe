"""Real Google ADK 2.17 Orchestrator graph (`SequentialAgent` + `LoopAgent` + `InMemoryRunner`).

Uses genuine `google.adk.agents` primitives:
- `InputGuardAdkAgent(BaseAgent)` -> halts immediately on critical input block (0 Writer retries)
- `AuditorAdkAgent(BaseAgent)` -> records SEO + AEO report in ADK session state
- `LoopAgent(sub_agents=[WriterAdkAgent, OutputGuardAdkAgent, JudgeAdkAgent])`
  enforcing ONE shared `retry_count` capped at `max_retries` across BOTH Output Guard & Judge.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncGenerator
from typing import Any, Protocol

from google.adk.agents import BaseAgent, LoopAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import InMemoryRunner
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


def _event(author: str, text: str, *, escalate: bool = False) -> Event:
    return Event(
        author=author,
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
        actions=EventActions(escalate=escalate),
    )


class _InputGuardAdkAgent(BaseAgent):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    guard: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        res = self.guard.check_input(page_html=ctx.session.state["page_html"])
        self.run_state.input_guard = res
        self.run_state.history.append(
            {"step": "input_guard", "allowed": res.allowed, "flags": res.flags}
        )
        self.trace.span("input_guard", metadata=res.model_dump())
        if not res.allowed:
            self.run_state.status = "blocked_input"
            ctx.session.state["halt"] = True
            yield _event(self.name, f"Input Guard blocked: {res.flags}")
            return
        ctx.session.state["halt"] = False
        yield _event(self.name, "Input Guard allowed")


class _AuditorAdkAgent(BaseAgent):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    auditor: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        if ctx.session.state.get("halt"):
            yield _event(self.name, "Skipped (input blocked)")
            return
        report = self.auditor.audit(
            page=ctx.session.state["page"],
            page_html=ctx.session.state["page_html"],
            questions=ctx.session.state["questions"],
            fact_sheet_yaml=ctx.session.state["fact_sheet_yaml"],
        )
        self.run_state.audit = report
        ctx.session.state["audit"] = report.model_dump()
        self.run_state.history.append(
            {
                "step": "auditor",
                "seo_score": report.seo_score,
                "aeo_clarity_share": report.aeo_clarity_share,
            }
        )
        self.trace.span("auditor", metadata=report.model_dump())
        yield _event(self.name, f"SEO={report.seo_score} AEO={report.aeo_clarity_share}")


class _WriterAdkAgent(BaseAgent):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    writer: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        if ctx.session.state.get("halt"):
            yield _event(self.name, "Skipped (halted)", escalate=True)
            return
        audit = AuditReport.model_validate(ctx.session.state["audit"])
        feedback = list(ctx.session.state.get("feedback", []))
        draft = self.writer.write(
            page=ctx.session.state["page"],
            page_html=ctx.session.state["page_html"],
            audit=audit,
            fact_sheet_yaml=ctx.session.state["fact_sheet_yaml"],
            brand_voice=ctx.session.state["brand_voice"],
            feedback=feedback,
        )
        self.run_state.draft = draft
        ctx.session.state["draft"] = draft.model_dump()
        attempt = self.run_state.retry_count + 1
        self.run_state.history.append(
            {"step": "writer", "attempt": attempt, "prompt_version": draft.prompt_version}
        )
        self.trace.span("writer", metadata={"attempt": attempt, "version": draft.prompt_version})
        yield _event(self.name, f"Draft attempt {attempt} generated")


class _OutputGuardAdkAgent(BaseAgent):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    guard: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        if ctx.session.state.get("halt"):
            yield _event(self.name, "Skipped (halted)", escalate=True)
            return
        draft = Draft.model_validate(ctx.session.state["draft"])
        res = self.guard.check_output(
            draft_html=draft.proposed_html,
            fact_sheet_yaml=ctx.session.state["fact_sheet_yaml"],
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

        if not res.allowed:
            if self.run_state.retry_count < self.run_state.max_retries:
                self.run_state.retry_count += 1
                ctx.session.state["feedback"] = [
                    f"Output Guard blocked draft: {flag}" for flag in res.flags
                ]
                ctx.session.state["skip_judge"] = True
                yield _event(self.name, f"Output Guard blocked; retry {self.run_state.retry_count}")
                return
            self.run_state.status = "escalated_retry_cap"
            ctx.session.state["halt"] = True
            ctx.session.state["skip_judge"] = True
            yield _event(self.name, "Output Guard retry cap reached", escalate=True)
            return

        ctx.session.state["skip_judge"] = False
        yield _event(self.name, "Output Guard allowed")


class _JudgeAdkAgent(BaseAgent):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    judge: Any
    run_state: RunState
    trace: TraceHandle

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        if ctx.session.state.get("halt"):
            yield _event(self.name, "Skipped (halted)", escalate=True)
            return
        if ctx.session.state.get("skip_judge"):
            yield _event(self.name, "Skipped (retrying after Output Guard)")
            return

        draft = Draft.model_validate(ctx.session.state["draft"])
        audit = AuditReport.model_validate(ctx.session.state["audit"])
        score = self.judge.score(
            draft=draft,
            audit=audit,
            fact_sheet_yaml=ctx.session.state["fact_sheet_yaml"],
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
            ctx.session.state["halt"] = True
            yield _event(self.name, "Judge passed; awaiting human approval", escalate=True)
            return

        if self.run_state.retry_count < self.run_state.max_retries:
            self.run_state.retry_count += 1
            ctx.session.state["feedback"] = score.feedback or [
                "Improve draft to satisfy rubric thresholds."
            ]
            yield _event(self.name, f"Judge failed; retry {self.run_state.retry_count}")
            return

        self.run_state.status = "escalated_retry_cap"
        ctx.session.state["halt"] = True
        yield _event(self.name, "Judge retry cap reached", escalate=True)


class CiteMeOrchestrator:
    """Runs the closed-loop CiteMe workflow via a real Google ADK 2.17 `SequentialAgent` + `LoopAgent`."""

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
        revision_loop = LoopAgent(
            name="revision_loop",
            description="Writer <-> Output Guard & Judge loop sharing one retry counter.",
            sub_agents=[
                _WriterAdkAgent(name="writer_step", writer=self._writer, run_state=state, trace=trace),
                _OutputGuardAdkAgent(
                    name="output_guard_step", guard=self._guard, run_state=state, trace=trace
                ),
                _JudgeAdkAgent(name="judge_step", judge=self._judge, run_state=state, trace=trace),
            ],
            max_iterations=self._max_retries + 1,
        )
        root_agent = SequentialAgent(
            name="citeme_orchestrator",
            description="Input Guard -> Auditor -> Revision Loop (Writer, Output Guard, Judge).",
            sub_agents=[
                _InputGuardAdkAgent(
                    name="input_guard_step", guard=self._guard, run_state=state, trace=trace
                ),
                _AuditorAdkAgent(
                    name="auditor_step", auditor=self._auditor, run_state=state, trace=trace
                ),
                revision_loop,
            ],
        )
        runner = InMemoryRunner(agent=root_agent, app_name="citeme")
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
                "halt": False,
                "skip_judge": False,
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
            name="adk_orchestrator.run_page",
            input_data={"page": page, "max_retries": self._max_retries, "orchestrator": "google-adk"},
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
