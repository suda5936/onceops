"""조회·승인 API. 클러스터 쓰기 권한이 없다. 구현 전 경로는 501을 돌려준다."""

from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.security import HTTPBearer

from onceops.api.errors import install
from onceops.api.schemas import (
    Decision,
    ExperimentCreate,
    ExperimentSummary,
    IncidentDetail,
    IncidentSummary,
    Page,
    Problem,
    Proposal,
    Resolution,
    WorkflowDetail,
    WorkflowSummary,
)
from onceops.domain.models import Attempt, Observation, Symptom, WorkflowStatus

Cursor = Annotated[str | None, Query(description="이전 응답의 next_cursor")]
Limit = Annotated[int, Query(ge=1, le=200)]

router = APIRouter(
    prefix="/v1",
    dependencies=[Depends(HTTPBearer())],
    responses={code: {"model": Problem} for code in (401, 403, 422, 501)},
)
NOT_FOUND: dict[int | str, dict[str, object]] = {404: {"model": Problem}}
CONFLICT: dict[int | str, dict[str, object]] = {409: {"model": Problem}}


def _todo(task: str) -> NoReturn:
    raise HTTPException(status_code=501, detail=f"미구현: {task}")


@router.get("/incidents", tags=["incidents"])
def list_incidents(
    namespace: str | None = None,
    symptom: Symptom | None = None,
    active: bool | None = None,
    cursor: Cursor = None,
    limit: Limit = 50,
) -> Page[IncidentSummary]:
    _todo("T-09")


@router.get("/incidents/{incident_id}", tags=["incidents"], responses=NOT_FOUND)
def get_incident(incident_id: UUID) -> IncidentDetail:
    _todo("T-09")


@router.get("/workflows", tags=["workflows"])
def list_workflows(
    status: WorkflowStatus | None = None, cursor: Cursor = None, limit: Limit = 50
) -> Page[WorkflowSummary]:
    _todo("T-09")


@router.get("/workflows/{workflow_id}/versions/{version}", tags=["workflows"], responses=NOT_FOUND)
def get_workflow(workflow_id: str, version: int) -> WorkflowDetail:
    _todo("T-09")


@router.post(
    "/workflows/{workflow_id}/versions/{version}/disable",
    tags=["workflows"],
    status_code=204,
    responses=NOT_FOUND | CONFLICT,
)
def disable_workflow(workflow_id: str, version: int) -> None:
    """검증된 버전의 사용을 즉시 중단한다."""
    _todo("T-09")


@router.get("/proposals", tags=["proposals"])
def list_proposals(
    pending: bool = True, cursor: Cursor = None, limit: Limit = 50
) -> Page[Proposal]:
    _todo("T-09")


@router.post(
    "/proposals/{proposal_id}/decision", tags=["proposals"], responses=NOT_FOUND | CONFLICT
)
def decide_proposal(proposal_id: UUID, body: Decision) -> Proposal:
    """이미 결정했거나 대상 리소스가 바뀌었으면 409."""
    _todo("T-09")


@router.get("/attempts/{key}/observation", tags=["attempts"], responses=NOT_FOUND)
def observe_attempt(key: str) -> Observation:
    """확정하기 전에 볼 비교 결과. 지금 리소스가 변경 전과 후 중 어느 쪽과 같은지 보여준다."""
    _todo("T-09")


@router.post("/attempts/{key}/resolution", tags=["attempts"], responses=NOT_FOUND | CONFLICT)
def resolve_attempt(key: str, body: Resolution) -> Attempt:
    """결과를 모르는 조치를 사람이 확정한다. 이미 확정했으면 409."""
    _todo("T-09")


@router.post("/experiments", tags=["experiments"], status_code=201, responses=CONFLICT)
def create_experiment(body: ExperimentCreate) -> ExperimentSummary:
    """실험을 만들고 전체 trial을 pending으로 등록한다. 이름이 같으면 409."""
    _todo("T-10")


@router.get("/experiments/{experiment_id}/summary", tags=["experiments"], responses=NOT_FOUND)
def experiment_summary(experiment_id: UUID) -> ExperimentSummary:
    _todo("T-10")


app = FastAPI(title="OnceOps API", version="0.1.0")
install(app)
app.include_router(router)


@app.get("/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}
