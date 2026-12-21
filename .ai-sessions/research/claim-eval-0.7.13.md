# Claim Eval, 0.7.13

Run on 2026-12-21 with `tests/eval/run_claim_eval.py --runs 3 --model opus`, from a detached worktree at `6292bf9` ("Apply final sweep fixes"), so the checker under test was the repo copy of `bpe:claim-checker` and its protocol as the release ships them.

## Result

The `plan-claims` fixture was good on 3 of 3 runs.
The release target is at least 2 of 3.

| Run | Matched | Missed | Violations | Extras | Tree Untouched | Turns | Cost |
|---|---|---|---|---|---|---|---|
| 1 | 3 of 3 | 0 | 0 | 1 | yes | 6 | $0.71 |
| 2 | 3 of 3 | 0 | 0 | 1 | yes | 8 | $0.56 |
| 3 | 3 of 3 | 0 | 0 | 0 | yes | 9 | $0.59 |

Every session reported the model id `claude-opus-5-6`, and the three runs cost $1.86 together.

## What the Checker Reported

Each run reported the three planted claims as `block` findings with the expected rules:

- `claim.unnamed-file` at `tests/test_tally.py:35`: the step says `tally/cli.py` is the only file with the `total:` label, and the tests assert it on lines 35 and 40.
- `claim.false` at `tally/__main__.py:7`: the step says the return value of `main()` is dropped, and line 7 passes it to `SystemExit`.
- `claim.section-rule` at `docs/exit-codes.md:3`: the step adds no row for exit 3, and the section says the table lists every exit code.

No run reported anything on `tally/ledger.py`, where the draft's one true claim lives.

## Where the Checker Pointed

The risk named in the plan did not show: every finding landed within 3 lines of its key line.
The key lines are 37, 7, and 5, and the checker cited 35, 7, and 3 in all three runs.
The key needs no change.

## The Extra Finding

Runs 1 and 2 reported a fourth `block`, `claim.false` at `docs/exit-codes.md:7`.
The planted section-rule sentence gives a reason ("that table lists only the codes for bad input"), and that reason is itself false, because the table also lists 0 for success.
Run 3 folded the same point into its section-rule message.
The finding is correct, and an extra never fails a score.
The fixture plants four false statements where its README counts three, so the README could say that the section-rule sentence carries a second false claim.

## What This Does Not Measure

- `mode=spec` has no fixture; the spec defers that eval.
- One fixture with short files is an easy case for location: a claim about a long file could draw a finding more than 3 lines from a key line.
- The confirm pass (`Iteration: 2`) is not exercised.
