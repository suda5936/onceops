"""클러스터와 LLM 없이 전체 흐름을 돌리기 위한 가짜 구현."""

from copy import deepcopy
from uuid import NAMESPACE_DNS, UUID, uuid5

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    AttemptRecord,
    AttemptStatus,
    Incident,
    Kind,
    Manifest,
    PatchField,
    Ref,
    Symptom,
    Usage,
    Workflow,
    WorkflowStatus,
)
from onceops.ports import ClusterUnavailableError, ConflictError, DryRunRejectedError


def uid(name: str) -> UUID:
    """읽을 수 있는 이름으로 항상 같은 UUID를 만든다."""
    return uuid5(NAMESPACE_DNS, name)


def service(name: str, selector: dict, **metadata) -> Manifest:
    return {
        "kind": "Service",
        "metadata": {"name": name, "resourceVersion": "1", **metadata},
        "spec": {"selector": selector, "ports": [{"port": 80, "targetPort": 8080}]},
    }


def deployment(name: str, labels: dict, *, ready: int = 1) -> Manifest:
    return {
        "kind": "Deployment",
        "metadata": {"name": name, "resourceVersion": "1"},
        "spec": {
            "replicas": 1,
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "containers": [
                        {
                            "name": "app",
                            "image": "app:1",
                            "readinessProbe": {"httpGet": {"path": "/", "port": 8080}},
                        }
                    ]
                },
            },
        },
        "status": {"readyReplicas": ready} if ready else {},
    }


def pod(name: str, namespace: str, labels: dict, *, phase: str = "Running", **metadata) -> Manifest:
    return {
        "kind": "Pod",
        "metadata": {"name": name, "namespace": namespace, "labels": dict(labels), **metadata},
        "status": {"phase": phase},
    }


class FakeCluster:
    """ClusterReader와 ClusterWriter를 모두 구현한다."""

    def __init__(self) -> None:
        self.objects: dict[Ref, Manifest] = {}
        # Deployment에서 만들어지는 파드 말고, 테스트가 원하는 상태로 직접 넣는 파드
        self.pods: list[Manifest] = []
        self.writes = 0
        self.available = True
        self.crash_after_write = False

    def add(self, namespace: str, *manifests: Manifest) -> None:
        for m in manifests:
            ref = Ref(kind=m["kind"], namespace=namespace, name=m["metadata"]["name"])
            self.objects[ref] = deepcopy(m)

    def _require_available(self) -> None:
        if not self.available:
            raise ClusterUnavailableError

    def get(self, ref: Ref) -> Manifest | None:
        self._require_available()
        return deepcopy(self.objects.get(ref))

    def _deployments(self, namespace: str, selector: dict[str, str]) -> list[Manifest]:
        return [
            m
            for ref, m in self.objects.items()
            if ref.kind == "Deployment"
            and ref.namespace == namespace
            and selector.items() <= m["spec"]["template"]["metadata"]["labels"].items()
        ]

    def list_resources(self, kind: Kind, namespace: str) -> list[Manifest]:
        self._require_available()
        return [
            deepcopy(m)
            for ref, m in self.objects.items()
            if ref.kind == kind and ref.namespace == namespace
        ]

    def list_pods(self, namespace: str, selector: dict[str, str]) -> list[Manifest]:
        self._require_available()
        replicas = [
            pod(
                f"{d['metadata']['name']}-{i}",
                namespace,
                d["spec"]["template"]["metadata"]["labels"],
            )
            for d in self._deployments(namespace, selector)
            for i in range(d["spec"]["replicas"])
        ]
        added = [
            deepcopy(p)
            for p in self.pods
            if p["metadata"]["namespace"] == namespace
            and selector.items() <= p["metadata"]["labels"].items()
            and p["status"]["phase"] not in ("Succeeded", "Failed")
            and not p["metadata"].get("deletionTimestamp")
        ]
        return replicas + added

    def count_ready_endpoints(self, ref: Ref) -> int:
        self._require_available()
        selector = self.objects[ref]["spec"]["selector"]
        return sum(
            d["status"].get("readyReplicas", 0) for d in self._deployments(ref.namespace, selector)
        )

    def dry_run(self, request: ActionRequest) -> Manifest:
        if not isinstance(request, PatchField):
            return deepcopy(request.manifest)
        if request.ref not in self.objects:
            raise DryRunRejectedError("not found")
        obj = deepcopy(self.objects[request.ref])
        target = obj
        for part in request.path[:-1]:
            target = target[part]
        target[request.path[-1]] = request.value
        return obj

    def apply(self, request: ActionRequest, before: Manifest | None) -> Manifest:
        current = self.objects.get(request.ref)
        if current is not None and before is not None:
            if current["spec"] != before["spec"]:
                raise ConflictError
        obj = self.dry_run(request)
        self._bump(request.ref, obj)
        if self.crash_after_write:
            raise RuntimeError("프로세스 중단")
        return deepcopy(self.objects[request.ref])

    def undo(self, record: AttemptRecord) -> None:
        ref = record.request.ref
        if self.objects[ref]["spec"] != record.after["spec"]:
            raise ConflictError
        self._bump(ref, deepcopy(record.before))

    def _bump(self, ref: Ref, obj: Manifest) -> None:
        self.writes += 1
        obj["metadata"]["resourceVersion"] = str(100 + self.writes)
        self.objects[ref] = obj


class MemoryLedger:
    def __init__(self) -> None:
        self.rows: dict[str, AttemptRecord] = {}

    def get(self, key: str) -> AttemptRecord | None:
        return self.rows.get(key)

    def reserve(self, record: AttemptRecord) -> bool:
        return self.rows.setdefault(record.key, record) is record

    def transition(self, record: AttemptRecord, expected: AttemptStatus) -> bool:
        current = self.rows.get(record.key)
        if current is None or current.status is not expected:
            return False
        self.rows[record.key] = record
        return True


class MemoryStore:
    def __init__(self, *workflows: Workflow) -> None:
        self.items = list(workflows)

    def verified(self, symptom: Symptom) -> list[Workflow]:
        return [
            w for w in self.items if w.symptom == symptom and w.status is WorkflowStatus.VERIFIED
        ]

    def save(self, workflow: Workflow) -> None:
        self.items.append(workflow)

    def disable(
        self, workflow_id: str, version: int, reason: str, incident_id: UUID | None = None
    ) -> bool:
        for i, w in enumerate(self.items):
            if (w.id, w.version, w.status) == (workflow_id, version, WorkflowStatus.VERIFIED):
                self.items[i] = w.model_copy(update={"status": WorkflowStatus.DISABLED})
                return True
        return False


class ScriptedInvestigator:
    """정해진 조치를 순서대로 제안하고, 호출마다 토큰을 쓴 것으로 기록한다."""

    def __init__(self, *requests: ActionRequest | None) -> None:
        self._requests = list(requests)

    def propose(self, run_id: UUID, incident: Incident, attempts: list[Attempt]):
        request = self._requests.pop(0) if self._requests else None
        return request, Usage(input_tokens=1000, output_tokens=100, llm_calls=1)
