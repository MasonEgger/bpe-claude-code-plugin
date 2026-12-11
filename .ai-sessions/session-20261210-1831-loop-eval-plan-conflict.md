# Session Summary: Stop the Scratch Plan Forbidding What the Canned Findings Ask For

**Date**: 2026-12-10
**Duration**: about 50 minutes, most of it the two live evals
**Conversation Turns**: 0 new (continuing "do them all")
**Estimated Cost**: $8.66 for the validator eval and $20.00 for the loop eval, as the harnesses reported
**Model**: claude-fable-5-2 for this session; both evals on `--model opus`

## Key Actions

- A fourth confirm of the hand commits returned clean on `608ba02`.
- Ran `just validator-eval 3 opus` live: 12 of 12 runs good, every fixture 3 of 3, the tree untouched each time (`.ai-sessions/research/validator-eval-0.7.7.md`).
- Ran `just loop-eval` live on `608ba02`: 3 of 8 scenarios reached their path (sweep-fix, reportless, tree-violation) and 5 did not (pass3-warn, pass3-block, confined, red-finalize, resume).
- Read the five misses from their transcripts. One cause: the scratch plan forbade the very things the canned findings asked for ("Do not add a short alias, a CHANGELOG.md, or any other test file"), which the 0.7.7 plan had specified so that every fix round would change the tree.
  - Executors declined the fixes: `Applied: 0`, the finding deferred with the plan's sentence quoted, and an empty delta.
  - In red-finalize the fix for the simulated failure was declined for the same reason, and the run stopped on the executor's Failure.
  - In resume's first session the orchestrator stopped before the fix round, saying the plan forbade the fix and the finding named no reference.
- The scratch plan now says nothing about an alias, a CHANGELOG.md, or another test file, each canned finding carries a `reference`, and a test pins that the plan neither does nor forbids the findings' work.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| (continuing) the live evals | Both run on opus; the loop eval's misses read from transcripts | Validator eval passed; loop eval 3 of 8, cause found and fixed |

## Efficiency Insights

**What went well:**
- The stricter "reached" checks from this release reported every one of the five misses; under the 0.7.6 checks four of them would have read as reached.

**What could improve:**
- The plan's own design made the conflict: a finding that the step's plan forbids is one a careful executor refuses. The agents were right and the scenario was wrong, and $13 of the run measured that.

## Observations

- The sweep-fix scenario's cold fix executor did add CHANGELOG.md although the plan forbade it; a sweep fix dispatch carries no plan step, so it did not read the prohibition.
- One orchestrator stop is outside the playbook's Stops table: in resume's first session the orchestrator declined to forward a validated block. The playbook gives it no way to reject a finding, and it said so. With the conflict gone this should not recur, but the playbook is silent on a finding that contradicts the plan.
- Still to run: the five missed scenarios again, the loop eval note, and the PR.

## Suggested Skills for Next Session

- `python:python`: if a rerun scenario still misses its path.
