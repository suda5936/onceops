"""검사 실행. 확인할 수 없는 것은 실패가 아니라 UNKNOWN이다."""

from pydantic import JsonValue

from onceops.domain.models import Check, CheckResult, Path, Probe, Ref
from onceops.ports import ClusterReader, ClusterUnavailableError


class _Missing:
    pass


MISSING = _Missing()


def read_path(obj: JsonValue, path: Path) -> JsonValue | _Missing:
    current = obj
    for part in path:
        if isinstance(current, dict) and isinstance(part, str) and part in current:
            current = current[part]
        elif isinstance(current, list) and isinstance(part, int) and 0 <= part < len(current):
            current = current[part]
        else:
            return MISSING
    return current


def evaluate(check: Check, reader: ClusterReader, bindings: dict[str, str]) -> CheckResult:
    try:
        actual = _observe(check, reader, bindings)
    except (ClusterUnavailableError, KeyError):
        return CheckResult.UNKNOWN
    if isinstance(actual, _Missing):
        return CheckResult.UNKNOWN
    return _compare(actual, check)


def _observe(check: Check, reader: ClusterReader, bindings: dict[str, str]) -> JsonValue | _Missing:
    ref = Ref(
        kind=check.kind,
        namespace=bindings["namespace"],
        name=check.name.format_map(bindings),
    )
    obj = reader.get(ref)
    if check.probe is Probe.EXISTS:
        return obj is not None
    if obj is None:
        return MISSING
    if check.probe is Probe.FIELD:
        return read_path(obj, check.path or ())
    if check.probe is Probe.READY_ENDPOINTS:
        return reader.count_ready_endpoints(ref)
    if check.probe is Probe.READY_REPLICAS:
        return MISSING  # T-12에서 구현한다. 그때까지는 확인할 수 없는 것으로 본다
    selector = read_path(obj, ("spec", "selector"))
    if not isinstance(selector, dict) or not selector:
        return MISSING
    return len(reader.list_pods(ref.namespace, {k: str(v) for k, v in selector.items()}))


def _compare(actual: JsonValue, check: Check) -> CheckResult:
    expected = check.expected
    if check.op == "eq":
        ok = actual == expected
    elif check.op == "ne":
        ok = actual != expected
    elif check.op == "contains":
        if not isinstance(actual, str | list | dict):
            return CheckResult.UNKNOWN
        ok = str(expected) in actual if isinstance(actual, str | dict) else expected in actual
    else:
        if not isinstance(actual, int | float) or not isinstance(expected, int | float):
            return CheckResult.UNKNOWN
        ok = actual > expected if check.op == "gt" else actual < expected
    return CheckResult.PASS if ok else CheckResult.FAIL
