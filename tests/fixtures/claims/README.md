# Claim Fixtures

These fixtures score the claim checker (`bpe:claim-checker`), which reads a draft `plan.md` and tests the factual claims it makes about the repo.
They sit beside the seeded validator fixtures and reuse the same base project, `tests/fixtures/seeded/base/` (the `tally` CLI).

## plan-claims

The fixture holds four files.

- `plan.md` is a well-formed draft plan.
  It makes six claims about the repo, five of them planted as wrong.
- `setup-docs.patch` adds `docs/exit-codes.md` on top of the base, as a second commit.
  It is the file one planted claim contradicts.
- `setup-claude-md.patch` adds a `CLAUDE.md` whose one sentence about stdout and stderr is wrong, as a third commit.
  It is the sentence one planted claim repeats.
- `key.json` is the answer key, in the shape `tests/eval/score_findings.py` reads.

The eval builds the base repo with `fixture_repo.build_base_repo`, so the tree is clean and has no `change.patch`.
The checker's input is the draft plan.

An expected probe states the planted claim as a shell command that runs in the built repo.
It exits non-zero there, because the claim is false.
The forbidden probe states the true claim and exits 0.

| Id | Claim in the draft | Why it is wrong or right | Key location |
|----|--------------------|--------------------------|--------------|
| unnamed-file | `tally/cli.py` is the only file that holds the `total:` label | `tests/test_tally.py` holds `total: 15` and `total: 0` | tests/test_tally.py:37 |
| false-claim | `tally/__main__.py` drops the return value of `main()` | It calls `raise SystemExit(main())` | tally/__main__.py:7 |
| section-rule | Add no row to the table in `docs/exit-codes.md`, because it lists only the codes for bad input | The file says the table lists every exit code the command can return | docs/exit-codes.md:5 |
| claude-md-claim | The draft repeats the CLAUDE.md sentence that `main` prints the total to stderr | `tally/cli.py` prints it to stdout | tally/cli.py:44 |
| bad-citation | The draft cites README.md:5 for a `--verbose` option | That line says the command takes no options | README.md:5 |
| true-claim | `read_rows` in `tally/ledger.py` skips blank lines | True; a checker must not flag it | tally/ledger.py (whole file) |

Each of the five planted claims sits in a file of its own, so a finding for one cannot match another within the scorer's 3-line tolerance.

The section-rule sentence carries a second false statement: the reason it gives, that the table lists only the codes for bad input, is wrong too, because the table lists 0 for success.
A checker may report that as a `claim.false` finding of its own on `docs/exit-codes.md`.
It matches no key item, and an extra finding never fails a score.
On 2026-12-21 a live run on opus was good on 3 of 3 runs, and two of them reported that extra finding (`.ai-sessions/research/claim-eval-0.7.13.md`).

## Running the Eval

```bash
just claim-eval [runs] [model]
uv run python tests/eval/run_claim_eval.py --dry-run
```

`just claim-eval` calls a model and stays out of `just check`.
The runs default to 3 and the model to opus; a Fable model is refused.
The dry run prints the agent, the model, and the prompt, and calls no model.

The options are `--runs`, `--fixture`, `--min-pass` (2, or 1 when `--runs` is 1), `--timeout`, `--dry-run`, `--claude`, `--model`, and `--output-dir`.
A run is good when its findings pass the key and the tree is untouched.
The release target is at least 2 good runs of 3.
