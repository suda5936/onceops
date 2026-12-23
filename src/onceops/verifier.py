"""회복 판정. API 호출 성공이 아니라 서비스 상태로 판단한다."""

import time
from collections.abc import Callable

from onceops.checks import evaluate
from onceops.domain.models import Check, CheckResult, Incident, Probe, Recovery, Symptom
from onceops.ports import ClusterReader

_READY_REPLICAS = Check(
    probe=Probe.FIELD, kind="Deployment", path=("status", "readyReplicas"), op="gt", expected=0
)

# 처음 보는 장애(Explorer)에 쓰는 기본 회복 조건.
RECOVERY: dict[Symptom, list[Check]] = {
    Symptom.NO_READY_ENDPOINTS: [
        Check(probe=Probe.READY_ENDPOINTS, kind="Service", op="gt", expected=0)
    ],
    # 새 버전만 실패하고 이전 replica가 살아 있는 경우는 T-04에서 다룬다.
    Symptom.RESTART_LOOP: [_READY_REPLICAS],
    Symptom.NOT_STARTING: [_READY_REPLICAS],
}


class Verifier:
    def __init__(
        self,
        reader: ClusterReader,
        *,
        timeout_s: float = 60,
        interval_s: float = 2,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._reader = reader
        self._timeout_s = timeout_s
        self._interval_s = interval_s
        self._clock = clock
        self._sleep = sleep

    def check(self, incident: Incident, checks: list[Check] | None = None) -> Recovery:
        """조회하지 못한 경우도 아직 NOT_RECOVERED다. UNKNOWN은 T-12에서 구분한다."""
        # TODO(T-04): 잠깐 회복했다가 다시 실패하는 경우를 막는 안정화 시간
        checks = checks if checks is not None else RECOVERY[incident.symptom]
        deadline = self._clock() + self._timeout_s
        while True:
            results = [evaluate(c, self._reader, incident.bindings) for c in checks]
            if results and all(r is CheckResult.PASS for r in results):
                return Recovery.RECOVERED
            if self._clock() >= deadline:
                return Recovery.NOT_RECOVERED
            self._sleep(self._interval_s)
