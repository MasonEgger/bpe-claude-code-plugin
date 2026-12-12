# Plan: bpe 0.7.8, Spec Gates

Implements the `**Upcoming:**` item `spec gates` in spec.md: its twenty-one `Planned (spec gates):` sentences in the Spec Authoring, Planning, Artifact Checks and Rendering, and Artifact Gate Hooks entries.
The detail behind them is in issue #65 (this is its first package) and in the decisions listed below.
Everything else in Goals is built and out of scope.
The rest of #65 is on `**Deferred:**`, and no step builds any part of it: no rule inventory, no gate on the goal loop's playbook or the executor, no decision ids, no stale-install warning, no `bpe.toml`, no pre-commit or CI check, and no hook that reads anything but `spec.md`, `plan.md`, and `todo.md` at a repo root.
`## Non-goals` holds for every step: no hook denies or rewrites a write before it lands, so nothing here registers a `PreToolUse` hook.
The spec's fences hold for every step: no step adds a dependency, writes outside the `paths:` Invariant, or edits spec.md.

The release this plan produces is 0.7.8, a patch bump to `bpe/.claude-plugin/plugin.json`.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed plugin (0.7.7; check with `claude plugin list`), never `--plugin-dir ./bpe`.
Section 2 adds a hook and Section 3 edits skills; with the installed copy loaded, those edits change the repo and not the loop that is running.
The new hook is exercised after the run (see "After the Loop").

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

todo.md has one checkbox per step, rendered by `python3 bpe/scripts/render-artifact.py todo --output todo.md`.

The plan sanctions no write outside the spec's `paths:` Invariant.
The scratch repos the tests build live under `tmp_path`, outside the repo.

Decisions the owner made on 2026-12-11 in the brainstorm:

- Strict by default: a 0.7-layout spec is held to every rule unless it carries the legacy line, so a spec written freehand cannot pass by leaving something out.
- The legacy line is `<!-- bpe-spec: legacy -->`, alone on a line before the first `## ` heading and outside a code fence.
  It turns the hard spec rules into warnings, except `spec-section-order`.
