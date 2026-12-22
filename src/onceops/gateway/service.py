"""클러스터를 바꾸는 유일한 통로.

같은 (run_id, seq)는 한 번만 실행된다. 쓰기 직전에 APPLYING을 기록하므로
도중에 프로세스가 죽어도 다시 실행하지 않고 '결과를 모름'으로 드러난다.
"""

from hashlib import sha256

from onceops.domain.models import ActionRequest, Attempt, AttemptStatus, Manifest
from onceops.gateway.gates import evaluate_gates
from onceops.ports import (
    ActionLedger,
    ClusterReader,
    ClusterWriter,
    ConflictError,
    DryRunRejectedError,
)


class IdempotencyMismatchError(Exception):
    """같은 (run_id, seq)로 다른 조치를 요청했다."""


def idempotency_key(run_id: str, seq: int) -> str:
    return sha256(f"{run_id}:{seq}".encode()).hexdigest()


class Gateway:
    def __init__(
        self,
        reader: ClusterReader,
        writer: ClusterWriter,
        ledger: ActionLedger,
        *,
        known_images: set[str] | None = None,
        known_configs: list[Manifest] | None = None,
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._ledger = ledger
        self._known_images = known_images or set()
        self._known_configs = known_configs or []

    def submit(self, run_id: str, seq: int, request: ActionRequest) -> Attempt:
        key = idempotency_key(run_id, seq)
        if existing := self._existing(key, request):
            return existing

        before = self._reader.get(request.ref)
        after, error = None, None
        try:
            after = self._writer.dry_run(request)
        except DryRunRejectedError as exc:
            error = str(exc)
        gates = evaluate_gates(
            request,
            before,
            after,
            dry_run_error=error,
            known_images=self._known_images,
            known_configs=self._known_configs,
        )
        allowed = all(gate.passed for gate in gates)
        attempt = Attempt(
            key=key,
            run_id=run_id,
            seq=seq,
            request=request,
            gates=gates,
            status=AttemptStatus.APPLYING if allowed else AttemptStatus.PROPOSED,
            before=before,
            after=after,
        )
        if not self._ledger.reserve(attempt):
            raced = self._existing(key, request)
            assert raced is not None
            return raced
        if not allowed:
            return attempt

        try:
            applied = self._writer.apply(request, before)
        except ConflictError:
            return self._save(attempt, AttemptStatus.PROPOSED)
        return self._save(attempt.model_copy(update={"after": applied}), AttemptStatus.APPLIED)

    def rollback(self, attempt: Attempt) -> Attempt:
        if attempt.status is not AttemptStatus.APPLIED:
            return attempt
        try:
            self._writer.undo(attempt)
        except ConflictError:
            return self._save(attempt, AttemptStatus.ROLLBACK_CONFLICT)
        return self._save(attempt, AttemptStatus.ROLLED_BACK)

    def _existing(self, key: str, request: ActionRequest) -> Attempt | None:
        existing = self._ledger.get(key)
        if existing is not None and existing.request != request:
            raise IdempotencyMismatchError(key)
        return existing

    def _save(self, attempt: Attempt, status: AttemptStatus) -> Attempt:
        updated = attempt.model_copy(update={"status": status})
        self._ledger.update(updated)
        return updated
