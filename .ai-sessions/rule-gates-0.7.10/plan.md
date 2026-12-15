# Plan: bpe 0.7.10, Rule Gates

Implements the `**Upcoming:**` item `rule gates` in spec.md: its `Planned (rule gates):` sentences in the Spec Authoring, Artifact Checks and Rendering, Goal Loop, Validation, Stale Install Warning, Validator Eval, and Rule Inventory entries.
Everything else in Goals is built and out of scope.
`**Deferred:**` holds for every step: no step routes linter or other Self-check commands through `run-tests`, records decision ids for edits made by `/bpe:gh-issue` or `/bpe:apply-review`, backfills ids for earlier releases, adds a hook on session summaries, `lessons.md`, handoffs, or `commit-msg.md`, or gates the one-dispatch-at-a-time rule; and no step builds any part of #68, #17, or #74.
`## Non-goals` holds for every step: no hook denies a tool call, nothing makes a network call to find a release, nothing updates the plugin, and nothing files an issue for an owner item.
The spec's fences hold for every step: no step adds a dependency, writes outside the `paths:` Invariant, or edits spec.md.

The release this plan produces is 0.7.10, a patch bump to `bpe/.claude-plugin/plugin.json`.
Its pull request closes #65.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed plugin (0.7.9; check with `claude plugin list`), never `--plugin-dir ./bpe`.
Every section edits the playbook, an agent file, a script, or a hook; with the installed copy loaded, those edits change the repo and not the loop that is running.
So this run is graded by the 0.7.9 rules: its executors report without `validate-report.py`, and its validators' blocks are checked without `--batch`.
The new gates are exercised after the run, by the two live evals and the hook's live check (see "After the Loop").

Before the run, on a new branch off `origin/main`, commit what the loop needs to find in HEAD: spec.md, plan.md, todo.md, `.ai-sessions/decisions.md`, the `.ai-sessions/no-hydra-0.7.9/` archive, and a `.gitignore` line for `.ai-sessions/decisions-pending.md`.
`.gitignore` is outside the `paths:` Invariant, so that line is added by hand here and no step touches the file.
Pre-flight refuses a dirty tree, and the Section 3 tests read the committed decisions file.

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

todo.md has one checkbox per step, rendered by `python3 bpe/scripts/render-artifact.py todo --output todo.md`.

The plan sanctions no write outside the spec's `paths:` Invariant.
The scratch repos and scratch plugin directories the tests build live under `tmp_path`.

The decisions behind this plan are D-0001 to D-0018 in `.ai-sessions/decisions.md`, and spec.md cites each one that is not superseded.
On 2026-12-13, with Sections 1 to 6 built, the owner saw the branch at 33,900 added lines, 27,000 of them the rule inventory, and ruled (D-0016, D-0017, D-0018): the inventory becomes a one-time audit note, its rows are not kept in the tree, and a gate goes only where a gap could lead to a wrong implementation.
Section 7 applies that; Section 5 stays in this plan as the record of what was built first.
An independent review on 2026-12-13 found six defects in the first draft of the spec and this plan; D-0014 and D-0015 and the corrected Planned sentences are the result.
Design choices that are the plan writer's and are stated in spec.md as decided: a findings block that fails only the `tree` or `batch` check exits 4 and takes the untied-block path; a Finalize-Report is compared on command and exit code only; `validate-report.py` reads the report tables from `step-executor-protocol.md` at run time; every executor dispatch carries a `Test:` line; and the `Needs you` list of `owner` rows is printed from the inventory by a script.

## Current Status

- [ ] Section 1: The Report Gate
- [ ] Section 2: The Findings Gate
- [ ] Section 3: Decision Ids
- [ ] Section 4: The Stale Install Warning
- [ ] Section 5: The Rule Inventory
- [ ] Section 6: Evals, Docs, and Release
- [ ] Section 7: The Rule Audit as a One-Time Record

## Section 1: The Report Gate

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

### Step 1: Record Each Test Run in the State File

**Batch:** report-gate-a

**NOTE**: `bpe/scripts/goal-state.py` holds `BATCH_SCOPED`, `tree_id(repo)`, `load_state`, `save_state`, `append_to_list`, `build_parser`, and `run(args, repo)`; `main(argv, cwd=...)` is what `tests/test_goal_state.py` calls, in `tmp_path` repos.
Its own exit codes are 0, 1, 2, and 3; `run-tests` is the one subcommand that exits with another program's code.

```text
1. RED: Write subcommand tests first:
   - Modify tests/test_goal_state.py (follow how the file builds a tmp_path repo and calls main):
     - Test that `run-tests -- <a command that exits 0>` returns 0 and appends one record to `test_runs` in the state file with the keys `command`, `exit`, `tree`, and `time`
     - Test that `run-tests -- <a command that exits 7>` returns 7 and records `exit: 7`
     - Test that the recorded `command` is the one argument after `--`, unchanged, and that its quoting survives the run: `run-tests -- 'python3 -c "print(1)"'` exits 0, and a command using `set -o pipefail` runs (it is run with bash, not sh)
     - Test that two or more arguments after `--` (`run-tests -- just check`) exit 1 with a message that says to quote the whole command, run nothing, and record nothing
     - Test that the recorded `tree` equals what the `tree` subcommand prints after the command ended, for a command that writes a tracked-path file while it runs
     - Test that a second run appends a second record and leaves the first in place
     - Test that `start-batch <name>` clears `test_runs`
     - Test that `run-tests` with nothing after `--` exits 1 with a message on stderr and records nothing
     - Test that the command's stdout and stderr reach the caller's (capture with capfd; the child must inherit the descriptors, not have its output buffered and replayed)

2. Document:
   - Update the module docstring of bpe/scripts/goal-state.py: the `run-tests` subcommand, its record, that it exits with the command's own code, and `test_runs` among the batch-scoped keys.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/goal-state.py: add "test_runs" to BATCH_SCOPED; add the `run-tests` parser (`argparse.REMAINDER` after the subcommand, a leading `--` dropped); in run(), require exactly one remaining argument, run it with `subprocess.run(["bash", "-c", command], cwd=repo)` and no capture, take `tree_id(repo)` after it ends, append `{"command", "exit", "tree", "time"}` (time as an ISO 8601 UTC string) with append_to_list, save the state, and return the child's return code.

4. RED: Add integration tests:
   - Test through main() that a record made by `run-tests` is printed by `show` and that `show` still exits 0 with it present.
   - Test that a child killed by a signal records a non-zero `exit` and that main returns non-zero.

5. GREEN: Map a negative return code (a signal) to 128 plus the signal number, in the record and in the exit code.

6. REFACTOR: keep the record building in one small function beside append_to_list.

7. Update documentation: none beyond the docstring; the protocols change in Step 3.

8. Run `just check`.
```

### Step 2: Check an Executor Report With a Script

**Batch:** report-gate-a

**NOTE**: `bpe/references/step-executor-protocol.md` holds one table per report under "### Implement-Report", "### Fix-Report", and "### Finalize-Report" (the first column is the field name in backticks, with its colon), and a fenced example under "### Failure (any mode)".
`bpe/agents/step-executor.md` shows the report templates the agent emits; read both before writing a test, and take the first line of each report and the exact `Tests:` form (`<command> → <exit-code> (<short result>)`) from them.
`bpe/scripts/goal-state.py` is the model for the script's shape (a PEP 723 header, two ABOUTME lines, argparse, `main(argv)`), and `bpe/scripts/validate-findings.py` for its contract: stdin by default, problems on stderr.
The agent file shows each template inside a code fence, a real report may arrive with leading whitespace, and `TodoDelta:` holds one line per step under the field line.
The bundled flow's report (a dispatch with no `Mode:` line) starts with `Step:` and is outside the gate.
`bpe/scripts/render-artifact.py` shows how a script reads a reference at run time (`ISSUE_FORMAT_PATH`).
Scripts with hyphenated names are loaded by path with importlib in tests.

