"""장애 하나를 끝까지 처리한다: 재사용을 먼저 시도하고, 아니면 탐색한다."""

from uuid import UUID, uuid5

from onceops.domain.models import AttemptStatus, Incident, Outcome, RunKind
from onceops.graphs.executor import WorkflowExecutor
from onceops.graphs.explorer import Explorer
from onceops.ports import Learner
from onceops.router import Router


def run_id(incident: Incident, kind: RunKind) -> UUID:
    """같은 장애의 같은 종류는 항상 같은 값이다.

    재시작한 뒤 같은 경로를 타면 같은 조치를 다시 실행하지 않는다. 다른 경로를 타는 경우는
    IncidentStore.begin이 막는다(T-03에서 연결).
    """
    return uuid5(incident.id, kind)


class Engine:
    def __init__(
        self,
        router: Router,
        executor: WorkflowExecutor,
        explorer: Explorer,
        *,
        learner: Learner | None = None,
    ) -> None:
        if learner is not None:
            raise NotImplementedError("T-12")
        self._router = router
        self._executor = executor
        self._explorer = explorer

    def handle(self, incident: Incident) -> Outcome:
        decision = self._router.route(incident)
        workflow = decision.workflow
        if workflow is None:
            return Outcome(
                incident_id=incident.id,
                route="explore",
                route_reason=decision.reason,
                explore=self._explorer.run(run_id(incident, RunKind.EXPLORE), incident),
            )

        reuse = self._executor.run(run_id(incident, RunKind.REUSE), incident, workflow)
        # 모두 원복했을 때만 탐색한다. 바뀐 상태나 결과를 모르는 상태에서는 시작하지 않는다.
        explores = not reuse.recovered and all(
            a.status is AttemptStatus.ROLLED_BACK for a in reuse.attempts
        )
        return Outcome(
            incident_id=incident.id,
            route="reuse_then_explore" if explores else "reuse",
            route_reason=decision.reason,
            workflow_id=workflow.id,
            workflow_version=workflow.version,
            reuse=reuse,
            explore=self._explorer.run(run_id(incident, RunKind.EXPLORE), incident)
            if explores
            else None,
        )
