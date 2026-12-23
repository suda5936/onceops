# 하네스 설계

이름이 비슷한 세 가지를 구분한다.

| | 무엇 | 위치 |
|---|---|---|
| **개발 하네스** | Claude Code로 OnceOps를 안전하게 개발하는 규칙과 도구 | `AGENTS.md`, `.claude/`, `harness/`, `tasks/` |
| **실행 하네스** | OnceOps 안에서 LLM의 행동을 제한하는 구조 | `ports.py`, `gateway/`, `graphs/` |
| **실험 하네스** | 조건을 고정하고 반복 실행하는 도구 | `experiments/`, `scenarios/` |

## 1. 개발 하네스

```mermaid
flowchart LR
    T[작업의 조각 하나] --> I[구현<br/>메인 Claude]
    I --> V[make verify]
    V --> P[PR 생성]
    P --> R[검토<br/>reviewer]
    R -->|문제 있음| I
    R -->|통과| H[사람이 병합]
    H --> L[자동 수집<br/>리뷰·CI 실패]
    L --> M[improve-harness<br/>요청할 때]
    M -->|변경안| P
```

| 역할 | 맡는 쪽 | 모델 | effort |
|---|---|---|---|
| 구현, 설계, 문서 | 메인 Claude | Opus 5.6 | high |
| 테스트 코드 작성 | `test-writer` | Sonnet 5.6 | high |
| PR 검토 | `reviewer` | Opus 5.6 | xhigh |
| 코드 검색 | `Explore` | Haiku 5.5 | 세션을 따름 |

- 하위 에이전트의 모델은 `.claude/agents/`의 파일이 정한다. 메인 Claude의 모델은 앱에서는 모델 선택 메뉴가, 터미널에서는 `.claude/settings.json`이 정한다.
- 직무별 에이전트를 많이 두지 않는다. 혼자 개발하는 규모에서는 전달 비용이 더 크기 때문이다. 기존 회사형 하네스에서는 PM이 작업 번호를 넘기는 프로젝트 하나로 넣으면 된다.
- **test-writer**는 구현보다 먼저 실패하는 테스트를 쓴다. `tests/`만 고친다.
- **Explore**는 위치만 찾는다. 찾은 내용의 판단은 메인 Claude가 한다.
- **reviewer**는 구현한 맥락을 모르는 상태에서 검토해야 실수를 잘 찾기 때문에 나눴다. PR을 올리면 프로젝트 규칙과 Karpathy의 코딩 원칙 4개를 확인하고, 결과를 PR에 댓글로 남긴다. 이 댓글도 자가개선의 수집 대상이다. 고친 지적에는 답글을 달고 스레드를 resolve로 바꾼다. 문제가 없다는 결과(PASS)와 고쳤다는 답글은 모으지 않는다.
- `.claude/`의 원본은 영어다. 사람이 읽을 한글판은 `docs/claude-ko/`에 둔다: [reviewer](claude-ko/agents/reviewer.md), [test-writer](claude-ko/agents/test-writer.md), [Explore](claude-ko/agents/explore.md), [implement-task](claude-ko/skills/implement-task.md), [improve-harness](claude-ko/skills/improve-harness.md).
- 규칙은 가능한 한 강한 수단으로 지킨다.