```text
1. RED: Write script tests first:
   - Create tests/test_validate_report.py. Build each report as text in the test, and a state file with `test_runs` in a tmp_path repo (commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false`). Pass `--state PATH` and `--repo PATH`.
     - Test that a complete Implement-Report, Fix-Report, and Finalize-Report each exit 0 with nothing on stderr when the newest record matches
     - Test that a well-formed Failure block (Mode, Step, Failure, Action) exits 0 with no record at all
     - Test, once per report kind, that removing any one field its table lists exits 1 and names that field on stderr (parametrize over the fields the script itself reads from the reference, so a new table row is covered without a test edit)
     - Test that an empty field value and a field that appears twice each exit 1
     - Test that `Known-defects:` reading anything but `none` on a report with a `Ready:` line exits 1
     - Test that a `Self-check:` entry with no ` → <exit>` part, and one with a non-zero exit, each exit 1
     - Test that a `Tests:` line with no ` → <integer>` part exits 1
     - Test that a `Tests:` command that differs from the newest record's command exits 1 (use `just check | tail -5` against a record of `just check`)
     - Test that a `Tests:` exit code that differs from the newest record's exits 1
     - Test that the record compared is the newest one whose command equals `--test-cmd`: a later record of another command (a Verify someone routed through run-tests) is passed over, and with no record of the test command at all the report exits 1
     - Test that an Implement-Report and a Fix-Report exit 1 when the working tree's id differs from the newest record's `tree` (edit a tracked file after the record was made)
     - Test that a Finalize-Report exits 0 in that same state, since it is compared on command and exit code only
     - Test that a report with no record in the state file exits 1 and the message names `goal-state.py run-tests`
     - Test that `--shape-only` skips every comparison with the record (the same reports exit 0 with no state file) and still fails a missing field
     - Test that text that is no report and no Failure block exits 1, the bundled flow's report among them
     - Test that a report wrapped in a code fence, and one whose lines are indented, validate as the bare report does
     - Test that a `TodoDelta:` whose value is on the following lines (two steps, one line each) is not empty, and that a `TodoDelta:` with nothing on its line or after it is
     - Test that every problem is listed, one per line, when a report has several
     - Test that a missing `--test-cmd` without `--shape-only` exits 2

2. Document:
   - Write the module docstring of bpe/scripts/validate-report.py: usage, what each exit code means, that the required fields come from step-executor-protocol.md at run time, and the comparison with the recorded run.

3. GREEN: Write MINIMAL code to make tests pass:
   - Create bpe/scripts/validate-report.py (stdlib only, PEP 723 header, Python 3.11): read the three tables from `Path(__file__).resolve().parent.parent / "references" / "step-executor-protocol.md"` (the heading, then the table rows up to the next heading; split a cell that lists several fields); read the report from FILE or stdin; strip a surrounding code fence and leading whitespace; find its kind from its first line, or Failure for a block with a `Failure:` field; read a field's value through its continuation lines; check the fields; parse `Tests:` on its last ` → `; unless `--shape-only`, load the state file (`--state`, default `<git-dir>/bpe/goal-state.json`), take the last `test_runs` entry whose command equals `--test-cmd`, and compare. Take the tree id by loading goal-state.py by path and calling its `tree_id`, so the two scripts cannot disagree. Exit 0, 1, or 2.

4. RED: Add integration tests:
   - Test end to end in a tmp_path repo: run `goal-state.py run-tests -- <command>` through its main(), then validate a report that quotes that command and code (exit 0), then edit a tracked file and validate again (exit 1).
   - Test that the tables in the repo's own step-executor-protocol.md parse to a non-empty field list for all three reports, and that the report templates in bpe/agents/step-executor.md, filled with sample values, pass `--shape-only`.

5. GREEN: Add a table to "### Failure (any mode)" in bpe/references/step-executor-protocol.md listing its four fields, beside the existing example, and read the Failure fields from it too.

6. REFACTOR: one function per check, each returning a list of problem strings.

7. Update documentation: none here; the wiring is Step 3.

8. Run `just check`.
```

### Step 3: Put Every Report Behind the Script (task)

**Batch:** report-gate-b

**NOTE**: The orchestrator's handling of a report is in `bpe/references/validator-protocol.md`, "### Per Turn" step 4 (the Self-check return and the Known-defects return, one send-back per dispatch) and step 7 (finalize verification), and "## Stops" has the merged row.
The executor's side is in `bpe/references/step-executor-protocol.md`: "## Mode contracts" (the per-mode additions and the two return bullets), "## Hard invariants (all modes)", "### Reports From a Return", "### Implement Procedure", "### Fix Procedure", "### Self-Check", and "### Finalize Procedure".
`Self-check return` and `Known-defects return` appear 13 times in the executor protocol, 10 times in the validator protocol, and 8 times in `tests/test_agent_prompts.py`.
`bpe/scripts/goal-run-report.py` reads reports from transcripts; check whether it names either return line.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/references/step-executor-protocol.md, bpe/agents/step-executor.md, bpe/skills/goal/SKILL.md, tests/retired-phrases.txt, tests/test_agent_prompts.py, tests/eval/run_loop_eval.py, tests/test_loop_eval.py
   - Desired end state: every executor dispatch carries the test command, the executor and the orchestrator both pipe every report through validate-report.py, the orchestrator branches on its exit code alone, every test run goes through `goal-state.py run-tests`, and the two return lines are one `Report return:` line

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - validator-protocol.md, the dispatch field lists (Per Turn steps 4 and 7, "## Interrupted dispatches", "## Finalize-red recovery", and "## Final Sweep"): every executor dispatch, in every mode, cold or warm, a cold fallback and a return included, carries `Test: <command>`, the test command from goal.md's `Test:` line.
   - step-executor-protocol.md, "## Hard invariants (all modes)": the test command is the dispatch's `Test:` line and nothing else (not a command a plan step names). The executor runs it only as `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py run-tests -- "<command>"`, the whole command as one quoted argument, never bare and never piped, and it pipes its own report through `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate-report.py --test-cmd "<command>"` before it sends it, repairing until the script exits 0. An executor that cannot reach exit 0 returns a `Failure:` block. A step's Verify and the other Self-check commands do not go through run-tests. The bundled flow (no `Mode:` line) runs neither script.
   - Same file, "### Implement Procedure", "### Fix Procedure", "### Self-Check", and "### Finalize Procedure": reorder each so the Self-Check's edits (stale wording, narration) and its linters, with any fix they need, come first, the recorded test run comes after them, and the validate-report step is the last step before the report. Say that an edit after the recorded run means the tests run again, because the script compares the working tree with the recorded one (finalize excepted). Say that a Verify or Self-check command whose success would be a non-zero exit is written so success is exit 0 (`! grep ...`), because the script refuses a non-zero `Self-check:` entry.
   - Same file, "## Mode contracts" and "### Reports From a Return": replace the Self-check return and the Known-defects return with one Report return: a dispatch with a `Report return:` line quotes the script's stderr and, for a Fix-Report, the first report's `Delta:`, `Sites:`, `Deferred:`, and `Reproduced:`; the executor fixes what the script named, runs the Self-Check and the tests again, and returns the same report format with those four values repeated. Keep the sentence that says why (a cold fallback has no other copy of them).
   - validator-protocol.md, Per Turn step 4: on every report, write it to a `mktemp` file outside the repo and run validate-report.py with the run's test command. Exit 0 goes on. Exit 1 is the one send-back the dispatch allows: the same mode, to the same agent, with a `Report return:` line quoting the script's stderr and, for a Fix-Report, the four first-report values; `iter` and the agent id do not change. A report that answers a return and exits 1 again is a Failure (echo the script's stderr, RESUME, STOP). Exit 2 is the orchestrator's own error: stop with RESUME, with no send-back. A `Failure:` block that exits 0 is handled by its kind, as today. Remove the sentences that tell the orchestrator to read the `Self-check:` or `Known-defects:` line.
   - Same file, step 7: the Finalize-Report goes through the script first; the verification against the reported SHA is unchanged.
   - Same file, "## Stops": one row for a second report that fails validate-report.py, replacing the merged Self-check and Known-defects row. Update "### RESUME" and "## Interrupted dispatches" where they name either return.
   - bpe/agents/step-executor.md: one sentence in the hard invariants for run-tests and one for validate-report.py, and the `Tests:` line of each template in the run-tests form.
   - bpe/skills/goal/SKILL.md: fix any sentence that names a Self-check return or a Known-defects return.
   - Append to tests/retired-phrases.txt, after grepping that each matches no sentence that must stay: `Self-check return`, `Known-defects return`. Fix every hit under bpe/, README.md, and CLAUDE.md.
   - tests/eval/run_loop_eval.py and tests/test_loop_eval.py: `read_fix_deltas` skips a Fix-Report only when its Self-check is red or its Known-defects is not `none`; make it take the last Fix-Report of a round whatever the return was for, fix its docstring, and add a test with a Fix-Report refused for a tree mismatch and then accepted (one pair). In `plan_text`, the scratch plan steps name no test command of their own (they say to run the test command from the dispatch's `Test:` line), since goal.md's command there is the wrapper script.
   - tests/test_agent_prompts.py: update the tests that pin the two return lines to pin `Report return:` and its four quoted values; add tests that every executor dispatch form in the playbook carries `Test:`, that the playbook step 4 names validate-report.py and its exit codes 0, 1, and 2, that "## Stops" has the row, that the executor protocol names `goal-state.py run-tests` in all three procedures, and that both the protocol and the agent file name validate-report.py. Do not delete a test; reword it.
   - Reread the frontmatter `description` and first paragraph of bpe/agents/step-executor.md and bpe/skills/goal/SKILL.md against the new behavior.

4. Verify:
   - `just check` exits 0, and `! grep -rn "Self-check return\|Known-defects return" bpe README.md CLAUDE.md` exits 0

5. Document:
   - none
```

