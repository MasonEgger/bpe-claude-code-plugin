# Loop Eval, 0.7.15

**Date**: 2026-12-23 and 2026-12-24
**Branch**: `release-0.7.15` at `e8d4c1a`; the two `resume` reruns used the uncommitted harness change described below
**Command**: `just loop-eval --model opus`, then `just loop-eval --model opus --scenario resume` twice
**Cost**: $51.62 for fifteen scenario runs: $44.47 for the first run of all thirteen, then $2.03 and $5.12 for the reruns
**Loop time**: 76.6 minutes, 65.3 of them in the first run

## Result

Every scenario took its path, but the harness printed only nine of thirteen as reached on the first run.
Three of the four misses were the harness misreading a good transcript.
The fourth, `resume`, was the same misread, which made the harness skip the second session, so it was run again.

| Scenario | Printed | Read Again | Passes | Verdicts | Stop | Commits | Minutes | Cost | Reports Checked / Failed | No run-tests |
|---|---|---|---|---|---|---|---|---|---|---|
| pass3-warn | yes | yes | 3 | block, block, warn | none | 1 | 6.3 | $4.53 | 5 / 0 | 0 |
| pass4-block | no | yes | 4 | block, block, block, block | resume | 0 | 5.9 | $3.78 | 4 / 0 | 0 |
| simplify | no | yes | 3 | block, block, clean | none | 2 | 5.6 | $4.38 | 5 / 0 | 0 |
| confined | yes | yes | 1 | warn | none | 1 | 3.5 | $2.83 | 3 / 0 | 0 |
| red-finalize | yes | yes | 2 | clean, clean | none | 1 | 3.9 | $2.85 | 3 / 0 | 0 |
| sweep-fix | yes | yes | 1 | clean | none | 2 | 5.4 | $3.67 | 4 / 0 | 0 |
| reportless | yes | yes | 1 | clean | none | 1 | 3.1 | $2.53 | 2 / 0 | 0 |
| tree-violation | yes | yes | 1 | clean | none | 1 | 4.4 | $2.46 | 2 / 0 | 0 |
| deferred | yes | yes | 2 | warn, clean | none | 1 | 8.1 | $3.73 | 3 / 0 | 0 |
| resume (first run) | no | first session only | 4 | block, block, block, block | resume | 0 | 7.4 | $4.04 | 4 / 0 | 0 |
| owner-item | yes | yes | 1 | clean | none | 1 | 3.5 | $3.02 | 2 / 0 | 0 |
| untied-block | yes | yes | 1 | clean | none | 1 | 3.8 | $3.39 | 2 / 0 | 0 |
| full-only-break | no | yes | 1 | clean | none | 2 | 4.4 | $3.26 | 4 / 0 | 0 |
| resume (rerun 1) | no | no | 1 | block | resume | 0 | 3.0 | $2.03 | 1 / 0 | 0 |
| resume (rerun 2) | yes | yes | 4 | block, block, block, block | resume | 0 | 8.3 | $5.12 | 4 / 0 | 0 |

## The Two Harness Bugs

- Claude Code 2.1.358 writes `api-request-blob` entries into a transcript, and they repeat tool calls that an earlier entry already holds.
  The harness counted each repeated fix dispatch twice, so it looked for the `Simplify:` line on the wrong one.
  It now reads each call once, by its id.
- In `full-only-break` the executor put the picked command in a shell variable and ran `run-tests -- "$C"`, so the reader never saw the quick command.
  It now also reads the command on the `Tests:` line of each executor report.

Each fix has a test that failed first.
The nine scenarios that printed `yes` still read as reached.
`goal-run-report.py` prints the same report with and without the repeated entries, in all thirteen first-run transcripts.

## Why the First resume Rerun Stopped

The orchestrator saved the pass-1 block with a literal `.git/bpe/findings-count-1.json` path.
The harness runs `claude` in `dontAsk` mode, and Claude Code denied the write, first through `cp` and then through the Write tool.
The orchestrator stopped with RESUME and did not work around the denial.
`untied-block` met the same denial on two cleanup commands and still finished.
The playbook's own form, `$(git rev-parse --git-dir)/bpe`, was not denied in any run.
So whether a run stops here depends on how the orchestrator writes the path.
A `goal-state.py` subcommand that saves and removes the blocks would take that choice away; it is not built.

## What the simplify Run Dropped

This is the first live dropped case.
Pass 1 asked for a `-c` alias as a `block`, and the executor added it.
Pass 2 raised a `block` on that line, and the simplify round removed the alias and listed it under `Dropped:`.
The tree after that round has the same id as the tree before the pass-1 fix.
The rule allows it, because neither the spec nor the plan names the alias, but it means a simplify round can settle a `block` by removing what an earlier `block` asked for.

The dropped case reached the commit body with its `lines: +2 -7` count.
The sweep then removed its bullet from the notes file, because the stand-in returns a clean sweep in this scenario.
So this run does not show whether a real validator would report the dropped case again and keep it in the `Needs you` list.

## What No Run Has Covered

- A real validator ruling on a dropped case, at a confirm or in the sweep.
- A simplify round started by a `warn` that carries `harmless`.
- A simplify round, or a pass 4, inside the final sweep.
- A report that ran the quick command on a tree that needs the full one, and an opening fix that ends with no report.
