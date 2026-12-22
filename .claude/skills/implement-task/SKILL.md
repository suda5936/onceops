---
name: implement-task
description: Implements one task (T-xx) from CONTRIBUTING.md. Use when the user asks by task number, such as "T-03 해줘".
---
1. Read the task's scope, prerequisites, and completion criteria in `CONTRIBUTING.md`. If a prerequisite is not finished, stop and say so.
2. Go through "Doc routing" in `AGENTS.md` and read what the task touches, including the related ports (`ports.py`) and fakes (`tests/fakes.py`). If a contract must change, get the user's confirmation here.
3. Create a branch named `task/T-xx-<summary>`, then a record in `tasks/active/` as described in `tasks/README.md`. Put the completion criteria under "Done when".
4. Write or update `docs/design/<module>.md` for each module you will change. Copy `docs/design/TEMPLATE.md` for a new one, and write it in Korean.
5. Turn the completion criteria into failing tests. The fake and the real implementation must pass the same tests.
6. Write the simplest implementation that passes.
7. Make `make verify` pass.
8. Have the `reviewer` agent review the change, and fix every problem that must block the merge.
9. Update the requirement status in `docs/srs/SRS.md` and the status in the design document. If you made a decision that is hard to reverse, add an ADR in `docs/adr/`.
10. If you fixed the same mistake repeatedly, add one line with evidence to `harness/lessons.md`.
11. Fill in the lessons in the task record. Report the result for each completion criterion and the remaining issues. Commit and push only when the user asks.