## Section 2: The Findings Gate

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** findings-gate

### Step 1: Require the Tree and the Batch in a Goal Run's Block

**NOTE**: `bpe/scripts/validate-findings.py` exits 1 through `fail()` for a structural error and 3 when only length caps are exceeded; `check_batch`, `check_tree`, and `check_finding` are the checks to extend, and `main()` reads `sys.argv` by hand, with no argparse parser.
`tests/test_validate_findings.py` holds its tests.
`tests/eval/canned_findings.py` builds the loop harness's blocks, and `tests/fixtures/seeded/*/key.json` hold `previous_findings` blocks; both must still validate.

```text
1. RED: Write schema tests first:
   - Modify tests/test_validate_findings.py:
     - Test that `--batch owner-info` accepts a block whose `batch` is "owner-info" and whose `tree` is a valid id (exit 0)
     - Test that `--batch owner-info` exits 4 for a block with no `tree`, and the message names `tree`
     - Test that it exits 4 for a block with no `batch`, and for a `batch` of another name, and the message names both names
     - Test that a block with both problems lists both on stderr and exits 4
     - Test that exit 4 prints nothing on stdout
     - Test that a block with a structural error and a missing `tree` exits 1, not 4, and that one over a length cap and missing `tree` exits 4 (the dispatch check comes before the caps, after the structure)
     - Test that without `--batch` a block with neither key still exits 0
     - Test that a `block` finding with no `rule`, and one whose `rule` is an empty string, exits 1 with or without `--batch`, and the message names the finding's index
     - Test that a `warn` finding with no `rule` still validates

2. Document:
   - Update the module docstring of bpe/scripts/validate-findings.py: the `--batch NAME` option, exit 4, and that a `block` finding requires a `rule`.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/validate-findings.py: read `--batch NAME` in main(), keeping the FILE or `-` argument working in either order; in check_finding fail when severity is "block" and `rule` is absent or empty; after the structural checks and before the cap exit, when `--batch` is given, collect "tree is missing", "batch is missing", or "batch is <x>, expected <name>", print them to stderr, and exit 4.

4. RED: Add integration tests:
   - Test that every block tests/eval/canned_findings.py builds for every scenario and pass validates, and that every `block` finding in it carries a `rule` (run the script on each).
   - Test that every `previous_findings` block under tests/fixtures/seeded/ validates.

5. GREEN: Add a `rule` to any canned or fixture `block` finding that lacks one; change no fixture patch.

6. REFACTOR: keep the dispatch check in one function beside check_batch.

7. Update documentation: the protocol changes in Step 2.

8. Run `just check`.
```

### Step 2: Run the Flag in the Playbook and in Both Validators (task)

**NOTE**: The findings contract lives in `bpe/references/validator-protocol.md`: "## Findings schema (canonical)" and its example, "### Per Turn" step 5 (the validator dispatch and what follows a block: validate, compare, save, `check-block`), "## Stops", "## Final Sweep", and "## Validator Agent Detail" ("### Procedure" step 8 is where a validator runs the script).
An untied block today is found by `goal-state.py check-block` (exit 2) and is dropped, and the validator runs again once.
The sweep's batch name is `sweep`.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/agents/validator.md, bpe/agents/final-validator.md, tests/eval/loop/stand-in-validator.md, tests/test_agent_prompts.py
   - Desired end state: a goal run's validator dispatch carries the batch name, the validator and the orchestrator both run `validate-findings.py --batch <name>`, exit 4 takes the untied-block path, and a `block` finding's `rule` is stated as required everywhere

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - validator-protocol.md, Per Turn step 5: the validator dispatch carries a `Batch: <name>` line (`Batch: sweep` for the final sweep); add it to the dispatch field list if it is not there. The orchestrator runs `validate-findings.py --batch <name>` on every block. Exit 4 is an untied block: drop it and run the validator again once with the same `iter`, exactly as the `check-block` untied case does. A pass has one such rerun: an exit-4 block and a stale or untied block from `check-block` count together, and the second of either kind is a Failure. Exits 0, 1, and 3 are handled as before. Say that the finalize-test-failure block the orchestrator builds itself is checked without the flag, since no validator made it and it names no tree.
   - Same file, "## Findings schema (canonical)": `tree` and `batch` are required in a block a goal run dispatched and optional otherwise; `rule` is required on a `block` finding. Give the example block both keys and a `rule` on its block finding.
   - Same file, "## Final Sweep" and "## Stops": the sweep's blocks are checked with `--batch sweep`; the stale-or-untied row names exit 4 beside `check-block`.
   - Same file, "### Procedure" step 8 and "### What the Orchestrator Does with Your Output": a validator whose dispatch carries `Batch:` runs the script with `--batch <that name>` before it returns, and repairs the block on exit 4 as it does on exit 1.
   - bpe/agents/validator.md and bpe/agents/final-validator.md: the `Batch:` input, and one hard-invariant sentence each for the flag. Reread each frontmatter `description`.
   - tests/eval/loop/stand-in-validator.md: the stand-in runs the script with the flag too, if it describes that call.
   - tests/test_agent_prompts.py: tests that the playbook names `--batch` and exit 4 in step 5, that both agent files name `Batch:` and `--batch`, and that the schema section calls `rule` required on a block finding.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

## Section 3: Decision Ids

**Tools:**
- Skills: python:python, plugin-dev:skill-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** decision-ids

### Step 1: Fail a Spec That Drops a Decision

**NOTE**: `bpe/scripts/check-artifacts.py` holds `check_spec` (it finds the legacy line and calls `check_spec_rules` and `check_goals`), `outside_fences`, `strip_code_spans`, the `Problem` type, and `main()` with `--hard-only`.
On a legacy spec every rule but `spec-section-order` prints as a warning; follow how the existing rules get that treatment.
`.ai-sessions/decisions.md` in this repo holds D-0001 to D-0015, and spec.md cites each as `[D-NNNN]`.
An entry is a line `- D-NNNN (YYYY-MM-DD): <question>`, then an indented `Answer: <answer>` line that further indented lines may continue, then at most one indented `Supersedes: D-NNNN[, D-NNNN]` or `Withdraws: D-NNNN[, D-NNNN]` line; lines before the first entry are free prose.
The checker never reads `.ai-sessions/decisions-pending.md`.
`bpe/hooks/artifact-check.py` runs the checker on the root spec.md with `--hard-only`.

