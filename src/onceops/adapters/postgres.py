"""PostgreSQL 구현. 스키마는 db/migrations/에 있다."""

from uuid import UUID

from onceops.domain.models import (
    Attempt,
    AttemptRecord,
    AttemptStatus,
    Incident,
    IncidentStatus,
    LearningClaim,
    LearningJob,
    LearningResult,
    ReplayCase,
    Route,
    Run,
    RunStatus,
    RunStep,
    Symptom,
    Usage,
    Workflow,
)


class PostgresLedger:
    """T-03. reserve는 INSERT ... ON CONFLICT DO NOTHING으로 원자성을 보장한다."""

    def get(self, key: str) -> AttemptRecord | None:
        raise NotImplementedError("T-03")

    def reserve(self, record: AttemptRecord) -> bool:
        raise NotImplementedError("T-03")

    def transition(self, record: AttemptRecord, expected: AttemptStatus) -> bool:
        raise NotImplementedError("T-03")


class PostgresIncidentStore:
    """T-03."""

    def open(self, incident: Incident) -> bool:
        raise NotImplementedError("T-03")

    def begin(self, incident_id: UUID) -> bool:
        raise NotImplementedError("T-03")

    def with_status(self, status: IncidentStatus) -> list[Incident]:
        raise NotImplementedError("T-03")

    def set_status(self, incident_id: UUID, status: IncidentStatus) -> None:
        raise NotImplementedError("T-03")

    def set_route(self, incident_id: UUID, route: Route, reason: str) -> None:
        raise NotImplementedError("T-03")


class PostgresRunStore:
    """T-03."""

    def start(self, run: Run) -> bool:
        raise NotImplementedError("T-03")

    def finish(self, run_id: UUID, status: RunStatus) -> None:
        raise NotImplementedError("T-03")

    def add_step(self, step: RunStep) -> None:
        raise NotImplementedError("T-03")

    def steps(self, run_id: UUID) -> list[RunStep]:
        raise NotImplementedError("T-03")

    def add_usage(self, run_id: UUID, model: str, usage: Usage) -> None:
        raise NotImplementedError("T-03")


class PostgresProposalStore:
    """T-03."""

    def add_blocked(self, incident_id: UUID, attempt: Attempt, summary: str) -> None:
        raise NotImplementedError("T-03")

    def approved_by(self, key: str) -> str | None:
        raise NotImplementedError("T-03")

    def expire(self, key: str) -> None:
        raise NotImplementedError("T-03")


class PostgresWorkflowStore:
    """T-03."""

    def verified(self, symptom: Symptom) -> list[Workflow]:
        raise NotImplementedError("T-03")

    def save(self, workflow: Workflow) -> None:
        raise NotImplementedError("T-03")

    def disable(
        self, workflow_id: str, version: int, reason: str, incident_id: UUID | None = None
    ) -> bool:
        raise NotImplementedError("T-03")

    def cases(self, workflow_id: str) -> list[ReplayCase]:
        raise NotImplementedError("T-12")


class PostgresLearningQueue:
    """T-12."""

    def enqueue(self, job: LearningJob) -> bool:
        raise NotImplementedError("T-12")

    def claim(self, lease_s: float) -> LearningClaim | None:
        raise NotImplementedError("T-12")

    def complete(self, claim: LearningClaim, result: LearningResult) -> bool:
        raise NotImplementedError("T-12")
