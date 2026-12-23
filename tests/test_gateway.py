import pytest

from fakes import FakeCluster, MemoryLedger, deployment, service, uid
from onceops.domain.models import (
    Attempt,
    AttemptStatus,
    CreateResource,
    GateName,
    PatchField,
    Ref,
)
from onceops.gateway.service import Gateway, IdempotencyMismatchError

CONTAINER = ("spec", "template", "spec", "containers", 0)
RUN = uid("r")
PASSWORD = "literal-db-password"
HEALTHZ = {"httpGet": {"path": "/healthz", "port": 8080}}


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
    attempt = gateway(cluster).submit(RUN, 0, request_)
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
    attempt = gateway(cluster, known_images={"app:0"}).submit(RUN, 0, request_)
    assert attempt.status is AttemptStatus.APPLIED, attempt.gates


def test_gitops_managed_resource_is_only_proposed():
    cluster = FakeCluster()
    cluster.add("a", service("web", {"app": "x"}, labels={"argocd.argoproj.io/instance": "s"}))
    assert gateway(cluster).submit(RUN, 0, svc()).status is AttemptStatus.PROPOSED


def test_configmap_can_only_be_restored_from_observed_content(cluster):
    ref = Ref(kind="ConfigMap", namespace="a", name="conf")
    known = {"kind": "ConfigMap", "metadata": {"name": "conf"}, "data": {"k": "v"}}
    invented = known | {"data": {"k": "guess"}}
    gw = gateway(cluster, known_configs=[known])
    status = [
        gw.submit(RUN, i, CreateResource(ref=ref, manifest=m)).status
        for i, m in enumerate([invented, known])
    ]
    assert status == [AttemptStatus.PROPOSED, AttemptStatus.APPLIED]


def test_same_step_is_executed_once(cluster):
    gw = gateway(cluster)
    assert gw.submit(RUN, 0, svc()) == gw.submit(RUN, 0, svc())
    assert cluster.writes == 1
    with pytest.raises(IdempotencyMismatchError):
        gw.submit(RUN, 0, svc(value={"app": "other"}))


def test_crash_after_write_is_not_executed_again(cluster):
    gw = gateway(cluster)
    cluster.crash_after_write = True
    with pytest.raises(RuntimeError):
        gw.submit(RUN, 0, svc())
    cluster.crash_after_write = False
    assert gw.submit(RUN, 0, svc()).status is AttemptStatus.APPLYING
    assert cluster.writes == 1


def test_rollback_does_not_overwrite_someone_elses_change(cluster):
    gw = gateway(cluster)
    attempt = gw.submit(RUN, 0, svc())
    cluster.objects[attempt.request.ref]["spec"]["selector"] = {"app": "human"}
    assert gw.rollback(attempt.key).status is AttemptStatus.ROLLBACK_CONFLICT
    assert cluster.objects[attempt.request.ref]["spec"]["selector"] == {"app": "human"}


def test_rollback_of_unknown_key_writes_nothing(cluster):
    with pytest.raises(KeyError):
        gateway(cluster).rollback("unknown")
    assert cluster.writes == 0


def test_same_attempt_is_rolled_back_once(cluster):
    gw = gateway(cluster)
    key = gw.submit(RUN, 0, svc()).key
    first = gw.rollback(key)
    assert first.status is AttemptStatus.ROLLED_BACK
    assert gw.rollback(key) == first
    assert cluster.writes == 2  # 적용 한 번, 원복 한 번


def test_late_rollback_keeps_the_result_of_the_finished_one(cluster, monkeypatch):
    ledger = MemoryLedger()
    late, other = (Gateway(cluster, cluster, ledger) for _ in range(2))
    key = late.submit(RUN, 0, svc()).key
    undo = cluster.undo

    # 늦은 원복이 applied를 읽은 뒤, 쓰기 전에 다른 원복이 끝난다
    def undo_after_the_other(record):
        monkeypatch.setattr(cluster, "undo", undo)
        other.rollback(key)
        undo(record)

    monkeypatch.setattr(cluster, "undo", undo_after_the_other)
    assert late.rollback(key).status is AttemptStatus.ROLLED_BACK
    assert ledger.get(key).status is AttemptStatus.ROLLED_BACK
    assert cluster.writes == 2  # 늦은 원복은 쓰지 않는다


@pytest.fixture
def cluster_with_password(cluster) -> FakeCluster:
    spec = cluster.objects[probe_change().ref]["spec"]["template"]["spec"]
    spec["containers"][0]["env"] = [{"name": "DB_PASSWORD", "value": PASSWORD}]
    return cluster


def probe_change() -> PatchField:
    return dep((*CONTAINER, "readinessProbe"), HEALTHZ)


def assert_hides_password(result, status: AttemptStatus) -> None:
    assert result.status is status
    assert PASSWORD not in result.model_dump_json()
    # 하위 타입인 AttemptRecord도 Attempt로 통과하므로 isinstance를 쓰지 않는다
    assert type(result) is Attempt


def test_submit_does_not_return_the_password(cluster_with_password):
    gw = gateway(cluster_with_password)
    assert_hides_password(gw.submit(RUN, 0, probe_change()), AttemptStatus.APPLIED)
    assert_hides_password(gw.submit(RUN, 0, probe_change()), AttemptStatus.APPLIED)
    blocked = gw.submit(RUN, 1, dep(("spec", "replicas"), 0))
    assert_hides_password(blocked, AttemptStatus.PROPOSED)


def test_rollback_does_not_return_the_password(cluster_with_password):
    gw = gateway(cluster_with_password)
    key = gw.submit(RUN, 0, probe_change()).key
    assert_hides_password(gw.rollback(key), AttemptStatus.ROLLED_BACK)
    assert_hides_password(gw.rollback(key), AttemptStatus.ROLLED_BACK)

    applied = gw.submit(RUN, 1, probe_change())
    web = cluster_with_password.objects[applied.request.ref]
    web["spec"]["replicas"] = 2  # 그사이 다른 주체가 바꿈
    assert_hides_password(gw.rollback(applied.key), AttemptStatus.ROLLBACK_CONFLICT)


def test_ledger_keeps_the_full_state_for_rollback(cluster_with_password):
    ledger = MemoryLedger()
    gw = Gateway(cluster_with_password, cluster_with_password, ledger)
    ref = probe_change().ref
    original = cluster_with_password.get(ref)
    key = gw.submit(RUN, 0, probe_change()).key
    assert PASSWORD in str(original)
    assert ledger.get(key).before == original

    gw.rollback(key)
    assert cluster_with_password.get(ref)["spec"] == original["spec"]
