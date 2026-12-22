# Task records

What Claude did in each task, and why. The directory listing is the index.

- **When**: every task that changes this repository. Create the record before the first edit. Questions and read-only investigation need none. A follow-up on the same work goes into the existing record, not a new one.
- **One record per task (T-xx)**, not per PR. The todo list has one line per slice, and each slice is one PR. Tick a slice when its PR is merged, so the list shows how far the task is.
- **Two files per task**, so the plan and what actually happened stay apart. Copy both from `templates/`.
  - `YYYYMMDD-<slug>-todo.md`: what to do. Plan, todo list, done-when.
  - `YYYYMMDD-<slug>-lessons.md`: what happened. Dated log, then lessons.
- **Size**: match the work. A small fix needs one or two lines per section.
- **Layout**: `active/` until every slice is merged, then `archive/`. When you start a new task, move the finished pairs with `git mv`.
- **Truth**: tick any other item only after checking it. Leave what was not done or not verified unticked, and say why.
- **Language**: English.
- **Public repository**: no secrets, no email addresses or other personal details.

Where other things go:
- How a module works belongs in `docs/design/`, a decision that is hard to reverse in `docs/adr/`. Link to them from here instead of repeating them.
- A mistake that came back goes into `harness/lessons.md` as well, in Korean. `improve-harness` reads that file, not this folder.
- The weekly `improve-harness` run does not write here. Its PR description is the record.
