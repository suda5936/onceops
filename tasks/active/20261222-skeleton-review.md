# Review the skeleton file by file before merging

- **Task**: requested by the user
- **Related**: every folder of the repository
- **Branch / PR**: `task/T-13-harness-automation`, [PR #1](https://github.com/suda5936/onceops/pull/1)

## Plan

Go through the repository in folder order, one file at a time. For each file, report the findings and every other file the change affects: why it must change, what, and how. Edit only what the user approved.

## Todo

- [x] `.claude`
  - [x] `agents/reviewer.md`: review after the PR is opened, add the Karpathy principles, Opus 5.6 at high effort
  - [x] `hooks/guard_cluster.py`: reads commands the way the shell does, and allows only listed read commands without a context
  - [x] `skills/implement-task/SKILL.md`: task status in the task list, local commits per behavior, `make verify-db` for database changes
  - [x] `skills/improve-harness/SKILL.md`: skip clean reviews, allow `make fmt`, evaluation cases only for text changes, record what was applied or rejected
  - [x] `settings.json`: wider deny rules, block when the hook fails, cover the app's terminal tool
- [ ] `.github` (`harness-weekly.yaml` deleted)
- [ ] `db`, `deploy`
- [ ] `docs`
- [ ] `harness`, `scenarios`
- [ ] `src`
- [ ] `tasks`, `tests`, `workflows`
- [ ] Files in the root folder (`.gitignore` already done)

## Done when

- [ ] The user has gone through every file
- [ ] The reviewer has run once on PR #1 and its blocking problems are fixed. It ran three times; the fixes for its third run have not been reviewed yet
- [ ] `make verify-db` passes

## Log

- 2026-12-22: `reviewer.md` was written to run before the commit, but `git diff` does not show new files and the PR description did not exist yet. The user moved the review to after the PR is opened, which removes both problems.
- 2026-12-22: Added the four principles of cs-karpathy-reviewer. Left out its two scripts after reading them: one warns about every `Protocol` in a file under 200 lines, so `ports.py` would always fail, and the other counts lines starting with `#` as noise, so every Markdown heading would.
- 2026-12-22: Stated that the 7 rules win over the principles. Otherwise "error handling for impossible scenarios" could be used against `UNKNOWN` handling.
- 2026-12-22: Each problem gets its own inline comment, because the collector keeps only 600 characters of a comment.
- 2026-12-22: The user wants a Korean version of the reviewer file. It is in `docs/claude-ko/`, not in `.claude/agents/`, where it could be loaded as another agent.
- 2026-12-22: The cluster hook blocked a command that only contained cluster commands as text. A review comment that quotes such a command would be blocked too. To be handled with `guard_cluster.py`.
- 2026-12-22: The user asked that the reviewer not repeat what the implementing session and CI already check. It reads the CI result, never runs tests, and reports only behavior without a test. A second round continues the same reviewer and covers only the fixes.
- 2026-12-22: The user wants the skeleton review in one file, not a new pair of files for each step. Merged the todo and lessons files into this one.
- 2026-12-22: `guard_cluster.py` only searched for words. Of 46 command strings it judged 18 wrongly: 10 blocked although they were text or reads, 8 let through although they were writes. Added tests that failed on those 18, then replaced the hook. A list of read commands replaces the list of write commands, so an unknown subcommand is blocked.
- 2026-12-22: Walked `implement-task` through T-02 and T-03. The task list had no status, so a prerequisite could not be checked, and `make verify` passed T-03 with four database tests skipped. Fixed both.
- 2026-12-22: Commits no longer need a request. The old rule came from the first version of the skill, not from the user. Push and PR still need one.
- 2026-12-22: Ran the collector with the new reviewer output. A review that found nothing still started the weekly run, so every week with a PR would have cost tokens for no work. A review whose first line is `reviewer 자동 리뷰: PASS` is now skipped.
- 2026-12-22: The forced push rule matched only one spelling and missed the form this session uses, with `-c` options before the subcommand. Tried the new rules live in a throwaway repository: both spellings, a PR merge, a read of `~/.kube`, and a cluster write through the app's terminal tool were blocked. A normal push and `kubectl get` still work. Blocking on a failed hook follows the docs and was not tried.
- 2026-12-22: `main` has no protection on GitHub. Gave the user the steps, since repository settings are theirs to change.
- 2026-12-22: The user added `.env.example`. It has one variable name and no value. `.env.local` was not ignored by git; now it is.
- 2026-12-22: The user asked why the improvement needs GitHub Actions at all. It does not: one developer, few lessons, and a token to register. Local Claude now does it with `gh` when asked (ADR-0009). Removed the weekly workflow, about 400 lines of code and tests, and `.env.example`, whose only variable was that token.
- 2026-12-23: The user stopped the file by file review and asked for a check of everything done so far. Read all rules, skills, and documents again and compared them with the code. Cited tests and files all exist.
- 2026-12-23: The check found that the replaced hook judged 11 of 39 new strings wrongly. Three writes that the first hook blocked got through: a string run by `bash -lc`, `eval`, or `ssh`. Eight reads or texts were blocked, such as searching for the tool name. Ten new cases failed first, then the hook was fixed. All 85 strings from both rounds are now judged correctly.
- 2026-12-23: Models by role, chosen by the user: test code by the new `test-writer` (Sonnet 5.6, high), other code by the main session (Opus 5.6, high), review by `reviewer` (Opus 5.6, xhigh). In the desktop app the model menu decides the main session's model; `settings.json` covers the terminal.
- 2026-12-23: `test-writer` was not available right after its file was created, so a general agent with the same model and instructions wrote the hook tests. It became available later in the same session.
- 2026-12-23: The user set code search to Haiku 5.5. A project agent named `Explore` replaces the built-in one.
- 2026-12-23: One file per task instead of two, as the user had asked. Changed the guide and the template, and merged the three older pairs without changing their content.
- 2026-12-23: The reviewer's first run on PR #1: NEEDS WORK, 3 blocking problems and 5 warnings, posted as 8 inline comments. Reproduced every one that a test can show. All three blocking problems were commands the first hook blocked and the rewritten one missed.
- 2026-12-23: Rewrote the hook the other way round. It used to check only what it recognized as a command, so unknown forms passed. Now it removes only what is certainly text and checks the rest. Compared the first and the new hook on 100 command forms combined with writes, development writes, and reads, and on 24 forms of text: nothing missed, nothing blocked by mistake. The version before missed 84 of 516 writes.
- 2026-12-23: Tried `onFailure` in a separate project. A hook that crashes blocks the command with it and lets it run without it. A missing Python script blocks either way, because `python3` then exits with 2.
- 2026-12-23: FR-204 and FR-401 were marked as implemented but are only partly so. Creating a Service with `type: LoadBalancer` passes all gates. Not fixed here, because this PR changes no product code; it must be closed before T-02.
- 2026-12-23: Left for the user: whether the hook should also cover the `Monitor` tool, which runs shell commands too.
- 2026-12-23: The reviewer's second run: NEEDS WORK again, 2 blocking problems in the rewrite above, such as double quotes nested inside `"$(...)"`. So "nothing missed" was true only for the forms that were compared.
- 2026-12-23: Stopped patching and made the hook simpler: it no longer interprets quotes, so quotes cannot hide a command. Used a real bash as the reference instead of chosen examples: random commands ran in a temporary folder with fake cluster tools that only record their arguments. Of 4,846 commands in which a write really ran, the first hook missed 776, the version on the PR 407, and the new one none. The price is that some harmless text is blocked: 5 of the 309 commands used in this session.
- 2026-12-23: The user wants every remaining limit as an issue. Added issue templates based on the reference repository, the rule, and a table for the labels the user had made. Created issues 2 to 8 for the seven limits that no T-xx task covers, after confirming each one in the current code. T-02 now also depends on issue 2.
- 2026-12-23: Added the `Monitor` tool to the hook and saw it block a write. Committed the empty `.env.example`, as the user asked.
- 2026-12-23: The reviewer's third run, only on what changed since the first: NEEDS WORK, 2 blocking problems in the hook and 6 warnings. The hook took a command without a readable subcommand for a read, for example when a substitution stands before the verb. It now blocks what it cannot confirm. The random comparison had never produced such forms; after adding them, the pushed version missed 484 of 4,149 writes and the new one none, twice with different seeds.
- 2026-12-23: The issue rule differed between `AGENTS.md` and `CONTRIBUTING.md`, and allowed Claude to skip an issue by calling a limit accepted. Now only the user accepts a limit. Created issues 9 and 10 for the limits that had been skipped that way.
- 2026-12-23: The collector would have created a new label, `harness-lessons`, on its first run. By the user's decision it uses the existing `actor/onceops`, and the step that created the label is gone. The mark inside the comments keeps its name, because it is not a label.
- 2026-12-23: The user wants review comments closed out: check each one, fix, confirm, reply, resolve. Checked all 20 threads of PR #1 with every example they give. All were valid and already fixed. Added the steps to `AGENTS.md`. The collector skips the replies, or the first merge would have stored 20 of them as lessons.

## Lessons

- A list of what is forbidden misses new cases. A list of what is allowed does not. The Action Gateway already works this way.
- Commit only when the full check has passed. `make verify-db` failed on formatting once, and the commit still went out because the commands were joined with `;`.
- Ask first whether a task needs automation. Most of the code of the weekly run existed only because nobody was watching it.
- When replacing a guard, first check that it still blocks everything the old one blocked. The comparison in the first round only used strings chosen for the new hook.
- Compare old and new over combinations of forms, not over a list of examples. Two hand-picked lists passed while 84 writes got through.
- Do not imitate a parser with patterns. Either ignore the syntax and accept some false alarms, or ask the real program. The real bash found in 35 seconds what three rounds of reading and patching had missed.
- A random test only finds what its generator can write. When a review finds a new form, extend the generator first and check that it catches the old version.
