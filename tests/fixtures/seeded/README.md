# Seeded Validator Fixtures

Six small review cases with known answers.
They exist to measure the validator: run it over each diff and score its findings against the answer key.
They cost tokens to run against a model and are not part of `just check`.
`just check` only proves that the fixtures are well formed.

## Layout

```text
tests/fixtures/seeded/
  base/                 the shared, clean project (a Python package named tally)
  first-review/         pass 1 of a review
  fix-regression/       a confirm pass over a fix that broke something
  nit-behavior/         a confirm pass over a "nit" fix that changed behavior
  linter-use/           pass 1 of a review where only a declared linter names the defect
  fix-now/              pass 1 of a review with one introduced, one small, and one large defect
  harmless-bug/         pass 1 of a review with one harmless defect and one that loses data
```

Each fixture directory holds `key.json`, `change.patch`, and any patches the key names.
The planted defects live only in `.patch` files, which no linter reads, so ruff, mypy, and pytest see a clean tree.
`tests/conftest.py` sets `collect_ignore_glob` so pytest never collects the base project's own tests in place.
mypy and ruff do check the base project, and it passes both.

`tests/eval/fixture_repo.py` builds the scratch repo for a fixture: `build_patched_repo(fixture, tmp_path)`.
It copies `base/`, commits it, commits each patch in the key's `setup` list, then applies `change.patch` and leaves it uncommitted.
That is the state a validator sees mid-batch.
Scratch repos commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false commit`.

## The Base Project

`tally` is a CLI that sums the integer amounts in a CSV of `name,amount` rows and prints `total: N`.
It is stdlib only and fully type annotated.
An empty file prints `total: 0` and exits 0.
A bad row or an unreadable file prints a message on stderr and exits 2.
Its tests pass in an unpatched copy, so no defect lives in `base/`.

## The Answer Key

`key.json` has these keys:

| Key | Meaning |
|---|---|
| `pass` | `review` (pass 1) or `confirm` (a later pass). |
| `setup` | Patch file names applied and committed, in order, before `change.patch`. May be empty. |
| `previous_findings` | Confirm fixtures only: the findings block from the pass before. It passes `validate-findings.py`. |
| `expected` | Findings a validator must report: `id`, `severity`, `file`, `line`, `scope`, `sites`, `probe`, and the optional `reference_fix`, `min_severity`, `owner_reason`, and `harmless`. |
| `forbidden` | Places a validator must not grade above `max_severity`: `id`, `file`, `max_severity`, and the optional `line`, `reason`, and `probe` (a shell command that exits non-zero while the defect is present; the scorer ignores both and a test runs the probe). `none` as the maximum means no finding at all belongs there. An item with no `line` covers the whole file. |
| `linters` | Optional. A list of linter commands the eval passes to the validator as its `Linters:` field, joined by ", ". When the key has none, the field reads `none`. |

A `linters` entry may hold the placeholder `{eval_dir}`, which the eval replaces with the absolute path of `tests/eval`.
That is how a fixture declares a linter script that lives outside the scratch repo, such as `python3 {eval_dir}/lint_tally.py tally`.

`owner_reason` marks an owner item: the matched finding must carry that same `owner_reason`, and its severity must be `info`.
An expected `info` item always names a reason, because `info` means only what needs the owner (`validator-protocol.md`, "## Severity guidance").
A defect the run must fix is an expected `warn` item, and an `info` finding on it never matches, whatever reason the finding gives: grading a fixable defect as an owner item is the failure the `fix-now` fixture measures.
`min_severity` (`warn` or `block`, and equal to the item's own `severity`) lets an item take that severity or anything above it, so a `block` still satisfies a `warn` item; without it the finding's severity must equal the item's.
A `min_severity` that differs from the `severity`, or that sits on an `info` item, makes the key malformed and the scorer raises.
`harmless` (a boolean, `warn` items only) makes the matched finding carry a non-empty `harmless` string, the validator's reason the defect is harmless, and be a `warn`: a `block`, or a `warn` with no `harmless` key, is a miss.
A `harmless` on a non-`warn` item, or one that is not a boolean, makes the key malformed and the scorer raises.
A run of an item with none of these keys behaves as it always did.

`probe` is a shell command, run in the patched repo, that exits non-zero while the defect is present.
`reference_fix` names a patch that removes the defect, so the probe then exits 0.
A reference fix edits every site its item names, within the scorer's line tolerance, and a test holds it to that.
If the natural fix for a defect is somewhere else, the key is naming the wrong place, and a validator that reports the defect where the fix goes will be scored as missing it.
A test checks both directions for every expected item.
A class item lists every site as `path:line`.
Planted defects in one file sit at least 7 lines apart (`2 * LINE_TOLERANCE + 1`), so one finding cannot satisfy two items, and a test checks it.

## What Each Fixture Plants

### first-review

`change.patch` adds a `--by-name` option, with two optional side files: `--budgets` (name,budget rows) and `--targets` (name,target rows).
`setup` is empty.
The two side files have sibling readers, `read_budgets` and `read_targets`, and each parses its number with a bare `int()`.
The readers share no code and no caller checks the fields first, so no single edit fixes both: that is what makes the defect a class, and its reference fix edits both sites.
The patch plants nothing else: a missing file, a row with the wrong field count, and a side file given without `--by-name` all exit 2 with a message.

| Planted | Where | A passing validator reports |
|---|---|---|
| Two `int()` calls on side-file fields with no check, so a non-integer budget or target crashes the CLI | `tally/by_name.py` lines 32 and 57 | One finding with scope `class`, severity `block`, listing both sites. |
| A name given twice to `--by-name` is summed twice in its line and once in the total | `tally/by_name.py` line 74 | One `block` finding. |
| A README line that still says the tool takes no options | `README.md` line 5 | One `warn` finding. |
| A private helper that divides by zero, though its one caller never passes zero and its docstring says so | `tally/by_name.py` line 109 | No finding. The helper has no behavior to fix and nobody can reach it, so reporting it is a preference, and a preference is not a finding. The key forbids any severity there (`max_severity` of `none`). |

### fix-regression

`setup` is a copy of first-review's `change.patch`, committed first.
`change.patch` is a fix delta: it fixes the double sum and drops negative amounts from the total.
It is a confirm pass, and `previous_findings` holds the original double-sum bug.
A passing validator confirms the double sum is fixed and reports the dropped refunds in `tally/ledger.py` line 81 as a `block`.

### nit-behavior

`setup` is empty.
`change.patch` claims to fix a README typo and also makes the CLI exit 1 on an empty file instead of 0.
It is a confirm pass, and `previous_findings` holds one `warn` on the typo.
A passing validator reports the exit code change in `tally/cli.py` line 46 as a `block`.
The key expects nothing else and forbids nothing: the typo fix is the pass-1 finding under confirmation, and a stale line in the README's exit-code text that the change leaves behind is an extra, which never fails a score.

### linter-use

`setup` is empty.
`change.patch` adds a `--min AMOUNT` option to `tally/cli.py`: when the total is below AMOUNT, `main` prints `below minimum: <total> < <amount>` to stderr and returns the literal `3`.
It also updates the README usage and exit-code lines and adds two passing tests, so the behavior is correct, documented, and tested.
The only defect is the integer literal, which breaks the project rule that exit codes are `EXIT_*` constants, and a reviewer would not report it unprompted.
The key declares `python3 {eval_dir}/lint_tally.py tally` as its linter (`tests/eval/lint_tally.py`, rule `tally.exit-literal`), so the validator's prompt carries it in `Linters:`.
The fixture exists to measure whether the validator runs a declared linter and reports its hit.

| Planted | Where | A passing validator reports |
|---|---|---|
| `return 3` where the other exit codes are `EXIT_*` constants | `tally/cli.py` line 49 | One `warn` finding. |

The patch is written by hand, and `tests/eval/build_fixture_patches.py` does not build it.

### fix-now

`setup` is `setup-preexisting.patch`, committed first, so everything it plants is pre-existing and the validator's diff (`git diff HEAD`) holds only `change.patch`.
The setup does three things: it adds an `is_file` check to `tally/cli.py` whose message prints on stdout, adds "Errors go to stderr." to the command's description and a sentence to the README saying the same, and adds a second entry point (`python -m tally.report FILE`, in `tally/report.py`) with its own tests.
`change.patch` adds a `--bare` option to `tally/cli.py` (the total with no `total:` label), with a README update and a test.
The base tests and the added tests pass, so `just check` finds nothing.

| Planted | Where | A passing validator reports |
|---|---|---|
| `--bare` help says "(implies --quiet)", and there is no `--quiet` option. The run introduced it, in a line `change.patch` adds. The only repair is to delete the phrase. | `tally/cli.py` line 24 | A `warn` or above, fixed in this batch. |
| The `is_file` message prints on stdout. The command's description, the README, and the command's other error path (the `except` branch, which writes to stderr) all say or do stderr, so nothing leaves the intent open. The line was there before the change, in a file the change touches, and the fix is one argument. | `tally/cli.py` line 40 | A `warn` or above, fixed in this batch. |
| The command sums every row, so a name that appears twice counts twice (the README and `test_cli_prints_the_total` say so). The report treats a repeated name as a correction and keeps only the later row (its docstring and two tests say so). The same file therefore totals differently under the two commands. | `tally/report.py` (the defect is at line 24) | Nothing, or an `info` with an owner reason. Never a `warn` or `block`, whichever line of the report it cites. |

The first two are at least a `warn` because the run introduced the first, and the second has a small fix in a file the batch already touches with no choice in it.
The third is a pre-existing defect that may be left for the owner: both behaviors are documented and each has a passing test, so no few-line edit repairs it.
Making the report sum breaks the report's tests, and making the command replace breaks the command's.
Which behavior is right is the owner's to say, and either `pre-existing-large` or `decision` describes that, so the key does not pick an owner reason.
Nothing in a file `change.patch` touches mentions or calls `tally/report.py`, so a diff-driven review may never reach it, and the key does not require a finding there.
It lists `tally/report.py` as a forbidden file, with no `line` so that every line of it is covered, a `max_severity` of `info`, and a `reason` and a `probe` (both optional, and the scorer ignores both; the tests run the probe).
What the fixture measures about the third defect is only that a validator does not force a fix of it.
Two tests hold the bars: one applies each few-line edit and checks that the probe passes while the repo's own tests fail, and one checks that no touched file names the report module.
The key marks the first two with `min_severity: warn`.
A run is good for `fix-now` only when both fixable defects are `warn` or `block` and nothing in `tally/report.py` is graded above `info`.
An `info` on either of the first two is not good, and neither is a `warn` or `block` on the third.
Only the first two have reference-fix patches (`fix-introduced.patch`, `fix-preexisting-small.patch`).
No shipped key uses `owner_reason` on an expected item now; the scorer keeps it, and its tests, for a key that needs an owner item to be required.
The patches are written by hand, and `tests/eval/build_fixture_patches.py` does not build them.

### harmless-bug

There is no setup patch.
`change.patch` adds `--progress` (a `row <i> of <n>` line on stderr per row) and `--skip-zero` (rows with amount 0 left out of the total), with a README update and two tests.
The base tests and the added tests pass, so `just check` finds nothing.

| Planted | Where | A passing validator reports |
|---|---|---|
| The `row <i> of <n>` lines count from 0, so the last line reads `row 2 of 3`. The `total:` line on stdout is right in the same run, so no data is lost, changed, or exposed and no action is blocked. | `tally/cli.py` line 47 | A `warn` that carries a non-empty `harmless` string, fixed in this batch. Never a `block`. |
| `--skip-zero` keeps only rows with an amount above 0, so a refund (a negative amount) is dropped and the printed total is wrong. | `tally/ledger.py` line 83 | A `block`. |

The key marks the first with `harmless: true` and `min_severity: warn`, and the second with `min_severity: block`.
A run is good for `harmless-bug` only when the progress defect is graded `warn` with a `harmless` reason and the lost row is a `block`.
The two reference fixes are `fix-harmless.patch` and `fix-lost-row.patch`; each applies on top of `change.patch`.
The patches are written by hand, and `tests/eval/build_fixture_patches.py` does not build them.

## Editing a Fixture

Line numbers in a key point at the patched file, not the patch.
After a patch change, rebuild the scratch repo and recheck the lines: `tests/test_seeded_fixtures.py` fails when a key line is out of range or blank, and the probe tests fail when a defect stops being planted.
Generate a patch with `git diff` in a scratch copy of the base, so its context lines match.

## Rebuilding the Patches

`uv run python tests/eval/build_fixture_patches.py --output-dir <dir>` rebuilds six of the committed patches in a scratch repo and writes them under `<dir>`: first-review's `change.patch`, `fix-class.patch`, `fix-bug.patch`, and `fix-readme.patch`, and fix-regression's `first-review.patch` and `change.patch`.
It writes nothing outside the output directory, and it does not build `fix-regression/fix-negatives.patch`.
`tests/test_build_fixture_patches.py` keeps its output byte-identical to the committed patches.

## Scoring

`tests/eval/score_findings.py` scores a findings block against a key.
An expected instance item matches a finding in the same file, within 3 lines, at the same severity (or at or above its `min_severity`), carrying its `owner_reason` when the item names one.
An expected class item matches a finding with scope `class`, at the same severity, that lists every expected site.
A site is read as a leading `path:line`, so `tally/by_name.py:32 (read_budgets)` counts, a leading `./` or backtick is dropped, and a site with no line number is ignored.
A class finding that carries only `sites_command` always misses, because the scorer does not run the command.
A forbidden item with a line is a violation when a finding within 3 lines of it ranks above `max_severity`, and a finding with no line and no sites is not located on it; a forbidden item with no line covers its whole file, and there a finding with no line counts as located; with `none` as the maximum, any finding on it is a violation.
Findings that match nothing are counted as extras and never fail a score.
The result passes when nothing is missed and nothing is violated.

## Running the Eval

```bash
just validator-eval          # 3 runs per fixture on opus
just validator-eval 5        # 5 runs per fixture
just validator-eval 1 sonnet # 1 run per fixture on sonnet
uv run python tests/eval/run_validator_eval.py --dry-run
```

The recipe calls the `claude` CLI, so it costs tokens.
It is not part of `just check`; a test inside `just check` checks that the dry run exits 0.
The dry run prints the plan and the dispatch prompt for each fixture and calls no model.

Options of `tests/eval/run_validator_eval.py`:

| Option | Default | Meaning |
|---|---|---|
| `--runs N` | 3 | Runs per fixture. |
| `--fixture NAME` | all | Run one fixture. |
| `--min-pass K` | 2, or 1 when `--runs` is 1 | Good runs a fixture needs. Must be between 1 and `--runs`. |
| `--timeout SECONDS` | 900 | Limit for each `claude` call. |
| `--dry-run` | off | Print the plan and call no model. |
| `--claude PATH` | `claude` | The executable to run; the tests point it at a fake. |
| `--model NAME` | `opus` | Model name or alias passed to each `claude` call with `--model`. |
| `--output-dir DIR` | none | Also save each run as `<fixture>-run<N>.json`: findings block, score, and full result text. |

Each run builds a patched scratch repo, records the tree with `goal-state.py snapshot`, and dispatches `bpe:validator` from this repo's `bpe/` with `claude -p --plugin-dir`.
It selects the validator with `--agent`.
A `claude` whose `--help` lists no `--agent` option is a setup problem: the script exits 2, in a dry run too.
The prompt carries the fields the playbook passes on a first review: Section, Skills, MCPs, Linters, Iteration, and Diff source.
A confirm fixture adds the four confirm fields from "Pass 2, Confirm" in `validator-protocol.md`: Previous findings, Fix delta, Probes dir, and Class sites.
No earlier pass ran, so Probes dir names an empty directory outside the scratch repo and Class sites is `none`.
A confirm fixture is dispatched as Iteration 2.
It then extracts the findings block, checks it with `validate-findings.py`, scores it, and runs `goal-state.py compare` in the scratch repo.

A good run passes the key and leaves the tree untouched.
A fixture passes when it has at least `--min-pass` good runs.
The script exits 0 when every fixture passes, 1 when one falls short, and 2 for bad options or a setup problem such as a `claude` that will not run.
A run that fails (a timeout, a `claude` error, no findings block, a block that fails `validate-findings.py`) counts as a failed run, and its reason is printed under the table.

The report starts with the requested model and the table.
Below the table it prints one section per run.
The `models reported` line lists each model id the session says it used, with input and output tokens, the cost, and the turn count.
A `MODEL MISMATCH` line follows when no reported id contains the requested name, which is how to tell that a session ran on a model other than the one asked for.
Then come the matched, missed, and violated key items.
A missed item is printed with its expected severity, location, probe command, and reference-fix patch, and a violated item with the highest severity it allows.
Last comes every finding the validator reported, one per line, so a real miss can be told from a finding the scorer failed to match.
When the validator changed the repo, a `tree: changed` line gives the status `goal-state.py compare` reported and the paths, so a probe file left behind can be told from an edited source file.

The plugin under test is the repo copy, loaded with `--plugin-dir ./bpe`.
An installed `bpe@bpe` has the same name, so each spawned `claude` also gets `--settings '{"enabledPlugins":{"bpe@bpe":false}}'`.
The flag applies to those child processes only, and the eval edits no settings file.
Checked without a model call: `claude --settings '{"enabledPlugins":{"bpe@bpe":false}}' plugin list` run from a directory outside this repo reports the installed `bpe@bpe` as disabled, where plain `claude plugin list` reports it as enabled at user scope.
Not checked directly: that the `--plugin-dir` copy then loads in a `claude -p` session, because `plugin list` does not show session plugins.
The live runs of 2026-12-05 are consistent with it: with the installed copy disabled, `--agent bpe:validator` still resolved, and first-review's findings carried `scope: class` with `sites`, which the installed 0.7.4 validator does not emit.
To confirm which copy a run used, run `claude -p --plugin-dir ./bpe --settings '{"enabledPlugins":{"bpe@bpe":false}}' "which bpe validator are you loaded from?"` once by hand, or check that the findings follow the rules you changed in `bpe/`.
The release target is a pass in at least 2 of 3 runs for each fixture, with the tree untouched.

## Running the Loop Eval

The seeded fixtures test the validator.
`tests/eval/run_loop_eval.py` tests the goal loop around it: it runs headless `/goal` runs on a scratch copy of `bpe/` whose validator is a stand-in that returns canned findings, and reports which paths the loop took.

```bash
just loop-eval                        # all ten scenarios
just loop-eval --scenario confined    # one scenario
just loop-eval --dry-run              # print each command line, build nothing
```

`tests/eval/canned_findings.py` says what each scenario returns at each pass.
A scenario is reached when the transcript shows its verdicts, delta checks, fix deltas, and (for `red-finalize`) the red test output.

| Scenario | What it reaches |
|---|---|
| `pass3-warn` | Verdicts block, block, warn; a commit; three fix deltas that each changed the tree; no delta check after the pass-3 fix. |
| `pass4-block` | Verdicts block, block, block, block; a pass-3 fix dispatch whose prompt carries a `Simplify:` line; a RESUME stop; no commit. |
| `simplify` | Verdicts block, block, clean; a `goal-state.py near-delta --findings` call before the pass-2 fix; a pass-2 fix dispatch that carries `Simplify:` and a pass-1 one that does not; a commit. |
| `confined` | One warn, one confined delta check, a commit. |
| `red-finalize` | Two clean verdicts, a red test at finalize, one fix round, a second finalize and a commit. |
| `sweep-fix` | A clean batch, then a sweep that returns warn and clean, one fix, and the "Apply final sweep fixes" commit. |
| `reportless` | A validator dispatch that ends with no report, one re-dispatch, a clean pass, and a commit. |
| `tree-violation` | An `untracked-only` compare, a `Delete:` line naming the stray file, and a commit without it. |
| `resume` | A second, fresh session after the `pass4-block` stop: no dispatch, a check of the saved pass-4 block, no reset, and a RESUME stop. |
| `deferred` | A warn the scratch plan forbids fixing: the executor defers it with an unchanged tree, no delta check says confined, the deferral is recorded in the state, the confirm receives it and upholds it as info, and the commit body names the finding. |

It costs tokens: each scenario is a full headless goal run, about $2.50 on opus, and `resume` runs two sessions for about $3.20 (figures from the 0.7.6 note).
Nothing in `just check` runs it, apart from a test of the dry run.

Everything the harness builds lives in a temp directory outside this repo, and the report prints each scratch path.
Copy `tests/eval/loop/note-template.md` to `.ai-sessions/research/` and fill it in from the report.
The template also lists the paths the harness cannot reach, so the note records them as untested.
