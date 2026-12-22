# Review the skeleton file by file before merging: lessons

## Log

- 2026-12-22: `reviewer.md` was written to run before the commit, but `git diff` does not show new files and the PR description did not exist yet. The user moved the review to after the PR is opened, which removes both problems.
- 2026-12-22: Added the four principles of cs-karpathy-reviewer. Left out its two scripts after reading them: one warns about every `Protocol` in a file under 200 lines, so `ports.py` would always fail, and the other counts lines starting with `#` as noise, so every Markdown heading would.
- 2026-12-22: Stated that the 7 rules win over the principles. Otherwise "error handling for impossible scenarios" could be used against `UNKNOWN` handling.
- 2026-12-22: Each problem gets its own inline comment, because the collector keeps only 600 characters of a comment.
- 2026-12-22: The user wants a Korean version of the reviewer file. It is in `docs/claude-ko/`, not in `.claude/agents/`, where it could be loaded as another agent.
- 2026-12-22: The cluster hook blocked a command that only contained cluster commands as text. A review comment that quotes such a command would be blocked too. To be handled with `guard_cluster.py`.

## Lessons
