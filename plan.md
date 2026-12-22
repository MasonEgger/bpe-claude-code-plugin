# Plan: bpe 0.7.14 Retire Lessons

Builds the `**Upcoming:**` item `retire lessons` from spec.md (implements #89).
The scope is that item's `Planned (retire lessons):` sentences in four Goals entries: Lessons, Spec Authoring, Session Records, and Setup and Model Tiers.
Everything else in Goals is built and out of scope.
The spec's Invariants, Non-goals, and `**Deferred:**` list are this plan's fences: no step adds a stub `/bpe:lessons`, removes a lesson file by any path other than `/bpe:retrofit --resync` on a yes, deletes an untracked lesson file, adds a command that lists pending lesson edits, or edits spec.md.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed bpe 0.7.13 plugin, never `--plugin-dir ./bpe`.
Section 1 edits skills and a reference under `bpe/`; with the installed copy loaded, those edits change the repo and not the loop that is running.
Start on a release branch (for example `release-0.7.14`), commit the spec.md and `.ai-sessions/decisions.md` changes the brainstorm left in the working tree with plan.md and todo.md, then run `/bpe:goal` (full) and `/goal @goal.md`.

The loop gate is `just check`, with `uv run pytest` as the quick command.
The spec's `**Full command paths:**` line no longer holds `tests/**`, so a batch that changes only Markdown and files under `tests/` outside `tests/eval/` runs the quick command, and the final sweep opens with the full one.

The loop cannot edit spec.md, so issue #89's criterion that `grep -rn "bpe:lessons"` prints nothing for spec.md is met at `/bpe:plan --archive`, when the fold-in removes the `### Lessons` entry and its status row.

## Current Status

- [ ] Section 1: Retire the Command and the File Format
- [ ] Section 2: Release

Ordering: Section 1 removes the skill, then the reference's file format, then widens the resync cleanup, so each step leaves `just check` green.
Section 2 deletes this repo's own file and bumps the version once nothing reads the file.

## Section 1: Retire the Command and the File Format

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:plugin-structure, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** retire

### Step 1: Remove the Lessons Skill and Its Listings (task)

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/skills/lessons/` holds one file, `SKILL.md`.
`tests/test_skill_models.py` lists `"lessons"` in `SONNET_SKILLS`, and its test `test_the_two_lists_cover_every_skill_directory` compares the two lists with the directories under `bpe/skills/`, so the list and the directory change together.
`tests/test_agent_prompts.py` has the test `test_lessons_skill_does_not_point_at_session_summary`, which reads `bpe/skills/lessons/SKILL.md` and fails once the file is gone.
The command is named in `bpe/README.md` in two places (the Commands table row that starts with `/bpe:lessons`, and the three-line `**lessons.md**` bullet under "## Session Management"), in `README.md` (the row in its table), and in `bpe/references/model-tiers.md` (the `sonnet` bullet under "## Shipped Tiers").
`bpe/README.md` says "The other ten skills pin `sonnet`" under "## Model Tiers".
The tests in `tests/test_validate_report.py` that mention "Lessons" pin an executor report field, not the file or the command, and stay as they are.

```text
1. Scope:
   - Artifact(s): bpe/skills/lessons/ (deleted), tests/test_skill_models.py, tests/test_agent_prompts.py, tests/test_claim_checks.py, bpe/references/model-tiers.md, bpe/README.md, README.md
   - Desired end state: the `/bpe:lessons` command does not exist, no file under bpe/ or the two READMEs lists it, and the tier lists name nine sonnet skills.

2. Tooling:
   - Skills: plugin-dev:plugin-structure, python:python
   - MCPs: none
   - External: uv run pytest, claude plugin validate, grep

3. Do the work:
   - Write the tests first. In tests/test_skill_models.py, remove "lessons" from SONNET_SKILLS. In tests/test_agent_prompts.py, delete the test test_lessons_skill_does_not_point_at_session_summary. In tests/test_claim_checks.py, add one test: the directory bpe/skills/lessons does not exist, and the text "/bpe:lessons" appears in no Markdown file under bpe/ and not in README.md. The test leaves CLAUDE.md out, because CLAUDE.md still names the command until Step 2.
   - Run `uv run pytest tests/test_skill_models.py tests/test_claim_checks.py` and see the directory test and the new test fail.
   - Delete the directory bpe/skills/lessons/ with `git rm -r`.
   - In bpe/references/model-tiers.md, remove `lessons` from the `sonnet` bullet under "## Shipped Tiers".
   - In bpe/README.md, delete the Commands table row for `/bpe:lessons`, and under "## Model Tiers" change "The other ten skills pin `sonnet`" to "The other nine skills pin `sonnet`".
   - In bpe/README.md under "## Session Management", replace the three-line `**lessons.md**` bullet with one bullet that names no file and no command: a lesson is kept by editing the file that acts on it (the project CLAUDE.md, a rules file, a skill or reference), on your yes, and a goal run records it as an owner item instead.
   - In README.md, delete the table row for `/bpe:lessons`.
   - Do not add "/bpe:lessons" to tests/retired-phrases.txt in this step: CLAUDE.md still holds it, and the retired-phrases test scans CLAUDE.md. Step 2 adds it.

4. Verify:
   - `uv run pytest tests/test_skill_models.py tests/test_agent_prompts.py tests/test_claim_checks.py` exits 0, `claude plugin validate ./bpe` passes with only the missing-icon warning, and `grep -rn "bpe:lessons" bpe README.md` prints nothing.

5. Document:
   - none beyond the files above.
```

### Step 2: Drop the Lessons File Format From the Reference (task)

**NOTE**: Facts read from the tree on 2026-12-22.
`bpe/references/session-management.md` has a level-2 section "## Lessons Learned (lessons.md)" that holds three level-3 headings: "### Hybrid Format", "### Lessons.md Template", and "### Keeping a Lesson".
The section after it is "## Integration with BPE Workflow", which holds "### `/bpe:execute-plan` Startup" and "### Relationship to `/bpe:handoff`".
Five places point at the rule by the exact heading text "Keeping a Lesson": `bpe/references/step-executor-protocol.md` ("### Finalize Procedure"), `bpe/references/validator-protocol.md` ("## Final Sweep"), `bpe/skills/session-summary/SKILL.md` (Step 3), `bpe/skills/execute-plan/SKILL.md`, and `bpe/references/session-management.md` itself (the notes file section).
Keeping the heading text and its level means none of those five pointers changes; the heading moves under "## Integration with BPE Workflow", which names no file.
`tests/test_agent_prompts.py` pins the heading in `test_the_reference_freezes_lessons_and_reads_no_summary_at_startup` with the assertion `"\n### Keeping a Lesson\n" in SESSION_MANAGEMENT_TEXT`.
The reference names the file in two more places: the "## Purpose" sentence "`lessons.md` is frozen: it is read and pruned, and nothing appends to it." and the `.ai-sessions/lessons.md` bullet under "## Directory Structure".
`bpe/skills/handoff/SKILL.md` has one bullet under "### Pointers, Not Content" that starts "Reference `.ai-sessions/lessons.md`".
`CLAUDE.md` has the sentence that starts "`.ai-sessions/lessons.md` is frozen:", which also names `/bpe:lessons`; Step 1 already replaced the `**lessons.md**` bullet in `bpe/README.md`.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, bpe/skills/handoff/SKILL.md, CLAUDE.md, tests/test_agent_prompts.py, tests/test_claim_checks.py, tests/retired-phrases.txt
   - Desired end state: the reference describes no lessons file, the rule for keeping a lesson sits under "## Integration with BPE Workflow" with its heading text unchanged, and no skill or doc points at `lessons.md` as a file to read.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first. In tests/test_agent_prompts.py, rename test_the_reference_freezes_lessons_and_reads_no_summary_at_startup to test_the_reference_keeps_a_lesson_as_an_edit_and_reads_no_summary_at_startup, keep its assertions, and add three: "## Lessons Learned" is not in SESSION_MANAGEMENT_TEXT, "Lessons.md Template" is not in it, and the "### Keeping a Lesson" heading comes after "## Integration with BPE Workflow" in the text. In tests/test_claim_checks.py, add a test that the text "lessons.md" appears in bpe/skills/handoff/SKILL.md zero times and in bpe/references/session-management.md zero times.
   - Run `uv run pytest tests/test_agent_prompts.py tests/test_claim_checks.py` and see the new assertions fail.
   - In bpe/references/session-management.md: delete the heading "## Lessons Learned (lessons.md)" and everything under "### Hybrid Format" and "### Lessons.md Template", up to the line before "### Keeping a Lesson". Move the "### Keeping a Lesson" subsection so it is the last subsection of "## Integration with BPE Workflow". Replace its first sentence, "Nothing appends to `lessons.md`.", with "BPE keeps no lesson file." and leave its other three sentences as they are. Delete the "## Purpose" sentence that starts "`lessons.md` is frozen:", and delete the `.ai-sessions/lessons.md` bullet under "## Directory Structure".
   - In bpe/skills/handoff/SKILL.md, delete the bullet under "### Pointers, Not Content" that starts "Reference `.ai-sessions/lessons.md`".
   - In CLAUDE.md, delete the sentence that starts "`.ai-sessions/lessons.md` is frozen:" and keep the sentence after it, which states how a lesson is kept.
   - Add these lines to tests/retired-phrases.txt: "/bpe:lessons", "Lessons Learned (lessons.md)", and "Lessons.md Template".
   - Change none of the five pointers to "Keeping a Lesson".

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py tests/test_claim_checks.py tests/test_retired_phrases.py` exits 0, `grep -rn "Keeping a Lesson" bpe` prints six lines (the heading and five pointers), and `grep -rn "bpe:lessons" bpe README.md CLAUDE.md` prints nothing.

5. Document:
   - none beyond the files above.
```

### Step 3: Resync Removes the Tracked Lesson Files (task)

**NOTE**: Facts read from the tree on 2026-12-22.
The cleanup is the section "## Old Records (resync only)" of `bpe/skills/retrofit/SKILL.md`, four numbered steps.
Step 1 counts two groups with two `git ls-files` commands and checks whether `.ai-sessions/lessons.md` and `.ai-sessions/implementation-notes.md` exist; step 2 prints nothing when the two groups are empty; step 3 reports and asks one question, and on a yes runs `git rm` on the two groups; step 4 lists what is never touched, which starts with `lessons.md`.
`tests/test_agent_prompts.py` has `test_old_records_pathspecs_match_only_top_level_summaries_and_archive_copies`, which collects every `git ls-files` command in the section with a regular expression, asserts there are exactly 2, and runs each in a scratch repo.
The retrofit skill names the two removed groups in two more places: its frontmatter `description` ("removing the old session summaries and archived plan and todo copies") and the intro sentence that starts "With `--resync`, retrofit instead reconciles".
Three docs state the same list: `bpe/README.md` (the `/bpe:retrofit` row of the Commands table, which also says `lessons.md` is left alone), `README.md` (the `/bpe:retrofit` row), and `CLAUDE.md` (the sentence that starts "`/bpe:retrofit --resync` offers to remove").
Decided here because the spec does not say what resync prints when the only lesson file is untracked: it prints one line naming the file and saying it is left alone because git does not track it, and asks nothing.

```text
1. Scope:
   - Artifact(s): bpe/skills/retrofit/SKILL.md, tests/test_agent_prompts.py, bpe/README.md, README.md, CLAUDE.md
   - Desired end state: `/bpe:retrofit --resync` counts tracked `.ai-sessions/lessons.md` and `.ai-sessions/lessons-pruned.md` as a third group, removes it on the same yes as the other two, and leaves an untracked one alone.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: uv run pytest, git

3. Do the work:
   - Write the tests first, in tests/test_agent_prompts.py:
     - In test_old_records_pathspecs_match_only_top_level_summaries_and_archive_copies, change the expected command count from 2 to 3, add these files to the scratch repo before `git add -A`: .ai-sessions/lessons.md, .ai-sessions/lessons-pruned.md, .ai-sessions/slug/lessons.md, and .ai-sessions/research/lessons.md, and assert the third command lists exactly .ai-sessions/lessons.md and .ai-sessions/lessons-pruned.md. Rename the test so its name covers the lesson files too.
     - Add a test that builds a scratch repo where .ai-sessions/lessons.md exists on disk and is not added to git, runs the third command, and asserts it lists nothing.
     - Add a test that the Old Records section says an untracked lesson file is left alone, names `git rm` for all three groups, and no longer lists `lessons.md` in its never-touched step. Use descriptive names for every variable, loop variables included.
   - Run `uv run pytest tests/test_agent_prompts.py` and see the new and changed tests fail.
   - In bpe/skills/retrofit/SKILL.md, section "## Old Records (resync only)":
     - Intro: it removes three groups on one yes.
     - Step 1: add a third counted group, tracked lesson files: `git ls-files ':(glob).ai-sessions/lessons.md' ':(glob).ai-sessions/lessons-pruned.md'`, with its byte total. Replace the bullet about whether `lessons.md` and `implementation-notes.md` exist with two: whether `.ai-sessions/implementation-notes.md` exists, and whether `.ai-sessions/lessons.md` or `.ai-sessions/lessons-pruned.md` exists on disk without being in the third group (an untracked lesson file).
     - Step 2: with nothing in the three groups, skip the question; print nothing about records unless an untracked lesson file exists, in which case print one line that names it and says it is left alone because git does not track it.
     - Step 3: the report gives each of the three groups' file count and size, then one line for a leftover `implementation-notes.md` and one for an untracked lesson file, saying each is left alone. The one question asks whether to remove the three groups. On a yes, run `git rm` on the three groups and nothing else.
     - Step 4: remove `lessons.md` from the never-touched list and add "an untracked `lessons.md` or `lessons-pruned.md`" to it.
   - In the same file, name the lesson files beside the session summaries and the plan and todo copies in the frontmatter `description` and in the intro sentence that starts "With `--resync`, retrofit instead reconciles".
   - In bpe/README.md, the `/bpe:retrofit` row: add the tracked `lessons.md` and `lessons-pruned.md` to what one yes removes, and take `lessons.md` out of the list it leaves alone.
   - In README.md, the `/bpe:retrofit` row: add the tracked lesson files to what one yes removes.
   - In CLAUDE.md, the sentence that starts "`/bpe:retrofit --resync` offers to remove": add the tracked lesson files to what it removes, take `lessons.md` out of what it leaves alone, and say an untracked one is left alone.

4. Verify:
   - `uv run pytest tests/test_agent_prompts.py tests/test_spec_writes.py tests/test_retired_phrases.py` exits 0.

5. Document:
   - none beyond the files above.
```

## Section 2: Release

**Tools:** none

**Batch:** release

### Step 1: Delete This Repo's Lessons File and Bump to 0.7.14 (task)

**NOTE**: Facts read from the tree on 2026-12-22.
`.ai-sessions/lessons.md` is tracked and is 59,748 bytes; this repo has no `.ai-sessions/lessons-pruned.md`.
No file under `bpe/`, `tests/`, `.github/`, or the `justfile` reads `.ai-sessions/lessons.md`.
`bpe/.claude-plugin/plugin.json` holds `"version": "0.7.13"`.
The spec lists this deletion as part of the change, so it is not a skill removing the file.

```text
1. Scope:
   - Artifact(s): .ai-sessions/lessons.md (deleted), bpe/.claude-plugin/plugin.json
   - Desired end state: this repo carries no lessons file and the plugin version is 0.7.14.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: git, just check, claude plugin validate

3. Do the work:
   - Run `git rm .ai-sessions/lessons.md`.
   - In bpe/.claude-plugin/plugin.json, change the version to 0.7.14.

4. Verify:
   - `just check` exits 0, `claude plugin validate ./bpe` passes with only the missing-icon warning, `test ! -e .ai-sessions/lessons.md` exits 0, and `grep -rn "bpe:lessons" bpe README.md CLAUDE.md` prints nothing.

5. Document:
   - none.
```

## After the Loop

These are manual and are not loop work.

1. Run `/bpe:plan --archive` to fold the item into the spec; the fold-in removes the `### Lessons` entry and its Feature Status row.
2. Open the pull request "Release 0.7.14: retire lessons", closing #89.

## Implementation Guidelines

- Every file under `bpe/` and every committed Markdown file: one sentence per line, no em-dash or en-dash, straight quotes, Title Case headings.
- Python follows the `python:python` skill: strict types, docstrings where the file uses them, tests written first, and no single-letter variable names anywhere, comprehension and loop variables included.
- The rule for keeping a lesson stays stated once, in `bpe/references/session-management.md`, and nothing restates it beyond a pointer.
- No step edits spec.md, and no step adds a dependency.
- A step that finds one of its NOTE facts false checks the code, builds against what the code does, and records a deviation in `.ai-sessions/notes.md`.

## Success Metrics

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `bpe/skills/lessons/` does not exist, and `grep -rn "bpe:lessons" bpe README.md CLAUDE.md` prints nothing.
- `.ai-sessions/lessons.md` is gone from this repo.
- `/bpe:retrofit --resync` lists tracked `lessons.md` and `lessons-pruned.md` in its records report and removes them on the same yes as the session summaries.
- "### Keeping a Lesson" is still in `bpe/references/session-management.md`, and `/bpe:execute-plan` and `/bpe:session-summary` still point at it.
