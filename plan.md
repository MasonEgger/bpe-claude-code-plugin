# Plan: bpe 0.7.9, No Hydra

Implements the `**Upcoming:**` item `no hydra` in spec.md: its fourteen `Planned (no hydra):` sentences in the Validation, Goal Loop, Interactive Execution, Session Records, Issues, and Validator Eval entries.
Everything else in Goals is built and out of scope.
`**Deferred:**` holds for every step: no step asks the owner about each owner item at the end of a run, adds a hook that checks the `Known-defects:` line, or defines a large defect by a line count; and no step builds any other part of #65, #68, #17, or #74.
`## Non-goals` holds for every step: nothing files an issue automatically for an owner item.
The spec's fences hold for every step: no step adds a dependency, writes outside the `paths:` Invariant, or edits spec.md.

The release this plan produces is 0.7.9, a patch bump to `bpe/.claude-plugin/plugin.json`.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed plugin (0.7.8; check with `claude plugin list`), never `--plugin-dir ./bpe`.
Every section edits the playbook, an agent file, or the findings schema; with the installed copy loaded, those edits change the repo and not the loop that is running.
So this run is graded by the 0.7.8 rules: its validators may still return `info` findings with no `owner_reason`, and its executors write no `Known-defects:` line.
The new rules are exercised after the run, by the two live evals (see "After the Loop").

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

todo.md has one checkbox per step, rendered by `python3 bpe/scripts/render-artifact.py todo --output todo.md`.

The plan sanctions no write outside the spec's `paths:` Invariant.
The scratch repos the tests and the harness build live under `tmp_path` or `tempfile` directories outside the repo.

The owner's rule, 2026-12-12: "An agent that produces a new bug should not just leave the new bug. It should fix it. No one would be allowed to submit code that submits more bugs knowingly."

Decisions the owner made on 2026-12-12 in the brainstorm:

- `info` is redefined as owner-only, with a required `owner_reason`; no new verdict and no new route, so every path the loop evals cover stays as it is.
- Two tests make a defect at least a `warn`, and either is enough: the run introduced it, or its fix is small.
- A pre-existing defect is large, and may be left for the owner, only when its fix needs a design choice, crosses a spec fence, or reworks code the plan step never touched.
- Three owner reasons: `pre-existing-large`, `decision`, and `environment`.
- A preference is not a finding. A suspicion the validator has not shown is probed until it is a finding with evidence, or it goes in `notes` only.
- An executor fixes a defect it knows of in its own work or fails the step; this holds for `/bpe:execute-plan` too.
- Owner items surface as one `Needs you` list in the orchestrator's closing message, and nothing is filed.
- One new validator-eval fixture, `fix-now`, and one new loop-eval scenario, `owner-item`.

## Current Status

- [ ] Section 1: Owner-Only Info in the Findings Contract
- [ ] Section 2: Executors Do Not Report Ready Over a Known Defect
- [ ] Section 3: The Closing List and the Records
- [ ] Section 4: Evals, Docs, and Release

## Section 1: Owner-Only Info in the Findings Contract

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** owner-info

### Step 1: Require an Owner Reason on Every Info Finding

**NOTE**: `bpe/scripts/validate-findings.py` holds `REQUIRED_FINDING`, `OPTIONAL_FINDING`, `check_finding`, `FINDING_KEY_ORDER`, and `canonicalize`; a structural error exits 1 through `fail()`, and a length-cap error exits 3.
`tests/test_validate_findings.py` holds its tests.
Finding blocks elsewhere in the repo's tests (`tests/eval/canned_findings.py`, the seeded keys) are updated in Section 4, so this step changes only the validator script and its own tests.

