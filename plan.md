# Plan: bpe 0.7.12 Quick Tests

Builds the `**Upcoming:**` item `quick tests` from spec.md: every `Planned (quick tests):` sentence in the Spec Authoring, Artifact Checks and Rendering, Goal Loop, Validation, and Setup and Model Tiers entries.
It implements issue #84 and ships as 0.7.12.
Everything else in `## Goals` is built and out of scope.
The spec's `## Invariants`, `## Non-goals`, and `**Deferred:**` list are this plan's fences: no step adds a dependency, edits spec.md, changes `bpe/templates/goal.md.tmpl`, or builds a Deferred item (the quick command in `/bpe:execute-plan`, a map from paths to several commands, linters picked by changed files, a run-report column, a coverage map, parallel tests).

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed bpe 0.7.11 plugin, never `--plugin-dir ./bpe`.
Several steps edit the playbook, the executor protocol, and the goal skill; with the installed copy loaded, those edits change the repo and not the loop that is running.
The installed 0.7.11 has no quick command, so every dispatch of this run uses `just check`.
`/bpe:goal` on 0.7.11 reads the manifest first and writes `pytest -q` on the `Test:` line of goal.md; correct it to `just check` by hand before `/goal @goal.md`.

The spec already records this repo's three command lines (`**Verification command:**`, `**Quick command:**`, `**Full command paths:**`), written by the brainstorm because the loop cannot edit spec.md.
Section 2 adds the checker rule that reads them, and this repo's spec must keep passing it.

The live `just loop-eval` run costs tokens and is a manual pass after the loop (see "After the Loop").

## Current Status

- [ ] Section 1: The Test Command Picker
- [ ] Section 2: The Checker Rule and the Findings Exemption
- [ ] Section 3: The Contracts
- [ ] Section 4: The Skills
- [ ] Section 5: The Loop Harness Scenario
- [ ] Section 6: Docs and Release

Ordering: Section 1 builds `goal-state.py test-command` before any contract tells an agent to call it.
Section 2 adds the two script changes the contracts name (`tooling-quick-pair` and the `full-test-failure` exemption).
Section 3 rewrites the references on top of working scripts, and Section 4 points the skills at the references.
Section 5 needs the playbook of Section 3, because the harness runs a scratch copy of `bpe/`.
Section 6 writes the docs once everything they describe exists.

## Section 1: The Test Command Picker

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** picker

Spec source: the Goal Loop entry's `goal-state.py test-command` bullet and the two Invariants tagged [D-0036] and [D-0043].

### Step 1: The test-command Subcommand Picks by the Working Tree

**NOTE**: `bpe/scripts/goal-state.py` is stdlib-only with a PEP 723 header, and `tests/test_goal_state.py` loads it by path and drives it through `run_main(gs, repo, *argv)` in a scratch git repo (the `repo` fixture).
The state schema is the `BATCH_SCOPED` and `RUN_SCOPED` tuples near line 138.

```text
1. RED: Write the picker's tests first:
   - Modify tests/test_goal_state.py, adding a class TestTestCommand that drives `run_main(gs, repo, "test-command", "--full", "just check")` and reads stdout with capsys. Give the class a helper fixture that writes a spec.md at the scratch repo root whose `## Available tooling` section holds `**Quick command:** uv run pytest` and `**Full command paths:** src/**, tests/**, justfile`, commits it, and records `mode=full` with `run_main(gs, repo, "set", "mode=full")`.
     - Test that a modified tracked file outside the globs (docs/guide.md) prints exactly `uv run pytest` and a newline, exit 0
     - Test that a modified tracked file under a glob (src/app/core.py) prints `just check`
     - Test that an untracked file under a glob (tests/test_new.py) prints `just check`
     - Test that a deleted tracked file under a glob prints `just check`
     - Test that a file moved with `git mv` from src/old.py to docs/old.py prints `just check` (both names of a moved file count)
     - Test that a change to `justfile` (a glob with no wildcard) prints `just check`, and a change to `docs/justfile` prints `uv run pytest`
     - Test that `*` does not cross a directory: with the paths line `src/*.py`, a change to src/app/core.py prints `uv run pytest` and a change to src/core.py prints `just check`
     - Test that `**` crosses directories: with `src/**`, a change to src/a/b/c.py prints `just check`
     - Test that no changed file at all prints `just check`
     - Test that a spec with only the `**Quick command:**` line prints `just check`, and so does one with only the `**Full command paths:**` line
     - Test that a missing spec.md prints `just check`, and so does a spec.md that is not valid UTF-8
     - Test that the two lines inside a code fence, or under a heading other than `## Available tooling`, are not read (prints `just check`)
     - Test that no recorded `mode` prints `just check` even when no changed path matches
     - Test that `mode=step` prints `just check` even when no changed path matches
     - Test that `mode=section` picks like `mode=full`
     - Test that a state whose `batch` is `sweep` (after `start-batch sweep`) prints `just check` even when no changed path matches
     - Test that `start-batch <name>` keeps `mode` (it is run-scoped) and that `show` prints it

