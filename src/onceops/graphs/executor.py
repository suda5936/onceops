"""검증된 워크플로를 실행하는 공용 그래프. LLM을 호출하지 않는다."""

from typing import Any, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph

from onceops.checks import _Missing
from onceops.domain.models import (
    Attempt,
    AttemptStatus,
    Incident,
    PatchField,
    Recovery,
    Ref,
    RunResult,
    Workflow,
)
from onceops.ports import ActionGateway, ClusterReader
from onceops.resolvers import RESOLVERS
from onceops.verifier import Verifier


class State(TypedDict):
    run_id: UUID
    incident: Incident
    workflow: Workflow
    requests: list[PatchField]
    attempts: list[Attempt]
    recovery: Recovery | None


class WorkflowExecutor:
    def __init__(self, reader: ClusterReader, gateway: ActionGateway, verifier: Verifier) -> None:
        self._reader = reader
        self._gateway = gateway
        self._verifier = verifier
        graph = StateGraph(State)
        graph.add_node("resolve", self._resolve)
        graph.add_node("submit", self._submit)  # RetryPolicy를 붙이지 않는다
        graph.add_node("verify", self._verify)
        graph.add_node("rollback", self._rollback)
        graph.add_edge(START, "resolve")
        graph.add_conditional_edges("resolve", lambda s: "submit" if s["requests"] else END)
        graph.add_conditional_edges(
            "submit",
            lambda s: (
                "verify"
                if all(a.status is AttemptStatus.APPLIED for a in s["attempts"])
                else "rollback"
            ),
        )
        graph.add_conditional_edges("verify", self._after_verify)
        graph.add_edge("rollback", END)
        self._graph = graph.compile()

    def run(self, run_id: UUID, incident: Incident, workflow: Workflow) -> RunResult:
        final = self._graph.invoke(
            State(
                run_id=run_id,
                incident=incident,
                workflow=workflow,
                requests=[],
                attempts=[],
                recovery=None,
            )
        )
        return RunResult(recovery=final["recovery"], attempts=final["attempts"])

    def _resolve(self, state: State) -> dict[str, Any]:
        bindings = state["incident"].bindings
        requests: list[PatchField] = []
        for action in state["workflow"].actions:
            resolver = RESOLVERS.get(action.value_from)
            value = resolver(self._reader, bindings) if resolver else None
            if value is None or isinstance(value, _Missing):
                return {"requests": []}
            requests.append(
                PatchField(
                    ref=Ref(
                        kind=action.kind,
                        namespace=bindings["namespace"],
                        name=action.name.format_map(bindings),
                    ),
                    path=action.path,
                    value=value,
                )
            )
        return {"requests": requests}

    def _submit(self, state: State) -> dict[str, Any]:
        attempts: list[Attempt] = []
        for seq, request in enumerate(state["requests"]):
            attempts.append(self._gateway.submit(state["run_id"], seq, request))
            if attempts[-1].status is not AttemptStatus.APPLIED:
                break
        return {"attempts": attempts}

    def _verify(self, state: State) -> dict[str, Any]:
        checks = state["workflow"].postconditions
        return {"recovery": self._verifier.check(state["incident"], checks)}

    def _after_verify(self, state: State) -> str:
        return END if state["recovery"] is Recovery.RECOVERED else "rollback"

    def _rollback(self, state: State) -> dict[str, Any]:
        undone = [self._gateway.rollback(a.key) for a in reversed(state["attempts"])]
        return {"attempts": undone[::-1]}
