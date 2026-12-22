"""적용 판정: 정확히 하나의 워크플로만 확실히 맞을 때 재사용한다."""

from onceops.checks import evaluate
from onceops.domain.models import CheckResult, Incident, RouteDecision, Workflow
from onceops.ports import ClusterReader, WorkflowStore


class Router:
    def __init__(self, store: WorkflowStore, reader: ClusterReader) -> None:
        self._store = store
        self._reader = reader

    def route(self, incident: Incident) -> RouteDecision:
        matched: list[Workflow] = []
        uncertain: list[Workflow] = []
        for workflow in self._store.verified(incident.symptom):
            result = self._applicability(workflow, incident)
            if result is CheckResult.PASS:
                matched.append(workflow)
            elif result is CheckResult.UNKNOWN:
                uncertain.append(workflow)

        if uncertain:
            return _abstain(f"확인할 수 없는 후보: {', '.join(w.id for w in uncertain)}")
        if not matched:
            return _abstain("조건에 맞는 워크플로 없음")
        if len(matched) > 1:
            return _abstain(f"후보가 둘 이상: {', '.join(w.id for w in matched)}")
        return RouteDecision(workflow=matched[0], reason=f"{matched[0].id} 조건 모두 통과")

    def _applicability(self, workflow: Workflow, incident: Incident) -> CheckResult:
        """FAIL이 하나라도 있으면 확실히 다른 원인이므로 UNKNOWN보다 우선한다."""
        results = [
            evaluate(check, self._reader, incident.bindings)
            for check in [*workflow.preconditions, *workflow.discriminators]
        ]
        if CheckResult.FAIL in results:
            return CheckResult.FAIL
        if CheckResult.UNKNOWN in results:
            return CheckResult.UNKNOWN
        return CheckResult.PASS


def _abstain(reason: str) -> RouteDecision:
    return RouteDecision(workflow=None, reason=reason)
