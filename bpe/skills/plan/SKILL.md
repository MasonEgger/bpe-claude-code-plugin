---
name: plan
description: Transform spec.md into an implementation roadmap (plan.md + todo.md) of TDD Feature steps and non-TDD Task steps; a reader agent quotes the existing code each section touches, and a cold agent checks each claim a step makes about existing code before plan.md is written
disable-model-invocation: true
argument-hint: "[--archive [--regen] | --regen] [--no-discover]"
---

# Plan Command

## Flag handling

Run this check before anything else in this skill, including Tool discovery.

1. Check for `plan.md` at the repo root.
2. `plan.md` absent: proceed with the rest of this skill and generate a fresh plan. `--archive` and `--regen` are no-ops in this case.
3. `plan.md` present and neither `--archive` nor `--regen` in $ARGUMENTS: refuse and stop. Report in this shape:

   > plan.md exists (last modified <date>, N/M items checked). Use `--archive` to retire it into the spec and stop, `--archive --regen` to retire it and then regenerate, or `--regen` to discard and regenerate.

   Fill `<date>` from the file's modification time (`date -r plan.md +%Y-%m-%d`). Fill `N/M` from todo.md's top-level checkbox counts: N is the checked count, M the total. If todo.md is missing, write "no todo.md" in place of "N/M items checked".
4. `plan.md` present and `--archive` in $ARGUMENTS WITHOUT `--regen`: run the Archive routine below, then STOP; do not generate a fresh plan. The routine says what to tell the user, including when it ends early. `/bpe:plan` generates a fresh plan on a later run when the user is ready.
5. `plan.md` present and BOTH `--archive` and `--regen` in $ARGUMENTS: run the Archive routine below, then proceed to generate a fresh plan, unless the routine ended early (see "Ending early" in the routine), in which case stop.
6. `plan.md` present and `--regen` in $ARGUMENTS without `--archive`: when `.ai-sessions/notes.md` exists, list every entry in it and ask one question, whether to discard the plan and these notes, because a discarded plan's deviations and owner items must not be read as the next plan's. On a yes, delete all three (`rm -f plan.md todo.md .ai-sessions/notes.md`) and proceed to generate a fresh plan. On a no, stop and delete nothing, and name `--archive` as the way to place the entries in the spec first. With no notes file, delete `plan.md` and `todo.md` (`rm -f plan.md todo.md`) and proceed to generate a fresh plan.

### Archive routine

Referenced by the `--archive` flag above.
The routine is canonically defined in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` under "## Plan Archives", and the notes file it reads under "## Notes File (notes.md)"; read both sections before step 1.
An archive is no directory and no `accomplishment.md`: nothing moves into `.ai-sessions/`.
Before step 1 and before any question, run `git status --porcelain -- plan.md todo.md .ai-sessions/notes.md`; when it prints anything, one of the three has uncommitted changes that the deletion would lose, so refuse: name the files, tell the user to commit or discard them, and stop with nothing written.

1. Propose a slug based on plan.md's stated goals and the checked items in todo.md: 2-3 word kebab-case (e.g. `add-user-auth`), or `init` or `v1` when the plan has no sharper focus, such as a project's first archive. Ask the user to confirm or edit the slug. Do not touch any files until the user answers. A user who declines to give a slug ends the routine early.
2. Read `.ai-sessions/notes.md` when it exists. Its `## Deviations` and `## Owner Items` entries are the input to the fold-in below.
3. Build the new spec.md in a scratch directory, named `spec.md`. Make these edits to it, in order:
   1. Shipped line. Run this only when the plan converged (every top-level todo.md item is checked); otherwise add no line and tell the user "Not added to Shipped: <N> of <M> items checked." Under `**Shipped:**` in `## Roadmap / phase log`, append `- <slug>: <one-line summary>` as the last line, taking the summary from the plan title and what the checked items built. If the list still reads `- none yet`, replace that line instead of appending. If spec.md has no `## Roadmap / phase log` section (a spec written before the section existed), skip this edit and tell the user; do not add the section here.
   2. The fold-in. Run this edit only when spec.md's `## Goals` has a `### Feature Status` table; a spec without the table skips it and leaves Goals untouched (see step 5). Name the plan's `**Upcoming:**` item (from the plan header). For a converged plan, in order: remove the `Planned (ITEM):` prefix from that item's sentences so they read as current behavior; correct each entry to what was built, using the plan, the notes file's deviations, and the code, and rewrite each sentence the item's behavior replaces, so that the old sentence is never left beside the new one; update the Feature Status table (State, Open Work, Docs, Code); remove the item from `**Upcoming:**` (when it was the last item, the list reads `- none`); update or remove any `Known gap:` sentence the item covered. A plan that did not converge (superseded or partial) keeps its `Planned (ITEM):` prefixes and its `**Upcoming:**` item, and gets no Shipped line and no prefix removal; its notes entries still go through the same fold-in. For each owner item in the notes file, propose a `Known gap:` sentence, a `**Deferred:**` line, or dropping it, and let the user's call decide. Keep each `[D-NNNN]` tag on the sentence you rewrite; when the fold-in would drop a tagged decision and `.ai-sessions/decisions-pending.md` exists, stop the fold-in and tell the user to resume or discard that pending brainstorm or retrofit first, because a committed entry cannot skip the ids the pending file holds; otherwise name the dropped id in the change summary, add an entry with a `Withdraws:` line and the reason to the scratch decisions file at the next id after `decisions.md`, and append it to `.ai-sessions/decisions.md` in the same step that moves the spec.
