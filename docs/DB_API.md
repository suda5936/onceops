# DB·API 명세

정본은 `db/migrations/0001_init.sql`, `docs/openapi.json`, `docs/openapi-gateway.json`이다. 이 문서는 설계 이유를 설명한다.

## 1. 데이터베이스 (PostgreSQL 16+)

```mermaid
erDiagram
    incidents ||--o{ runs : "처리"
    incidents ||--o{ proposals : "사람이 결정"
    runs ||--o{ run_steps : "조사 기록"
    runs ||--o{ action_attempts : "조치"
    runs |o--o{ usage_records : "토큰"
    workflows ||--o{ replay_cases : "검증"
    workflows |o--o{ runs : "재사용"
    action_attempts |o--o{ proposals : "막힌 조치"
    experiments ||--o{ trials : "실험"
    trials |o--o{ usage_records : "토큰"
    incidents |o--o{ trials : "결과"
```

| 테이블 | 역할 | 핵심 제약 |
|---|---|---|
| `incidents` | 감지한 장애 | 같은 대상·증상은 동시에 하나만 진행 |
| `runs` | 탐색, 재사용, 승격, 재현 실행 | 재사용과 재현은 워크플로 버전 필수 |
| `run_steps` | 도구 호출 기록. Crystallizer의 입력 | 비밀값을 가린 뒤 저장 |
| `action_attempts` | 모든 조치와 관문 결과, 변경 전후 상태 | `key`로 중복 실행 방지. 변경 전후 상태와 요청은 암호화 (T-03) |
| `workflows` | 버전별 워크플로 | 검증된 버전은 하나만 |
| `replay_cases` | 원본·변형·반례 결과 | 통과 여부를 DB가 계산 |
| `proposals` | 막힌 조치, Git 반영 패치, 코드 원인 보고 | 결정한 사람과 시각 필수 |
| `experiments`, `trials` | 실험 설정과 개별 실행 | 같은 조합은 한 번만, 기한 있는 점유 |
| `usage_records` | 토큰 사용량 | 실행 기록을 지워도 남음 |

### 설계 이유

- **`action_attempts.status = 'applying'`**: 쓰기 직전에 저장한다. 이 상태로 남아 있으면 실행 여부를 모르는 것이므로 다시 실행하지 않고 클러스터를 확인한다.
- **`usage_records` 분리**: Kelos의 `TaskRecord`에서 가져왔다. 비용은 연구의 핵심 데이터라 실행 기록 정리와 함께 사라지면 안 된다.
- **토큰은 LLM을 부를 때마다 한 행**: 모델 이름과 함께 저장한다. `Usage`는 여러 호출의 합이라 모델을 하나로 적을 수 없고, 한꺼번에 저장하면 중간에 멈췄을 때 비용이 사라진다.
- **`runs.id`는 장애 id와 실행 종류로 계산**: 재시작해도 같은 값이라, 같은 경로에서 같은 조치를 다시 실행하지 않는다 ([장애 처리](design/incident-handling.md)).
- **워크플로 정의는 JSONB**: 항상 통째로 읽고 Pydantic이 검증하므로 검사와 조치를 별도 테이블로 나누지 않는다.
- **`misapplied`는 trial에만 있음**: 정답을 아는 실험에서만 판단할 수 있다. 운영 중에는 알 수 없다.

### T-03에서 바꿀 것

모델에는 있고 `0001_init.sql`에는 없는 것이다. 병합한 마이그레이션은 고치지 않으므로 `0002`로 추가한다.

| 테이블 | 바꿀 것 | 이유 |
|---|---|---|
| `action_attempts` | 상태 `rolling_back`, `not_applied`. `resolved_by`. 멈춘 조치를 찾는 인덱스에 `rolling_back` | [ADR-0012](adr/0012-people-settle-unknown-results.md) |
| `action_attempts` | `before_state`, `after_state`, `request`를 암호문을 담는 `bytea`로 변경. 가린 변경 내용을 담는 `diff`와 가린 요청을 담는 `public_request`. 공개 API는 이 둘만 읽는다 | [ADR-0013](adr/0013-keep-cluster-state-inside-gateway.md) |
| `runs` | 상태 `unknown` | 회복 여부를 확인하지 못한 것을 실패로 적지 않는다 |
| `runs` | 상태 `finished` | 승격과 재현은 장애의 회복 여부로 끝나지 않는다 |
| `proposals` | `note` | 승인 API가 받는 메모를 저장할 칸이 없다 |
| `incidents` | `app` | 평가 앱을 학습에서 거른다 ([운영 중 학습](design/learning.md)) |
| `workflows` | 중단한 이유와 원인이 된 장애 | `WorkflowStore.disable`이 저장한다 |

`tests/test_schema.py`의 `WAITING_FOR_T03`에 빠진 상태 값이 적혀 있다. T-03이 비운다.

### T-12에서 바꿀 것

T-03의 다음 번호로 추가한다.

| 테이블 | 바꿀 것 | 이유 |
|---|---|---|
| `learning_jobs` (새 테이블) | 작업의 key, 내용, 상태, 기한 있는 점유 | 같은 작업을 한 번만 반영한다 |
| `replay_cases` | 원인이 된 장애와 그 장애를 해결한 조치 | 새 버전을 이전 사례 전부로 다시 시험한다 |

