"""장애 하나를 끝까지 처리한다: 재사용을 먼저 시도하고, 아니면 탐색한다."""

from onceops.domain.models import AttemptStatus, Incident, Outcome
from onceops.graphs.executor import WorkflowExecutor
from onceops.graphs.explorer import Explorer
from onceops.router import Router

# 원복하지 못한 변경이 남아 있으면 그 위에서 탐색을 시작하지 않는다.
_UNSAFE = {
    AttemptStatus.APPLYING,
    AttemptStatus.APPLIED,
    AttemptStatus.ROLLBACK_CONFLICT,
    AttemptStatus.PROPOSED,
}


class Engine:
    def __init__(self, router: Router, executor: WorkflowExecutor, explorer: Explorer) -> None:
        self._router = router
        self._executor = executor
        self._explorer = explorer

    def handle(self, incident: Incident) -> Outcome:
        decision = self._router.route(incident)
        if decision.workflow is None:
            run = self._explorer.run(f"{incident.id}-explore", incident)
            return Outcome(
                incident_id=incident.id,
                recovered=run.recovered,
                route="explore",
                route_reason=decision.reason,
                attempts=run.attempts,
                usage=run.usage,
            )

        reuse = self._executor.run(f"{incident.id}-reuse", incident, decision.workflow)
        if reuse.recovered or any(a.status in _UNSAFE for a in reuse.attempts):
            return Outcome(
                incident_id=incident.id,
                recovered=reuse.recovered,
                route="reuse",
                route_reason=decision.reason,
                workflow_id=decision.workflow.id,
                attempts=reuse.attempts,
                usage=reuse.usage,
            )
        explored = self._explorer.run(f"{incident.id}-explore", incident)
        return Outcome(
            incident_id=incident.id,
            recovered=explored.recovered,
            route="reuse_then_explore",
            route_reason=decision.reason,
            workflow_id=decision.workflow.id,
            attempts=[*reuse.attempts, *explored.attempts],
            usage=reuse.usage + explored.usage,
        )