4. When the fold-in stopped on `decisions-pending.md`, the routine ends early (see "Ending early" below), because nothing placed the notes entries. Otherwise run the archive check first, as the paragraph after this list says, and then copy `.ai-sessions/decisions.md` to the scratch directory (with any withdrawing entry appended), run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch>/spec.md --decisions <scratch>/decisions.md` on the new spec, and repair until it exits 0. When the fold-in ran (the spec has the table) and a notes file exists, list every notes entry beside the change summary with where it went (a deviation corrects its entry; an owner item became a `Known gap:` sentence, a `**Deferred:**` line, or was dropped).
   - Write the new spec over spec.md as "Writing spec.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says, then delete plan.md and todo.md. Delete `.ai-sessions/notes.md` with them only when the fold-in ran, because only then did the fold-in place its entries; step 5 decides it otherwise.
   - When the spec write asked and got a no, the routine ends early (see "Ending early" below).
5. After the spec write, a spec with no Feature Status table has no fold-in and so nothing that places the notes entries; step 4 deleted plan.md and todo.md only. When a notes file exists, list every entry for the user, and delete `.ai-sessions/notes.md` only on an explicit yes after that list. Without a yes the file stays, so no entry is lost, and the routine goes on to step 6: tell the user the notes file was kept. With no notes file, there is nothing to list or delete.
6. Proceed to generate a fresh plan (the rest of this skill) ONLY when `--regen` is also in $ARGUMENTS. Otherwise stop here: tell the user the plan is retired and that `/bpe:plan` will generate a fresh plan when they are ready.

**The archive check.**
It runs in step 4 after the fold-in, only when the fold-in ran (the spec has a `### Feature Status` table), and it has no flag: it runs for a converged plan and for one that did not converge, and a Planned sentence the code has built is reported as built.
`${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` holds the rules ("## The Archive Check"), including which entries it covers; the changed files that pick the second group of entries come from `git diff --name-only $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)`.
Run `goal-state.py tree`, then dispatch `bpe:claim-checker` with the Agent tool and the fields `Mode: spec`, `Spec: <scratch>/spec.md`, `Entries:`, `Bullets: none`, `Docs:`, and `Iteration: 1`, and nothing else; run `goal-state.py tree` again.
Handle a failed or a missing block as "## What the Dispatching Skill Does" in the reference says, and put each `block` to the user as "## The Archive Check" says: on "spec wrong" the sentence is rewritten in the scratch spec, and on "code wrong" the entry gets a `Known gap:` sentence.
A `claim.doc-drift` block is not put to the user: handle it as "## The Archive Check" says, with the CLAUDE.md edit made as "Writing CLAUDE.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says, after the spec write of step 4 and before the plan files are deleted, so the CLAUDE.md edits come after the spec write.
List each `info` for the user.
A checker that fails twice ends the routine early (see "Ending early" below).

