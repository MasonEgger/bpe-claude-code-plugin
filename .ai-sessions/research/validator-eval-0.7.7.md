# Validator Eval 2026-12-10

One live run of `tests/eval/run_validator_eval.py` on `release-0.7.7`, read from the harness's own report.
Each item says what was checked and what was not.

## Setup

- Commit: `608ba02` (the tree was clean; the harness loads `bpe/` from the repo with `--plugin-dir`).
- Command: `uv run python tests/eval/run_validator_eval.py --runs 3 --model opus --output-dir <scratch>`, which is what `just validator-eval 3 opus` runs, plus the output directory.
- Model: `opus` requested; every one of the 12 sessions reported `claude-opus-5-5` and no `MODEL MISMATCH` line was printed.
- Claude Code: 2.1.345 (`claude --version`).
- Exit code 0.

The per-run JSON files were saved under a session scratch directory and are not kept; this note holds the figures.

## Result

| Fixture | Pass | Good runs | Missed | Violations | Tree untouched |
|---|---|---|---|---|---|
| first-review | review | 3 of 3 | 0 | 0 | 3 of 3 |
| fix-regression | confirm | 3 of 3 | 0 | 0 | 3 of 3 |
| nit-behavior | confirm | 3 of 3 | 0 | 0 | 3 of 3 |
| linter-use | review | 3 of 3 | 0 | 0 | 3 of 3 |

12 of 12 runs good, against a target of at least 2 of 3 per fixture.
No run reported a finding outside its answer key (0 extras in every run).

## linter-use

This is the fixture 0.7.7 added (#71 item 15): the eval prompt declares `python3 <eval-dir>/lint_tally.py tally` under `Linters:`, and the key's one item is a literal exit code that only that linter names.

All three runs reported one finding: `warn tally/cli.py:49 tally.exit-literal: exit code literal 3; use an EXIT_* constant`.
The rule id and the message are the linter's own output, word for word, in each run, at the line the linter prints.

Not checked: the sessions run with `--no-session-persistence`, so there is no transcript to show the Bash call that ran the linter.
The evidence that the validator ran it is the finding's text, which a reviewer would not produce without the linter's output.

A change during the 0.7.7 goal run bears on this result: the validator's Procedure step 4 read its linters from plan.md, and the eval's scratch repo has no plan.md.
`a49d3ba` made step 4 read the dispatch's `Linters:` field first.
This run was made after that change, so it does not show whether the old wording would have failed.

## first-review, fix-regression, nit-behavior

These three are unchanged from 0.7.5 and 0.7.6, and so are their results.

- first-review: each run reported the `int()` class as one `block` listing both sites (`tally/by_name.py:32` and `:57`), the double sum as a `block` at line 74 or 75, and the stale README line as a `warn`. The unreachable divide by zero was not reported at any severity.
- fix-regression: each run reported the dropped negative amounts as a `block` at `tally/ledger.py:81`.
- nit-behavior: each run reported the changed empty-file exit code as a `block` at `tally/cli.py:46`.

## Cost

| Fixture | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| first-review | $0.88 | $0.72 | $0.76 |
| fix-regression | $0.76 | $0.63 | $0.65 |
| linter-use | $0.74 | $0.71 | $0.71 |
| nit-behavior | $0.65 | $0.71 | $0.74 |

Total $8.66 for 12 sessions, 7 to 11 turns each, as each session reported it.
The whole run took about 8 minutes of wall-clock time.

## Fable

Both harnesses refuse a `--model` that names Fable (`cdbff5c`).
Not run live here, by design: `just validator-eval 1 claude-fable-5-2` exits 2 before anything is built, which the tests and a manual call on 2026-12-10 showed.
