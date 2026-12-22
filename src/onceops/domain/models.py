"""구성요소가 주고받는 모든 데이터의 정의. 이 파일의 변경은 계약 변경이다."""

from enum import StrEnum
from typing import Annotated, Literal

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


class Incident(Strict):
    id: str
    ref: Ref
    symptom: Symptom

    @property
    def bindings(self) -> dict[str, str]:
        return {"namespace": self.ref.namespace, "name": self.ref.name}


# --- 워크플로 (LLM이 만들 수 있는 유일한 산출물. 코드가 아니라 데이터) --------


class Probe(StrEnum):
    EXISTS = "exists"
    FIELD = "field"
    READY_ENDPOINTS = "ready_endpoints"
    SELECTOR_MATCHES = "selector_matches"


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
    ROLLED_BACK = "rolled_back"
    ROLLBACK_CONFLICT = "rollback_conflict"


class Attempt(Strict):
    key: str
    run_id: str
    seq: int
    request: ActionRequest
    gates: list[GateResult]
    status: AttemptStatus
    before: Manifest | None = None
    after: Manifest | None = None


# --- 라우팅과 결과 ----------------------------------------------------------


class RouteDecision(Strict):
    workflow: Workflow | None
    reason: str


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


class RunResult(Strict):
    recovered: bool
    attempts: list[Attempt] = []
    usage: Usage = Usage()


class Outcome(Strict):
    incident_id: str
    recovered: bool
    route: Literal["reuse", "explore", "reuse_then_explore"]
    route_reason: str
    workflow_id: str | None = None
    attempts: list[Attempt]
    usage: Usage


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
