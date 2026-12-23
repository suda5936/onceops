# ADR (Architecture Decision Record)

되돌리기 어려운 결정과 그 이유를 하나씩 기록한다. 설계 전체는 [SPEC](../SPEC.md)에 있다.

| 번호 | 결정 | 상태 |
|---|---|---|
| [ADR-0001](0001-single-write-path.md) | 클러스터 쓰기는 Action Gateway 하나로만 한다 | 채택 |
| [ADR-0002](0002-no-automatic-retry.md) | 조치 실행은 자동으로 재시도하지 않는다 | 채택 |
| [ADR-0003](0003-workflow-is-data.md) | 워크플로는 코드가 아니라 데이터로 저장한다 | 채택 |
| [ADR-0004](0004-abstain-when-unsure.md) | 확신할 수 없으면 워크플로를 실행하지 않는다 | 채택 |
| [ADR-0005](0005-replay-before-promotion.md) | 재현 검증을 통과한 워크플로만 등록한다 | 채택 |
| [ADR-0006](0006-open-model-for-experiments.md) | 본실험은 직접 띄운 오픈 모델 하나로 한다 | 채택 |
| [ADR-0007](0007-learn-from-failed-reuse.md) | 재사용이 실패하면 워크플로를 끄고 사례로 배운다 | 채택 |
| [ADR-0008](0008-harness-automation-limits.md) | 하네스 자동 개선은 제안까지만 하고 권한을 나눈다 | ADR-0009로 대체 |
| [ADR-0009](0009-improve-harness-locally.md) | 하네스 개선은 로컬 Claude가 요청받을 때 한다 | 채택 |
| [ADR-0010](0010-only-values-with-evidence.md) | 근거가 확인된 값만 자동으로 적용한다 | 채택 |
| [ADR-0011](0011-approval-runs-through-gateway.md) | 사람이 승인한 조치도 Gateway가 관문을 다시 확인하고 실행한다 | 채택 |
| [ADR-0012](0012-people-settle-unknown-results.md) | 원복도 쓰기 전에 기록하고, 결과를 모르는 조치는 사람이 확정한다 | 채택 |
| [ADR-0013](0013-keep-cluster-state-inside-gateway.md) | 변경 전후 상태는 Gateway 안에만 두고 암호화해 저장한다 | 채택 |

0001~0008은 2026-12-22까지 정한 내용을 SPEC, HARNESS, 설계 문서에서 옮겨 정리한 것이다.

## 쓰는 방법

- 파일 이름은 `번호-짧은-영어-제목.md`로 짓는다.
- 순서는 상태, 날짜, 맥락, 결정, 결과, 검토한 대안, 관련이다. 실제로 검토한 대안만 적는다.
- 채택한 ADR의 결정은 고치지 않는다. 바뀌면 새 ADR을 쓰고, 옛 문서의 상태를 "ADR-xxxx로 대체"로 바꾼다.
