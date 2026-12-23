# OnceOps (가칭)

한 번 해결한 쿠버네티스 장애를 검증된 워크플로로 저장해, 재발하면 LLM을 거의 쓰지 않고 자동 복구하는 플랫폼.

**현재 상태: 스켈레톤.** 핵심 판단 로직은 가짜 클러스터에서 동작한다. 실제 클러스터, LLM, DB 연결은 아직 없다.

```bash
make setup
make verify
```

| 문서 | 내용 |
|---|---|
| [SPEC](docs/SPEC.md) | 문제, 설계, 평가, 일정 |
| [SRS](docs/srs/SRS.md) | 요구사항과 구현 상태 |
| [아키텍처](docs/architecture/README.md) | 구조와 흐름 (SVG) |
| [ADR](docs/adr/README.md) | 주요 결정과 이유 |
| [모듈 설계](docs/design/README.md) | 모듈별 내부 설계 |
| [DB·API](docs/DB_API.md) | 스키마와 API |
| [하네스](docs/HARNESS.md) | 개발·실행·실험 하네스와 자가개선 |
| [연구 기여](docs/RESEARCH_CONTRIBUTIONS.md) | 주장, 필요한 증거, 보고서 구성 |
| [기여 안내](CONTRIBUTING.md) | 작업 목록, 담당, 진행 방식 |
| [작업 기록](tasks/README.md) | Claude가 한 작업의 계획과 결과 (영어) |

```text
src/onceops/
  domain/models.py   데이터 계약
  ports.py           구성요소 경계
  engine.py          장애 하나의 전체 흐름
  router.py          재사용할지 판단
  gateway/           클러스터를 바꾸는 유일한 통로
  graphs/            Explorer와 Executor (LangGraph)
  promotion.py       승격 루프
  adapters/          실제 구현 (미구현)
  api/               조회·승인 API (형식만)
  experiments/       실험 조합
```
