# Review the skeleton file by file before merging

- **Task**: requested by the user
- **Related**: every folder of the repository
- **Branch / PR**: `task/T-13-harness-automation`, [PR #1](https://github.com/suda5936/onceops/pull/1)

## Plan

Go through the repository in folder order, one file at a time. For each file, report the findings and every other file the change affects: why it must change, what, and how. Edit only what the user approved.

## Todo

- [ ] `.claude`
  - [x] `agents/reviewer.md`: review after the PR is opened, add the Karpathy principles, Opus 5.6 at high effort
  - [ ] `hooks/guard_cluster.py`
  - [ ] `skills/implement-task/SKILL.md`
  - [ ] `skills/improve-harness/SKILL.md`
  - [ ] `settings.json`
- [ ] `.github`
- [ ] `db`, `deploy`
- [ ] `docs`
- [ ] `harness`, `scenarios`
- [ ] `src`
- [ ] `tasks`, `tests`, `workflows`
- [ ] Files in the root folder

## Done when

- [ ] The user has gone through every file
- [ ] The reviewer has run once on PR #1 and its blocking problems are fixed
- [ ] `make verify-db` passes
