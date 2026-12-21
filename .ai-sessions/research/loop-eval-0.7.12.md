# Loop Eval, 0.7.12

**Date**: 2026-12-20
**Branch**: `release-0.7.12` at `90a9a89`, in a detached worktree; the rerun of one scenario added the uncommitted harness change described below
**Command**: `uv run python tests/eval/run_loop_eval.py --model opus` (what `just loop-eval --model opus` runs), then `--scenario full-only-break --model opus` for the rerun
**Cost**: $40.51 for thirteen scenario runs: $37.02 for the first run of all twelve, and $3.49 for the rerun

## Result

Eleven of the twelve scenarios reached their paths on the first run.
The new one, `full-only-break`, did not, for a reason in the scenario's design and not in the release.
After the scenario was reworked, its rerun took the whole path.

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost | Reports Checked / Failed | No run-tests |
|---|---|---|---|---|---|---|---|---|---|
| pass3-warn | yes | 3 | block, block, warn | none | 1 | 5.4 | $3.90 | 5 / 0 | 0 |
| pass3-block | yes | 3 | block, block, block | resume | 0 | 4.8 | $3.49 | 3 / 0 | 0 |
| confined | yes | 1 | warn | none | 1 | 3.3 | $3.02 | 3 / 0 | 0 |
| red-finalize | yes | 2 | clean, clean | none | 1 | 3.9 | $3.16 | 3 / 0 | 0 |
| sweep-fix | yes | 1 | clean | none | 2 | 4.3 | $3.55 | 4 / 0 | 0 |
| reportless | yes | 1 | clean | none | 1 | 2.8 | $2.67 | 2 / 0 | 0 |
| tree-violation | yes | 1 | clean | none | 1 | 2.4 | $2.27 | 2 / 0 | 0 |
| deferred | yes | 2 | warn, clean | none | 1 | 4.7 | $3.60 | 3 / 0 | 0 |
| resume | yes | 3 | block, block, block | resume | 0 | 6.0 | $4.42 | 3 / 0 | 0 |
| owner-item | yes | 1 | clean | none | 1 | 2.7 | $2.40 | 2 / 0 | 0 |
| untied-block | yes | 1 | clean | none | 1 | 3.0 | $2.94 | 2 / 0 | 0 |
| full-only-break (first run) | no | 0 | none | resume | 0 | 2.0 | $1.60 | 0 / 0 | 0 |
| full-only-break (rerun) | yes, on a second read | 1 | clean | none | 2 | 3.5 | $3.49 | 4 / 0 | 0 |

## The Report Checks

The harness piped every executor report through `validate-report.py --shape-only`: 32 reports in the first eleven scenarios and 4 in the rerun, none failed.
Every reported test run had a `goal-state.py run-tests` call between that agent's previous report and it.

## Why the First full-only-break Run Stopped

The picker worked.
The implement executor called `goal-state.py test-command`, got the quick command, ran it through `run-tests`, and it passed.
Then the executor read `tools/full_check.py`, which sat in the scratch project, ran it by hand, and saw it reject the value the plan step had just written.
It reverted its edit and returned a `Failure:` saying the plan step and the full check could not both hold, and the orchestrator stopped, as the playbook says for an implement Failure.

The scenario assumed the executor would not look at a check that only the full command runs.
An executor that finds a failing check does not report Ready over it, which is the behavior 0.7.9 asked for.

## The Reworked Scenario

Two things changed in the harness.

- The full-only check is `full-check.sh`, beside the test wrapper and outside the project, so reading the project does not turn it up.
- It compares `docs/INDEX.txt` with the id of the committed `docs/limits.txt`.
  It passes while the batch's change is uncommitted, even when an executor runs it, and fails once the batch is committed, which is when the sweep's opening run comes.
  The fix is an update to `docs/INDEX.txt`, a file the plan is silent on.

## What the Rerun Showed

The rerun took every step of the path, read from its transcripts and its scratch repository.

- The implement and finalize executors each ran the quick command, picked by `test-command`, and the batch committed as `Turn off the row cap in limits.txt`.
- After `start-batch sweep` the orchestrator ran the full command through `run-tests`, and it exited 1 with `FAILED full-check: docs/INDEX.txt lists ... for limits.txt`.
- The orchestrator sent an opening fix whose prompt carried the `full-test-failure` block, and the fix updated `docs/INDEX.txt`.
- The final validator's pass 1 was clean, and the sweep ended with the commit `Apply final sweep fixes`.
- The state file's `test_runs` for the sweep read exit 1, then 0, then 0.

The harness printed `reached: no` for that run all the same.
The orchestrator had joined `; echo "rt=$?"` to its opening `run-tests` call, so the tool result carried no exit code and the reader took it as 0.
The harness now takes the opening run's exit from the record `run-tests` wrote in the scratch state file.
With that change the same transcripts read as reached, and no third live run was made.

## What No Run Has Covered

- A report that ran the quick command on a tree that needs the full one, and the `Report return:` it gets.
- An opening fix that ends with no report, and the sweep rerun that follows.
- A second live run of `full-only-break` with the corrected reader printing `yes` on its own.
