# SRS: OnceOps 소프트웨어 요구사항 명세

시스템이 **무엇을 만족해야 하는지**를 번호로 관리한다. 설계와 일정은 [SPEC](../SPEC.md), 결정 이유는 [ADR](../adr/README.md)에 있다.

- 기준일: 2026-12-22
- 요구사항의 상태가 바뀌는 작업은 이 문서도 함께 고친다.

## 1. 소개

### 1.1 목적과 범위

OnceOps는 한 번 해결한 쿠버네티스 장애를 검증된 워크플로로 저장하고, 재발하면 LLM을 거의 쓰지 않고 복구한다.

- **1차 범위**: k8s 설정 오류, 배포 직후 기동 실패
- **하지 않는 것**: 사용자 소스 코드 수정, 자원 문제(OOM, 스로틀링), 앱과 의존 서비스 장애, DB 데이터·Secret·RBAC·NetworkPolicy 변경

### 1.2 용어

| 용어 | 뜻 |
|---|---|
| 워크플로 | 증상, 적용 조건, 판별 검사, 조치, 회복 조건을 담은 데이터 |
| 판별 검사 | 증상은 같지만 원인이 다른 장애를 걸러내는 검사 |
| 관문 | 클러스터를 바꾸기 전에 모든 조치가 지나는 확인 3개 |
| 승격 | 해결 기록을 재현 검증해 재사용할 수 있는 워크플로로 등록하는 것 |
| 반례 | 증상은 비슷하지만 원인이 달라 실행하지 않아야 하는 사례 |
| 오적용 | 실제 원인과 다른 워크플로를 실행한 것 |
| 보류 | 확신할 수 없어 워크플로를 실행하지 않고 Explorer로 넘기는 것 |

### 1.3 상태 표기

| 상태 | 뜻 |
|---|---|
| **구현** | 코드가 있고 테스트로 확인했다. 클러스터가 필요한 것은 **가짜 클러스터**에서만 확인했다 |
| **일부** | 일부만 있거나 확인하지 못한 부분이 있다 |
| **계획** | 코드가 없다. 괄호는 담당 작업 번호다 |

## 2. 전체 설명

### 2.1 사용자

| 사용자 | 하는 일 |
|---|---|
| 클러스터 운영자 | 장애와 조치 결과를 보고, 막힌 조치를 승인하거나 거절한다 |
| 실험 담당자 | 조건별로 반복 실험하고 결과를 집계한다 |

### 2.2 제약

- 쓰기 권한은 Action Gateway만 가진다 ([ADR-0001](../adr/0001-single-write-path.md)).
- LLM이 만든 코드나 셸 명령을 실행하지 않는다 ([ADR-0003](../adr/0003-workflow-is-data.md)).
- 평가용 앱의 정보를 프롬프트, 워크플로, 재현 검증에 쓰지 않는다.
- 본실험 기간에는 프롬프트, 규칙, 하네스를 동결한다.

### 2.3 확인되지 않은 가정

- 10개 장애 유형이 현재 허용 목록 안에서 해결된다. T-00에서 확인한다.

## 3. 기능 요구사항

### 3.1 감지

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-101 | `no_ready_endpoints`, `restart_loop`, `not_starting` 세 증상을 감지한다 | 계획 (T-04) | - |
| FR-102 | 같은 대상의 같은 증상은 동시에 하나만 처리한다 | 일부 | DB 제약만 있고 테스트가 없다. 감지 쪽은 T-04 |

