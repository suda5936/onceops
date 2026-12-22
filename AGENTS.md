# OnceOps 작업 규칙

한 번 해결한 k8s 장애를 검증된 워크플로로 재사용하는 플랫폼. 배경은 `docs/SPEC.md`, 작업 목록은 `CONTRIBUTING.md`에 있다.

## 명령
- `make verify`: 완료를 말하기 전에 반드시 통과시킨다
- `make fmt`: 포맷과 자동 수정
- `make openapi`: API를 바꾼 뒤 실행

## 절대 어기지 않는 것
1. 클러스터 쓰기는 `gateway/service.py`를 통해서만 한다. 다른 모듈에 쓰기 클라이언트를 넣지 않는다.
2. 조치 실행에 자동 재시도를 붙이지 않는다. LangGraph `RetryPolicy`와 Job 재시도도 포함한다. 결과를 모르면 `applying`으로 남긴다.
3. 확인할 수 없는 것은 `UNKNOWN`이다. 실패나 성공으로 바꾸지 않는다.
4. LLM 출력은 Pydantic 모델로만 받는다. LLM이 만든 코드나 셸 명령을 실행하지 않는다.
5. `gateway/gates.py`에 장애 유형 이름을 쓰지 않는다. 허용 필드를 늘리면 막혀야 하는 경우의 테스트를 함께 추가한다.
6. 평가용 앱(`social_network`, `astronomy_shop`)의 정보를 프롬프트, 워크플로, Replay Lab에 넣지 않는다.
7. Secret 값을 로그, 실행 기록, 프롬프트에 남기지 않는다.

## 작업 방식
- 한 번에 작업 번호(T-xx) 하나만 한다. 범위 밖의 개선은 하지 않고 PR의 "남은 문제"에 적는다.
- `domain/models.py`, `ports.py`, `db/migrations/`, API는 계약이다. 바꿔야 하면 구현 전에 사용자에게 이유를 말하고 확인받는다.
- 이미 병합된 마이그레이션은 고치지 않고 새 파일을 추가한다.
- 버그는 실패하는 테스트로 먼저 재현한다.
- 클러스터를 바꾸는 명령에는 `--context kind-onceops-<이름>`을 붙인다.
- 문서에는 구현된 것만 적는다. 계획은 계획이라고 쓴다.
