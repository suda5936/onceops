"""구성요소 사이의 경계. 구현은 adapters/에, 테스트용 가짜는 tests/fakes.py에 둔다."""

from typing import Protocol

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    CaseResult,
    Incident,
    Manifest,
    Ref,
    RunResult,
    Symptom,
    Usage,
    Workflow,
)


class ClusterUnavailableError(Exception):
    """조회 실패. '리소스가 없음'과 반드시 구분한다."""


class DryRunRejectedError(Exception):
    """API 서버가 dry-run을 거부했다."""


class ConflictError(Exception):
    """읽은 뒤 다른 주체가 리소스를 바꿨다."""


class ClusterReader(Protocol):
    def get(self, ref: Ref) -> Manifest | None:
        """없음이 확인되면 None, 확인할 수 없으면 ClusterUnavailableError."""

    def count_pods(self, namespace: str, selector: dict[str, str]) -> int: ...

    def count_ready_endpoints(self, ref: Ref) -> int: ...


class ClusterWriter(Protocol):
    """Action Gateway 프로세스만 구현체를 가진다."""

    def dry_run(self, request: ActionRequest) -> Manifest: ...

    def apply(self, request: ActionRequest, before: Manifest | None) -> Manifest:
        """before 이후 spec이 바뀌었으면 ConflictError.

        resourceVersion만 비교하면 안 된다. Deployment는 status가 바뀔 때마다 값이 올라가
        장애 중에는 거의 항상 충돌한다. spec을 비교한 뒤 최신 resourceVersion으로 쓴다.
        """

    def undo(self, attempt: Attempt) -> None:
        """after 이후 spec이 바뀌었으면 ConflictError. 생성한 리소스는 삭제한다."""


class ActionLedger(Protocol):
    def get(self, key: str) -> Attempt | None: ...

    def reserve(self, attempt: Attempt) -> bool:
        """key가 처음이면 저장하고 True. 이미 있으면 False. 원자적이어야 한다."""

    def update(self, attempt: Attempt) -> None: ...


class ActionGateway(Protocol):
    def submit(self, run_id: str, seq: int, request: ActionRequest) -> Attempt: ...

    def rollback(self, attempt: Attempt) -> Attempt: ...


class WorkflowStore(Protocol):
    def verified(self, symptom: Symptom) -> list[Workflow]: ...

    def save(self, workflow: Workflow) -> None: ...


class Investigator(Protocol):
    """읽기 도구로 원인을 조사하고 다음 조치 하나를 제안하는 LLM 에이전트."""

    def propose(
        self, incident: Incident, attempts: list[Attempt]
    ) -> tuple[ActionRequest | None, Usage]: ...


class Crystallizer(Protocol):
    def draft(self, incident: Incident, run: RunResult) -> tuple[Workflow, Usage]: ...

    def revise(self, workflow: Workflow, failures: list[CaseResult]) -> tuple[Workflow, Usage]: ...


class ReplayLab(Protocol):
    def run(self, workflow: Workflow) -> list[CaseResult]: ...
