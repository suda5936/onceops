import pytest

from fakes import MemoryStore, uid
from onceops.domain.models import (
    CaseKind,
    CaseResult,
    Incident,
    Recovery,
    Ref,
    ReplayCase,
    RunResult,
    Symptom,
    Usage,
    WorkflowStatus,
)
from onceops.promotion import Promoter, verified

INCIDENT = Incident(
    id=uid("i"),
    cluster="test",
    ref=Ref(kind="Service", namespace="a", name="web"),
    symptom=Symptom.NO_READY_ENDPOINTS,
)
RUN_ID = uid("promote")
RECOVERED = RunResult(recovery=Recovery.RECOVERED)
REPLAY_CASES = [ReplayCase(kind=CaseKind.ORIGIN, scenario="past", source_incident=uid("past"))]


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
        self.run_ids, self.replayed = [], []

    def draft(self, run_id, incident, run):
        self.run_ids.append(run_id)
        return self.workflow, Usage(llm_calls=1)

    def revise(self, run_id, workflow, failures):
        self.run_ids.append(run_id)
        self.failures.append(failures)
        return workflow, Usage(llm_calls=1)

    def run(self, workflow, replay_cases):
        self.runs += 1
        self.replayed.append(list(replay_cases))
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
    result, usage = Promoter(fake, fake, store).promote(
        RUN_ID, INCIDENT, RECOVERED, cases=REPLAY_CASES
    )
    assert (result.status, result.version, fake.runs) == (status, version, runs)
    assert usage.llm_calls == version
    assert fake.run_ids == [RUN_ID] * version  # 초안 한 번과 보강 version - 1번
    assert fake.replayed == [REPLAY_CASES] * runs
    assert all([f.kind for f in fs] == [CaseKind.COUNTEREXAMPLE] for fs in fake.failures)
    assert store.items == [result]


def test_missing_counterexample_is_not_a_pass():
    assert not verified(cases(misapplied=False)[:2])


@pytest.mark.parametrize("recovery", [Recovery.NOT_RECOVERED, Recovery.UNKNOWN, None])
def test_unrecovered_run_cannot_be_promoted(selector_workflow, recovery):
    fake, store = Fake(selector_workflow, 0), MemoryStore()
    # pydantic의 ValidationError도 ValueError라서 raises 밖에서 만든다
    run = RunResult(recovery=recovery)
    with pytest.raises(ValueError):
        Promoter(fake, fake, store).promote(RUN_ID, INCIDENT, run)
    assert (fake.run_ids, store.items) == ([], [])


def test_reinforcing_a_failed_workflow_is_not_silently_ignored(selector_workflow):
    fake, store = Fake(selector_workflow, 0), MemoryStore()
    with pytest.raises(NotImplementedError):
        Promoter(fake, fake, store).promote(RUN_ID, INCIDENT, RECOVERED, failed=selector_workflow)
    assert (fake.run_ids, store.items) == ([], [])
