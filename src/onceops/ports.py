"""구성요소 사이의 경계. 구현은 adapters/에, 테스트용 가짜는 tests/fakes.py에 둔다."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    AttemptRecord,
    AttemptStatus,
    CaseResult,
    Incident,
    IncidentStatus,
    Kind,
    LearningClaim,
    LearningJob,
    LearningResult,
    Manifest,
    Observation,
    Ref,
    ReplayCase,
    Route,
    RouteDecision,
    Run,
    RunResult,
    RunStatus,
    RunStep,
    Symptom,
    Usage,
    Workflow,
)


class ClusterUnavailableError(Exception):
    """조회 실패. '리소스가 없음'과 반드시 구분한다."""


class DryRunRejectedError(Exception):
    """API 서버가 dry-run을 거부했다."""


class ConflictError(Exception):
    """읽은 뒤 다른 주체가 리소스를 바꿨다. 쓰지 않은 것이 확실하다."""


class WriteRejectedError(Exception):
    """API 서버가 쓰기를 거부했다. 쓰지 않은 것이 확실하다."""


class ResultUnknownError(Exception):
    """시간 초과처럼 썼는지 알 수 없다. 다시 시도하지 않는다."""


class InvalidStateError(Exception):
    """지금 상태에서 할 수 없는 요청이다. 아무것도 바꾸지 않았다."""


class ClusterReader(Protocol):
    """모든 메서드는 확인할 수 없으면 ClusterUnavailableError. 일부만 읽은 결과를 돌려주지 않는다.

    이벤트와 로그처럼 LLM이 조사할 때만 쓰는 읽기는 넣지 않는다. T-05에서 별도 포트로 정한다.
    """

    def get(self, ref: Ref) -> Manifest | None:
        """없음이 확인되면 None."""

    def list_resources(self, kind: Kind, namespace: str) -> list[Manifest]: ...

    def list_pods(self, namespace: str, selector: dict[str, str]) -> list[Manifest]:
        """끝난 파드(Succeeded, Failed)와 삭제 중인 파드는 뺀다. 빈 selector는 모든 파드다."""

    def count_ready_endpoints(self, ref: Ref) -> int:
        """EndpointSlice가 없으면 0."""


class ClusterWriter(Protocol):
    """Action Gateway 프로세스만 구현체를 가진다.

    apply와 undo는 쓰지 못한 이유를 ConflictError, WriteRejectedError, ResultUnknownError로
    구분한다. 확실하지 않으면 ResultUnknownError다.
    """

    def dry_run(self, request: ActionRequest) -> Manifest: ...

    def apply(self, request: ActionRequest, before: Manifest | None) -> Manifest:
        """before 이후 spec이 바뀌었으면 ConflictError.

        resourceVersion만 비교하면 안 된다. Deployment는 status가 바뀔 때마다 값이 올라가
        장애 중에는 거의 항상 충돌한다. spec을 비교한 뒤 최신 resourceVersion으로 쓴다.
        """

    def undo(self, record: AttemptRecord) -> None:
        """after 이후 spec이 바뀌었으면 ConflictError. 생성한 리소스는 삭제한다."""


class ActionLedger(Protocol):
    """변경 전후 상태는 암호화해 저장한다."""

    def get(self, key: str) -> AttemptRecord | None: ...

    def reserve(self, record: AttemptRecord) -> bool:
        """key가 처음이면 저장하고 True. 이미 있으면 False. 원자적이어야 한다."""

    def transition(self, record: AttemptRecord, expected: AttemptStatus) -> bool:
        """저장된 상태가 expected일 때만 record로 바꾸고 True. 원자적이어야 한다."""


class ActionGateway(Protocol):
    def submit(self, run_id: UUID, seq: int, request: ActionRequest) -> Attempt: ...

    def approve(self, key: str) -> Attempt:
        """사람이 승인한 조치를 실행한다. 승인은 관문 2만 대신한다.

        승인 기록은 구현체가 직접 확인한다. 기록이 없으면 InvalidStateError, 막힌 뒤 리소스가
        바뀌었으면 ConflictError. 이미 실행했으면 저장된 결과를 돌려준다. 관문 1이나 3에서 다시
        막히면 실행하지 않고, 새 이유를 기록한 proposed를 돌려준다. key가 없으면 KeyError.
        """

    def rollback(self, key: str) -> Attempt:
        """부른 쪽의 내용이 아니라 저장된 기록으로 원복한다. 기록이 없으면 KeyError."""

    def observe(self, key: str) -> Observation:
        """지금 리소스를 변경 전후와 비교한다. 상태를 바꾸지 않는다. key가 없으면 KeyError."""

    def resolve(self, key: str, *, written: bool, by: str) -> Attempt:
        """applying이나 rolling_back으로 남은 조치를 사람이 확인한 결과로 확정한다.

        applying은 applied 또는 not_applied, rolling_back은 rolled_back 또는 applied가 된다.
        다른 상태면 InvalidStateError, key가 없으면 KeyError.
        """


class IncidentStore(Protocol):
    def open(self, incident: Incident) -> bool:
        """같은 대상의 같은 증상이 진행 중이면 저장하지 않고 False. 원자적이어야 한다."""

    def begin(self, incident_id: UUID) -> bool:
        """open일 때만 handling으로 바꾸고 True. 원자적이어야 한다.

        False면 처리 중이거나, 중단됐거나, 이미 끝난 장애이므로 처리하지 않는다.
        조치의 성공 여부와는 관계없다.
        """

    def with_status(self, status: IncidentStatus) -> list[Incident]:
        """엔진이 시작할 때 이전 프로세스가 남긴 장애를 찾는다. 오래된 것부터 돌려준다."""

    def set_status(self, incident_id: UUID, status: IncidentStatus) -> None: ...

    def set_route(self, incident_id: UUID, route: Route, reason: str) -> None: ...


class RunStore(Protocol):
    def start(self, run: Run) -> bool:
        """id가 처음이면 저장하고 True. 조치를 기록하기 전에 불러야 한다.

        False면 이전 실행이 중단된 것이다. 재사용과 탐색은 다시 실행하지 않는다. 승격은
        운영 클러스터에 쓰지 않으므로 같은 실행에 이어서 기록한다.
        """

    def finish(self, run_id: UUID, status: RunStatus) -> None: ...

    def add_step(self, step: RunStep) -> None: ...

    def steps(self, run_id: UUID) -> list[RunStep]:
        """seq 순서. Crystallizer가 탐색 실행의 조사 기록을 읽는다."""

    def add_usage(self, run_id: UUID, model: str, usage: Usage) -> None:
        """LLM을 부를 때마다 한 번 부른다. 중간에 멈춰도 비용이 남아야 한다."""


class ProposalStore(Protocol):
    """목록 조회와 결정 저장은 T-09에서 정한다."""

    def add_blocked(self, incident_id: UUID, attempt: Attempt, summary: str) -> None: ...

    def approved_by(self, key: str) -> str | None:
        """승인한 사람. 승인 기록이 없으면 None."""

    def expire(self, key: str) -> None:
        """리소스가 바뀌었거나 승인 후 관문에서 다시 막혀 더는 실행할 수 없다."""


class WorkflowStore(Protocol):
    def verified(self, symptom: Symptom) -> list[Workflow]: ...

    def save(self, workflow: Workflow) -> None: ...

    def disable(
        self, workflow_id: str, version: int, reason: str, incident_id: UUID | None = None
    ) -> bool:
        """verified일 때만 disabled로 바꾸고 True. 원자적이어야 한다.

        incident_id는 재사용이 실패한 장애다. 사람이 중단했으면 None.
        """

    def cases(self, workflow_id: str) -> list[ReplayCase]:
        """모든 버전에서 시험한 사례. 새 버전은 이것을 전부 통과해야 한다."""


class Investigator(Protocol):
    """읽기 도구로 원인을 조사하고 다음 조치 하나를 제안하는 LLM 에이전트.

    조사 단계와 토큰은 구현체가 run_id로 RunStore에 직접 기록한다.
    """

    def propose(
        self, run_id: UUID, incident: Incident, attempts: list[Attempt]
    ) -> tuple[ActionRequest | None, Usage]: ...


class Crystallizer(Protocol):
    """토큰은 구현체가 run_id로 RunStore에 직접 기록한다. run_id는 승격 실행이다.

    조사 기록은 구현체가 탐색 실행의 id로 RunStore.steps에서 읽는다.
    """

    def draft(self, run_id: UUID, incident: Incident, run: RunResult) -> tuple[Workflow, Usage]: ...

    def revise(
        self, run_id: UUID, workflow: Workflow, failures: list[CaseResult]
    ) -> tuple[Workflow, Usage]: ...


class ReplayLab(Protocol):
    def run(self, workflow: Workflow, cases: Sequence[ReplayCase]) -> list[CaseResult]:
        """기본 시나리오에 cases를 더해 시험한다."""


class Learner(Protocol):
    """엔진이 학습에 알리는 통로. 엔진에 주지 않으면 학습이 꺼진다. 본실험에서는 반드시 끈다."""

    def reuse_failed(self, incident: Incident, workflow: Workflow, reuse: RunResult) -> None:
        """탐색하기 전에 부른다. 워크플로의 잘못일 때만 그 버전을 끈다."""

    def explored(
        self,
        incident: Incident,
        decision: RouteDecision,
        reuse: RunResult | None,
        explore: RunResult,
    ) -> None:
        """승격이나 보강 작업을 등록만 하고 바로 돌아온다. 복구를 늦추지 않는다."""


class LearningQueue(Protocol):
    def enqueue(self, job: LearningJob) -> bool:
        """key가 처음이면 저장하고 True. 이미 있으면 False. 원자적이어야 한다."""

    def claim(self, lease_s: float) -> LearningClaim | None:
        """할 작업이 없으면 None. 기한이 지난 작업은 다른 작업자가 이어받는다."""

    def complete(self, claim: LearningClaim, result: LearningResult) -> bool:
        """워크플로, 사례, 작업 상태를 한 트랜잭션으로 저장한다.

        그사이 다른 작업자가 이어받았으면 아무것도 저장하지 않고 False.
        """
