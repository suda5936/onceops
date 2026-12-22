"""SPEC 11장의 시연 시나리오를 가짜 클러스터에서 끝까지 실행한다."""

from fakes import (
    FakeCluster,
    MemoryLedger,
    MemoryStore,
    ScriptedInvestigator,
    deployment,
    service,
)
from onceops.domain.models import (
    AttemptStatus,
    CaseKind,
    CaseResult,
    Incident,
    PatchField,
    Ref,
    RunResult,
    Symptom,
    Usage,
    WorkflowStatus,
)
from onceops.engine import Engine
from onceops.gateway.service import Gateway
from onceops.graphs.executor import WorkflowExecutor
from onceops.graphs.explorer import Explorer
from onceops.promotion import Promoter
from onceops.router import Router
from onceops.verifier import Verifier


def build(cluster, store, *proposals) -> Engine:
    gateway = Gateway(cluster, cluster, MemoryLedger())
    verifier = Verifier(cluster, timeout_s=0)
    return Engine(
        Router(store, cluster),
        WorkflowExecutor(cluster, gateway, verifier),
        Explorer(ScriptedInvestigator(*proposals), gateway, verifier),
    )


def incident(namespace: str) -> Incident:
    ref = Ref(kind="Service", namespace=namespace, name="web")
    return Incident(id=f"inc-{namespace}", ref=ref, symptom=Symptom.NO_READY_ENDPOINTS)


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
        def draft(self, incident, run):
            return selector_workflow.model_copy(update={"status": WorkflowStatus.DRAFT}), Usage()

    class Lab:
        def run(self, workflow):
            return [
                CaseResult(kind=CaseKind.ORIGIN, scenario="a", executed=True, recovered=True),
                CaseResult(kind=CaseKind.VARIANT, scenario="a2", executed=True, recovered=True),
                CaseResult(
                    kind=CaseKind.COUNTEREXAMPLE, scenario="r", executed=False, recovered=False
                ),
            ]

    run = RunResult(recovered=first.recovered, attempts=first.attempts, usage=first.usage)
    promoted, _ = Promoter(Crystallizer(), Lab(), store).promote(incident("a"), run)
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
    assert outcome.attempts[0].status is AttemptStatus.ROLLED_BACK
    assert outcome.recovered


def test_blocked_change_is_handed_to_human_not_retried():
    cluster = broken_selector("a")
    scale_down = PatchField(
        ref=Ref(kind="Deployment", namespace="a", name="web"), path=("spec", "replicas"), value=0
    )
    outcome = build(cluster, MemoryStore(), scale_down, fix("a", "a")).handle(incident("a"))
    assert not outcome.recovered
    assert [a.status for a in outcome.attempts] == [AttemptStatus.PROPOSED]
    assert cluster.writes == 0
