# 아키텍처

구조와 흐름을 SVG로 저장한다. SVG 파일이 원본이며, 다른 문서는 이 파일을 링크한다. 실선 상자의 코드도 지금은 가짜 클러스터와 가짜 LLM으로만 확인했다.

## 시스템 구성과 권한 경계

![시스템 구성과 권한 경계](system-overview.svg)

결정 이유: [ADR-0001](../adr/0001-single-write-path.md)

## 장애 하나를 처리하는 흐름

![장애 하나를 처리하는 흐름](incident-flow.svg)

코드: `engine.py`, `graphs/executor.py`, `graphs/explorer.py`. 결정 이유: [ADR-0002](../adr/0002-no-automatic-retry.md), [ADR-0004](../adr/0004-abstain-when-unsure.md)

## 승격

![승격](promotion-loop.svg)

코드: `promotion.py`. 결정 이유: [ADR-0005](../adr/0005-replay-before-promotion.md)

## 개발 하네스 자가개선

![개발 하네스 자가개선](harness-automation.svg)

코드: `harness/automation.py`, `.github/workflows/harness-collect.yaml`, `.claude/skills/improve-harness/SKILL.md`. 결정 이유: [ADR-0009](../adr/0009-improve-harness-locally.md)

## 고치는 방법

- SVG를 직접 고친다. `zones`, `edges`, `nodes`, `labels` 그룹으로 나뉘어 있다.
- 구현하지 않은 구성요소는 점선(`todo`)으로 그린다. 구현하면 실선으로 바꾼다.
- 글꼴은 파일에 포함하지 않는다. 한글 글꼴이 없는 환경에서는 모양이 달라질 수 있다.
- 테이블 관계도는 [DB_API](../DB_API.md)에 있다.
