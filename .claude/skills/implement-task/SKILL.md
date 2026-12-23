---
name: implement-task
description: Implements one task (T-xx) from CONTRIBUTING.md, one slice (PR) at a time. Use when the user asks by task number, such as "T-03 해줘".
---
## Start or resume the task

1. Read the task's scope, prerequisites, and completion criteria in `CONTRIBUTING.md`. If the status of a prerequisite is not "완료", or an issue listed there is still open, stop and say so.
2. Go through "Doc routing" in `AGENTS.md` and read what the task touches, including the related ports (`ports.py`) and fakes (`tests/fakes.py`).
3. If `tasks/active/` already has a record of this task, continue with its first unticked slice. First find the merged PRs with `gh pr list --state merged --search "T-xx in:title"`, tick their slices, and add the links.
4. Otherwise create the record as described in `tasks/README.md`. Put the completion criteria under "Done when" and split the task into slices. Every criterion must be covered by a slice. If a contract must change, make that the first slice.
5. Show the user the slices in Korean and wait for confirmation before implementing. Ask about a contract change here.

## Implement one slice

6. Create a branch named `<type>/<task-name>/T-xx-<slice-name>` from an up-to-date `main`. If the previous slice is not merged yet, stop and say so. On the first slice, set the task's status in `CONTRIBUTING.md` to "진행 중".
7. Write or update `docs/design/<module>.md` for each module you will change. Copy `docs/design/TEMPLATE.md` for a new one, and write it in Korean.
8. Have the `test-writer` agent turn one behavior of the slice into failing tests. The fake and the real implementation must pass the same tests. Check that they fail because the behavior is missing.
9. Write the simplest implementation that passes. If the slice grows beyond what was planned, stop and propose a new split.
10. Run `make fmt`, then make `make verify` pass. Use `make verify-db` when you change `db/` or `adapters/postgres.py`. A new test that was skipped does not count as passed.
11. Commit that behavior with its tests on the branch. You do not need to ask. Never commit while a check fails. Repeat from step 8 for the next behavior.
12. Update the requirement status in `docs/srs/SRS.md` and the status in the design document. If you made a decision that is hard to reverse, add an ADR in `docs/adr/`. On the last slice, set the task's status in `CONTRIBUTING.md` to "완료".
13. If you fixed the same mistake repeatedly, add one line with evidence to `harness/lessons.md`.
14. Update the log and lessons in the task record and commit the documents. Create an issue for every limit you leave, as described in `AGENTS.md`. Report what this slice does and the remaining issues. Push and open the PR only when the user asks.

## After the PR is opened

15. Follow "Pull request review" in `AGENTS.md`. Tell the reviewer which slice this is.
16. Report the review result and which slices are left. Then stop. Do not start the next slice on your own.
