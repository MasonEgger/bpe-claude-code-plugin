# Validator Eval, 0.7.15

**Date**: 2026-12-23
**Branch**: `release-0.7.15` at `e8d4c1a`
**Command**: `uv run python tests/eval/run_validator_eval.py --runs 3 --model opus --output-dir <scratch>` (what `just validator-eval 3 opus` runs, with the blocks saved)
**Cost**: $13.86 for eighteen runs

## Result

Seventeen of eighteen runs were good, and every fixture reached the target of two of three.
Every run reported `claude-opus-5-5`, with no model mismatch.

| Fixture | Good Runs | Missed | Violations | Tree Untouched |
|---|---|---|---|---|
| first-review | 3 of 3 | 0 | 0 | yes |
| fix-now | 3 of 3 | 0 | 0 | yes |
| fix-regression | 3 of 3 | 0 | 0 | yes |
| harmless-bug | 3 of 3 | 0 | 0 | yes |
| linter-use | 3 of 3 | 0 | 0 | yes |
| nit-behavior | 2 of 3 | 1 | 0 | yes |

## The New Fixture

`harmless-bug` is new in this release, and it measures the rule that a harmless shown bug is a `warn`.
In all three runs the off-by-one progress line came back as a `warn` that carries `harmless`, and the dropped refund row came back as a `block`.
The three `harmless` reasons say that the output goes to stderr only, and that the total and the exit code are right.
No run used `harmless` on any other finding.

## The One Miss

nit-behavior run 3 found the planted defect and graded it `block`, but cited `tally/cli.py` line 55.
The key expects line 46, and the scorer allows three lines either way.
So the miss is the line cited, not the review.
