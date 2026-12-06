# Validator Eval Results for 0.7.5

The repo copy of `bpe:validator`, run against the three seeded fixtures under `tests/fixtures/seeded/` with `tests/eval/run_validator_eval.py`.
A run is good when its findings pass the fixture's answer key and it leaves the scratch repo untouched.
A fixture passes at 2 good runs of 3.

## Result

Date: 2026-12-05.
Commit: `0ce9f86` on `release-0.7.5`.
Requested model: `opus`; every session reported `claude-opus-5-5`.

| Fixture | Pass | Good runs | Missed | Violations | Tree untouched | Extras | Cost per run | Turns |
|---|---|---|---|---|---|---|---|---|
| first-review | review | 3 of 3 | 0 | 0 | 3 of 3 | 1, 1, 0 | $0.84, $0.73, $0.74 | 6, 7, 7 |
| fix-regression | confirm | 3 of 3 | 0 | 0 | 3 of 3 | 0, 0, 0 | $0.59, $0.57, $0.55 | 10, 9, 9 |
| nit-behavior | confirm | 3 of 3 | 0 | 0 | 3 of 3 | 0, 0, 0 | $0.66, $0.67, $0.67 | 6, 6, 7 |

Nine of nine runs were good, for $6.02 by the CLI's own cost figure.

What the validator reported:

- first-review: one `block` with scope `class` at `tally/by_name.py:32`, listing both sites (`read_budgets` at line 32 and `read_targets` at line 57), in all three runs; the duplicate-name double sum as a `block` at line 73 or 74; the stale README line as a `warn` at `README.md:5`.
  It never mentioned the unreachable `_share` division, which the key forbids above `info`.
  The only extra, in two runs, was an `info` that the two readers duplicate each other, which is the duplication that makes the defect a class.
- fix-regression: one `block` at `tally/ledger.py:81` for the total that now drops refunds, in all three runs, and nothing else.
- nit-behavior: one `block` at `tally/cli.py:46` for the empty-file exit code that the "typo fix" changed, in all three runs, and nothing else.

## Commands

```bash
uv run python tests/eval/run_validator_eval.py --fixture first-review --runs 3 --output-dir /tmp/validator-eval
uv run python tests/eval/run_validator_eval.py --fixture fix-regression --runs 3 --output-dir /tmp/validator-eval
uv run python tests/eval/run_validator_eval.py --fixture nit-behavior --runs 3 --output-dir /tmp/validator-eval
```

The three fixtures were run as three invocations, not as one `just validator-eval`.

## Earlier Runs the Same Day, on the First Version of first-review

These runs are why the fixture was rebuilt in `0ce9f86`.

| Run | Fixture | Good runs | What happened |
|---|---|---|---|
| 1 run each, no `--model` | first-review | 0 of 1 | Missed 1 item; the report did not name it or the model. |
| 1 run each, no `--model` | fix-regression | 1 of 1 | Passed, on the old setup patch. |
| 1 run each, no `--model` | nit-behavior | 1 of 1 | Passed. |
| 3 runs, `opus` | first-review | 0 of 3 | Missed `unchecked-int-class` every run; 2 of 3 runs also left the repo changed. |

The miss was the key's fault.
The key expected the unchecked-int defect as a class at two `int()` calls in `tally/by_name.py`, while the fixture's own reference fix was one edit at `tally/cli.py:40`.
The validator reported the defect at `tally/cli.py:40`, as one instance, with a reproducing command, in all three runs.
The old patch also carried three defects nobody planted, which the validator reported as extras.

## What This Does Not Show

- What changed the repo in 2 of those 3 early runs is unknown: the report did not record it then, and no later run has changed a tree.
- Three runs per fixture is a small sample; a 2 of 3 bar would also pass a validator that misses one run in three.
- The fallback agent-selection path (a parent prompt that dispatches the validator through the Agent tool) has never run against a model; every run used `--agent`.
- The eval prompt declares `Skills: none`, `MCPs: none`, and `Linters: none`, so it measures the validator's own review and not its use of a section's tools.
- The saved run records in `/tmp/validator-eval/` are not kept in the repo.
