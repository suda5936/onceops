"""HTTP 응답 모델. 도메인 모델과 분리해 내부 변경이 API를 깨지 않게 한다."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from onceops.domain.models import (
    Attempt,
    CaseKind,
    GateResult,
    Ref,
    Symptom,
    Usage,
    Workflow,
    WorkflowStatus,
)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None


class Problem(BaseModel):
    """RFC 9457 오류 형식."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None


class IncidentSummary(BaseModel):
    id: UUID
    cluster: str
    ref: Ref
    symptom: Symptom
    status: Literal["open", "handling", "needs_human", "recovered", "closed"]
    route: Literal["reuse", "explore", "reuse_then_explore"] | None
    opened_at: datetime
    recovered_at: datetime | None


class RunSummary(BaseModel):
    id: UUID
    kind: Literal["explore", "reuse", "crystallize", "replay"]
    status: Literal["running", "recovered", "not_recovered", "error"]
    workflow_id: str | None
    workflow_version: int | None
    usage: Usage
    started_at: datetime
    finished_at: datetime | None


class IncidentDetail(IncidentSummary):
    route_reason: str | None
    runs: list[RunSummary]
    attempts: list[Attempt]


class WorkflowSummary(BaseModel):
    id: str
    version: int
    root_cause: str
    symptom: Symptom
    status: WorkflowStatus
    reuse_count: int
    created_at: datetime


class ReplayCase(BaseModel):
    kind: CaseKind
    scenario: str
    executed: bool
    recovered: bool
    passed: bool


class WorkflowDetail(BaseModel):
    workflow: Workflow
    replay_cases: list[ReplayCase]


class Proposal(BaseModel):
    id: UUID
    incident_id: UUID
    kind: Literal["blocked_action", "manifest_patch", "code_report"]
    summary: str
    diff: str | None
    failed_gates: list[GateResult]
    status: Literal["pending", "approved", "rejected", "expired"]
    pr_url: str | None
    created_at: datetime


class Decision(Body):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=1000)


class ExperimentCreate(Body):
    name: str = Field(min_length=1, max_length=100)
    git_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    model: str
    quantization: str | None = None
    vllm_version: str
    prompt_version: str
    sregym_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    repeats: int = Field(default=3, ge=1, le=10)


class ConditionResult(BaseModel):
    condition: str
    trials_done: int
    trials_total: int
    mean_tokens: float | None
    median_recovery_seconds: float | None
    resolution_rate: float | None
    misapplication_rate: float | None = Field(description="재사용이 한 번도 없으면 null")
    abstention_rate: float | None


class ExperimentSummary(BaseModel):
    id: UUID
    name: str
    conditions: list[ConditionResult]
    promotion_tokens: int = Field(description="Crystallizer와 재현 검증에 쓴 토큰")
    break_even_recurrences: float | None = Field(description="재사용이 더 비싸면 null")
