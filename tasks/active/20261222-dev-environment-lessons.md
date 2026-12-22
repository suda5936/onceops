# Development environment and first commit: lessons

## Log

- 2026-12-22: Commits must not expose a personal email. Set a noreply address in the repository's own git config and documented the setting in `CONTRIBUTING.md`.
- 2026-12-22: The new `docker` group did not apply to the running shell, so the database and the cluster were started from the app terminal, where the user typed the password.
- 2026-12-22: Checked on kind v1.37 that a Deployment with no ready replica has no `readyReplicas` field at all. The current recovery check returns `UNKNOWN` there. This led to `Probe.READY_REPLICAS` in the T-12 design.

## Lessons

- Check `git config user.email` before the first commit in a public repository.
- Look at a real API response before relying on a field. A missing field turns a check into `UNKNOWN`, not `FAIL`.
