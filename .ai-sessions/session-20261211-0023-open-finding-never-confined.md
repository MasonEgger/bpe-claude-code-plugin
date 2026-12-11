# Session Summary: A Fix Round That Leaves a Finding Open Is Never Confined

**Date**: 2026-12-11
**Duration**: about 25 minutes
**Conversation Turns**: 2 (the owner's question about the 3 of 8, then "Make the fix")
**Estimated Cost**: not measured
**Model**: claude-fable-5-2

## Key Actions

- The owner asked whether the five scenarios the first live loop eval missed were tested elsewhere. They were: four reached their paths in the second live run and resume in the third.
- Answering it showed a gap that run had exposed and no commit had closed. In run 1's confined scenario the executor declined the fix (`Applied: 0`, the finding in `Deferred:`), its delta was empty, `goal-state.py delta` answered "confined", and the batch finalized and committed with the `warn` unfixed and no confirm.
  Checked on the branch before the fix: `delta` with the same tree as base and head printed `{"confined": true}`, and the playbook never read the Fix-Report's `Deferred:` line.
- `goal-state.py delta` now answers "not confined" with the reason "the fix changed nothing" when the fix changed no file, with two tests.
- The playbook sends a `warn` round at pass 1 or 2 whose Fix-Report defers a must-fix finding to the confirm, with no delta check, and carries every deferred finding into the finalize dispatch's `Info findings:` block (Per-batch flow step 5, Per Turn step 6, "### Pass 1, the Review", "### Pass 2, Confirm", "### Pass 3, the Last Confirm", "### Finalize-Red and Info Findings").
- The executor protocol says a finding whose fix would break the plan step or a spec fence is deferred with the conflict as the reason, never applied and never left out, and the `Deferred:` row says what the orchestrator does with it.
- spec.md gained the Planned sentence, through scratch and check.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| "The 3 of 8, did that get fully tested elsewhere?" | Listed the reruns; checked the empty-delta case on the branch | A real gap found and reported |
| "Make the fix" | Tests first for the script; wording in both protocols | `just check` exit 0, 1099 passed |

## Efficiency Insights

**What went well:**
- The owner's question was what surfaced this: the loop eval note had recorded "the delta check answered confined about nothing" and I had read it as a harness matter.

**What could improve:**
- I wrote that sentence in the research note and moved on. An eval observation that shows the loop finalizing with an open finding is a loop defect, whatever caused the scenario.

## Observations

- A deferred `block` was never at risk: a block round always gets a confirm, which finds it again.
- At pass 3 a deferred `warn` still finalizes, since three passes are the whole loop; what changes is that the finding is recorded in the commit body and the Follow-Ups, where the sweep reads it.
- No live run has taken this path since the fix. The loop eval's confined scenario now has a fix that changes the tree, so it does not reach the deferred case.

## Suggested Skills for Next Session

- `python:python`: a loop-eval scenario for a deferred finding, if one is wanted.
