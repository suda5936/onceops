# Task records

What Claude did in each task, and why. The directory listing is the index.

- **When**: every task that changes this repository. Create the record before the first edit. Questions and read-only investigation need none. A follow-up on the same work goes into the existing record, not a new one.
- **One file per task**, `YYYYMMDD-<slug>.md`, copied from `template.md`: the plan, the slices, done-when, a dated log, and lessons. Do not start a second file for the same task.
- **Not one per PR**: the record has one line per slice, and each slice is one PR. Tick a slice when its PR is merged, so the list shows how far the task is.
- **Size**: match the work. A small fix needs one or two lines per section.
- **Layout**: `active/` until every slice is merged, then `archive/`. When you start a new task, move the finished files with `git mv`.
- **Truth**: tick any other item only after checking it. Leave what was not done or not verified unticked, and say why.
- **Language**: English.
- **Public repository**: no secrets, no email addresses or other personal details.

Where other things go:
- How a module works belongs in `docs/design/`, a decision that is hard to reverse in `docs/adr/`. Link to them from here instead of repeating them.
- A mistake that came back goes into `harness/lessons.md` as well, in Korean. `improve-harness` reads that file, not this folder.
