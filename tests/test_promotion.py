import pytest

from fakes import MemoryStore
from onceops.domain.models import (
    CaseKind,
    CaseResult,
    Incident,
    Ref,
    RunResult,
    Symptom,
    Usage,
    WorkflowStatus,
)
from onceops.promotion import Promoter, verified

INCIDENT = Incident(
    id="i",
    ref=Ref(kind="Service", namespace="a", name="web"),
    symptom=Symptom.NO_READY_ENDPOINTS,
)


def cases(*, misapplied: bool) -> list[CaseResult]:
    return [
        CaseResult(kind=CaseKind.ORIGIN, scenario="o", executed=True, recovered=True),
        CaseResult(kind=CaseKind.VARIANT, scenario="v", executed=True, recovered=True),
        CaseResult(
            kind=CaseKind.COUNTEREXAMPLE, scenario="c", executed=misapplied, recovered=False
        ),
    ]


class Fake:
    """처음 bad번은 반례를 잘못 실행한다."""

    def __init__(self, workflow, bad: int) -> None:
        self.workflow, self.bad, self.runs, self.failures = workflow, bad, 0, []

    def draft(self, incident, run):
        return self.workflow, Usage(llm_calls=1)

    def revise(self, workflow, failures):
        self.failures.append(failures)
        return workflow, Usage(llm_calls=1)

    def run(self, workflow):
        self.runs += 1
        return cases(misapplied=self.runs <= self.bad)


@pytest.mark.parametrize(
    ("bad", "status", "version", "runs"),
    [
        (0, WorkflowStatus.VERIFIED, 1, 1),
        (3, WorkflowStatus.VERIFIED, 4, 4),
        (4, WorkflowStatus.REJECTED, 4, 4),
    ],
)
def test_revises_with_counterexamples_up_to_three_times(
    selector_workflow, bad, status, version, runs
):
    fake, store = Fake(selector_workflow, bad), MemoryStore()
    result, usage = Promoter(fake, fake, store).promote(INCIDENT, RunResult(recovered=True))
    assert (result.status, result.version, fake.runs) == (status, version, runs)
    assert usage.llm_calls == version
    assert all([f.kind for f in fs] == [CaseKind.COUNTEREXAMPLE] for fs in fake.failures)
    assert store.items == [result]


def test_missing_counterexample_is_not_a_pass():
    assert not verified(cases(misapplied=False)[:2])


def test_unrecovered_run_cannot_be_promoted(selector_workflow):
    fake = Fake(selector_workflow, 0)
    with pytest.raises(ValueError):
        Promoter(fake, fake, MemoryStore()).promote(INCIDENT, RunResult(recovered=False))
