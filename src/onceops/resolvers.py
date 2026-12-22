"""조치에 넣을 값을 클러스터에서 구하는 함수. LLM은 이름만 고를 수 있다."""

from collections.abc import Callable

from pydantic import JsonValue

from onceops.checks import MISSING, _Missing, read_path
from onceops.domain.models import Ref
from onceops.ports import ClusterReader

Resolver = Callable[[ClusterReader, dict[str, str]], JsonValue | _Missing]


def workload_pod_labels(reader: ClusterReader, bindings: dict[str, str]) -> JsonValue | _Missing:
    """같은 이름의 Deployment가 만드는 파드 레이블."""
    ref = Ref(kind="Deployment", namespace=bindings["namespace"], name=bindings["name"])
    deployment = reader.get(ref)
    if deployment is None:
        return MISSING
    labels = read_path(deployment, ("spec", "template", "metadata", "labels"))
    return labels if labels else MISSING


RESOLVERS: dict[str, Resolver] = {"workload_pod_labels": workload_pod_labels}
