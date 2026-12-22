# OnceOps working rules

A platform that saves a solved k8s incident as a verified workflow and reuses it. Background is in `docs/SPEC.md`, the task list is in `CONTRIBUTING.md`.

## Commands
- `make verify`: must pass before you say anything is done
- `make verify-db`: the same plus the PostgreSQL tests. Needs `make db-up`
- `make fmt`: format and autofix
- `make openapi`: run after changing the API

## Never break these
1. Write to the cluster only through `gateway/service.py`. Do not put a write client in any other module.
2. Do not add automatic retries to action execution. This includes LangGraph `RetryPolicy` and Job retries. If the result is unknown, leave it as `applying`.
3. What cannot be confirmed is `UNKNOWN`. Do not turn it into failure or success.
4. Accept LLM output only as Pydantic models. Never run code or shell commands written by an LLM.
5. Do not write incident type names in `gateway/gates.py`. When you widen the allowed fields, also add tests for the cases that must stay blocked.
6. Do not put information about the evaluation apps (`social_network`, `astronomy_shop`) in prompts, workflows, or the Replay Lab.
7. Do not leave Secret values in logs, run records, or prompts.

## How to work
- Do one task number (T-xx) at a time. Do not make improvements outside its scope; list them under "Remaining issues" in the PR.
- `domain/models.py`, `ports.py`, `db/migrations/`, and the API are contracts. To change one, tell the user why and get confirmation before implementing.
- Do not edit a merged migration. Add a new file.
- Reproduce a bug with a failing test first.
- Add `--context kind-onceops-<name>` to every command that changes a cluster.
- Document only what is implemented. Call a plan a plan.

## Where documents go
- `docs/srs/`: requirements with IDs and status. Update the status when a task changes it.
- `docs/adr/`: one file per decision. Do not rewrite an accepted one; add a new one that replaces it.
- `docs/implementation/T-xx.md`: what a task will build, written before the code.
- `docs/architecture/`: diagrams, saved as SVG.

## Language
- Talk to the user in Korean.
- Write what people read in Korean: `docs/`, `README.md`, `CONTRIBUTING.md`, `harness/lessons.md`, issues, commit messages, code comments.
- Write what only Claude reads in English: this file, `.claude/`, and prompts and messages addressed to Claude.
- In PRs, use the English headings from `.github/pull_request_template.md` and write the content in Korean.
