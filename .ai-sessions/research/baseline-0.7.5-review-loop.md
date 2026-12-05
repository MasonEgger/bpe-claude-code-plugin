# Baseline for the 0.7.5 Review Loop

Written 2026-12-04 for the 0.7.5 plan, Section 2 Step 3.
These are the before-numbers for the review loop redesign, printed by `bpe/scripts/goal-run-report.py` so an after-run uses the same columns and the same arithmetic.
The script was run on two transcripts.
Run A is the 0.7.4 goal run in this repo (2026-11-22 local time).
Run B is the measured 9-step run in a private repo (2026-12-02 and 2026-12-03, installed 0.7.3).
For Run B this note keeps counts only: batch names are the script's `batch-<n>`, the Implement dispatch column is dropped, and no file names, rule names, or descriptions are copied.

## Run A: This Repo, 0.7.4

Command: `uv run bpe/scripts/goal-run-report.py <session>.jsonl --repo . --since 2026-11-23T03:17:00Z --until 2026-11-23T03:56:59Z`.
The window opens at the first implement dispatch (03:17:55Z) and closes just after the sweep finalize (03:55Z).
Without the window the transcript also holds a later adversarial spec review (04:53Z), which would land in the sweep batch.

| Batch | Implement dispatch | Passes | Pass 3 | Stop | Minutes | Cache-read | Output | Idle min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| batch-1 | Implement batch issues | 2 | no |  | 4.5 | 5,954,490 | 52,169 | 0.0 |
| batch-2 | Implement batch goals-a | 3 | yes |  | 6.2 | 8,371,038 | 68,459 | 0.0 |
| batch-3 | Implement batch goals-b | 2 | no | checkpoint | 4.2 | 6,543,832 | 46,860 | 0.0 |
| batch-4 | Implement batch init | 3 | yes | checkpoint | 5.4 | 6,929,664 | 64,849 | 0.0 |
| batch-5 | Implement batch release | 0 | no |  | 1.1 | 1,926,662 | 14,615 | 0.0 |
| sweep |  | 2 | no |  | 5.5 | 8,300,368 | 58,650 | 0.0 |

Subagent totals in the window: 30 dispatches, 26.9 minutes.

### Orchestrator

| Assistant turns | API responses | Cache-read | Cache-create | Output | Compactions | Stop-hook rejections |
| --- | --- | --- | --- | --- | --- | --- |
| 147 | 96 | 22,517,880 | 347,473 | 122,999 | 0 | 0 |

The transcript holds one compaction, at 04:50Z, after the window.
Its 6 `stop_hook_summary` entries all have `preventedContinuation` false, as the stop-hook note records.

### Found After Finalize

Command as above, with `--repo .` on the branch that holds the run's commits.

| Batch | Block | Warn |
| --- | --- | --- |
| batch-1 | 0 | 1 |
| batch-2 | 0 | 0 |
| batch-3 | 0 | 0 |
| batch-4 | 0 | 0 |
| batch-5 | 0 | 0 |
| unattributed | 1 | 1 |

The sweep raised 3 block and warn findings in all (deduplicated across its two passes).
The block and one warn are unattributed: blame names no batch commit for them and no batch commit touched their files.

## Run B: Private Repo, 0.7.3

Command: `uv run bpe/scripts/goal-run-report.py <session>.jsonl --repo <not a git repo>`, with no window.
The whole transcript is 79 dispatches and 589.3 subagent minutes, which matches the spec's 589.
The unassigned batch holds 5 dispatches that ran before the first implement dispatch, 51.2 minutes.

| Batch | Passes | Pass 3 | Stop | Minutes | Cache-read | Output | Idle min |
| --- | --- | --- | --- | --- | --- | --- | --- |
| unassigned | 0 | no |  | 51.2 | 44,486,219 | 459,412 | 554.1 |
| batch-1 | 14 | yes |  | 161.4 | 280,556,419 | 1,422,558 | 376.3 |
| batch-2 | 5 | yes |  | 81.8 | 183,230,798 | 836,948 | 120.1 |
| batch-3 | 10 | yes |  | 153.0 | 280,129,219 | 1,103,511 | 16.1 |
| batch-4 | 5 | yes |  | 142.0 | 119,934,211 | 1,029,910 | 0.0 |

34 passes in all.

### Orchestrator

| Assistant turns | API responses | Cache-read | Cache-create | Output | Compactions | Stop-hook rejections |
| --- | --- | --- | --- | --- | --- | --- |
| 642 | 362 | 81,382,973 | 5,538,044 | 1,197,019 | 18 | 0 |

With `--since 2026-12-03T04:00:00Z --until 2026-12-03T23:25:00Z` (about 19 hours) the same column reads 15 compactions.
The other 3 fall before that window.
No Found After Finalize table is given for this run: its commits are in a repo this one cannot read.

## Differences From the Spec

The spec's Evidence section is the reference.
Each line is a number the script does not reproduce, or reproduces under a condition.

- Run A validator passes.
  The spec says 20 passes for 8 validated batches (2.5 a batch).
  The script finds 10 validator passes for 4 validated batches in the window, also 2.5 a batch, plus 2 sweep passes.
  The mean agrees; the counts are half, so this transcript holds half of what the spec counted.
- Run A batches.
  The window holds 5 implement batches and the sweep, not 8 validated batches.
  batch-5 has 0 passes because its section declared no Tools.
- Run A stops.
  The Stop column reads checkpoint for batch-3 and batch-4 and empty elsewhere.
  Run A used the stop wording of 0.7.4, so a RESUME stop would read resume only when its first line matches the current "### RESUME" block.
- Run B rounds.
  The spec says steps 2 to 9 took 32 validation rounds and the run had 34 validator passes.
  The script finds 34 validator passes (14, 5, 10, 5), which matches the 34.
  It cannot match the per-step counts, because only 4 finalize dispatches exist, so the 8 steps fall into 4 batches.
- Run B validating and fixing share.
  The spec says 51 percent of 589 subagent minutes.
  By Kind gives validator 112.8 plus fix 52.7 minutes, 28 percent.
  21 SendMessage continuations (146.7 minutes) have no known first word in their summary and land in kind other.
  Counting them as validating and fixing would give 53 percent, so the 51 percent is plausible but the script alone cannot confirm it.
- Run B cap stops and the idle gap.
  The spec says the cap stopped the run five times.
  The Stop column shows no cap, checkpoint, or resume for any batch, and the whole transcript holds one message labeled resume.
  Run B ran 0.7.3, whose stop wording differs from the wording the Stop column matches, so stops from that run are mostly invisible to it.
  The spec's idle stop of more than 6 hours is visible: batch-1 shows 376.3 idle minutes (6.3 hours), and the unassigned batch 554.1.
- Run B compactions.
  The spec says 15 compactions in 18 hours.
  The whole transcript holds 18 over about 28 hours.
  The window from 04:00Z to 23:25Z on 2026-12-03 gives 15.
- Run B validators running the code, length-cap failures of `validate-findings.py`, and the per-finding classes (19, 9, and 3) are not measured by the script.
  They come from the spec's reading of the transcripts and stay unverified here.
- Stop-hook rejections.
  Both transcripts show 0 `stop_hook_summary` entries with `preventedContinuation` true, so the Orchestrator column reads 0 for both runs.