- All nine canonical sections are required.
- `**Upcoming:**` holds only specified items: an item with no Planned sentence is a hard failure, and work named for later goes in `**Deferred:**`.
- Every rule that compares exact strings is hard, including the Open Work cell; only `goals-phase-heading` stays a warning.
- A Planned marker inside an inline code span is text about markers, not a marker (this repo's spec quotes the marker in backticks more than a dozen times).
- One hook script on two events: `PostToolUse` on `Write|Edit` reports, and `Stop` blocks once per failure and then lets the turn end.
- The hooks act only when the repo root holds a 0.7-layout `spec.md`, check only the three artifacts at the repo root, and at `Stop` check only those that differ from HEAD.
- A hook fails open: when it cannot run its check it prints nothing and exits 0.
- No `bpe.toml`.

The hook output mechanism, read from the plugin-dev hook reference on 2026-12-11: a command hook that exits 2 has its stderr fed back to the model, for `PostToolUse` and for `Stop` (where it also blocks the stop), and a JSON object on stdout may carry `systemMessage`.
The spec records this as an assumption; Section 2 builds to it, and the live check in "After the Loop" settles it.

## Current Status

- [ ] Section 1: Spec Rules in the Checker
- [ ] Section 2: The Artifact Gate Hook
- [ ] Section 3: Contracts, Docs, and Release

## Section 1: Spec Rules in the Checker

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** spec-rules

### Step 1: Add the Legacy Line and Make the Shape Rules Hard

**Batch:** spec-rules-a

**NOTE**: `check_spec` in `bpe/scripts/check-artifacts.py` returns `Problem` objects with a `hard` flag; today every Goals rule passes `hard=False`.
`tests/test_check_artifacts.py` holds `CLEAN_SPEC`, `write_spec`, `run_checker`, `rules_of`, and `TestSpecRules`; several of its tests assert that a Goals rule is a warning and must be rewritten here, not deleted.
`test_this_repos_spec_passes_with_no_warnings` must keep passing after every step of this section.

```text
1. RED: Write strictness tests first:
   - Modify tests/test_check_artifacts.py, in TestSpecRules (use write_spec and run_checker; build each spec from CLEAN_SPEC by string replacement):
     - Test that a 0.7-layout spec with no `### Feature Status` table exits 1 with `goals-status-table`
     - Test that a table whose header is not exactly Feature, State, Open Work, Docs, Code exits 1 with `goals-status-columns`
     - Test that a malformed marker (`Planned(x):`, `Planned (a (b)):`, `Known gap` with no colon) exits 1 with `goals-marker`
     - Test that a `###` heading under Goals named `0.4.0 Parity` still exits 0 and prints `goals-phase-heading`
     - Test that the same three failing specs, each with the line `<!-- bpe-spec: legacy -->` directly under the `# ` title, exit 0, print the same rule names, and also print exactly one `spec-legacy` line whose line number is the legacy line's
     - Test that a legacy spec whose canonical sections are out of order still exits 1 with `spec-section-order`
     - Test that the legacy line is not honored inside a code fence, after the first `## ` heading, or with other text on its line (each exits 1 on a spec with no table)
     - Test that a pre-0.7 spec carrying the legacy line prints only `spec-pre-0.7`
     - Test that CLEAN_SPEC still exits 0 with nothing printed
   - Rewrite, do not delete, each existing TestSpecRules test that asserted exit 0 for a rule that is now hard.

2. Document the rule set:
   - Update the module docstring of bpe/scripts/check-artifacts.py: the spec rules, which are hard, and the legacy line's exact text and placement.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py:
     - Add a constant LEGACY_LINE = "<!-- bpe-spec: legacy -->" and a function that returns the legacy line's line number or None, reading only lines from outside_fences that come before the first `## ` heading and equal the constant after stripping
     - In check_spec, pass hard=True for goals-status-table, goals-status-columns, and goals-marker; keep goals-phase-heading at hard=False
     - After the problems are collected for a spec with the legacy line, set hard=False on every problem whose rule is not spec-section-order and append Problem(path, <legacy line number>, "spec-legacy", "legacy layout; shape rules are warnings", hard=False)
     - Problem is a frozen dataclass: build new instances with dataclasses.replace

4. RED: Add integration tests:
   - Test through main() that two paths, one strict failing spec and one legacy spec in separate directories, exit 1 and print both files' lines

5. GREEN: Wire up integration minimally (main already calls check_spec; change nothing else).

6. REFACTOR: Keep check_spec readable: one place decides strictness, after the rules run.

7. Update documentation: none beyond the docstring; the reference and READMEs change in Section 3.

8. Verify meaningful test coverage of the new logic and run `just check`.
```

### Step 2: Require the Nine Canonical Sections

**Batch:** spec-rules-a

**NOTE**: `SPEC_SECTION_ORDER` already lists the nine headings.
`## External tool candidates` is not canonical and is never required.

```text
1. RED: Write section tests first:
   - Modify tests/test_check_artifacts.py, in TestSpecRules:
     - Test that CLEAN_SPEC with `## Non-goals` and `## Success criteria` removed exits 1 and prints two `spec-section-missing` lines at line 1, one naming each section, in canonical order
     - Test that each of the nine sections, removed alone, yields one `spec-section-missing` naming it (parametrize over SPEC_SECTION_ORDER; a spec left with neither `## Invariants` nor `## Roadmap / phase log` is pre-0.7, so remove one at a time)
     - Test that a section heading that appears only inside a code fence counts as missing
     - Test that a spec with no `## Goals` reports `spec-section-missing` for Goals and no Goals rule
     - Test that the legacy line turns the missing-section lines into warnings (exit 0)

2. Document: add spec-section-missing to the module docstring's rule list.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py: in check_spec, after the order check, append Problem(path, 1, "spec-section-missing", f"'{heading}' is missing") for each heading of SPEC_SECTION_ORDER absent from the H2 headings

4. RED: Add integration tests:
   - Extend CLEAN_SPEC only if it lacks one of the nine sections; every other spec literal in tests/test_check_artifacts.py that is meant to pass must hold all nine

5. GREEN: Fix the test literals.

6. REFACTOR: none expected.

7. Update documentation: none.

8. Run `just check`.
```

### Step 3: Read Upcoming Items and Planned Markers

**Batch:** spec-rules-b

**NOTE**: `PLANNED_MARKER` matches `Planned (ITEM):`.
Today the marker check reads every Goals line, backticks included; this step makes a marker inside an inline code span invisible to every marker rule, `goals-marker` included.
The Upcoming list is the top-level `- ` bullets between the `**Upcoming:**` line and the next line that starts with `**` and ends its label with `:**`, or the next `## ` heading.

```text
1. RED: Write parsing and rule tests first:
   - Modify tests/test_check_artifacts.py, new class TestSpecCrossReferences (specs built from CLEAN_SPEC):
     - Test that `Planned (alpha):` in Goals with `- alpha: text` under Upcoming passes
     - Test that `Planned (beta):` with no Upcoming item named beta exits 1 with `planned-unknown-item` at the marker's line, naming beta
     - Test that an Upcoming item `- gamma: text` with no marker exits 1 with `upcoming-unplanned` at the item's line, and that the message names gamma and says to write the sentences or move the item to Deferred
     - Test that an item's name is the text before its first colon, trimmed, and the whole bullet when it has no colon
     - Test that a single `- none` bullet is an empty list, and that an Upcoming label with no bullets is an empty list
     - Test that indented bullets, a paragraph after the list, and bullets under `**Shipped:**` or `**Deferred:**` are not Upcoming items
     - Test that a marker inside an inline code span (`` `Planned (ITEM):` ``), inside a code fence, or outside `## Goals` is not a marker: none of them satisfies an Upcoming item and none raises planned-unknown-item
     - Test that a malformed marker inside an inline code span no longer raises goals-marker
     - Test that two markers on one line, one in backticks and one not, count once
     - Test that a line with an odd number of backticks treats the text after the last backtick as outside a span
     - Test that names compare exactly: `Spec Gates` does not satisfy `spec gates`
     - Test that the legacy line turns both rules into warnings

2. Document: add the two rules and the three parsing definitions to the module docstring.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py:
     - Add upcoming_items(lines) returning (line_number, name) pairs
     - Add strip_code_spans(line) that blanks the text between paired backticks, and use it for every marker read in Goals
     - Add planned_markers(goals_lines) returning (line_number, item) pairs
     - In check_spec, add planned-unknown-item and upcoming-unplanned

4. RED: Add integration tests:
   - Test that REPO_ROOT / "spec.md" still exits 0 with nothing printed (the existing test; run it)

5. GREEN: Fix the code, never spec.md, if this repo's spec fails; if the spec itself is wrong, stop with a Blocker.

6. REFACTOR: check_spec is growing; move the Goals rules into one helper that takes the parsed pieces.

7. Update documentation: none.

8. Run `just check`.
```

### Step 4: Compare the Feature Status Table With the Entries

**Batch:** spec-rules-b

**NOTE**: The table's body rows are the `|` lines after the header and its separator row, up to the first line that is not a table row.
The entries are the `### ` headings under Goals other than `### Feature Status` and `### Rules Every Feature Follows`.
A table with the wrong columns gets `goals-status-columns` only.

```text
1. RED: Write table tests first:
   - Modify tests/test_check_artifacts.py, in TestSpecCrossReferences:
     - Test that a row whose Feature cell matches no entry heading exits 1 with `status-row-no-entry` at the row's line
     - Test that an entry heading with no row exits 1 with `entry-no-status-row` at the heading's line
     - Test that `### Feature Status` and `### Rules Every Feature Follows` need no row
     - Test that an Open Work cell of `none` passes, a cell naming an Upcoming item passes, `#65` passes, and `alpha, #65` passes
     - Test that a cell naming something that is neither exits 1 with `status-open-work` at the row's line
     - Test that an entry holding `Planned (alpha):` whose row's cell is `none` exits 1 with `status-open-work`, naming alpha
     - Test that an empty Open Work cell fails
     - Test that a table with wrong columns prints goals-status-columns and none of the three row rules
     - Test that a row with fewer than five cells fails status-open-work or status-row-no-entry without raising
     - Test that the legacy line turns all three into warnings

2. Document: add the three rules to the module docstring.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py: parse the rows (line number, cells) and the entries (line number, title, and the markers between this heading and the next `### `), then add the three rules

4. RED: Add integration tests:
   - Run the this-repo spec test again

5. GREEN: Fix the code if it fails.

6. REFACTOR: one small dataclass for a table row if it makes the rule code read better.

7. Update documentation: none.

8. Run `just check`.
```

### Step 5: Add the Fixture With the Shape That Passed

**Batch:** spec-rules-b

**NOTE**: Issue #65 describes the spec that passed on 2026-11-30: Goals as twelve numbered `###` sections for Phase 1 only, six one-line Upcoming items, no table, no markers.
The fixture is invented text with that shape, about a made-up project; nothing from the real project is copied.

```text
1. RED: Write the fixture tests first:
   - Modify tests/test_check_artifacts.py, new class TestPhaseScopedSpecFixture:
     - Test that tests/fixtures/specs/phase-scoped/spec.md exits 1
     - Test that its output holds goals-status-table and six upcoming-unplanned lines
     - Test that the same text with the legacy line inserted under the title (written to tmp_path as spec.md) exits 0 and prints spec-legacy
     - Test that the fixture has all nine canonical sections, so the failure comes from the Goals shape

2. Document:
   - Create tests/fixtures/specs/README.md: what the fixture is, that it is invented, and which rules it must fail

3. GREEN:
   - Create tests/fixtures/specs/phase-scoped/spec.md: a 0.7-layout spec for a made-up "Ledger" tool with all nine sections, `## Goals` holding twelve numbered `### ` sections, `**Upcoming:**` holding six one-line items named Phase 2 to Phase 7, no Feature Status table, and no markers

4. RED: Add integration tests:
   - Test that no hook-facing or checker code path treats a spec.md under tests/fixtures/ as this repo's spec: assert the existing this-repo test still reads REPO_ROOT / "spec.md"

5. GREEN: nothing to wire.

6. REFACTOR: none.

7. Update documentation: none.

8. Run `just check`.
```

## Section 2: The Artifact Gate Hook

**Tools:**
- Skills: python:python, plugin-dev:hook-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** gate-hook

### Step 1: Decide Whether the Hook Acts

**NOTE**: `bpe/hooks/context-check.py` and `tests/test_context_check.py` are the pattern: a stdlib-only script with a PEP 723 header, run in tests as a subprocess with the hook JSON on stdin.
The hook JSON carries `hook_event_name`, `cwd`, `tool_name`, `tool_input` (with `file_path` for Write and Edit), and, on Stop, `stop_hook_active`.
Test repos use `git -c core.hooksPath=/dev/null -c commit.gpgsign=false`.

```text
1. RED: Write the silent-case tests first:
   - Create tests/test_artifact_check.py (ABOUTME header; a run_hook(stdin_json, cwd) helper that runs bpe/hooks/artifact-check.py with sys.executable and returns exit code, stdout, stderr; a make_repo(tmp_path) helper that runs git init and writes files):
     - Test that stdin that is not JSON exits 0 with no output
     - Test that a directory that is not a git work tree exits 0 with no output, for both events
     - Test that a git repo with no spec.md and a failing plan.md exits 0 with no output, for both events
     - Test that a git repo whose root spec.md is pre-0.7 exits 0 with no output
     - Test that an unknown hook_event_name exits 0 with no output
     - Test that a missing `cwd` or `tool_input` exits 0 with no output
     - Test that the layout probe reads headings outside code fences only: a spec whose only `## Invariants` is inside a fence is not 0.7 layout

2. Document:
   - Create bpe/hooks/artifact-check.md: what the hook is for, the BPE-repo signal, the three root artifacts, the fail-open rule, and a section each for PostToolUse and Stop (filled in by Steps 2 and 3)

3. GREEN: Write MINIMAL code to make tests pass:
   - Create bpe/hooks/artifact-check.py (PEP 723 header, stdlib only, `from __future__ import annotations`):
     - repo_root(cwd): `git -C <cwd> rev-parse --show-toplevel`, None on any failure
     - is_bpe_repo(root): root/spec.md exists and has `## Invariants` or `## Roadmap / phase log` as an H2 outside a fence
     - main(): parse stdin, find the root, return 0 silently unless is_bpe_repo; dispatch on hook_event_name to two functions that return 0 for now
     - wrap main's body so any exception prints nothing and exits 0

4. RED: Add integration tests:
   - Test that a legacy-marked 0.7 spec counts as a BPE repo (assert through a later-visible effect in Step 2; here assert is_bpe_repo by loading the script by path with importlib)

5. GREEN: nothing further.

6. REFACTOR: none.

7. Update documentation: none.

8. Run `just check`.
```

### Step 2: Report Failures After a Write

**NOTE**: The hook holds no rule of its own: it runs `check-artifacts.py`, found beside it at `../scripts/check-artifacts.py`, as a subprocess with `sys.executable`, and reads the hard failures from the exit code and the printed lines.
The checker prints warnings and hard failures in one stream; this step needs a way to tell them apart, so the checker gains a `--hard-only` flag that prints only hard failures.

```text
1. RED: Write the PostToolUse tests first:
   - Modify tests/test_check_artifacts.py: test that `--hard-only` prints only the hard lines and leaves the exit code unchanged, on a legacy spec (nothing printed, exit 0) and on a strict failing spec
   - Modify tests/test_artifact_check.py (a BPE repo is make_repo with a strict, passing spec.md unless stated):
     - Test that a Write to root spec.md that leaves a hard failure exits 2, with the failure lines and one "fix before the turn ends" line on stderr and nothing on stdout
     - Test that a Write that leaves no hard failure exits 0 with no output
     - Test that a legacy spec with warnings exits 0 with no output
     - Test that a write to plan.md with a missing `**Tools:**` line exits 2 with plan-tools-missing
     - Test that a write to plan.md runs the check on todo.md too when it exists, and reports todo-plan-mismatch
     - Test that a write to .ai-sessions/x/plan.md, to tests/fixtures/specs/phase-scoped/spec.md, to a spec.md outside the repo, and to README.md each exit 0 with no output, in a repo whose root spec fails
     - Test that a relative file_path resolves against cwd, and that a path through a symlinked directory resolves to the root artifact
     - Test that tool_name Edit behaves as Write
     - Test that a checker script that is missing (run a copy of the hook from a directory with no ../scripts) exits 0 with no output

2. Document: fill in the PostToolUse section of bpe/hooks/artifact-check.md, and add `--hard-only` to the checker's docstring and argparse help.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py: add `--hard-only`
   - Modify bpe/hooks/artifact-check.py: root_artifact(root, file_path) returning the artifact name or None; run_checker(paths) returning (exit code, lines); the PostToolUse function prints the lines to stderr and returns 2 on a hard failure

4. RED: Add integration tests:
   - Test that the hook never changes the written file (compare bytes before and after)

5. GREEN: nothing further.

6. REFACTOR: keep the subprocess call in one function with a timeout under the hook's 10 seconds.

7. Update documentation: none.

8. Run `just check`.
```

### Step 3: Hold the End of a Turn Once

**NOTE**: On Stop the hook reads `git status --porcelain -- spec.md plan.md todo.md` at the root.
`stop_hook_active` true means this stop already follows a blocked stop.
The user-facing line goes out as a JSON object on stdout with a `systemMessage` key, exit 0.

```text
1. RED: Write the Stop tests first:
   - Modify tests/test_artifact_check.py:
     - Test that a modified root spec.md with a hard failure and stop_hook_active false exits 2 with the failure lines and the instruction "fix them, or tell the user which failure stands and why" on stderr
     - Test that the same state with stop_hook_active true exits 0, prints one JSON object on stdout whose systemMessage names spec.md and holds its failure lines, and prints nothing on stderr
     - Test that a failing spec.md that is committed and unchanged exits 0 with no output
     - Test that an untracked failing plan.md and a staged failing spec.md are both checked
     - Test that a spec replaced through a file copy (write the bytes without any hook call, as a Bash `cp` would) is caught at Stop
     - Test that a modified spec that passes exits 0 with no output
     - Test that two failing artifacts are both named
     - Test that a modified legacy spec with warnings exits 0 with no output
     - Test that a repo with no commits yet (everything untracked) checks the root artifacts
     - Test that a failing todo.md whose plan.md is unchanged is checked against that plan

2. Document: fill in the Stop section of bpe/hooks/artifact-check.md, including that the hook blocks once and then lets the turn end.

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/hooks/artifact-check.py: changed_artifacts(root) from git status; the Stop function per the tests

4. RED: Add integration tests:
   - Test the whole sequence in one repo: PostToolUse reports, Stop blocks, Stop with stop_hook_active lets through, then a fixing write is silent and Stop is silent

5. GREEN: nothing further.

6. REFACTOR: share the line formatting between the two events.

7. Update documentation: none.

8. Run `just check`.
```

### Step 4: Register the Hook (task)

**NOTE**: `bpe/hooks/hooks.json` holds one PostToolUse entry today and a `description` that lists the hooks.

```text
1. Scope:
   - Artifact(s): bpe/hooks/hooks.json, tests/test_artifact_check.py
   - Desired end state: artifact-check.py is registered as a PostToolUse command hook on the matcher `Write|Edit` and as a Stop command hook, each with timeout 10, beside the existing context-check entry, and the description names both hooks

2. Tooling:
   - Skills: plugin-dev:hook-development
   - MCPs: none
   - External: claude plugin validate

3. Do the work:
   - Add a test to tests/test_artifact_check.py that loads bpe/hooks/hooks.json and asserts: a PostToolUse entry with matcher `Write|Edit` whose command ends in `hooks/artifact-check.py"`, a Stop entry with the same command, timeout 10 on both, the context-check entry unchanged, and no PreToolUse key
   - Edit bpe/hooks/hooks.json to match, using `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/artifact-check.py"`
   - Update the `description` string

4. Verify:
   - `claude plugin validate ./bpe` passes with only the missing-icon warning, and `just check` exits 0

5. Document:
   - bpe/hooks/artifact-check.md: the registration, in one short section
```

## Section 3: Contracts, Docs, and Release

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:hook-development
- MCPs: none
- Linters: none

**Batch:** contracts

### Step 1: Update the Reference (task)

**NOTE**: `bpe/references/session-management.md` is the one home for the spec format.
Its "Goals Section (spec.md)" holds the bullets `**Spec without the table**` and `**Checker**`, and "Roadmap / Phase Log Section (spec.md)" defines `**Upcoming:**`.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, tests/retired-phrases.txt, tests/test_spec_writes.py
   - Desired end state: the reference states the strict default, the legacy line, the required sections, the Upcoming rule, and the checker's hard and warning rules, and no longer says a spec without the table keeps the earlier behavior

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - In "Spec Section Order (spec.md)": say all nine sections are required and that the checker fails a strict spec that lacks one
   - In "Roadmap / Phase Log Section (spec.md)": define `**Upcoming:**` as specified items only (each has at least one Planned sentence), say named-but-unspecified work goes in `**Deferred:**`, and say `- none` marks an empty list
   - In "Goals Section (spec.md)": replace the `**Spec without the table**` bullet with a `**Legacy spec**` bullet (the exact line, where it goes, what it changes, that only `/bpe:retrofit --resync` adds it and only on the user's choice, and that `/bpe:plan` plans a named section and the Archive routine skips the fold-in for such a spec); rewrite the `**Checker**` bullet to list the hard rules and the one warning, and to say a marker inside an inline code span is not a marker; say the Open Work cell is `none` or a comma-separated list of Upcoming item names and `#<n>` issue numbers
   - Add one short paragraph naming the artifact-check hook as a caller of the checker, pointing at bpe/hooks/artifact-check.md
   - Append to tests/retired-phrases.txt: `keeps the earlier behavior` and `The warnings never fail the check`; fix every hit under bpe/, README.md, and CLAUDE.md
   - Add tests to tests/test_spec_writes.py asserting the reference holds the legacy line's exact text and each new rule name (spec-section-missing, planned-unknown-item, upcoming-unplanned, status-row-no-entry, entry-no-status-row, status-open-work, spec-legacy)

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 2: Update the Spec-Writing Skills (task)

**NOTE**: `bpe/skills/brainstorm/SKILL.md` line 18 (merge mode) and its Saving list item 5 mention a spec with no table and "any later items the user named".
`bpe/skills/retrofit/SKILL.md` has Resync Mode.
`bpe/skills/gh-issue/SKILL.md` has a plan route that adds an Upcoming item.

```text
1. Scope:
   - Artifact(s): bpe/skills/brainstorm/SKILL.md, bpe/skills/retrofit/SKILL.md, bpe/skills/gh-issue/SKILL.md, tests/test_spec_writes.py, tests/retired-phrases.txt
   - Desired end state: the three skills match the reference, and point at it instead of restating the rules

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - brainstorm, Saving item 5: `**Upcoming:**` holds the item this build's Planned sentences name and nothing else; later items the user named go in `**Deferred:**` with a reason or trigger
   - brainstorm, merge mode: a spec with no table is either a legacy spec (it carries the legacy line; keep the earlier merge behavior) or a failing spec; for a failing spec, print the checker's lines, name `/bpe:retrofit --resync`, and stop
   - brainstorm, adjacency pass and Saving: say a Deferred item this run takes on moves to `**Upcoming:**` together with its Planned sentences
   - brainstorm and retrofit: say the skill never writes the legacy line into a spec it creates
   - retrofit, Resync Mode: when the checker exits 1 on the existing spec, show the failure lines and offer two repairs: rebuild Goals into entries and add the missing sections, or add the legacy line and change nothing else; the legacy line is added only on the user's choice and through the scratch, check, diff, and confirm path
   - retrofit, frontmatter description and intro: mention the legacy repair in one clause, so the description is not stale
   - gh-issue, plan route: it adds an Upcoming item only together with at least one Planned sentence, and stops with the checker's lines on a failing spec
   - Append `any later items the user named` to tests/retired-phrases.txt
   - Add tests to tests/test_spec_writes.py: brainstorm sends later items to Deferred; brainstorm and retrofit each say they never write the legacy line; retrofit's Resync Mode names both repairs; no skill but retrofit contains the legacy line's text

4. Verify:
   - `just check` exits 0 and `grep -rn "bpe-spec: legacy" bpe/skills` prints only retrofit hits

5. Document:
   - none
```

### Step 3: Make the Plan Skill Check the Spec First (task)

**NOTE**: `bpe/skills/plan/SKILL.md` "What to Plan" has a bullet for "Goals has no table", and its Archive routine step 7 skips the fold-in for a spec without the table.

```text
1. Scope:
   - Artifact(s): bpe/skills/plan/SKILL.md, tests/test_spec_writes.py
   - Desired end state: /bpe:plan runs the checker on spec.md before reading Goals and stops on exit 1; the no-table path is the legacy path

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - At the top of "What to Plan": run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py spec.md`; on exit 1 print the lines, name `/bpe:retrofit --resync` as the fix, write no plan.md, and stop
   - Reword the "Goals has no table" bullet: a legacy spec (it carries the legacy line); plan the section or package the user names
   - Archive routine step 7: "a spec without the table" becomes "a legacy spec"; when the fold-in removes the last Upcoming item, the list reads `- none`
   - Archive routine step 6 and the flag-handling text stay as they are
   - Add tests to tests/test_spec_writes.py: the check comes before the first mention of reading Goals in "What to Plan", and the fold-in text names `- none`

4. Verify:
   - `just check` exits 0

5. Document:
   - none
```

### Step 4: Update the Docs and Bump the Version (task)

**NOTE**: `CLAUDE.md` says "one hook in `bpe/hooks/`" and "`hooks.json` wires one Python hook".
A release bumps `version` in `bpe/.claude-plugin/plugin.json` and nowhere else unless a grep finds another copy.

```text
1. Scope:
   - Artifact(s): bpe/README.md, README.md, CLAUDE.md, bpe/skills/init/SKILL.md, bpe/.claude-plugin/plugin.json
   - Desired end state: every description of the checker, the hooks, and the spec format agrees with Sections 1 and 2, and the version reads 0.7.8

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: claude plugin validate

3. Do the work:
   - bpe/README.md: the check-artifacts.py description (hard spec rules, the legacy line, `--hard-only`); a short "Artifact Gate" part naming the two events, the BPE-repo signal, and what an owner of an older spec does (`/bpe:retrofit --resync`)
   - README.md: one or two sentences on the gate, where the plugin's features are listed
   - CLAUDE.md: "two hooks"; the hooks/ and scripts/ layout bullets; a sentence in "Fixed Shapes Come From Scripts" that a root artifact is also checked by the artifact-check hook on write and at the end of a turn; tests/fixtures/specs/ in "Tests and the Validator Eval"
   - bpe/skills/init/SKILL.md: only if it describes what the checker accepts or lists the hooks; otherwise leave it
   - grep -rn "0\.7\.7" bpe README.md CLAUDE.md .claude-plugin and update each version reference that means the current release
   - Set "version": "0.7.8" in bpe/.claude-plugin/plugin.json
   - grep -rni "one hook\|only hook\|warnings never\|every Goals rule is a warning" bpe README.md CLAUDE.md and fix each stale claim (spec.md is not edited; its Known gap lines are folded at archive)

4. Verify:
   - `just check` exits 0, `claude plugin validate ./bpe` passes with only the missing-icon warning, and `python3 bpe/scripts/check-artifacts.py spec.md` exits 0 with nothing printed

5. Document:
   - none
```

## After the Loop

The loop ends with the final sweep.
Before the PR, the session that ran the loop does these by hand:

- Live check of the hook, in a scratch repo outside this one, with `claude -p --model sonnet --plugin-dir <repo>/bpe` (never Fable, and never from a test): ask the session to write a failing `spec.md` with the Write tool and then stop.
  Read the transcript for three things: the failure lines reached the model after the write, the stop was blocked once, and the user-facing line appeared on the second stop.
  Record the result in `.ai-sessions/research/artifact-hook-0.7.8.md`.
  If the mechanism differs from the one the plan built to, that is a finding for this branch.
- Run the same scratch session in a repo with no `spec.md` and confirm the hook printed nothing.
- Run `python3 bpe/scripts/check-artifacts.py` against the owner's other projects' specs, read-only, and list which need `/bpe:retrofit --resync`; the list goes in the PR body's evidence, with project names left out.
- Comment on #65 with what this package closed and what stays deferred, then run `just check` on the final branch and open the PR.

## Implementation Guidelines

- Python behavior changes are test-first under `just check`; scripts and hooks with hyphenated names are loaded by path with importlib or run as subprocesses with `sys.executable`.
- `deps: frozen`: stdlib only in `bpe/scripts/` and `bpe/hooks/`, each script with a PEP 723 header.
- The hook holds no rule: every rule lives in `check-artifacts.py`, and a rule is described in exactly one reference, `session-management.md`.
- Test repos live under `tmp_path` and commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false`; a global pre-commit hook rejects commits without a session summary.
- No test starts a real `claude` session, and nothing in `just check` calls a model.
- A hook test asserts both streams and the exit code; "silent" means exit 0, empty stdout, and empty stderr.
- No step edits spec.md, registers a `PreToolUse` hook, or writes outside the `paths:` Invariant.
- This repo's own spec.md must exit 0 with nothing printed after every step; when it does not, fix the code, and stop with a Blocker if the spec itself is wrong.
- A step that retires wording appends the phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step.
- A foreground command that can run over two minutes (`just check` does) gets the Bash tool's ten-minute timeout; no `sleep`, timer, or polling loop.
- Prose follows the writing hard rules: no em or en dashes, straight quotes, Title Case headings, one sentence per line in committed Markdown.

## Success Metrics

- `just check` passes on Python 3.11 to 3.14 locally and in CI, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `python3 bpe/scripts/check-artifacts.py tests/fixtures/specs/phase-scoped/spec.md` exits 1, and the same spec with the legacy line exits 0 with warnings.
- `python3 bpe/scripts/check-artifacts.py spec.md` exits 0 with nothing printed.
- Each of #65's checker criteria fails with exit 1: an Upcoming item with no Planned sentence, a Planned sentence naming no Upcoming item, a row with no entry, an entry with no row, and a missing canonical section.
- `bpe/hooks/hooks.json` registers `artifact-check.py` on `PostToolUse` (`Write|Edit`) and on `Stop`, and holds no `PreToolUse` key.
- The hook tests show: report after a write, one block at the end of a turn, release on the second stop, and silence in a repo with no 0.7-layout spec, outside git, and for any path that is not a root artifact.
- The live check after the loop shows the failure lines reaching a real session.
- `bpe/.claude-plugin/plugin.json` reads 0.7.8.
