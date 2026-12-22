from fakes import FakeCluster, MemoryStore, deployment, service
from onceops.domain.models import Incident, Ref, Symptom, WorkflowStatus
from onceops.router import Router
from onceops.verifier import RECOVERY

INCIDENT = Incident(
    id="i",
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


def test_every_symptom_has_a_recovery_check():
    assert set(RECOVERY) == set(Symptom)