| 강도 | 수단 | 현재 적용 |
|---|---|---|
| 강함 | 테스트, 타입, 린트 | 관문, 중복 실행 방지, 학습·평가 분리, DB와 모델의 값 일치 |
| 중간 | 훅 | 개발용이 아닌 클러스터 변경 차단. 훅이 고장 나도 막는다. 스크립트 파일이나 `make` 안의 명령은 보지 못한다 ([#10](https://github.com/suda5936/onceops/issues/10)) |
| 중간 | 권한 설정 (`.claude/settings.json`) | 강제 push, PR 병합, 비밀 파일 읽기 차단. 명령을 다르게 쓰면 빠져나갈 수 있다 |
| 약함 | 스킬, `AGENTS.md` 문장 | 작업 순서, 계약 변경 절차 |

## 2. 자가개선

Kelos의 `kelos-config-update`는 매일 PR 리뷰를 읽고 에이전트 지침을 고치는 PR을 만든다. 근거가 있는 변경만 하고 한 번뿐인 지적은 무시하는 점을 그대로 가져온다. 여기에 두 가지를 더한다.

| | Kelos | OnceOps |
|---|---|---|
| 근거 | 최근 PR 리뷰 | PR 리뷰, CI 실패, `lessons.md` |
| 바꾸는 곳 | 지침과 프롬프트 | 테스트 → 훅 → 스킬 → 지침 순서로 가장 강한 곳 |
| 효과 확인 | 프롬프트에 정해진 절차 없음 | 테스트·린트·훅은 변경 전 실패하고 변경 후 통과하는 테스트. 스킬·리뷰어·지침은 `evals.yaml` 사례를 사람이 실행 |
| 적용 | PR | PR. 사람이 병합 |

정해진 주기 없이 **요청할 때** 한다. 1인 개발에서는 하루나 한 주치 근거가 적고, Claude 사용량도 아껴야 한다. 결정 이유는 [ADR-0009](adr/0009-improve-harness-locally.md)에 있다.

### 진행

![개발 하네스 자가개선](architecture/harness-automation.svg)

| 단계 | 언제 | 하는 일 | 어디서 | LLM |
|---|---|---|---|---|
| 수집 | PR이 `main`에 병합될 때 자동으로 | 협력자의 리뷰와 CI 실패를 라벨이 `actor/onceops`인 이슈에 링크와 함께 남긴다 | GitHub Actions | 없음 |
| 개선 | "하네스 개선해줘"라고 요청할 때 | `improve-harness`로 모인 내용을 읽고, 무엇을 바꿀지 확인받은 뒤 고친다 | 로컬 Claude | 사용 |
| 검토와 병합 | PR을 올린 뒤 | reviewer가 검토하고 사람이 병합한다 | PR | 사용 |

- 수집은 `harness/automation.py`와 `.github/workflows/harness-collect.yaml`에 있다. `main`에 커밋이 들어오면 그 커밋을 들여온 PR을 찾아 모은다. 놓친 PR은 Actions 화면에서 번호를 넣어 직접 실행할 수 있다. 등록할 비밀값은 없다.
- 포크에서 온 PR은 협력자의 댓글과 링크만 모은다. 제목, 파일 이름, CI의 job 이름은 외부인이 정할 수 있기 때문이다.
- 강제 push로 사라진 커밋의 CI 실패와, 다시 실행해 성공한 실패는 모으지 못한다 ([#10](https://github.com/suda5936/onceops/issues/10)).
- 평가 사례(`evals.yaml`)는 사람이 새 세션에서 돌린다. 자동 실행기는 T-11이다.

### 제품에도 같은 구조를 쓴다

| 단계 | 개발 하네스 | OnceOps 제품 |
|---|---|---|
| 경험 | 리뷰에서 지적된 실수 | 해결한 장애의 실행 기록 |
| 변경안 | 규칙이나 테스트 | 워크플로 초안 |
| 검증 | 테스트 또는 `evals.yaml` 사례 | 원본·변형·반례 재현 |
| 실패하면 | 변경하지 않음 | 반례로 보강, 3회 실패 시 폐기 |
| 적용 | 사람이 병합 | 검증 통과 시 자동 등록 |

### 자가개선의 한계선

- 절대 규칙, 훅, reviewer, 평가 사례, 관문은 약하게 만들지 않는다. 필요해 보이면 이유만 보고한다.
- **본실험 기간(2027-07)에는 동결한다.** 실험 도중 프롬프트나 규칙이 바뀌면 조건 사이의 비교가 무효가 된다.

## 3. 실행 하네스

| LLM이 할 수 있는 것 | LLM이 할 수 없는 것 |
|---|---|
| 읽기 도구로 조사 | 클러스터에 직접 쓰기 |
| 허용된 종류의 조치 제안 | 셸이나 임의 코드 실행 |
| 미리 만든 검사의 조합 | 새 검사 코드 작성 |
| 등록된 resolver 이름 선택 | 새 resolver 작성 |

- **한도**: 장애당 조치 시도 3회. 도구 호출과 토큰 상한은 T-05에서 추가한다.
- **재시도**: 읽기는 재시도할 수 있지만 쓰기는 하지 않는다. Kelos는 실패한 에이전트 Job을 기본으로 한 번 더 실행하는데, 클러스터를 바꾸는 작업에서는 조치가 중복될 수 있다.
- **막힌 조치**: 관문에서 막히면 우회 방법을 찾게 하지 않고 사람에게 넘긴다.

## 4. 실험 하네스

- 조합(조건 × 문제 × 반복)은 항상 같은 순서로 생성된다. 현재 342개다.
- 각 trial은 기한이 있는 점유로 실행되어, 중단되면 다른 실행기가 이어받는다.
- 모델, 양자화, vLLM, 프롬프트, SREGym 커밋을 실험마다 기록한다.
- 학습 앱과 평가 앱의 분리는 테스트로 확인한다.

## 현재 상태

- 구현됨: 규칙, 훅과 훅 테스트, reviewer와 test-writer, 스킬 2개, CI 정의, 실행 하네스의 뼈대, 교훈 자동 수집(T-13)
- 확인함: Claude Code 세션에서 훅이 클러스터 변경 명령을 차단하고, 스킬 2개와 reviewer를 불러옴
- 미구현: `evals.yaml` 자동 실행기(T-11), 실험 실행기(T-10)
- 확인함: GitHub에서 CI 통과(PR #1)
- 확인함: reviewer가 PR #1을 검토해 문제마다 댓글을 남겼다
- 확인함: 오류로 죽는 훅은 `onFailure`가 있으면 명령을 막고, 없으면 통과시킨다 (Claude Code 2.1.345, 별도의 시험 프로젝트)
- 미확인: 교훈 수집은 아직 성공한 적이 없다. PR #1을 병합했을 때는 GitHub이 `pull_request_target`을 막아 시작하지 못했다. 시작 방식을 바꿨고 다음 병합에서 확인한다