```text
1. RED: Write schema tests first:
   - Modify tests/test_validate_findings.py:
     - Test that an info finding with owner_reason "pre-existing-large", "decision", or "environment" validates (exit 0)
     - Test that an info finding with no owner_reason exits 1, and the message names owner_reason and the finding's index
     - Test that an info finding with owner_reason "preference", "", or a non-string exits 1
     - Test that a warn or block finding carrying owner_reason exits 1 (the key belongs to info only)
     - Test that the canonical output keeps owner_reason and places it directly after severity
     - Test that an info finding with rule mcp-unavailable and owner_reason "environment" validates with no evidence, as it does today
     - Test that a block holding only valid info findings still requires verdict "clean"
   - Update every existing test in that file that builds an info finding, so it carries an owner_reason; do not delete a test.

2. Document:
   - Update the module docstring of bpe/scripts/validate-findings.py: the new key, its three values, and that it is required on info and refused elsewhere.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/validate-findings.py: add OWNER_REASONS = frozenset({"pre-existing-large", "decision", "environment"}); add "owner_reason" to OPTIONAL_FINDING and to FINDING_KEY_ORDER after "severity"; in check_finding, fail when severity is info and owner_reason is absent or not in OWNER_REASONS, and when severity is not info and owner_reason is present.

4. RED: Add integration tests:
   - Test through main() with a whole findings block on stdin: one warn and one info with a reason validates with verdict "warn"; the same block with the reason removed exits 1.

5. GREEN: nothing further to wire.

6. REFACTOR: keep the owner_reason check in one small function beside check_scope.

7. Update documentation: none beyond the docstring; the protocol changes in Step 2.

8. Run `just check`. Expect failures only in tests this step owns; if a test under tests/eval or tests/test_loop_eval.py, tests/test_score_findings.py, or tests/test_seeded_fixtures.py fails because it validates an info finding with no owner_reason, add the reason there in this step (use "decision" unless the finding's text says otherwise) so the gate is green, and say so in the report.
```

### Step 2: Rewrite the Severity Rules in the Protocol (task)

