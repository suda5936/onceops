"""클러스터를 바꾸는 유일한 통로.

같은 (run_id, seq)는 한 번만 실행된다. 쓰기 직전에 APPLYING을 기록하므로
도중에 프로세스가 죽어도 다시 실행하지 않고 '결과를 모름'으로 드러난다.
"""

from hashlib import sha256
from uuid import UUID

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    AttemptRecord,
    AttemptStatus,
    Manifest,
    Observation,
)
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


def idempotency_key(run_id: UUID, seq: int) -> str:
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

    def submit(self, run_id: UUID, seq: int, request: ActionRequest) -> Attempt:
        key = idempotency_key(run_id, seq)
        if existing := self._existing(key, request):
            return existing.public()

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
        record = AttemptRecord(
            key=key,
            run_id=run_id,
            seq=seq,
            request=request,
            gates=gates,
            status=AttemptStatus.APPLYING if allowed else AttemptStatus.PROPOSED,
            before=before,
            after=after,
        )
        if not self._ledger.reserve(record):
            raced = self._existing(key, request)
            assert raced is not None
            return raced.public()
        if not allowed:
            return record.public()

        try:
            applied = self._writer.apply(request, before)
        except ConflictError:
            return self._save(record, AttemptStatus.PROPOSED)
        return self._save(record.model_copy(update={"after": applied}), AttemptStatus.APPLIED)

    def approve(self, key: str) -> Attempt:
        raise NotImplementedError("T-02")

    def observe(self, key: str) -> Observation:
        raise NotImplementedError("T-02")

    def resolve(self, key: str, *, written: bool, by: str) -> Attempt:
        raise NotImplementedError("T-02")

    def rollback(self, key: str) -> Attempt:
        record = self._ledger.get(key)
        if record is None:
            raise KeyError(key)
        if record.status is not AttemptStatus.APPLIED:
            return record.public()
        try:
            self._writer.undo(record)
        except ConflictError:
            return self._save(record, AttemptStatus.ROLLBACK_CONFLICT)
        return self._save(record, AttemptStatus.ROLLED_BACK)

    def _existing(self, key: str, request: ActionRequest) -> AttemptRecord | None:
        existing = self._ledger.get(key)
        if existing is not None and existing.request != request:
            raise IdempotencyMismatchError(key)
        return existing

    def _save(self, record: AttemptRecord, status: AttemptStatus) -> Attempt:
        updated = record.model_copy(update={"status": status})
        if self._ledger.transition(updated, record.status):
            return updated.public()
        current = self._ledger.get(record.key)
        assert current is not None
        return current.public()
