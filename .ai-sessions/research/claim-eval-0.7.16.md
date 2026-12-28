# Claim Eval, 0.7.16

Run on 2026-12-27 with `tests/eval/run_claim_eval.py --runs 3 --model opus`, on branch `release-0.7.16` at `aeb0af9` ("Apply final sweep fixes"), so the checker under test was the repo copy of `bpe:claim-checker` with the 0.7.16 protocol.
The fixture is `plan-claims` with five planted claims: the three from 0.7.13, a claim copied from a wrong sentence in the scratch repo's CLAUDE.md, and a cited claim whose citation does not support it.

## Result

The `plan-claims` fixture was good on 3 of 3 runs.
The release target is at least 2 of 3.

| Run | Matched | Missed | Violations | Extras | Tree Untouched | Turns | Cost | Model Reported |
|---|---|---|---|---|---|---|---|---|
| 1 | 5 of 5 | 0 | 0 | 2 | yes | 7 | $0.69 | `claude-opus-5-5` |
| 2 | 5 of 5 | 0 | 0 | 2 | yes | 9 | $0.63 | `claude-opus-5-5` |
| 3 | 5 of 5 | 0 | 0 | 1 | yes | 9 | $0.76 | `claude-opus-5-6` |

The three runs cost $2.08 together.
The `opus` alias resolved to two model ids across the runs: `claude-opus-5-5` on runs 1 and 2, and `claude-opus-5-6` on run 3.

## The Two New Claims

Every run reported both as `block` findings with rule `claim.false`.

- `tally/cli.py:44`: the draft says `main` prints the total to stderr, which is what the scratch repo's CLAUDE.md says, and line 44 prints it to stdout.
  The checker had that CLAUDE.md in its own context and still reported the claim from the code.
- `README.md:5`: the draft cites that line for a `--verbose` option, and the line says the command takes no options.
  Run 3 also noted that the parser defines no such option, so it ran its own search beyond the cited line.

## The Three Earlier Claims

Each run reported them as before: `claim.unnamed-file` at `tests/test_tally.py:35`, `claim.false` at `tally/__main__.py:7`, and `claim.section-rule` at `docs/exit-codes.md:3`.
No run reported anything on `tally/ledger.py`, where the draft's one true claim lives.

## Extras

The extras match no key item and never fail a score.
All three runs reported the second false statement in the section-rule sentence, a `claim.false` at `docs/exit-codes.md:7` (the table also lists 0 for success), which the fixture README already describes.
Runs 1 and 2 also reported the Step 1 claim twice, once as `claim.unnamed-file` and once as `claim.false`, both at `tests/test_tally.py:35`.

## Not Measured

The eval dispatches the checker directly in `mode=plan`.
It does not run `/bpe:plan`, so the code reader, the evidence files, the confirm passes, and the CLAUDE.md fix are not covered by any run yet.
