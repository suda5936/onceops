# Action Gateway 설계

- **상태**: 관문과 실행 순서는 구현됨(가짜 클러스터로 확인). 관문 보강은 T-14, 실제 클러스터 쓰기와 API는 T-02, 기록 저장은 T-03
- **관련**: [SRS 3.4](../srs/SRS.md#34-조치-실행), [ADR-0001](../adr/0001-single-write-path.md), [ADR-0002](../adr/0002-no-automatic-retry.md), `gateway/service.py`, `gateway/gates.py`

## 범위

- 구조화된 조치 요청을 받아 검사하고, 통과한 것만 한 번 실행하고, 필요하면 원복한다.
- 회복했는지는 판단하지 않는다. [장애 처리](incident-handling.md)의 Verifier가 한다.
- 장애 유형을 모른다. 유형에 따라 다르게 동작하는 규칙을 넣지 않는다.

## 설계

### 실행 순서

1. 같은 `(run_id, seq)`의 기록이 있으면 그 결과를 그대로 돌려준다. 같은 번호로 **다른** 조치를 요청하면 오류로 처리한다.
2. 변경 전 상태를 읽고 서버 dry-run을 실행한다.
3. 관문 3개를 모두 검사한다. 하나가 막혀도 나머지를 검사해 사람에게 모든 이유를 보여준다.
4. 통과하면 `applying`, 막히면 `proposed`로 기록한다. 기록은 원자적이어서 동시에 요청해도 하나만 실행된다.
5. 실행하고 `applied`로 바꾼다. 그사이 다른 주체가 바꿨으면 쓰지 않고 `proposed`로 남긴다.

| 상태 | 뜻 | 다음 |
|---|---|---|
| `proposed` | 관문에서 막혔거나 충돌했다 | 관문 2에서만 막혔으면 사람이 승인할 수 있다 |
| `applying` | 쓰기 직전에 기록했다. 남아 있으면 실행 여부를 모른다 | 다시 실행하지 않는다 |
| `not_applied` | 쓰지 않은 것이 확실하다 (T-02) | 사람이 결정 |
| `applied` | 실행했다. 회복했다는 뜻은 아니다 | 회복 확인 |
| `rolling_back` | 원복 직전에 기록했다. 남아 있으면 원복 여부를 모른다 (T-02) | 다시 원복하지 않는다 |
| `rolled_back` | 원래 상태로 되돌렸다 | 다음 조치를 시도할 수 있다 |
| `rollback_conflict` | 그사이 다른 주체가 바꿔 되돌리지 않았다 | 사람이 결정 |

### 승인한 조치 (T-02에서 구현)

사람의 승인은 관문 2만 대신한다. 이유는 [ADR-0011](../adr/0011-approval-runs-through-gateway.md), 순서는 [DB·API 3장](../DB_API.md#3-action-gateway-api-내부)에 있다.

- 관문 1이나 3에서도 막힌 조치는 승인할 수 없다.
- 승인 기록이 없으면 `InvalidStateError`다. 거절했거나 만료된 제안도 같다.
- 승인한 뒤 관문 1이나 3에서 다시 막히면 실행하지 않는다. 조치는 새 이유를 기록한 `proposed`로 두고, 제안은 `expired`로 바꾼다.
- 실행 순서 5에서 충돌하면 관문 3을 "확인하는 사이 다른 주체가 바꿈"으로 막힌 것으로 기록한다. 지금은 관문을 모두 통과한 채 `proposed`로 남아 멈춘 이유를 알 수 없다. 이렇게 기록하면 승인도 막힌다.
- 회복 확인과 원복은 Gateway가 아니라 부른 쪽이 한다 ([장애 처리](incident-handling.md)).

### 결과를 모르는 조치 (T-02에서 구현)

이유와 상태 변화는 [ADR-0012](../adr/0012-people-settle-unknown-results.md)에 있다.

- 상태는 `ActionLedger.transition`으로만 바꾼다. 저장된 상태가 예상과 다르면 쓰지 않고 저장된 기록을 돌려준다.
- 원복은 `applied`를 `rolling_back`으로 바꾸는 데 성공한 쪽만 실행한다.
- `ClusterWriter`가 쓰지 못한 이유를 셋으로 구분한다.

| 오류 | 뜻 | 적용할 때 | 원복할 때 |
|---|---|---|---|
| `ConflictError` | 다른 주체가 바꿈. 쓰지 않음 | `proposed` | `rollback_conflict` |
| `WriteRejectedError` | API 서버가 거부. 쓰지 않음 | `not_applied` | `applied`로 되돌림 |
| `ResultUnknownError` | 썼는지 모름 | `applying`인 기록을 돌려줌 | `rolling_back`인 기록을 돌려줌 |

- 사람이 확인할 때 `observe`가 지금 리소스를 변경 전후와 비교해 보여준다. 확정은 `resolve`로만 한다. `applying`이나 `rolling_back`이 아니면 `InvalidStateError`다.

### 변경 전후 상태

원복에는 리소스 전체가 필요하지만 비밀값이 섞여 있다. 그래서 `AttemptRecord`는 Gateway와 저장소만 쓰고, 밖으로는 변경 전후 상태가 없는 `Attempt`를 돌려준다. 이유는 [ADR-0013](../adr/0013-keep-cluster-state-inside-gateway.md)에 있다.

- 요청(`request`)에도 환경변수 값이나 ConfigMap 내용이 있을 수 있다. 밖으로 돌려줄 때 `diff`와 같은 방식으로 가린다. dry-run 거부 메시지처럼 막힌 이유에 섞인 값도 가린다 (T-02). 지금은 가리지 않는다.
- 변경 전후 상태와 요청을 저장할 때 암호화한다. 키는 환경변수로 받고, 없으면 Gateway가 시작하지 않는다 (T-03).
- 공개 API는 키가 없으므로 가린 요청을 따로 저장해 읽는다. `AttemptRecord.public()`이 돌려주는 값을 저장한다. 가림은 T-02에서 넣는데, 실제 클러스터에 연결하는 것도 T-02라서 그 전에 실제 값이 저장되지는 않는다.
- 사람이 볼 변경 내용은 `diff`에 `spec.selector.app: typo → web`처럼 한 줄씩 적는다. 환경변수의 값과 ConfigMap의 내용은 `***`로 가린다 (T-02). 지금은 비어 있다.

### 관문

- 요청이 아니라 **dry-run 결과와 변경 전 상태의 차이**를 검사한다. API 서버가 채운 기본값이나 넓은 patch로 생긴 변경까지 잡기 위해서다.
- `status`, `resourceVersion`처럼 서버가 관리하는 필드는 차이에서 뺀다.
- 컨테이너처럼 이름이 있는 목록은 순서가 아니라 이름으로 비교한다. 순서만 바뀐 것을 변경으로 보지 않는다.
- dry-run이 거부되면 확인할 수 있는 것이 없으므로 세 관문을 모두 막힘으로 기록한다.

규칙의 정본은 [SPEC 4.2](../SPEC.md#42-관문)다. T-14에서 다음과 같이 확인한다.

- 관문은 순수 함수로 둔다. 필요한 사실(selector와 일치하는 파드 수, 같은 파드를 가리키는 다른 Service, 같은 컨테이너의 정상 기록)은 `Gateway`가 조회해 넘긴다. 조회하지 못하면 막는다.
- 정상 기록은 네임스페이스, Deployment, 컨테이너로 구분하고, ConfigMap 기록은 `ref`로 구분한다. 지금처럼 하나로 합치면 다른 앱의 값이 통과한다.
- 규칙을 어느 관문에 둘지는 승인할 수 있는지로 정한다. replica 수는 관문 2로, GitOps 표시, 정상 기록과 다른 환경변수, 관측한 적 없는 ConfigMap 내용은 관문 1로 옮긴다.
- 생성 요청은 **매니페스트**에 허용한 필드만 있는지 먼저 본다. dry-run 결과에는 API 서버가 채운 기본값이 섞여 있어, 결과만 보면 요청한 필드와 구분할 수 없다. 그다음 dry-run 결과의 대상과 `type`을 확인한다.

지금 허용하는 필드는 `gates.py`의 `ALLOWED`와 `CREATABLE`에 있다. 늘릴 때는 막혀야 하는 경우의 테스트를 함께 추가한다.

## 결정과 대안

| 결정 | 이유 | 버린 대안 |
|---|---|---|
| 충돌을 spec 비교로 판단한다 | Deployment는 status가 바뀔 때마다 `resourceVersion`이 올라가 장애 중에는 거의 항상 충돌한다 | `resourceVersion`만 비교 |
| 근거가 확인된 값만 자동으로 적용한다 | [ADR-0010](../adr/0010-only-values-with-evidence.md) | 위험한 값만 골라 막기 |
| 승인한 조치도 Gateway가 실행한다 | [ADR-0011](../adr/0011-approval-runs-through-gateway.md) | 사람이 `kubectl`로 실행 |
| 결과를 모르는 조치는 사람이 확정한다 | [ADR-0012](../adr/0012-people-settle-unknown-results.md) | 다시 읽어 비교해 자동으로 확정 |
| 변경 전후 상태를 Gateway 밖으로 내보내지 않는다 | [ADR-0013](../adr/0013-keep-cluster-state-inside-gateway.md) | 바뀐 필드만 저장, 가려서 저장, DB 접근만 제한 |
| 모든 유형에 같은 관문을 쓴다 | 유형이 늘 때 규칙이 늘지 않고, 빠뜨린 유형이 생기지 않는다 | 장애 유형별 위험 규칙 |

## 알려진 한계

- **관문이 값의 근거를 아직 확인하지 않는다.** 정한 규칙은 [SPEC 4.2](../SPEC.md#42-관문)에 있고 T-14에서 구현한다. 그때까지는 selector를 다른 앱으로 바꾸거나, probe에 셸 명령을 넣거나, `LoadBalancer` Service를 만드는 요청도 통과한다 ([#2](https://github.com/suda5936/onceops/issues/2), [#5](https://github.com/suda5936/onceops/issues/5)).
- 정상이었을 때의 이미지와 환경변수, 이전 ConfigMap 내용을 모으는 코드가 없다. 넘겨주지 않으면 이미지 변경과 ConfigMap 생성은 모두 막힌다 (T-15, [#3](https://github.com/suda5936/onceops/issues/3)).
- T-14 뒤에도 Service가 없는 다른 앱을 가리키는 selector ([#13](https://github.com/suda5936/onceops/issues/13)), 항상 성공하는 경로로 바꾼 probe ([#14](https://github.com/suda5936/onceops/issues/14)), Argo CD 2.x의 기본 레이블 ([#15](https://github.com/suda5936/onceops/issues/15))은 막지 못한다.
- 원복한 직후 멈추면 지금은 기록이 `applied`로 남고, 다시 원복하면 `rollback_conflict`가 된다 (T-02).
- API 서버가 쓰기를 거부해도 지금은 `applying`으로 남고, 예외 때문에 장애 처리가 중단된다 (T-02).
- 결과를 모르는 조치를 사람이 확정하는 방법은 정했지만 구현하지 않았다 (T-02, T-09, [#4](https://github.com/suda5936/onceops/issues/4)).
- 새로 만든 리소스의 원복을 확인하는 테스트가 없고, 가짜 클러스터도 이를 흉내 내지 못한다 (T-02).
