# T-13: automate harness self-improvement

- **Task**: T-13
- **Related**: ADR-0009 (replaces ADR-0008), `docs/HARNESS.md` section 2, `docs/architecture/harness-automation.svg`
- **Branch / PR**: `task/T-13-harness-automation`, [PR #1](https://github.com/suda5936/onceops/pull/1)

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
- [ ] One real collection on GitHub. Possible only after a PR is merged