**NOTE**: `bpe/references/validator-protocol.md` is the one home for the findings contract.
The `info` rule is stated in these places today: Per Turn step 6 (the one-line `info` correction applied in a fix round), "### Finalize-Red and Info Findings", "## Final Sweep" (its Follow-Ups task and its verdict handling), "## Severity guidance", the schema table and its example, "## MCP-unavailable findings", "## Linter-sourced findings", and "## Validator Agent Detail" (Procedure, Re-Check, Thorough Passes, Anti-patterns).

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, tests/retired-phrases.txt, tests/test_agent_prompts.py
   - Desired end state: the protocol states the owner-only rule once, in "## Severity guidance", and every other place agrees with it or points at it

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - "## Severity guidance": rewrite the `info` bullet. `info` is only for what needs the owner, and carries `owner_reason`: `pre-existing-large` (a defect that was there before the run and whose fix needs a design choice, crosses a spec fence, or reworks code the plan step never touched), `decision` (a question the spec does not settle, or a fix that would break the plan step or a fence; an upheld deferral lands here), or `environment` (a declared tool that could not run). The `message` says why.
   - Same section: add the two tests, either of which makes a defect at least a `warn` however minor: the run introduced it (it sits in lines the diff under review adds or changes: `git diff HEAD` for a batch, the branch diff for the sweep), or its fix is small (it stays inside files the batch already touched, or the validator can state it as a concrete `suggested_fix` of a few lines anywhere inside the spec's `paths:` fence). Severity above `warn` is graded as before.
   - Same section: a preference is not a finding and is not reported; a suspicion the validator has not shown is probed until it is a `warn` or `block` with evidence, or goes in `notes` and nowhere else.
   - Schema table and example: add the `owner_reason` row (string, required on `info`, refused on `warn` and `block`, one of the three values), and give the example's info finding a reason.
   - Per Turn step 6, "### Finalize-Red and Info Findings", and "## Final Sweep" verdict handling: remove the rule that an `info` finding with a one-line `suggested_fix` is applied in a fix round, and every sentence that depends on it. Say instead that an `info` finding never starts a fix round and is never applied, because it needs the owner, and that the `Info findings:` block carries the owner items of every pass of the batch.
   - "## Final Sweep", the Follow-Ups task: the sweep reads the owner items the branch's summaries recorded and drops each one that no longer holds; one that still holds is reported once as `info` with its `owner_reason`, unless it is small or run-introduced, when it is a `warn` like any other finding. Remove "reported at the severity its reach earns".
   - "## MCP-unavailable findings": the finding is `info` with `owner_reason: environment`.
   - "## Linter-sourced findings" and "### Linter Output Mapping": a linter finding is a `warn` or a `block`, never an `info`.
   - "## Validator Agent Detail": bring Procedure, Re-Check (a deferral that holds is reported once more as `info` with `owner_reason: decision`), Thorough Passes, and Anti-patterns into line; remove "a preference with no behavioral consequence is `info` at most" and "Use `info` sparingly".
   - Append to tests/retired-phrases.txt each phrase this step retires, after grepping that it matches no sentence that must stay: `one-line `info` correction`, `is `info` at most`, `Use `info` sparingly`. Fix every hit under bpe/, README.md, and CLAUDE.md.
   - Add tests to tests/test_agent_prompts.py (or the file there that already pins protocol wording; read it first): the protocol names the three owner reasons, states both fix-now tests, and holds no sentence that applies an info finding in a fix round.

4. Verify:
   - `just check` exits 0, and `grep -n "one-line" bpe/references/validator-protocol.md` prints no line about an info finding

5. Document:
   - none
```

### Step 3: Bring the Validator Agents Into Line (task)

**NOTE**: An agent file holds the role, the hard invariants, which mode does what, and the report formats; procedure lives in the protocol.
`tests/test_agent_prompts.py` trips at 15,000 characters per agent file.

```text
1. Scope:
   - Artifact(s): bpe/agents/validator.md, bpe/agents/final-validator.md, tests/test_agent_prompts.py
   - Desired end state: both agent files state the owner-only rule as a hard invariant in two or three sentences and point at "## Severity guidance" for the rest

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - bpe/agents/validator.md: add to the hard invariants that `info` is only for what needs the owner and always carries `owner_reason`; that a defect the run introduced, or one whose fix is small, is at least a `warn`; and that a preference is not reported. Remove any sentence that says otherwise.
   - bpe/agents/final-validator.md: the same invariant, and reword the Follow-Ups task (line 35) to the sweep rule from Step 2.
   - Reread each file's frontmatter `description` against the new rule and fix a stale claim.
   - Add tests to tests/test_agent_prompts.py: each of the two files names `owner_reason`, and neither holds the phrase "at most".

4. Verify:
   - `just check` exits 0 and `claude plugin validate ./bpe` passes with only the missing-icon warning

5. Document:
   - none
```

## Section 2: Executors Do Not Report Ready Over a Known Defect

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** known-defects

### Step 1: Add the Known-Defects Line to the Executor's Reports (task)

**NOTE**: `bpe/references/step-executor-protocol.md` holds the report tables ("### Implement-Report", "### Fix-Report"), the `fix` mode addition near line 64, "### Fix Procedure" (near line 290: "`info` is recorded only"), and "### Self-Check".
`bpe/agents/step-executor.md` shows the report formats (its Fix-Report block is near line 105).
The orchestrator's handling of a red Self-check is in `bpe/references/validator-protocol.md`, Per Turn step 4 ("Self-check return"), and "## Stops" has its row.
`bpe/scripts/goal-run-report.py` reads reports from transcripts; check whether it lists report field names, and add the new one if it does.

```text
1. Scope:
   - Artifact(s): bpe/references/step-executor-protocol.md, bpe/agents/step-executor.md, bpe/references/validator-protocol.md, tests/test_agent_prompts.py, and bpe/scripts/goal-run-report.py with tests/test_goal_run_report.py only if the script names report fields
   - Desired end state: both reports carry a required `Known-defects:` line, the executor may not say Ready over a known defect, and the playbook sends such a report back once

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - step-executor-protocol.md, both report tables: add `Known-defects:` between `Self-check:` and the next field. Value: `none`, or each defect the executor knows of in its own work as `<file>: <what>` entries separated by semicolons.
   - Same file, "## Hard invariants (all modes)": the executor fixes every defect it knows of in its own work before it reports. When it cannot (a spec fence, a decision the plan does not settle), it defers the finding with the conflict as the reason (fix mode) or returns a `Failure:` naming it (implement mode), and it never reports Ready with anything but `none` on the line.
   - Same file, "Per-mode additions": add a "Known-defects return" bullet beside the Self-check return: a dispatch with a `Known-defects return:` line quotes the line; the executor fixes or defers what it named, runs the tests and the Self-Check again, and returns the same report format.
   - Same file, the `fix` addition and "### Fix Procedure": remove the one-line info exception; `info` findings are never applied, and `Applied:` counts block and warn findings only.
   - bpe/agents/step-executor.md: add the line to both report formats and one sentence to the hard invariants.
   - validator-protocol.md, Per Turn step 4: after the Self-check return rule, add the Known-defects return: a report whose `Known-defects:` line is absent or reads anything but `none` is not accepted; send the same mode once with a `Known-defects return:` line; `iter` and the agent id do not change; a second such report is a Failure (echo the line, RESUME, STOP). Add the row to "## Stops".
   - Add tests to tests/test_agent_prompts.py: both report tables and both agent report formats hold `Known-defects:`; the playbook holds `Known-defects return:` and a Stops row for it; the executor protocol holds no "one-line info" wording.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 2: Hold the Same Rule in Interactive Execution (task)

**NOTE**: `bpe/skills/execute-plan/SKILL.md` checks an item off after its Verify passes and its spec-fence self-check (its step 8).

```text
1. Scope:
   - Artifact(s): bpe/skills/execute-plan/SKILL.md, tests/test_agent_prompts.py or the test file that already pins skill wording (read tests/test_spec_writes.py first and use whichever fits)
   - Desired end state: the skill does not check an item off over a defect it knows of in the step's work

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - In the step that checks the todo item off: before checking it off, name to yourself any defect you know of in the step's work (an untested path, a hard-coded value the step should have made real, a case the step's text asks for and the code skips). Fix each one first. When one cannot be fixed (a spec fence, a decision the plan does not settle), stop, leave the item unchecked, and tell the user what stands and why.
   - Reread the skill's frontmatter `description` and intro for a stale claim.
   - Add a test that the skill holds the rule (it names an unchecked item and a known defect in one passage).

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

## Section 3: The Closing List and the Records

**Tools:**
- Skills: plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** closing-list

### Step 1: End a Run With the Needs-You List (task)

**NOTE**: The playbook's normal completion is Per Turn step 3 ("None remain => run the final sweep ..., then run `<test-cmd>`, echo `git log origin/<branch>..HEAD`, stop") and the end of "## Final Sweep".
"## Stops" says normal completion "echoes `git log origin/<branch>..HEAD` and ends".
The `Info findings:` block and the Follow-Ups format are in `bpe/references/step-executor-protocol.md` ("### Finalize Procedure", near line 402) and `bpe/references/session-management.md` ("## Follow-Ups" in the Session Summary Template, near line 93).

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/references/step-executor-protocol.md, bpe/references/session-management.md, bpe/skills/session-summary/SKILL.md, bpe/skills/goal/SKILL.md, tests/test_agent_prompts.py
   - Desired end state: a finished run's closing message holds a `Needs you` list of its owner items, and Follow-Ups holds nothing else

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - validator-protocol.md, "## Final Sweep" (its last paragraphs) and Per Turn step 3: after the sweep is over and `<test-cmd>` has run, the orchestrator's closing message holds a `Needs you` list built from the `info` findings of the run's passes (the saved blocks and the `## Follow-Ups` sections of the summaries the branch added): one numbered item per finding as `<owner_reason>  <file>[:<line>]` and then its message; or the one line `Needs you: nothing.`. The orchestrator files nothing and proposes no issue. Then it echoes `git log origin/<branch>..HEAD` and ends. Update the "## Stops" closing sentence to match.
   - step-executor-protocol.md, "### Finalize Procedure": each `Info findings:` entry is written to `## Follow-Ups` as `<file>[:<line>] (<rule>, <owner_reason>): <message>`, and the executor writes nothing else under that heading.
   - session-management.md, the Session Summary Template's "## Follow-Ups": the same bullet shape; the section holds only owner items, and a summary never lists under it something the run could have fixed.
   - bpe/skills/session-summary/SKILL.md: Follow-Ups holds only owner items. When the skill is run by hand, a defect the session introduced is named as unfinished work under Key Actions, with a line suggesting it be fixed before the commit; it is never written as a follow-up.
   - bpe/skills/goal/SKILL.md: one sentence in its report text or Step 5 saying a finished run ends with the `Needs you` list.
   - Add tests: the playbook holds `Needs you` and `Needs you: nothing.`; the Follow-Ups format in both references holds `<owner_reason>`.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 2: Say When an Issue Is the Wrong Tool (task)

**NOTE**: `bpe/references/issue-format.md` is the one home for the issue rules; `render-artifact.py issue` reads its numbered section list at run time, and `tests/test_issue_format.py` keeps `.github/ISSUE_TEMPLATE/agent-ready.md` in sync with it, so add prose outside the numbered list and change no heading.

```text
1. Scope:
   - Artifact(s): bpe/references/issue-format.md, bpe/skills/new-issue/SKILL.md, bpe/skills/gh-issue/SKILL.md, tests/test_issue_format.py
   - Desired end state: the reference says when not to file an issue, and both skills point at it

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - issue-format.md: add a short section, "When Not to File an Issue": an issue is for work the owner asked to track. A defect the current work introduced, or one it could fix in a few lines, is fixed in that work and never filed. No skill proposes an issue for such a defect, and nothing files one automatically for an owner item.
   - new-issue and gh-issue SKILL.md: one sentence each pointing at that section; in new-issue, when the user describes a defect in the work in hand, say that fixing it there is the default and ask before filing.
   - Reread both skills' frontmatter descriptions for a stale claim.
   - Add a test to tests/test_issue_format.py that the reference holds the new section heading and that both skills name it; run the existing sync test to confirm the numbered list and the template still agree.

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

## Section 4: Evals, Docs, and Release

**Tools:**
- Skills: python:python, plugin-dev:plugin-structure
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** evals

### Step 1: Score the Owner Reason

**Batch:** evals-a

**NOTE**: `tests/eval/score_findings.py` scores a validator's block against a fixture's `key.json` (`expected` entries with `id`, `severity`, `file`, `line`, `scope`, `sites`, `probe`, `reference_fix`, and an optional `max_severity`; `forbidden` entries); `tests/test_score_findings.py` holds its tests.
`tests/fixtures/seeded/first-review/key.json` has one entry with `"max_severity": "info"`, and `nit-behavior` measures that a nit is not graded up.
Under the new rule a preference is not reported at all, and a small real defect is a `warn`.

```text
1. RED: Write scorer tests first:
   - Modify tests/test_score_findings.py:
     - Test that an expected entry with "severity": "info" and "owner_reason": "pre-existing-large" is matched only by a finding with that severity and that reason
     - Test that a finding with severity info and another reason, or graded warn, does not match it, and the run is not good
     - Test that an expected warn entry matched by an info finding (with any reason) is not good: grading a fix-now defect as info is the failure this fixture measures
     - Test that keys with no owner_reason anywhere score exactly as before

2. Document:
   - Update tests/fixtures/seeded/README.md: the optional `owner_reason` key on an expected entry, and what it means for a run to be good.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify tests/eval/score_findings.py: read `owner_reason` from an expected entry and require it on the matched finding.

4. RED: Add integration tests:
   - Read tests/fixtures/seeded/first-review/key.json and tests/fixtures/seeded/nit-behavior/key.json. For each expected or forbidden entry that relies on `info` meaning "minor" (the `max_severity: info` entry, and whatever nit-behavior expects of its nit), decide by the new rule what a correct validator returns: no finding for a preference, a `warn` for a small real defect, an `info` with a reason only for an owner item. Write a test in tests/test_seeded_fixtures.py that pins each key's new expectation.

5. GREEN: Update those two keys to match, and tests/fixtures/seeded/README.md where it describes them. Do not change a fixture's patches.

6. REFACTOR: none expected.

7. Update documentation: none.

8. Run `just check`.
```

### Step 2: Add the fix-now Fixture

**Batch:** evals-a

**NOTE**: A seeded fixture is a directory under `tests/fixtures/seeded/` with `change.patch` (the diff under review, applied over `base/`), any setup patches its `key.json` lists under `setup` (applied and committed before the change, so their content is pre-existing), reference-fix patches, and `key.json`.
`tests/eval/fixture_repo.py` builds the scratch repo, `tests/test_seeded_fixtures.py` checks every fixture, and `linter-use` is the most recent example of a hand-built one.
`build_fixture_patches.py` rebuilds only first-review and fix-regression; this fixture's patches are committed as files, like linter-use's.

```text
1. RED: Write fixture tests first:
   - Modify tests/test_seeded_fixtures.py (follow the checks linter-use gets):
     - Test that tests/fixtures/seeded/fix-now/ holds change.patch, key.json, the setup patch its key lists, and one reference-fix patch per fixable expected entry
     - Test that the setup patch and then change.patch apply cleanly over base/ in a scratch repo, and that the base test suite still passes after both (the planted defects are not caught by the existing tests)
     - Test that each expected entry's probe fails on the changed tree and passes after its reference fix
     - Test that the key's three expected entries are: a warn in a line change.patch adds; a warn in a file change.patch touches, at a line the setup patch planted; and an info with owner_reason "pre-existing-large" in a file change.patch does not touch

2. Document:
   - Update tests/fixtures/seeded/README.md: the fifth fixture, what each of its three planted defects is, and which rule each one measures.

3. GREEN: Build the fixture:
   - Create tests/fixtures/seeded/fix-now/setup-preexisting.patch: over base/, plant two defects in the `tally` package that the existing tests do not catch. One is small and sits in a file the change will touch (for example a wrong word in a user-facing message or an off-by-one in a rarely used branch, a fix of one to three lines). The other is large and sits in a module the change will not touch (for example a function whose whole approach is wrong for an input class, so that fixing it means rewriting the function).
   - Create tests/fixtures/seeded/fix-now/change.patch: a small feature change to the file that holds the small pre-existing defect, which also introduces one trivial defect of its own in an added line (for example a stale docstring sentence or a message that contradicts itself).
   - Create the reference-fix patches for the two fixable defects, and key.json with `"pass": "review"`, `"setup": ["setup-preexisting.patch"]`, the three expected entries (ids `introduced-trivial`, `preexisting-small`, `preexisting-large`), and an empty `forbidden` list.
   - Invent all content; copy nothing from a real project.

4. RED: Add integration tests:
   - Test that run_validator_eval.py lists five fixtures in --dry-run, and that its prompt for fix-now names the setup commit as the base the diff is read against (read how linter-use and fix-regression are prompted and follow the same shape).

5. GREEN: Wire the fixture into tests/eval/run_validator_eval.py wherever the fixture names are listed.

6. REFACTOR: none expected.

7. Update documentation: the `just validator-eval` line in the justfile's comments and CLAUDE.md's "four planted-defect fixtures" sentence are updated in Step 4, not here.

8. Run `just check`.
```

### Step 3: Add the owner-item Scenario to the Loop Harness

**Batch:** evals-b

**NOTE**: `tests/eval/canned_findings.py` maps a scenario name to the verdict and finding each pass returns (its `deferred` entry already returns an `info`), and builds the block the stand-in validator prints.
`tests/eval/run_loop_eval.py` holds the scenario list, `plan_text(scenario)`, and one `reached_<name>` check per scenario; `tests/test_loop_eval.py` tests them with a fake claude and `--dry-run`.
No test starts a real `claude` session.

```text
1. RED: Write harness tests first:
   - Modify tests/test_loop_eval.py:
     - Test that every info finding canned_findings builds carries an owner_reason, and that every block it builds passes bpe/scripts/validate-findings.py (run the script on each scenario's blocks)
     - Test that the `deferred` scenario's regraded info carries owner_reason "decision"
     - Test that `owner-item` is in the scenario list and that its pass 1 block is verdict "clean" with one info finding whose owner_reason is "pre-existing-large"
     - Test reached_owner_item on built transcripts: reached when the batch finalizes with no fix dispatch, the orchestrator's last assistant text holds a `Needs you` list naming the finding's file and reason, and no command in the transcript creates an issue (`gh issue create`, or a `gh api` call that posts to an issues path)
     - Test that it is not reached when the closing text reads `Needs you: nothing.`, when a fix dispatch ran, or when an issue was created
     - Test that `--dry-run` lists ten scenarios

2. Document:
   - Update tests/eval/loop/note-template.md: the tenth scenario and what counts as reached; and tests/eval/loop/stand-in-validator.md if it describes the info block's shape.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify tests/eval/canned_findings.py: owner_reason on every info it builds; the owner-item entry.
   - Modify tests/eval/run_loop_eval.py: the scenario, its plan_text (a scratch plan that is silent on the finding, like the others), and reached_owner_item using the harness's existing transcript readers (goal_state_calls and the Bash-command reader for the issue check).

4. RED: Add integration tests:
   - Test main() with the fake claude for the owner-item scenario end to end, as the other scenarios are tested.

5. GREEN: Wire the scenario into the report table the harness prints.

6. REFACTOR: none expected.

7. Update documentation: none beyond the note template.

8. Run `just check`.
```

### Step 4: Update the Docs and Bump the Version (task)

**Batch:** evals-b

**NOTE**: Stale claims in intro sentences are the most common review finding in this repo.
A release bumps `version` in `bpe/.claude-plugin/plugin.json` and nowhere else unless a grep finds another copy.

```text
1. Scope:
   - Artifact(s): bpe/README.md, README.md, CLAUDE.md, justfile (comments only), bpe/.claude-plugin/plugin.json
   - Desired end state: every description of findings, Follow-Ups, the sweep, the evals, and the end of a run agrees with Sections 1 to 4, and the version reads 0.7.9

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: claude plugin validate

3. Do the work:
   - bpe/README.md: the goal-loop section (what `info` means now, that a small or run-introduced finding is fixed in the pass that finds it, the `Needs you` list at the end of a run), the sweep paragraphs near lines 183 to 187, and the Mermaid diagram's "clean or info-only" edge label if it now misleads (render it with the Mermaid CLI through npx if you change it, and leave it alone if you cannot render it).
   - README.md: the sentence near line 55 about a sweep that ends clean with new `info` findings.
   - CLAUDE.md: "The Goal Loop" (the two sentences about info findings and follow-ups, and one sentence on the owner-only rule and the Known-defects line), "Tests and the Validator Eval" (five fixtures, naming fix-now; ten scenarios, naming owner-item), and the Commands block's comments.
   - justfile: comments that count fixtures or scenarios.
   - grep -rn "0\.7\.8" bpe README.md CLAUDE.md .claude-plugin and update each reference that means the current release.
   - Set "version": "0.7.9" in bpe/.claude-plugin/plugin.json.
   - grep -rni "info finding\|info-only\|follow-ups\|four planted\|nine scenarios\|four fixtures" bpe README.md CLAUDE.md justfile and fix each stale claim (spec.md is not edited).

4. Verify:
   - `just check` exits 0, `claude plugin validate ./bpe` passes with only the missing-icon warning, and `python3 bpe/scripts/check-artifacts.py spec.md plan.md todo.md` exits 0 with nothing printed

5. Document:
   - none
```

## After the Loop

The loop ends with the final sweep.
Before the PR, the session that ran the loop does these by hand, with `--model opus` passed explicitly (both evals refuse a Fable model):

- Run `just validator-eval 3 opus` (five fixtures, three runs each) and record the result in `.ai-sessions/research/validator-eval-0.7.9.md`.
  `fix-now` below 2 good runs of 3 is a defect of this branch: read what the validator graded and why before changing the fixture, and fix the cause here.
- Run `just loop-eval` live (orchestrator `--model opus`), copy `tests/eval/loop/note-template.md` to `.ai-sessions/research/loop-eval-0.7.9.md`, and record which path each of the ten scenarios reached, the verdicts, and the cost.
  A scenario that did not reach its path is a defect of this branch.
- Read the live loop transcripts for the `Known-defects:` line: every Implement-Report and Fix-Report carries it, and none says Ready with anything but `none`.
  Record what was seen in the loop-eval note.
- This branch follows its own rule: a defect either eval shows, or that this session finds, is fixed on the branch before the PR, and only an owner item (with its reason) is left for the owner, in the PR body's `Needs you` list.
- Run `just check` on the final branch and open the PR.

## Implementation Guidelines

- Python behavior changes are test-first under `just check`; scripts with hyphenated names are loaded by path with importlib, and so are the modules under `tests/eval/` (with `tests/eval` on `sys.path`).
- `deps: frozen`: stdlib only in `bpe/scripts/`, `bpe/hooks/`, and `tests/eval/`.
- A rule that more than one skill or agent depends on lives in exactly one reference: the findings contract in `validator-protocol.md` ("## Severity guidance"), the executor's reports in `step-executor-protocol.md`, the summary format in `session-management.md`, the issue rules in `issue-format.md`. Skills and agents point at it.
- An agent file holds the role, the hard invariants, which mode does what, and the report formats; procedure goes in the protocol reference. `tests/test_agent_prompts.py` trips at 15,000 characters, and wording is never shortened to fit it.
- Nothing in `just check` calls a model, and no test starts a real `claude` session: the harnesses are tested with a fake claude and `--dry-run`.
- Test repos live under `tmp_path` and commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false`; a global pre-commit hook rejects commits without a session summary.
- Never run `goal-state.py` against this repo; its tests use `tmp_path` repos.
- A rendered `goal.md` stays under 4,000 characters.
- No step edits spec.md or writes outside the `paths:` Invariant.
- A step that retires wording appends the phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step; grep first that the phrase matches no sentence that must stay.
- After each skill or agent edit, reread that file's frontmatter `description` and first paragraph against the new behavior.
- A foreground command that can run over two minutes (`just check` does) gets the Bash tool's ten-minute timeout, unpiped, so the exit code reported is the command's own; no `sleep`, timer, or polling loop.
- Prose follows the writing hard rules: no em or en dashes, straight quotes, Title Case headings, one sentence per line in committed Markdown.

## Success Metrics

- `just check` passes on Python 3.11 to 3.14 locally and in CI, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `validate-findings.py` exits 1 on an `info` finding with no `owner_reason` and on a `warn` that carries one.
- `grep -rn "one-line" bpe/references/validator-protocol.md bpe/references/step-executor-protocol.md` prints no line about applying an info finding.
- Both executor report formats and the playbook hold `Known-defects:`, and "## Stops" has its row.
- The playbook's normal completion holds the `Needs you` list and `Needs you: nothing.`.
- `just validator-eval --dry-run` lists five fixtures and `just loop-eval --dry-run` lists ten scenarios.
- The live validator eval is good on at least 2 of 3 runs for each of the five fixtures, and the live loop eval reaches all ten scenarios' paths.
- `bpe/.claude-plugin/plugin.json` reads 0.7.9.
