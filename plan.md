# Plan: bpe 0.7.11, Lean Records

Implements the `**Upcoming:**` item `lean records` in spec.md: its `Planned (lean records):` sentences in the Spec Authoring, Planning, Artifact Checks and Rendering, Interactive Execution, Goal Loop, Validation, Session Records, and Lessons entries.
Everything else in Goals is built and out of scope.
`**Deferred:**` holds for every step: no step adds a checker rule for `.ai-sessions/notes.md`, mines `lessons.md`, adds a command that cleans several repos at once, carries class rules in the notes file, moves `decisions.md`, renames `.ai-sessions/`, or generates a changelog.
`## Non-goals` holds for every step.
The spec's fences hold for every step: no step adds a dependency, writes outside the `paths:` Invariant, or edits spec.md.

The release this plan produces is 0.7.11, a patch bump to `bpe/.claude-plugin/plugin.json`.
Its pull request closes #82.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed plugin (0.7.10; check with `claude plugin list`), never `--plugin-dir ./bpe`.
Every section edits a reference, an agent file, a skill, or a script; with the installed copy loaded, those edits change the repo and not the loop that is running.

So this run is graded by the 0.7.10 rules, and three things follow.

- Each finalize still writes a `.ai-sessions/session-*.md` summary and may append to `.ai-sessions/lessons.md`, because the installed playbook's finalize check requires the summary.
  Those files are expected in every batch's diff.
  They are not a violation of the Invariant against scheduled records, which binds what the shipped files under `bpe/` say, and no validator reports them.
- The executor still writes deviations to the gitignored `.ai-sessions/implementation-notes.md`, and owner items still go to a summary's `## Follow-Ups`.
  No step creates `.ai-sessions/notes.md` in this repo.
- No step deletes a file under `.ai-sessions/`.
  The old summaries, the ones this run writes, and the archived `plan.md` and `todo.md` copies are removed by hand after the loop (see "After the Loop").

Before the run, on a new branch off `origin/main`, commit what the loop needs to find in HEAD: spec.md, plan.md, todo.md, `.ai-sessions/decisions.md`, and a `.gitignore` line for `.ai-sessions/retro/`.
`.gitignore` is outside the `paths:` Invariant, so that line is added by hand here and no step touches the file.

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

## Current Status

Nothing is built.
The spec carries the `Planned (lean records):` sentences and decisions D-0019 to D-0033.
The words every step uses:

- **Notes file**: `.ai-sessions/notes.md`, committed, with a `## Deviations` section and a `## Owner Items` section, each present only when it has an entry.
- **Retro**: what `/bpe:session-summary` writes when asked, at `.ai-sessions/retro/session-{YYYYMMDD}-{HHMM}-{slug}.md`, gitignored.
- **Frozen**: `.ai-sessions/lessons.md` is read and pruned, and nothing appends to it.

## Section 1: The Records Contract

**Tools:**
- Skills: plugin-dev:plugin-structure, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** records-contract

`bpe/references/session-management.md` owns every format under `.ai-sessions/`, so it changes first and the later sections point at it.

### Step 1: Define the Notes File and the Retro in the Reference

**NOTE**: `tests/test_agent_prompts.py` pins wording in the references. Three of its tests read a `## Follow-Ups` template section of `session-management.md` that this step removes; rewrite them in the RED phase so they pin the new sections.

```text
1. RED: Write the reference tests first:
   - Modify tests/test_agent_prompts.py:
     - Test that session-management.md has a heading "## Notes File (notes.md)" and that its section names the path `.ai-sessions/notes.md`, the two headings `## Deviations` and `## Owner Items`, and the three bullets `- Plan said:`, `- Deviated:`, and `- Impact:`.
     - Test that the same section gives the owner item bullet shape `- <file>[:<line>] (<rule>, <owner_reason>): <message>` and says a `<base>..<head>` pair line is not an owner item (this replaces the test that reads "pair line" from the Follow-Ups template).
     - Test that the section says a batch with no entry does not touch the file and that the file is deleted when the plan is archived.
     - Test that the section points at "### The Needs-You List" (this replaces the test that the Follow-Ups template does so).
     - Test that the reference has a heading "## Retro Files" whose section names `.ai-sessions/retro/` and says the directory is gitignored.
     - Test that the reference no longer has the headings "## Session Summary Files", "### Suggested Skills Populating Rule", or "## implementation-notes.md Format".
   - Run `uv run pytest tests/test_agent_prompts.py -q` and confirm the new tests fail.

