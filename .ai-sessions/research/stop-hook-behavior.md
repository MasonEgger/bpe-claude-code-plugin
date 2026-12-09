# Stop Hook Behavior for CHECKPOINT and RESUME Stops

Written 2026-12-04 for the 0.7.5 plan, Section 1 Step 1 (#63).
Lessons of 2026-11-11 and 2026-11-22 say the `/goal` stop hook rejected RESUME and CHECKPOINT stops as "goal not met".
This note records what the transcripts show and what a headless test could and could not show.

## What the Hook Rejected

The 0.7.4 run transcript (this repo) holds 6 `stop_hook_summary` entries.
None has `preventedContinuation` true, none has text in `hookAdditionalContext`, and none has `hookErrors`.
The assistant message before each one ended with a CHECKPOINT: block in 5 cases and neither block in 1 case.

The private repo transcript holds 14 `stop_hook_summary` entries.
None has `preventedContinuation` true.
The assistant message before each one ended with a RESUME block in 1 case, a CHECKPOINT: block in 0, and neither in 13.
Counts only; no text from that repo is recorded here.

So the fields the plan names (`preventedContinuation`, `hookAdditionalContext`) never carry a rejection in either transcript.
The hook in these entries is the `/goal` condition itself (`hookInfos[].command` is the goal text, prompt-based).
A "goal not met" verdict is not logged as `preventedContinuation`; the evaluator's verdict appears as a `goal_status` attachment (`met` true or false) in the parent transcript.
The reason text for a "not met" verdict is not stored in a `stop_hook_summary` entry.

## The Test

Setup: scratch repos made with `mktemp -d` outside this repo, `claude -p` with `timeout 300` and stdin from /dev/null.

- Attempt 1: `/goal @goal.md` with a goal.md holding a trivial condition plus the candidate clause, and a prompt telling the model to echo a CHECKPOINT: block at once.
  In headless mode `@goal.md` is not expanded.
  The condition became the literal text "@goal.md" followed by my instruction text.
  Both the clause run and the control run ended with `goal_status` met true, because the evaluator read my instruction as the condition.
  The result says nothing about the clause.
- Attempt 2: the condition and the clause written inline in the `/goal` argument.
  The `/goal` argument is the only prompt, so the model worked on the condition (created done.txt) and met it in both the clause and control runs.
  No CHECKPOINT: stop was produced, so the clause was not exercised.

A headless session cannot be told to stop with a CHECKPOINT: block without that instruction becoming part of the condition.
The clause is therefore untested.

## Wording to Ship

Clause, appended to the goal condition on its own line in goal.md:

> This goal is also met, for now, when your last message ends with a CHECKPOINT: block or a RESUME block; the user resumes the run with /goal @goal.md.

## Result

In the interactive 0.7.5 release run the evaluator rejected a RESUME stop 8 times with the clause present and never accepted it.
In a headless scratch run on 2026-12-05 it returned met false 4 times after a RESUME stop and met true on the 5th, with the same clause and the same block.
The clause was removed from goal.md.tmpl in 0.7.6, and a stop is now ended by the user.
