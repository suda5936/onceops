"""승격 루프: 초안 → 재현 검증 → 반례로 보강. 통과한 것만 등록한다."""

from collections.abc import Sequence
from uuid import UUID

from onceops.domain.models import (
    CaseKind,
    CaseResult,
    Incident,
    ReplayCase,
    RunResult,
    Usage,
    Workflow,
    WorkflowStatus,
)
from onceops.ports import Crystallizer, ReplayLab, WorkflowStore


class Promoter:
    def __init__(
        self,
        crystallizer: Crystallizer,
        lab: ReplayLab,
        store: WorkflowStore,
        *,
        max_revisions: int = 3,
    ) -> None:
        self._crystallizer = crystallizer
        self._lab = lab
        self._store = store
        self._max_revisions = max_revisions

    def promote(
        self,
        run_id: UUID,
        incident: Incident,
        run: RunResult,
        *,
        failed: Workflow | None = None,
        cases: Sequence[ReplayCase] = (),
    ) -> tuple[Workflow, Usage]:
        """승격 비용을 숨기지 않도록 사용량을 함께 돌려준다.

        failed는 보강할 버전이고 cases는 그 워크플로의 이전 사례와 새 사례다.
        """
        if failed is not None:
            raise NotImplementedError("T-12")
        if not run.recovered:
            raise ValueError("회복을 확인한 실행만 승격할 수 있음")
        workflow, usage = self._crystallizer.draft(run_id, incident, run)
        for revision in range(self._max_revisions + 1):
            results = self._lab.run(workflow, cases)
            if verified(results):
                return self._finish(workflow, WorkflowStatus.VERIFIED), usage
            if revision == self._max_revisions:
                break
            revised, extra = self._crystallizer.revise(
                run_id, workflow, [r for r in results if not r.passed]
            )
            workflow = revised.model_copy(
                update={"id": workflow.id, "version": workflow.version + 1}
            )
            usage = usage + extra
        return self._finish(workflow, WorkflowStatus.REJECTED), usage

    def _finish(self, workflow: Workflow, status: WorkflowStatus) -> Workflow:
        final = workflow.model_copy(update={"status": status})
        self._store.save(final)
        return final


def verified(results: list[CaseResult]) -> bool:
    """세 종류를 모두 시험했고 전부 통과해야 한다. 빠진 종류는 통과로 치지 않는다."""
    return {r.kind for r in results} == set(CaseKind) and all(r.passed for r in results)