## 2. 공개 API

조회와 승인만 담당하며 **클러스터 쓰기 권한이 없다.** 모든 `/v1` 경로는 Bearer 토큰이 필요하다.

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/v1/incidents` | 장애 목록 |
| GET | `/v1/incidents/{id}` | 실행, 조치, 관문 결과 |
| GET | `/v1/workflows` | 워크플로 목록과 재사용 횟수 |
| GET | `/v1/workflows/{id}/versions/{version}` | 정의와 재현 검증 결과 |
| POST | `/v1/workflows/{id}/versions/{version}/disable` | 사용 즉시 중단 |
| GET | `/v1/proposals` | 사람이 결정할 항목 |
| POST | `/v1/proposals/{id}/decision` | 승인 또는 거절 |
| GET | `/v1/attempts/{key}/observation` | 확정하기 전에 볼 비교 결과. 참고용 |
| POST | `/v1/attempts/{key}/resolution` | 결과를 모르는 조치의 반영 여부를 사람이 확정 |
| POST | `/v1/experiments` | 실험 생성 |
| GET | `/v1/experiments/{id}/summary` | 조건별 결과, 손익분기 재발 횟수 |
| GET | `/healthz` | 상태 확인 (인증 없음) |

## 3. Action Gateway API (내부)

클러스터를 바꾸는 유일한 프로세스다. 쓰기 권한을 가진 ServiceAccount로 따로 실행한다.

| 메서드 | 경로 | 설명 |
|---|---|---|
| POST | `/internal/v1/attempts` | 관문 검사 후 실행. 같은 `(run_id, seq)`는 저장된 결과 반환 |
| POST | `/internal/v1/attempts/{key}/approve` | 사람이 승인한 조치 실행. 승인 기록이 없거나 막힌 뒤 리소스가 바뀌었으면 409 |
| POST | `/internal/v1/attempts/{key}/rollback` | 원복. 그사이 다른 변경이 있으면 `rollback_conflict` |
| GET | `/internal/v1/attempts/{key}/observation` | 지금 리소스가 변경 전, 변경 후, 둘 다 아닌지 비교. 참고용 |
| POST | `/internal/v1/attempts/{key}/resolve` | 결과를 모르는 조치를 확정. `applying`이나 `rolling_back`이 아니면 409 |

관문에서 막힌 요청도 오류가 아니라 정상 응답(`status: proposed`)이다. 호출하는 쪽이 재시도하지 않게 하기 위해서다.

응답에는 변경 전후 상태를 넣지 않고 가린 변경 내용(`diff`)만 넣는다. `request`에 있는 환경변수 값과 ConfigMap 내용도 가린다 (T-02, [ADR-0013](adr/0013-keep-cluster-state-inside-gateway.md)).

승인된 `blocked_action`은 공개 API가 직접 실행하지 않는다. 다음 순서로 Gateway가 실행한다 ([ADR-0011](adr/0011-approval-runs-through-gateway.md)). 아직 구현하지 않았다 (Gateway는 T-02, 공개 API 연결은 T-09).

1. 공개 API가 `proposals`에 결정, 결정한 사람, 시각을 저장하고 `approve`를 부른다.
2. Gateway가 `proposals`에서 승인 기록을 직접 확인한다. 조치가 이미 `proposed`가 아니면 여기서 저장된 결과를 돌려준다. 응답을 받지 못해 다시 불렀을 때 우리가 바꾼 것을 충돌로 보지 않기 위해서다.
3. 막힌 뒤 리소스가 바뀌었으면 409를 돌려주고, 제안은 `expired`가 된다.
4. dry-run을 다시 하고 관문 1(대상)과 3(되돌리기)을 검사한다. 사람의 승인은 관문 2(의도)만 대신한다. 다시 막히면 실행하지 않고 `proposed`를 돌려주며, 제안은 `expired`가 된다.
5. 같은 기록을 `proposed`에서 `applying`으로 바꾼다. 이미 바뀌어 있으면 실행하지 않고 저장된 결과를 돌려준다. 관문 2의 막힌 이유는 그대로 남긴다.

## 4. 공통 규칙

- 오류는 `application/problem+json` 형식이다. 입력값은 오류에 다시 싣지 않는다.
- 목록은 `cursor`와 `limit`(기본 50, 최대 200)을 쓴다.
- 시각은 시간대를 포함한 ISO 8601이다.

| 코드 | 의미 |
|---|---|
| 401 / 403 | 토큰 없음 / 권한 부족 |
| 404 | 없음 |
| 409 | 이미 결정됨, 이름 중복, 같은 단계에 다른 조치 요청 |
| 422 | 형식 오류 |
| 501 | 아직 구현하지 않음 |

## 현재 상태

스키마는 PostgreSQL 16에서 실행해 제약을 확인했다. API는 형식만 확정했고, `/healthz`를 제외한 경로는 501을 돌려준다. 토큰의 유효성 검사는 T-09(공개)와 T-02(내부)에서 구현한다.
