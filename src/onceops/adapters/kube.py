"""Kubernetes API 구현. 읽기와 쓰기는 서로 다른 ServiceAccount로 실행한다."""

from onceops.domain.models import ActionRequest, AttemptRecord, Kind, Manifest, Ref


class KubeReader:
    """T-01. explorer ServiceAccount로 실행."""

    def get(self, ref: Ref) -> Manifest | None:
        raise NotImplementedError("T-01")

    def list_resources(self, kind: Kind, namespace: str) -> list[Manifest]:
        raise NotImplementedError("T-01")

    def list_pods(self, namespace: str, selector: dict[str, str]) -> list[Manifest]:
        raise NotImplementedError("T-01")

    def count_ready_endpoints(self, ref: Ref) -> int:
        raise NotImplementedError("T-01")


class KubeWriter:
    """T-02. gateway ServiceAccount로만 실행."""

    def dry_run(self, request: ActionRequest) -> Manifest:
        raise NotImplementedError("T-02")

    def apply(self, request: ActionRequest, before: Manifest | None) -> Manifest:
        raise NotImplementedError("T-02")

    def undo(self, record: AttemptRecord) -> None:
        raise NotImplementedError("T-02")
