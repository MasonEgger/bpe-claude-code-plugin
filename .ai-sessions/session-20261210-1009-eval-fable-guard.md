# Session Summary: Refuse Fable in Both Evals

**Date**: 2026-12-10
**Duration**: about 30 minutes
**Conversation Turns**: 2 (the test-pruning issue, the guard)
**Estimated Cost**: not measured, plus one stray headless session (see Observations)
**Model**: claude-fable-5-2

## Key Actions

- Filed #74, "Prune tests that no longer earn their place in just check", in the agent-ready format.
- Added `refuse_fable` to `tests/eval/run_validator_eval.py`: a `--model` value that contains "fable" in any case is refused with exit 2 and a line that starts `REFUSED:`, in a dry run too.
  `run_loop_eval.py` uses the same function, and both `build_command` functions raise on a Fable model, so a caller that skips the parser is refused as well.
- Both harnesses already defaulted to `opus` and always pass `--model` to `claude`; a test now pins the default.
- Removed the guard step from plan.md (Section 6 is back to two steps, 20 steps in all) and re-rendered todo.md.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| "open an issue for us to prune weak tests" | Rendered the body with `render-artifact.py issue`, created it with `gh` | #74 |
| "manually patch that now" | Tests first, then the guard in both harnesses and the justfile comments | `just check` exit 0, 561 passed on 3.11 to 3.14 |

## Efficiency Insights

**What went well:**
- One function serves both harnesses, in the parser and in `build_command`.

**What could improve:**
- The first version of the new loop-harness test called `main(["--model", "fable"])` with the real `claude` and no `--dry-run`. With no guard yet, the RED run started a real headless goal loop on Fable.

## Observations

- The stray session ran about two minutes before it was killed: orchestrator on claude-fable-5-2, executor on sonnet, stand-in validator on opus, in a pytest temp directory. Its transcript is under `~/.claude/projects/-tmp-pytest-of-mmegger-pytest-6385-test-a-fable-model-is-refused-8-system-tmp-loop-eval-pass3-warn-77gw2nac-project/`.
- The test now passes `--claude` a path that does not exist, so a missing guard fails the test and cannot start a session; plan.md's Implementation Guidelines carry the same rule for the harness steps to come.

## Suggested Skills for Next Session

- `python:python`: the run report, `goal-state.py`, the loop harness, and the lint script.
- `plugin-dev:hook-development`: removing the `profile-check` hook from `hooks.json`.
- `plugin-dev:skill-development`: the five frontmatter edits and the `/bpe:init` rewrite.
