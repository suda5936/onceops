"""처음 보는 장애를 조사하는 그래프: 제안 → 관문 → 회복 확인 → 원복 후 재시도."""

from typing import Any, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph

from onceops.domain.models import (
    ActionRequest,
    Attempt,
    AttemptStatus,
    Incident,
    Recovery,
    RunResult,
    Usage,
)
from onceops.ports import ActionGateway, Investigator
from onceops.verifier import Verifier


class State(TypedDict):
    run_id: UUID
    incident: Incident
    request: ActionRequest | None
    attempts: list[Attempt]
    usage: Usage
    recovery: Recovery | None


class Explorer:
    def __init__(
        self,
        investigator: Investigator,
        gateway: ActionGateway,
        verifier: Verifier,
        *,
        max_attempts: int = 3,
    ) -> None:
        self._investigator = investigator
        self._gateway = gateway
        self._verifier = verifier
        self._max_attempts = max_attempts
        graph = StateGraph(State)
        graph.add_node("propose", self._propose)
        graph.add_node("submit", self._submit)  # RetryPolicy를 붙이지 않는다
        graph.add_node("verify", self._verify)
        graph.add_node("rollback", self._rollback)
        graph.add_edge(START, "propose")
        graph.add_conditional_edges("propose", lambda s: "submit" if s["request"] else END)
        graph.add_conditional_edges("submit", self._after_submit)
        graph.add_conditional_edges("verify", self._after_verify)
        graph.add_conditional_edges("rollback", self._after_rollback)
        self._graph = graph.compile()

    def run(self, run_id: UUID, incident: Incident) -> RunResult:
        final = self._graph.invoke(
            State(
                run_id=run_id,
                incident=incident,
                request=None,
                attempts=[],
                usage=Usage(),
                recovery=None,
            )
        )
        return RunResult(
            recovery=final["recovery"], attempts=final["attempts"], usage=final["usage"]
        )

    def _propose(self, state: State) -> dict[str, Any]:
        request, usage = self._investigator.propose(
            state["run_id"], state["incident"], state["attempts"]
        )
        return {"request": request, "usage": state["usage"] + usage}

    def _submit(self, state: State) -> dict[str, Any]:
        request = state["request"]
        assert request is not None
        attempt = self._gateway.submit(state["run_id"], len(state["attempts"]), request)
        # 이전 조치의 회복 결과가 이번 조치의 결과로 보이지 않게 비운다.
        return {"attempts": [*state["attempts"], attempt], "recovery": None}

    def _after_submit(self, state: State) -> str:
        # 관문에서 막힌 변경은 우회 방법을 찾게 하지 않고 사람에게 넘긴다.
        return "verify" if state["attempts"][-1].status is AttemptStatus.APPLIED else END

    def _verify(self, state: State) -> dict[str, Any]:
        return {"recovery": self._verifier.check(state["incident"])}

    def _after_verify(self, state: State) -> str:
        return END if state["recovery"] is Recovery.RECOVERED else "rollback"

    def _rollback(self, state: State) -> dict[str, Any]:
        undone = self._gateway.rollback(state["attempts"][-1].key)
        return {"attempts": [*state["attempts"][:-1], undone]}

    def _after_rollback(self, state: State) -> str:
        clean = state["attempts"][-1].status is AttemptStatus.ROLLED_BACK
        return "propose" if clean and len(state["attempts"]) < self._max_attempts else END
