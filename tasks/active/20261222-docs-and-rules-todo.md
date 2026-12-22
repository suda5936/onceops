# PR format, document structure, and working rules

- **Task**: requested by the user in five rounds
- **Related**: `AGENTS.md`, `docs/design/README.md`, `docs/adr/README.md`, `docs/srs/SRS.md`
- **Branch / PR**: `task/T-13-harness-automation`, [PR #1](https://github.com/suda5936/onceops/pull/1)

## Plan

Round 1: English PR headings with Korean content, English for files only Claude reads, and folders for SRS, ADR, implementation documents, and SVG diagrams.

Round 2: follow the structure of [WOOWANGTHON_TEAM_18](https://github.com/woowangthon/WOOWANGTHON_TEAM_18). Module design documents replace the per-task implementation documents, and per-task notes move to `tasks/`. That repository records only work that spans several commits; the user wants every task recorded here.

Round 3: a PR title format based on the same repository: `<type>: <summary> (T-xx)`.

Round 4: commit titles use the same format as PR titles.

Round 5: three units of work. A task (T-xx) is split into slices, one PR each, and a slice into commits. Slices have no number.

## Todo

- [x] PR template, PR description, Claude-only files in English → verify: old and new rules compared line by line
- [x] `docs/srs`, `docs/adr`, `docs/architecture` → verify: links, cited test names, SVGs opened in a browser
- [x] `AGENTS.md`: doc routing, task records, Karpathy coding principles
- [x] `docs/implementation` → `docs/design`, one file per module → verify: each statement checked against the code
- [x] `tasks/` with templates and records for the work so far
- [x] Issues only when needed (files: `CONTRIBUTING.md`, `AGENTS.md`)
- [x] Skills, reviewer, and links follow the new structure
- [x] PR title format (files: `CONTRIBUTING.md`, `AGENTS.md`, PR template) → verify: PR #1 and the weekly automatic PR use it
- [x] Commit titles in the same format (files: `CONTRIBUTING.md`, `AGENTS.md`, `harness-weekly.yaml`)
- [x] Three units of work (files: `CONTRIBUTING.md`, `AGENTS.md`, `tasks/README.md`, todo template, `implement-task`, `reviewer`) → verify: no rule still says one PR per task

## Done when

- [x] No link points to a missing file or heading
- [x] `make verify-db` passes (99 tests)
- [x] PR #1 is updated
