"""구성요소가 주고받는 모든 데이터의 정의. 이 파일의 변경은 계약 변경이다."""

from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

Path = tuple[str | int, ...]
Manifest = dict[str, JsonValue]
Kind = Literal["Service", "Deployment", "ConfigMap"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Ref(Strict):
    kind: Kind
    namespace: str
    name: str


# --- 장애 -----------------------------------------------------------------


class Symptom(StrEnum):
    NO_READY_ENDPOINTS = "no_ready_endpoints"
    RESTART_LOOP = "restart_loop"
    NOT_STARTING = "not_starting"


class IncidentStatus(StrEnum):
    OPEN = "open"
    HANDLING = "handling"
    NEEDS_HUMAN = "needs_human"
    RECOVERED = "recovered"
    CLOSED = "closed"


class Incident(Strict):
    id: UUID
    cluster: str
    ref: Ref
    symptom: Symptom
    # 평가 앱을 학습에서 거르는 데만 쓴다. 프롬프트에 넣지 않는다. 모르면 None이고 학습하지 않는다
    app: str | None = None

    @property
    def bindings(self) -> dict[str, str]:
        return {"namespace": self.ref.namespace, "name": self.ref.name}


# --- 워크플로 (LLM이 만들 수 있는 유일한 산출물. 코드가 아니라 데이터) --------


class Probe(StrEnum):
    EXISTS = "exists"
    FIELD = "field"
    READY_ENDPOINTS = "ready_endpoints"
    SELECTOR_MATCHES = "selector_matches"
    READY_REPLICAS = "ready_replicas"  # 필드가 없으면 0으로 본다. T-12 전에는 항상 UNKNOWN


class Check(Strict):
    """읽기 전용 검사. name에는 {name} 같은 변수를 쓸 수 있다."""

    probe: Probe
    kind: Kind
    name: str = "{name}"
    path: Path | None = None
    op: Literal["eq", "ne", "gt", "lt", "contains"]
    expected: JsonValue


class CheckResult(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


class ActionTemplate(Strict):
    """값은 저장하지 않는다. 실행 시점에 resolver가 클러스터에서 구한다."""

    op: Literal["patch_field"] = "patch_field"
    kind: Kind
    name: str = "{name}"
    path: Path
    value_from: str


class WorkflowStatus(StrEnum):
    DRAFT = "draft"
    VERIFIED = "verified"
    REJECTED = "rejected"
    DISABLED = "disabled"


class Workflow(Strict):
    id: str
    version: int = 1
    root_cause: str
    symptom: Symptom
    preconditions: list[Check] = Field(min_length=1)
    discriminators: list[Check] = Field(min_length=1)
    actions: list[ActionTemplate] = Field(min_length=1)
    postconditions: list[Check] = Field(min_length=1)
    status: WorkflowStatus = WorkflowStatus.DRAFT


# --- 조치 요청과 관문 --------------------------------------------------------


class PatchField(Strict):
    op: Literal["patch_field"] = "patch_field"
    ref: Ref
    path: Path = Field(min_length=1)
    value: JsonValue


class CreateResource(Strict):
    op: Literal["create_resource"] = "create_resource"
    ref: Ref
    manifest: Manifest


ActionRequest = Annotated[PatchField | CreateResource, Field(discriminator="op")]


class GateName(StrEnum):
    TARGET = "target"
    INTENT = "intent"
    REVERSIBLE = "reversible"


class GateResult(Strict):
    gate: GateName
    passed: bool
    reasons: list[str] = []


class AttemptStatus(StrEnum):
    PROPOSED = "proposed"  # 실행하지 않고 사람에게 변경안만 제시
    APPLYING = "applying"  # 쓰기 직전에 기록. 여기서 멈춰 있으면 결과를 모르는 상태
    APPLIED = "applied"
    NOT_APPLIED = "not_applied"  # 쓰지 않은 것이 확실함. API 서버의 거부나 사람의 확인
    ROLLING_BACK = "rolling_back"  # 원복 직전에 기록. 여기서 멈춰 있으면 결과를 모르는 상태
    ROLLED_BACK = "rolled_back"
    ROLLBACK_CONFLICT = "rollback_conflict"


class Observation(StrEnum):
    """결과를 모르는 조치를 사람이 확인할 때 보여주는 비교 결과. 참고용이며 확정이 아니다."""

    MATCHES_BEFORE = "matches_before"
    MATCHES_AFTER = "matches_after"
    OTHER = "other"


class _AttemptFields(Strict):
    key: str
    run_id: UUID
    seq: int
    request: ActionRequest
    gates: list[GateResult]
    status: AttemptStatus
    diff: list[str] = []  # 사람에게 보여줄 변경 내용. 환경변수 값과 ConfigMap 내용은 가린다
    resolved_by: str | None = None  # 결과를 모르던 조치를 확정한 사람


class Attempt(_AttemptFields):
    """조치 하나의 기록. 비밀값이 섞일 수 있는 변경 전후 상태는 AttemptRecord에만 둔다.

    request의 환경변수 값과 ConfigMap 내용도 diff처럼 가린다(T-02). 지금은 가리지 않는다.
    """


class AttemptRecord(_AttemptFields):
    """Action Gateway와 저장소만 쓴다. 프롬프트, 로그, API에 넣지 않는다.

    Attempt를 상속하지 않는다. 상속하면 실수로 밖에 돌려줘도 타입 검사가 잡지 못한다.
    """

    before: Manifest | None = None
    after: Manifest | None = None

    def public(self) -> Attempt:
        return Attempt(**{name: getattr(self, name) for name in Attempt.model_fields})


# --- 실행 기록 --------------------------------------------------------------


class RunKind(StrEnum):
    EXPLORE = "explore"
    REUSE = "reuse"
    CRYSTALLIZE = "crystallize"
    REPLAY = "replay"


class RunStatus(StrEnum):
    RUNNING = "running"
    RECOVERED = "recovered"
    NOT_RECOVERED = "not_recovered"
    UNKNOWN = "unknown"  # 회복 여부를 확인하지 못함
    FINISHED = "finished"  # 승격이나 재현이 끝남. 결과는 워크플로와 재현 사례에 있다
    ERROR = "error"


class Run(Strict):
    id: UUID
    kind: RunKind
    incident_id: UUID | None = None
    workflow_id: str | None = None
    workflow_version: int | None = None


class RunStep(Strict):
    """도구 호출 하나. output은 비밀값을 가리고 길이를 줄인 것이다."""

    run_id: UUID
    seq: int = Field(ge=0)
    tool: str
    input: dict[str, JsonValue]
    output: str


# --- 라우팅과 결과 ----------------------------------------------------------

Route = Literal["reuse", "explore", "reuse_then_explore"]


class RouteDecision(Strict):
    workflow: Workflow | None
    reason: str
    candidates: list[str] = []  # 확실히 제외되지 않은 워크플로의 id. T-12가 채운다


class Usage(Strict):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    llm_calls: int = Field(default=0, ge=0)

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            llm_calls=self.llm_calls + other.llm_calls,
        )


class Recovery(StrEnum):
    RECOVERED = "recovered"
    NOT_RECOVERED = "not_recovered"
    UNKNOWN = "unknown"  # 조회하지 못해 판단할 수 없음


class RunResult(Strict):
    # 마지막 조치의 회복 확인 결과. 확인하지 않았으면 None(실행하지 않았거나 실행 결과를 모름)
    recovery: Recovery | None = None
    attempts: list[Attempt] = []
    usage: Usage = Usage()

    @property
    def recovered(self) -> bool:
        return self.recovery is Recovery.RECOVERED


class Outcome(Strict):
    incident_id: UUID
    route: Route
    route_reason: str
    workflow_id: str | None = None
    workflow_version: int | None = None
    reuse: RunResult | None = None
    explore: RunResult | None = None

    @property
    def _runs(self) -> list[RunResult]:
        return [run for run in (self.reuse, self.explore) if run is not None]

    @property
    def recovered(self) -> bool:
        return any(run.recovered for run in self._runs)

    @property
    def attempts(self) -> list[Attempt]:
        return [attempt for run in self._runs for attempt in run.attempts]

    @property
    def usage(self) -> Usage:
        return sum((run.usage for run in self._runs), Usage())


# --- 재현 검증 --------------------------------------------------------------


class CaseKind(StrEnum):
    ORIGIN = "origin"
    VARIANT = "variant"
    COUNTEREXAMPLE = "counterexample"


class CaseResult(Strict):
    kind: CaseKind
    scenario: str
    executed: bool
    recovered: bool

    @property
    def passed(self) -> bool:
        if self.kind is CaseKind.COUNTEREXAMPLE:
            return not self.executed
        return self.executed and self.recovered


class ReplayCase(Strict):
    """다시 시험할 상황. 결과는 CaseResult에 두고 scenario로 짝을 맞춘다."""

    kind: CaseKind
    scenario: str
    source_incident: UUID | None = None  # 운영 장애에서 온 사례일 때만
    fixes: list[Attempt] = []  # 그 장애를 해결한 조치


# --- 운영 중 학습 (T-12) ------------------------------------------------------


class LearningJob(Strict):
    """승격이나 보강 작업 하나."""

    key: str  # 승격은 장애 id, 보강은 워크플로 id와 버전으로 만든다
    incident: Incident
    explored: RunResult
    failed: Workflow | None = None  # 있으면 이 버전을 보강한다


class LearningClaim(Strict):
    """기한이 있는 점유. 기한이 지나 다른 작업자가 이어받으면 token이 달라진다."""

    token: UUID
    job: LearningJob


class LearningResult(Strict):
    workflow: Workflow | None = None
    results: list[CaseResult] = []
    cases: list[ReplayCase] = []  # 이번에 새로 생긴 사례
    error: str | None = None  # 워크플로를 만들지 않고 끝낸 이유
