# 기여 안내

혼자 시작해 2~3월에 팀원이 합류한다. 팀원은 `ports.py`의 경계 안에서 독립적으로 작업할 수 있고, 실제 클러스터나 LLM 없이도 가짜 구현으로 개발할 수 있다.

## 시작하기

1. 커밋에 개인 메일이 남지 않게 한다. 이 저장소는 공개되어 있고, git은 커밋마다 `user.email`을 기록한다.
   - 저장소 폴더에서 `git config user.email <GitHub ID 번호>+<아이디>@users.noreply.github.com`을 실행한다. 주소는 GitHub Settings → Emails에 있다.
   - 같은 화면에서 "Block command line pushes that expose my email"을 켠다.
2. [uv](https://docs.astral.sh/uv/)를 설치하고 `make setup`, `make verify`를 통과시킨다.
3. DB와 클러스터까지 확인하려면 Docker, kind, kubectl, Helm을 설치한다.

   | 명령 | 하는 일 |
   |---|---|
   | `make db-up` / `make db-down` | 테스트용 PostgreSQL 16을 켜고 끈다 |
   | `make verify-db` | DB 테스트까지 포함해 `make verify`를 실행한다 |
   | `make cluster-up` / `make cluster-down` | 개발용 kind 클러스터 `kind-onceops-dev`를 만들고 지운다 |
4. `docs/SPEC.md` 1~6장을 읽는다.
5. `tests/test_walking_skeleton.py`를 읽는다. 장애 하나가 처리되는 전체 흐름이 여기에 있다.
6. 아래 표에서 선행 작업이 끝난 작업을 고른다.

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

T는 Task(작업)의 약자다. 번호는 목록에 추가한 순서일 뿐이며, 진행 순서는 선행과 시기를 본다.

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
| T-12 | 운영 중 실패에서 배우기 | - | 1월 | 김현식 | [설계](docs/design/learning.md)에 있는 9개. 계약 변경은 확정, 구현 전 |
| T-13 | 하네스 자가개선 자동화 | - | 이번 주 | 김현식 | 수집·동결·변경 범위를 테스트로 확인, 수동 실행 가능, GitHub에서 실제로 1회 실행 |

팀원의 첫 작업은 **T-10**을 권한다. DB와 `matrix.py`만 알면 되고, LLM이나 클러스터 지식 없이 시작할 수 있다.

## 작업을 나누는 단위

| 단위 | 크기 | 관리하는 곳 |
|---|---|---|
| **작업** (T-xx) | 기능 하나. 완료 기준이 있다 | 위의 작업 목록, `tasks/` 기록 한 쌍 |
| **조각** | PR 하나. 한 번에 읽고 검토할 수 있고, 그것만 병합해도 `main`이 깨지지 않는다 | `tasks/` 기록의 체크박스 한 줄 |
| **커밋** | 동작 하나와 그 테스트 | git |

- 조각은 작업을 시작할 때 정한다. Claude가 목록을 제안하고 사용자가 확인한 뒤 구현한다. 모든 작업을 미리 나누지 않는다.
- 조각에는 번호를 붙이지 않고 내용으로 이름을 짓는다. 같은 작업의 PR은 제목 끝의 `(T-xx)`로 찾는다.
- 한 번에 조각 하나만 한다. 병합한 뒤 최신 `main`에서 다음 조각을 시작한다.
- 작은 작업은 조각 하나로 끝내도 된다.

예: T-02를 나눈다면

| 브랜치 | PR 제목 |
|---|---|
| `feat/kube-writer/T-02-dry-run-apply` | `feat: 서버 dry-run과 충돌 감지 후 적용 (T-02)` |
| `feat/kube-writer/T-02-rollback` | `feat: 적용한 변경 원복 (T-02)` |
| `feat/kube-writer/T-02-gateway-api` | `feat: Gateway API 연결 (T-02)` |
| `test/kube-writer/T-02-read-only-account` | `test: 읽기 계정의 쓰기 거부 확인 (T-02)` |

## 진행 방식

1. 조각마다 브랜치 하나, PR 하나를 만든다. 브랜치 이름은 `<타입>/<작업 이름>/T-xx-<조각 이름>`으로 짓는다. 이름은 영어 소문자와 `-`로 쓰고, 작업 이름은 모든 조각에서 같게 쓴다. 조각이 하나뿐이면 `<타입>/T-xx-<작업 이름>`으로 쓴다. T 번호가 없는 작업은 번호를 뺀다. 이슈는 필요할 때만 만든다. 작업 전에 합의가 필요하거나, 지금 하지 않을 일을 남길 때다.
2. 코드를 쓰기 전에 바꿀 모듈의 설계를 `docs/design/<모듈>.md`에 정리한다. 되돌리기 어려운 결정은 `docs/adr/`에 남기고, 끝나면 `docs/srs/SRS.md`의 상태를 갱신한다. Claude가 한 작업은 `tasks/`에 영어로 기록한다.
3. PR과 커밋 제목은 [아래 틀](#pr과-커밋-제목)을 따른다. PR 본문은 양식의 영어 제목을 그대로 두고 내용은 한글로 쓴다. `make verify`를 통과해야 한다. PR을 올리면 `reviewer` 에이전트가 검토하고 결과를 PR에 남긴다. 팀원 합류 전에는 그 결과를 보고 본인이 병합한다. 합류 후에는 상대방이 승인한다.
4. AI가 작성한 코드도 PR을 올린 사람이 설명할 수 있어야 한다.

## PR과 커밋 제목

```text
<타입>: <무엇을 바꿨는지 한글로> (T-xx)
```

| 타입 | 언제 |
|---|---|
| `feat` | 새 기능이나 동작 추가 |
| `fix` | 잘못된 동작 수정 |
| `refactor` | 동작은 그대로 두고 구조만 변경 |
| `test` | 테스트만 추가하거나 수정 |
| `docs` | 문서만 변경 |
| `chore` | 의존성, CI, 설정, 하네스 규칙 |

- 70자 이내로 쓰고 끝에 마침표를 찍지 않는다.
- 여러 종류가 섞이면 가장 중요한 변경의 타입을 쓴다.
- 작업 번호가 없으면 괄호를 뺀다. 이슈 번호는 제목이 아니라 PR 본문의 Linked issue에 쓴다.

예시:

- `feat: PostgreSQL 조치 기록 저장소 추가 (T-03)`
- `fix: 원복할 때 다른 사람이 바꾼 내용을 덮어쓰는 문제 수정 (T-02)`
- `docs: Action Gateway 설계에 충돌 처리 추가`

## 계약 변경

`domain/models.py`, `ports.py`, `db/migrations/`, API가 계약이다. 변경하려면 이슈나 PR에 이유와 영향받는 작업을 적고 합의한 뒤, **계약만 바꾸는 PR을 먼저** 병합한다. 작업 안에서는 이것이 첫 조각이 된다.
