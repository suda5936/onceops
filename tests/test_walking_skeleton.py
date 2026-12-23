"""SPEC 11장의 시연 시나리오를 가짜 클러스터에서 끝까지 실행한다."""

import pytest

from fakes import (
    FakeCluster,
    MemoryLedger,
    MemoryStore,
    ScriptedInvestigator,
    deployment,
    service,
    uid,
)
from onceops.domain.models import (
    Attempt,
    AttemptStatus,
    CaseKind,
    CaseResult,
    Incident,
    PatchField,
    Recovery,
    Ref,
    RouteDecision,
    RunKind,
    RunResult,
    Symptom,
    Usage,
    WorkflowStatus,
)
from onceops.engine import Engine, run_id
from onceops.gateway.service import Gateway
from onceops.graphs.executor import WorkflowExecutor
from onceops.graphs.explorer import Explorer
from onceops.promotion import Promoter
from onceops.router import Router
from onceops.verifier import Verifier


def build(cluster, store, *proposals, ledger=None) -> Engine:
    gateway = Gateway(cluster, cluster, ledger or MemoryLedger())
    verifier = Verifier(cluster, timeout_s=0)
    return Engine(
        Router(store, cluster),
        WorkflowExecutor(cluster, gateway, verifier),
        Explorer(ScriptedInvestigator(*proposals), gateway, verifier),
    )


def incident(namespace: str) -> Incident:
    ref = Ref(kind="Service", namespace=namespace, name="web")
    return Incident(
        id=uid(f"inc-{namespace}"),
        cluster="test",
        ref=ref,
        symptom=Symptom.NO_READY_ENDPOINTS,
    )


def broken_selector(namespace: str) -> FakeCluster:
    cluster = FakeCluster()
    cluster.add(namespace, service("web", {"app": "typo"}), deployment("web", {"app": namespace}))
    return cluster


def fix(namespace: str, value: str) -> PatchField:
    return PatchField(ref=incident(namespace).ref, path=("spec", "selector"), value={"app": value})


def test_first_time_explores_then_promotes_then_reuses_without_llm(selector_workflow):
    store = MemoryStore()
    first = build(broken_selector("a"), store, fix("a", "a")).handle(incident("a"))
    assert (first.recovered, first.route, first.usage.llm_calls) == (True, "explore", 1)

    class Crystallizer:
        def draft(self, run_id, incident, run):
            return selector_workflow.model_copy(update={"status": WorkflowStatus.DRAFT}), Usage()

    class Lab:
        def run(self, workflow, cases):
            return [
                CaseResult(kind=CaseKind.ORIGIN, scenario="a", executed=True, recovered=True),
                CaseResult(kind=CaseKind.VARIANT, scenario="a2", executed=True, recovered=True),
                CaseResult(
                    kind=CaseKind.COUNTEREXAMPLE, scenario="r", executed=False, recovered=False
                ),
            ]

    promoted, _ = Promoter(Crystallizer(), Lab(), store).promote(
        uid("promote"), incident("a"), first.explore
    )
    assert promoted.status is WorkflowStatus.VERIFIED

    second = build(broken_selector("b"), store).handle(incident("b"))
    assert (second.recovered, second.route) == (True, "reuse")
    assert second.usage.llm_calls == 0


def test_same_symptom_with_different_cause_is_not_reused(selector_workflow):
    cluster = FakeCluster()
    cluster.add("b", service("web", {"app": "b"}), deployment("web", {"app": "b"}, ready=0))
    outcome = build(cluster, MemoryStore(selector_workflow)).handle(incident("b"))
    assert outcome.route == "explore"
    assert outcome.workflow_id is None
    assert cluster.writes == 0


def test_failed_attempt_is_rolled_back_before_next_proposal():
    cluster = broken_selector("a")
    outcome = build(cluster, MemoryStore(), fix("a", "wrong"), fix("a", "a")).handle(incident("a"))
    assert outcome.recovered
    assert [a.status for a in outcome.attempts] == [
        AttemptStatus.ROLLED_BACK,
        AttemptStatus.APPLIED,
    ]
    assert outcome.usage.llm_calls == 2


