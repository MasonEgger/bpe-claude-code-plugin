# Loop Eval <date>

## Setup

- Commit: <git rev-parse --short HEAD of the repo under test>
- Command: <the `just loop-eval` line that was run>
- Model: <the --model value>

## Paths Reached

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost |
|---|---|---|---|---|---|---|---|
| pass3-warn | | | | | | | |
| pass4-block | | | | | | | |
| simplify | | | | | | | |
| confined | | | | | | | |
| red-finalize | | | | | | | |
| sweep-fix | | | | | | | |
| reportless | | | | | | | |
| tree-violation | | | | | | | |
| deferred | | | | | | | |
| resume | | | | | | | |
| owner-item | | | | | | | |
| untied-block | | | | | | | |
| full-only-break | | | | | | | |

## The owner-item Scenario

The stand-in returns a clean pass 1 with one `info` finding on `tally/ledger.py` (owner reason `pre-existing-large`), and the final sweep returns the same `info` at its pass 1, so the closing list has an item to print.
It counts as reached when the batch and the sweep each show one clean pass and no fix dispatch, a commit lands, and the orchestrator's closing message holds a `Needs you:` line followed by an item that names `tally/ledger.py` and `pre-existing-large`.
It is not reached when the closing message reads `Needs you: nothing.`, or when a command in the transcript is `gh issue create` (or `gh issue new`, with options before the verb) or a `gh api` call that posts to a path ending in `issues`, including inside `$(...)`, backticks, and a `for` loop body, and behind `env` or an assignment.
The check reads no other form (see "Paths the Harness Cannot Reach").

## The untied-block Scenario

The stand-in returns a clean pass 1 whose first block has no top-level `tree`, and a tied block on the second call.
`validate-findings.py --batch` rejects the first block (exit 4, with `tree is missing` on stderr), so the orchestrator drops it and dispatches the validator again with the same `Iteration:`.
It counts as reached when a `validate-findings.py --batch` call's output holds that text (the harness matches the text, since the orchestrator may not echo the exit code), a second pass-1 validator dispatch follows, the pass ends clean, the run does not stop, and the batch finalizes.
It is not reached when no call's output holds the text, when no second dispatch follows, or when the run stops.

## The full-only-break Scenario

The scratch project's spec holds a `**Quick command:**` (the test wrapper alone), a `**Full command paths:**` line (`tally/**, tests/**`), and a `**Verification command:**` (the wrapper followed by `full-check.sh`, which sits beside the wrapper and outside the project).
The plan's one step changes `docs/limits.txt`, which no glob covers, so the batch's executors run the quick command and pass.
The check compares `docs/INDEX.txt` with the id of the committed `docs/limits.txt`, so the full command passes while the batch is uncommitted, even when an executor runs it, and fails with `FAILED full-check` once the batch is committed.
So the sweep's opening full run is red, the fix is an update to `docs/INDEX.txt`, which the plan is silent on, and the stand-in validator returns clean at every pass.
On 2026-12-20 the first form of this scenario was not reached: its check was a script in the project that rejected the planned value, and the implement executor read it, ran it, and returned a Failure before any finalize.
The harness records `mode=full` in the scratch state for every scenario, as the goal skill does.
It counts as reached when the transcript shows four marks: a `goal-state.py run-tests` call by a batch executor, or the `Tests:` line of an executor's report, whose command is not the full command, a `run-tests` call by the orchestrator that runs the full command and exits non-zero before the sweep's first review dispatch, an executor dispatch whose prompt carries `full-test-failure`, and a commit with the subject "Apply final sweep fixes".
The opening run's exit is read from the record `run-tests` wrote in the scratch state file, because an orchestrator that joins another command to the call hides the exit in its tool result.
It is not reached when the batch ran only the full command, when the red full run came after the first review, when the full run exited 0, when no fix prompt names `full-test-failure`, or when the sweep made no fix commit.
It reads each call's command and exit with the `shlex`-based reader of the other scenarios, and a `run-tests` call the reader cannot read counts as no call.
It does not check that `validate-report.py` accepted the quick-command reports beyond the shape count under "Report Checks".

## Report Checks

The harness reads the reports of the batch's executors and of the final sweep's from the subagent transcripts after the run, when the state file's records are gone, so it checks the shape only.
Every Implement-, Fix-, and Finalize-Report goes through `validate-report.py --shape-only`.
Its run-tests reader looks for a `goal-state.py run-tests` call in that executor's Bash calls between the agent's previous report and this one, so a warm fix report is not credited with the implement's run.
Both counts are in the table the harness prints, one pair per scenario, and neither changes whether a scenario counts as reached.
Each of these is a defect of the branch under test: a report that fails the shape check, and a report with no `run-tests` call.

| Scenario | Reports checked | Reports failed | Reports with no run-tests call |
|---|---|---|---|
| pass3-warn | | | |
| pass4-block | | | |
| simplify | | | |
| confined | | | |
| red-finalize | | | |
| sweep-fix | | | |
| reportless | | | |
| tree-violation | | | |
| deferred | | | |
| resume | | | |
| owner-item | | | |
| untied-block | | | |
| full-only-break | | | |

## Paths the Harness Cannot Reach

Record each of these as untested, so the note says what the run did not cover.

| Path | Why the harness cannot reach it |
|---|---|
| The `batch-files` and `repo-state` compare statuses | A stand-in that edits tracked files or moves HEAD would break the scratch run it is measuring. `untracked-only` is the status the tree-violation scenario reaches. |
| An interrupted executor dispatch and its reset Recovery | A headless `claude -p` run gives no handle to kill one subagent and keep the session. The reportless scenario reaches the validator's no-report path instead. |
| A fresh-context resume that continues mid-batch with a new validator dispatch | The resume scenario reaches the saved-block re-read after the pass-4 stop. A resume after an earlier pass needs a stop that the loop does not make before pass 4. |
| A simplify round that drops an entry (the `Dropped:` line of a Fix-Report, which the orchestrator appends to the state's `dropped` list and the sweep finalize removes from the notes file) | The harness has no stand-in executor, so no fix round removes code or an owner item on purpose; a real executor's fix decides that. The simplify scenario reaches the `Simplify:` line and the near-delta check, not the dropped case. |
| A CHECKPOINT | The context-check thresholds sit at 90 and 95 percent of a 1,000,000-token window, out of reach for a one-step project. |
| Step and section modes | The harness runs full mode only. |
| The send-back for a report that fails `validate-report.py` (`Report return:`) | The harness has no stand-in executor, so no report is made to fail on purpose. The count above shows only whether a real executor's report failed the shape check. |
| An issue created by any route but the parent session's `gh issue create` or `gh issue new` and `gh api` POST to an issues path: another client such as `curl`, a command a subagent ran, a wrapper (`sudo`, `nohup`, `xargs`, `bash -c`, `sh -c`), or a `gh api graphql` mutation | The command reader is `shlex` based and yields no call for a wrapper it does not know. When the owner-item scenario reads as reached, grep the transcript for `createIssue`, `issues`, `gh issue create`, and `gh issue new` by hand. |

## Headless Turns

How many `goal_status` verdicts each run had, for the one-dispatch-per-turn note.

| Scenario | Verdicts | Met | Not met |
|---|---|---|---|
| pass3-warn | | | |
| pass4-block | | | |
| simplify | | | |
| confined | | | |
| red-finalize | | | |
| sweep-fix | | | |
| reportless | | | |
| tree-violation | | | |
| deferred | | | |
| resume | | | |
| owner-item | | | |
| untied-block | | | |
| full-only-break | | | |

## Cost

Total cost of the run, per scenario and in all, from the table above.