2. Document the notes file:
   - In bpe/references/session-management.md, replace "## implementation-notes.md Format" with "## Notes File (notes.md)".
   - State: the path, that the file is committed, the two sections and the rule that each is present only when it has an entry, the deviation entry (a `### <plan section>, Step N` heading with the three bullets), the owner item bullet, that the section never holds something the run could have fixed, who writes each section (the executor in implement and fix modes for deviations, the executor in finalize mode for owner items, `/bpe:execute-plan` for a deviation in an interactive step), who reads it (every executor mode at its opening reads, `bpe:validator`, the final sweep, the fold-in), and that the Archive routine deletes it after the fold-in.
   - State that `plan.md` and `todo.md` never carry a deviation or an owner item.

3. GREEN: Write the retro section:
   - In the same file, replace "## Session Summary Files" and its template with "## Retro Files".
   - Keep the naming rule (timestamp from `date +%Y%m%d-%H%M`, a 2 to 3 word slug, `mixed-work`), move the location to `.ai-sessions/retro/`, and say the directory is gitignored and the skill adds the line when it is missing.
   - Keep the header, Goal Context with its populating rule, Key Actions, Prompt Inventory, Efficiency Insights, Process Improvements, and Observations in the template.
   - Remove the Deviations from Plan, Follow-Ups, and Suggested Skills for Next Session sections from the template, and remove "### Suggested Skills Populating Rule".
   - State that no skill, agent, or commit step writes a retro as part of a commit.

4. RED: Add the directory test:
   - In tests/test_agent_prompts.py, test that the "## Directory Structure" block of the reference lists `notes.md`, `retro/`, `decisions.md`, `research/`, and `handoffs/`, and lists no `session-` file at the top level of `.ai-sessions/`.

5. GREEN: Update "## Purpose" and "## Directory Structure" in the reference to match.

6. REFACTOR: Read the reference top to bottom and fix every sentence that still says a summary is written at a commit or read at the start of a session, except in the sections Step 2 of this section rewrites.

7. Update tests/retired-phrases.txt: add the lines `Deviations from Plan`, `Suggested Skills for Next Session`, and `implementation-notes.md Format`, then fix every hit the retired-phrases test reports under bpe/references/session-management.md only; hits in other files are fixed by the step that owns that file, so list them in the report and leave them.
   If the retired-phrases test cannot pass with hits left in other files, do not add the phrase in this step; name it in the report for the release step.

