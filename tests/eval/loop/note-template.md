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

## Paths the Harness Cannot Reach

Record each of these as untested, so the note says what the run did not cover.

| Path | Why the harness cannot reach it |
|---|---|
| The `batch-files` and `repo-state` compare statuses | A stand-in that edits tracked files or moves HEAD would break the scratch run it is measuring. `untracked-only` is the status the tree-violation scenario reaches. |
| An interrupted executor dispatch and its reset Recovery | A headless `claude -p` run gives no handle to kill one subagent and keep the session. The reportless scenario reaches the validator's no-report path instead. |
| A fresh-context resume that continues mid-batch with a new validator dispatch | The resume scenario reaches the saved-block re-read after the pass-3 stop. A resume after an earlier pass needs a stop that the loop does not make before pass 3. |
| A CHECKPOINT | The context-check thresholds sit at 90 and 95 percent of a 1,000,000-token window, out of reach for a one-step project. |
| Step and section modes | The harness runs full mode only. |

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

## Cost

Total cost of the run, per scenario and in all, from the table above.
