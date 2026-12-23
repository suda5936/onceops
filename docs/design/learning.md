# 운영 중 학습 설계

- **상태**: 합의됨 (2026-12-22). **구현하지 않았다** (T-12)
- **관련**: [SRS 3.6](../srs/SRS.md#36-운영-중-학습), [ADR-0007](../adr/0007-learn-from-failed-reuse.md)

## 범위

- 처음 해결한 장애의 승격을 자동으로 시작하고, 재사용에 실패한 워크플로를 끄고 보강한다.
- 승격과 재현 검증 자체는 [승격](promotion.md)에서 다룬다.
- 342회 실험 조합은 바꾸지 않는다. 본실험에서는 학습을 끄므로 연구 기여로 주장하지 않는다.

지금은 등록된 워크플로가 실패해도 원복하고 Explorer로 넘기기만 해서 같은 실패가 반복된다. Explorer가 해결해도 `Promoter`가 자동으로 시작되지 않는다.

## 설계

### 흐름

**처음 해결한 장애**: Explorer가 회복시킴 → 승격 작업 등록 → 복구와 별도로 `Promoter` 실행

**재사용 실패**

1. 조치를 실행했지만 회복하지 못하면 원복하고, 해당 버전을 바로 `disabled`로 바꾼다. 옛 버전은 다시 켜지 않는다.
2. Explorer로 넘긴다. Explorer도 해결하지 못하면 `disabled`로 두고 사람에게 넘긴다.
3. Explorer가 해결하면 실패를 분류한다. LLM을 쓰지 않고, 워크플로가 바꾼 필드와 Explorer가 고친 필드를 비교한다.

   | 비교 결과 | 판단 | 처리 |
   |---|---|---|
   | 필드가 겹치지 않음 | 원인이 달랐음 | 반례로 추가 |
   | 필드는 같고 값이 다름 | 원인은 같지만 조치가 통하지 않음 | 변형으로 추가 |
   | 일부만 겹치거나 값까지 같음 | 구분할 수 없음 | 추가하지 않고 사람에게 알림 |

4. 새 버전을 만들고 **이전 사례 전부와 새 사례**로 재현 검증한다. 보강 3회 안에 통과하면 `verified`, 아니면 `rejected`로 남긴다.

### 워크플로를 끄지 않는 경우

| 상황 | 처리 |
|---|---|
| 관문에서 막힘 (`proposed`) | 사람에게 넘김 |
| 넣을 값을 구하지 못해 실행하지 않음 | Explorer로 넘김 |
| 다른 주체와 충돌 | 사람에게 넘김 |
| `applying`에서 멈춤 | 학습하지 않음 |
| 회복 여부를 조회하지 못함 (`UNKNOWN`) | 원복하지 않고 사람에게 넘김. 학습하지 않음 |

## 결정과 대안

1. **`Probe.READY_REPLICAS`를 추가한다.** 준비된 replica가 0이면 `readyReplicas` 필드 자체가 없어(kind v1.37에서 확인) 현재 검사는 `UNKNOWN`이 된다. 그대로 두면 `restart_loop`와 `not_starting`의 회복 실패를 구분할 수 없다. 새 검사는 Deployment를 읽었는데 필드가 없으면 0으로 본다. DB에는 검사 종류의 제약이 없어 마이그레이션은 필요 없다.
2. **`Incident.app: str | None`을 추가한다.** 평가 앱을 걸러내는 근거다. 앱을 모르면 학습하지 않는다. 평가 앱이면 Crystallizer를 부르기 전에 작업을 `error`로 끝낸다. 복구 자체는 막지 않는다.
3. **맞거나 확인할 수 없는 후보가 있었으면 새로 승격하지 않는다.** 같은 원인의 워크플로가 둘이면 Router가 계속 보류한다. `RouteDecision`에 확실히 제외되지 않은 후보 목록을 담는다.
4. **회복 여부가 `UNKNOWN`이면 원복하지 않는다.** 성공했을 수도 있는 조치를 되돌리지 않기 위해서다. Explorer에도 같은 규칙을 적용한다.

## 계약 변경

```python
# domain/models.py
class Recovery(StrEnum): RECOVERED; NOT_RECOVERED; UNKNOWN
class Probe:         READY_REPLICAS 추가
class Incident:      app: str | None = None
class RouteDecision: candidates: list[str] = []
class RunResult:     recovery: Recovery | None    # None = 실행한 조치 없음. recovered는 property
class Outcome:       reuse, explore: RunResult | None; workflow_version: int | None
                     # attempts, usage, recovered는 property
class ReplayCase:    kind, scenario, source_incident, fixes: list[Attempt]
class LearningJob:   key, incident, explored: RunResult, failed: Workflow | None  # failed가 있으면 보강

# ports.py
WorkflowStore.disable(id, version, reason, incident_id) -> bool
WorkflowStore.cases(id) -> list[ReplayCase]
ReplayLab.run(workflow, cases) -> list[CaseResult]
class LearningQueue(Protocol):
    enqueue(job) -> bool                 # key가 처음일 때만 True
    claim(lease_s)                       # 기한 있는 점유. 만료되면 다른 작업자가 이어받는다
    add_usage(claim, usage)              # LLM을 부를 때마다 기록해 중간에 멈춰도 비용이 남는다
    complete(claim, result) -> bool      # 워크플로, 사례, 작업 상태를 한 트랜잭션으로 저장

# 그 외
Verifier.check(...) -> Recovery
Engine(..., learner=None)                # None이면 학습 꺼짐. 본실험에서는 반드시 끈다
Promoter.promote(incident, run, *, failed=None, cases=())
```

- 작업 `key`는 승격이면 장애 id, 보강이면 `(워크플로 id, 버전)`에서 만든다.
- `db/migrations/0002_*.sql`: `incidents.app`, `learning_jobs`, 워크플로 중단 사유, `replay_cases`의 출처, `usage_records`와 학습 작업의 연결. `0001_init.sql`은 고치지 않는다.

## 완료 기준

- [ ] 탐색으로 해결하면 승격 작업이 정확히 하나 등록된다
- [ ] 재사용이 실패하면 그 버전은 다음 장애에서 선택되지 않는다
- [ ] 원인이 다른 실패가 반례로 들어가고, 보강된 새 버전은 같은 상황에서 실행을 보류한다
- [ ] 새 사례는 통과하지만 이전 사례가 깨진 버전은 등록되지 않는다
- [ ] 위의 다섯 경우에는 워크플로가 꺼지지 않는다
- [ ] 학습을 끄면 워크플로와 학습 작업에 변화가 없다
- [ ] 평가 앱의 실패는 재현 사례가 되지 않는다
- [ ] 같은 작업이 두 번 등록되거나 중간에 멈춰도 한 번만 반영된다
- [ ] `readyReplicas`가 없는 Deployment를 회복 실패로 판정한다

## 알려진 한계

- 승격이 끝나기 전에 같은 원인의 장애가 또 나면 워크플로가 둘 생길 수 있다 ([#9](https://github.com/suda5936/onceops/issues/9)).
- 보강이 `rejected`로 끝난 뒤 같은 장애를 처음부터 다시 승격하면 이전 반례를 물려받지 못한다 ([#9](https://github.com/suda5936/onceops/issues/9)).
