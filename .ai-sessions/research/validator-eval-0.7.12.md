# Validator Eval, 0.7.12

**Date**: 2026-12-20
**Branch**: `release-0.7.12` at `90a9a89`, in a detached worktree
**Command**: `uv run python tests/eval/run_validator_eval.py --runs 3 --model opus` (what `just validator-eval 3 opus` runs)
**Cost**: $11.69 for fifteen runs

## Result

Fifteen of fifteen runs were good, three of three for each of the five fixtures.
Every run reported `claude-opus-5-5`, with no model mismatch.

| Fixture | Good Runs | Missed | Violations | Tree Untouched |
|---|---|---|---|---|
| first-review | 3 of 3 | 0 | 0 | yes |
| fix-now | 3 of 3 | 0 | 0 | yes |
| fix-regression | 3 of 3 | 0 | 0 | yes |
| linter-use | 3 of 3 | 0 | 0 | yes |
| nit-behavior | 3 of 3 | 0 | 0 | yes |

The five fixtures are unchanged from 0.7.10.
This release changed `bpe/references/validator-protocol.md`, which the validator reads, and no fixture exercises the new text (the quick command and the sweep's opening run belong to the orchestrator).
The two releases before this were each good on 14 of 15.
