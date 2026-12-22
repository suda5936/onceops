# PR format, document structure, and working rules: lessons

## Log

- 2026-12-22: The user did not like the first PR layout and chose Summary, Why, Linked issue, Contract changes, Verification, Remaining issues.
- 2026-12-22: Writing the SRS showed two requirements without a task (FR-704, FR-705) and two behaviors without a test (FR-102, FR-303). Reported in the PR, not fixed.
- 2026-12-22: Wrote design documents only for modules that already have code or an agreed design. The rest are written right before they are implemented.
- 2026-12-22: `AGENTS.md` grew from 38 to 121 lines because the user wanted the full coding principles. The 60-line limit in `improve-harness` would have made the next run cut rules, so it is now 150.
- 2026-12-22: "Record every task" in `AGENTS.md` would have made the weekly automatic run create files in `tasks/`, which the allowed-path check rejects. Excluded that run explicitly.
- 2026-12-22: One line in the first version of these records was wrong: it said the fake cluster always had `readyReplicas`. `tests/fakes.py` leaves it out when nothing is ready. Fixed before the commit.
- 2026-12-22: PR titles use the six types and the 70-character limit of the reference repository, with the task number in parentheses at the end. The commit title rule (`T-03: ...`) was left alone because the user asked only about PR titles.
- 2026-12-22: Commit titles now follow the PR title format too. Commits already pushed keep their old titles, because changing them needs a force push.
- 2026-12-22: The user finds bare T numbers confusing as tasks pile up. Added one line to the task list that explains them. Dropping them from titles was suggested first.
- 2026-12-22: The user pointed out that a task is too large to be one PR. Added slices. The task number stays in titles after all, because it is what groups the PRs of one task. It is dropped from branch names.
- 2026-12-22: The reviewer checked the completion criteria of the whole task, so it would have reported unfinished slices as problems. It now checks the slice, and the whole task only on the last one.
- 2026-12-22: The user wants the slice visible in the branch name. Branches are now `<type>/<task-name>/T-xx-<slice-name>`. The number went back in at the user's request.
- 2026-12-22: Checked how the reviewer starts, at the user's request, without changing it. Only `implement-task` starts it. No hook, setting, or CI job does, so the commits after `ca3c46b` were not reviewed by it.

## Lessons

- Check a record against the code as strictly as any other document. It was written from memory and one line was false.
- A new rule in `AGENTS.md` also applies to the automatic run. Check it against the paths that run may change.