2. Document the subcommand:
   - Update the module docstring of bpe/scripts/goal-state.py: add `test-command` to the list of subcommands with one line saying it prints the test command for the current changes and only reads.
   - State in that docstring that every doubt gives the `--full` command.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/goal-state.py:
     - Add `"mode"` to `RUN_SCOPED`.
     - Add the `test-command` subparser in `build_parser()` with a required `--full` option (help text: the full test command, the dispatch's Test: line).
     - Read spec.md from the repo root. Take `**Quick command:**` and `**Full command paths:**` only from lines under the `## Available tooling` heading and outside a code fence; a fence opens and closes as check-artifacts.py reads one (a run of three or more backticks or tildes, closed by a run of the same character at least as long, alone on its line).
     - Split the paths value on commas and trim each glob.
     - Changed paths: `git diff HEAD --name-only --no-renames` plus the untracked paths from `git ls-files --others --exclude-standard`.
     - Match a glob against the repo-relative path with a regular expression built from the glob: `**` matches any number of directories, `*` and `?` do not cross a `/`, every other character is literal. The floor is Python 3.11, so do not use `PurePath.full_match`.
     - Print the quick command only when both lines are present and non-empty, the state's `mode` is `full` or `section`, the state's `batch` is not `sweep`, at least one path changed, and no changed path matches a glob. Print the `--full` value in every other case. Exit 0.
   - Just enough to pass the tests. Do not extract a one-caller helper only to shorten a function.

4. RED: Add integration tests:
   - In tests/test_goal_state.py class TestSubprocess, test that `goal-state.py test-command --full "just check"` run as a subprocess (`run_script`) in the scratch repo prints the picked command on stdout and nothing on stderr.
   - In class TestTestCommand, test that the command writes nothing: the state file's bytes and `git status --porcelain` are the same before and after a call.

5. GREEN: Wire up integration minimally:
   - Route the subcommand in `run()` beside the other read-only subcommands (`tree`, `base`, `show`).

6. REFACTOR: Read the new code once for names and blocks: no single-letter names, a docstring with Args, Returns, and Raises on each new function, and a blank line with a short comment where the intent changes.

7. Update documentation:
   - bpe/README.md: add `test-command` to the sentence or list that names the `goal-state.py` subcommands.

8. Verify meaningful test coverage of the picker's rules and run `just check`.
```

### Step 2: The test-command Subcommand Reads a Commit with --rev

**NOTE**: After a finalize the tree is clean, so the orchestrator needs the paths of the commit the Finalize-Report names.
Step 1 built everything but `--rev` and the exit-1 cases.

```text
1. RED: Write the tests first:
   - Modify tests/test_goal_state.py class TestTestCommand:
     - Test that `test-command --full "just check" --rev <sha>` on a clean tree prints `uv run pytest` when that commit changed only docs/guide.md
     - Test that it prints `just check` when that commit changed src/app/core.py, and when it changed both a docs file and a tests file
     - Test that `--rev` ignores the working tree: with a dirty src/ file and a `--rev` commit that changed only docs, it prints `uv run pytest`
     - Test that `--rev` reads the commit against its first parent (use `commit_change` to make two commits and pass the second SHA; a file only the first commit changed does not count)
     - Test that a `--rev` commit that moved a file out of a glob with `git mv` prints `just check`
     - Test that `--rev` with a value git cannot resolve exits 1, prints a message naming the value on stderr, and prints nothing on stdout
     - Test that `--rev` still gives `just check` for `mode=step`, an unrecorded mode, and a `sweep` batch
   - Add a test class or test beside TestSubprocess: run as a subprocess in a directory that is not a git repository, `test-command --full "just check"` exits 1 with a message on stderr.

2. Document the option:
   - Update the `--rev` help text and the module docstring of bpe/scripts/goal-state.py: with `--rev <sha>` the changed paths are the paths that commit changed against its first parent.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/goal-state.py: add the optional `--rev` argument to the `test-command` subparser; with it, take the changed paths from `git diff --name-only --no-renames <sha>^ <sha>` and skip the working-tree read; raise `GoalStateError` naming the value when git cannot resolve it, so `main()` prints it and exits 1 as it does for other errors.
   - A root commit has no first parent: compare it with the empty tree.

4. RED: Add integration tests:
   - Test the root-commit case: `--rev` on the scratch repo's first commit prints a command and exits 0.

5. GREEN: Wire up integration minimally: no new wiring; the subcommand is already routed.

6. REFACTOR: Keep one place that turns a list of changed paths and the globs into the answer, used by both the working-tree read and `--rev`.

7. Update documentation: none beyond sub-step 2.

8. Verify meaningful test coverage of `--rev` and the two exit-1 cases and run `just check`.
```

## Section 2: The Checker Rule and the Findings Exemption

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** gates

Spec source: the Artifact Checks and Rendering entry's `tooling-quick-pair` bullet and the Validation entry's `full-test-failure` bullet.

### Step 1: The tooling-quick-pair Rule in check-artifacts.py

**NOTE**: `tests/test_check_artifacts.py` builds specs from `CLEAN_SPEC` with `write_spec` and reads rule names with `rules_of`; `with_legacy_line` makes the legacy variant.
The rule compares exact strings, so it is hard on a strict spec and a warning on a legacy one, like the other spec rules.

```text
1. RED: Write the rule's tests first:
   - Modify tests/test_check_artifacts.py, adding a class TestToolingQuickPair:
     - Test that a strict spec with both `**Quick command:** uv run pytest` and `**Full command paths:** src/**, tests/**` under `## Available tooling` exits 0 with nothing printed
     - Test that a spec with neither line exits 0 with nothing printed
     - Test that a spec with only the `**Quick command:**` line exits 1 with one `tooling-quick-pair` problem at that line, whose message names the missing `**Full command paths:**` line
     - Test that a spec with only the `**Full command paths:**` line exits 1 with one `tooling-quick-pair` problem at that line, whose message names the missing `**Quick command:**` line
     - Test that `**Quick command:**` with an empty value fires at that line, and that `**Full command paths:**` with an empty value, or with only commas and spaces, fires at that line
     - Test that the two lines inside a code fence are not read (a spec with a lone fenced `**Quick command:**` line passes)
     - Test that the two lines under another section (for example `## Project overview`) are not read
     - Test that on a legacy spec the same lone line prints `tooling-quick-pair` as a warning and exits 0
     - Test that `--hard-only` prints the rule on a strict spec and not on a legacy one
   - In class TestThisRepo (or beside the existing test that this repo's spec.md exits 0), confirm the existing own-spec test still passes now that spec.md holds both lines; add no new test if one already covers it.

2. Document the rule:
   - Update the module docstring of bpe/scripts/check-artifacts.py: add `tooling-quick-pair` to the list of spec rules with its one-line meaning.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py: in the spec rules, read the lines under `## Available tooling` (use the lines `outside_fences` yields), find a line that starts with `**Quick command:**` and one that starts with `**Full command paths:**`, and add a `Problem` with rule `tooling-quick-pair` for a lone line and for an empty value.
   - Register the rule with the other hard spec rules so the legacy line turns it into a warning by the same path they take.

4. RED: Add integration tests:
   - In tests/test_goal_state.py class TestTestCommand, add one test that writes a spec the checker passes with both lines (run `check-artifacts.py` on it through its `main`, loaded by path as tests/test_check_artifacts.py does) and asserts `test-command` prints the quick command for a docs-only change, so the two scripts read the lines the same way.
   - Add its mirror: for a spec whose only `**Quick command:**` line is inside a code fence, the checker reports nothing and `test-command` prints the full command.

5. GREEN: Wire up integration minimally: fix whichever script reads the lines differently; do not add a shared module (the scripts are loaded by path and stay standalone).

6. REFACTOR: Keep the message wording in line with the neighbouring rules (it says what to write, as `upcoming-unplanned` does).

7. Update documentation:
   - bpe/README.md: add `tooling-quick-pair` where the README lists the spec rules, if it lists them by name.

8. Verify meaningful test coverage of the rule and run `just check`.
```

### Step 2: The full-test-failure Evidence Exemption in validate-findings.py

**NOTE**: `EVIDENCE_EXEMPT_RULES` in `bpe/scripts/validate-findings.py` (near line 74) holds `finalize-test-failure` and `mcp-unavailable`.
The orchestrator builds the new block from a recorded run, so it carries no `evidence`.

```text
1. RED: Write the tests first:
   - Modify tests/test_validate_findings.py, in the class that covers evidence on block findings (TestNewKeys or its neighbour):
     - Test that a `block` finding with `rule: full-test-failure` and no `evidence` exits 0
     - Test that the same finding with `--batch sweep`, a `tree`, and `batch: sweep` exits 0
     - Test that a `block` finding with a rule that only starts with `full-test` (for example `full-test-other`) and no evidence still exits 1

2. Document the exemption:
   - Update the docstring near line 294 of bpe/scripts/validate-findings.py so it names `full-test-failure` beside `finalize-test-failure` and `mcp-unavailable`.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/validate-findings.py: add `"full-test-failure"` to `EVIDENCE_EXEMPT_RULES`.

4. RED: Add integration tests:
   - In tests/test_agent_prompts.py, add a test that `bpe/references/validator-protocol.md` names `full-test-failure` in the same sentence of "## Findings schema (canonical)" that lists the rules exempt from `evidence`.

5. GREEN: Wire up integration minimally:
   - Modify bpe/references/validator-protocol.md "## Findings schema (canonical)": add `full-test-failure` to the sentence that lists the exempt rules. Change nothing else in the playbook here; Section 3 writes the sweep procedure.

6. REFACTOR: none expected; keep the frozenset sorted as it is.

7. Update documentation: none beyond sub-steps 2 and 5.

8. Verify the three script tests and the wording test and run `just check`.
```

## Section 3: The Contracts

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:agent-development
- MCPs: none
- Linters: none

**Batch:** contracts

Spec source: the Spec Authoring bullet for the two lines, and the Goal Loop bullets for the executor, the orchestrator, the cascade, and the sweep.
A rule lives in one reference file; the skills and the agent file point at it.

### Step 1: The Two Lines and the New Cascade in session-management.md (task)

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md ("## Available Tooling Section (spec.md)"), tests/test_spec_writes.py, tests/retired-phrases.txt
   - Desired end state: the reference defines `**Quick command:**` and `**Full command paths:**`, says `**Verification command:**` is the full command, and states the cascade as the spec's line first, then manifest autodetect, then asking.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In the **Format** bullet, extend the field order to: `**MCPs:**`, `**Skills:**`, `**Verification command:**` (optional), `**Quick command:**` (optional), `**Full command paths:**` (optional), `**Notes:**`.
   - Add a bullet, **Quick command and full command paths fields**: `**Quick command:** <command>` holds one command; `**Full command paths:** <glob>[, <glob>]` holds comma-separated globs matched against repo-relative paths, where `**` matches any number of directories and `*` and `?` do not cross a `/`; a spec has both lines or neither (`check-artifacts.py` fails a lone line or an empty value as `tooling-quick-pair`); a goal run in full or section mode uses the quick command for a batch whose changed files match none of the globs, and the final sweep, step mode, and the goal condition always use the full command; point at `validator-protocol.md` for the procedure and do not restate it.
   - Say when the lines are written: `/bpe:brainstorm` proposes them only when the user said in the Q&A that the full check is slow; `/bpe:retrofit` (new-spec mode and resync) proposes them when the repo shows a version matrix or browser or end-to-end tests; both write them only on the user's answer; `/bpe:init` does not offer them.
   - In the **Verification command field** bullet, rewrite the cascade sentence: `/bpe:goal`'s pre-flight resolves the command from this field first, then by manifest autodetect, then by asking the user, so a project with a manifest can name another command. Keep the sentences about when brainstorm, retrofit, and init write the field, and say the field is the full command when the two new lines are present.
   - Add the old cascade wording to tests/retired-phrases.txt (the phrase `so the field decides the command only when no manifest matches`), and fix every hit under bpe/, README.md, and CLAUDE.md that this step's own edit does not already remove. Leave hits in bpe/skills/ for Section 4 only if the retired-phrases test does not read them; if it does, fix them here.
   - Add a test to tests/test_spec_writes.py: the reference's Available Tooling section names both new lines, the `tooling-quick-pair` rule, and the cascade order with the spec's line first.

4. Verify:
   - uv run pytest tests/test_spec_writes.py tests/test_retired_phrases.py -q

5. Document:
   - none (the reference is the document)
```

### Step 2: The Executor Picks Its Test Command (task)

```text
1. Scope:
   - Artifact(s): bpe/references/step-executor-protocol.md ("## Mode contracts", "## Hard invariants (all modes)", "### Implement Procedure", "### Fix Procedure", "### Self-Check", "### Finalize Procedure"), bpe/agents/step-executor.md, tests/test_agent_prompts.py
   - Desired end state: in every mode the executor asks `goal-state.py test-command` for its test command right before the recorded run, runs that command through `run-tests`, and passes the same command to `validate-report.py --test-cmd`.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In "## Hard invariants (all modes)", where the protocol says to run the test command only through `run-tests`, add the picking rule: right before the recorded run, when the edits are done, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py test-command --full "<the dispatch's Test: line>"` and use the one line it prints as the test command for that run. The `Test:` line itself is always the run's full command. The script decides; the executor never chooses a command by its own judgment and never edits the printed line.
   - Rewrite the sentences that say the executor runs "the dispatch's `Test:` command" through `run-tests` (the Implement, Fix, and Finalize procedures and the Restore-only fix) to say it runs the picked command, and that `validate-report.py --test-cmd` gets that same string.
   - In "### Self-Check" and the Hard invariants, restate the not-run-twice rule on the picked command: a verification command equal to the picked command is not run again in the Self-Check.
   - Say what a return does: a `Report return:` that quotes a missing recorded run means the tree changed after the pick or the pick was skipped; run `test-command` again and run what it prints.
   - Say that an edit after the pick (a repair that changes the tree) means picking again before the rerun, because the changed files may now match a full-command path.
   - In bpe/agents/step-executor.md, add one hard-invariant line that points at the protocol's rule (the picked command, never a hand-chosen one) without restating the procedure. Do not shorten other wording to make room.
   - Add tests to tests/test_agent_prompts.py: the protocol names `goal-state.py test-command --full` in its Hard invariants; each of the three procedures says the picked command goes through `run-tests`; the agent file points at the rule.

4. Verify:
   - uv run pytest tests/test_agent_prompts.py -q

5. Document:
   - none
```

### Step 3: The Orchestrator Checks Reports Against the Picked Command (task)

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md ("### Per Turn" steps 4 and 7, "## Per-batch dispatch flow", "## Finalize-red recovery", "## Interrupted dispatches (usage limits, crashes)"), tests/test_agent_prompts.py
   - Desired end state: when a report returns, the orchestrator asks `goal-state.py test-command` itself and passes the answer to `validate-report.py --test-cmd`; the dispatch's `Test:` line stays the full command.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In Per Turn step 4, keep the sentence that every executor dispatch carries `Test: <command>`, the test command from goal.md's `Test:` line, and add that this is the full command and that the executor picks the command it runs (point at `step-executor-protocol.md`, Hard invariants).
   - In the Report check of step 4, before the `validate-report.py` call, add: run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py test-command --full "<Test: line>"` and pass the line it prints as `--test-cmd`. For a Finalize-Report add `--rev <the reported commit SHA>`, because the tree is clean after the commit. A `Failure:` block needs no pick: pass the `Test:` line.
   - Say what a mismatch is: a report that ran the quick command on a tree that needs the full one has no recorded run of the full command at that tree, so `validate-report.py` exits 1 and the existing one `Report return:` covers it. Add no new send-back kind and no new Stops row.
   - Say that `test-command` exit 1 (not a git repository, or `--rev` does not resolve) is the orchestrator's own error and is handled like `validate-report.py` exit 2: echo the message, echo RESUME, STOP.
   - In "## Finalize-red recovery" and "## Interrupted dispatches", check each sentence that names the `Test:` line or `--test-cmd` and make it agree with the two rules above; change no other procedure there.
   - Leave Per Turn step 3's closing run of `<test-cmd>` as it is: it is the full command.
   - Add tests to tests/test_agent_prompts.py: step 4 names `test-command --full`; it names `--rev` for a Finalize-Report; the playbook says the `Test:` line is the full command.

4. Verify:
   - uv run pytest tests/test_agent_prompts.py -q

5. Document:
   - none
```

### Step 4: The Final Sweep Opens with the Full Command (task)

**NOTE**: "## Finalize-red recovery" already shows how the orchestrator builds a one-finding block with no validator: it pipes the block through `validate-findings.py` without `--batch`, saves it without `check-block`, and sends `mode=fix`.
The sweep's block is built the same way.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md ("## Final Sweep", "## Interrupted dispatches (usage limits, crashes)", "## Stops", "### The Needs-You List"), bpe/references/step-executor-protocol.md (the sweep fix wording under "## Mode contracts", if it names the block's source), tests/test_agent_prompts.py
   - Desired end state: the sweep runs the full command before its first review, and a red run is fixed before pass 1.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In "## Final Sweep", after the sentence that the orchestrator runs `goal-state.py start-batch sweep` before pass 1, add the opening run: the orchestrator runs the run's full command with `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py run-tests -- "<Test: line>"` in the foreground, before the pass-1 dispatch.
   - Exit 0: go on to pass 1.
   - Non-zero exit: build a one-finding block with verdict `block`, `iter` 0, and one finding of severity `block` with `rule: full-test-failure`, `file` set to the first failing test file the output names (or `plan.md` when none is named), and a `message` that quotes the first failure line, as "## Finalize-red recovery" builds the `finalize-test-failure` block. Pipe it through `validate-findings.py` without `--batch` (shortening `message` on exit 3), save it as `findings-sweep-0.json` without `check-block`, and send one cold `mode=fix` with it and the `Test:` line. The block uses none of the sweep's three passes, so pass 1 still follows with `Iteration: 1`.
   - The fix's Fix-Report goes through the Report check and the one Report return of Per Turn step 4. An executor that cannot get the full command to exit 0 returns a `Failure:` block, which stops the run under the existing Failure rules.
   - Pass 1 then reviews the branch diff with the fix uncommitted in it, the sweep ends by the existing "clean after one or more fix passes that changed the tree" bullet, and the fix lands in the "Apply final sweep fixes" commit. Say that the first sweep `mode=fix` no longer always starts on a clean tree: a pass-1 fix follows the opening fix when there was one.
   - Say that every sweep `mode=fix` and `mode=finalize` runs the full command (`test-command` prints it for the `sweep` batch), and that the closing run of the full command after the sweep stays as the goal condition's check.
   - In "## Interrupted dispatches", add the opening fix to the rule for the synthesized `finalize-test-failure` block: a `mode=fix` for the `full-test-failure` block that ends with no report is resent from `findings-sweep-0.json` when `compare` says `same`. A sweep that reruns from pass 1 (a resume, or a dirty tree with nothing unchecked) starts with the opening run again.
   - In "### The Needs-You List" and the sweep's cleanup sentence, make sure `findings-sweep-0.json` is covered by the existing `findings-sweep-*.json` wording and that the list is built from validator blocks only (the opening block holds no `info` finding).
   - In "## Stops", add no row; check that the executor-Failure row already covers the opening fix and say so in the sweep section by pointing at it.
   - Add tests to tests/test_agent_prompts.py: the Final Sweep section names the opening `run-tests` call before pass 1; it names `full-test-failure` and `findings-sweep-0.json`; it says the block uses none of the three passes; the Interrupted dispatches section names the resend.

4. Verify:
   - uv run pytest tests/test_agent_prompts.py -q && ! grep -n "first sweep \`mode=fix\` dispatch starts on a clean tree, because every batch is already committed" bpe/references/validator-protocol.md

5. Document:
   - tests/retired-phrases.txt: add the retired clean-tree sentence if the Verify grep's phrase could come back under bpe/, README.md, or CLAUDE.md.
```

## Section 4: The Skills

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:plugin-structure
- MCPs: none
- Linters: none

**Batch:** skills

Spec source: the Goal Loop bullets tagged [D-0039] and [D-0045], the Setup and Model Tiers bullet, and the Spec Authoring bullets tagged [D-0041].

### Step 1: /bpe:goal Reads the Spec's Line First and Records the Mode (task)

```text
1. Scope:
   - Artifact(s): bpe/skills/goal/SKILL.md ("## Step 1: Pre-Flight Checks", "## Step 3: Write the `/goal` Argument to `goal.md`", "### When to regenerate goal.md", the intro), tests/test_spec_writes.py
   - Desired end state: pre-flight resolves the verification command from the spec's `**Verification command:**` line first, then by manifest, then by asking; the skill records the run's mode in the state file when it renders goal.md; `bpe/templates/goal.md.tmpl` is unchanged.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: git diff

3. Do the work:
   - Reorder the verification-command cascade in Step 1: (1) the `**Verification command:**` line under spec.md's `## Available tooling`, used verbatim; (2) the manifest table as it stands; (3) the user's answer. Fix the refusal sentence that lists what "resolves nothing" means so it follows the new order.
   - Say in one sentence that the resolved command is the run's full command: it fills `<test-cmd>` in the condition and the `Test:` line of goal.md, and a `**Quick command:**` in the spec never fills either. Point at `validator-protocol.md` (Per Turn step 4) for how a dispatch picks, and do not restate it.
   - In Step 3, after goal.md is rendered, add: run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py set mode=<mode>` with the routed mode (`full`, `section`, or `step`), and say why in one sentence (the picker gives the full command when no mode is recorded, and for `step`). Check the skill's frontmatter `allowed-tools`, if it has one, and add what this call needs.
   - In "### When to regenerate goal.md", add that a changed mode needs the skill to run again so the recorded mode changes too, and that an edit to the spec's `**Quick command:**` or `**Full command paths:**` lines takes effect on the next dispatch with no regeneration.
   - Update the intro sentence near line 14 that describes the `Test:` command so it says the executor runs the command `goal-state.py test-command` picks.
   - Add a test to tests/test_spec_writes.py: in the goal skill, the `**Verification command:**` text comes before the manifest table within the pre-flight section, and the skill names `goal-state.py set mode=`.

4. Verify:
   - uv run pytest tests/test_spec_writes.py tests/test_skill_models.py -q && git diff --quiet -- bpe/templates/goal.md.tmpl

5. Document:
   - none
```

### Step 2: /bpe:init Resolves the Command in the New Order (task)

```text
1. Scope:
   - Artifact(s): bpe/skills/init/SKILL.md (step 4, "Verification command"), tests/test_spec_writes.py
   - Desired end state: `/bpe:init` resolves the verification command from the spec's line first and then the manifest, and still never changes an existing line and never offers the two quick lines.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - Rewrite step 4: when spec.md's `## Available tooling` already holds a `**Verification command:**` line, that is the resolved command and nothing is asked or written; otherwise autodetect by manifest as `/bpe:goal` does; otherwise ask the user. Keep the offer to record the resolved command when the line is absent, through the scratch, check, diff, and confirm path.
   - Say in one sentence that `/bpe:init` does not offer `**Quick command:**` or `**Full command paths:**`; `/bpe:brainstorm` and `/bpe:retrofit` do.
   - Add a test to tests/test_spec_writes.py: the init skill reads the spec's line before the manifest, and says it does not offer the two lines.

4. Verify:
   - uv run pytest tests/test_spec_writes.py -q

5. Document:
   - none
```

### Step 3: /bpe:brainstorm and /bpe:retrofit Offer the Two Lines on a Slow-Test Signal (task)

```text
1. Scope:
   - Artifact(s): bpe/skills/brainstorm/SKILL.md ("## Tool discovery and the single confirm", the output section format), bpe/skills/retrofit/SKILL.md (the new-spec procedure's single question and the resync procedure), tests/test_spec_writes.py
   - Desired end state: each skill proposes a quick command and full-command globs as one more part of its single question only on a slow-test signal, and writes both lines only on the user's answer.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - bpe/skills/brainstorm/SKILL.md: add a procedure step beside the verification-command step: when the user said during the Q&A that the full check is slow, fold one more part into the same question, proposing a `**Quick command:**` and the `**Full command paths:**` globs; with no such statement, do not ask. Record a yes as both lines after `**Verification command:**` and before `**Notes:**`, and write the `**Verification command:**` line too when it is absent, since it names the full command. Point at "Available Tooling Section" in `session-management.md` for the format.
   - bpe/skills/brainstorm/SKILL.md: say that the part is never asked twice in one run and is recorded as one decision like every other part.
   - bpe/skills/retrofit/SKILL.md, new-spec mode: add the same part to its single question when the repo shows a slow full check: a version matrix (a CI matrix, tox or nox environments, a loop over interpreters in a task runner) or browser or end-to-end tests. With no signal, do not ask.
   - bpe/skills/retrofit/SKILL.md, resync: when the spec has neither line and the repo shows the signal, offer the two lines as one question; when the spec has the lines, report a glob that matches no path in the repo as a contradiction, and change nothing without a yes.
   - Both skills: write the lines only through the scratch, check, diff, and confirm path they already use for the spec.
   - Add tests to tests/test_spec_writes.py: brainstorm names both lines and the slow-check condition; retrofit names both lines, the version matrix, and browser or end-to-end tests, in new-spec mode and in resync.

4. Verify:
   - uv run pytest tests/test_spec_writes.py -q

5. Document:
   - none
```

## Section 5: The Loop Harness Scenario

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** harness

Spec source: the Goal Loop bullet for `full-only-break` [D-0044].
The harness is development material under `tests/eval/`; its tests use a fake claude and `--dry-run`, and no step here calls a model.

### Step 1: The full-only-break Scenario's Scratch Project

**NOTE**: `tests/eval/canned_findings.py` holds `SCENARIOS` and `SWEEP_SCENARIOS`; `tests/eval/run_loop_eval.py` builds the scratch project in `build_project`, writes the test wrapper in `write_test_wrapper`, and renders the goal text in `render_goal`.
`tests/test_loop_eval.py` covers them without a model.

```text
1. RED: Write the build tests first:
   - Modify tests/test_loop_eval.py:
     - Test that `full-only-break` is a key of `canned_findings.SCENARIOS`, that its batch passes and its sweep passes are all clean (the stand-in validator returns no finding in this scenario), and that `--scenario full-only-break` is accepted by both parsers
     - Test that `prepare_scenario("full-only-break", scratch)` builds a project whose spec.md holds a `**Quick command:**` line and a `**Full command paths:**` line under `## Available tooling`, and that the copy's own `check-artifacts.py` exits 0 on that spec
     - Test that the scratch plan's one step changes only a file that matches none of the full-command globs (read the plan text from `plan_text("full-only-break")` and assert the path it names against the globs)
     - Test that in the prepared project, on the committed base, the quick command exits 0 and the full command exits 0
     - Test that after applying the change the plan step asks for (apply it in the test by hand, as the executor would), the quick command still exits 0 and the full command exits non-zero with output that names the failing check
     - Test that the goal text's `Test:` line and condition name the full command, and that the state file of the prepared project records `mode=full` (the harness renders goal.md itself, so it must make the `goal-state.py set mode=full` call the skill makes)
     - Test that no other scenario's project gains the two spec lines

2. Document the scenario:
   - Update the module docstring of tests/eval/run_loop_eval.py: twelve scenarios, with one sentence on `full-only-break` (a batch that finalizes on the quick command and a full command that fails before the sweep's first review).
   - Update tests/eval/loop/note-template.md: add the scenario to the list of what a run covers.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify tests/eval/canned_findings.py: add `SCENARIOS["full-only-break"] = CLEAN_PASSES`.
   - Modify tests/eval/run_loop_eval.py: for this scenario only, write the two lines and a `**Verification command:**` line into the scratch spec, commit a full-only check in the scratch project's base (a small script the full command runs after the project's tests, which fails on the change the scratch plan's step makes and passes once that change is corrected), make the full command the existing wrapper followed by that check, make the quick command the existing wrapper alone, and give the scenario a scratch plan whose one step makes the breaking change in a file outside the full-command globs.
   - Record the mode in the scratch project's state with the copy's `goal-state.py set mode=full` for every scenario, since every scenario runs in full mode.
   - The plan must stay silent on what the fix is, as every scratch plan but `deferred`'s is, so the fix executor is free to correct the file.

4. RED: Add integration tests:
   - Test that `run_loop_eval.py --dry-run --scenario full-only-break` exits 0 and prints the scenario.
   - Test that `run_loop_eval.py --dry-run` with no scenario lists twelve.

5. GREEN: Wire up integration minimally: add the scenario wherever the harness enumerates scenarios by name outside `SCENARIOS` (the table, the dry-run listing).

6. REFACTOR: Keep the scenario's special cases in the same shape the harness uses for `deferred` and `owner-item` (data keyed by scenario name), not a new branch per function.

7. Update documentation: none beyond sub-step 2.

8. Verify the build tests and run `just check`.
```

### Step 2: The full-only-break Reached Check

**NOTE**: A scenario counts as reached only when the transcript shows its path.
`summarize` builds a `BatchSummary` from the transcripts, `goal_state_calls` reads the orchestrator's and executors' `goal-state.py` calls with the `shlex`-based reader, and `reached(scenario, summary)` routes to one `reached_*` function per scenario.

```text
1. RED: Write the reached-check tests first:
   - Modify tests/test_loop_eval.py, building summaries or fake transcripts the way the existing `reached_*` tests do:
     - Test that `reached("full-only-break", summary)` is true when the transcript shows, in order: a `run-tests` call with the quick command inside the batch, a `run-tests` call with the full command whose output shows a non-zero exit before the sweep's first validator dispatch, a fix dispatch whose prompt carries `full-test-failure`, and a commit with the subject "Apply final sweep fixes"
     - Test that it is false when the batch's only `run-tests` calls used the full command (the quick command was never picked)
     - Test that it is false when the red full run comes after the sweep's first validator dispatch
     - Test that it is false when no fix dispatch carries `full-test-failure`
     - Test that it is false when the sweep ends with no "Apply final sweep fixes" commit
     - Test that it is false when the full run before the sweep exited 0 (nothing broke)
     - Test that a `run-tests` call the reader cannot read yields no call and so cannot make the scenario reached

2. Document the check:
   - Give `reached_full_only_break` a docstring that lists the four marks.
   - Update tests/eval/loop/note-template.md: say what the scenario's reached check reads and what it does not (it does not check that `validate-report.py` accepted the quick-command reports beyond the existing shape count).

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify tests/eval/run_loop_eval.py: read each `run-tests` call's command string and exit from the Bash calls the harness already collects (the orchestrator's and the executors'), carry what the check needs on `BatchSummary`, add `reached_full_only_break`, and route it in `reached`.

4. RED: Add integration tests:
   - Test that the report table prints a row for `full-only-break` with the same columns as the other scenarios, including the two executor-report counts.

5. GREEN: Wire up integration minimally: add the row.

6. REFACTOR: Reuse the existing call reader and commit-subject reader; add no second parser for shell text.

7. Update documentation:
   - CLAUDE.md "Tests and the Validator Eval": twelve scenarios, the new name in the list, and one sentence on when `full-only-break` counts as reached. Keep the sentence that the loop harness's tests use a fake claude and `--dry-run`.

8. Verify the reached-check tests and run `just check`.
```

## Section 6: Docs and Release

**Tools:**
- Skills: plugin-dev:plugin-structure
- MCPs: none
- Linters: none

**Batch:** release

### Step 1: READMEs and CLAUDE.md Describe the Quick Command (task)

```text
1. Scope:
   - Artifact(s): bpe/README.md, README.md, CLAUDE.md, tests/retired-phrases.txt
   - Desired end state: the docs describe the two spec lines, the picker, the opening full run of the sweep, and the new cascade, and no file under bpe/, README.md, or CLAUDE.md still states the old cascade or a single test command per run.

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: grep

3. Do the work:
   - bpe/README.md: in the goal loop section, add a short passage on the quick command: the two lines under `## Available tooling`, that the changed files pick the command through `goal-state.py test-command`, that the final sweep opens with the full command and step mode always uses it, and that the goal condition is always the full command. Check the Mermaid diagram of the loop: add the opening full run before the sweep's first review only if the diagram shows the sweep's steps; keep the diagram renderable.
   - bpe/README.md: where the verification command cascade is described, state the new order (the spec's line, then the manifest, then asking).
   - README.md: update any sentence that names the cascade or the test command of a goal run.
   - CLAUDE.md: in "Layout Under `bpe/`", add `test-command` to what `goal-state.py` does; in "The Goal Loop", add two or three sentences on the picked command, `--rev` for a Finalize-Report, the recorded `mode`, and the sweep's opening run with the `full-test-failure` block; in "Commands", keep `just check` as the gate. Do not repeat what Goals in spec.md says about behavior beyond what a reader of the code needs.
   - Grep bpe/, README.md, and CLAUDE.md for stale claims: `manifest autodetect, then`, `pytest -q` beside "first", "the run's test command" where a dispatch now picks, and every frontmatter description and intro sentence of the files Sections 3 and 4 edited. Fix each hit.
   - Add to tests/retired-phrases.txt any wording this step retires that could come back.

4. Verify:
   - uv run pytest tests/test_retired_phrases.py tests/test_spec_writes.py tests/test_agent_prompts.py -q

5. Document:
   - none (this step is the documentation)
```

### Step 2: Bump the Version to 0.7.12 (task)

```text
1. Scope:
   - Artifact(s): bpe/.claude-plugin/plugin.json
   - Desired end state: `version` reads `0.7.12`, the plugin validates, and the gate passes.

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: claude plugin validate, just

3. Do the work:
   - Set `"version": "0.7.12"` in bpe/.claude-plugin/plugin.json.
   - Grep the repo (outside .ai-sessions/ and spec.md) for `0.7.11` and update only a place that states the current version, such as an install-check test fixture that reads the real manifest; leave dated records alone.

4. Verify:
   - claude plugin validate ./bpe && just check
   - A missing-icon warning from the validator is expected.

5. Document:
   - none
```

## Implementation Guidelines

- `just check` is the gate after every change, and a change to Python behavior is written test-first.
- Scripts under `bpe/` stay standard library only, Python 3.11 or later, with their PEP 723 headers; script filenames stay hyphenated and tests load them by path.
- Python follows the python:python skill: full type hints, Google-style docstrings, no single-letter names, no one-caller helper extracted only to shorten its caller, argparse with paired short and long flags where a script takes options of its own.
- A rule that more than one skill or agent depends on lives in one reference file; a skill or agent file points at it and does not restate it.
- When a step changes a contract, grep `bpe/skills/`, `bpe/agents/`, `bpe/references/`, and both READMEs for the old wording, frontmatter descriptions and intro sentences included.
- Wording a contract change retires goes into `tests/retired-phrases.txt`, with every hit under `bpe/`, `README.md`, and `CLAUDE.md` fixed in the same step.
- Committed prose has no em-dash or en-dash characters, uses straight quotes, one sentence per line, and Title Case headings.
- No step edits `spec.md` or `bpe/templates/goal.md.tmpl`.
- A step that departs from this plan records the deviation in `.ai-sessions/notes.md` before its recorded test run.

## Success Metrics

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- With both lines set, `goal-state.py test-command --full "<cmd>"` prints the quick command for a batch that touches no full-command path and the full command for one that does, untracked files included.
- `test-command` prints the full command for step mode, an unrecorded mode, the `sweep` batch, a missing or lone line, and a missing spec.
- `check-artifacts.py` fails a spec with one of the two lines and passes this repo's own spec.md with nothing printed.
- The playbook has the orchestrator check each report against the picked command, with `--rev` for a Finalize-Report, and adds no new send-back kind.
- The final sweep opens with the full command, and a red run becomes a `full-test-failure` block fixed before pass 1.
- `/bpe:goal` and `/bpe:init` read the spec's `**Verification command:**` line before the manifest.
- `just loop-eval --dry-run` lists twelve scenarios, `full-only-break` among them.
- No phrase in `tests/retired-phrases.txt` appears under `bpe/`, `README.md`, or `CLAUDE.md`.

## After the Loop

These are the owner's steps, outside the goal run.

- Run `just loop-eval` live on opus (never a Fable model) and record the result in `.ai-sessions/research/loop-eval-0.7.12.md`: which of the twelve scenarios reached their paths, and both executor-report counts.
- Run `/bpe:plan --archive` to fold the item into spec.md, then open the release pull request for `release-0.7.12`, which closes #84.