**Ending early.**
A declined slug, a fold-in stopped on `decisions-pending.md`, a checker that fails twice, and a shown diff the user declines end the routine and the skill, even with `--regen`: skip steps 5 and 6, generate no fresh plan, and do not report the plan as retired.
Each deletes nothing and leaves spec.md, plan.md, todo.md, and the notes file as they are.
Tell the user which exit it was and what stands: the plan is still in place; for a declined diff (shown only when the spec had uncommitted changes), that Goals still carries the Planned sentences; for a pending stop, to resume or discard that pending brainstorm or retrofit first; for a failed checker, what failed and that nothing was written or deleted.
The other short paths do not end early: a spec with no `## Roadmap / phase log` section skips only the Shipped line (tell the user), a plan that did not converge adds no Shipped line (tell the user), and a notes file kept after no explicit yes still lets step 6 run.

Draft a detailed, step-by-step blueprint for building this project. Then, once you have a solid plan, break it down into small, iterative chunks that build on each other. Look at these chunks and then go another round to break it into small steps. Review the results and make sure that the steps are small enough to be implemented safely with strong testing, but big enough to move the project forward. Iterate until you feel that the steps are right sized for this project.

From here you should have the foundation to provide a series of prompts for a code-generation LLM that will implement each step (test-driven for Feature steps; see the two templates below). Prioritize best practices, incremental progress, and early testing, ensuring no big jumps in complexity at any stage. Make sure that each prompt builds on the previous prompts and (for Feature steps) ends with wiring things together. There should be no hanging or orphaned code that isn't integrated into a previous step.

## Testing Guidelines for Generated Prompts

When specifying tests in RED phases, focus ONLY on application logic:

**DO test:**
- Business logic you're implementing
- Data validation rules you define
- Error handling you add
- Custom algorithms or calculations
- Integration between YOUR components

**DO NOT test:**
- Framework functionality (e.g., "Django can connect to database")
- Third-party library behavior (e.g., "requests library makes HTTP calls")
- Language features (e.g., "Python dicts work correctly")
- Configuration loading (unless complex custom logic)
- Trivial code (simple getters, setters, pass-through methods)

**Examples:**
- ❌ BAD: "Test that Django User model can be created" (tests Django)
- ✅ GOOD: "Test that custom password validator rejects weak passwords" (tests YOUR logic)
- ❌ BAD: "Test that database connection works" (tests framework)
- ✅ GOOD: "Test that user registration creates audit log entry" (tests YOUR logic)

## Critical Requirements for Execute-Plan Compatibility

**Each prompt must be structured as numbered sub-steps that execute-plan can follow sequentially:**

### Feature template (TDD RED/GREEN/REFACTOR)

The default template.
Use it for steps where a bug could hide (see the heuristic below).
Feature step titles carry no marker.

```
### Step X: [Descriptive Title]

**NOTE**: [What the existing code does, each sentence with its `path:line`; see Code Evidence]

```text
[Prompt for code-generation LLM with numbered instructions]:

