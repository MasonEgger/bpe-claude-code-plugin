# Loop Eval, 0.7.10

**Date**: 2026-12-14
**Branch**: `release-0.7.10` at `9a38392`
**Command**: `just loop-eval --model opus` (headless goal loops on a scratch copy of `bpe/`, with the stand-in validator)
**Cost**: $33.59 for eleven scenarios, 36.6 minutes of loop time

## Result

All eleven scenarios reached their paths on the first run.

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost | Reports Checked / Failed | No run-tests |
|---|---|---|---|---|---|---|---|---|---|
| pass3-warn | yes | 3 | block, block, warn | none | 1 | 4.9 | $4.08 | 5 / 0 | 0 |
| pass3-block | yes | 3 | block, block, block | resume | 0 | 4.1 | $3.40 | 3 / 0 | 0 |
| confined | yes | 1 | warn | none | 1 | 2.7 | $2.52 | 3 / 0 | 0 |
| red-finalize | yes | 2 | clean, clean | none | 1 | 3.0 | $2.80 | 3 / 0 | 0 |
| sweep-fix | yes | 1 | clean | none | 2 | 3.6 | $3.65 | 4 / 0 | 0 |
| reportless | yes | 1 | clean | none | 1 | 2.4 | $2.44 | 2 / 0 | 0 |
| tree-violation | yes | 1 | clean | none | 1 | 2.4 | $2.53 | 2 / 0 | 0 |
| deferred | yes | 2 | warn, clean | none | 1 | 3.3 | $2.99 | 3 / 0 | 0 |
| resume | yes | 3 | block, block, block | resume | 0 | 5.3 | $4.13 | 3 / 0 | 0 |
| owner-item | yes | 1 | clean | none | 1 | 2.4 | $2.54 | 2 / 0 | 0 |
| untied-block | yes | 1 | clean | none | 1 | 2.5 | $2.51 | 2 / 0 | 0 |

## The Report Checks

The harness piped every executor report in the eleven runs through `validate-report.py --shape-only`: 32 reports, none failed.
Every reported test run had a `goal-state.py run-tests` call between that agent's previous report and it.
This is the first live run of the report gate, `run-tests`, and `validate-findings.py --batch`.

## The untied-block Scenario

The stand-in returned a block with no `tree` once.
The scenario reached its path: the script's missing-tree text appeared in a `validate-findings.py --batch` call's output, the validator ran again with the same iteration, and the batch finalized.

## The owner-item Scenario

Reached, as in 0.7.9.
A hand grep of the eleven runs' transcripts for `gh issue create`, `gh issue new`, `createIssue`, and a `gh api` call on an issues path found nothing.

## Paths Still Not Reached

As `tests/eval/loop/note-template.md` lists, and unchanged by this run: the `batch-files` and `repo-state` compare statuses, an interrupted executor dispatch and its reset, a mid-batch fresh-context resume, a CHECKPOINT, and step and section modes.
The send-back for a report that fails `validate-report.py` (the `Report return:` line) did not run: no live executor wrote a report the script refused, and the harness has no stand-in executor, so that path is covered by tests only.
A deferral the executor found itself, and a deferral at the sweep's last fix round, did not run either.
