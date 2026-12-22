"""Action Gateway의 내부 HTTP API. 이 프로세스만 쓰기 ServiceAccount로 실행한다."""

from typing import NoReturn

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from onceops.api.errors import install
from onceops.api.schemas import Problem
from onceops.domain.models import ActionRequest, Attempt

router = APIRouter(
    prefix="/internal/v1",
    dependencies=[Depends(HTTPBearer())],
    responses={code: {"model": Problem} for code in (401, 403, 409, 422, 501)},
)


class SubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str
    seq: int = Field(ge=0)
    action: ActionRequest


def _todo() -> NoReturn:
    raise HTTPException(status_code=501, detail="미구현: T-02")


@router.post("/attempts")
def submit(body: SubmitRequest) -> Attempt:
    """같은 (run_id, seq)는 저장된 결과를 돌려준다. 내용이 다르면 409."""
    _todo()


@router.post("/attempts/{key}/rollback")
def rollback(key: str) -> Attempt:
    _todo()


app = FastAPI(title="OnceOps Action Gateway (internal)", version="0.1.0")
install(app)
app.include_router(router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
