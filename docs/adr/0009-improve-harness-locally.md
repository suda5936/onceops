# ADR-0009: 하네스 개선은 로컬 Claude가 요청받을 때 한다

- 상태: 채택. [ADR-0008](0008-harness-automation-limits.md)을 대체한다
- 날짜: 2026-12-22

## 맥락

ADR-0008은 매주 GitHub Actions에서 Claude를 실행하기로 했다. 그러려면 Claude 토큰을 GitHub에 등록하고 Actions에 PR 생성 권한을 줘야 한다. 사람이 보지 않는 실행이라 권한 분리, 변경 범위 검사, 처리 기록을 모두 코드로 만들어야 했다. 그러고도 `AGENTS.md`와 스킬은 제안만 할 수 있었다. 혼자 개발하는 지금은 매주 처리할 만큼 교훈이 쌓이지 않는다.

## 결정

- **수집은 GitHub Actions에 남긴다.** LLM 없이 하고 협력자의 글만 모은다. 포크 PR에서는 외부인이 정할 수 있는 이름을 빼고 링크만 남긴다.
- **개선은 사용자가 요청할 때 로컬 Claude가 `gh`로 모인 내용을 읽어 한다.** GitHub Actions에서는 Claude를 실행하지 않는다.
- 고치기 전에 무엇을 왜 바꿀지 사용자에게 확인받는다. PR은 reviewer가 검토하고 사람이 병합한다.
- 동결 기간은 `harness/lessons.md`에 적고 스킬이 확인한다.

## 결과

- 등록할 비밀값이 없고, 할 일이 없을 때 토큰을 쓰지 않는다.
- `AGENTS.md`, 훅, 스킬도 같은 절차로 고칠 수 있다.
- 사용자가 요청하지 않으면 교훈이 쌓이기만 한다.
- 동결 기간과 변경 범위를 코드로 막지 않는다. 사용자의 확인과 PR 검토에 의존한다.

## 검토한 대안

- **GitHub Actions에서 매주 실행**: ADR-0008의 방식이다. 만들었지만 실행하지 않고 지웠다.
- **수집도 로컬에서 하기**: 요청할 때마다 모든 PR을 다시 읽어야 해 토큰이 들고, 외부인의 댓글을 코드로 걸러낼 수 없다.

## 관련

[HARNESS 2장](../HARNESS.md), `.claude/skills/improve-harness/SKILL.md`, `harness/automation.py`, `.github/workflows/harness-collect.yaml`
