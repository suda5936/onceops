"""클러스터와 LLM 없이 전체 흐름을 돌리기 위한 가짜 구현."""

from copy import deepcopy

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    Incident,
    Manifest,
    PatchField,
    Ref,
    Symptom,
    Usage,
    Workflow,
    WorkflowStatus,
)
from onceops.ports import ClusterUnavailableError, ConflictError, DryRunRejectedError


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


class FakeCluster:
    """ClusterReader와 ClusterWriter를 모두 구현한다."""

    def __init__(self) -> None:
        self.objects: dict[Ref, Manifest] = {}
        self.writes = 0
        self.available = True
        self.crash_after_write = False

    def add(self, namespace: str, *manifests: Manifest) -> None:
        for m in manifests:
            ref = Ref(kind=m["kind"], namespace=namespace, name=m["metadata"]["name"])
            self.objects[ref] = deepcopy(m)

    def get(self, ref: Ref) -> Manifest | None:
        if not self.available:
            raise ClusterUnavailableError
        return deepcopy(self.objects.get(ref))

    def _deployments(self, namespace: str, selector: dict[str, str]) -> list[Manifest]:
        return [
            m
            for ref, m in self.objects.items()
            if ref.kind == "Deployment"
            and ref.namespace == namespace
            and selector.items() <= m["spec"]["template"]["metadata"]["labels"].items()
        ]

    def count_pods(self, namespace: str, selector: dict[str, str]) -> int:
        return sum(d["spec"]["replicas"] for d in self._deployments(namespace, selector))

    def count_ready_endpoints(self, ref: Ref) -> int:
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

    def undo(self, attempt: Attempt) -> None:
        ref = attempt.request.ref
        if self.objects[ref]["spec"] != attempt.after["spec"]:
            raise ConflictError
        self._bump(ref, deepcopy(attempt.before))

    def _bump(self, ref: Ref, obj: Manifest) -> None:
        self.writes += 1
        obj["metadata"]["resourceVersion"] = str(100 + self.writes)
        self.objects[ref] = obj


class MemoryLedger:
    def __init__(self) -> None:
        self.rows: dict[str, Attempt] = {}

    def get(self, key: str) -> Attempt | None:
        return self.rows.get(key)

    def reserve(self, attempt: Attempt) -> bool:
        return self.rows.setdefault(attempt.key, attempt) is attempt

    def update(self, attempt: Attempt) -> None:
        self.rows[attempt.key] = attempt


class MemoryStore:
    def __init__(self, *workflows: Workflow) -> None:
        self.items = list(workflows)

    def verified(self, symptom: Symptom) -> list[Workflow]:
        return [
            w for w in self.items if w.symptom == symptom and w.status is WorkflowStatus.VERIFIED
        ]

    def save(self, workflow: Workflow) -> None:
        self.items.append(workflow)


class ScriptedInvestigator:
    """정해진 조치를 순서대로 제안하고, 호출마다 토큰을 쓴 것으로 기록한다."""

    def __init__(self, *requests: ActionRequest | None) -> None:
        self._requests = list(requests)

    def propose(self, incident: Incident, attempts: list[Attempt]):
        request = self._requests.pop(0) if self._requests else None
        return request, Usage(input_tokens=1000, output_tokens=100, llm_calls=1)