```text
1. RED: Write checker tests first:
   - Modify tests/test_check_artifacts.py (follow how the file builds a strict spec in tmp_path), writing a decisions file beside the spec at .ai-sessions/decisions.md:
     - Test that a strict spec citing every id in the file exits 0
     - Test that an id the spec does not cite fires `decision-uncited` once, at line 1 of the spec, naming the id, and exits 1
     - Test that an uncited id named by a later entry's `Supersedes:` line fires nothing, and that a list of two ids on that line covers both
     - Test that an uncited id named by a later entry's `Withdraws:` line fires nothing, and that the withdrawing entry itself needs no citation
     - Test that an entry with a `Supersedes:` line does need a citation of its own
     - Test that an answer continued over three indented lines parses as one entry, and that prose lines before the first entry are ignored
     - Test that a decisions-pending.md beside the decisions file is never read (an uncited id in it fires nothing)
     - Test that a tag inside a code fence, and one inside an inline code span, does not count as a citation
     - Test that one sentence carrying two tags cites both ids
     - Test that a tag whose id is not in the file fires `decision-unknown` at the tag's line
     - Test `decisions-format`, each at its line of the decisions file: an id that is not `D-` and four digits, an id that repeats, an id that does not count up by one, an entry with no `Answer:` line, an entry with both a `Supersedes:` and a `Withdraws:` line, and a `Supersedes:` or `Withdraws:` that names an absent id or an id that is not earlier
     - Test that with no decisions file all three rules are silent, tags in the spec included
     - Test that a legacy spec gets the three rules as warnings and exits 0
     - Test that a pre-0.7 spec gets none of them
     - Test that `--decisions PATH` reads that file instead of the default, and that a PATH that does not exist is the no-file case
     - Test that `--hard-only` prints the three rules on a strict spec

2. Document:
   - Update the module docstring of bpe/scripts/check-artifacts.py: `--decisions`, the three rules, what a tag is, and the no-file case.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py: add `--decisions PATH` to main() and pass it to check_spec; default to `<spec's directory>/.ai-sessions/decisions.md`. Parse the file into entries (id, line, superseded ids, withdrawn ids). Collect tags with a regex for `[D-NNNN]` over `outside_fences` lines run through `strip_code_spans`. Emit the three rules.

4. RED: Add integration tests:
   - Test that this repo's spec.md with this repo's .ai-sessions/decisions.md exits 0 with nothing printed.
   - Test that a tmp_path copy of both, with the first `[D-0004]` tag removed from the spec copy, exits 1 with `decision-uncited` naming D-0004.
   - In tests/test_artifact_check.py: test that the hook reports `decision-uncited` after a Write to a root spec.md in a scratch BPE repo that has a decisions file with an uncited id.

5. GREEN: nothing further to wire; the hook reads the default path through the checker.

6. REFACTOR: keep the decisions parser in one function that returns entries and problems.

7. Update documentation: bpe/hooks/artifact-check.md, one sentence saying the spec check includes the decision rules when the repo has a decisions file.

8. Run `just check`.
```

### Step 2: Record Decisions in the Authoring Skills (task)

**NOTE**: `bpe/references/session-management.md` owns every format under `.ai-sessions/` ("## Directory Structure" lists the files) and the spec.md sections.
`bpe/skills/brainstorm/SKILL.md` and `bpe/skills/retrofit/SKILL.md` run the Q&A; the skills that check a scratch `spec.md` are brainstorm, retrofit, plan (the fold-in and the tool-candidate cache), gh-issue, apply-review, and init.
`tests/test_spec_writes.py` pins how skills write a spec.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, bpe/skills/brainstorm/SKILL.md, bpe/skills/retrofit/SKILL.md, bpe/skills/plan/SKILL.md, bpe/skills/gh-issue/SKILL.md, bpe/skills/apply-review/SKILL.md, bpe/skills/init/SKILL.md, tests/test_spec_writes.py
   - Desired end state: the reference defines the decisions file and the pending file, brainstorm and retrofit record each answer and tag the spec, a dropped decision is withdrawn on the user's confirmation, and every scratch check of a spec passes `--decisions`

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - session-management.md: add `decisions.md` to "## Directory Structure", and a section "## Decisions File (decisions.md)": the file is committed and only ever appended to; `.ai-sessions/decisions-pending.md` is the gitignored working file answers are written to during a session, and its entries move into decisions.md in the same step that writes the confirmed spec; the entry format (with an example in a code fence, a multi-line answer included); ids are four digits, count up by one from D-0001, and are never reused, and a pending entry carries the id it will keep; a later entry supersedes an earlier one with a `Supersedes:` line or withdraws it with a `Withdraws:` line and a reason, a withdrawing entry needs no tag, and nothing is edited or deleted; a spec sentence that states a decision ends with its id in square brackets, and one sentence may carry several; a decision that leaves the spec unchanged is cited on the sentence it confirmed; and the three checker rules by name. Write the tag in running prose inside backticks, so the reference itself holds no bare tag.
   - brainstorm SKILL.md: after each answer the user gives (the blindspot answer, each Q&A answer, each part of the single confirm, and the idea given as the argument), append one entry to `.ai-sessions/decisions-pending.md` before asking the next question, numbering from the highest id in decisions.md and the pending file. Add the pending file to `.gitignore` when the line is missing, and say so. At startup, when a pending file exists, show its entries and ask whether to resume from them or discard them. A "you decide" answer is recorded with the choice made. In "Saving": every sentence that states a decision carries its tag; the scratch check runs against a scratch decisions file (the committed file plus the pending entries) passed as `--decisions` after the spec path; and only after the user confirms the diff are the pending entries appended to `.ai-sessions/decisions.md` (created with its `# Decisions` heading when absent), the spec moved into place, and the pending file removed. On a declined diff the pending file stays.
   - retrofit SKILL.md: the same recording for its shortened Q&A and its confirmations, the same tags, and `--decisions` on its checks. Resync keeps the tags on sentences it rewrites. When a rewrite drops a tagged decision, the diff shown to the user names the id, and on confirmation the skill appends an entry with a `Withdraws:` line and the reason.
   - plan SKILL.md: the fold-in keeps each tag on the sentence it rewrites, withdraws a dropped decision the same way (named in the diff, appended on confirmation), and both of its scratch checks pass `--decisions` after the spec path.
   - gh-issue, apply-review, and init SKILL.md: pass `--decisions` after the spec path on the scratch spec check, and keep existing tags when editing a tagged sentence. None of the three records a decision (that is on the Deferred list).
   - Reread each edited skill's frontmatter `description` and first paragraph against the new behavior.
   - tests/test_spec_writes.py: tests that the reference holds the section heading and the three rule names; that brainstorm and retrofit each name `.ai-sessions/decisions-pending.md`, `.ai-sessions/decisions.md`, and `Withdraws:`; and that each of the six skills passes `--decisions` wherever it runs check-artifacts.py on a scratch spec.md (count the calls and the flags per file). The file already pins the string `check-artifacts.py <scratch-dir>/spec.md`, so the flag goes after the path and that test stays as it is.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

## Section 4: The Stale Install Warning

**Tools:**
- Skills: python:python, plugin-dev:hook-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** install-check

### Step 1: Warn When the Marketplace Checkout Is Newer

**NOTE**: An installed plugin's root is `<plugins>/cache/<marketplace>/<plugin>/<version>/`, and `<plugins>/known_marketplaces.json` maps each marketplace name to an object whose `installLocation` is the checkout; the checkout's `.claude-plugin/marketplace.json` lists plugins with a `name` and a `source` path (`./bpe` here).
`bpe/hooks/artifact-check.py` holds `repo_root(cwd)` and `is_bpe_repo(root)`, finds its own plugin root from `__file__`, and fails open; `tests/test_artifact_check.py` drives it with JSON on stdin in scratch repos.
The hook event on stdin carries `cwd` and `hook_event_name`.
How a SessionStart command hook reaches the user and the model is an assumption the spec records: one JSON object on stdout with `systemMessage` and `hookSpecificOutput` (`hookEventName: "SessionStart"`, `additionalContext`), exit 0. A live check after the loop confirms it.

