# Settle the gates and the contracts before T-01, T-02, T-03

- **Task**: requested by the user, no T number
- **Related**: SPEC 4, 6, 12, `docs/design/action-gateway.md`, `docs/design/learning.md`, `docs/DB_API.md`, ADR-0001, 0002, 0004, issues 2 to 5
- **Branch**: `docs/gateway-contract-review`

## Plan

Nine items, one at a time: example, options, recommendation, affected files. Nothing is edited for an item before the user decides it. `gates.py` behavior, adapters, the engine, migrations, and T-12 are not implemented here.

## Slices

- [ ] All nine decisions in the documents and in `models.py` and `ports.py` → verify: `make verify`, no `[제안]` left in SPEC 4.2 and DB_API 3

## Items

- [x] 1. Allowlist and invariants
- [x] 2. Running a blocked action that a person approved
- [x] 3. Automatic execution without approval
- [x] 4. Read range of `ClusterReader`
- [x] 5. Record of an interrupted rollback
- [x] 6. Clearing an attempt left as `applying`
- [x] 7. Mismatches between the models and the database
- [x] 8. Secret values in the state before and after a change
- [x] 9. When the T-12 contract changes go in

## Done when

- [x] Every item has a decision; what is postponed has a reason and a T number or issue
- [x] SPEC 4.2, SPEC 12, and DB_API 3 match the decisions
- [x] New ADR for decisions that are hard to reverse; design documents and SRS updated
- [x] Prerequisites and completion criteria of T-01, T-02, T-03 match the decisions
- [x] `make verify` passes, and `make openapi` was run if the API changed

## Log

