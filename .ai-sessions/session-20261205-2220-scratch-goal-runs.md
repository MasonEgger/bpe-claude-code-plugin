# Session Summary: Three Scratch Goal Runs on the 0.7.5 Loop

**Date**: 2026-12-05
**Duration**: about 40 minutes
**Conversation Turns**: 1 user message ("make a tmp directory and run through a test with it")
**Estimated Cost**: $10.25 for the three headless runs, by the CLI's own figure; this session not measured
**Model**: claude-fable-5-2

## Key Actions

- Built a scratch copy of the `tally` fixture project with a spec, a plan, a todo, a local bare remote, and a goal.md rendered from the repo copy of the plugin, and ran `/goal` on it headless with `--plugin-dir`.
- Run 1 met its goal in 5 minutes: two batches (one with a validator, one under `Tools: none`) and a clean final sweep.
- Run 2 planted a plan step that conflicts with the section's linter, to force a finding. The executor refused the conflict and the validator returned clean. The run then ended in a RESUME stop over the goal's lessons clause.
- Run 3 used a scratch plugin copy with a stand-in validator that returns one canned block, which forced a fix round, the delta check, and a confirm pass with all four confirm fields.
- Wrote `.ai-sessions/research/scratch-goal-runs-0.7.5.md` with the setup, the report tables beside the baseline, the mechanics each run exercised, and what went wrong or stayed untested.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| "Can you just make a tmp directory and run through a test with it or something" | Three headless goal runs in the session scratchpad | 2 met their goal, 1 stopped on RESUME; research note written |

## Efficiency Insights

**What went well:**
- The repo's own stop-hook research note said a headless `/goal` works when the condition is inline, which made the whole test possible without an interactive session.
- Replacing one agent file in a copy of the plugin gave a deterministic fix round for under $3.

**What could improve:**
- Run 2 cost $3.89 to learn that a planted plan conflict does not produce a finding. The stand-in validator should have been the first design for forcing a fix round.

## Observations

- The orchestrator followed the 0.7.5 playbook's state commands in order on all three runs and ran no destructive git.
- The goal condition's lessons clause is read two ways by the same model on the same plan.

## Follow-Ups

- Decide what the goal's lessons clause should require, and where a clean sweep's info findings should be recorded.
- `goal-run-report.py` misses a RESUME stop that comes after the sweep and reports continuations as agent `unknown`.
- The paths no run exercised are listed in the research note.
- plan.md "After the Loop" has one item left: `just check`, then the PR.

## Suggested Skills for Next Session

- `plugin-dev:skill-development`: the PR and any wording change to the goal skill.