8. Verify meaningful coverage of the reference wording and run `just check`.
```

### Step 2: Retire the Archive Layout, Lesson Capture, and the Summary Reads (task)

**NOTE**: This step finishes the reference. The skills that follow these rules change in Sections 2 and 3.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, tests/test_agent_prompts.py
   - Desired end state: the reference describes an archive with no directory and no accomplishment.md, a frozen lessons.md, and an execute-plan startup that reads no summary.

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: none

3. Do the work:
   - Replace "## Plan Archives (accomplishment.md)" with "## Plan Archives": the Archive routine asks for a slug, appends `- <slug>: <one-line summary>` to `**Shipped:**` for a converged plan, runs the fold-in, and deletes plan.md, todo.md, and `.ai-sessions/notes.md` only after the user confirms the spec diff. Say that existing archive directories keep their accomplishment.md and spec-package.md. Remove the Archive Layout block and the accomplishment.md template.
   - In the same section, describe the fold-in's read of the notes file: each deviation corrects its Goals entry, each owner item becomes a `Known gap:` sentence, a `**Deferred:**` line, or is dropped by the user's call, the skill proposes one of the three, and the skill lists every notes entry with where it went beside the diff. A plan that did not converge gets no `**Shipped:**` line, keeps its Planned prefixes, and still takes its notes entries through the diff.
   - Replace "### Capturing Lessons" with "### Keeping a Lesson": nothing appends to lessons.md; a lesson is kept by proposing an edit to the file that acts on it (the project CLAUDE.md, a rules file, a skill or reference of the project), made only on a yes; a goal run records it as an owner item with `owner_reason: decision` whose message names the file and the edit. Keep "### Hybrid Format" and "### Lessons.md Template" as the description of a frozen file, and remove "### Category Guidelines" and "### Lesson Quality Examples" only if nothing else in bpe/ points at them (grep first).
   - Under "## Integration with BPE Workflow", replace the two `/bpe:execute-plan` subsections with one: at startup it reads plan.md, todo.md, and the notes file when it exists, reads the last five commit subjects for orientation only, and takes its skills from the stack and the step's Tools block.
   - In tests/test_agent_prompts.py, update or remove any test this rewrite breaks, and add one test that the reference no longer contains the string `accomplishment.md Template`.

4. Verify:
   - `! grep -n -i 'accomplishment.md Template\|Lessons Cross-Reference\|Find the Most Recent Summary' bpe/references/session-management.md` exits 0, and `just check` exits 0.

5. Document:
   - tests/retired-phrases.txt: add `accomplishment.md Template` and `Lessons Cross-Reference` when no hit remains under bpe/, README.md, or CLAUDE.md; otherwise name them in the report for the release step.
```

## Section 2: The Executor, the Playbook, and the Validators

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** loop-records

### Step 1: Have the Executor Read and Write the Notes File

**NOTE**: `validate-report.py` reads each report's required fields from the tables in `step-executor-protocol.md` at run time, so removing the `Lessons:` row changes what the script requires. `tests/test_validate_report.py` builds reports from those tables.

```text
1. RED: Write the report and protocol tests first:
   - Modify tests/test_validate_report.py:
     - Test that a Finalize-Report with no `Lessons:` line passes `--shape-only`.
     - Test that the required fields the script reads for a Finalize-Report do not include `Lessons`.
   - Modify tests/test_agent_prompts.py:
     - Test that "### Opening Reads" in step-executor-protocol.md names `.ai-sessions/notes.md` and says every mode reads it when it exists.
     - Test that "### Finalize Procedure" says no session summary is written, names `## Owner Items`, says a finding already a bullet there is skipped, and says the notes file is staged when it changed.
     - Test that "### Finalize Procedure" still contains "holds no finding" for an `Info findings:` block with only a pair line.
     - Test that the protocol nowhere contains `implementation-notes.md`.
   - Run both test files and confirm the new tests fail.

2. Document the modes:
   - In bpe/references/step-executor-protocol.md, in "## Mode contracts" and the per-mode additions, say implement and fix append a deviation entry to the notes file for each step that departs from the plan, in the format "## Notes File (notes.md)" of session-management.md gives.

3. GREEN: Rewrite the procedures:
   - "### Opening Reads": add the notes file.
   - "### Implement Procedure" and "### Fix Procedure": replace every write to implementation-notes.md with an append to the notes file.
   - "### Finalize Procedure": remove the session summary step and the lessons step; write each finding of `Info findings:` to `## Owner Items` (skip one already there, keep writing them to the commit body); for a lesson, add an owner item with `owner_reason: decision` whose message names the file to edit and the edit; stage the enumerated files plus the notes file when it changed.
   - The follow-ups case (`Step: sweep` on a clean tree with an `Info findings:` block): it commits only the notes file, adding the new owner items and removing each bullet the dispatch lists as no longer holding.
   - "### Finalize-Report" table and its example: remove the `Lessons:` row.
   - In bpe/agents/step-executor.md, make the same changes to the mode summaries and the Finalize-Report example, and fix the frontmatter description if it names a session summary.

