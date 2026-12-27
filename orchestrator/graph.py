"""Closed-loop Orchestrator graph with one shared retry counter across Output Guard & Judge."""

from __future__ import annotations

import uuid
from typing import Protocol

from orchestrator.approval import enqueue_for_review
from shared.schemas import AuditReport, Draft, GuardResult, JudgeScore, RunState
from shared.tracing import TracingClient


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


class CiteMeOrchestrator:
    """Runs Input Guard -> Auditor -> Writer -> Output Guard -> Judge -> Human Review.

    CRITICAL INVARIANT:
    `Output Guard` blocks and `Judge` failures share ONE `state.retry_count` counter
    capped at `max_retries` (default 2 -> at most 3 drafts total). When reached, the
    loop stops immediately and escalates to human review.
    `Input Guard` blocks halt immediately without retrying `Writer`.
    """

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
            name="orchestrator.run_page",
            input_data={"page": page, "max_retries": self._max_retries},
        ) as trace:
            state.trace_id = trace.id

            # 1. Input Guard — halt immediately on malicious page content (no retry).
            in_guard = self._guard.check_input(page_html=page_html)
            state.input_guard = in_guard
            state.history.append({"step": "input_guard", "allowed": in_guard.allowed, "flags": in_guard.flags})
            trace.span("input_guard", metadata=in_guard.model_dump())
            if not in_guard.allowed:
                state.status = "blocked_input"
                trace.update(output={"status": state.status, "flags": in_guard.flags})
                return state

            # 2. Auditor — technical SEO + AEO gap analysis.
            audit = self._auditor.audit(
                page=page,
                page_html=page_html,
                questions=questions,
                fact_sheet_yaml=fact_sheet_yaml,
            )
            state.audit = audit
            state.history.append({"step": "auditor", "seo_score": audit.seo_score, "aeo_clarity_share": audit.aeo_clarity_share})
            trace.span("auditor", metadata=audit.model_dump())

            # 3. Writer <-> (Output Guard, Judge) loop sharing `state.retry_count`.
            feedback: list[str] = []
            while True:
                draft = self._writer.write(
                    page=page,
                    page_html=page_html,
                    audit=audit,
                    fact_sheet_yaml=fact_sheet_yaml,
                    brand_voice=brand_voice,
                    feedback=feedback,
                )
                state.draft = draft
                state.history.append(
                    {
                        "step": "writer",
                        "attempt": state.retry_count + 1,
                        "prompt_version": draft.prompt_version,
                    }
                )
                trace.span("writer", metadata={"attempt": state.retry_count + 1, "version": draft.prompt_version})

                out_guard = self._guard.check_output(
                    draft_html=draft.proposed_html,
                    fact_sheet_yaml=fact_sheet_yaml,
                )
                state.output_guard = out_guard
                state.history.append(
                    {
                        "step": "output_guard",
                        "attempt": state.retry_count + 1,
                        "allowed": out_guard.allowed,
                        "flags": out_guard.flags,
                    }
                )
                trace.span("output_guard", metadata=out_guard.model_dump())

                if not out_guard.allowed:
                    if state.retry_count < state.max_retries:
                        state.retry_count += 1
                        feedback = [f"Output Guard blocked draft: {flag}" for flag in out_guard.flags]
                        continue
                    state.status = "escalated_retry_cap"
                    break

                judge_score = self._judge.score(
                    draft=draft,
                    audit=audit,
                    fact_sheet_yaml=fact_sheet_yaml,
                )
                state.judge = judge_score
                state.history.append(
                    {
                        "step": "judge",
                        "attempt": state.retry_count + 1,
                        "passed": judge_score.passed,
                        "feedback": judge_score.feedback,
                    }
                )
                trace.span("judge", metadata=judge_score.model_dump())

                if judge_score.passed:
                    state.status = "awaiting_human"
                    break

                if state.retry_count < state.max_retries:
                    state.retry_count += 1
                    feedback = judge_score.feedback or ["Improve draft to satisfy rubric thresholds."]
                    continue

                state.status = "escalated_retry_cap"
                break

            if self._persist_queue:
                note = (
                    "Escalated after reaching shared retry cap."
                    if state.status == "escalated_retry_cap"
                    else "Passed Output Guard and Judge; awaiting human approval."
                )
                enqueue_for_review(state, reviewer_note=note)

            trace.update(
                output={
                    "status": state.status,
                    "retry_count": state.retry_count,
                }
            )
            return state
