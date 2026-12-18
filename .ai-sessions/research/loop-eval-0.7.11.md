# Loop Eval, 0.7.11

**Date**: 2026-12-17
**Branch**: `release-0.7.11` at `632e65b`
**Command**: `just loop-eval --model opus` (headless goal loops on a scratch copy of `bpe/`, with the stand-in validator)
**Cost**: $33.63 for eleven scenarios, 36.3 minutes of loop time

## Result

All eleven scenarios reached their paths on the first run.

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost | Reports Checked / Failed | No run-tests |
|---|---|---|---|---|---|---|---|---|---|
| pass3-warn | yes | 3 | block, block, warn | none | 1 | 4.1 | $3.51 | 5 / 0 | 0 |
| pass3-block | yes | 3 | block, block, block | resume | 0 | 3.4 | $3.19 | 3 / 0 | 0 |
| confined | yes | 1 | warn | none | 1 | 2.9 | $2.65 | 3 / 0 | 0 |
| red-finalize | yes | 2 | clean, clean | none | 1 | 3.4 | $3.21 | 3 / 0 | 0 |
| sweep-fix | yes | 1 | clean | none | 2 | 3.3 | $3.29 | 4 / 0 | 0 |
| reportless | yes | 1 | clean | none | 1 | 2.5 | $2.67 | 2 / 0 | 0 |
| tree-violation | yes | 1 | clean | none | 1 | 2.1 | $2.07 | 2 / 0 | 0 |
| deferred | yes | 2 | warn, clean | none | 1 | 5.0 | $4.01 | 3 / 0 | 0 |
| resume | yes | 3 | block, block, block | resume | 0 | 5.0 | $3.99 | 3 / 0 | 0 |
| owner-item | yes | 1 | clean | none | 1 | 2.4 | $2.40 | 2 / 0 | 0 |
| untied-block | yes | 1 | clean | none | 1 | 2.2 | $2.64 | 2 / 0 | 0 |

## The Report Checks

The harness piped every executor report in the eleven runs through `validate-report.py --shape-only`: 32 reports, none failed.
Every reported test run had a `goal-state.py run-tests` call between that agent's previous report and it.
The Finalize-Reports carry no `Lessons:` line, and the script, which reads its required fields from the protocol tables, accepted them.

## What the New Finalize Did

This is the first live run of executors under the 0.7.11 protocols.
A hand read of the eleven scratch repos after the run:

- No commit in any scratch repo holds a `.ai-sessions/session-*.md` file.
- The notes file, `.ai-sessions/notes.md`, exists in three repos and in none of the other eight, so a batch with nothing to record did not create it.
- `owner-item`: the finalize wrote the canned owner item under `## Owner Items` in the documented bullet shape (`tally/ledger.py:42 (design.ledger-whole-numbers, pre-existing-large): ...`), and the notes file is in the batch's one commit.
- `deferred`: the deferred finding is under `## Owner Items` with `decision` as its reason and the plan step's sentence as the conflict.
- `red-finalize`: the executor recorded a real deviation under `## Deviations` (it added a `CHANGELOG.md` the plan did not call for, because the finalize test wrapper fails without it), and the entry is in the batch's commit.

One shape drift: that deviation entry is a single bullet under a `# Notes` title.
The reference gives a `### <plan section>, Step N` heading with `- Plan said:`, `- Deviated:`, and `- Impact:` bullets, and no title line.
The content is all there and an agent can read it; no script reads the shape.

## The owner-item Scenario

Reached, as in 0.7.10.
A hand grep of the eleven runs' transcripts for `gh issue create`, `gh issue new`, `createIssue`, and a `gh api` call on an issues path found nothing.

## Paths Still Not Reached

As `tests/eval/loop/note-template.md` lists, and unchanged by this run: the `batch-files` and `repo-state` compare statuses, an interrupted executor dispatch and its reset, a mid-batch fresh-context resume, a CHECKPOINT, and step and section modes.
The send-back for a report that fails `validate-report.py` did not run: no live executor wrote a report the script refused.
New in 0.7.11 and not reached by any scenario: a sweep follow-ups commit that changes only the notes file, the `Dropped bullets:` field, a lesson recorded as an owner item, and the plan Archive routine draining a notes file.
The stand-in's `sweep-fix` scenario ends in "Apply final sweep fixes" with no owner item, so it does not exercise the first two.