4. RED: Add the size test:
   - Confirm tests/test_agent_prompts.py still asserts bpe/agents/step-executor.md is under 15,000 bytes and passes.

5. GREEN: Update the one docstring line in bpe/scripts/validate-report.py that says the session summary changes the tree at finalize: the commit changes the tree.

6. REFACTOR: Grep bpe/references/step-executor-protocol.md and bpe/agents/step-executor.md for `summary`, `lessons`, and `Follow-Ups`, and fix each sentence that still describes the old finalize.

7. Update "### Report Budget" in the protocol if it counts the removed field.

8. Run `just check`.
```

### Step 2: Drop the Summary Check From the Playbook and goal.md

**NOTE**: `goal.md` is capped at 4,000 characters and rendered from `bpe/templates/goal.md.tmpl`; `tests/test_render_artifact.py` has `TestGoal`.

```text
1. RED: Write the tests first:
   - Modify tests/test_render_artifact.py (TestGoal):
     - Test that a rendered goal.md does not contain `session-`.
     - Test that a rendered goal.md still says each batch is exactly one commit.
   - Modify tests/test_agent_prompts.py:
     - Test that Per Turn step 7 of the playbook has checks a, c, and d and no check that greps a commit for `.ai-sessions/session-`.
     - Test that "### The Needs-You List" names `.ai-sessions/notes.md` and `## Owner Items` for step mode and no session summary (rewrite the existing test that asserts "`## Follow-Ups`" in that section).
     - Test that Per Turn step 3 says the closing message names `/bpe:plan --archive` after the `Needs you` list.
   - Run both files and confirm the new tests fail.

2. Document the rule in bpe/references/validator-protocol.md "### Hard Rules" only if it restates the summary clause; otherwise skip this sub-step.

3. GREEN: Edit the contracts:
   - bpe/templates/goal.md.tmpl: remove the sentence "Every commit includes a new .ai-sessions/session-*.md." and the file-list check from the verify sentence.
   - bpe/references/validator-protocol.md, Per Turn step 7: remove check b and re-letter nothing (keep a, c, d as they are named today, and say check b is gone only by its absence); fix "checks 7a to 7c" in "## Final Sweep" to name the checks that remain.
   - Per Turn steps 3 and 8 and "### The Needs-You List": step mode builds the list from the owner items the step's finalize added to the notes file; the closing message names `/bpe:plan --archive` as the next step after the list and asks nothing.
   - "### Finalize-Red and Info Findings" and Per Turn step 6: info findings land in the commit body and the notes file's `## Owner Items`.
   - "## Stops": fix the row for a finalize Failure that names a missing summary.
   - "### RESUME": remove any line about a summary.

4. RED: Add the skill test:
   - In tests/test_agent_prompts.py, test that bpe/skills/goal/SKILL.md nowhere says a commit includes a session summary.

5. GREEN: Edit bpe/skills/goal/SKILL.md: fix the frontmatter description, the condition text, and the "No condition names `.ai-sessions/lessons.md`" sentence, which is removed because nothing appends to that file.

6. REFACTOR: Grep bpe/references/validator-protocol.md for `summar` and fix each remaining sentence except those in "## Final Sweep" and "### Procedure", which Step 3 of this section rewrites.

7. Add `Every commit includes a new .ai-sessions/session-` to tests/retired-phrases.txt.

8. Run `just check`, and render a goal with `echo '{"condition":"c","mode":"full","test_cmd":"just check","branch":"b"}' | python3 bpe/scripts/render-artifact.py goal | wc -c` to confirm it is under 4,000.
```

### Step 3: Point the Validators at the Notes File (task)

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/agents/validator.md, bpe/agents/final-validator.md, tests/test_agent_prompts.py
   - Desired end state: the validator treats `## Deviations` entries in the notes file as accepted deviations, and the final sweep's Follow-Ups task and the orchestrator's dedup read `## Owner Items` in the notes file and no session summary.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: none

