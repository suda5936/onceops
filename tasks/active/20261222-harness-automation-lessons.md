# T-13: automate harness self-improvement: lessons

## Log

- 2026-12-22: CI runs that failed without any job (`startup_failure`) were not collected. Reproduced with a test, then fixed.
- 2026-12-22: The reviewer found 5 blocking problems: a lost proposal, text injected by outsiders through fork PRs, a bypass with duplicate YAML keys in `evals.yaml`, a weakened `AGENTS.md`, and manual runs from a branch other than `main`. All reproduced with failing tests, then fixed.
- 2026-12-22: Decided that the automatic PR may not touch `AGENTS.md`, hooks, or skills. One sentence can create an exception, and code cannot tell whether a rule became weaker.
- 2026-12-22: PRs created with `GITHUB_TOKEN` wait for a person to approve their CI run. Documented in `docs/HARNESS.md`.

## Lessons

- In a public repository, treat every name an outsider can choose (PR title, file name, CI job name) as input to the LLM.
- Enforce limits on the LLM in code that runs after it, not in the prompt.
