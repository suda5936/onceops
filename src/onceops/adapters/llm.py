"""vLLM의 OpenAI 호환 API를 쓰는 구현."""

from uuid import UUID

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    CaseResult,
    Incident,
    RunResult,
    Usage,
    Workflow,
)


class LlmInvestigator:
    """T-05. 읽기 도구 호출 루프와 구조화된 조치 제안."""

    def propose(
        self, run_id: UUID, incident: Incident, attempts: list[Attempt]
    ) -> tuple[ActionRequest | None, Usage]:
        raise NotImplementedError("T-05")


class LlmCrystallizer:
    """T-07."""

    def draft(self, run_id: UUID, incident: Incident, run: RunResult) -> tuple[Workflow, Usage]:
        raise NotImplementedError("T-07")

    def revise(
        self, run_id: UUID, workflow: Workflow, failures: list[CaseResult]
    ) -> tuple[Workflow, Usage]:
        raise NotImplementedError("T-07")