3. Do the work:
   - validator-protocol.md "### Procedure" step 3: read `.ai-sessions/notes.md` if it exists; an entry under `## Deviations` is a documented deviation from plan.md and is accepted context, not a finding.
   - validator-protocol.md "## Final Sweep": task 2 reads the bullets under `## Owner Items` (no `git diff --name-only --diff-filter=A` over summaries); the drop, hold, and `warn` rules stay word for word; the verdict handling drops an `info` finding that is already a bullet there; the follow-ups commit changes only the notes file, adds the new owner items, removes each bullet the sweep found no longer holds, and is made only when one of the two applies; the orchestrator passes the dropped bullets to that finalize dispatch as a list.
   - bpe/agents/final-validator.md difference 5 and bpe/agents/validator.md: the same reads, in each file's own words.
   - tests/test_agent_prompts.py: update each test these edits break, and add one test that "## Final Sweep" contains `## Owner Items` and does not contain `session-*.md`.

4. Verify:
   - `! grep -rn "session-\*\.md\|implementation-notes" bpe/references/validator-protocol.md bpe/agents/` exits 0, and `just check` exits 0.

5. Document:
   - none
```

## Section 3: The Skills

**Tools:**
- Skills: plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

### Step 1: Make the Session Summary an On-Request Retro (task)

**Batch:** skills-a

```text
1. Scope:
   - Artifact(s): bpe/skills/session-summary/SKILL.md, bpe/skills/wtf-wid/SKILL.md, bpe/skills/handoff/SKILL.md, tests/test_agent_prompts.py
   - Desired end state: `/bpe:session-summary` writes a retro to `.ai-sessions/retro/` when asked and does nothing else; `/bpe:wtf-wid` and `/bpe:handoff` read no session summary.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - session-summary/SKILL.md: rewrite the description and the steps. It reads "## Retro Files" in the reference, makes `.ai-sessions/retro/`, adds `.ai-sessions/retro/` to .gitignore when the line is missing and says so, and writes the retro. Remove the Follow-Ups, Deviations, and Suggested Skills instructions, the lessons step, the handoff cleanup step, and the archive prompt. Keep the rule that a defect the session introduced is named under Key Actions as unfinished work. Add: when the session taught something that would change later work, propose the edit per "### Keeping a Lesson" and make it only on a yes.
   - wtf-wid/SKILL.md: with no live context it falls back to the newest handoff, then todo.md and the notes file, then the branch and last commit; remove the `prev:` summary source.
   - handoff/SKILL.md: remove each instruction that reads or points at a session summary; keep its own "Suggested Skills for the Next Session" section and its lessons.md pointer, reworded for a frozen file.
   - tests/test_agent_prompts.py: add tests that session-summary/SKILL.md names `.ai-sessions/retro/`, contains no "archive" prompt, and contains no `lessons.md`; and that wtf-wid/SKILL.md contains no `session-*.md`.

4. Verify:
   - `just check` exits 0 and `claude plugin validate ./bpe` passes.

5. Document:
   - none
```

### Step 2: Change What Execute-Plan Reads and Records (task)

**Batch:** skills-a

**NOTE**: The step-executor's implement mode runs this same procedure inline, so the wording here must agree with Step 1 of Section 2.

```text
1. Scope:
   - Artifact(s): bpe/skills/execute-plan/SKILL.md, bpe/skills/lessons/SKILL.md, bpe/skills/init/SKILL.md, tests/test_agent_prompts.py
   - Desired end state: execute-plan reads plan.md, todo.md, and the notes file at startup and no summary; it records a deviation in the notes file and proposes a lesson as an edit; the lessons skill treats lessons.md as frozen.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - execute-plan/SKILL.md startup: read plan.md and todo.md in full, read `.ai-sessions/notes.md` when it exists, and run `git log -5 --format='%h %s'` for orientation only. Invoke the skills that match the stack plus the `Skills` of the step's `**Tools:**` block. Remove the newest-summary read and the Suggested Skills rule.
   - execute-plan/SKILL.md, before the item is checked off: when the step departed from the plan, append a deviation entry to the notes file in the reference's format; when the step taught something that would change later work, propose the edit per "### Keeping a Lesson" and make it only on a yes.
   - lessons/SKILL.md: change the description to say the file is frozen; the missing-file message says lessons are no longer collected in one file; remove the pointer at `/bpe:session-summary`; leave the read, search, prune, and promote behavior as it is.
   - init/SKILL.md: fix the sentence that says the loop's session summaries write to `.ai-sessions/`; the directory holds the notes file, decisions, and research.
   - tests/test_agent_prompts.py: add tests that execute-plan/SKILL.md names `.ai-sessions/notes.md` and does not contain "most recent session summary", and that lessons/SKILL.md does not contain `/bpe:session-summary`.

