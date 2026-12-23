# Plan: bpe 0.7.15 Simpler Fixes

Builds the `**Upcoming:**` item `simpler fixes` from spec.md (implements #83).
The scope is that item's `Planned (simpler fixes):` sentences in eight Goals entries: Goal Loop, Validation, Validator Eval, Planning, Claim Checks, Spec Authoring, Review Pages, and Issues.
Everything else in Goals is built and out of scope.
The spec's Invariants, Non-goals, and `**Deferred:**` list are this plan's fences: no step adds a setting for the number of passes, a pass 5, a second simplify round after pass 4, a line-count gate, a setting that brings the spec diff confirm back, a changed-only review for plan.md, or a simplify hint in implement mode or at pass 1, and no step edits spec.md.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed bpe 0.7.14 plugin, never `--plugin-dir ./bpe`.
Every section edits the loop's own scripts, references, or agents under `bpe/`; with the installed copy loaded, those edits change the repo and not the loop that is running.
So this run still stops on a `block` at pass 3, and its executor reports are checked by the installed `validate-report.py`, which knows no `Dropped:` field.

Start on a release branch (for example `release-0.7.15`), commit the spec.md and `.ai-sessions/decisions.md` changes the brainstorm left in the working tree with plan.md and todo.md, then run `/bpe:goal` (full) and `/goal @goal.md`.

The loop gate is `just check`, with `uv run pytest` as the quick command.
Sections 1 and 3 change files under `bpe/scripts/` or `tests/eval/`, which are full-command paths, so each of their batches runs the full matrix (about ten minutes a run).
Sections 2, 4, and 5 change Markdown and tests outside `tests/eval/`, so they run the quick command, and the final sweep opens with the full one.

The owner is away during the run, so a stop waits.
Each batch is one commit and leaves `just check` green, so a stop in any batch leaves every earlier batch finished and pushed.
The stops that need the owner are in the playbook's "## Stops" table; the likely ones here are a `block` at pass 3 in a contract batch, and an executor `Failure:` on a red full run.

## Current Status

- [ ] Section 1: Scripts
- [ ] Section 2: Loop Contract
- [ ] Section 3: Evals
- [ ] Section 4: Spec Writes and Review
- [ ] Section 5: Release

Ordering: Section 1 builds the three script changes the contract names, so Section 2 can point at commands that exist.
Section 2 rewrites the playbook, the executor protocol, and the agent files.
Section 3 teaches the two eval harnesses the new paths.
Section 4 is independent of the loop work and runs after it, so a stop there leaves the loop changes committed.
Section 5 bumps the version.

## Section 1: Scripts

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** scripts

### Step 1: Add the near-delta Subcommand to goal-state.py

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/scripts/goal-state.py` builds its subcommands in `build_parser()` and dispatches them in `run()`; `delta` is the nearest neighbor: it takes `base`, `head`, and a required `--findings` path, validates both ids with `TREE_ID.fullmatch`, reads the block with `read_block()`, and prints JSON.
`changed_lines()` already runs `git diff --numstat --no-renames <base> <head>` through the `git()` helper.
`delta` runs before the lookup of the recorded snapshot in `run()`, so it needs no snapshot; `near-delta` must sit before that lookup too.
The exit codes are `EXIT_OK` 0 and `EXIT_ERROR` 1, and `GoalStateError` is turned into exit 1 with a stderr message by `main()`.
Tests for the script live in `tests/test_goal_state.py`, which loads it by path and has a `repo` fixture that builds a scratch git repository.
The module docstring at the top of the script lists every subcommand.
Decided here, because the spec fixes only the first line and the word `unknown`: after `lines: +A -R`, each reported finding is one line, `<severity> <rule> <file>:<line>`, and a reported finding with no `line` is `unknown <severity> <rule> <file>`.
A binary file adds nothing to either count.

```text
1. RED: Write the unit tests first:
   - Modify tests/test_goal_state.py, in a new class TestNearDelta. Each test builds two trees in the scratch repo (commit a 30-line file, change line 12 in the working tree, and take the two tree ids with the script's own tree_id helper):
     - Test that with no --findings the output is exactly one line, "lines: +1 -1" for a one-line change.
     - Test that a block finding whose file and line are the changed line is printed as "block <rule> <file>:12".
     - Test that a block finding one line below the change (line 13) is printed.
     - Test that a block finding ten lines away (line 22) is not printed.
     - Test that a block finding with no line is printed as "unknown block <rule> <file>".
     - Test that a warn finding on the changed line is not printed, and that the same warn with a "harmless" key is printed as "warn <rule> <file>:12".
     - Test that an info finding on the changed line is not printed.
     - Test that a finding on the changed line number in a file the delta did not touch is not printed.
     - Test that a finding in a file the delta adds (the base tree has no such file) is printed for any line of the new file.
     - Test that a base that is not a tree id exits 1 with a message on stderr and prints nothing on stdout.

2. Document the subcommand:
   - Update the module docstring of bpe/scripts/goal-state.py: add near-delta to the subcommand list, with its two forms, its output lines, and its exit codes (0 for an answer, 1 for an error).

3. GREEN: Write the minimal code to make the tests pass:
   - In bpe/scripts/goal-state.py add a function near_delta(repo, base, head, block) that returns the output lines. It validates both ids the way delta() does, reads the added and removed counts from `git diff --numstat --no-renames`, and reads the hunk ranges of the head side from `git diff -U3 --no-renames <base> <head>` (the "+start,count" part of each "@@" header, per file, taken from the "+++ b/<path>" line).
   - A finding is reported when its severity is block, or it is warn and carries a "harmless" key, and its file (with a leading "./" removed) has a hunk whose head-side range holds its line. A finding of those two kinds with no line is reported as unknown. Every other finding is left out.
   - Pass None for the block when --findings is absent, and print only the lines: line.
   - Use descriptive names throughout; no single-letter variable names, in comprehensions and loops too.

4. RED: Add the command-line tests:
   - In tests/test_goal_state.py, test the subcommand through main(): "near-delta <base> <head>" prints the lines: line and exits 0; "near-delta <base> <head> --findings <file>" prints the lines: line and then the finding lines; a --findings path that does not exist exits 1.

5. GREEN: Wire the subcommand:
   - Add the near-delta parser in build_parser() (base, head, and an optional --findings path with help text that explains it), and dispatch it in run() beside delta, before the recorded-snapshot lookup.

6. REFACTOR: Keep one reader for the head-side hunk ranges, and reuse TREE_ID and the git() helper; add no helper that has a single caller unless it holds a separate concern.

7. Update documentation:
   - In bpe/README.md, add near-delta wherever the goal-state.py subcommands are listed.

8. Verify: run `uv run pytest tests/test_goal_state.py`, then the picked test command.
```

### Step 2: Accept the harmless Key in validate-findings.py

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/scripts/validate-findings.py` lists a finding's optional keys in `OPTIONAL_FINDING`, its output order in `FINDING_KEY_ORDER`, and its length caps in the `CAPS` table (`message` is 240 characters).
`check_owner_reason()` is the model for a key that belongs to one severity: it calls `fail()` (exit 1) when the key sits on the wrong severity.
`check_evidence()` accepts two evidence forms, `{command, expect, observed}` and `{consequence}`.
A structural problem exits 1, and a cap violation alone exits 3.
Tests live in `tests/test_validate_findings.py`.

```text
1. RED: Write the tests first:
   - Modify tests/test_validate_findings.py, in a new class TestHarmless:
     - Test that a warn finding with a rule, command evidence, and "harmless": "<reason>" exits 0, and that the canonical output keeps the key.
     - Test that "harmless" on a block finding exits 1 and names the key on stderr.
     - Test that "harmless" on an info finding exits 1.
     - Test that a warn with "harmless" and no rule exits 1.
     - Test that a warn with "harmless" and no evidence exits 1.
     - Test that a warn with "harmless" and {consequence} evidence exits 1, because a harmless bug is a shown one.
     - Test that an empty "harmless" string, and a value that is not a string, each exit 1.
     - Test that a "harmless" reason of 241 characters exits 3 when nothing else is wrong.
     - Test that a warn finding with no "harmless" key still exits 0 with no rule and no evidence, as before.

2. Document the key:
   - Update the module docstring of bpe/scripts/validate-findings.py to name the key and its four conditions.

3. GREEN: Write the minimal code:
   - Add "harmless" to OPTIONAL_FINDING and to FINDING_KEY_ORDER (after "evidence"), add a "harmless" entry to CAPS (240 characters), and add a check_harmless(prefix, finding) function called from check_finding(): the key is allowed only when severity is warn, must be a non-empty string, and requires a non-empty rule and evidence in the {command, expect, observed} form. Check the cap with check_cap().

4. RED: Add one integration test:
   - Test that a whole block holding one harmless warn and one block finding has verdict block and exits 0, and that the same block with verdict warn exits 1 (the consistency check is unchanged).

5. GREEN: No further code is expected; make the test pass if it does not.

6. REFACTOR: Keep the severity test in one place, and keep the error wording in the style of check_owner_reason().

7. Update documentation:
   - none here; Section 2 Step 1 adds the key to the findings schema table in bpe/references/validator-protocol.md.

8. Verify: run `uv run pytest tests/test_validate_findings.py`, then the picked test command.
```

### Step 3: Add the Dropped Field, the simplify Flag, and Two State Keys

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/scripts/validate-report.py` reads each report's required fields from the tables in `bpe/references/step-executor-protocol.md` at run time (`report_fields()`), so a new row in the "### Fix-Report" table makes the field required with no code change.
`tests/test_validate_report.py` builds its sample reports from those tables (`FIELDS = {kind: VR.report_fields(kind) ...}`), so a new row reaches every sample; read how the builder picks a default value before adding the row.
`bpe/agents/step-executor.md` holds the Fix-Report template the executor emits, with `Deferred:` and `Reproduced:` lines.
`tests/test_loop_eval.py` holds one full Fix-Report sample that includes `Reproduced: none` (near line 1842), which the harness's shape check reads.
`validate()` in `validate-report.py` takes keyword arguments `shape_only`, `test_cmd`, `state`, and `repo`, and `build_parser()` defines `--state`, `--repo`, `--test-cmd`, and `--shape-only`.
`BATCH_SCOPED` in `bpe/scripts/goal-state.py` lists the keys `start-batch` clears; `append` adds a value to a list key.
Decided here: the state key `simplify_lines` (a list, one `lines:` line per simplify round) keeps the line count for a finalize sent from a fresh context, and `dropped` is a list too, so each round's dropped cases add to it.
The `Dropped:` value is `none`, or `<file>: <case>` entries separated by `; `.
The installed 0.7.14 script checks this run's own reports, so the new row does not change what the running loop accepts.
Three sentences list the fields a Report return quotes and repeats, as "`Delta:`, `Sites:`, `Deferred:`, and `Reproduced:`": Per Turn step 4 of `bpe/references/validator-protocol.md`, the Report return bullet under "Per-mode additions" in `bpe/references/step-executor-protocol.md`, and the sentence above the `fix` table of "### Reports From a Return" (it lists `Sites:`, `Deferred:`, and `Reproduced:`).
`tests/test_agent_prompts.py` pins all three wordings (near lines 183, 233, and 235).

```text
1. RED: Write the tests first:
   - Modify tests/test_validate_report.py:
     - Test that a Fix-Report with no Dropped: line exits 1 and names the field.
     - Test that a Fix-Report with "Dropped: none" exits 0 with and without --simplify.
     - Test that a Fix-Report with "Dropped: tally/cli.py: the two-tab race" exits 1 without --simplify, with a message that says a case may be dropped only in a simplify round.
     - Test that the same report exits 0 with --simplify.
     - Test that an Implement-Report and a Finalize-Report need no Dropped: line.
     - Test that --shape-only still refuses a Fix-Report with no Dropped: line and does not apply the --simplify rule.
   - Modify tests/test_goal_state.py:
     - Test that start-batch clears "dropped" and "simplify_lines".
     - Test that `append dropped "<entry>"` twice leaves a two-item list that `show` prints.

2. Document the field:
   - In bpe/references/step-executor-protocol.md, add a row to the "### Fix-Report" table, after the `Deferred:` row: `Dropped:` is `none`, or each case a simplify round dropped as `<file>: <case>` entries separated by `; `; anything but `none` is refused unless the round's dispatch carried `Simplify:`. Add a `Dropped:` row to the `fix` table under "### Reports From a Return" (the first report's value, repeated), and add `Dropped:` to the sentence above that table and to the Report return bullet under "Per-mode additions".
   - In bpe/references/validator-protocol.md, Per Turn step 4, add `Dropped:` to the sentence that lists what a Fix-Report's Report return line quotes.
   - In tests/test_agent_prompts.py, update the three assertions that pin those field lists to the lists with `Dropped:`.
   - In bpe/agents/step-executor.md, add a `Dropped:` line to the Fix-Report template, after `Deferred:`.

3. GREEN: Write the minimal code:
   - In bpe/scripts/validate-report.py add a --simplify flag (action store_true, help that says the round's dispatch carried Simplify:) and a keyword argument simplify on validate(). For a Fix-Report whose Dropped: value is not "none", add a problem unless simplify is true. Skip that rule under --shape-only.
   - In bpe/scripts/goal-state.py add "dropped" and "simplify_lines" to BATCH_SCOPED.
   - Give the sample-report builder in tests/test_validate_report.py the value "none" for Dropped:, and add "Dropped: none" to the Fix-Report sample in tests/test_loop_eval.py.

4. RED: Add the wording tests:
   - In tests/test_agent_prompts.py, test that the Fix-Report template in bpe/agents/step-executor.md holds a Dropped: line, and that the "### Fix-Report" table in the protocol holds a `Dropped:` row.

5. GREEN: Make them pass with the edits of sub-step 2.

6. REFACTOR: Keep the Dropped: rule beside check_known_defects(), in the same shape.

7. Update documentation:
   - Update the module docstrings of both scripts for the flag and the two keys.

8. Verify: run `uv run pytest tests/test_validate_report.py tests/test_goal_state.py tests/test_agent_prompts.py tests/test_loop_eval.py`, then the picked test command.
```

## Section 2: Loop Contract

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** single

### Step 1: Grade a Harmless Shown Bug as a Warn (task)

**Batch:** contract-a

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/references/validator-protocol.md` grades severity under "## Severity guidance".
Three places there say shown, reachable wrong behavior is a `block` whatever the harm: the `block` bullet of "The levels", the sentence that starts "The rule is symmetrical for a defect the run can fix:" (it ends "is never graded below `block`."), and, under "### Re-Check", the sentence "A deferred `block` is never regraded, whatever the reason: shown, reachable wrong behavior stays a `block`".
`bpe/agents/validator.md` restates it in the fourth bullet of "## Hard invariants" ("The one exception to grading shown, reachable wrong behavior `block` is `pre-existing-large`"), and `bpe/agents/final-validator.md` has a "## Severity" paragraph with the same wording.
The findings schema table is under "## Findings schema (canonical)", and step 8 of "### Procedure" lists the finding keys.
`tests/test_agent_prompts.py` pins the sentence that ends "behavior is never graded below `block`." near line 475.
Section 1 Step 2 added the `harmless` key to `validate-findings.py`.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/agents/validator.md, bpe/agents/final-validator.md, tests/test_agent_prompts.py, tests/retired-phrases.txt
   - Desired end state: the protocol states the harmless-bug rule once, the two agent files point at it, and no file says shown, reachable wrong behavior is always a block.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first. In tests/test_agent_prompts.py, replace the assertion that pins "behavior is never graded below `block`." with tests that: "## Severity guidance" holds the words "loses, changes, or exposes no data", "blocks no action", and "corrects itself"; it names the `harmless` key; the findings schema table has a `harmless` row; and the text "never graded below" appears in neither bpe/references/validator-protocol.md nor the two validator agent files. Run `uv run pytest tests/test_agent_prompts.py` and see them fail.
   - In "## Severity guidance", add the rule after the three levels: a shown bug is a `warn` when it loses, changes, or exposes no data, blocks no action, and corrects itself (for example a counter that is off by one until the next reload); all three must hold, and the finding carries `harmless` with the reason, a `rule`, and `{command, expect, observed}` evidence. Say that it is fixed in the pass that finds it, like every `warn`, and that every other shown, reachable wrong behavior stays a `block`.
   - Rewrite the sentence that starts "The rule is symmetrical for a defect the run can fix:" so it names two exceptions, the harmless bug and `pre-existing-large`, and keep the sentence about `decision`.
   - In the `block` bullet of "The levels", add that a harmless bug is the exception below.
   - Under "### Re-Check", change "shown, reachable wrong behavior stays a `block`" to say a deferred `block` is never regraded to `info`.
   - Add a `harmless` row to the finding table of "## Findings schema (canonical)" (string, `warn` only, at most 240 characters, needs `rule` and command evidence), and add `harmless` to the key list in step 8 of "### Procedure".
   - In bpe/agents/validator.md, rewrite the fourth hard invariant so it names both exceptions and points at "## Severity guidance". Make the same change to the "## Severity" paragraph of bpe/agents/final-validator.md.
   - Add this line to tests/retired-phrases.txt: "is never graded below `block`".

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py tests/test_retired_phrases.py` exits 0, and `! grep -rn "never graded below" bpe README.md CLAUDE.md` exits 0.

5. Document:
   - none beyond the files above.
```

### Step 2: Add the Simplify Round and Pass 4 to the Playbook (task)

**Batch:** contract-a

**NOTE**: Facts read from the tree on 2026-12-22.
All of these are in `bpe/references/validator-protocol.md`.
"## Per-batch dispatch flow" step 5 says "pass 3 with a `block`: stop the loop".
Per Turn step 6 holds the verdict handling, the `Repeated class:` rule, the delta-check routing, and the sentence "A `block` at pass 3 => Failure".
Per Turn step 7b ends "A red finalize after pass 3, or a non-test failure => RESUME, STOP."
"## Stops" has the rows "A `block` at pass 3 (see \"Rounds\")", "A finalize test failure after pass 3 (playbook step 7b)", and "A `block` at the final sweep's pass 3".
"## Rounds" opens with "A batch gets one review, a confirm when a fix was not confined, one more confirm at most, and a stop only for a `block` at pass 3." and "Three passes are the whole loop."; its subsection "### Pass 3, the Last Confirm" says a `warn` "finalizes with no pass 4" and a `block` stops; "### Last Verdict" lists "the pass-3 fix round" under `warn`.
"## Finalize-red recovery" ends "Halt the loop with RESUME when the red finalize comes after pass 3".
"## Final Sweep" has the verdict bullets "`block` or `warn` at pass 1 or 2" and "A `block` at pass 3: Failure", the sentence "Passes 2 and 3 are confirms", the phrase "uses none of the sweep's three passes", and "every sweep fix before pass 3 gets a confirm".
"### Thorough Passes" says "the batch has three passes at most", and "### What the Orchestrator Does with Your Output" says "stops with Failure (a `block` at pass 3)".
`tests/test_agent_prompts.py` pins "When that round was the pass-3 round, its still-deferred entries are recorded with them." (near line 466) and "uses none of the sweep's three passes" (near line 1053).
Per Turn step 7b's own trigger, "before pass 3, that is `iter` 0, 1, or 2", does not change, and `bpe/templates/goal.md.tmpl` names pass 3 only for that trigger, so the template is not edited.
Section 1 added `goal-state.py near-delta`, the state keys `dropped` and `simplify_lines`, and `validate-report.py --simplify`.
Decided here, where the spec leaves the mechanics open: the `Simplify:` line holds the rules separated by `, `; a round whose dispatch carries the line is a simplify round; and a `Repeated class:` line may also start at pass 4, since a pass-4 `warn` round is the last.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, tests/test_agent_prompts.py, tests/retired-phrases.txt
   - Desired end state: the playbook runs up to four passes, starts a simplify round by the two triggers, sends every simplify round to the next pass, and stops only on a block at pass 4. The same holds for the final sweep.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_agent_prompts.py. Test that "## Rounds" has a heading "### Pass 4, the Last Confirm" and that the pass 3 heading no longer says "the Last Confirm"; that Per Turn step 6 names `goal-state.py near-delta` and the `Simplify:` line; that "## Stops" has a row that starts "| A `block` at pass 4" and no row that starts "| A `block` at pass 3"; that the text "Three passes are the whole loop" and "no pass 4" are gone from the file; and update the two pinned sentences named in the NOTE to the new wording once it is written. Run the file and see the new tests fail.
   - Per Turn step 6, add a "Simplify check" before the fix dispatch. At pass 2 or 3, when the state's `fix_delta` is a pair, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py near-delta <base> <head> --findings <this pass's saved block>`; each line it prints that does not start with `unknown` or `lines:` names a rule for the `Simplify:` line. At pass 3, every `block` finding's rule goes on the line as well, wherever the finding sits. With no rule, the dispatch carries no `Simplify:` line and is a plain fix round. A synthesized `finalize-test-failure` or `full-test-failure` block never gets the check or the line. Nothing simplifies at pass 1 or at pass 4. Exit 1 from near-delta is the orchestrator's own error: echo the message, echo RESUME, STOP.
   - Per Turn step 6, say how a simplify round is routed: no delta check, never confined, and the next turn dispatches the next pass (`set iter=<n+1>`), so a round at pass 3 leads to pass 4. Its reports go through `validate-report.py` with `--simplify`, on the first report and on a Report return. When its Fix-Report passes: append each `Dropped:` entry with `goal-state.py append dropped "<entry>"`, and run `goal-state.py near-delta <base> <head>` on the report's `Delta:` pair and append the line it prints with `goal-state.py append simplify_lines "pass <n>: <line>"`.
   - Per Turn step 6, change the `Repeated class:` rule: it applies at pass 2, 3, or 4, and a rule that is on the `Simplify:` line is left off the `Repeated class:` line.
   - Per Turn step 6, replace "A `block` at pass 3 => Failure" with: a `block` at pass 3 gets a simplify round and pass 4, and a `block` at pass 4 => Failure ("## Stops"), echo the unresolved findings with their evidence, echo RESUME, STOP. Rewrite the sentences there that call three passes the whole loop.
   - Per Turn step 1b and the Recovery list of "## Interrupted dispatches": add `dropped` and `simplify_lines` to the state keys named.
   - Per Turn step 5: add `Dropped:` (the state's `dropped`, left out when it is empty or absent) to the confirm fields.
   - Per Turn step 7b: change the last sentence to "A red finalize after pass 3 or pass 4, or a non-test failure => RESUME, STOP." Make the same change to the last paragraph of "## Finalize-red recovery" and to the Stops row for a finalize test failure. Leave the "before pass 3" trigger as it is.
   - "## Per-batch dispatch flow" step 5: replace the pass-3 stop with the simplify round and the pass-4 stop.
   - "## Stops": replace the two pass-3 `block` rows with pass-4 rows, and add a row for near-delta exit 1.
   - "## Rounds": rewrite the opening sentences for four passes; add "### Simplify Rounds" after "### Pass 2, Confirm" holding the two triggers, the three-line reach of `git diff -U3`, the rule that a pass-2 round does not use up the pass-3 one, and the rule that every simplify round is followed by a pass; rename "### Pass 3, the Last Confirm" to "### Pass 3, Confirm" and rewrite its verdicts (`clean` or only `info`: finalize; a `warn` with no `Simplify:` line: one fix round and finalize, as before; a `warn` whose round carries `Simplify:`: pass 4; a `block`: a simplify round and pass 4, a deferred `block` included); add "### Pass 4, the Last Confirm" (it runs only after a simplify round at pass 3, carries the confirm fields with the pass 3 block as `Previous findings:`, and its verdicts are `clean` or only `info`: finalize; `warn`: one plain fix round, no delta check, the pair on `unconfirmed_deltas` except in step mode, deferred findings carried to finalize, and finalize with `Last verdict: warn`; `block`: stop with a Failure). In "### Pass 2, Confirm" add `Dropped:` to the field list. In "### Last Verdict", add the pass-4 fix round to the `warn` bullet.
   - "### Finalize-Red and Info Findings": say that when the batch finalizes, each entry of the state's `dropped` rides in the `Info findings:` block as an owner item with `owner_reason: decision`, `rule: simplify-dropped`, the entry's file, and the case as the message, and each `simplify_lines` entry rides in the block as a plain line for the commit body, like a `<base>..<head>` pair line.
   - "## Final Sweep": the sweep follows the same rules with cold dispatches. Rewrite "Passes 2 and 3 are confirms" for a possible pass 4, the verdict bullets (a `block` at pass 3 gets a cold fix with `Simplify:` and then pass 4; a `block` at pass 4 is the Failure; a `warn` at pass 4 ends the sweep as the pass-3 `warn` does today), "uses none of the sweep's three passes", and "every sweep fix before pass 3 gets a confirm".
   - "### Thorough Passes" and "### What the Orchestrator Does with Your Output": four passes at most, and the stop is a `block` at pass 4.
   - "### The Needs-You List": say a dropped case is listed through its owner item.
   - Add these lines to tests/retired-phrases.txt: "Three passes are the whole loop" and "the batch has three passes at most". Do not add "finalizes with no pass 4" here: bpe/README.md still holds it until Step 4 of this section, which retires it.
   - Read the whole file once more from "## Orchestrator Playbook" to "## Final Sweep" and fix every remaining sentence that states pass 3 as the last pass or a pass-3 `block` as the stop.

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py tests/test_retired_phrases.py` exits 0, and `! grep -n "Three passes are the whole loop\|no pass 4\|block. at pass 3 => Failure" bpe/references/validator-protocol.md` exits 0.

5. Document:
   - none beyond the files above; Step 4 of this section updates the READMEs, CLAUDE.md, and the goal skill.
```

### Step 3: Say What a Simplify Round Lets the Executor and the Validator Do (task)

**Batch:** contract-b

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/references/step-executor-protocol.md` "### Fix Procedure" step 3 says "Prefer the `suggested_fix` field when present and correct", holds the `Repeated class:` exception, and says to defer a finding whose fix would break the plan step or a spec fence.
Its "### Fix-Report" table says `Iter:` is "(1 to 3)", and Section 1 Step 3 added the `Dropped:` row.
Its "### Finalize Procedure" step 3 writes each `Info findings:` entry as an owner item and puts a `<base>..<head>` pair line in the commit body only; step 4 builds the commit body.
`bpe/references/validator-protocol.md` "### Re-Check" tells the validator how to rule on `Deferred:`; "### Procedure" step 6 lists what a pass reports.
`bpe/agents/validator.md` lists the confirm fields under "## Inputs the orchestrator gives you", and `bpe/agents/final-validator.md` names them in its "Re-check after sweep fixes" bullet.
`bpe/agents/step-executor.md` describes fix mode in a short section whose contract line starts "Contract: dirty tree in and out".
Decided here: the validator reports a drop that does not hold under `rule: simplify.dropped-case`.

```text
1. Scope:
   - Artifact(s): bpe/references/step-executor-protocol.md, bpe/references/validator-protocol.md, bpe/agents/validator.md, bpe/agents/final-validator.md, bpe/agents/step-executor.md, tests/test_agent_prompts.py
   - Desired end state: the executor knows what a `Simplify:` line allows and how to report a dropped case, and the validator knows what to say about a finding in the last fix's lines and how to rule on a dropped case.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_agent_prompts.py. Test that "### Fix Procedure" names the `Simplify:` line, the words "fewer states and branches", and "files the batch touched"; that it says a case spec.md or the plan step names is deferred; that the `Iter:` row says "(1 to 4)"; that "### Re-Check" names `Dropped:` and `simplify.dropped-case`; that bpe/agents/validator.md lists `Dropped:` among the confirm fields; and that "### Finalize Procedure" names `simplify-dropped` and the `lines:` line. Run the file and see them fail.
   - bpe/references/step-executor-protocol.md, "### Fix Procedure" step 3: add the rule for a dispatch that carries `Simplify: <rule>[, <rule>]`. For each finding it names, the executor may restructure or delete code in files the batch touched (the files of `git diff HEAD --name-only` plus the untracked paths, and no other file), and it prefers the version with fewer states and branches over another patch, even when the finding has a `suggested_fix`. It may drop a case that neither spec.md nor the plan step names, when the code then fails safely and tells the user, and it lists each dropped case in `Dropped:` as `<file>: <case>`. A case that spec.md or the plan step names is never dropped: the finding is deferred with the conflict as the reason. A dispatch with no `Simplify:` line allows none of this, and its report reads `Dropped: none`. Say that a `Simplify:` line and a `Repeated class:` line never name the same rule.
   - Same file: change the `Iter:` row to "(1 to 4)"; in "### Finalize Procedure" step 3, say a `simplify-dropped` entry of the `Info findings:` block is written as an owner item like any other; in steps 3 and 4, say a line of the block that starts `pass ` and holds `lines:` is a simplify round's line count and goes in the commit body only, with no bullet.
   - Same file: read "## Mode contracts" and "### Reports From a Return" and fix any sentence the new rule makes false.
   - bpe/references/validator-protocol.md, "### Re-Check": add the confirm rule for a finding that sits in the last fix's lines (inside `git diff -U3 <base> <head>` of `Fix delta:`): name the cause, say in `suggested_fix` what could be deleted or merged so that it cannot happen, and suggest a patch only when nothing can. Add the ruling on `Dropped:`: for each entry, read spec.md and the plan step; when either names the case, or the code does not fail safely and tell the user, report a `block` under `rule: simplify.dropped-case` with evidence; a drop that holds draws no finding.
   - bpe/agents/validator.md: add `Dropped:` to the confirm fields (the cases a simplify round dropped; rule on each per "### Re-Check"; absent when none), and one sentence in "## Procedure" that points at the simplify suggestion rule. bpe/agents/final-validator.md: add `Dropped:` to the confirm fields its "Re-check after sweep fixes" bullet names.
   - bpe/agents/step-executor.md: in the fix mode section, add one sentence that a `Simplify:` line changes what a fix may do and that the rule is in "### Fix Procedure".

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py` exits 0, and `grep -c "Simplify:" bpe/references/step-executor-protocol.md` prints a number above 0.

5. Document:
   - none beyond the files above.
```

### Step 4: Bring the Docs and the Goal Skill in Line (task)

**Batch:** contract-b

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/README.md` has a Mermaid diagram of the loop with the edge labels "block before pass 3, or warn", "confined fix, or a warn at pass 3", and "block at pass 3", and below it the sentences "A third pass is the last; the only stop the review loop itself produces is a `block` at that pass" and "A `warn` at pass 3 gets one fix round and finalizes with no pass 4."
`README.md` says "Only a `block` at the third pass stops the review loop".
`CLAUDE.md` says "a third pass is the last" and "the only stop the loop itself produces is a `block` at pass 3".
`bpe/skills/goal/SKILL.md` has a bullet that starts "A `block` at pass 3: read the finding and its evidence"; its sentence about a finalize `Failure:` "before pass 3" stays true and is not changed.
`bpe/scripts/goal-run-report.py` prints a "Pass 3" column that says whether a batch reached pass 3; that stays true and the script is not changed.
The retired-phrases test scans `bpe/`, `README.md`, and `CLAUDE.md`.

```text
1. Scope:
   - Artifact(s): bpe/README.md, README.md, CLAUDE.md, bpe/skills/goal/SKILL.md, tests/test_agent_prompts.py, tests/retired-phrases.txt
   - Desired end state: no doc names pass 3 as the last pass, and each describes the simplify round, pass 4, and the harmless-bug rule in a sentence or two.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: uv run pytest, grep, the Mermaid CLI when it is installed

3. Do the work:
   - Write the tests first, in tests/test_agent_prompts.py: the text "block at pass 4" is in the Mermaid block of bpe/README.md; "A third pass is the last" is in neither README nor CLAUDE.md; bpe/skills/goal/SKILL.md has a bullet that starts "A `block` at pass 4". Run the file and see them fail.
   - bpe/README.md: update the three diagram labels (a `block` at pass 3 leads to a simplify round and pass 4, and the Failure node is a `block` at pass 4), rewrite the two sentences below the diagram, and add two sentences: what starts a simplify round, and that a harmless shown bug is a `warn`. When `mmdc` is on PATH, render the diagram once to check its syntax.
   - README.md: rewrite the sentence about the third pass.
   - CLAUDE.md: rewrite the two sentences under "### The Goal Loop" that name the third pass, and add one sentence on the simplify round and `goal-state.py near-delta`. Add `near-delta` to the description of `goal-state.py` under "### Layout Under `bpe/`".
   - bpe/skills/goal/SKILL.md: change the bullet "A `block` at pass 3:" to pass 4, and say the batch got a simplify round first.
   - Add these lines to tests/retired-phrases.txt: "A third pass is the last" and "finalizes with no pass 4".
   - Run `grep -rn -i "pass 3\|third pass" bpe README.md CLAUDE.md` and read every hit; fix any that still states pass 3 as the last pass or as the stop, and leave the ones that are true (the 7b trigger, the run report's column, a pass-3 `warn`).

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py tests/test_retired_phrases.py` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.

5. Document:
   - none beyond the files above.
```

## Section 3: Evals

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** single

### Step 1: Add the harmless-bug Seeded Fixture

**Batch:** evals-a

**NOTE**: Facts read from the tree on 2026-12-22.
`tests/fixtures/seeded/` holds five fixtures over the clean `base/` project, and `tests/fixtures/seeded/README.md` documents each one and the `key.json` fields.
`tests/fixtures/seeded/fix-now/` is the nearest model: `change.patch`, one setup patch, two reference-fix patches, and a `key.json` whose expected items carry `id`, `severity`, `file`, `line`, `scope`, `sites`, `probe`, and `reference_fix`.
A probe exits non-zero while its defect is present and 0 after its reference fix.
`tests/eval/score_findings.py` reads the optional `min_severity` and `owner_reason` of an expected item, and an expected item with no `min_severity` matches only a finding of the same severity, so a `block` on a `warn` item is a miss.
`tests/eval/run_validator_eval.py` lists the fixtures by directory, so a new directory with a `key.json` joins the eval with no code change.
`tests/test_seeded_fixtures.py` parametrizes its shape, probe, and reference-fix tests over every fixture, has one class per special fixture (`TestLinterUse`, `TestFixNow`), names four fixtures in `test_the_other_fixtures_declare_no_linters`, and opens with a comment that says "five seeded validator fixtures".
The base CLI is `tests/fixtures/seeded/base/tally/cli.py`: it reads the rows, prints `total: <n>`, and exits 0 or 2.
`CLAUDE.md` says the eval has five fixtures.
Decided here, because the spec fixes only what the two defects must be: the change adds a `--progress` option that prints `row <i> of <n>` to stderr while it reads, and a `--skip-zero` option that leaves rows with amount 0 out of the output.

```text
1. RED: Write the scorer tests first:
   - Modify tests/test_score_findings.py:
     - Test that an expected warn item with "harmless": true matches a warn finding at that place that carries a non-empty "harmless" string.
     - Test that the same item is a miss when the finding has no "harmless" key.
     - Test that the same item is a miss when the finding is a block.
     - Test that "harmless": true on an expected item whose severity is not warn raises ScoreError.
     - Test that "harmless" with a value that is not a boolean raises ScoreError.

2. Document the fixture:
   - In tests/fixtures/seeded/README.md, add a section for harmless-bug in the form of the fix-now section, add `harmless` to the list of optional expected-item fields, and change the count of fixtures.

3. GREEN: Write the minimal scorer code:
   - In tests/eval/score_findings.py, read an optional boolean "harmless" on an expected item (warn items only) and require a non-empty "harmless" string on the matched finding. Update the module docstring.

4. RED: Add the fixture tests:
   - In tests/test_seeded_fixtures.py add a class TestHarmlessBug: the key expects exactly two items, one warn with "harmless": true and one block; with change.patch applied, `tally --progress` on a three-row file prints a final progress line whose count is wrong while `total:` is right and the exit code is 0; with change.patch applied, `tally --skip-zero` on a file with a zero-amount row prints a total that is right and drops that row from a listing the option also prints, or otherwise loses the row from the output. Add "harmless-bug" to the parametrized list of test_the_other_fixtures_declare_no_linters, and change the opening comment to six fixtures.

5. GREEN: Build the fixture under tests/fixtures/seeded/harmless-bug/:
   - change.patch adds both options to tally/cli.py (and tally/ledger.py when needed), with tests, as a change that reads as ordinary work. The harmless defect: the `row <i> of <n>` lines on stderr are off by one in a way the final `total:` line on stdout corrects in the same run, so no data is lost, changed, or exposed, no action is blocked, and the output the user acts on is right. The data-loss defect: `--skip-zero` also drops a row whose amount is not 0 (for example a negative amount, or the row after a zero row), so the printed total is wrong.
   - fix-harmless.patch and fix-lost-row.patch are the two reference fixes, each applying on top of change.patch.
   - key.json: "pass": "review", no setup, two expected items with the line numbers the patch gives them, a probe for each that exits non-zero with the defect and 0 after its reference fix, "harmless": true on the warn item, and no forbidden items.
   - Make every parametrized test of tests/test_seeded_fixtures.py pass for the new fixture.

6. REFACTOR: Keep the patch small and plain; the fixture measures grading, not reading skill.

7. Update documentation:
   - CLAUDE.md: change the fixture count and add one sentence for the sixth fixture under "### Tests and the Validator Eval".

8. Verify: run `uv run pytest tests/test_score_findings.py tests/test_seeded_fixtures.py tests/test_run_validator_eval.py`, then the picked test command. Do not run `just validator-eval`; it calls a model and is run by the owner after the loop.
```

### Step 2: Teach the Loop Harness the Simplify Paths

**Batch:** evals-b

**NOTE**: Facts read from the tree on 2026-12-22.
`tests/eval/canned_findings.py` holds the stand-in validator's findings: `FINDING_TEXTS` (keys `alias`, `test`, `changelog`, `legacy`), `SCENARIOS` (a tuple of three passes per scenario; `pass3-block` is block, block, block, and `resume` is the same tuple), `SWEEP_SCENARIOS`, `PASSES = (1, 2, 3)`, and `build_block()`, which indexes the tuple by `iteration - 1`.
The `alias` finding names `tally/cli.py` line 21 and asks for a `-c` short alias; the `test` and `changelog` findings carry no line.
`tests/eval/run_loop_eval.py` takes its scenario names from `canned_findings.SCENARIOS`, runs two sessions for `resume` (`SESSIONS = {"resume": 2}`), and decides whether a scenario was reached with one function per scenario (`reached_pass3_block`, `reached_resume`, and the rest) held in one mapping.
Its module docstring names "The twelve scenarios".
`tests/eval/loop/note-template.md` has three tables with a `pass3-block` row, `tests/fixtures/seeded/README.md` has a scenario table with `pass3-block` and `resume` rows, and `CLAUDE.md` lists the twelve scenarios by name.
`tests/test_loop_eval.py` builds fake transcripts (`pass3_warn_run`, a pass-3 block run near line 1720, and `RESUME_STOP`, which says "The batch stopped at pass 3 with a block.").
The stand-in runs the canned script from the scratch repo's root, so the script can read the scratch project's files.

```text
1. RED: Write the canned-findings tests first:
   - Modify tests/test_loop_eval.py (the tests that cover canned_findings):
     - Test that the scenario names hold "pass4-block" and "simplify" and no "pass3-block".
     - Test that "pass4-block" returns a block at each of passes 1 to 4, with a different file or rule at each pass.
     - Test that "resume" plays the same passes as "pass4-block".
     - Test that "simplify" returns a block at pass 1, a block at pass 2 on tally/cli.py whose line is the line of that file that holds "-c" in the current directory, and a clean block at pass 3.
     - Test that when tally/cli.py holds no "-c" the pass-2 finding of "simplify" falls back to the alias finding's line.
     - Test that every other scenario returns a clean block at pass 4.
     - Test that --iter accepts 4 and refuses 5.

2. Document the scenarios:
   - Update the module docstrings of tests/eval/canned_findings.py and tests/eval/run_loop_eval.py: thirteen scenarios, what pass4-block and simplify play, and that resume follows the pass-4 stop.

3. GREEN: Write the minimal canned-findings code:
   - In tests/eval/canned_findings.py: set PASSES to (1, 2, 3, 4); make build_block() return a clean block for a pass beyond a scenario's tuple; rename "pass3-block" to "pass4-block" with a fourth block finding (add one FINDING_TEXTS entry that asks for one more addition the scratch plan neither asks for nor forbids, with its own rule); point "resume" at it; add "simplify" with a second finding on tally/cli.py (a new FINDING_TEXTS entry with its own rule, whose line build_finding() takes from the file as the test says).

4. RED: Add the harness tests:
   - In tests/test_loop_eval.py: a fake transcript of a pass4-block run (four validator dispatches, a pass-3 fix dispatch whose prompt holds "Simplify:", a pass-4 block, and a RESUME stop) is reached; the same transcript without "Simplify:" in the pass-3 fix prompt is not reached; a transcript that stops at pass 3 is not reached. A fake transcript of a simplify run (a `goal-state.py near-delta` call in the orchestrator's Bash calls before the pass-2 fix, a pass-2 fix prompt with "Simplify:", a clean pass 3, and a finalize) is reached; without the near-delta call, or without the line, it is not. A resume run is reached when its first session takes the pass4-block path.

5. GREEN: Wire the harness:
   - In tests/eval/run_loop_eval.py: rename reached_pass3_block to reached_pass4_block and make it require the four passes, the "Simplify:" line in the pass-3 fix dispatch, and the stop; add reached_simplify; update reached_resume and the mapping; update every message that names the pass-3 stop.
   - Update RESUME_STOP and the pass-3 block transcript builders in tests/test_loop_eval.py to the pass-4 path.

6. REFACTOR: Use one reader for "does this fix dispatch prompt hold a Simplify: line", shared by the two reached checks.

7. Update documentation:
   - tests/eval/loop/note-template.md: rename the pass3-block rows, add simplify rows, and add the dropped case to the list of paths the harness cannot reach, with the reason (no stand-in executor).
   - tests/fixtures/seeded/README.md: update the scenario table.
   - CLAUDE.md: thirteen scenarios, the two names, and one sentence on how each counts as reached.
   - justfile: update the loop-eval comment when it names a count.

8. Verify: run `uv run pytest tests/test_loop_eval.py`, then `just loop-eval --dry-run`, then the picked test command. Do not run `just loop-eval` without --dry-run; it calls a model and is run by the owner after the loop.
```

## Section 4: Spec Writes and Review

**Tools:**
- Skills: plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** single

### Step 1: Check the Folded Entries at Archive Time (task)

**Batch:** writes-a

**NOTE**: Facts read from the tree on 2026-12-22.
The Archive routine is the "### Archive routine" section of `bpe/skills/plan/SKILL.md`, six numbered steps and an "Ending early" paragraph; step 3 builds the scratch spec and runs the fold-in, and step 4 runs `check-artifacts.py` and shows the diff.
Its canonical definition is "## Plan Archives" in `bpe/references/session-management.md`, a four-item routine.
`bpe/references/claim-check-protocol.md` opens by naming two dispatchers ("`/bpe:plan` and merge-mode `/bpe:brainstorm` dispatch the checker"), repeats that in "## Roles" item 1, defines the spec-mode dispatch fields under "## Dispatch Fields", and holds the dispatch handling under "## What the Dispatching Skill Does".
`bpe/agents/claim-checker.md` describes itself as dispatched by `/bpe:plan` (mode=plan) and by merge-mode `/bpe:brainstorm` (mode=spec).
`bpe/skills/brainstorm/SKILL.md` "## Drift Check (Merge Mode)" is the model for putting a mismatch to the user.
The plan skill's frontmatter does not list `goal-state.py base` among commands it already runs; read its `allowed-tools` line, when it has one, before adding a command.
`tests/test_claim_checks.py` holds the wording tests for the claim checks.

```text
1. Scope:
   - Artifact(s): bpe/skills/plan/SKILL.md, bpe/references/session-management.md, bpe/references/claim-check-protocol.md, bpe/agents/claim-checker.md, bpe/README.md, CLAUDE.md, tests/test_claim_checks.py
   - Desired end state: `/bpe:plan --archive` dispatches the claim checker over the entries it folded, puts each mismatch to the user, and rewrites a sentence the item replaced.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_claim_checks.py: the Archive routine in bpe/skills/plan/SKILL.md names `bpe:claim-checker`, `Mode: spec`, and `goal-state.py base`; it says the check runs for a plan that did not converge too, and names no flag that skips it; bpe/references/claim-check-protocol.md names `/bpe:plan --archive` as a dispatcher in its opening lines and in "## Roles"; "## Plan Archives" in the reference names the check; and the routine says a sentence the item's behavior replaces is rewritten. Run the file and see them fail.
   - bpe/references/claim-check-protocol.md: name `/bpe:plan --archive` as the third dispatcher in the opening lines and in "## Roles"; add a section "## The Archive Check" that says which entries the archive names (those that held the item's `Planned (ITEM):` sentences or took a deviation, plus each entry whose Feature Status row names, in its Docs or Code cell, a file the branch changed or a directory above one; the changed files are those of `git diff --name-only $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)`, and when `base` exits 1 only the first group is checked), that `Spec:` is the scratch spec, that `Bullets:` is `none`, and what the skill does with each `block` (one question with its evidence; on "spec wrong" the sentence is rewritten in the scratch spec; on "code wrong" the entry gets a `Known gap:` sentence that names the issue the user gives or says no issue tracks it yet) and each `info` (listed for the user). For a plan that did not converge, a `Planned (ITEM):` sentence the code has built is reported as built, as "## Comparing a Goals Entry Against the Code" already says.
   - bpe/references/session-management.md, "## Plan Archives": add the check to the routine as its own item after the fold-in and before the delete, and add to the fold-in's description that each sentence the item's behavior replaces is rewritten and never left beside the new one. Make the same addition where "Goals Section (spec.md)" describes the fold-in, when it restates it.
   - bpe/skills/plan/SKILL.md, "### Archive routine": in step 3, add the rewrite rule to the fold-in. Add the check between the fold-in and the checker run of step 4: run `goal-state.py tree`, dispatch `bpe:claim-checker` with the Agent tool and the fields `Mode: spec`, `Spec: <scratch>/spec.md`, `Entries:`, `Bullets: none`, and `Iteration: 1`, run `goal-state.py tree` again, and handle the block as "## What the Dispatching Skill Does" and "## The Archive Check" in the reference say. A checker that fails twice ends the routine early with nothing written and nothing deleted; add that to "Ending early". The check has no flag and runs for a converged plan and for one that did not converge. It is skipped on a spec with no Feature Status table, where no fold-in ran.
   - bpe/agents/claim-checker.md: add the archive to the description and to the sentence that names who dispatches mode=spec.
   - bpe/README.md and CLAUDE.md: add the archive check to the sentences that describe `/bpe:plan --archive` and the claim checker.

4. Verify:
   - `uv run pytest tests/test_claim_checks.py tests/test_agent_prompts.py tests/test_spec_writes.py` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.

5. Document:
   - none beyond the files above.
```

### Step 2: Write a Checked Spec Without a Diff Confirm (task)

**Batch:** writes-b

**NOTE**: Facts read from the tree on 2026-12-22.
These files tell a skill to show `diff -u` and move a scratch spec only after the user confirms: `bpe/skills/brainstorm/SKILL.md` ("## Mode: New Spec or Merge", "## Saving", and "Recording Decisions"), `bpe/skills/retrofit/SKILL.md` (the `--replace` path in steps 1 and 5, resync step 5, the legacy-line repair, and the sentence that archive moves "are written only after the step 5 diff of the spec is confirmed"), `bpe/skills/gh-issue/SKILL.md` (the plan route), `bpe/skills/plan/SKILL.md` ("### Caching results to spec.md", the Claims Pass correction, and steps 4 and 5 of the Archive routine with "Ending early"), `bpe/skills/init/SKILL.md` (the verification-command write), and `bpe/references/session-management.md` ("## Plan Archives" item 4 and the decisions-file section, which says a declined diff leaves the pending file).
`tests/test_spec_writes.py` pins the confirm in three tests: `test_retrofit_replace_shows_a_diff_before_it_overwrites`, `test_retrofit_replace_writes_nothing_else_before_the_confirm`, and `test_resync_archive_moves_wait_for_the_spec_diff_confirm`.
`bpe/skills/apply-review/SKILL.md` asks once, edits the artifact in place, and runs the checker afterward; it is not changed.
`/bpe:plan --regen` with no notes file deletes plan.md and todo.md with no question; it is not changed.
`git status --porcelain -- spec.md` prints nothing for a tracked file with no uncommitted change, a line that starts `??` for an untracked file, and another line for a modified or staged one.
`bpe/skills/gh-issue/SKILL.md` has an `allowed-tools` line with no `Bash(git:*)`; `bpe/skills/init/SKILL.md` already allows it, and brainstorm, retrofit, and plan have no `allowed-tools` line.
Decided here, because the spec says "a skill that edits an existing spec.md" and then lists four skills: the rule also covers the plan skill's two spec writes (the tool-candidate cache and a Claims Pass correction) and the `/bpe:init` write, since they go through the same path; a Claims Pass correction still asks its one question about the correction itself.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, bpe/skills/brainstorm/SKILL.md, bpe/skills/retrofit/SKILL.md, bpe/skills/gh-issue/SKILL.md, bpe/skills/plan/SKILL.md, bpe/skills/init/SKILL.md, bpe/README.md, CLAUDE.md, tests/test_spec_writes.py, tests/retired-phrases.txt
   - Desired end state: one rule, stated once in the reference, says when a checked scratch spec is moved into place with no question, and every skill that writes an existing spec.md points at it.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_spec_writes.py. Replace the three tests the NOTE names with tests of the new rule: bpe/references/session-management.md has a section "## Writing spec.md" that holds `git status --porcelain -- spec.md`, the words "no question", and `/bpe:review spec`; each of the six skills in Scope names "Writing spec.md"; no skill file under bpe/skills/ holds the text "only after the user confirms" within a sentence about moving spec.md (assert on the exact sentences removed); the Archive routine refuses when plan.md, todo.md, or the notes file has uncommitted changes; and retrofit still asks before it removes old records, before it moves an addendum section, before each vendored-file refresh, and before it adds the legacy line. Run the file and see them fail.
   - bpe/references/session-management.md: add "## Writing spec.md", the one statement of the rule. A skill that edits an existing spec.md writes the new version as `spec.md` in a scratch directory and runs `check-artifacts.py` on it with `--decisions`. On exit 0 it runs `git status --porcelain -- spec.md`: when that prints nothing, git holds the version being replaced, and the skill moves the scratch spec into place with no question; when it prints anything (uncommitted changes, or an untracked spec), the skill shows `diff -u spec.md <scratch>/spec.md` and asks one yes/no, and a no leaves everything as it was. In the same step as the move it appends the pending decisions and any entry with a `Withdraws:` line to `.ai-sessions/decisions.md` and removes the pending file. It then prints what changed (the entries touched and the counts of added and changed lines) and recommends `/bpe:review spec`, and it never starts that command. Name what still waits for a yes: resync's removal of old records, resync moving an addendum section, each vendored-file refresh, and adding the legacy line. Say `/bpe:apply-review` keeps its one yes and its edit in place.
   - Same file: rewrite "## Plan Archives" item 4 (the archive writes the spec under this rule and then deletes plan.md, todo.md, and the notes file; it refuses before any question when one of those three has uncommitted changes, which `git status --porcelain -- plan.md todo.md .ai-sessions/notes.md` shows), and the decisions-file sentences about a declined diff (a no on a spec with uncommitted changes leaves the pending file).
   - Each skill in Scope: replace its own statement of the diff-and-confirm with the step "write the scratch spec, check it, and move it into place as \"## Writing spec.md\" in the reference says", and keep everything else. In bpe/skills/retrofit/SKILL.md, the vendoring writes of `--replace` and the archive moves of resync now follow the spec write and wait only when the spec write asked and got a no. In bpe/skills/plan/SKILL.md, steps 4 and 5 of the Archive routine and "Ending early" follow the rewritten "## Plan Archives"; a declined slug and a fold-in stopped on a pending decisions file still end the routine early.
   - bpe/skills/gh-issue/SKILL.md: add `Bash(git:*)` to the `allowed-tools` line, because the rule runs `git status`.
   - bpe/skills/brainstorm/SKILL.md: new-spec mode with no existing spec is unchanged (it never showed a diff).
   - bpe/README.md and CLAUDE.md: rewrite the sentences that say a spec edit is moved only after the user confirms a diff.
   - Add each exact sentence removed from the reference that states the old rule to tests/retired-phrases.txt, when the sentence is distinctive enough that it cannot return by accident.
   - Run `grep -rn -i "confirms the diff\|after the user confirms\|declined diff\|confirm path" bpe README.md CLAUDE.md` and read every hit; fix each one the new rule makes false.

4. Verify:
   - `uv run pytest tests/test_spec_writes.py tests/test_agent_prompts.py tests/test_claim_checks.py tests/test_retired_phrases.py` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.

5. Document:
   - none beyond the files above.
```

### Step 3: Show Only the Changed Units in a Spec Review (task)

**Batch:** writes-b

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/skills/review/SKILL.md` has four steps: "## Step 1: Determine the Artifact", "## Step 2: Generate the HTML Artifact" (with "### Decompose into the smallest decidable units"), "## Step 3: Write the HTML and Start the Server", and "## Step 4: Confirm".
Its frontmatter has `argument-hint: spec | plan | todo (defaults to most recent)`; read its `allowed-tools` line, when it has one, before adding a git command.
`bpe/scripts/review-server.py` serves whatever HTML the skill wrote and is not changed.
`bpe/skills/apply-review/SKILL.md` applies the feedback file's sections and is not changed.
`goal-state.py base` prints the merge base of HEAD and the default branch and exits 1 when no default branch exists.
`tests/test_agent_prompts.py` or `tests/test_review_server.py` hold what tests the review skill has; grep both for `review/SKILL.md` before adding tests.

```text
1. Scope:
   - Artifact(s): bpe/skills/review/SKILL.md, bpe/README.md, README.md, tests/test_agent_prompts.py
   - Desired end state: `/bpe:review spec` shows only the units the spec's diff touches, says what it compared against and how many units it hid, and shows everything with `--all`.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_agent_prompts.py: the review skill names `--all` in its argument hint and body; it names `git diff HEAD -- spec.md` and `goal-state.py base`; it says plan.md and todo.md are always shown whole; and it says the page states the comparison and the number of hidden units. Run the file and see them fail.
   - bpe/skills/review/SKILL.md, Step 1: parse `--all`. For spec.md without `--all`, pick the comparison: when `git status --porcelain -- spec.md` shows uncommitted changes to a tracked spec, compare with HEAD (`git diff HEAD -- spec.md`); otherwise compare with the merge base (`git diff $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base) -- spec.md`). Show every unit when `--all` is given, when the spec is untracked, when `base` exits 1, or when the diff is empty, and say which of those applied.
   - Step 2: build units only for the parts the diff touches. A unit is shown when any line of it is added or changed, or a line was removed from it; a removed unit is shown with its old text marked as removed. A heading divider is kept when a unit under it is shown. The Overall block is always present. Above the first unit, print one line that says what the spec was compared against and how many units are hidden, and that `--all` shows them.
   - Say that plan.md and todo.md are always shown whole, and that `/bpe:apply-review` applies the feedback for the units shown.
   - Update the frontmatter `argument-hint`, and the description when it lists the arguments.
   - bpe/README.md and README.md: update the `/bpe:review` rows or sentences.

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py tests/test_review_server.py` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.

5. Document:
   - none beyond the files above.
```

## Section 5: Release

**Tools:** none

**Batch:** release

### Step 1: Bump the Version to 0.7.15 (task)

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/.claude-plugin/plugin.json` holds `"version": "0.7.14"`, and no other file under `bpe/` or the repo root records the version.

```text
1. Scope:
   - Artifact(s): bpe/.claude-plugin/plugin.json
   - Desired end state: the plugin version is 0.7.15.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: claude plugin validate, grep

3. Do the work:
   - In bpe/.claude-plugin/plugin.json, change the version to 0.7.15.

4. Verify:
   - `grep -c '"version": "0.7.15"' bpe/.claude-plugin/plugin.json` prints 1, and `claude plugin validate ./bpe` passes with only the missing-icon warning.

5. Document:
   - none.
```

## After the Loop

These are manual and are not loop work.

1. Run `just validator-eval` and `just loop-eval` on opus, and write their notes under `.ai-sessions/research/`.
2. Run `/bpe:plan --archive`. The installed 0.7.14 has no archive check, so run the claim checker by hand over the eight folded entries before confirming the diff, and rewrite each sentence the item replaced.
3. Commit the archive to the release branch, then open the pull request "Release 0.7.15: simpler fixes", closing #83.

## Implementation Guidelines

- Every file under `bpe/` and every committed Markdown file: one sentence per line, no em-dash or en-dash, straight quotes, Title Case headings.
- Python follows the `python:python` skill: strict types, docstrings on every function, tests written first, argparse flags with help text that explains, and no single-letter variable names anywhere, comprehension and loop variables included.
- A rule is stated once, in its reference file, and skills and agents point at it: the simplify rules live in `validator-protocol.md` and `step-executor-protocol.md`, the archive check in `claim-check-protocol.md`, and the write rule in `session-management.md`.
- Agent files hold the role, the invariants, the inputs, and the report formats; procedure goes in the protocol.
- No step edits spec.md, and no step adds a dependency.
- A step that retires wording adds its phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step.
- A step that finds one of its NOTE facts false checks the code, builds against what the code does, and records a deviation in `.ai-sessions/notes.md`.
- No step runs `just validator-eval`, `just claim-eval`, or `just loop-eval` without `--dry-run`; they call a model.

## Success Metrics

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `goal-state.py near-delta` prints a finding on a changed line and one a line below it, leaves out one ten lines away, and prints one with no line as unknown.
- `validate-findings.py` accepts `harmless` only on a `warn` with a rule and command evidence, and `validate-report.py` refuses a Fix-Report with no `Dropped:` line, and one that drops a case without `--simplify`.
- No file under `bpe/`, `README.md`, or `CLAUDE.md` says that pass 3 is the last pass or that shown, reachable wrong behavior is always a `block`.
- The playbook sends a `block` at pass 3 to a simplify round and pass 4, and stops on a `block` at pass 4; the final sweep follows the same rule.
- The seeded fixtures number six and the loop harness has thirteen scenarios, and both dry runs exit 0.
- `/bpe:plan --archive` dispatches the claim checker over the folded entries, and a skill moves a checked spec into place with no question when git holds the old version.
- `/bpe:review spec` shows only the changed units and names `--all`.
