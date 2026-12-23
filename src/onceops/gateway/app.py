"""Action Gateway의 내부 HTTP API. 이 프로세스만 쓰기 ServiceAccount로 실행한다."""

from typing import NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from onceops.api.errors import install
from onceops.api.schemas import Problem
from onceops.domain.models import ActionRequest, Attempt, Observation

router = APIRouter(
    prefix="/internal/v1",
    dependencies=[Depends(HTTPBearer())],
    responses={code: {"model": Problem} for code in (401, 403, 409, 422, 501)},
)


class SubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: UUID
    seq: int = Field(ge=0)
    action: ActionRequest


class ResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    written: bool = Field(description="쓰기나 원복이 클러스터에 반영됐는지 사람이 확인한 결과")
    by: str = Field(min_length=1)


def _todo() -> NoReturn:
    raise HTTPException(status_code=501, detail="미구현: T-02")


@router.post("/attempts")
def submit(body: SubmitRequest) -> Attempt:
    """같은 (run_id, seq)는 저장된 결과를 돌려준다. 내용이 다르면 409."""
    _todo()


@router.post("/attempts/{key}/approve", responses={404: {"model": Problem}})
def approve(key: str) -> Attempt:
    """사람이 승인한 조치를 실행한다. 승인 기록이 없거나 리소스가 바뀌었으면 409.

    관문 1이나 3에서 다시 막히면 실행하지 않고 status가 proposed인 정상 응답을 돌려준다.
    """
    _todo()


@router.get("/attempts/{key}/observation", responses={404: {"model": Problem}})
def observe(key: str) -> Observation:
    """지금 리소스를 변경 전후와 비교한다. 참고용이며 상태를 바꾸지 않는다."""
    _todo()


@router.post("/attempts/{key}/resolve", responses={404: {"model": Problem}})
def resolve(key: str, body: ResolveRequest) -> Attempt:
    """결과를 모르는 조치를 확정한다. applying이나 rolling_back이 아니면 409."""
    _todo()


@router.post("/attempts/{key}/rollback", responses={404: {"model": Problem}})
def rollback(key: str) -> Attempt:
    _todo()


app = FastAPI(title="OnceOps Action Gateway (internal)", version="0.1.0")
install(app)
app.include_router(router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
