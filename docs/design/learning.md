# 운영 중 학습 설계

- **상태**: 합의됨 (2026-12-22). 계약의 형식만 있고 **동작은 구현하지 않았다** (T-12)
- **관련**: [SRS 3.6](../srs/SRS.md#36-운영-중-학습), [ADR-0007](../adr/0007-learn-from-failed-reuse.md)

## 범위

- 처음 해결한 장애의 승격을 자동으로 시작하고, 재사용에 실패한 워크플로를 끄고 보강한다.
- 승격과 재현 검증 자체는 [승격](promotion.md)에서 다룬다.
- 342회 실험 조합은 바꾸지 않는다. 본실험에서는 학습을 끄므로 연구 기여로 주장하지 않는다.

지금은 등록된 워크플로가 실패해도 원복하고 Explorer로 넘기기만 해서 같은 실패가 반복된다. Explorer가 해결해도 `Promoter`가 자동으로 시작되지 않는다.

## 설계

### 흐름

**처음 해결한 장애**: Explorer가 회복시킴 → 승격 작업 등록 → 복구와 별도로 `Promoter` 실행

사람이 승인한 조치로 해결한 장애는 승격하지 않는다. 재사용해도 같은 관문에서 다시 막힌다 ([ADR-0011](../adr/0011-approval-runs-through-gateway.md)).

**재사용 실패**

1. 조치를 실행했지만 회복하지 못하면 원복하고, 해당 버전을 바로 `disabled`로 바꾼다. 옛 버전은 다시 켜지 않는다.
2. Explorer로 넘긴다. Explorer도 해결하지 못하면 `disabled`로 두고 사람에게 넘긴다.
3. Explorer가 해결하면 실패를 분류한다. LLM을 쓰지 않고, 워크플로가 바꾼 필드와 Explorer가 고친 필드를 비교한다.

   | 비교 결과 | 판단 | 처리 |
   |---|---|---|
   | 필드가 겹치지 않음 | 원인이 달랐음 | 반례로 추가 |
   | 필드는 같고 값이 다름 | 원인은 같지만 조치가 통하지 않음 | 변형으로 추가 |
   | 일부만 겹치거나, 값까지 같거나, 가린 값이라 비교할 수 없음 | 구분할 수 없음 | 추가하지 않고 사람에게 알림 |

4. 새 버전을 만들고 **이전 사례 전부와 새 사례**로 재현 검증한다. 보강 3회 안에 통과하면 `verified`, 아니면 `rejected`로 남긴다.

### 워크플로를 끄지 않는 경우

| 상황 | 처리 |
|---|---|
| 관문에서 막힘 (`proposed`) | 사람에게 넘김 |
| 넣을 값을 구하지 못해 실행하지 않음 | Explorer로 넘김 |
| 다른 주체와 충돌 | 사람에게 넘김 |
| `applying`이나 `rolling_back`에서 멈춤 | 결과를 모르므로 사람에게 넘김. 학습하지 않음 |
| 쓰지 않은 것이 확실함 (`not_applied`) | 실행되지 않았으므로 사람에게 넘김. 학습하지 않음 |
| 회복 여부를 조회하지 못함 (`UNKNOWN`) | 원복하지 않고 사람에게 넘김. 학습하지 않음 |

## 결정과 대안

1. **`Probe.READY_REPLICAS`를 추가한다.** 준비된 replica가 0이면 `readyReplicas` 필드 자체가 없어(kind v1.37에서 확인) 현재 검사는 `UNKNOWN`이 된다. 그대로 두면 `restart_loop`와 `not_starting`의 회복 실패를 구분할 수 없다. 새 검사는 Deployment를 읽었는데 필드가 없으면 0으로 본다. DB에는 검사 종류의 제약이 없어 마이그레이션은 필요 없다.
2. **`Incident.app: str | None`을 추가한다.** 평가 앱을 걸러내는 근거다. 앱을 모르면 학습하지 않는다. 평가 앱이면 Crystallizer를 부르기 전에 작업을 `error`로 끝낸다. 복구 자체는 막지 않는다.
3. **맞거나 확인할 수 없는 후보가 있었으면 새로 승격하지 않는다.** 같은 원인의 워크플로가 둘이면 Router가 계속 보류한다. `RouteDecision`에 확실히 제외되지 않은 후보 목록을 담는다.
4. **회복 여부가 `UNKNOWN`이면 원복하지 않는다.** 성공했을 수도 있는 조치를 되돌리지 않기 위해서다. Explorer에도 같은 규칙을 적용한다.

5. **계약은 T-12보다 먼저 넣었다.** T-03이 만들 저장소와 엔진 연결을 두 번 고치지 않기 위해서다. 동작은 넣지 않았다.
6. **승격의 토큰도 `RunStore`에 기록한다.** 승격을 `runs`의 `crystallize` 실행으로 남기고(끝나면 `finished`) LLM을 부를 때마다 적는다. 학습 작업에 따로 적으면 모델 이름이 빠지고 기록하는 곳이 둘이 된다.

## 계약

정의는 `domain/models.py`와 `ports.py`에 있다. **형식만 넣었고 동작은 T-12에서 구현한다.**

| 계약 | 쓰임 | T-12 전의 동작 |
|---|---|---|
| `Recovery`, `RunResult.recovery` | 회복, 회복 안 됨, 모름을 구분. 확인하지 않았으면 `None` | 조회하지 못해도 `NOT_RECOVERED` |
| `Outcome.reuse`, `Outcome.explore`, `workflow_version` | 어느 버전이 실패했고 무엇이 해결했는지 구분 | 채운다 |
| `Incident.app` | 평가 앱을 거른다. 프롬프트에 넣지 않는다 | `None`. 감지할 때 채우는 것은 T-04 |
| `RouteDecision.candidates` | 확실히 제외되지 않은 후보 | 비어 있다 |
| `Probe.READY_REPLICAS` | 준비된 replica 수 | 항상 `UNKNOWN`이라 실행을 보류한다 |
| `WorkflowStore.disable` | 실패한 버전을 끈다. 사람이 끌 때(T-09)도 쓴다 | 저장소는 T-03 |
| `WorkflowStore.cases`, `ReplayCase` | 이전 사례 전부를 다시 시험 | 구현 없음 |
| `ReplayLab.run(workflow, cases)` | 기본 시나리오에 사례를 더해 시험 | `Promoter`가 받은 사례를 그대로 넘긴다 |
| `Crystallizer`와 `Promoter.promote`의 `run_id` | 토큰을 기록할 실행 | 넘기기만 한다 |
| `Promoter.promote(..., failed=, cases=)` | 보강할 버전과 사례 | `failed`를 주면 `NotImplementedError` |
| `Learner`, `Engine(..., learner=None)` | 엔진이 학습에 알리는 통로. `None`이면 학습이 꺼진다. 본실험에서는 반드시 끈다 | 넣으면 `NotImplementedError` |
| `LearningJob`, `LearningClaim`, `LearningResult`, `LearningQueue` | 작업 등록, 기한 있는 점유, 한 트랜잭션으로 저장 | 구현 없음 |

- 작업 `key`는 승격이면 장애 id, 보강이면 `(워크플로 id, 버전)`에서 만든다.
- 승격의 `run_id`는 재사용, 탐색과 같은 방법으로 장애 id와 `crystallize`에서 계산한다. 멈춘 작업을 이어받으면 `RunStore.start`가 `False`를 돌려주는데, 승격은 운영 클러스터에 쓰지 않으므로 같은 실행에 이어서 기록한다.
- `Promoter`는 지금 워크플로를 직접 저장한다. T-12에서 `LearningQueue.complete`가 사례, 작업 상태와 함께 한 트랜잭션으로 저장하도록 옮긴다. 그때 `promote`가 재현 결과도 돌려주게 바꾼다.
- `Verifier`가 `UNKNOWN`을 돌려주게 바꿀 때 두 그래프의 원복 조건도 함께 바꾼다. 지금은 `RECOVERED`가 아니면 모두 원복한다.
- DB에서 바꿀 것은 [DB_API](../DB_API.md#t-12에서-바꿀-것)에 있다.

## 완료 기준

- [ ] 탐색으로 해결하면 승격 작업이 정확히 하나 등록된다
- [ ] 재사용이 실패하면 그 버전은 다음 장애에서 선택되지 않는다
- [ ] 원인이 다른 실패가 반례로 들어가고, 보강된 새 버전은 같은 상황에서 실행을 보류한다
- [ ] 새 사례는 통과하지만 이전 사례가 깨진 버전은 등록되지 않는다
- [ ] 위의 표에 있는 경우에는 워크플로가 꺼지지 않는다
- [ ] 학습을 끄면 워크플로와 학습 작업에 변화가 없다
- [ ] 평가 앱의 실패는 재현 사례가 되지 않는다
- [ ] 같은 작업이 두 번 등록되거나 중간에 멈춰도 한 번만 반영된다
- [ ] `readyReplicas`가 없는 Deployment를 회복 실패로 판정한다

## 알려진 한계

- 승격이 끝나기 전에 같은 원인의 장애가 또 나면 워크플로가 둘 생길 수 있다 ([#9](https://github.com/suda5936/onceops/issues/9)).
- 보강이 `rejected`로 끝난 뒤 같은 장애를 처음부터 다시 승격하면 이전 반례를 물려받지 못한다 ([#9](https://github.com/suda5936/onceops/issues/9)).