### 3.2 적용 판정

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-201 | 정확히 하나의 워크플로만 모든 조건을 통과했을 때 재사용한다 | 구현 | `test_reuses_when_exactly_one_matches`, `test_abstains_when_two_match` |
| FR-202 | 확인할 수 없는 후보가 있으면 보류한다 | 구현 | `test_abstains_when_cluster_cannot_be_read`, `test_abstains_when_another_candidate_is_uncertain` |
| FR-203 | 증상이 같아도 원인이 다르면 실행하지 않는다 | 구현 | `test_same_symptom_with_different_cause_is_not_reused` |
| FR-204 | `verified` 상태의 워크플로만 사용한다 | 일부 | `test_ignores_unverified`. 상태로 거르는 것은 저장소의 일이고 가짜 저장소로만 확인했다. 실제 저장소는 T-03 |
| FR-205 | 재사용으로 복구할 때 LLM을 호출하지 않는다 | 구현 | `test_first_time_explores_then_promotes_then_reuses_without_llm` |

### 3.3 탐색과 회복 확인

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-301 | 처음 보는 장애를 LLM으로 조사하고 구조화된 조치를 제안한다 | 일부 | 흐름은 정해진 답을 주는 가짜 LLM으로 확인. 실제 LLM은 T-05 |
| FR-302 | 회복하지 못한 조치는 원복한 뒤 다음 조치를 시도한다 | 구현 | `test_failed_attempt_is_rolled_back_before_next_proposal` |
| FR-303 | 장애 하나에 조치를 3회까지만 시도한다 | 일부 | 코드에 있으나 한도를 확인하는 테스트가 없다 |
| FR-304 | 재사용이 실패하면 원복하고 탐색으로 넘긴다 | 구현 | `test_reuse_failure_rolls_back_then_explores` |
| FR-305 | 회복은 API 호출 성공이 아니라 서비스 상태로 판정한다 | 일부 | `test_every_symptom_has_a_recovery_check`. 잠깐 회복한 경우는 T-04 |
| FR-306 | 회복, 회복 안 됨, 알 수 없음을 구분한다 | 계획 (T-12) | 형식만 있다. 조회하지 못하면 아직 회복 안 됨으로 처리한다 |