```text
1. RED: Write hook tests first:
   - Create tests/test_install_check.py. Each test builds a scratch plugins directory under tmp_path: `cache/mk/bpe/0.7.9/` holding copies of bpe/hooks/install-check.py, bpe/hooks/artifact-check.py, bpe/scripts/check-artifacts.py, and a `.claude-plugin/plugin.json`; a checkout directory with `.claude-plugin/marketplace.json` and `bpe/.claude-plugin/plugin.json`; and `known_marketplaces.json`. Run the copied hook as a subprocess with a SessionStart event on stdin whose `cwd` is a scratch git repo.
     - Test that in a BPE repo (a 0.7-layout spec.md at the root) with the checkout at 0.7.10 and the installed copy at 0.7.9, stdout is one JSON object whose `systemMessage` names both versions and `claude plugin update bpe@mk`, and whose `hookSpecificOutput.additionalContext` holds the same line plus a sentence saying a rule quoted from the installed copy may be out of date; exit 0
     - Test that 0.7.10 against 0.7.9 compares as newer and 0.7.9 against 0.7.10 does not (integers, not strings)
     - Test silence (empty stdout, empty stderr, exit 0) for each of: equal versions; an installed copy newer than the checkout; no known_marketplaces.json; a marketplace name missing from it; a missing checkout directory; a marketplace.json that does not list the plugin; a `version` that is not dot-separated integers; JSON that does not parse; a hook file that is not under a `cache/<marketplace>/<plugin>/<version>/` path (run the repo's own copy); a repo with no spec.md; a spec.md in the pre-0.7 layout; a non-git directory; and stdin that is not JSON
     - Test that the plugin directory in the checkout is found through the marketplace.json `source` path, with a source of `./plugins/bpe`

2. Document:
   - Create bpe/hooks/install-check.md: what the hook compares, where each path comes from, when it speaks and to whom, every silent case, that it makes no network call, that it can warn only from 0.7.10 onward, its limit (`claude plugin update` refreshes the checkout and the plugin together, so it fires only after a marketplace refresh that did not update the plugin), and that `SessionStart` fires again after `/clear` and a compaction. Follow the layout of bpe/hooks/artifact-check.md.

3. GREEN: Write MINIMAL code to make tests pass:
   - Create bpe/hooks/install-check.py (stdlib only, PEP 723 header, Python 3.11, two ABOUTME lines): find the plugin root from `__file__`; require `root.parents[2].name == "cache"`; read the versions; load artifact-check.py by path for `repo_root` and `is_bpe_repo`; print the JSON object or nothing. Wrap run() so any exception prints nothing and exits 0.

4. RED: Add integration tests:
   - Test that bpe/hooks/hooks.json registers install-check.py under `SessionStart` with a 10-second timeout, and that its `description` names all three hooks.
   - Test that the hook finishes inside its timeout when known_marketplaces.json is a large file (a deadline, as artifact-check has, or a size guard).

5. GREEN: Register the hook in bpe/hooks/hooks.json and update that file's `description`.

6. REFACTOR: keep the version parse and the path lookup in two small pure functions the tests can also call by loading the script by path.

7. Update documentation: none beyond the hook's .md; READMEs and CLAUDE.md are Section 6.

8. Run `just check`, then `claude plugin validate ./bpe` (only the missing-icon warning is expected).
```

## Section 5: The Rule Inventory

**Tools:**
- Skills: python:python, plugin-dev:skill-development, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

### Step 1: Build the Inventory's Test and Its Rendered View

**Batch:** inventory-a

**NOTE**: The inventory is `tests/rules/inventory.json`: an object with `sources` (the repo paths whose sections are all covered), `pending_sources` (paths that have rows while their coverage is still being built, empty when the inventory is done), `rules` (the rows), and `no_rules` (objects with `source`, `section`, and `occurrence` where needed).
A row has `id` (kebab-case, unique), `source`, `section`, `quote`, and `class` (`enforced`, `checkable`, or `judgment`).
`section` is the heading line as written, with its `#` marks, or an empty string for text before the file's first heading (frontmatter and an intro); where a file repeats a heading line (`bpe/agents/step-executor.md` and `bpe/skills/handoff/SKILL.md` do), the row adds `occurrence`, 2 for the second.
`quote` is an exact substring of the source, at least 20 characters, that occurs exactly once in the file and sits under the section the row names.
An `enforced` row has `gate`: a script path with an optional rule name after a colon (`bpe/scripts/check-artifacts.py:plan-step-order`), or a test (`tests/test_x.py::test_name`).
The gate must fail when the rule is broken; a test that only pins the sentence's wording (most of `tests/test_agent_prompts.py`) is not a gate, and such a rule is `checkable` or `judgment`.
A `checkable` row has `decision` (`not-gated` or `owner`) and `reason`, and an `owner` row also has `evidence` (a repo path, or `#<n>`).
A `judgment` row has `reason`.
This step covers the four agent files, the three templates, and the three hook docs, so the test has real rows to run on; the later steps add the rest, and the last one turns on the completeness check.
The covered groups measure 27 files, about 4,200 lines, and about 220 sections before the hook docs, so expect several hundred rows in all.
A row is one normative statement: a must, a never, an only, an exactly, a required field or format, or a numbered procedure step that can be done wrong.

```text
1. RED: Write the inventory's tests first:
   - Create tests/test_rule_inventory.py with a checker function `problems(inventory, repo_root)` in tests/rules/check_inventory.py (loaded by path), tested on small inventories built in the test over tmp_path source files:
     - Test that a valid inventory of one row of each class returns no problem
     - Test one problem each for: a `source` that does not exist; a `quote` that is not a substring of its source; a `quote` under 20 characters; a `quote` that occurs twice in its source; a `quote` that sits under another section than the one the row names; a `section` that is not a heading line of its source; a repeated heading line with no `occurrence`; a `class` outside the three; an `enforced` row with no `gate`; a gate whose script path does not exist; a gate rule name that does not appear in its script; a gate test file that does not exist; a gate test name that does not appear in its file; a `checkable` row with no `decision`; a `decision` outside the two values; a row with no `reason` where one is required; an `owner` row with no `evidence`; an evidence path that does not exist; and a repeated `id`
     - Test that `#65` is accepted as evidence without a file lookup
     - Test that a `##` or `###` heading of a file in `sources`, outside code fences, with no row and no `no_rules` entry is a problem that names the file and the heading, and that a heading inside a code fence is not read
     - Test that a `no_rules` entry for a section that has a row is a problem (a section is one or the other)
     - Test that a row whose `source` is in neither `sources` nor `pending_sources` is a problem, that a file in `pending_sources` gets every row check and no coverage check, and that a file in both lists is a problem
     - Test that a row with `section` set to an empty string is accepted when its quote sits before the file's first heading, and that the text before the first heading needs no row and no `no_rules` entry
   - In the same file, the test on the real inventory: `problems()` on tests/rules/inventory.json returns nothing.

2. Document:
   - Create tests/rules/README.md: the keys, the three classes, what counts as one row, what counts as a gate (and that a wording-pin test does not), the two decisions, and the gating criteria word for word from spec.md's Rule Inventory entry (exact comparison from something that already exists; a point that already runs, without denying a tool call; a recorded run broke it, cited). A rule that meets the first two and has no recorded failure is `not-gated` with the reason "no recorded failure".

3. GREEN: Write MINIMAL code to make tests pass:
   - Create tests/rules/check_inventory.py (stdlib only): `problems()` and a heading reader that skips code fences the way bpe/scripts/check-artifacts.py's `outside_fences` does (load that script by path and call it, so fences are read one way).
   - Create tests/rules/inventory.json with `sources` listing bpe/agents/step-executor.md, bpe/agents/validator.md, bpe/agents/final-validator.md, bpe/agents/cheap-research.md, the three files in bpe/templates/, and bpe/hooks/artifact-check.md, bpe/hooks/context-check.md, and bpe/hooks/install-check.md, and with an empty `pending_sources`. Read each file in full and write one row per normative statement, with `no_rules` for a section that states none. For `enforced`, name the script rule or the test that fails when the rule is broken, and check that it does. A file with no `##` or `###` heading (a template) has at least one row with `section` set to an empty string.

4. RED: Add integration tests:
   - Test that `tests/rules/render_inventory.py` output for the committed JSON is byte-identical to the committed tests/rules/inventory.md.
   - Test the renderer on a small inventory: one `## <source>` heading per file in `sources` order, one table row per rule with Id, Section, Class, Gate or Decision, and Quote, a pipe in a quote escaped, and the `no_rules` sections listed under their file.
   - Test `--owner`: it prints `Needs you: nothing.` for an inventory with no `owner` row, and otherwise `Needs you:` and one numbered item per `owner` row as `decision  <source>` and then the quote, the reason, and the evidence.

5. GREEN: Create tests/rules/render_inventory.py (`--output PATH`, stdout by default, and `--owner`) and commit its output as tests/rules/inventory.md.

6. REFACTOR: none expected.

7. Update documentation: tests/rules/README.md gains the two commands (the test, and the render command to rerun after an edit).

