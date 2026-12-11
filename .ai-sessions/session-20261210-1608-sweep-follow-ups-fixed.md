# Session Summary: Fix the Four Sweep Follow-Ups and Let the Sweep Inherit Its Model

**Date**: 2026-12-10
**Duration**: about 6 hours for the goal run, then about 30 minutes for this change
**Conversation Turns**: 2 after the run ended (the request, the model-line question)
**Estimated Cost**: not measured
**Model**: claude-fable-5-2 (orchestrator and this change); executors on sonnet and validators on opus during the run

## Goal Context

- Mode: full, on `release-0.7.7`, with `Test: just check`.
- The run finished before this change: 20 of 20 todo items, nine batch commits, sweep fixes in `05bb4de`, and a full sweep rerun that returned clean with its follow-ups recorded in `fb803fb`.
- This commit is made by hand after the loop ended, at the owner's request; no validator has read it.

## Key Actions

- Ran the 0.7.7 goal loop to the end as orchestrator: nine batches, no stop. Two batches used all three passes (`loop-paths-b`: block, block, clean; `linter-fixture`: block, warn, clean).
- The `/goal` evaluator did not accept a sweep whose clean pass was a confirm scoped to the fix delta, so the sweep was rerun from pass 1 over the whole branch; it returned clean with two info findings.
- The owner asked for the four open follow-ups to be fixed inside 0.7.7:
  - `goal_state_calls` in `tests/eval/run_loop_eval.py` now reads calls inside `$(...)` and backtick substitutions (double-quoted ones included; single-quoted, commented, heredoc, and unclosed ones are left out).
  - The same reader steps past `else`, `elif`, `timeout`, and `uv run` to the command they run.
  - `/bpe:init` records the Verification command through a scratch `spec.md`, `check-artifacts.py`, `diff -u`, and a confirm, and its allowed tools hold what that needs.
  - `bpe/references/model-tiers.md` no longer suggests a seat nobody could reach.
- The owner asked for the final sweep on Fable, then proposed dropping the pin instead of naming Fable. `bpe/agents/final-validator.md` now carries no `model:` line, so the sweep runs on the model of the session that runs the loop, and a loop eval's sweep inherits the eval's `--model`, which `refuse_fable` keeps off Fable.
- spec.md gained two Planned sentences (the sweep's model, init's spec write) and the Invariant now covers an agent with no `model:` line; the edit went through scratch, check, and diff.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| `/goal @goal.md` | Orchestrated nine batches and the sweep | 20 of 20, sweep clean |
| Stop hook: the sweep was not a full clean pass | Reran the sweep from pass 1 | Clean, `fb803fb` |
| "fix those 4 here in 0.7.7 ... final validation should be Fable" | Tests first, then the reader, init, and the docs | `just check` exit 0, 1025 passed |
| "Can we just not pin a model in final validator?" | Dropped the pin and the scratch-copy rewrite written minutes earlier | Sweep inherits the session's model |

## Efficiency Insights

**What went well:**
- Telling the validator to probe readers against the saved transcripts found three defects that every unit test had passed.
- The repeated-class instruction, with a pointer to `shlex`, ended a batch that was one pass from a stop.

**What could improve:**
- I told the owner nothing could run the sweep on Fable, which was true only of what shipped; the frontmatter was a one-line change. State what is shipped and what is possible separately.
- I first pinned `model: fable` and wrote a harness rewrite to keep evals off it; the owner's no-pin idea needed neither.

## Observations

- Executors still leave `sleep` timers after reporting: the sweep fix executor resent its Fix-Report four times and was stopped by hand. The protocol's no-timer wording does not prevent it.
- A sweep that inherits its model is only as strong as the goal session: a Sonnet orchestrator now gives a Sonnet sweep, where the pin gave Opus. `model-tiers.md` says so.
- `pyyaml` has no importer; pyproject.toml is outside the `paths:` Invariant and is the owner's to change.
- Not run: the plan's After the Loop steps (`just loop-eval`, `just validator-eval 3 opus`, the issue comments, the PR).

## Suggested Skills for Next Session

- `python:python`: if a live loop eval shows a reader or a scenario off its path.
- `plugin-dev:agent-development`: any further change to agent frontmatter.
