# Session Summary: A Deferred Block Is Never Regraded

**Date**: 2026-12-11
**Duration**: about 25 minutes
**Conversation Turns**: 0 new (continuing "Make the fix")
**Estimated Cost**: not measured
**Model**: claude-fable-5-2; the confirm ran on `bpe:final-validator` (opus, from the installed 0.7.6 plugin)

## Key Actions

- A confirm of `39d19e0` returned two blocks and two info findings.
- Block: Re-Check let a validator regrade any deferred finding to `info` when the executor's reason held, a `block` included, so a proven pass-1 block could finalize at pass 2 as clean. The ruling is now for a deferred `warn` only. A deferred `block` is reported again as `block` with the conflict in its message, and a `block` still open at pass 3 stops the run for the owner.
  I had asked the reviewer about exactly this case in the dispatch, having written the text without the limit.
- Block: a first sweep fix that deferred every finding had two endings, the follow-ups commit in one sentence and "Apply final sweep fixes" in the verdict list. The verdict list now splits "clean after fix passes" by whether the tree changed: a changed tree takes the fixes commit, and an unchanged one takes the follow-ups path with its dedup. A Follow-Ups bullet that records an upheld deferral is reported by the sweep as `info`.
- Info, applied: a deferred finding is carried to finalize only when no pass followed the last fix round, so it is not listed twice.
- Info, applied: the Fix-Report's `Deferred:` line is kept in the state file as `deferred`, a batch-scoped key that `start-batch` clears, so a confirm or a finalize sent from a fresh context still has it. One test extended.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| (continuing) confirm of the Deferred field | Limited the ruling, gave the sweep one ending, kept the line in state | `just check` exit 0, 1099 passed |

## Efficiency Insights

**What went well:**
- Putting the suspected flaw to the reviewer as a direct question got a ruling with the line that contradicted it.

**What could improve:**
- I suspected the block regrade was wrong when I wrote it and shipped the text anyway with a question attached. A rule I doubt should be written the safe way first and loosened on evidence.

## Observations

- This is the fourth commit on the deferred-finding path since the owner's question. Each review has been narrower than the last; none has been clean yet.
- Nothing on this path has run in a goal loop or a loop eval.

## Suggested Skills for Next Session

- `plugin-dev:agent-development`: if the next goal run shows a validator misjudging a deferral.