8. Run `just check`.
```

### Step 2: Inventory the Validator Protocol Through Its Stops (task)

**Batch:** inventory-b

**NOTE**: `bpe/references/validator-protocol.md` is the largest source (about 950 lines, 40 headings), so it takes two steps.
This one covers the file from its top through "## Rounds" and its subsections: the roles, the dispatch flow, the Orchestrator Playbook, interrupted dispatches, the stops, and the rounds.
Sections 1 and 2 of this plan put its report and block handling behind scripts, so those rows are `enforced` and name `bpe/scripts/validate-report.py`, `bpe/scripts/validate-findings.py`, or `bpe/scripts/goal-state.py`.

```text
1. Scope:
   - Artifact(s): tests/rules/inventory.json, tests/rules/inventory.md
   - Desired end state: every `##` and `###` section of bpe/references/validator-protocol.md from its first heading through the last subsection of "## Rounds" has its rows or a `no_rules` entry, and the file is in `pending_sources`

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - Read tests/rules/README.md, then bpe/references/validator-protocol.md in full, and work through the sections this step covers one at a time.
   - Add the file to `pending_sources`. For each section write one row per normative statement, quoting the sentence (or the shortest part of it, 20 characters or more, that states the rule and occurs once in the file) exactly, in file order, with ids prefixed `vp-`.
   - Class each row. `enforced` only when a script or a test fails on a violation of the rule itself: name it in `gate` and confirm the name exists (a rule name in the script's source, a test name in its file). `checkable` when a script could decide it by exact comparison and only prose does today. `judgment` otherwise, with the reason a script cannot decide it (for example "no script sees the orchestrator's calls").
   - For each `checkable` row apply the gating criteria. To find a recorded failure, grep .ai-sessions/session-*.md, .ai-sessions/research/*.md, and .ai-sessions/*/accomplishment.md for the rule's subject. All three criteria met: `decision: owner`, with the evidence path. Otherwise `not-gated`, with the reason (which criterion fails, or "no recorded failure").
   - Do not gate anything in this step and do not add a check for an `owner` row: this plan builds four gates and no more.
   - Rerender: `python3 tests/rules/render_inventory.py --output tests/rules/inventory.md`.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 3: Inventory the Rest of the Validator Protocol (task)

**Batch:** inventory-c

**NOTE**: This step covers `bpe/references/validator-protocol.md` from "## Probes and the Scratch Copy" to the end: the probes, finalize-red recovery, the final sweep, severity guidance, class findings, the findings schema, the Tools block and Batch line grammars, the spec fences, and the validator agent detail.
Many schema rules are `enforced` by `bpe/scripts/validate-findings.py`; the grammar rules by `bpe/scripts/check-artifacts.py`.

```text
1. Scope:
   - Artifact(s): tests/rules/inventory.json, tests/rules/inventory.md
   - Desired end state: every section of bpe/references/validator-protocol.md has its rows or a `no_rules` entry, and the file has moved from `pending_sources` to `sources`

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - Follow Step 2's procedure for the remaining sections, with the same `vp-` prefix.
   - Move the file from `pending_sources` to `sources`, so the coverage check now runs on it.
   - Rerender tests/rules/inventory.md.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 4: Inventory the Other Four References (task)

**Batch:** inventory-d

**NOTE**: `bpe/references/step-executor-protocol.md` (the executor's modes and reports), `session-management.md` (every `.ai-sessions/` format, the spec sections, and since Section 3 the decisions file), `issue-format.md`, and `model-tiers.md`.
`session-management.md` holds Markdown templates inside code fences whose lines look like headings; the checker skips them.
Many of these rules are enforced by `check-artifacts.py` rules, by `render-artifact.py`, by `validate-report.py`, or by tests such as `tests/test_issue_format.py` and `tests/test_skill_models.py`.

```text
1. Scope:
   - Artifact(s): tests/rules/inventory.json, tests/rules/inventory.md
   - Desired end state: every section of the four references has its rows or a `no_rules` entry, and all four are in `sources`

2. Tooling:
   - Skills: plugin-dev:agent-development, plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - Follow Step 2's procedure for each of the four files, one file at a time, with id prefixes `sep-`, `sm-`, `if-`, and `mt-`.
   - A rule that this file states and another source already has a row for still gets its own row here, quoting this file: the inventory is per source, and two files stating one rule differently is a finding for the validator, not something to merge away.
   - Rerender tests/rules/inventory.md.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 5: Inventory the Skills and Close the Coverage (task)

**Batch:** inventory-e

**NOTE**: There are fifteen skills under `bpe/skills/*/SKILL.md`.
After this step `sources` must equal every file the spec names: `bpe/skills/*/SKILL.md`, `bpe/references/*.md`, `bpe/agents/*.md`, the files in `bpe/templates/`, and `bpe/hooks/*.md`.
The four gates this plan built must each appear as `enforced` rows: the report gate with its recorded test run, `tree` and `batch` in a goal run's block, the stale-install warning (quoted from `bpe/hooks/install-check.md`), and the decision ids.

```text
1. Scope:
   - Artifact(s): tests/rules/inventory.json, tests/rules/inventory.md, tests/test_rule_inventory.py, tests/rules/README.md
   - Desired end state: all fifteen skills are inventoried, the test fails when a covered file is missing from `sources`, and the `owner` rows are final

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - Follow Step 2's procedure for each bpe/skills/*/SKILL.md, one file at a time, with the skill's name as the id prefix. Frontmatter fields that a test checks against the file (`model:`, `disable-model-invocation:`) are rows too, quoted from the frontmatter, with `section` set to an empty string.
   - Add to tests/test_rule_inventory.py: a test that `sources` equals the sorted glob of the five groups and `pending_sources` is empty, so a new skill, reference, agent, template, or hook doc fails the gate until it is inventoried; and a test that each of the four gates has at least one `enforced` row naming its script or its test (`bpe/scripts/validate-report.py`, `bpe/scripts/goal-state.py`, `bpe/scripts/validate-findings.py`, `bpe/scripts/check-artifacts.py:decision-uncited`, and a test in `tests/test_install_check.py`).
   - Read the whole `rules` list once more for consistency: one rule classed two ways in two files, an `enforced` row whose gate does not in fact fail on a violation (run it if unsure), and a `checkable` row whose reason is a judgment in disguise. Fix what you find.
   - tests/rules/README.md: add the counts (rows per class, `owner` rows) and the date.
   - Rerender tests/rules/inventory.md.
   - Run `python3 tests/rules/render_inventory.py --owner` and read its list against the `owner` rows. Each one is an owner item: it is not fixed, not gated, and not filed.

4. Verify:
   - `just check` exits 0, and `python3 -c "import json; d=json.load(open('tests/rules/inventory.json')); print(len(d['rules']), sum(r.get('decision')=='owner' for r in d['rules']))"` prints the two counts the README states

5. Document:
   - none
```

## Section 6: Evals, Docs, and Release

**Tools:**
- Skills: python:python, plugin-dev:plugin-structure
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** release

### Step 1: Add the untied-block Scenario and the Report Read

**NOTE**: `tests/eval/canned_findings.py` maps a scenario name to what each pass returns and holds the flag-file pattern for a one-time behavior (`REPORTLESS_FLAG`, `reportless_turn`); `read_tree` fills the block's `tree`.
`tests/eval/run_loop_eval.py` holds `SCENARIOS`, `plan_text(scenario)`, one `reached_<name>` check per scenario, `read_bash_calls`, and `goal_state_calls`; `tests/test_loop_eval.py` tests them with a fake claude and `--dry-run`.
No test starts a real `claude` session.
The harness reads executor reports after a run is over, when the state file's records are gone, so it calls `validate-report.py --shape-only`.

```text
1. RED: Write harness tests first:
   - Modify tests/test_loop_eval.py:
     - Test that `untied-block` is in the scenario list and that `--dry-run` lists eleven scenarios
     - Test that the stand-in's first pass-1 block for `untied-block` has no `tree` key and exits 4 under `validate-findings.py --batch <name>`, and that its second pass-1 block carries the tree and exits 0 (drive canned_findings main() twice with one flag directory)
     - Test reached_untied_block on built transcripts: reached when a `validate-findings.py --batch` call's output holds the script's stderr text for a missing tree (match the text, since the orchestrator may not echo the exit code), a second validator dispatch follows with the same `Iteration:`, and the batch finalizes
     - Test that it is not reached when no call's output holds that text, when no second dispatch follows, or when the run stops
     - Test a report reader on built transcripts: it extracts every Implement-, Fix-, and Finalize-Report from the executors' transcripts, runs each through `validate-report.py --shape-only`, and returns the count checked and the count that failed
     - Test a run-tests reader: for each extracted report it finds a `goal-state.py run-tests` call in that executor's Bash calls between that agent's previous report and this one (so a warm fix report is not credited with the implement's run), and returns the count of reports with none
     - Test that the report table the harness prints carries both counts for each scenario

2. Document:
   - Update tests/eval/loop/note-template.md: the eleventh scenario and what counts as reached; a section for the two counts; and under "Paths the Harness Cannot Reach", the send-back for a report that fails validate-report.py, since the harness has no stand-in executor.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify tests/eval/canned_findings.py: the `untied-block` entry (one clean pass 1) and a one-time flag that leaves `tree` out of the first block.
   - Modify tests/eval/run_loop_eval.py: the scenario, its plan_text (a scratch plan that is silent on the finding, like the others), reached_untied_block, the report reader, and the run-tests reader, using the harness's existing transcript readers.

4. RED: Add integration tests:
   - Test main() with the fake claude for the `untied-block` scenario end to end, as the other scenarios are tested.

5. GREEN: Wire the scenario and the two counts into the report the harness prints.

6. REFACTOR: none expected.

7. Update documentation: none beyond the note template.

8. Run `just check`.
```

### Step 2: Update the Docs and Bump the Version (task)

**NOTE**: Stale claims in intro sentences are the most common review finding in this repo.
A release bumps `version` in `bpe/.claude-plugin/plugin.json` and nowhere else unless a grep finds another copy.
spec.md is not edited; its `## Component boundaries` is brought up to date by the fold-in after the release.

```text
1. Scope:
   - Artifact(s): bpe/README.md, README.md, CLAUDE.md, justfile (comments only), bpe/.claude-plugin/plugin.json
   - Desired end state: every description of the scripts, the hooks, executor reports, findings blocks, the decisions file, and the evals agrees with Sections 1 to 6, and the version reads 0.7.10

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: claude plugin validate

3. Do the work:
   - bpe/README.md: the goal-loop section (reports go through validate-report.py, test runs through `goal-state.py run-tests`, a goal run's findings block needs `tree` and `batch`), the hooks section (install-check, three hooks), the brainstorm and retrofit sections (the decisions file and the tags), and the scripts list. Leave the Mermaid diagram alone unless a label is now wrong; if you change it, render it with the Mermaid CLI through npx first.
   - README.md: any sentence that counts hooks or scripts, or describes how a report or a block is accepted.
   - CLAUDE.md: the opening count of scripts and hooks ("six Python scripts", "two hooks"), "Layout Under `bpe/`" (the new script, the new hook, `goal-state.py run-tests`), "Tests and the Validator Eval" (eleven scenarios, naming untied-block; `tests/rules/` and what its test holds), "References Are the Source of Truth" (the decisions file under session-management.md), "The Goal Loop" (the report gate in two sentences), and the Commands block's comments.
   - justfile: comments that count scenarios.
   - grep -rn "0\.7\.9" bpe README.md CLAUDE.md .claude-plugin and update each reference that means the current release.
   - Set "version": "0.7.10" in bpe/.claude-plugin/plugin.json.
   - grep -rni "ten scenarios\|two hooks\|six python scripts\|six scripts\|Self-check return\|Known-defects return" bpe README.md CLAUDE.md justfile and fix each stale claim.
   - bpe/README.md and CLAUDE.md also say where the warning's reach ends (see bpe/hooks/install-check.md).
   - If an edit under bpe/ changed a sentence the inventory quotes, update tests/rules/inventory.json and rerender tests/rules/inventory.md in this step.

4. Verify:
   - `just check` exits 0, `claude plugin validate ./bpe` passes with only the missing-icon warning, and `python3 bpe/scripts/check-artifacts.py spec.md plan.md todo.md` exits 0 with nothing printed

5. Document:
   - none
```

## Section 7: The Rule Audit as a One-Time Record

**Tools:**
- Skills: python:python, plugin-dev:plugin-structure
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** audit-note

### Step 1: Replace the Tested Inventory With an Audit Note (task)

**NOTE**: Section 5 built `tests/rules/` (inventory.json with 2,836 rows, inventory.md, README.md, check_inventory.py, render_inventory.py) and `tests/test_rule_inventory.py`.
The owner's rulings D-0016, D-0017, and D-0018 in `.ai-sessions/decisions.md`, and spec.md's `### Rule Audit` entry and its Invariant citing D-0017, replace that design: the audit is one dated note under `.ai-sessions/research/`, the rows are not kept in the tree (they stay in history at commit `81e0bd0`), and nothing an agent must read or update grows with the plugin.
The six rules the inventory marks `owner`, and the paths its mutation sweeps found untested, are recorded in the five inventory batch summaries (`.ai-sessions/session-20261213-1506-goal-batch-inventory-a.md`, `-1621-...-inventory-b.md`, `-1750-...-inventory-c.md`, `-1933-...-inventory-d.md`, `-2103-...-inventory-e.md`) and in `.ai-sessions/research/summary-timestamps-0.7.10.md`.
The one Follow-Up the inventory-e summary records (whether an orchestrator rerun makes the pipe-the-report rows enforced) is a question about row classes, which no test reads after this step; the note records it as left open.

```text
1. Scope:
   - Artifact(s): .ai-sessions/research/rule-audit-0.7.10.md (new), tests/rules/ (removed), tests/test_rule_inventory.py (removed), CLAUDE.md, bpe/README.md, README.md, justfile
   - Desired end state: the audit's conclusions are one short note, no inventory file, test, or script is left in the tree, and no doc describes a tested inventory

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: none

3. Do the work:
   - Before removing anything, capture what the note needs: run `python3 tests/rules/render_inventory.py --owner`, and count the rows by class and decision from tests/rules/inventory.json.
   - Remove with `git rm`: tests/rules/inventory.json, tests/rules/inventory.md, tests/rules/README.md, tests/rules/check_inventory.py, tests/rules/render_inventory.py, and tests/test_rule_inventory.py. Write no snapshot of the rows anywhere in the tree; they stay in history at commit `81e0bd0`. The directory tests/rules/ must not exist afterward. Grep tests/, the justfile, pyproject.toml, and .github/ for `tests/rules`, `test_rule_inventory`, `check_inventory`, `render_inventory`, and `inventory.json`, and remove each reference.
   - Write .ai-sessions/research/rule-audit-0.7.10.md, in the style of the other notes in that directory (Title Case headings, one sentence per line, no em or en dashes), at most about 150 lines, with these sections:
     - What Was Audited: the 30 source files in five groups, the date, and that the 2,836 rows the note was drawn from are in the branch's history at commit `81e0bd0` (`tests/rules/inventory.json`), not in the tree.
     - Counts: rows by class (enforced, checkable not gated, checkable owner, judgment) and the `no_rules` count, as counted from tests/rules/inventory.json before you remove it.
     - The Test for a Gate: the owner's rule from D-0017, quoted from .ai-sessions/decisions.md, then the three further tests from spec.md's Rule Audit entry.
     - Candidates That Pass the Test: the rules where a gap could lead to a wrong implementation, each with the files that state it, its evidence path, and what a gate would compare. Apply the test yourself to the six rules the inventory marks `owner`: one commit per finalize (a second commit lands unreviewed work) and saving the validated findings block before check-block (an unvalidated block can drive a fix round) pass it; the tree snapshot before a fix's first edit passes it in part (without it the confirm cannot see what the fix changed), so say so.
     - Candidates That Do Not: implement checking the step off in todo.md (finalize verification already catches an unchecked step), the summary filename timestamp, and the summary slug length (both leave an untidy record and not wrong work; for the slug, say that session-management.md and step-executor-protocol.md state it differently and the two should be made to agree). Give the reason for each.
     - Untested or Unchecked Paths: the list the inventory batch summaries record under Observations, one line each with the file it concerns: validate-report.py checks that a field is present and not its value; goal-state.py compare does not see a ref-only change; validate-findings.py accepts a multi-line message, and has no test for a wrong type on validator, findings, message, line, rule, or notes, for an uppercase tree id or patch digest, for sites_command on an instance finding, or for the required file key; nothing tests review-server.py's request handling or the review page's script; no test compares the tier map in model-tiers.md with the shipped model: lines; nothing shows whether an executor or the orchestrator ran validate-report.py. Read the five summaries and add any the list misses. Say that none is a gate proposal: each is a place a test could be added when that code is next touched.
     - One Question Left Open: whether the orchestrator's rerun of validate-report.py makes the executor's pipe-the-report rule enforced; the inventory classed those seven rows not gated, and nothing depends on the answer now.
     - The Method: class a rule by where its trace is (none or a reader's judgment; the session transcript only; a file on disk, a commit, or a report a script already reads), and call a rule enforced only after breaking it in a scratch copy and seeing its named gate fail, one mutation per clause.
     - What the Standing Version Cost: 27,000 lines under tests/, three review passes on each of five batches, and a rule that every later contract edit update quoted rows; this is why the audit is a note.
   - Docs: in CLAUDE.md, bpe/README.md, and README.md, replace every description of the tested inventory under tests/rules/ with one or two sentences: the rule audit of 2026-12-13 is recorded in .ai-sessions/research/rule-audit-0.7.10.md, and gates go only where a gap could lead to a wrong implementation. Fix any count of tests or files that the removal changes. In the justfile, remove any comment that names the inventory.
   - Check that nothing else on the branch still depends on the inventory: `grep -rn "tests/rules\|test_rule_inventory\|inventory.json\|render_inventory\|check_inventory" bpe tests README.md CLAUDE.md justfile pyproject.toml .github` prints only lines you mean to keep (none is expected).

4. Verify:
   - `just check` exits 0; `test ! -e tests/rules && test ! -e tests/test_rule_inventory.py` exits 0; `test -s .ai-sessions/research/rule-audit-0.7.10.md` exits 0 and `ls .ai-sessions/research/ | grep -c 'rule-audit.*json'` prints 0; and `python3 bpe/scripts/check-artifacts.py spec.md plan.md todo.md` exits 0 with nothing printed

5. Document:
   - none beyond the note
```

## After the Loop

The loop ends with the final sweep.
Before the PR, the session that ran the loop does these by hand, with `--model opus` passed explicitly (both evals refuse a Fable model):

- Run `just validator-eval 3 opus` (five fixtures, three runs each) and record the result in `.ai-sessions/research/validator-eval-0.7.10.md`.
  A fixture below 2 good runs of 3 is a defect of this branch: read what the validator graded and why, and fix the cause here.
- Run `just loop-eval` live (orchestrator `--model opus`), copy `tests/eval/loop/note-template.md` to `.ai-sessions/research/loop-eval-0.7.10.md`, and record which path each of the eleven scenarios reached, the verdicts, the cost, and the two counts (reports checked and failed, reports with no `run-tests` call).
  A scenario that did not reach its path, a report that fails `--shape-only`, and a reported test run with no `run-tests` call are each a defect of this branch.
- Check the SessionStart hook live in a scratch BPE repo: copy `bpe/` into a scratch `cache/bpe/bpe/0.7.10/` beside a `known_marketplaces.json` that points at a scratch checkout holding 0.7.11, disable the installed copy for that session (`claude plugin disable bpe@bpe --scope local`), start a Sonnet session with `--plugin-dir` on that copy, and record in `.ai-sessions/research/install-check-0.7.10.md` whether the user saw the line and whether the model can repeat it.
  If the assumed output shape is wrong, fix the hook and its tests on the branch.
- In that same scratch session, cover the open half of the `artifact-check` Known gap: have the model put a `spec.md` with a hard failure in place through Bash (`cp` from a file outside the repo, no Write or Edit call), end the turn, and record in the same note whether the Stop hook held the turn once with the failure lines and let the second stop through.
  A hook that stays silent there is a defect of the 0.7.8 hook, fixed on this branch with a test.
  The other half (the hook inside a `/bpe:goal` run) stays open: the loop eval's scratch repos hold no `spec.md`, so the hook is silent there by design.
- Put the candidates that pass the gate test, from `.ai-sessions/research/rule-audit-0.7.10.md`, in this session's closing message and in the PR body under `Needs you`, with any owner item the final sweep reported.
  Nothing on it is added to scope or filed.
- This branch follows its own rule: a defect either eval shows, or that this session finds, is fixed on the branch before the PR, and only an owner item is left for the owner.
- Run `just check` on the final branch and open the PR.
  Its body says `Closes #65`, and says that the issue's last criterion (one issue filed per package) is replaced by the recorded decisions in the inventory and the `Needs you` list.

## Implementation Guidelines

- Python behavior changes are test-first under `just check`; scripts with hyphenated names are loaded by path with importlib, and so are the modules under `tests/eval/` and `tests/rules/`.
- `deps: frozen`: stdlib only in `bpe/scripts/`, `bpe/hooks/`, `tests/eval/`, and `tests/rules/`; every new script under `bpe/` has a PEP 723 header and two ABOUTME lines.
- A rule that more than one skill or agent depends on lives in exactly one reference: the report formats in `step-executor-protocol.md` (which `validate-report.py` reads at run time), the findings contract and the playbook in `validator-protocol.md`, and the decisions file in `session-management.md`. Skills and agents point at it.
- An agent file holds the role, the hard invariants, which mode does what, and the report formats; procedure goes in the protocol reference. `tests/test_agent_prompts.py` trips at 15,000 bytes, and wording is never shortened to fit it.
- A hook prints nothing and exits 0 outside a BPE repo and whenever it cannot run its check, and no hook denies a tool call.
- A `check-artifacts.py` rule that compares exact strings is hard on a strict spec and a warning on a legacy one.
- A gate goes only where a gap could lead to a wrong implementation; no step adds a check for a rule that only leaves an untidy record, and no step creates a file an agent must read or update that grows with the plugin.
- Nothing in `just check` calls a model, and no test starts a real `claude` session: the harnesses are tested with a fake claude and `--dry-run`.
- Test repos live under `tmp_path` and commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false`; a global pre-commit hook rejects commits without a session summary.
- Never run `goal-state.py` against this repo outside the goal loop; its tests use `tmp_path` repos.
- A rendered `goal.md` stays under 4,000 characters.
- No step edits spec.md, `.ai-sessions/decisions.md`, or `.gitignore`, or writes outside the `paths:` Invariant.
- A step that retires wording appends the phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step; grep first that the phrase matches no sentence that must stay.
- After each skill or agent edit, reread that file's frontmatter `description` and first paragraph against the new behavior.
- A foreground command that can run over two minutes (`just check` does) gets the Bash tool's ten-minute timeout, unpiped, so the exit code reported is the command's own; no `sleep`, timer, or polling loop.
- Prose follows the writing hard rules: no em or en dashes, straight quotes, Title Case headings, one sentence per line in committed Markdown.

## Success Metrics

- `just check` passes on Python 3.11 to 3.14 locally and in CI, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `validate-report.py` exits 1 on a report with a missing field, a non-`none` `Known-defects:` line, a piped `Tests:` command, a test command other than the dispatch's `Test:` line, an exit code that differs from the recorded run, and a working tree edited after the last recorded run.
- `validate-findings.py --batch <name>` exits 4 on a block with no `tree` or another `batch`, and the script exits 1 on a `block` finding with no `rule`.
- `check-artifacts.py spec.md` exits 0 on this repo's spec with D-0001 to D-0015, and exits 1 with `decision-uncited` when one tag is removed.
- `install-check.py` prints one JSON object in a BPE repo when the checkout is newer, and nothing in every other case its tests list.
- `.ai-sessions/research/rule-audit-0.7.10.md` holds the audit's conclusions, `tests/rules/` and `tests/test_rule_inventory.py` are gone, and the branch adds under 8,000 lines.
- `! grep -rn "Self-check return\|Known-defects return" bpe README.md CLAUDE.md` exits 0.
- `just loop-eval --dry-run` lists eleven scenarios.
- The live validator eval is good on at least 2 of 3 runs for each of the five fixtures, and the live loop eval reaches all eleven scenarios' paths with no report failing `--shape-only`.
- `bpe/.claude-plugin/plugin.json` reads 0.7.10, and the PR closes #65.
