# T-13: automate harness self-improvement

- **Task**: T-13
- **Related**: ADR-0009 (replaces ADR-0008), `docs/HARNESS.md` section 2, `docs/architecture/harness-automation.svg`
- **Branch / PR**: `task/T-13-harness-automation`, [PR #1](https://github.com/suda5936/onceops/pull/1); `fix/harness-automation/T-13-collect-trigger`

## Plan

Collect reviews and CI failures into an issue without an LLM. Once a week let Claude propose a change, in a job that cannot write to the repository. A separate job without an LLM checks the allowed paths and opens the PR. A person merges.

**Changed on 2026-12-22**: the user moved the improvement step from GitHub Actions to local Claude, on request. The weekly workflow and `prepare`, `check`, `finish` were removed before they ever ran. Only the collection stays.

## Todo

- [x] `collect`, `prepare`, `check`, `finish` → verify: tests (files: `harness/automation.py`, `tests/test_harness_automation.py`)
- [x] Workflows with separate permissions per job (files: `.github/workflows/harness-collect.yaml`, `harness-weekly.yaml`)
- [x] Review by the `reviewer` agent → verify: its 5 blocking findings reproduced as failing tests, then fixed
- [ ] Second review after those fixes. Not done; stated in the PR

## Done when

- [x] Collection, freeze period, and allowed paths are covered by tests
- [x] `make verify-db` passes (99 tests)
- [x] Collection starts when a PR is merged → verify: the push run after PR #11 was merged
- [x] One real collection on GitHub. The first try, after PR #1, did not start; PR #11 was collected into issue #12

## Log

- 2026-12-22: CI runs that failed without any job (`startup_failure`) were not collected. Reproduced with a test, then fixed.
- 2026-12-22: The reviewer found 5 blocking problems: a lost proposal, text injected by outsiders through fork PRs, a bypass with duplicate YAML keys in `evals.yaml`, a weakened `AGENTS.md`, and manual runs from a branch other than `main`. All reproduced with failing tests, then fixed.
- 2026-12-22: Decided that the automatic PR may not touch `AGENTS.md`, hooks, or skills. One sentence can create an exception, and code cannot tell whether a rule became weaker.
- 2026-12-22: PRs created with `GITHUB_TOKEN` wait for a person to approve their CI run. Documented in `docs/HARNESS.md`.
- 2026-12-23: PR #1 was merged and the collection ended with `startup_failure`. GitHub blocks `pull_request_target` on public repositories by default. The workflow now runs on a push to `main` and looks up the pull request of the commit. This also needs no trust in an event that outsiders can trigger. Checked by reading: the merge commit of PR #1 leads to PR 1, a commit without a PR to none.
- 2026-12-23: The user does not want the collection started by hand, so PR #1 has not been collected.
- 2026-12-23: Review of PR #11: PASS WITH WARNINGS, two findings, both valid. A push without a known pull request now says so instead of ending silently, and the document names the commit message marks that keep the workflow from starting. CI had already started on the push of PR #1's merge commit, so the new trigger works in this repository.
- 2026-12-23: The second review round is now only for fixes of blocking problems, as the user had first agreed. `AGENTS.md` asked for it every time, so a ten-line fix of two warnings was reviewed again.
- 2026-12-23: Merging PR #11 started the collection by itself. The log says "PR 11: 이슈 12에 3개 기록", and issue #12 holds the three entries. PR #1 is in the same issue from a manual run. T-13 is marked done in `CONTRIBUTING.md` in the contract review PR, at the user's request.

## Lessons

- In a public repository, treat every name an outsider can choose (PR title, file name, CI job name) as input to the LLM.
- Enforce limits on the LLM in code that runs after it, not in the prompt.
- Before relying on a GitHub event, read its limits for a public repository. This workflow could not be tried before the merge, so nobody noticed that it would never start.
