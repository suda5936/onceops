import pytest

from fakes import FakeCluster, MemoryStore, deployment, pod, service, uid
from onceops.checks import evaluate
from onceops.domain.models import (
    Check,
    CheckResult,
    Incident,
    Probe,
    Ref,
    Symptom,
    WorkflowStatus,
)
from onceops.ports import ClusterUnavailableError
from onceops.router import Router
from onceops.verifier import RECOVERY

INCIDENT = Incident(
    id=uid("i"),
    cluster="test",
    ref=Ref(kind="Service", namespace="a", name="web"),
    symptom=Symptom.NO_READY_ENDPOINTS,
)


def cluster() -> FakeCluster:
    c = FakeCluster()
    c.add("a", service("web", {"app": "typo"}), deployment("web", {"app": "a"}))
    return c


def test_reuses_when_exactly_one_matches(selector_workflow):
    assert Router(MemoryStore(selector_workflow), cluster()).route(INCIDENT).workflow


def test_abstains_when_two_match(selector_workflow):
    twin = selector_workflow.model_copy(update={"id": "twin"})
    assert Router(MemoryStore(selector_workflow, twin), cluster()).route(INCIDENT).workflow is None


def test_abstains_when_cluster_cannot_be_read(selector_workflow):
    c = cluster()
    c.available = False
    decision = Router(MemoryStore(selector_workflow), c).route(INCIDENT)
    assert decision.workflow is None
    assert "확인할 수 없는" in decision.reason


def test_abstains_when_another_candidate_is_uncertain(selector_workflow):
    unknown_check = selector_workflow.discriminators[0].model_copy(update={"name": "missing"})
    unsure = selector_workflow.model_copy(
        update={"id": "unsure", "discriminators": [unknown_check]}
    )
    store = MemoryStore(selector_workflow, unsure)
    assert Router(store, cluster()).route(INCIDENT).workflow is None


def test_ignores_unverified(selector_workflow):
    draft = selector_workflow.model_copy(update={"status": WorkflowStatus.DRAFT})
    assert Router(MemoryStore(draft), cluster()).route(INCIDENT).workflow is None


def test_disables_only_the_verified_version_once(selector_workflow):
    second = selector_workflow.model_copy(update={"version": 2})
    draft = selector_workflow.model_copy(update={"version": 3, "status": WorkflowStatus.DRAFT})
    store = MemoryStore(selector_workflow, second, draft)
    assert store.disable(second.id, 1, "재사용 실패")
    assert store.verified(INCIDENT.symptom) == [second]
    assert not store.disable(second.id, 1, "재사용 실패")
    assert not store.disable(second.id, 3, "재사용 실패")


def selector_matches(workflow, c: FakeCluster) -> CheckResult:
    return evaluate(workflow.discriminators[0], c, INCIDENT.bindings)


@pytest.mark.parametrize(
    "gone",
    [
        pod("old", "a", {"app": "typo"}, deletionTimestamp="2026-01-01T00:00:00Z"),
        pod("old", "a", {"app": "typo"}, phase="Succeeded"),
        pod("old", "a", {"app": "typo"}, phase="Failed"),
    ],
    ids=["deleting", "succeeded", "failed"],
)
def test_selector_matches_ignores_gone_pods(selector_workflow, gone):
    c = cluster()
    c.pods.append(gone)
    assert selector_matches(selector_workflow, c) is CheckResult.PASS


def test_selector_matches_counts_live_pod(selector_workflow):
    c = cluster()
    c.pods.append(pod("live", "a", {"app": "typo"}))
    assert selector_matches(selector_workflow, c) is CheckResult.FAIL


def test_selector_matches_is_unknown_when_pods_cannot_be_listed(selector_workflow, monkeypatch):
    def unreadable(namespace, selector):
        raise ClusterUnavailableError

    # available=False는 앞선 get에서 먼저 걸리므로 파드 조회만 실패시킨다.
    c = cluster()
    monkeypatch.setattr(c, "list_pods", unreadable)
    assert selector_matches(selector_workflow, c) is CheckResult.UNKNOWN


@pytest.mark.parametrize("kind", ["Deployment", "Service"])
def test_ready_replicas_is_unknown_until_implemented(kind):
    check = Check(probe=Probe.READY_REPLICAS, kind=kind, op="gt", expected=0)
    assert evaluate(check, cluster(), INCIDENT.bindings) is CheckResult.UNKNOWN


def test_every_symptom_has_a_recovery_check():
    assert set(RECOVERY) == set(Symptom)
