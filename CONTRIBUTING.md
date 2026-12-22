# 기여 안내

혼자 시작해 2~3월에 팀원이 합류한다. 팀원은 `ports.py`의 경계 안에서 독립적으로 작업할 수 있고, 실제 클러스터나 LLM 없이도 가짜 구현으로 개발할 수 있다.

## 시작하기

1. `make setup`으로 의존성을 설치하고 `make verify`를 통과시킨다. DB 테스트는 `TEST_DATABASE_URL`이 있을 때만 실행된다.
2. `docs/SPEC.md` 1~6장을 읽는다.
3. `tests/test_walking_skeleton.py`를 읽는다. 장애 하나가 처리되는 전체 흐름이 여기에 있다.
4. 아래 표에서 선행 작업이 끝난 작업을 고른다.

## 담당 영역

| 영역 | 경로 | 담당 |
|---|---|---|
| 도메인·포트 (계약) | `domain/`, `ports.py` | 공동. 변경 시 두 사람 모두 승인 |
| 적용 판정, 그래프, 승격 루프 | `router.py`, `graphs/`, `promotion.py`, `engine.py` | 김현식 |
| Action Gateway | `gateway/`, `deploy/rbac.yaml` | 김현식 |
| LLM 연동 | `adapters/llm.py` | 김현식 |
| Replay Lab | `adapters/replay.py`, `scenarios/` | 팀원 |
| 실험 도구 | `experiments/` | 팀원 |
| 조회 API·대시보드 | `api/`, 이후 `web/` | 팀원 |

## 작업 목록

| 번호 | 내용 | 선행 | 시기 | 담당 | 완료 기준 |
|---|---|---|---|---|---|
| T-00 | SREGym 환경 확인과 모델 파일럿 | - | 1월 | 김현식 | 10개 유형의 재현 여부와 실제 증상을 표로 정리, `sregym_commit` 고정, 모델 후보별 학습 10문제 해결 수 |
| T-01 | `KubeReader` | - | 이번 주~1월 | 김현식 | kind에서 `FakeCluster`와 같은 계약 테스트 통과. 조회 실패와 "없음"을 구분 |
| T-02 | `KubeWriter`와 Gateway API | T-01 | 1월 | 김현식 | 서버 dry-run 사용, spec 비교로 충돌 감지, 원복, 읽기 계정으로 쓰기가 거부됨을 확인 |
| T-03 | PostgreSQL 저장소 | - | 1월 | 김현식 | 동시에 같은 key를 예약해도 한 번만 성공. 재시작 후 `applying` 유지 |
| T-04 | Detector와 안정화 시간 | T-01 | 2월 | 김현식 | 세 증상 감지, 같은 장애 중복 생성 없음, 잠깐 회복한 경우를 회복으로 보지 않음 |
| T-05 | `LlmInvestigator` | T-01, T-03 | 2월 | 김현식 | 도구 호출 상한, 모든 단계와 토큰 기록, 비밀값 가림 |
| T-06 | 비교 조건 B0~B2 | T-05 | 3월 | 김현식 | 설정만으로 조건 전환. 같은 모델·도구·관문 사용 |
| T-07 | `LlmCrystallizer` | T-05 | 4월 | 김현식 | 실행 기록에서 유효한 `Workflow` 생성, 실패 사례로 수정 |
| T-08 | `KindReplayLab` | T-00, T-01 | 3~4월 | **팀원** | 원본·변형·반례를 주입하고 초기화. 평가 앱 사용 시 오류 |
| T-09 | 조회·승인 API와 대시보드 | T-03 | 5월 이후 | **팀원** | 501 제거, OpenAPI와 응답 일치, 권한 확인 |
| T-10 | 실험 실행기 | T-00, T-03 | 3~4월 | **팀원** | 중단 후 이어서 실행, 만료된 trial 회수, 결과 집계 |
| T-11 | 하네스 평가 자동 실행 | - | 여유 시 | 미정 | `harness/evals.yaml`을 변경 전후로 실행하고 비교 |

팀원의 첫 작업은 **T-10**을 권한다. DB와 `matrix.py`만 알면 되고, LLM이나 클러스터 지식 없이 시작할 수 있다.

## 진행 방식

1. 작업마다 이슈 하나, 브랜치 하나(`task/T-03-postgres`), PR 하나를 만든다.
2. PR은 `make verify`를 통과해야 한다. 팀원 합류 전에는 `reviewer` 에이전트가 검토하고 본인이 병합한다. 합류 후에는 상대방이 승인한다.
3. 커밋 제목은 `T-03: PostgreSQL 원장 구현`처럼 쓴다.
4. AI가 작성한 코드도 PR을 올린 사람이 설명할 수 있어야 한다.

## 계약 변경

`domain/models.py`, `ports.py`, `db/migrations/`, API가 계약이다. 변경하려면 이슈에 이유와 영향받는 작업을 적고 합의한 뒤, **계약만 바꾸는 PR을 먼저** 병합한다.