4. Verify:
   - `just check` exits 0.

5. Document:
   - none
```

### Step 3: Remove the accomplishment Kind From the Renderer

**Batch:** skills-a

```text
1. RED: Write the renderer tests first:
   - Modify tests/test_render_artifact.py:
     - Replace class TestAccomplishment with one test that `render-artifact.py accomplishment` exits 2 (an argparse usage error) and writes nothing to stdout.
     - Test that the script's `--help` lists the kinds `todo`, `goal`, and `issue` and not `accomplishment`.
     - Test that bpe/templates/ holds no file whose name starts with `accomplishment`.
   - Run `uv run pytest tests/test_render_artifact.py -q` and confirm the three tests fail.

2. Document the kinds:
   - In the bpe/scripts/render-artifact.py module docstring, remove the `accomplishment` usage line and its Kinds paragraph, and fix the ABOUTME line and the exit code text that names it.

3. GREEN: Remove the code:
   - Delete `render_accomplishment`, `ACCOMPLISHMENT_REQUIRED`, `ACCOMPLISHMENT_LISTS`, the `bullets` helper if nothing else calls it, and the subcommand wiring in bpe/scripts/render-artifact.py.
   - Delete bpe/templates/accomplishment.md.tmpl with `git rm`.

4. RED: Add the plan-skill test:
   - In tests/test_agent_prompts.py, test that bpe/skills/plan/SKILL.md nowhere contains `render-artifact.py accomplishment` and that its Archive routine names `.ai-sessions/notes.md`.

5. GREEN: Rewrite the Archive routine in bpe/skills/plan/SKILL.md to follow "## Plan Archives" in the reference: ask for the slug; for a converged plan append `- <slug>: <one-line summary>` to `**Shipped:**` and run the fold-in, which reads the notes file and lists every entry with where it went beside the diff; for a plan that did not converge, take its notes entries through the same diff with no Shipped line and no prefix removal; delete plan.md, todo.md, and `.ai-sessions/notes.md` only after the user confirms; on a decline leave all three. Keep the decision-tag rules of the fold-in word for word. Fix the flag-handling text and the frontmatter description where they say a plan is preserved in `.ai-sessions`.

6. REFACTOR: Run `uv run mypy --strict bpe/scripts/render-artifact.py` through `just check` and remove any import the deletion left unused.

7. Add `render-artifact.py accomplishment` to tests/retired-phrases.txt and fix every hit under bpe/ that this step's files own.

8. Run `just check`.
```

### Step 4: Add the Records Cleanup to Resync (task)

**Batch:** skills-b

```text
1. Scope:
   - Artifact(s): bpe/skills/retrofit/SKILL.md, tests/test_agent_prompts.py
   - Desired end state: `/bpe:retrofit --resync` reports the old records a repo still carries and removes the tracked session summaries and the archived plan.md and todo.md copies on one yes.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: none