- 2026-12-23: Branched from `main` at `0d398d2`. Baseline `make verify`: 183 passed, 4 database tests skipped (no Docker access in this session).
- 2026-12-23: Reproduced the facts for items 1, 2 (read), 3, and 5 with a scratch script; checked 4 and 6 to 9 by reading the code. All still hold.
- 2026-12-23: Found more problems. Gates: a probe can carry any shell command, `hostPort` and an external probe host pass, Service ports can be emptied, a request that changes nothing is applied, the default label of Argo CD 2.x is not recognized. Elsewhere: an attempt that lost a conflict is `proposed` with all gates passed and no reason; a write the API server clearly refused stays `applying` and the exception stops the handling; undoing a created resource has no test and fails in the fake cluster; `runs.status` cannot say "unknown".
- 2026-12-23: Item 1 decided as recommended: only values with evidence run automatically. Implementation goes to the new task T-14, before T-02. Three limits that remain became issues 13, 14, and 15.
- 2026-12-23: Item 2 decided as recommended: the Gateway runs approved actions, and approval replaces only gate 2 (ADR-0011). This changed item 1 in two places: replicas moved to gate 2 so that a person can approve them, and the GitOps check moved to gate 1. T-02 now also needs T-03, because the Gateway reads the approval from the database, and T-09 needs T-02. `ActionLedger.update` is left for item 5.
- 2026-12-23: Item 3 decided: actions that pass all gates run without approval, within the range of item 1. No setting to switch a namespace to approval only.
- 2026-12-23: Item 4 decided: `list_resources` added and `count_pods` replaced by `list_pods`, which leaves out finished and terminating pods. Events, logs, PVCs, and ReplicaSets go to a separate port in T-05. `test-writer` updated the fake cluster.
- 2026-12-23: Items 5 and 6 decided (ADR-0012): new states `rolling_back` and `not_applied`, `ActionLedger.transition` instead of `update`, `rollback(key)`, and a person settles unknown results. Only the contracts and their callers changed; T-02 implements the behavior. The database constraint waits for T-03, and `test_schema.py` lists the two values that are missing until then. The engine now explores only when every attempt is `rolled_back`, which is the same behavior written as an allowlist.
- 2026-12-23: Item 7 decided: `run_id` is `uuid5(incident id, kind)`. Showed in the fake cluster that a random id writes twice after a crash and restart, and a computed one writes once. Added `IncidentStore`, `RunStore`, `ProposalStore`, `Incident.cluster`, and `run_id` in `Investigator.propose`. New finding: the decision API takes a `note` that has no column. T-03 wires the stores into the engine and adds `unknown`, `note`, and the item 5 values in migration 0002. If `RunStore.start` returns False, the run is not repeated and goes to a person.
- 2026-12-23: `test-writer` found that the reason given for item 7 was only partly true: after a crash during reuse, the restart takes the explore path, gets another `run_id`, and writes again. Reproduced it. The user decided to add `IncidentStore.begin`, which starts an incident only once. T-03 wires it into the engine.
- 2026-12-23: Item 8 decided (ADR-0013). Changing only a probe stored a password from `env`, and the Gateway also returned it to the explorer and the API. `Attempt` no longer carries the state; `AttemptRecord` does and stays inside the Gateway. T-03 encrypts it, T-02 writes the masked `diff`. New task T-15 collects known good images, env, and ConfigMaps (issue 3).
- 2026-12-23: Item 9 decided: all T-12 contract changes go in now, not only the four that T-03 touches (the user chose this over the recommendation). Details follow the recommendation: `crystallize` runs record their tokens in `RunStore` instead of `LearningQueue.add_usage`; migration 0002 belongs to T-03 and the learning tables to T-12; `rolling_back` and `not_applied` never disable a workflow; T-12 needs T-03. Types that the design only named had to be defined: `Learner`, `LearningClaim`, `LearningResult`. Unimplemented parts fail loudly (`NotImplementedError`) or stay `UNKNOWN`, so nothing is silently ignored. `Promoter` still saves the workflow itself; moving that into `LearningQueue.complete` is behavior and stays in T-12.
- 2026-12-23: T-13 marked done at the user's request, after checking that merging PR #11 started a real collection (issue 12).
- 2026-12-23: `make verify`: 215 passed, 4 database tests skipped. `make openapi` run. `gates.py` and the migrations are unchanged. Not run: `make verify-db` and anything on kind, because this session has no Docker access.
- 2026-12-23: Opened PR 16. The reviewer reported one blocking problem and nine warnings, all valid. Fixed without a contract change: the test for a lost `transition`, `recovery=None` recorded as `unknown`, FR-404 back to partial, and a check in T-05 and T-07 that `Incident.app` stays out of prompts. The other six change a contract or a decision and wait for the user: finding interrupted incidents, reading run steps, results of refused calls, values inside `Attempt.request`, a finished state for `crystallize` runs, and `observation` in the public API.
- 2026-12-23: Correction of item 7: the old code did not create a random `run_id`. It used the text `<incident id>-explore`, which was already the same after a restart but does not fit the uuid column `runs.id`. The experiment only showed why a new uuid per run would be wrong. The PR text said otherwise and was corrected.
- 2026-12-23: The user approved the six contract changes from the review as recommended: `IncidentStore.with_status`, `RunStore.steps`, `InvalidStateError` and the result of a refused approval, masking and encrypting `request` (T-02, T-03), `RunStatus.FINISHED`, and the public `observation` route.
- 2026-12-23: Second review: PASS WITH WARNINGS, no blocking problem, three new warnings. Fixed the order of `approve` in DB_API, so that a repeated call returns the stored result. The other two come from masking `request` and wait for the user: where the public API reads a masked `request`, and whether a person may approve a value they cannot see.
- 2026-12-23: The user decided both as recommended. Env values that differ from the known good record and ConfigMap content never observed move from gate 2 to gate 1, so nobody approves a value they cannot see (T-14). Migration 0002 gets `public_request` next to the encrypted `request` (T-03).

## Lessons

- A guard that was shown to work on one path was presented as if it covered all paths. Try every route through the engine before claiming that something never happens twice.
- pydantic's `ValidationError` is a `ValueError`. A test with `pytest.raises(ValueError)` kept passing after the model lost a field, because building the input raised instead of the code under test. Build inputs outside `raises`.
- When a PR says what the old code did wrong, read the old code again. A hypothetical from the design discussion was written down as an existing bug.
