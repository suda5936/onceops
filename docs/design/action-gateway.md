# Action Gateway 설계

- **상태**: 관문과 실행 순서는 구현됨(가짜 클러스터로 확인). 실제 클러스터 쓰기와 API는 T-02, 기록 저장은 T-03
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
| `proposed` | 관문에서 막혔거나 충돌했다 | 사람이 결정 |
| `applying` | 쓰기 직전에 기록했다. 남아 있으면 실행 여부를 모른다 | 다시 실행하지 않는다 |
| `applied` | 실행했다. 회복했다는 뜻은 아니다 | 회복 확인 |
| `rolled_back` | 원래 상태로 되돌렸다 | 다음 조치를 시도할 수 있다 |
| `rollback_conflict` | 그사이 다른 주체가 바꿔 되돌리지 않았다 | 사람이 결정 |

### 관문

- 요청이 아니라 **dry-run 결과와 변경 전 상태의 차이**를 검사한다. API 서버가 채운 기본값이나 넓은 patch로 생긴 변경까지 잡기 위해서다.
- `status`, `resourceVersion`처럼 서버가 관리하는 필드는 차이에서 뺀다.
- 컨테이너처럼 이름이 있는 목록은 순서가 아니라 이름으로 비교한다. 순서만 바뀐 것을 변경으로 보지 않는다.
- dry-run이 거부되면 확인할 수 있는 것이 없으므로 세 관문을 모두 막힘으로 기록한다.

허용 필드의 정본은 `gates.py`의 `ALLOWED`와 `CREATABLE`이다. 늘릴 때는 막혀야 하는 경우의 테스트를 함께 추가한다.

## 결정과 대안

| 결정 | 이유 | 버린 대안 |
|---|---|---|
| 충돌을 spec 비교로 판단한다 | Deployment는 status가 바뀔 때마다 `resourceVersion`이 올라가 장애 중에는 거의 항상 충돌한다 | `resourceVersion`만 비교 |
| 모든 유형에 같은 관문을 쓴다 | 유형이 늘 때 규칙이 늘지 않고, 빠뜨린 유형이 생기지 않는다 | 장애 유형별 위험 규칙 |

## 알려진 한계

- **생성 요청의 내용을 검사하지 않는다.** 리소스 종류와 ConfigMap 내용만 본다. `type: LoadBalancer`나 `externalIPs`가 있는 Service도 통과하고, 매니페스트의 종류와 이름이 요청한 `ref`와 같은지도 확인하지 않는다. T-02를 시작하기 전에 막아야 한다 ([#2](https://github.com/suda5936/onceops/issues/2)).
- 정상 동작한 이미지와 이전 ConfigMap 내용은 생성할 때 넘겨받는다. 이를 모으는 코드는 아직 없어서, 넘겨주지 않으면 이미지 변경과 ConfigMap 생성은 모두 막힌다 ([#3](https://github.com/suda5936/onceops/issues/3)).
- `applying`으로 남은 조치를 사람이 확인하고 정리하는 방법은 정하지 않았다 ([#4](https://github.com/suda5936/onceops/issues/4)).
- probe 값을 지나치게 느슨하게 바꾸는 경우는 막지 못한다 ([#5](https://github.com/suda5936/onceops/issues/5)).