3. Do the work:
   - Add a section "## Old Records (resync only)" to retrofit/SKILL.md, run after the spec diff is settled whether the user confirmed or declined it.
   - Counting commands: `git ls-files '.ai-sessions/session-*.md'` for tracked summaries; `git ls-files '.ai-sessions/*/plan.md' '.ai-sessions/*/todo.md'` for archive copies; the byte total of each group; whether `.ai-sessions/lessons.md` and `.ai-sessions/implementation-notes.md` exist.
   - With nothing in the first two groups, print nothing about records and skip the question.
   - Otherwise print one report (each group's count and size, and one line each for lessons.md and a leftover implementation-notes.md saying it is left alone) and ask one question. On a yes, run `git rm` on the two groups and nothing else.
   - State what is never touched: lessons.md, every accomplishment.md and spec-package.md, research/, decisions.md, handoffs, and the root plan.md and todo.md. State that resync commits nothing.
   - Leave the instruction that builds `**Shipped:**` from existing archive directories as it is.
   - tests/test_agent_prompts.py: add tests that the section exists, names both `git ls-files` patterns, says "commits nothing", and lists lessons.md and accomplishment.md among what is left alone.

4. Verify:
   - `just check` exits 0.

5. Document:
   - none
```

### Step 5: Teach the Loop Harness the New Finalize (task)

**Batch:** skills-b

**NOTE**: The harness copies `bpe/` into a scratch repo, so after this release its executors follow the new protocol: no summary, and owner items in the notes file.

```text
1. Scope:
   - Artifact(s): tests/eval/run_loop_eval.py, tests/eval/canned_findings.py, tests/eval/loop/note-template.md, tests/test_loop_eval.py
   - Desired end state: the harness's scratch repo and its reached-checks work with a finalize that writes no summary, and `--dry-run` and the fake-claude tests pass.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: none

3. Do the work:
   - run_loop_eval.py: replace `.ai-sessions/implementation-notes.md` in the scratch GITIGNORE with `.ai-sessions/retro/`, and fix the test in tests/test_loop_eval.py that lists the ignored names.
   - Read every reached-check in run_loop_eval.py for one that depends on a session summary in a commit or on a `## Follow-Ups` section; change each to read `.ai-sessions/notes.md` in the scratch repo's commit instead. If none depends on one, change nothing and say so in the report.
   - For `owner-item` and `sweep-fix`, keep the conditions as the spec states them; where `sweep-fix` expects the commit subject "Record final sweep follow-ups", it stays.
   - note-template.md: fix any sentence that names a session summary.
   - Write each behavior change test-first in tests/test_loop_eval.py, using the fake claude, never a real one.

4. Verify:
   - `just loop-eval --dry-run` exits 0 and `just check` exits 0.

5. Document:
   - none
```

## Section 4: Docs and Release

**Tools:**
- Skills: plugin-dev:plugin-structure
- MCPs: none
- Linters: none

**Batch:** release

### Step 1: Update the Docs and Bump the Version (task)

```text
1. Scope:
   - Artifact(s): README.md, bpe/README.md, CLAUDE.md, bpe/references/model-tiers.md, bpe/.claude-plugin/plugin.json, tests/retired-phrases.txt
   - Desired end state: every doc describes 0.7.11: no summary per commit, the notes file, the on-request retro, no archive directory, a frozen lessons.md, and the resync cleanup.

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: claude plugin validate

3. Do the work:
   - bpe/README.md: rewrite each passage on session summaries, lessons, the archive, and the finalize step; fix the scripts list so render-artifact.py renders todo.md, goal.md, and issue bodies; fix the Mermaid loop diagram only if a node names a summary.
   - README.md: the same, for its shorter passages.
   - CLAUDE.md: the scripts and templates lines, "The Artifacts the Skills Pass Between Each Other", "The Goal Loop" (the finalize commit, the sweep's reads, the follow-ups commit), and the Repo Conventions line on gitignored working files (`.ai-sessions/retro/` in, `.ai-sessions/implementation-notes.md` out). One sentence per line.
   - model-tiers.md: no change unless a line describes what session-summary does.
   - plugin.json: version 0.7.11.
   - tests/retired-phrases.txt: add every phrase an earlier step named in its report and could not add, then fix every remaining hit under bpe/, README.md, and CLAUDE.md.

4. Verify:
   - `just check` exits 0, `claude plugin validate ./bpe` passes, and `grep -rn -i 'session summar' bpe README.md CLAUDE.md` shows only sentences about the on-request retro.

5. Document:
   - none
```

### Step 2: Sweep the Shipped Files for Stale Claims (task)

```text
1. Scope:
   - Artifact(s): every file under bpe/, README.md, CLAUDE.md
   - Desired end state: no frontmatter description, intro sentence, or cross-reference still describes a per-commit summary, a lesson appended to lessons.md, an archive directory, or implementation-notes.md as a file the plugin writes.

2. Tooling:
   - Skills: plugin-dev:plugin-structure
   - MCPs: none
   - External: none

3. Do the work:
   - Run `grep -rn -i 'session-\*\|session summar\|lessons\.md\|implementation-notes\|accomplishment\|Follow-Ups\|archive' bpe README.md CLAUDE.md` and read every hit.
   - Fix each hit that states the old behavior. Leave each hit that is correct under 0.7.11: the retro, the frozen lessons.md, existing archives that keep accomplishment.md, the resync report's mention of a leftover implementation-notes.md, and the sweep's "Record final sweep follow-ups" subject.
   - Check that every `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` pointer names a heading that exists after Section 1.

4. Verify:
   - `just check` exits 0 and `claude plugin validate ./bpe` passes.

5. Document:
   - none
```

## After the Loop

These are done by hand, in this order, on the release branch.

1. Run the live loop eval: `just loop-eval --model opus`, and record the result in `.ai-sessions/research/loop-eval-0.7.11.md` from `tests/eval/loop/note-template.md`.
   All eleven scenarios must reach their paths.
2. Archive the plan with the repo copy of the plugin, so the new routine runs: start `claude --plugin-dir ./bpe`, disable the installed copy for that session, and run `/bpe:plan --archive`.
   This run has no notes file, because the 0.7.10 executor wrote deviations and owner items to its summaries, so read them from the summaries the branch added and place each one in the spec through the fold-in's diff.
3. Remove the old records in one commit: `git rm` every tracked `.ai-sessions/session-*.md` (the 234 on main and the ones this run wrote) and every `.ai-sessions/*/plan.md` and `.ai-sessions/*/todo.md`.
   Leave `lessons.md`, every `accomplishment.md` and `spec-package.md`, `research/`, and `decisions.md`.
   Remove the `.ai-sessions/implementation-notes.md` line from `.gitignore`.
4. Name the last commit that held the session files in the pull request.
5. After the merge, update the installed plugin, merge the homedir pull request that removes the hook and the commit step, and run `/bpe:retrofit --resync` in the other repos as each is next worked in.

## Implementation Guidelines

- A reference changes before the skill or agent that follows it, and a step never restates a rule that lives in a reference: it points at the heading.
- Agent files have no character budget, but `tests/test_agent_prompts.py` trips at 15,000 bytes; never shorten wording to fit, and say so in the report if a file crosses it.
- A step that retires wording adds the phrase to `tests/retired-phrases.txt` and fixes every hit in the same step, or names the phrase in its report for the release step when hits remain in files a later step owns.
- Python changes are test-first, and the tests need only the standard library plus the dev tools in pyproject.toml.
- Committed prose has no em-dash or en-dash characters, straight quotes, one sentence per line, and Title Case headings.
- No step creates `.ai-sessions/notes.md` or deletes a file under `.ai-sessions/` in this repo.

## Success Metrics

- `just check` exits 0 and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- A rendered goal.md has no clause about a session file and is under 4,000 characters.
- `grep -rn 'implementation-notes' bpe` shows only the resync report's mention of a leftover file.
- `render-artifact.py accomplishment` exits 2.
- The live loop eval reaches all eleven scenarios, with no session summary in any scratch commit.
- After the hand cleanup, `git ls-files '.ai-sessions/session-*.md'` prints nothing.
