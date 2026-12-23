# OnceOps working rules

A platform that saves a solved k8s incident as a verified workflow and reuses it.

## Doc routing

**At the start of every task, go through this table and read each document the task touches before you change anything.** Do not rely on what you remember from an earlier session.

| When you need | Read |
|---|---|
| Task list (T-xx), completion criteria, git and PR rules | `CONTRIBUTING.md` |
| What to build (FR / NFR) and what is implemented | `docs/srs/SRS.md` |
| Problem, overall design, evaluation, schedule | `docs/SPEC.md` |
| Components and flows as diagrams | `docs/architecture/` |
| Design of one module | `docs/design/` |
| Why a choice was made | `docs/adr/` |
| Database schema and API contract | `docs/DB_API.md` |
| Development harness, self-improvement, freeze period | `docs/HARNESS.md` |
| Research claims and the evidence they need | `docs/RESEARCH_CONTRIBUTIONS.md` |
| What was done before and what is in progress | `tasks/` |
| Mistakes that keep coming back | `harness/lessons.md` |

Update a document in the same change that makes it wrong:
- `docs/srs/SRS.md`: requirement status.
- `docs/design/<module>.md`: one file per module, not per task. Write or update it before the code.
- `docs/adr/`: one file per decision that is hard to reverse. Do not rewrite an accepted one; add a new one that replaces it.
- `docs/architecture/`: diagrams, saved as SVG.

## Task records

Record every task that changes this repository in `tasks/active/`, in English. Create the record before the first edit, keep its log current, and fill in the lessons before you report the result. One task has one record, even when it takes several PRs. The format is in `tasks/README.md`.

## Pull request review

After you open any PR, with or without a T-xx number, have the `reviewer` agent review it right away.
- Give it the PR number and what the PR is for. Do not pass a model; its file sets the model and effort.
- It posts the result on the PR. Do not edit or soften what it reports.
- Read every comment it left and check it against the code. Fix what is valid, blocking or not, and push. When you disagree, reply with the reason and leave the thread open for the user.
- Confirm that each fix works with the example from the comment. Then reply in the thread, starting with `해결 (Claude):`, with what changed and the commit, and resolve the thread. Never resolve a thread you have not confirmed.
- Only when you fixed a problem that blocked the merge, continue the same reviewer, instead of starting a new one, to check the fixes once. Fixes for warnings need no second round. Report the result to the user.
- Never merge. The user does.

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

## Coding principles

From [karpathy-guidelines](https://github.com/multica-ai/andrej-karpathy-skills/blob/main/skills/karpathy-guidelines/SKILL.md) (MIT). They bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think before coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity first

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: every changed line should trace directly to the user's request.

### 4. Goal-driven execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## How to work
- Work in three units: a task (T-xx), a slice (one PR), and a commit (one behavior with its tests). A slice is small enough to review in one sitting and leaves `main` working when merged alone.
- When you start a T-xx task, propose its slices to the user and wait for confirmation before implementing. Do one slice at a time, from an up-to-date `main`.
- Name branches `<type>/<task-name>/T-xx-<slice-name>`, such as `feat/kube-writer/T-02-rollback`. Use the same task name for every slice. A task with one slice uses `<type>/T-xx-<task-name>`. Leave out `T-xx-` when the task has no number.
- Do not make improvements outside the slice; list them under "Remaining issues" in the PR and create an issue for each.
- `domain/models.py`, `ports.py`, `db/migrations/`, and the API are contracts. To change one, tell the user why and get confirmation before implementing.
- Do not edit a merged migration. Add a new file.
- Reproduce a bug with a failing test first.
- Have the `test-writer` agent write all test code. You write everything else. It does not see this conversation, so give it the behavior, the files, and the cases that must stay blocked. Do not pass a model; its file sets it.
- Add `--context kind-onceops-<name>` to every command that changes a cluster.
- Document only what is implemented. Call a plan a plan.
- When you leave a limit, always create an issue for it and link it from the document and the PR, unless a T-xx task already covers it or the user has decided to accept it. Never decide that yourself. Follow "이슈" in `CONTRIBUTING.md`: use the templates and the existing labels, and add `claude`. Propose a new label only when no existing one fits, and wait for confirmation. Do not create issues for anything else unless the user asks.

## Language
- Talk to the user in Korean.
- Write what people read in Korean: `docs/`, `README.md`, `CONTRIBUTING.md`, `harness/lessons.md`, issues, commit messages, code comments.
- Write what only Claude reads in English: this file, `.claude/`, `tasks/`, and prompts and messages addressed to Claude.
- `docs/claude-ko/` holds Korean translations of files in `.claude/` for the user. Follow the English original. When you change an original that has a translation, update the translation in the same commit.
- PR and commit titles follow `<type>: <summary in Korean> (T-xx)`. The types and rules are in `CONTRIBUTING.md` under "PR과 커밋 제목".
- In PRs, use the English headings from `.github/pull_request_template.md` and write the content in Korean.