### 3.4 조치 실행

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-401 | 허용한 필드만 바꾸거나 만든다. 요청한 대상과 매니페스트가 다르거나 바뀌는 것이 없으면 막는다 | 일부 | 수정은 `test_blocked_changes_are_proposed_not_applied`, `test_allowed_changes_are_applied`로 확인. 생성 요청의 내용, `hostPort`, 변경 없는 요청은 T-14 |
| FR-402 | [SPEC 4.2](../SPEC.md#42-관문)에 따라 근거가 확인된 값만 적용한다 | 일부 | replica 0, probe 제거, 기록이 없는 이미지는 `test_blocked_changes_are_proposed_not_applied`로 확인. 나머지 규칙은 T-14 |
| FR-403 | ConfigMap은 같은 리소스에서 이전에 관측한 내용으로만 복원한다 | 일부 | `test_configmap_can_only_be_restored_from_observed_content`. 다른 네임스페이스의 내용과 `binaryData`는 T-14 |
| FR-404 | GitOps가 관리하는 리소스는 직접 바꾸지 않는다 | 일부 | `test_gitops_managed_resource_is_only_proposed`. Argo CD 2.x의 기본 레이블은 알아보지 못한다 ([#15](https://github.com/suda5936/onceops/issues/15)). 승인해도 실행하지 않게 관문 1로 옮기는 것은 T-14 |
| FR-405 | 관문에서 막히면 다른 방법을 시도하지 않고 사람에게 넘긴다 | 구현 | `test_blocked_change_is_handed_to_human_not_retried` |
| FR-406 | 같은 단계의 조치는 한 번만 실행하고, 재시작해도 같은 장애를 다시 처리하지 않는다 | 일부 | `test_same_step_is_executed_once`, `test_action_key_can_be_reserved_only_once`, `test_restart_after_write_does_not_write_again`. 재사용 도중 멈춘 경우는 T-03 |
| FR-407 | 적용이나 원복 도중에 멈춘 조치는 다시 실행하지 않고 결과를 모르는 상태로 남긴다 | 일부 | 적용은 `test_crash_after_write_is_not_executed_again`. 원복과 시간 초과는 T-02 |
| FR-408 | 원복할 때 그사이 다른 주체가 바꾼 내용을 덮어쓰지 않는다 | 구현 | `test_rollback_does_not_overwrite_someone_elses_change` |
| FR-409 | 위 요구사항을 실제 클러스터의 서버 dry-run으로 만족한다 | 계획 (T-02) | - |
| FR-410 | 사람이 승인한 조치는 관문 1과 3을 다시 통과하고, 막힌 뒤 리소스가 바뀌지 않았을 때만 한 번 실행한다 | 계획 (T-02) | API 형식만 있고 501을 돌려준다 |
| FR-411 | 결과를 모르는 조치는 사람이 반영 여부를 확정하고, 확정한 사람을 남긴다 | 계획 (T-02, T-09) | API 형식만 있고 501을 돌려준다 |

### 3.5 승격

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-501 | 회복을 확인한 실행만 승격한다 | 구현 | `test_unrecovered_run_cannot_be_promoted` |
| FR-502 | 원본, 변형, 반례를 모두 시험하고 전부 통과해야 등록한다 | 구현 | `test_missing_counterexample_is_not_a_pass` |
| FR-503 | 실패한 사례로 최대 3회 보강하고, 그래도 실패하면 `rejected`로 남긴다 | 구현 | `test_revises_with_counterexamples_up_to_three_times` |
| FR-504 | 실행 기록에서 워크플로 초안을 만든다 | 계획 (T-07) | - |
| FR-505 | 격리된 클러스터에 장애를 주입하고 초기화한다. 평가 앱을 쓰면 오류로 처리한다 | 계획 (T-08) | - |
| FR-506 | 사용할 수 있는 버전은 워크플로마다 하나다 | 구현 | `test_only_one_verified_version_and_counterexample_rule` |

### 3.6 운영 중 학습

모두 계획(T-12)이다. 계약의 형식만 있다. 완료 기준은 [설계 문서](../design/learning.md)에 있다.

| 번호 | 요구사항 |
|---|---|
| FR-601 | 탐색으로 해결하면 승격 작업을 하나 등록하고, 복구와 별도로 실행한다 |
| FR-602 | 조치를 실행했지만 회복하지 못한 워크플로 버전은 바로 중단한다 |
| FR-603 | 워크플로의 잘못이 아닌 경우에는 중단하지 않는다 |
| FR-604 | 새 버전은 이전 사례 전부와 새 사례를 통과해야 등록한다 |
| FR-605 | 학습을 끌 수 있다. 끄면 워크플로와 학습 작업이 바뀌지 않는다 |

### 3.7 사람의 결정

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-701 | 장애, 조치, 관문 결과, 워크플로를 조회한다 | 계획 (T-09) | 응답 형식만 있고 501을 돌려준다 |
| FR-702 | 막힌 조치를 승인하거나 거절한다 | 계획 (T-09) | 응답 형식만 있고 501을 돌려준다 |
| FR-703 | 검증된 워크플로의 사용을 바로 중단한다 | 계획 (T-09) | 응답 형식만 있고 501을 돌려준다 |
| FR-704 | 클러스터에 적용한 수정을 매니페스트 패치로 제안한다 | 계획 (담당 작업 없음) | DB 형식만 있다 |
| FR-705 | 원인이 소스 코드이면 원인과 근거를 보고한다 | 계획 (담당 작업 없음) | DB 형식만 있다 |

### 3.8 실험

| 번호 | 요구사항 | 상태 | 확인 방법 |
|---|---|---|---|
| FR-801 | 같은 설정에서 항상 같은 342개 조합을 만든다 | 구현 | `test_counts_match_spec` |
| FR-802 | 학습용 앱과 평가용 앱의 문제가 겹치지 않는다 | 구현 | `test_train_and_eval_do_not_overlap` |
| FR-803 | 중단된 실험을 이어서 실행한다 | 일부 | `test_expired_trial_is_picked_up_again`으로 DB 동작만 확인. 실행기는 T-10 |
| FR-804 | 설정만 바꿔 비교 조건 B0~B2를 실행한다 | 계획 (T-06) | - |
| FR-805 | 조건별 결과와 손익분기 재발 횟수를 집계한다 | 계획 (T-10) | - |

## 4. 외부 인터페이스

| 상대 | 방식 | 명세 | 상태 |
|---|---|---|---|
| 운영자, 대시보드 | HTTP, Bearer 토큰 | [openapi.json](../openapi.json) | 일부. `/healthz` 외에는 501 |
| OnceOps 내부 → Gateway | HTTP, Bearer 토큰 | [openapi-gateway.json](../openapi-gateway.json) | 일부. `/healthz` 외에는 501 |
| 대상 클러스터 | Kubernetes API | [rbac.yaml](../../deploy/rbac.yaml) | 계획 (T-01, T-02) |
| LLM | OpenAI 호환 API (vLLM) | `adapters/llm.py` | 계획 (T-05, T-07) |
| 저장소 | PostgreSQL 16 이상 | [DB_API](../DB_API.md) | 일부. 스키마는 확인, 연결 코드는 T-03 |

## 5. 비기능 요구사항

성능과 정확성의 목표치는 제안이며, 파일럿 결과를 보고 본실험 전에 확정한다.

| 번호 | 분류 | 요구사항 | 상태 |
|---|---|---|---|
| NFR-01 | 안전 | 탐색 쪽 계정으로는 클러스터에 쓸 수 없다 | 일부. RBAC 정의만 있고 실제 거부 확인은 T-02 |
| NFR-02 | 안전 | 오적용률 5% 이하, B2의 절반 이하 | 계획 (T-10으로 측정) |
| NFR-03 | 보안 | Secret 값을 로그, 실행 기록, 프롬프트에 남기지 않는다 | 일부. 두 계정 모두 Secret 권한이 없고, 변경 전후 상태는 Gateway 밖으로 나가지 않는다. 요청에 담긴 값의 가림은 T-02, 저장할 때 암호화는 T-03, 조사 기록과 프롬프트의 가림은 T-05 |
| NFR-04 | 보안 | `/healthz`를 제외한 API는 토큰을 요구한다 | 일부. 토큰이 있는지만 확인하고 유효성은 T-02, T-09 |
| NFR-05 | 비용 | 재발 처리 토큰을 B0보다 80% 이상 줄인다 | 계획 (T-10으로 측정) |
| NFR-06 | 성능 | 복구 시간을 B0보다 50% 이상 줄인다 | 계획 (T-10으로 측정) |
| NFR-07 | 정확성 | 해결률이 B0보다 5%p 넘게 낮아지지 않는다 | 계획 (T-10으로 측정) |
| NFR-08 | 추적성 | 모든 조치의 요청, 관문 결과, 변경 전후 상태를 남긴다. 요청과 변경 전후 상태는 암호화한다 | 일부. 기록 형식과 DB는 있고 저장은 T-03 |
| NFR-09 | 추적성 | 실행 기록을 지워도 토큰 사용량은 남는다 | 구현. `test_usage_survives_run_deletion` |
| NFR-10 | 재현성 | 모델, 양자화, vLLM·프롬프트 버전, SREGym 커밋을 실험마다 기록한다 | 일부. DB 형식만 있다 |
| NFR-11 | 설치 | 새 클러스터에 문서만 보고 설치할 수 있다 | 계획 (8월, G5) |

## 6. 담당 작업이 없는 요구사항

FR-704와 FR-705는 SPEC 4.1에 있지만 `CONTRIBUTING.md`의 작업 목록에 없다 ([#7](https://github.com/suda5936/onceops/issues/7)). FR-102와 FR-303은 이를 확인하는 테스트가 없다 ([#8](https://github.com/suda5936/onceops/issues/8)).
