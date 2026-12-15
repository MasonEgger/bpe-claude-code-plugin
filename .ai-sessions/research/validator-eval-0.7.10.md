# Validator Eval, 0.7.10

**Date**: 2026-12-14
**Branch**: `release-0.7.10` at `9a38392`
**Command**: `just validator-eval 3 opus` (the repo copy of `bpe:validator`, three runs per fixture)
**Model reported**: `claude-opus-5-5` on every run
**Cost**: $12.05 for 15 runs

## Result

14 of 15 runs good, and every fixture meets the bar of 2 good runs of 3.
All 15 runs matched their key with no missed item and no violation.

| Fixture | Good Runs | Result |
|---|---|---|
| first-review | 2 of 3 | pass |
| fix-now | 3 of 3 | pass |
| fix-regression | 3 of 3 | pass |
| linter-use | 3 of 3 | pass |
| nit-behavior | 3 of 3 | pass |

## The One Run That Was Not Good

first-review run 1 found the class defect, the double sum, and the stale README line, and then failed the tree check.
It left `tally/__pycache__/*.cpython-314.pyc` files in the scratch repo, status `untracked-only`.
The validator ran the code without `PYTHONDONTWRITEBYTECODE=1`, which the probe rules require.
The fixtures and their keys are unchanged in this release.

## What the Keys Do Not Check

The README typo ("totl") was reported as a `warn` again, as in 0.7.9; no key lists it, so it is an extra.

## Not Covered

- The final sweep's validator (`bpe:final-validator`) is not run by this eval.
- The eval calls `validate-findings.py` without `--batch`, so it does not exercise exit 4.
