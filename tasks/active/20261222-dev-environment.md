# Development environment and first commit

- **Task**: section 0 of the user's handoff document, then the environment setup the user asked for
- **Related**: `CONTRIBUTING.md` (시작하기), `Makefile`
- **Branch / PR**: first commit on `main`; the rest on `task/T-13-harness-automation`, [PR #1](https://github.com/suda5936/onceops/pull/1)

## Plan

Connect the existing skeleton to GitHub, then make the database tests and a kind cluster runnable on this laptop. Do not start any product code.

## Todo

- [x] Initialise git, connect the remote, push the first commit → verify: `make verify` matches the expected baseline
- [x] Keep the personal email out of commits → verify: `git log --format=%ae` shows only the noreply address
- [x] Install uv, kubectl, helm, kind, gh, Docker (each approved by the user) → verify: versions print
- [x] Add `db-up`, `db-down`, `verify-db`, `cluster-up`, `cluster-down` (files: `Makefile`, `CONTRIBUTING.md`)
- [x] Settle the T-12 contract changes with the user and write them down → now in `docs/design/learning.md`

## Done when

- [x] `make verify-db` passes against PostgreSQL 16
- [x] The kind cluster `onceops-dev` is Ready
- [ ] Docker works without `su` in a normal shell. Needs the user to log out and in again

## Log

- 2026-12-22: Commits must not expose a personal email. Set a noreply address in the repository's own git config and documented the setting in `CONTRIBUTING.md`.
- 2026-12-22: The new `docker` group did not apply to the running shell, so the database and the cluster were started from the app terminal, where the user typed the password.
- 2026-12-22: Checked on kind v1.37 that a Deployment with no ready replica has no `readyReplicas` field at all. The current recovery check returns `UNKNOWN` there. This led to `Probe.READY_REPLICAS` in the T-12 design.

## Lessons

- Check `git config user.email` before the first commit in a public repository.
- Look at a real API response before relying on a field. A missing field turns a check into `UNKNOWN`, not `FAIL`.
