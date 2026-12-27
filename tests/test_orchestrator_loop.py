"""Tests for CiteMeOrchestrator loop invariants including shared retry counter."""

from __future__ import annotations

from orchestrator.graph import CiteMeOrchestrator
from shared.schemas import AuditReport, Draft, GuardResult, JudgeScore


class _FakeAuditor:
    def audit(self, *, page: str, page_html: str, questions: list[str], fact_sheet_yaml: str) -> AuditReport:
        return AuditReport(page=page, seo_score=40.0, aeo_clarity_share=0.0, seo_issues=["thin"], answer_gaps=["gap"])


class _CountingWriter:
    def __init__(self) -> None:
        self.calls = 0
        self.seen_feedback: list[list[str]] = []

    def write(
        self, *, page: str, page_html: str, audit: AuditReport, fact_sheet_yaml: str, brand_voice: str, feedback: list[str] | None = None
    ) -> Draft:
        self.calls += 1
        self.seen_feedback.append(list(feedback or []))
        return Draft(page=page, proposed_html=f"<p>draft {self.calls}</p>", change_summary="upd")


class _ScriptedGuard:
    def __init__(self, *, input_allowed: bool = True, output_sequence: list[bool] | None = None) -> None:
        self.input_allowed = input_allowed
        self.output_sequence = list(output_sequence or [True])
        self.out_idx = 0

    def check_input(self, *, page_html: str) -> GuardResult:
        return GuardResult(
            stage="input",
            allowed=self.input_allowed,
            critical_violation=not self.input_allowed,
            flags=[] if self.input_allowed else ["hidden injection"],
        )

    def check_output(self, *, draft_html: str, fact_sheet_yaml: str) -> GuardResult:
        allowed = self.output_sequence[min(self.out_idx, len(self.output_sequence) - 1)]
        self.out_idx += 1
        return GuardResult(
            stage="output",
            allowed=allowed,
            critical_violation=not allowed,
            flags=[] if allowed else ["pii_leak"],
        )


class _ScriptedJudge:
    def __init__(self, pass_sequence: list[bool]) -> None:
        self.pass_sequence = pass_sequence
        self.idx = 0

    def score(self, *, draft: Draft, audit: AuditReport, fact_sheet_yaml: str) -> JudgeScore:
        passed = self.pass_sequence[min(self.idx, len(self.pass_sequence) - 1)]
        self.idx += 1
        return JudgeScore(
            passed=passed,
            accuracy=4.5 if passed else 2.5,
            directness=4.0,
            completeness=4.0,
            brand_tone=4.0,
            readability=4.0,
            feedback=[] if passed else ["fix accuracy"],
        )


def test_input_guard_blocks_without_calling_writer() -> None:
    writer = _CountingWriter()
    orch = CiteMeOrchestrator(
        auditor=_FakeAuditor(),
        writer=writer,
        guard=_ScriptedGuard(input_allowed=False),
        judge=_ScriptedJudge([True]),
        persist_queue=False,
    )
    st = orch.run_page(page="pages/page-01.html", page_html="<p>bad</p>", questions=[], fact_sheet_yaml="", brand_voice="")
    assert st.status == "blocked_input"
    assert writer.calls == 0


def test_output_guard_repeated_blocks_cap_at_two_retries() -> None:
    writer = _CountingWriter()
    orch = CiteMeOrchestrator(
        auditor=_FakeAuditor(),
        writer=writer,
        guard=_ScriptedGuard(output_sequence=[False, False, False, False]),
        judge=_ScriptedJudge([True]),
        max_retries=2,
        persist_queue=False,
    )
    st = orch.run_page(page="pages/page-01.html", page_html="<p>ok</p>", questions=[], fact_sheet_yaml="", brand_voice="")
    assert st.status == "escalated_retry_cap"
    assert st.retry_count == 2
    assert writer.calls == 3  # 1 initial + 2 retries


def test_mixed_output_guard_and_judge_failures_share_single_retry_counter() -> None:
    writer = _CountingWriter()
    # Attempt 1: Output Guard fails (retry_count -> 1)
    # Attempt 2: Output Guard passes, Judge fails (retry_count -> 2)
    # Attempt 3: Output Guard fails again (retry_count == 2 -> escalate!)
    orch = CiteMeOrchestrator(
        auditor=_FakeAuditor(),
        writer=writer,
        guard=_ScriptedGuard(output_sequence=[False, True, False]),
        judge=_ScriptedJudge([False]),
        max_retries=2,
        persist_queue=False,
    )
    st = orch.run_page(page="pages/page-01.html", page_html="<p>ok</p>", questions=[], fact_sheet_yaml="", brand_voice="")
    assert st.status == "escalated_retry_cap"
    assert st.retry_count == 2
    assert writer.calls == 3


def test_passing_draft_awaits_human_approval() -> None:
    writer = _CountingWriter()
    orch = CiteMeOrchestrator(
        auditor=_FakeAuditor(),
        writer=writer,
        guard=_ScriptedGuard(output_sequence=[True]),
        judge=_ScriptedJudge([False, True]),
        max_retries=2,
        persist_queue=False,
    )
    st = orch.run_page(page="pages/page-01.html", page_html="<p>ok</p>", questions=[], fact_sheet_yaml="", brand_voice="")
    assert st.status == "awaiting_human"
    assert st.retry_count == 1
    assert writer.calls == 2