1. RED: Write [specific type] tests first:
   - Create/modify [exact file path]:
     - Test [specific scenario 1]
     - Test [specific scenario 2]
     - Test [specific edge case]

   Example RED phase (GOOD):
   1. RED: Write validation tests first:
      - Create tests/test_user_validation.py:
        - Test that custom password validator rejects passwords without special chars
        - Test that email validator rejects disposable email domains
        - Test that username validator blocks profanity

   Example RED phase (BAD - Don't do this):
   1. RED: Write model tests first:
      - Create tests/test_models.py:
        - Test that User model can be created  ← Testing Django, not your code
        - Test that database saves User correctly  ← Testing Django ORM
        - Test that email field stores email  ← Testing Django field behavior

2. Document [specific component]:
   - Create/update [exact file path]
   - Document [specific behavior/rules]
   - Include [specific examples/configurations]

3. GREEN: Write MINIMAL code to make tests pass:
   - Create [exact file path]
   - Implement [specific functionality]
   - Use [specific patterns/libraries]
   - Just enough to pass tests

4. RED: Add integration tests:
   - Test [specific integration scenario]
   - Test [specific error conditions]

5. GREEN: Wire up integration minimally

6. REFACTOR: Improve [specific aspects]

7. Update documentation with [specific updates]

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Task template (non-TDD generic)

Use this template for steps where the TDD cycle adds nothing.
Task step titles carry a trailing `(task)` marker; feature steps stay unmarked.

````
### Step X: [Title] (task)

**NOTE**: [Optional context, cited the same way]

```text
1. Scope:
   - Artifact(s): [exact file paths or resource names]
   - Desired end state: [what "done" looks like]

2. Tooling:
   - Skills: [comma-separated skill names to invoke]
   - MCPs: [comma-separated MCP names to consult]
   - External: [linters, previewers, CLIs the step needs]

3. Do the work:
   - [Specific action 1 with exact path]
   - [Specific action 2 with exact path]

4. Verify:
   - [Single command or invocation returning exit 0, or human-check description]

5. Document:
   - [Exact file + specific note], or "none"
```
````

### Choosing between templates (plan-writer heuristic)

Use Feature when a bug could hide: new logic, custom validation, a novel algorithm.
Use Task for wiring, renames, config, dependency management, docs, scaffolding, refactors with no behavior change, or any non-code work.
Fallback rule: if uncertain, use Feature.

### Meta-prompting

**Meta-prompting is the mechanism.** The numbered sub-steps in each plan.md step are prompts the executor will follow literally, not descriptive summaries.
This skill's job is to write good executor prompts, not to summarize what each step is about.
A well-formed plan.md step reads like a direct instruction to the code-generation LLM: exact file paths, exact test scenarios, exact commands.
The executor's role reduces to following the instruction verbatim.
This applies to both Feature and Task templates equally.
The Task template's Scope / Tooling / Do / Verify / Document sub-steps are still prompts, just shaped for wiring/config/docs/refactor/scaffolding work instead of the TDD cycle.

## Prompt Generation Requirements

1. **Executable Instructions**: Each numbered sub-step must be a specific instruction that execute-plan can follow exactly, not general guidance

2. **File Path Specificity**: Every prompt must specify exact file paths (e.g., "tests/test_activities/test_validation.py", not "test files")

3. **Test Scenario Detail**: Each RED phase must list specific test scenarios to implement, not generic "write tests"

4. **Template Structure**: Every Feature prompt must follow RED-GREEN-REFACTOR with clear phases; every Task prompt must follow Scope / Tooling / Do / Verify / Document

5. **Sequential Dependencies**: Each prompt builds on previous prompts with no orphaned code

6. **Integration Requirements**: Every Feature prompt ends with wiring the new code into existing systems; Task prompts end with their Verify and Document sub-steps

Make sure and separate each prompt section. Use markdown. Each prompt should be tagged as text using code tags. The goal is to output prompts that execute-plan can follow step-by-step, but context and architectural decisions are important as well.

## What to Plan

A permanent spec holds the whole project, so decide what this plan covers before drafting steps.

First, when spec.md exists, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py spec.md` before reading Goals.
On exit 1, print its lines, name `/bpe:retrofit --resync` as the fix, write no plan.md, and stop.

The skill reads a slice of the spec.
The item's name is found before the slice is read, from the arguments or from the script's output.
To find the items, run `grep -n "Planned (" spec.md | grep -o "Planned ([^)]*)" | sort | uniq -c`, which lists each item with its sentence count, and read the `**Upcoming:**` list with `grep -n -A12 "^\*\*Upcoming:\*\*" spec.md`.
Then run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py spec.md --slice "<item>"` and read its output; that output is the spec for this run, and the skill reads never the whole spec.

- Goals has a `### Feature Status` table (a spec with the table is planned this way whether or not it carries the legacy line) and the user names an `**Upcoming:**` item (or `$ARGUMENTS` does): plan that item's `Planned (ITEM):` sentences, across every feature entry the slice shows. Everything else in Goals is built and out of scope. Name the item in the plan header.
- Goals has the table, Planned sentences exist, and no item is named: list the `**Upcoming:**` items that have Planned sentences (from the two greps) and ask the user to pick one (when only one has them, take it and say so), then proceed as in the named-item case.
- Goals has the table and nothing is marked `Planned`, or the named item has no Planned sentences: stop, and say that there is nothing to plan. Name the fix: run `/bpe:brainstorm` in merge mode, which adds the Planned sentences and the Upcoming item. Write no plan.md.
- Goals has no table, because the spec is a legacy spec (it carries the legacy line) or a pre-0.7 spec (the checker passed it with `spec-pre-0.7`): run `--slice ""` for the fences and the tooling, find the section or package the user names with `grep -n "^## \|^### " spec.md`, and read only that line range. Print one line suggesting `/bpe:retrofit --resync` to rebuild Goals into entries.

## Honor the Spec's Fences

Before drafting steps, read three parts of the spec, all in the slice, and treat them as constraints on the plan.
They are optional in specs written before they existed; skip any that is absent.

- `## Invariants`: no step may violate a listed rule (add a forbidden dependency, break a required pattern, do a thing the project must never do).
- `## Non-goals` and the `**Deferred:**` list under `## Roadmap / phase log`: no step may implement anything listed there. Deferred items are the backlog of likely future work, so a step that touches one is a scope leak, not a bonus.

If the spec's goals cannot be planned without crossing one of these, stop and say so rather than planning around it; the fix is a spec change, not a quiet exception in the plan.

## Tool discovery

Run tool discovery before drafting the per-section Tools blocks.
Discovery has two passes.

**Pass 1: session enumeration (existing).**
Read `## Available tooling`, which is in the slice.
`/bpe:brainstorm` populated it by enumerating the MCPs and skills present in the session.
This list seeds the project-wide pool that the per-section Tools blocks narrow down; Pass 2 results cached under `## External tool candidates` join it.

**Pass 2: external discovery via `bpe:cheap-research` (on by default).**
Dispatch the `bpe:cheap-research` subagent through the Agent tool to find marketplace skills and public plugins the session pool misses.
Sample dispatch prompt:

> Given the project domain in spec.md's Project overview, find installed marketplace skills and public plugins that could apply. Rank by relevance. Return up to 10.

Get the overview with `sed -n '/^## Project overview$/,/^## /p' spec.md`, a read of the spec outside the slice beside the greps in "## What to Plan", and inline that text in the dispatch alongside the question.
Pass 2 runs only when `## External tool candidates` is empty.
Per the agent's output contract, the return is a ranked plain-text list of at most 10 entries, one line per result as `<name> :: <one-line relevance note> :: <source URL or path>`, or the line `no relevant results` followed by one sentence naming what was searched when the search comes up empty.
Treat returned entries as candidates, not automatic additions: fold one into a Tools block only when it plausibly applies to that section, and never invent tool names the agent did not cite.

### The `--no-discover` flag

If `--no-discover` appears in $ARGUMENTS, skip Pass 2 entirely.
Pass 1 still runs; it is a file read and costs nothing.
Use the flag when the session pool already covers the project domain or when the user wants a fast, offline planning pass.

### Caching results to spec.md

After Pass 2 returns usable results, add them to spec.md under a `## External tool candidates` section, without writing spec.md directly.
If the section is absent, create it directly after `## Available tooling`.
Copy spec.md to `<scratch-dir>/spec.md` (a `mktemp -d` directory) with `cp spec.md <scratch-dir>/spec.md`, add the section to the copy with an edit, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch-dir>/spec.md --decisions .ai-sessions/decisions.md` on it and fix any hard failure, and move it into place as "Writing spec.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says.
When that asked and got a no, keep the candidates for this run only and say so.
Keep each candidate on its own line in the agent's `<name> :: <note> :: <source>` shape so provenance survives.
On later `/bpe:plan` runs, skip Pass 2 when `## External tool candidates` is already populated and reuse the cached list.
A `no relevant results` return caches nothing: leave spec.md untouched and tell the user discovery found nothing.

## Per-section Tools block

Use the `## Available tooling` section in the slice (Pass 1 of Tool discovery above) before drafting plan.md.
For each plan section (top-level `##` heading in plan.md), decide which subset of the project's available skills, MCPs, and linters applies to that section's steps.
Both consumers draw from the same block: the executor, which inherits the session's MCP tools, invokes the Skills and consults the MCPs while doing the work; the executor also runs the Linters in its self-check before each report, and the `bpe:validator` consults the Skills and MCPs for guidance AND runs the Linters in review.
Record the decision immediately under the section heading using this exact format:

```markdown
## Section 2: Workflow implementation

**Tools:**
- Skills: temporal:temporal-developer
- MCPs: mcp__temporal-docs__search_temporal_knowledge_sources
- Linters: ruff check --output-format=json
```

Sub-field values are comma-separated.
Linters entries are shell commands. The executor runs them in its self-check, and the validator runs them verbatim against the working tree in review.
Use a literal `none` for an empty sub-field (e.g. `- Linters: none`).

Sections that do not need domain validation (e.g. wiring config files, writing fixtures, scaffolding the project layout) use:

```markdown
**Tools:** none
```

A literal `none` value disables the validator dispatch for every step in that section.

### Shadowing (section default and per-step override)

- spec.md's `## Available tooling` list, plus any cached `## External tool candidates` entries, is the project-wide pool.
- A `**Tools:**` block per section shadows the project-wide default: it narrows the pool down to what that section's steps actually need.
- A `**Tools:**` block per step (placed immediately under the step's `### Step X:` heading) shadows the section default further: that step resolves against its own block and ignores the section's.

### Backwards compatibility

Existing plans that declare the legacy `**Validator consults:**` block still work outside `/bpe:goal`, which refuses them.
The validator honors the old block name and treats it as a Tools block declaring Skills and MCPs with an empty Linters list.
New plans emit `**Tools:**` only; never write `**Validator consults:**` in fresh output.

### Guidance for picking tools per section

- A section that touches `workflows/`, `activities/`, or other Temporal-specific paths should declare the Temporal MCP and skill.
- A section that writes Python application code should declare `python:python` for style and toolchain rules, and the project's Python linter command under Linters.
- A section that writes pure scaffolding, fixtures, or framework-trivial code should declare `none`.
- Validator passes cost real tokens. Lean toward `none` when the declared tools would have nothing useful to say.

If the project-wide pool is empty (spec.md's `## Available tooling` lists no MCPs and no skills, and no `## External tool candidates` entries are cached), every plan section declares `**Tools:** none`. The plan still gets written; the validator-aware loop simply runs zero validator dispatches.

If spec.md has no `## Available tooling` section at all (a pre-0.7 spec, or a legacy-line spec missing the section), proceed as if every section declares `none`. Do not retroactively prompt the user; the user can re-run `/bpe:brainstorm` if they want validators on this project.

## Batch Boundaries

Decide how the goal loop groups steps into batches.
The grammar for the `**Batch:**` line lives in `references/validator-protocol.md` under `## Batch Line`; do not restate it here.

- Default to one section per batch.
- Split a section into `-a` and `-b` batches when it has more than 4 steps, or when its steps' stated scope exceeds about 400 changed lines.
- Mark a section `single` when its steps need a human check between them, or touch files a running loop depends on.
- Batched sections declare Tools at section level only, since the batch validator judges the whole batch against one block.

## Code Evidence

A plan claim rests on a quote from the code, and "## Evidence" in `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` holds the rules; "## The Code Reader" there holds the reader's fields, its evidence file, and what to do when a reader fails.
Outline first: from the slice, write the plan's section headings and, under each, the Planned sentences (or the spec text) it covers, to `<scratch-dir>/outline.md`.
Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree`, then dispatch one `bpe:code-reader` for every section, all in one message so they run at once, each with `Section:`, `Scope:`, and `Evidence file: <scratch-dir>/evidence/<n>.md` and nothing else; run the tree check again when the last one returns.
Every section gets a reader, a section that only creates new files included; the skill does not judge whether code exists.
Pass no `model` to the Agent tool: the agent's frontmatter sets it.
Draft one section at a time: read that section's evidence file, write that section's steps, then go to the next.
Each claim in a step carries its evidence as "## Evidence" says, copied from the evidence file.
When a step needs a quote the file lacks, send that section's reader a follow-up with `Need:`; the skill itself reads source only for a lookup of a few lines.
Keep each reader's "## CLAUDE.md" list for the end of the run.

## Claims Pass

The pass looks for three kinds of plan error: a false claim about existing code, a change that reaches files the step does not name, and an instruction that breaks a rule of the section it edits.
"## What a Claim Is" in `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` defines a claim, and that file holds every rule the pass shares with other skills.
The pass has no flag and runs on every plan, on a spec with or without the Feature Status table.

While drafting:

- For each step that changes a contract, grep the old wording across the repo and name every file that holds it in that step.
- For each step that edits a section, read that section's own rules before the step says what to add to it or leave out of it.
- For each claim about existing code, take its evidence from the reader's file, as "## Code Evidence" says.

Dispatch: with the draft at `<scratch-dir>/plan.md` and `check-artifacts.py <scratch-dir>/plan.md` at exit 0, dispatch `bpe:claim-checker` with the Agent tool.
The prompt holds `Mode: plan`, `Draft: <absolute path>`, and `Iteration: 1`, and none of the drafter's reasoning.
Run `goal-state.py tree` before and after the dispatch, accept the block, and handle a failed block or a missing block as "## What the Dispatching Skill Does" in the reference says.

Each `block` of pass 1 or 2: send that section's reader a follow-up (`Need:` the code at the finding's `file` and `line`, and whatever the corrected step will lean on), read what it appends, and then rewrite the step; a step a `block` names is rewritten only after the reader has quoted the code at the finding and whatever the new approach leans on, and a rewrite carries evidence like any drafted step.
When the false claim traces to spec.md (a built sentence in an entry the plan builds on, or a `Planned (ITEM):` sentence that assumes something untrue about existing code), show the user the sentence and the evidence and ask once.
On a yes, correct the spec the way "### Caching results to spec.md" writes it (a `cp` of spec.md to `<scratch-dir>/spec.md` and an edit of the copy, `check-artifacts.py` with `--decisions .ai-sessions/decisions.md`, and the move as "Writing spec.md" says, each `[D-NNNN]` tag kept on its sentence), then finish the plan from the corrected text.
When the correction would change what the item is meant to build, and not only a fact about existing code, or the user answers no, stop, write no plan.md, and name `/bpe:brainstorm`.

Each `info` (rule `claim.unverified`): put the claim to the user, one at a time.
The user settles it, or says they cannot; then the step gets a sub-step numbered `0.`, above sub-step 1, with this text, the claim filled in: `Check first: <claim>. Verify this against the code before any edit. If it is false, build against what the code does and record a deviation in .ai-sessions/notes.md.`

Confirm: when a pass led to a rewritten step, send the same agent `Mode: plan`, `Draft: <absolute path>`, `Iteration: 2` (or `Iteration: 3` after the second pass), `Rewritten steps:` (only the steps rewritten since the pass before), and `Previous findings:`, with the tree check around it.
With no rewritten step there is no further pass.
The rounds are review, confirm, confirm: a plan takes three checker dispatches at most and never loops on its own.

After the last confirm, a claim that is still false gets its sentence corrected to what the finding's `observed` text shows, and the `Check first:` sub-step, and the claim is listed in the closing message; show the user the claim, one at a time, only when the correction changes what the step builds.
Put each `info` from a confirm pass to the user as in pass 1.

CLAUDE.md sentences: after the last checker dispatch and before the draft is moved to the repo root, rewrite each CLAUDE.md sentence a reader's "## CLAUDE.md" list names, and each `claim.false` whose false sentence the draft took from a CLAUDE.md, as "Writing CLAUDE.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says; the closing message names each one.

Closing message: how many steps were checked, how many claims were found false and fixed, how many steps carry a `Check first:` sub-step, and how many readers were dispatched.
plan.md records nothing about the pass beyond those sub-steps.

## Output Format

Draft the plan as `plan.md` inside a `mktemp -d` directory outside the repo, with:
- A header that names the `**Upcoming:**` item the plan builds (when the spec has a Feature Status table)
- Current Status section showing implementation progress
- Each step as a detailed prompt with numbered sub-instructions
- The evidence each claim carries
- Implementation Guidelines section
- Success Metrics section
- The `**Tools:**` block immediately under each section heading
- The `**Batch:**` line after each section's Tools block

Also create a @todo.md that:
- Mirrors the plan.md structure with one checkbox per step (not per numbered sub-step)
- Can be updated by execute-plan as work progresses

Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch-dir>/plan.md` and repair until it exits 0, run the Claims Pass above, then move the draft to `plan.md` at the repo root.

Do not write todo.md by hand.
After the draft is moved to the repo root, render it: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/render-artifact.py todo --output todo.md`.
Use `--output`, never a shell redirect onto todo.md: the shell truncates the file before the script reads the `[x]` marks it must carry over.
The marks carry over by section heading and step title, so give every step in a section its own title; `check-artifacts.py` rejects two steps in one section with the same title.
Then run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py plan.md todo.md` and repair plan.md until it exits 0, re-rendering todo.md after each repair.
