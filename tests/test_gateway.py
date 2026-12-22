import pytest

from fakes import FakeCluster, MemoryLedger, deployment, service
from onceops.domain.models import AttemptStatus, CreateResource, GateName, PatchField, Ref
from onceops.gateway.service import Gateway, IdempotencyMismatchError

CONTAINER = ("spec", "template", "spec", "containers", 0)


def dep(path, value) -> PatchField:
    ref = Ref(kind="Deployment", namespace="a", name="web")
    return PatchField(ref=ref, path=path, value=value)


def svc(path=("spec", "selector"), value=None) -> PatchField:
    ref = Ref(kind="Service", namespace="a", name="web")
    return PatchField(ref=ref, path=path, value=value or {"app": "a"})


@pytest.fixture
def cluster() -> FakeCluster:
    c = FakeCluster()
    c.add("a", service("web", {"app": "typo"}), deployment("web", {"app": "a"}))
    return c


def gateway(cluster, **kwargs) -> Gateway:
    return Gateway(cluster, cluster, MemoryLedger(), **kwargs)


@pytest.mark.parametrize(
    ("request_", "gate"),
    [
        (dep((*CONTAINER, "command"), ["sh"]), GateName.TARGET),
        (dep((*CONTAINER, "securityContext"), {"privileged": True}), GateName.TARGET),
        (dep(("spec", "template", "spec", "hostNetwork"), True), GateName.TARGET),
        (svc(("spec", "type"), "LoadBalancer"), GateName.TARGET),
        (dep(("spec", "replicas"), 0), GateName.INTENT),
        (dep((*CONTAINER, "readinessProbe"), None), GateName.INTENT),
        (dep((*CONTAINER, "image"), "app:unknown"), GateName.INTENT),
        (dep(("spec", "template", "spec", "containers"), []), GateName.TARGET),
    ],
)
def test_blocked_changes_are_proposed_not_applied(cluster, request_, gate):
    attempt = gateway(cluster).submit("r", 0, request_)
    assert attempt.status is AttemptStatus.PROPOSED
    assert gate in [g.gate for g in attempt.gates if not g.passed]
    assert cluster.writes == 0


@pytest.mark.parametrize(
    "request_",
    [
        svc(),
        dep((*CONTAINER, "readinessProbe"), {"httpGet": {"path": "/healthz", "port": 8080}}),
        dep((*CONTAINER, "image"), "app:0"),
    ],
)
def test_allowed_changes_are_applied(cluster, request_):
    attempt = gateway(cluster, known_images={"app:0"}).submit("r", 0, request_)
    assert attempt.status is AttemptStatus.APPLIED, attempt.gates


def test_gitops_managed_resource_is_only_proposed():
    cluster = FakeCluster()
    cluster.add("a", service("web", {"app": "x"}, labels={"argocd.argoproj.io/instance": "s"}))
    assert gateway(cluster).submit("r", 0, svc()).status is AttemptStatus.PROPOSED


def test_configmap_can_only_be_restored_from_observed_content(cluster):
    ref = Ref(kind="ConfigMap", namespace="a", name="conf")
    known = {"kind": "ConfigMap", "metadata": {"name": "conf"}, "data": {"k": "v"}}
    invented = known | {"data": {"k": "guess"}}
    gw = gateway(cluster, known_configs=[known])
    status = [
        gw.submit("r", i, CreateResource(ref=ref, manifest=m)).status
        for i, m in enumerate([invented, known])
    ]
    assert status == [AttemptStatus.PROPOSED, AttemptStatus.APPLIED]


def test_same_step_is_executed_once(cluster):
    gw = gateway(cluster)
    assert gw.submit("r", 0, svc()) == gw.submit("r", 0, svc())
    assert cluster.writes == 1
    with pytest.raises(IdempotencyMismatchError):
        gw.submit("r", 0, svc(value={"app": "other"}))


def test_crash_after_write_is_not_executed_again(cluster):
    gw = gateway(cluster)
    cluster.crash_after_write = True
    with pytest.raises(RuntimeError):
        gw.submit("r", 0, svc())
    cluster.crash_after_write = False
    assert gw.submit("r", 0, svc()).status is AttemptStatus.APPLYING
    assert cluster.writes == 1


def test_rollback_does_not_overwrite_someone_elses_change(cluster):
    gw = gateway(cluster)
    attempt = gw.submit("r", 0, svc())
    cluster.objects[attempt.request.ref]["spec"]["selector"] = {"app": "human"}
    assert gw.rollback(attempt).status is AttemptStatus.ROLLBACK_CONFLICT
    assert cluster.objects[attempt.request.ref]["spec"]["selector"] == {"app": "human"}
