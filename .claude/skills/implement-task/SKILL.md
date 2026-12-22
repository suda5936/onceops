---
name: implement-task
description: Implements one task (T-xx) from CONTRIBUTING.md. Use when the user asks by task number, such as "T-03 해줘".
---
1. Read the task's scope, prerequisites, and completion criteria in `CONTRIBUTING.md`. If a prerequisite is not finished, stop and say so.
2. Read `docs/implementation/T-xx.md`. If it does not exist, write it in Korean in the format described in `docs/implementation/README.md`.
3. Read the related ports (`ports.py`) and fakes (`tests/fakes.py`). If a contract must change, get the user's confirmation here.
4. Create a branch named `task/T-xx-<summary>`.
5. Turn the completion criteria into failing tests. The fake and the real implementation must pass the same tests.
6. Write the simplest implementation that passes.
7. Make `make verify` pass.
8. Have the `reviewer` agent review the change, and fix every problem that must block the merge.
9. Update the requirement status in `docs/srs/SRS.md`. If you made a decision that is hard to reverse, add an ADR in `docs/adr/`.
10. If you fixed the same mistake repeatedly, add one line with evidence to `harness/lessons.md`.
11. Report the result for each completion criterion and the remaining issues. Commit and push only when the user asks.
