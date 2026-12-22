"""관문 3개. 장애 유형을 모르는 순수 함수다.

요청이 아니라 dry-run 결과의 실제 차이를 검사한다. 요청 문구만 보면
API 서버의 기본값 채움이나 넓은 patch로 생긴 변경을 놓치기 때문이다.
"""

from pydantic import JsonValue

from onceops.checks import MISSING, read_path
from onceops.domain.models import (
    ActionRequest,
    CreateResource,
    GateName,
    GateResult,
    Manifest,
)

_POD = ("spec", "template", "spec")
_PROBES = ("livenessProbe", "readinessProbe", "startupProbe")

# 이 목록에 없는 필드는 바꿀 수 없다. "*"는 이름 하나와 일치한다.
ALLOWED: dict[str, list[tuple[str, ...]]] = {
    "Service": [("spec", "selector"), ("spec", "ports")],
    "Deployment": [
        ("spec", "replicas"),
        *[(*_POD, "containers", "*", field) for field in ("image", "env", "ports", *_PROBES)],
        *[(*_POD, "initContainers", "*", field) for field in ("image", "env")],
    ],
    "ConfigMap": [],
}
CREATABLE = {"Service", "ConfigMap"}

_SERVER_MANAGED = {
    ("status",),
    ("metadata", "resourceVersion"),
    ("metadata", "generation"),
    ("metadata", "managedFields"),
}
_GITOPS_KEYS = (
    "argocd.argoproj.io/instance",
    "argocd.argoproj.io/tracking-id",
    "kustomize.toolkit.fluxcd.io/name",
    "helm.toolkit.fluxcd.io/name",
)


def evaluate_gates(
    request: ActionRequest,
    before: Manifest | None,
    after: Manifest | None,
    *,
    dry_run_error: str | None,
    known_images: set[str],
    known_configs: list[Manifest],
) -> list[GateResult]:
    if after is None:
        blocked = "dry-run 결과가 없어 확인할 수 없음"
        return [
            _result(GateName.TARGET, [blocked]),
            _result(GateName.INTENT, [blocked]),
            _result(GateName.REVERSIBLE, [dry_run_error or blocked]),
        ]
    return [
        _result(GateName.TARGET, _target(request, before, after)),
        _result(GateName.INTENT, _intent(request, before, after, known_images, known_configs)),
        _result(GateName.REVERSIBLE, _reversible(request, before)),
    ]


def _result(gate: GateName, reasons: list[str]) -> GateResult:
    return GateResult(gate=gate, passed=not reasons, reasons=reasons)


def _target(request: ActionRequest, before: Manifest | None, after: Manifest) -> list[str]:
    kind = request.ref.kind
    if isinstance(request, CreateResource):
        return [] if kind in CREATABLE else [f"{kind} 생성은 허용되지 않음"]
    if before is None:
        return ["수정할 리소스가 없음"]
    return [
        f"허용되지 않은 필드: {'.'.join(path)}"
        for path in changed_paths(before, after)
        if not any(_covers(pattern, path) for pattern in ALLOWED[kind])
    ]


def _intent(
    request: ActionRequest,
    before: Manifest | None,
    after: Manifest,
    known_images: set[str],
    known_configs: list[Manifest],
) -> list[str]:
    reasons: list[str] = []
    if isinstance(request, CreateResource):
        data = after.get("data")
        if request.ref.kind == "ConfigMap" and not any(
            data == c.get("data") for c in known_configs
        ):
            reasons.append("이전에 관측된 적 없는 ConfigMap 내용")
        return reasons
    if before is None:
        return ["비교할 원래 상태가 없음"]

    managed = [key for key in _GITOPS_KEYS if _has_marker(before, key)]
    if managed:
        reasons.append(f"GitOps가 관리하는 리소스: {managed[0]}. Git에서 바꿔야 유지됨")
    if read_path(before, ("spec", "replicas")) != 0 and read_path(after, ("spec", "replicas")) == 0:
        reasons.append("replica를 0으로 줄임")

    for group in ("containers", "initContainers"):
        old, new = _containers(before, group), _containers(after, group)
        for name, container in new.items():
            previous = old.get(name, {})
            for probe in _PROBES:
                if previous.get(probe) and not container.get(probe):
                    reasons.append(f"{name}의 {probe} 제거")
            image = container.get("image")
            if image != previous.get("image") and image not in known_images:
                reasons.append(f"{name}의 이미지가 정상 동작한 기록 없음: {image}")
    return reasons


def _reversible(request: ActionRequest, before: Manifest | None) -> list[str]:
    if isinstance(request, CreateResource):
        return ["이미 존재하는 리소스"] if before is not None else []
    if before is None or read_path(before, ("metadata", "resourceVersion")) is MISSING:
        return ["원래 상태를 저장할 수 없음"]
    return []


def changed_paths(before: JsonValue, after: JsonValue) -> list[tuple[str, ...]]:
    return sorted(_diff(_by_name(before), _by_name(after), ()))


def _diff(a: JsonValue, b: JsonValue, path: tuple[str, ...]) -> set[tuple[str, ...]]:
    if path in _SERVER_MANAGED or a == b:
        return set()
    if isinstance(a, dict) and isinstance(b, dict):
        found: set[tuple[str, ...]] = set()
        for key in a.keys() | b.keys():
            child = (*path, key)
            if key in a and key in b:
                found |= _diff(a[key], b[key], child)
            elif child not in _SERVER_MANAGED:
                found.add(child)
        return found
    return {path}


def _by_name(value: JsonValue) -> JsonValue:
    """컨테이너처럼 이름이 있는 목록은 순서가 아니라 이름으로 비교한다."""
    if isinstance(value, dict):
        return {k: _by_name(v) for k, v in value.items()}
    if isinstance(value, list):
        items = [_by_name(v) for v in value]
        names = [v.get("name") if isinstance(v, dict) else None for v in items]
        if (
            items
            and all(isinstance(n, str) for n in names)
            and len(set(map(str, names))) == len(names)
        ):
            return dict(zip(map(str, names), items, strict=True))
        return items
    return value


def _covers(pattern: tuple[str, ...], path: tuple[str, ...]) -> bool:
    return len(path) >= len(pattern) and all(
        p in ("*", actual) for p, actual in zip(pattern, path, strict=False)
    )


def _has_marker(obj: Manifest, key: str) -> bool:
    for field in ("labels", "annotations"):
        values = read_path(obj, ("metadata", field))
        if isinstance(values, dict) and key in values:
            return True
    return False


def _containers(obj: Manifest, group: str) -> dict[str, dict[str, JsonValue]]:
    items = read_path(obj, (*_POD, group))
    if not isinstance(items, list):
        return {}
    return {str(c["name"]): c for c in items if isinstance(c, dict) and "name" in c}
