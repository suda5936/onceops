---
name: implement-task
description: Implements one task (T-xx) from CONTRIBUTING.md, one slice (PR) at a time. Use when the user asks by task number, such as "T-03 해줘".
---
## Start or resume the task

1. Read the task's scope, prerequisites, and completion criteria in `CONTRIBUTING.md`. If a prerequisite is not finished, stop and say so.
2. Go through "Doc routing" in `AGENTS.md` and read what the task touches, including the related ports (`ports.py`) and fakes (`tests/fakes.py`).
3. If `tasks/active/` already has a record of this task, continue with its first unticked slice. First tick the slices whose PR has been merged.
4. Otherwise create the record as described in `tasks/README.md`. Put the completion criteria under "Done when" and split the task into slices. Every criterion must be covered by a slice. If a contract must change, make that the first slice.
5. Show the user the slices in Korean and wait for confirmation before implementing. Ask about a contract change here.

## Implement one slice

6. Create a branch named `<type>/<task-name>/T-xx-<slice-name>` from an up-to-date `main`. If the previous slice is not merged yet, stop and say so.
7. Write or update `docs/design/<module>.md` for each module you will change. Copy `docs/design/TEMPLATE.md` for a new one, and write it in Korean.
8. Turn what the slice must do into failing tests. The fake and the real implementation must pass the same tests.
9. Write the simplest implementation that passes. Keep one behavior and its tests together, so that they become one commit.
10. Make `make verify` pass.
11. Have the `reviewer` agent review the change. Tell it which slice this is. Fix every problem that must block the merge.
12. Update the requirement status in `docs/srs/SRS.md` and the status in the design document. If you made a decision that is hard to reverse, add an ADR in `docs/adr/`.
13. If you fixed the same mistake repeatedly, add one line with evidence to `harness/lessons.md`.
14. Update the log and lessons in the task record. Report what this slice does, which slices are left, and the remaining issues. Then stop. Do not start the next slice on your own. Commit and push only when the user asks.
