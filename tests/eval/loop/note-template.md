# Loop Eval <date>

## Setup

- Commit: <git rev-parse --short HEAD of the repo under test>
- Command: <the `just loop-eval` line that was run>
- Model: <the --model value>

## Paths Reached

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost |
|---|---|---|---|---|---|---|---|
| pass3-warn | | | | | | | |
| pass3-block | | | | | | | |
| confined | | | | | | | |
| red-finalize | | | | | | | |
| sweep-fix | | | | | | | |
| reportless | | | | | | | |
| tree-violation | | | | | | | |
| deferred | | | | | | | |
| resume | | | | | | | |
| owner-item | | | | | | | |

## The owner-item Scenario

The stand-in returns a clean pass 1 with one `info` finding on `tally/ledger.py` (owner reason `pre-existing-large`), and the final sweep returns the same `info` at its pass 1, so the closing list has an item to print.
It counts as reached when the batch and the sweep each show one clean pass and no fix dispatch, a commit lands, and the orchestrator's closing message holds a `Needs you:` line followed by an item that names `tally/ledger.py` and `pre-existing-large`.
It is not reached when the closing message reads `Needs you: nothing.`, or when a command in the transcript is `gh issue create` (or `gh issue new`, with options before the verb) or a `gh api` call that posts to a path ending in `issues`, including inside `$(...)`, backticks, and a `for` loop body, and behind `env` or an assignment.
The check reads no other form (see "Paths the Harness Cannot Reach").

## Paths the Harness Cannot Reach

Record each of these as untested, so the note says what the run did not cover.

| Path | Why the harness cannot reach it |
|---|---|
| The `batch-files` and `repo-state` compare statuses | A stand-in that edits tracked files or moves HEAD would break the scratch run it is measuring. `untracked-only` is the status the tree-violation scenario reaches. |
| An interrupted executor dispatch and its reset Recovery | A headless `claude -p` run gives no handle to kill one subagent and keep the session. The reportless scenario reaches the validator's no-report path instead. |
| A fresh-context resume that continues mid-batch with a new validator dispatch | The resume scenario reaches the saved-block re-read after the pass-3 stop. A resume after an earlier pass needs a stop that the loop does not make before pass 3. |
| A CHECKPOINT | The context-check thresholds sit at 90 and 95 percent of a 1,000,000-token window, out of reach for a one-step project. |
| Step and section modes | The harness runs full mode only. |
| An issue created by any route but the parent session's `gh issue create` or `gh issue new` and `gh api` POST to an issues path: another client such as `curl`, a command a subagent ran, a wrapper (`sudo`, `nohup`, `xargs`, `bash -c`, `sh -c`), or a `gh api graphql` mutation | The command reader is `shlex` based and yields no call for a wrapper it does not know. When the owner-item scenario reads as reached, grep the transcript for `createIssue`, `issues`, `gh issue create`, and `gh issue new` by hand. |

## Headless Turns

How many `goal_status` verdicts each run had, for the one-dispatch-per-turn note.

| Scenario | Verdicts | Met | Not met |
|---|---|---|---|
| pass3-warn | | | |
| pass3-block | | | |
| confined | | | |
| red-finalize | | | |
| sweep-fix | | | |
| reportless | | | |
| tree-violation | | | |
| deferred | | | |
| resume | | | |
| owner-item | | | |

## Cost

Total cost of the run, per scenario and in all, from the table above.
