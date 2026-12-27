"""Shared Pydantic schemas used across CiteMe phases."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    """Single organic result returned by Serper.dev."""

    position: int
    title: str
    url: str
    snippet: str = ""


class CitationRecord(BaseModel):
    """Result of one GEO Monitor query+repeat against live web search."""

    run_id: str
    round_tag: str
    config_hash: str
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    question_id: str
    question_text: str
    page: str
    group: Literal["treatment", "control"]
    query_type: Literal["non_branded", "branded"]
    repeat_index: int = Field(ge=1)
    search_provider: str
    synthesis_model: str
    prompt_version: str
    search_results: list[SearchResult] = Field(default_factory=list)
    organic_target_urls: list[str] = Field(default_factory=list)
    organic_best_rank: int | None = None
    answer_text: str = ""
    cited_urls: list[str] = Field(default_factory=list)
    site_cited: bool = False
    target_page_cited: bool = False
    brand_mentioned: bool = False
    latency_ms: int = 0
    error: str | None = None


class AuditReport(BaseModel):
    """Output contract for Auditor (Phase 2)."""

    page: str
    seo_score: float = Field(ge=0.0, le=100.0)
    aeo_clarity_share: float = Field(ge=0.0, le=1.0)
    seo_issues: list[str] = Field(default_factory=list)
    answer_gaps: list[str] = Field(default_factory=list)
    prompt_version: str = "auditor_v1"


class Draft(BaseModel):
    """Output contract for Writer (Phase 3)."""

    page: str
    proposed_html: str
    change_summary: str
    supporting_fact_ids: list[str] = Field(default_factory=list)
    prompt_version: str = "writer_v1"


class GuardResult(BaseModel):
    """Output contract for Guard (Phase 4)."""

    stage: Literal["input", "output"]
    allowed: bool
    critical_violation: bool = False
    layer_triggered: Literal["none", "code", "llm"] = "none"
    flags: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    prompt_version: str = "guard_v1"


class JudgeScore(BaseModel):
    """Output contract for Judge (Phase 3)."""

    passed: bool
    accuracy: float = Field(ge=0.0, le=5.0)
    directness: float = Field(ge=0.0, le=5.0)
    completeness: float = Field(ge=0.0, le=5.0)
    brand_tone: float = Field(ge=0.0, le=5.0)
    readability: float = Field(ge=0.0, le=5.0)
    feedback: list[str] = Field(default_factory=list)
    prompt_version: str = "judge_v1"


class RunState(BaseModel):
    """Orchestrator state per page.

    `retry_count` is shared across BOTH Output Guard blocks and Judge failures
    so automated revisions cannot loop indefinitely (`retry_count <= max_retries`).
    """

    run_id: str
    page: str
    status: Literal[
        "pending",
        "blocked_input",
        "needs_revision",
        "awaiting_human",
        "escalated_retry_cap",
        "approved",
        "rejected",
        "published",
    ] = "pending"
    retry_count: int = Field(default=0, ge=0)
    max_retries: int = Field(default=2, ge=0)
    audit: AuditReport | None = None
    draft: Draft | None = None
    input_guard: GuardResult | None = None
    output_guard: GuardResult | None = None
    judge: JudgeScore | None = None
    trace_id: str | None = None
    history: list[dict[str, Any]] = Field(default_factory=list)
