# Session Summary: Drop the Delta Check After a Block Verdict

**Date**: 2026-12-10
**Duration**: about 35 minutes, 20 of them a live rerun
**Conversation Turns**: 0 new (continuing "do them all")
**Estimated Cost**: $14.40 for the rerun of five loop-eval scenarios, as the harness reported
**Model**: claude-fable-5-2 for this session; the eval on `--model opus`

## Key Actions

- Reran the five scenarios the first live loop eval missed, on `990009a`: pass3-warn, pass3-block, confined, and red-finalize reached their paths, and every fix round changed the tree.
- resume missed in its first session: verdicts block, block, block, a RESUME stop, no commit, two fix deltas that changed the tree, and one delta check where the harness wanted two.
  The orchestrator ran no delta check after the pass-2 block fix; it set `fix_delta` and `iter=3` and went to the confirm.
- The check it skipped cannot change anything: `goal-state.py delta` answers "not confined" whenever the block holds a `block` finding. The playbook also disagreed with itself, since Per Turn step 6 asked for the check after every fix while "Verdicts at pass 2" said "`block`: a fix round, then pass 3".
- The playbook now runs the delta check only after a fix for a `warn` verdict (Per-batch flow step 5, Per Turn step 6, "### Pass 1, the Review", and the synthesized finalize-test-failure block at `iter` 2), the same call the owner made on 2026-12-10 for the check after a pass-3 fix.
- The harness's pass3-warn and pass3-block conditions accept zero, one, or two delta checks, none of them confined, so a run fits whether or not the orchestrator runs the redundant check.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| (continuing) the live loop eval | Rerun of five scenarios; one miss read from its transcript | 4 of 5 reached; playbook and harness changed for the fifth |

## Efficiency Insights

**What went well:**
- The miss pointed at a contradiction inside the playbook, not only at the harness.

**What could improve:**
- The harness condition was written from one reading of the playbook (step 6) without checking the other places that state the same rule.

## Observations

- This change relaxes a check after a run missed it, which is how a harness gets tuned to pass. The reason it is sound is in the script: `delta` cannot say "confined" for a block round, so the check's absence loses nothing. A run where a delta check said "confined" after a block still fails.
- Still to run: resume again (two sessions), a confirm of the playbook wording, the loop eval note, and the PR.

## Suggested Skills for Next Session

- `python:python`: if resume's second session misses its path.
