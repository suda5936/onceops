"""PostgreSQL 구현. 스키마는 db/migrations/에 있다."""

from onceops.domain.models import Attempt, Symptom, Workflow


class PostgresLedger:
    """T-03. reserve는 INSERT ... ON CONFLICT DO NOTHING으로 원자성을 보장한다."""

    def get(self, key: str) -> Attempt | None:
        raise NotImplementedError("T-03")

    def reserve(self, attempt: Attempt) -> bool:
        raise NotImplementedError("T-03")

    def update(self, attempt: Attempt) -> None:
        raise NotImplementedError("T-03")


class PostgresWorkflowStore:
    """T-03."""

    def verified(self, symptom: Symptom) -> list[Workflow]:
        raise NotImplementedError("T-03")

    def save(self, workflow: Workflow) -> None:
        raise NotImplementedError("T-03")
