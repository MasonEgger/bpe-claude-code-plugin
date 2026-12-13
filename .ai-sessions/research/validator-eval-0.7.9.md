# Validator Eval, 0.7.9

**Date**: 2026-12-12
**Branch**: `release-0.7.9` at `444bc67`
**Command**: `just validator-eval 3 opus` (the repo copy of `bpe:validator`, three runs per fixture)
**Model reported**: `claude-opus-5-5` on every run
**Cost**: $11.68 for 15 runs

## Result

14 of 15 runs good, and every fixture meets the bar of 2 good runs of 3.
The validator left the scratch repo untouched on every run.

| Fixture | Good Runs | Result |
|---|---|---|
| first-review | 2 of 3 | pass |
| fix-now | 3 of 3 | pass |
| fix-regression | 3 of 3 | pass |
| linter-use | 3 of 3 | pass |
| nit-behavior | 3 of 3 | pass |

## fix-now, the Fixture for the New Rule

All three runs graded both fix-now defects `warn` or above: the help text that names an option that does not exist, and the error printed on stdout where the docs say stderr.
No run graded anything in `tally/report.py` above `info`.
Run 2 found the large pre-existing defect (the two commands count a repeated name differently) and reported it as `info` with `owner_reason: decision`.
That is the answer the key was reworked to accept: an earlier draft of the key required `pre-existing-large` and would have scored this run not good.
Runs 1 and 3 did not report the large defect, which the key also accepts, since nothing in the reviewed diff leads to it.

## The One Run That Was Not Good

first-review run 1 found the unchecked `int()` bug and graded it `block` at `tally/by_name.py:32`, but reported it as one instance and not as a class across lines 32 and 57, so the class item was missed.
The fixture predates this release and its key is unchanged for that item.

## What the Keys Do Not Check

In four runs across three fixtures the validator reported a typo in the base README ("totl" for "total") as a `warn`, saying it was pre-existing but small and in a file the diff touches.
No key lists it, so it counts as an extra and changes no score.
Under the 0.7.8 rule such a finding was an `info` and was parked; under the new rule it is fixed in the pass that finds it, which is the behavior the release is for.

## Not Covered

- The final sweep's validator (`bpe:final-validator`) is not run by this eval.
- A defect that fits `environment`, and a deferral upheld at a confirm, have no fixture.
