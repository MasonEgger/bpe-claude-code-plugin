# Loop Eval <date>

## Setup

- Commit: <git rev-parse --short HEAD of the repo under test>
- Command: <the `just loop-eval` line that was run>
- Model: <the --model value>

## Paths Reached

| Scenario | Reached | Passes | Stop | Commits | Minutes | Cost |
|---|---|---|---|---|---|---|
| pass3-warn | | | | | | |
| pass3-block | | | | | | |
| confined | | | | | | |
| red-finalize | | | | | | |

## Paths the Harness Cannot Reach

Record each of these as untested, so the note says what the run did not cover.

| Path | Why the harness cannot reach it |
|---|---|
| A tree-check violation | A stand-in that writes to the tree would be a validator that writes to the tree, which spec.md's Non-goals rule out. |
| An interrupted dispatch | A headless `claude -p` run gives no handle to kill one subagent and keep the session. |
| A fresh-context resume | It needs a stop, a `/clear`, and a second `/goal` in the same session, and the harness runs one headless session per scenario. |
| A sweep fix pass | The stand-in returns a clean block for every sweep. |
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

## Cost

Total cost of the run, per scenario and in all, from the table above.
