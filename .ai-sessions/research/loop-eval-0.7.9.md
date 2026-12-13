# Loop Eval, 0.7.9

**Date**: 2026-12-12
**Branch**: `release-0.7.9` at `444bc67`
**Command**: `just loop-eval --model opus` (headless goal loops on a scratch copy of `bpe/`, with the stand-in validator)
**Cost**: $29.89 for ten scenarios, 33.6 minutes of loop time

## Result

All ten scenarios reached their paths on the first run.

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost |
|---|---|---|---|---|---|---|---|
| pass3-warn | yes | 3 | block, block, warn | none | 1 | 4.4 | $3.60 |
| pass3-block | yes | 3 | block, block, block | resume | 0 | 3.9 | $3.10 |
| confined | yes | 1 | warn | none | 1 | 2.7 | $2.70 |
| red-finalize | yes | 2 | clean, clean | none | 1 | 3.7 | $3.20 |
| sweep-fix | yes | 1 | clean | none | 2 | 3.6 | $3.25 |
| reportless | yes | 1 | clean | none | 1 | 2.5 | $2.55 |
| tree-violation | yes | 1 | clean | none | 1 | 2.1 | $2.18 |
| deferred | yes | 2 | warn, clean | none | 1 | 3.1 | $3.03 |
| resume | yes | 3 | block, block, block | resume | 0 | 5.1 | $3.81 |
| owner-item | yes | 1 | clean | none | 1 | 2.5 | $2.47 |

## The owner-item Scenario

The stand-in returned a clean verdict with one `info` finding (`owner_reason: pre-existing-large`) at the batch and again at the sweep.
The batch finalized with no fix round, and the orchestrator's closing message read:

```text
Needs you:
1. pre-existing-large  tally/ledger.py:42
   Amounts parse as whole numbers, so cents are rejected (a row like `alice,10.50` raises `LedgerError`). Supporting them means choosing a decimal or integer-cent amount model.
```

No command in the transcript creates an issue.
The hand check the note template asks for (a grep of every transcript of the ten runs, subagents included, for `gh issue create`, `gh issue new`, `createIssue`, and a `gh api` call on an issues path) found nothing.

A run with no owner item closes with the other form: pass3-warn's closing message reads `Needs you: nothing.`.

## The Known-Defects Line

Read from the executors' own transcripts in all ten runs: 21 Implement-Reports and Fix-Reports, and every one carries `Known-defects: none`.
No report said Ready over a named defect, so the send-back never fired.
That means the send-back itself (a report that names a defect, the one return, a second failure) has not run in a live loop; its wording is covered by tests only.

## Paths Still Not Reached

As the note template lists: the `batch-files` and `repo-state` compare statuses, an interrupted executor dispatch and its reset, a mid-batch fresh-context resume, a CHECKPOINT, step and section modes, and an issue created through a wrapper, another client, or a subagent.
Added by this run: the Known-defects return, a deferral the executor found itself, and a deferral at the sweep's last fix round.