def test_reuse_failure_rolls_back_then_explores(selector_workflow):
    """실행했는데 회복되지 않으면 원복하고 Explorer로 넘긴다."""
    cluster = broken_selector("a")
    strict = selector_workflow.model_copy(
        update={
            "postconditions": [
                selector_workflow.postconditions[0].model_copy(update={"expected": 5})
            ]
        }
    )
    outcome = build(cluster, MemoryStore(strict), fix("a", "a")).handle(incident("a"))
    assert outcome.route == "reuse_then_explore"
    assert outcome.recovered
    assert outcome.reuse.recovery is Recovery.NOT_RECOVERED
    assert outcome.explore.recovery is Recovery.RECOVERED
    assert [(a.run_id, a.status) for a in outcome.attempts] == [
        (run_id(incident("a"), RunKind.REUSE), AttemptStatus.ROLLED_BACK),
        (run_id(incident("a"), RunKind.EXPLORE), AttemptStatus.APPLIED),
    ]
    assert outcome.workflow_version == strict.version


def explores_after_failed_reuse(workflow, *statuses: AttemptStatus) -> bool:
    attempts = [
        Attempt(
            key=f"k{seq}",
            run_id=uid("r"),
            seq=seq,
            request=fix("a", "a"),
            gates=[],
            status=status,
        )
        for seq, status in enumerate(statuses)
    ]
    explored = []

    class StubRouter:
        def route(self, incident):
            return RouteDecision(workflow=workflow, reason="")

    class StubExecutor:
        def run(self, run_id, incident, workflow):
            return RunResult(recovery=Recovery.NOT_RECOVERED, attempts=attempts)

    class StubExplorer:
        def run(self, run_id, incident):
            explored.append(run_id)
            return RunResult()

    Engine(StubRouter(), StubExecutor(), StubExplorer()).handle(incident("a"))
    return bool(explored)


@pytest.mark.parametrize("status", AttemptStatus)
def test_explores_after_failed_reuse_only_when_rolled_back(selector_workflow, status):
    explores = explores_after_failed_reuse(selector_workflow, status)
    assert explores == (status is AttemptStatus.ROLLED_BACK)


@pytest.mark.parametrize(
    ("statuses", "explores"),
    [([], True), ([AttemptStatus.ROLLED_BACK, AttemptStatus.APPLIED], False)],
    ids=["no_attempts", "one_left_applied"],
)
def test_explores_after_failed_reuse_only_when_nothing_is_left(
    selector_workflow, statuses, explores
):
    assert explores_after_failed_reuse(selector_workflow, *statuses) is explores


def test_run_id_is_stable_per_incident_and_kind():
    explore = run_id(incident("a"), RunKind.EXPLORE)
    assert explore == run_id(incident("a"), RunKind.EXPLORE)
    assert explore != run_id(incident("a"), RunKind.REUSE)
    assert explore != run_id(incident("b"), RunKind.EXPLORE)


def test_restart_after_write_does_not_write_again():
    cluster, ledger = broken_selector("a"), MemoryLedger()
    cluster.crash_after_write = True
    with pytest.raises(RuntimeError):
        build(cluster, MemoryStore(), fix("a", "a"), ledger=ledger).handle(incident("a"))
    cluster.crash_after_write = False
    outcome = build(cluster, MemoryStore(), fix("a", "a"), ledger=ledger).handle(incident("a"))
    assert cluster.writes == 1
    assert [a.status for a in outcome.attempts] == [AttemptStatus.APPLYING]
    assert outcome.explore.recovery is None


@pytest.mark.parametrize(
    "failed_first", [False, True], ids=["first_attempt", "after_failed_attempt"]
)
def test_blocked_change_is_handed_to_human_not_retried(failed_first):
    cluster = broken_selector("a")
    scale_down = PatchField(
        ref=Ref(kind="Deployment", namespace="a", name="web"), path=("spec", "replicas"), value=0
    )
    failed = [fix("a", "wrong")] if failed_first else []
    proposals = [*failed, scale_down, fix("a", "a")]
    outcome = build(cluster, MemoryStore(), *proposals).handle(incident("a"))
    assert not outcome.recovered
    # 앞선 조치의 NOT_RECOVERED가 막힌 조치의 결과로 남지 않는다
    assert outcome.explore.recovery is None
    assert [a.status for a in outcome.attempts] == [
        *[AttemptStatus.ROLLED_BACK for _ in failed],
        AttemptStatus.PROPOSED,
    ]
    assert cluster.writes == 2 * len(failed)  # 적용과 원복


def test_learner_is_not_silently_ignored():
    with pytest.raises(NotImplementedError):
        Engine(None, None, None, learner=object())
