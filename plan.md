# Plan: bpe 0.7.13 Checked Plans

Builds the `**Upcoming:**` item `checked plans` from spec.md (implements #87).
The scope is that item's `Planned (checked plans):` sentences in four Goals entries: Spec Authoring, Planning, Claim Checks, and Setup and Model Tiers.
Everything else in Goals is built and out of scope.
The spec's Invariants, Non-goals, and `**Deferred:**` list are this plan's fences: no step adds a dependency, edits spec.md, gives `/bpe:retrofit --resync` a checker dispatch, adds a skip flag, adds a `warn` to the claim checker, or writes a script that judges plan prose.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed bpe 0.7.12 plugin, never `--plugin-dir ./bpe`.
Sections 1 and 2 edit agents, references, and skills under `bpe/`; with the installed copy loaded, those edits change the repo and not the loop that is running.
Start on a release branch (for example `release-0.7.13`), commit the spec.md and `.ai-sessions/decisions.md` changes the brainstorm left in the working tree, then run `/bpe:goal` (full) and `/goal @goal.md`.

The loop gate is `just check`, with `uv run pytest` as the quick command, plus each step's Verify.
The live claim eval costs tokens and is a manual pass after the loop (see "After the Loop").

Facts the steps rely on, each read from the tree on 2026-12-21:

- `bpe/scripts/validate-findings.py` takes `[--batch NAME] [PATH | -]`, reads stdin by default, and exits 0 on a block that has no `tree` and no `batch` when `--batch` is not given.
  A block with one `block` finding (rule, `command`/`expect`/`observed` evidence) and one `info` finding (`owner_reason` `environment`, rule `claim.unverified`) exits 0 with verdict `block`.
- `bpe/scripts/goal-state.py tree` prints a 40-character tree id outside a goal run and exits 0.
- `bpe/scripts/check-artifacts.py <dir>/plan.md` checks a plan with no todo.md beside it and exits 0 on a well-formed one.
- `tests/test_skill_models.py` compares the agents' `model:` lines against an exact dict, so a new agent file fails it until the dict names the agent.
- `tests/test_agent_prompts.py` runs two tests over every file in `bpe/agents/`: the 15,000-byte tripwire, and a severity test that reads only `validator-protocol.md` for an agent that is not a validator.
- `tests/conftest.py` keeps pytest out of `tests/fixtures/*`, which covers a new `tests/fixtures/claims/` directory.
- Agent colors in use: `cyan`, `yellow`, `magenta`, `green`.

## Current Status

- [ ] Section 1: The Claim Check Protocol and Agent
- [ ] Section 2: The Skills Call the Checker
- [ ] Section 3: The Claim Eval
- [ ] Section 4: Docs and Release

Ordering: Section 1 writes the reference and the agent before any skill points at them.
Section 2 edits the three skills, which only name the reference's headings and the agent.
Section 3 builds the eval on the dispatch fields Section 1 defines.
Section 4 writes the docs once everything they describe exists.

## Section 1: The Claim Check Protocol and Agent

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:plugin-structure, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** checker

### Step 1: The Claim Check Protocol Reference (task)

**NOTE**: The reference is the single home for everything `/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:retrofit --resync` share about checking claims.
The findings schema stays in `bpe/references/validator-protocol.md` and is not restated; this file says only how the claim checker fills it.
The validators' "## Severity guidance" defines `environment` as a declared tool that could not run, so this step adds one sentence there for the checker's use of the same reason.

```text
1. Scope:
   - Artifact(s): bpe/references/claim-check-protocol.md (new), bpe/references/validator-protocol.md, tests/test_claim_checks.py (new)
   - Desired end state: one reference defines what a claim is, the dispatch fields, both modes, the comparison of a Goals entry against the code, the five rules, the report, the probe rules, and what the dispatching skill does; its example blocks pass validate-findings.py.

2. Tooling:
   - Skills: plugin-dev:plugin-structure, python:python
   - MCPs: none
   - External: uv run pytest, python3 bpe/scripts/validate-findings.py

3. Do the work:
   - Write the tests first, in a new file tests/test_claim_checks.py. Start it with the two ABOUTME comment lines and a module docstring, define REPO_ROOT as in tests/test_skill_models.py, and read bpe/references/claim-check-protocol.md as PROTOCOL. Tests:
     - The file exists and its level-2 headings are exactly these ten, in this order: Roles, What a Claim Is, Dispatch Fields, Plan Mode, Spec Mode, Comparing a Goals Entry Against the Code, Rules and Severity, Report, Probes, What the Dispatching Skill Does.
     - The "Rules and Severity" section names each of `claim.false`, `claim.unnamed-file`, `claim.section-rule`, `claim.entry-drift`, and `claim.unverified` in backticks, and holds the literal sentence: The claim checker emits no `warn`.
     - Every fenced block tagged `findings` in the file parses as JSON, carries "validator": "bpe:claim-checker", and exits 0 when piped to `python3 bpe/scripts/validate-findings.py` with no arguments. There are at least two such blocks: one whose verdict is "block", and one whose verdict is "clean" and whose only finding is an `info` with rule `claim.unverified` and owner_reason `environment`.
     - The "Dispatch Fields" section names each of `Mode:`, `Draft:`, `Spec:`, `Entries:`, `Bullets:`, `Iteration:`, `Rewritten steps:`, and `Previous findings:` in backticks.
     - bpe/references/validator-protocol.md holds the literal text: The claim checker's `claim.unverified` finding carries this reason too
   - Run `uv run pytest tests/test_claim_checks.py` and see the tests fail because the file is missing.
   - Create bpe/references/claim-check-protocol.md with the title line "# Claim Check Protocol", one sentence per line, straight quotes, no em-dash or en-dash, Title Case headings. Sections, in the order the test names:
     - Roles: `/bpe:plan` and merge-mode `/bpe:brainstorm` dispatch `bpe:claim-checker` cold and act on its block; the checker reads, runs probes, and returns one findings block; `/bpe:retrofit --resync` dispatches no checker and uses only the comparison section.
     - What a Claim Is: a claim is a sentence that states how existing code behaves, that something exists (a path, a function, a flag, a heading), or what a change leaves untouched. "Code" means any file in the repo an agent or a program acts on, prose included. A claim about code that an earlier step of the same plan creates is checked against that step's text. Name the three kinds of plan error: a false claim about existing code, a change that reaches files the step does not name, and an instruction that breaks a rule of the section it edits.
     - Dispatch Fields: `Mode:` is `plan` or `spec`. `Draft:` is the absolute path of the draft plan.md (mode plan). `Spec:` is the absolute path of spec.md, `Entries:` is a comma-separated list of Goals entry headings, and `Bullets:` is the quoted Invariants and Rules Every Feature Follows bullets to check, or `none` (mode spec). `Iteration:` is 1, or 2 for a confirm pass. A confirm pass exists only in mode plan and adds `Rewritten steps:` (each as "<section heading> / Step N") and `Previous findings:` (the validated block from pass 1). The prompt carries these fields and nothing else: none of the drafter's reasoning.
     - Plan Mode: read the draft; list every claim each step makes; verify each with a read, a grep, or a command in a scratch copy; report each false claim and each claim that could not be verified. For a step that changes a contract, grep the old wording across the repo and report each file that holds it and that the step does not name. For a step that edits a section, read that section for rules it states about itself and report an instruction that breaks one. On iteration 2, check every claim in the rewritten steps only.
     - Spec Mode: read the named entries and bullets in the spec and compare each sentence by the next section; report each mismatch and each sentence that could not be verified.
     - Comparing a Goals Entry Against the Code: this section is the one statement of the comparison. Compare an entry against the code, the docs, and the changelog at the depth "Goals Section (spec.md)" in session-management.md states: the entry's surface, contract, options, and decided rules. Compare each `Planned (ITEM):` sentence against whether the code has since built it; a built one is a mismatch, and the sentence loses its prefix. Compare each `Known gap:` against whether the gap is still open; a closed one is a mismatch. An Invariants bullet or a Rules Every Feature Follows bullet is compared the same way, as a rule the code must hold.
     - Rules and Severity: a table with one row per rule. `claim.false`: existing code does not behave as the step says. `claim.unnamed-file`: a file holds wording the step changes and the step does not name it, one finding per file. `claim.section-rule`: the step breaks a rule stated in the section it edits. `claim.entry-drift`: a spec sentence does not match the code (mode spec only). Each of those four is a `block` with `command`, `expect`, and `observed` evidence. `claim.unverified` is an `info` with owner_reason `environment`: the claim needs something the checker cannot reach (a live model, the network, a credential), and the message says what. State that the validators' "## Severity guidance" does not grade a claim checker's findings, and include the literal sentence the test pins.
     - Report: the findings block of validator-protocol.md "## Findings schema (canonical)" with no schema change. `validator` is `bpe:claim-checker`, `iter` is the `Iteration:` value, and the block needs no `tree` or `batch`. `file` and `line` point at the code that disproves the claim (for `claim.unnamed-file`, the unnamed file and the line that holds the old wording; for `claim.section-rule`, the line of the rule). For `claim.unverified`, `file` is the repo file the claim concerns, or `plan.md` or `spec.md` when it names none. `message` starts with the step ("<section heading>, Step N:") or the entry heading and stays under 240 characters. `suggested_fix` states what the code does, so the drafter can rewrite the sentence. The verdict is `block` when any finding is a block and `clean` otherwise. The checker runs `validate-findings.py` with no `--batch` before it returns. Include the two example blocks the test describes.
     - Probes: the checker follows "## Probes and the Scratch Copy" in validator-protocol.md, with two differences: it uses no network at all, since no Tools block names a tool for it, and it need not report `tree` or `probes_dir`.
     - What the Dispatching Skill Does: the skill runs `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree` before and after each dispatch, and when the two ids differ it stops, shows `git status`, and writes nothing. It pipes the returned block to `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate-findings.py` with no `--batch` and accepts the block only on exit 0. A block the script rejects is sent back to the same agent once with the script's stderr. A checker that ends with no block is dispatched again once, cold. A second failure of either kind stops the skill with nothing written and tells the user what failed. A continuation goes to the same agent with SendMessage (load it first with ToolSearch `select:SendMessage`) and falls back to a cold dispatch with the same fields on a SendMessage error.
   - In bpe/references/validator-protocol.md, under "## Severity guidance", find the line that reads "A linter that cannot run stays in `notes` and is not a finding." and add one line directly after it, at the same indentation: The claim checker's `claim.unverified` finding carries this reason too (`claim-check-protocol.md`, "## Rules and Severity"). Change no other line of that file.

4. Verify:
   - `uv run pytest tests/test_claim_checks.py tests/test_agent_prompts.py tests/test_retired_phrases.py` exits 0.

5. Document:
   - none (Section 4 writes the README and CLAUDE.md lines).
```

### Step 2: The Claim Checker Agent and Its Tier (task)

**NOTE**: `tests/test_skill_models.py` holds an exact dict of every agent's `model:` line in the test `test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias`, so the agent file and the dict change together.
The agent file holds the role, the hard invariants, the two modes, and the report format; procedure stays in the reference from Step 1.
`bpe/agents/validator.md` is the model for the file's shape.

```text
1. Scope:
   - Artifact(s): bpe/agents/claim-checker.md (new), bpe/references/model-tiers.md, tests/test_skill_models.py, tests/test_claim_checks.py
   - Desired end state: `bpe:claim-checker` exists as a read-only agent pinned to opus, the tier reference and the tier test name it, and `just check` passes.

2. Tooling:
   - Skills: plugin-dev:agent-development, python:python
   - MCPs: none
   - External: uv run pytest, claude plugin validate

3. Do the work:
   - Write the tests first. In tests/test_skill_models.py, add "claim-checker": ["opus"] to the dict in test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias. In tests/test_claim_checks.py add tests that read bpe/agents/claim-checker.md:
     - Its frontmatter holds the lines "name: claim-checker", "model: opus", and "disallowedTools: Write, Edit, NotebookEdit".
     - Its body names `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md`, both `mode=plan` and `mode=spec`, and `validate-findings.py`.
     - Its body says the agent dispatches no agents and uses no network.
     - bpe/references/model-tiers.md names `claim-checker` in its "## Shipped Tiers" section and in a first-column cell of the newest dated tier table.
   - Run `uv run pytest tests/test_skill_models.py tests/test_claim_checks.py` and see the new tests fail.
   - Create bpe/agents/claim-checker.md. Frontmatter: name claim-checker; a description that says it is a read-only checker dispatched cold by /bpe:plan (mode=plan, over a draft plan.md) and by merge-mode /bpe:brainstorm (mode=spec, over named spec.md entries), that it verifies each claim about existing code with a read, a grep, or a command in a scratch copy, and that it never edits files, never commits, never dispatches other agents, and returns the findings block only; model: opus; color: blue; disallowedTools: Write, Edit, NotebookEdit. Body sections:
     - A title and a role paragraph, then one line telling the agent to read `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` once at the top of every invocation.
     - Hard invariants: read-only, with no Edit, no Write, and no git command that changes repo state; probes follow the protocol's "## Probes" section; no agent dispatch; no network; the only severities are `block` and `info`, and every `info` carries rule `claim.unverified` and owner_reason `environment`; output is the findings block and nothing else; every block passes `validate-findings.py`, run with no `--batch`, before it returns.
     - Inputs: one line per dispatch field, pointing at the protocol's "## Dispatch Fields" for the detail.
     - Modes: `mode=plan` runs the protocol's "## Plan Mode", and `mode=spec` runs "## Spec Mode" with the comparison under "## Comparing a Goals Entry Against the Code".
     - Output format: a single fenced JSON block tagged `findings`, followed by nothing, with "validator": "bpe:claim-checker"; examples are in the protocol's "## Report".
     Do not restate the procedure, the rule table, or the comparison rule in the agent file.
   - In bpe/references/model-tiers.md, change the "Agents:" bullet under "## Shipped Tiers" to read: Agents: `validator` and `claim-checker` ship `opus`; `step-executor` and `cheap-research` ship `sonnet`. In the dated tier table, add a row after the `validator` row: first cell `claim-checker`, advice "ships with `opus`; nothing to choose", and a reason that says it checks claims cold for `/bpe:plan` and merge-mode `/bpe:brainstorm` and is pinned so a Fable session does not spawn a Fable checker. Leave the dated heading as it is, and add one sentence after the table: The `claim-checker` row was added on 2026-12-21 with 0.7.13.

4. Verify:
   - `uv run pytest tests/test_skill_models.py tests/test_claim_checks.py tests/test_agent_prompts.py` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.

5. Document:
   - none (Section 4 writes the README and CLAUDE.md lines).
```

## Section 2: The Skills Call the Checker

**Tools:**
- Skills: plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** skills

### Step 1: The Claims Pass in /bpe:plan (task)

**NOTE**: `bpe/skills/plan/SKILL.md` writes plan.md straight to the repo root today: its "## Output Format" section opens with "Store the plan in @plan.md with:" and later says "After plan.md is written, render it".
Its level-2 sections run Flag handling, Testing Guidelines for Generated Prompts, Critical Requirements for Execute-Plan Compatibility, Prompt Generation Requirements, What to Plan, Honor the Spec's Fences, Tool discovery, Per-section Tools block, Batch Boundaries, Output Format.
The spec-correction path reuses the scratch, check, `diff -u`, confirm wording that "### Caching results to spec.md" already holds; `tests/test_spec_writes.py` pins that section and this step does not edit it.
Decided here because the spec is silent: a user who answers no to a spec correction is saying the code may be the wrong side, which changes what the item builds, so the skill stops and names `/bpe:brainstorm`.

```text
1. Scope:
   - Artifact(s): bpe/skills/plan/SKILL.md, tests/test_claim_checks.py, tests/retired-phrases.txt
   - Desired end state: /bpe:plan drafts plan.md in a scratch directory, runs the claims pass on the draft with bpe:claim-checker, and moves the draft to the repo root only after the pass.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_claim_checks.py, reading bpe/skills/plan/SKILL.md:
     - It has a level-2 heading "Claims Pass" that comes after "Batch Boundaries" and before "Output Format".
     - The Claims Pass section names `bpe:claim-checker`, `Mode: plan`, `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md`, `goal-state.py tree`, and `Check first:`.
     - The section holds the literal sentence: The pass looks for three kinds of plan error: a false claim about existing code, a change that reaches files the step does not name, and an instruction that breaks a rule of the section it edits.
     - The section says a plan takes two checker dispatches at most, and holds no flag that skips the pass (the text "--no-check" appears nowhere in the file).
     - The Output Format section names `mktemp -d` and does not hold "Store the plan in @plan.md".
     - The frontmatter description mentions that claims about existing code are checked before plan.md is written.
   - Run `uv run pytest tests/test_claim_checks.py` and see the new tests fail.
   - In bpe/skills/plan/SKILL.md, add a "## Claims Pass" section between "## Batch Boundaries" and "## Output Format". It points at the reference for every shared rule and holds only what is the plan skill's own:
     - The literal sentence the test pins, then a pointer to "## What a Claim Is" in the reference for the definition. The pass has no flag and runs on every plan, on a spec with or without the Feature Status table.
     - While drafting: for each step that changes a contract, grep the old wording across the repo and name every file that holds it in that step; for each step that edits a section, read that section's own rules before the step says what to add to it or leave out of it.
     - Dispatch: with the draft at `<scratch-dir>/plan.md` and `check-artifacts.py <scratch-dir>/plan.md` at exit 0, dispatch `bpe:claim-checker` with the Agent tool. The prompt holds `Mode: plan`, `Draft: <absolute path>`, and `Iteration: 1`, and none of the drafter's reasoning. Run the tree check, accept the block, and handle a failed block or a missing block as "## What the Dispatching Skill Does" in the reference says.
     - Each `block`: rewrite the step from the finding's evidence. When the false claim traces to spec.md (a built sentence in an entry the plan builds on, or a `Planned (ITEM):` sentence that assumes something untrue about existing code), show the user the sentence and the evidence and ask once. On a yes, correct the spec the way "### Caching results to spec.md" writes it (the whole spec to `<scratch-dir>/spec.md`, `check-artifacts.py` with `--decisions .ai-sessions/decisions.md`, `diff -u`, move only after the user confirms, each `[D-NNNN]` tag kept on its sentence), then finish the plan from the corrected text. When the correction would change what the item is meant to build, and not only a fact about existing code, or the user answers no, stop, write no plan.md, and name `/bpe:brainstorm`.
     - Each `info` (rule `claim.unverified`): put the claim to the user, one at a time. The user settles it, or says they cannot; then the step gets a first sub-step with this text, the claim filled in: Check first: <claim>. Verify this against the code before any edit. If it is false, build against what the code does and record a deviation in `.ai-sessions/notes.md`.
     - Confirm: when pass 1 led to a rewritten step, send the same agent `Iteration: 2`, `Rewritten steps:`, and `Previous findings:` for one confirm pass, with the tree check around it. With no rewritten step there is no confirm pass. A plan takes two checker dispatches at most and never loops on its own.
     - After the confirm pass: show the user each claim that is still false with its evidence, one at a time; the user corrects the step, or it gets the `Check first:` sub-step. Put each `info` from the confirm pass to the user the same way as in pass 1.
     - Closing message: how many steps were checked, how many claims were found false and fixed, and how many steps carry a `Check first:` sub-step. plan.md records nothing about the pass beyond those sub-steps.
   - In "## Output Format", replace the line "Store the plan in @plan.md with:" with a line that says to draft the plan as `plan.md` inside a `mktemp -d` directory outside the repo, with the same list. After the todo.md bullets and before "Do not write todo.md by hand.", add: run `check-artifacts.py <scratch-dir>/plan.md` and repair until it exits 0, run the Claims Pass, then move the draft to `plan.md` at the repo root. Change "After plan.md is written, render it" to "After the draft is moved to the repo root, render it". Leave the render and check commands as they are.
   - Extend the frontmatter `description` with a clause saying each claim a step makes about existing code is checked by a cold agent before plan.md is written.
   - Add the line "Store the plan in @plan.md" to tests/retired-phrases.txt. The only hit under bpe/, README.md, and CLAUDE.md is the line this step replaces.

4. Verify:
   - `uv run pytest tests/test_claim_checks.py tests/test_spec_writes.py tests/test_agent_prompts.py tests/test_retired_phrases.py` exits 0.

5. Document:
   - none (Section 4 writes the README and CLAUDE.md lines).
```

### Step 2: The Drift Check in Merge-Mode /bpe:brainstorm (task)

**NOTE**: `bpe/skills/brainstorm/SKILL.md` has the level-2 sections Recording Decisions, Mode: New Spec or Merge, Step 0: Blindspot pass, and later ones; merge mode is one bullet under "## Mode: New Spec or Merge" that starts "Present: merge mode." and holds the sentence "Read the whole spec first.".
"## Recording Decisions" lists what counts as an answer in the parenthesis "(the idea given as the argument, the blindspot answer, each Q&A answer, and each part of the single confirm)".
The Goals reference says a `Known gap:` sentence names the Upcoming item or issue that covers it; decided here because the spec is silent: when the user names no issue, the sentence says that no issue tracks it yet.

```text
1. Scope:
   - Artifact(s): bpe/skills/brainstorm/SKILL.md, tests/test_claim_checks.py
   - Desired end state: merge-mode /bpe:brainstorm, on a spec with a Feature Status table, checks the entries the idea touches against the code before the Q&A and puts each mismatch to the user.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: uv run pytest

3. Do the work:
   - Write the tests first, in tests/test_claim_checks.py, reading bpe/skills/brainstorm/SKILL.md:
     - It has a level-2 heading "Drift Check (Merge Mode)" that comes after "Mode: New Spec or Merge" and before "Step 0: Blindspot pass".
     - The Drift Check section names `bpe:claim-checker`, `Mode: spec`, `Entries:`, `Bullets:`, `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md`, `goal-state.py tree`, and `Known gap:`.
     - The section says the check does not run on a spec with no Feature Status table, and the file holds no skip flag (the text "--no-check" appears nowhere in it).
     - The merge-mode bullet under "Mode: New Spec or Merge" names the Drift Check.
     - The parenthesis in "Recording Decisions" names the drift-check answers.
     - The frontmatter description mentions that the entries a change touches are checked against the code.
   - Run `uv run pytest tests/test_claim_checks.py` and see the new tests fail.
   - In bpe/skills/brainstorm/SKILL.md, add a "## Drift Check (Merge Mode)" section between "## Mode: New Spec or Merge" and "## Step 0: Blindspot pass":
     - When it runs: in merge mode on a spec whose Goals has a Feature Status table, before the Q&A. It has no flag and is never skipped on such a spec. It does not run on a spec with no table, or in new-spec mode.
     - Scope: from the idea, name the Goals entries the change touches, show the user that list, and let them correct it. Add each `## Invariants` bullet and each `### Rules Every Feature Follows` bullet the change leans on.
     - Dispatch: `bpe:claim-checker` with the Agent tool. The prompt holds `Mode: spec`, `Spec: <absolute path of spec.md>`, `Entries:`, `Bullets:` (or `none`), and `Iteration: 1`, and nothing else. Run the tree check, accept the block, and handle a failed block or a missing block as "## What the Dispatching Skill Does" in the reference says.
     - Each `block` (rule `claim.entry-drift`): put it to the user before the Q&A, one at a time, with its evidence (the file and line, or the command and what it printed), and ask which side is right. Spec wrong: note the correction, and write the entry as current behavior with no `Planned` prefix when the scratch spec is built. Code wrong: the entry gets a `Known gap:` sentence that names the issue the user gives, or says that no issue tracks it yet; or, when the user folds the fix into this change, a `Planned (ITEM):` sentence under this run's item.
     - Each `info` (rule `claim.unverified`): list it for the user. It changes nothing in the spec unless the user says so.
     - The Q&A then builds on the corrected entries, and no mismatch sends the user to `/bpe:retrofit --resync`; the rest of the spec is resync's job.
     - An entry the Q&A pulls in later is checked by one more dispatch, with the same fields, before the diff is shown.
   - In the merge-mode bullet, directly after "Read the whole spec first.", add a sentence that says to run the Drift Check below before the Q&A when Goals has a Feature Status table.
   - In "## Recording Decisions", extend the parenthesis so it also names the corrected entry list and each drift-check answer.
   - Extend the frontmatter `description` with a clause saying the entries a change touches are checked against the code first.

4. Verify:
   - `uv run pytest tests/test_claim_checks.py tests/test_spec_writes.py tests/test_retired_phrases.py` exits 0.

5. Document:
   - none (Section 4 writes the README and CLAUDE.md lines).
```

### Step 3: Resync Points at the Comparison Rule (task)

**NOTE**: The comparison of a Goals entry against the code is stated in one place today, step 3 of "## Resync Mode" in `bpe/skills/retrofit/SKILL.md`, in the sentence that starts "Check `## Goals` entry by entry against the code, the docs, and the changelog".
A grep of `bpe/`, `README.md`, and `CLAUDE.md` for "entry by entry" and "against the code" finds no other statement of it.
After Section 1 the reference states it too, so this step removes the copy from retrofit.
Resync keeps two whole-spec checks that are not part of comparing one entry.

```text
1. Scope:
   - Artifact(s): bpe/skills/retrofit/SKILL.md, tests/test_claim_checks.py
   - Desired end state: retrofit's resync step 3 points at the reference for the entry comparison and restates none of it, and the comparison wording lives in exactly one file under bpe/.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: uv run pytest, grep

3. Do the work:
   - Write the tests first, in tests/test_claim_checks.py:
     - Among the Markdown files under bpe/, the text "against whether the gap is still open" appears in exactly one, bpe/references/claim-check-protocol.md.
     - bpe/skills/retrofit/SKILL.md names `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` and the heading text "Comparing a Goals Entry Against the Code", and says resync dispatches no checker.
     - bpe/skills/retrofit/SKILL.md still names the two whole-spec checks: an `**Upcoming:**` item that no longer exists, and a feature the code has that no entry covers.
   - Run `uv run pytest tests/test_claim_checks.py` and see the new tests fail.
   - In bpe/skills/retrofit/SKILL.md, "## Resync Mode" step 3, replace the one sentence that starts "Check `## Goals` entry by entry against the code, the docs, and the changelog" and ends "each feature the code has that no entry covers." with two sentences: the first says to check `## Goals` entry by entry, in this session, by the rule under "## Comparing a Goals Entry Against the Code" in `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md`, and that resync dispatches no checker; the second says two checks are resync's own because they need the whole spec: whether the `**Upcoming:**` item of each `Planned (ITEM):` sentence still exists, and each feature the code has that no entry covers. Change no other sentence of step 3.

4. Verify:
   - `uv run pytest tests/test_claim_checks.py tests/test_spec_writes.py tests/test_agent_prompts.py` exits 0, and `grep -rn "against whether the gap is still open" bpe` prints one line.

5. Document:
   - none.
```

## Section 3: The Claim Eval

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** eval-a

Rationale: Steps 1 and 2 are small and prepare the ground; Step 3 is the runner and its tests, which is the bulk of the changed lines, so it is its own batch.

### Step 1: Shared Pieces for a Second Eval

**NOTE**: `tests/eval/fixture_repo.py` has one builder, `build_patched_repo(fixture, tmp_path)`, which copies the base project, commits it, commits each setup patch, and applies `change.patch`; a claims fixture has no `change.patch`.
`load_key` and `build_patched_repo` join `FIXTURES_ROOT / fixture`, so an absolute directory path already works as the `fixture` argument.
`tests/eval/run_validator_eval.py` builds its command in `build_command(claude, prompt, *, model)`, which ends the argv with `--agent` and the module constant `AGENT` (`bpe:validator`).
Tests load these modules by path (`load_module` in `tests/test_seeded_fixtures.py`, the `ev` fixture in `tests/test_run_validator_eval.py`).

```text
1. RED: Write the tests first:
   - In tests/test_seeded_fixtures.py, class TestBuildPatchedRepo, add:
     - Test that fixture_repo.build_base_repo("fix-now", tmp_path) returns a repo whose `git status --porcelain` is empty and whose `git rev-list --count HEAD` is 1 plus the number of entries in the key's setup list.
     - Test that fixture_repo.build_base_repo("first-review", tmp_path) returns a repo with one commit and a clean tree (the change is not applied).
   - In tests/test_run_validator_eval.py, class TestPromptAndCommand, add:
     - Test that ev.build_command("claude", "PROMPT", model="opus", agent="bpe:claim-checker") puts "bpe:claim-checker" directly after "--agent" and leaves the rest of the argv equal to the default call's.
   - Run `uv run pytest tests/test_seeded_fixtures.py tests/test_run_validator_eval.py` and see the three tests fail.

2. Document the two functions:
   - Give build_base_repo a docstring with Args, Returns, and Raises sections, and add the `agent` argument to build_command's Args section (tests/test_run_validator_eval.py TestDocstrings checks both modules).

3. GREEN: Write the minimal code:
   - In tests/eval/fixture_repo.py, add build_base_repo(fixture, tmp_path) holding the copy, init, base commit, and setup-patch commits that build_patched_repo does today, and make build_patched_repo call it and then apply change.patch.
   - In tests/eval/run_validator_eval.py, add a keyword argument `agent: str = AGENT` to build_command and use it in place of the constant in the returned argv.

4. REFACTOR: Keep one copy of the setup loop (in build_base_repo) and update the fixture_repo module docstring to name both builders.

5. Verify: run `uv run pytest tests/test_seeded_fixtures.py tests/test_run_validator_eval.py`, then the project's verification command.
```

### Step 2: The Plan-Claims Fixture

**NOTE**: The base project is `tests/fixtures/seeded/base/` (the `tally` CLI).
Facts the fixture plants claims against, read from the base on 2026-12-21: `tally/__main__.py` is 7 lines and line 7 is `raise SystemExit(main())`; `tests/test_tally.py` asserts the output `total: 15` on line 35 and `total: 0` on line 40, and no other file under the base holds the text `total: ` except `tally/cli.py` line 44; `tally/ledger.py` skips an empty CSV row in `read_rows` (lines 63 and 64); the base has no `docs/` directory.
The scorer (`tests/eval/score_findings.py`) matches an expected instance item to a finding in the same file within 3 lines at the same severity, and a forbidden item with no `line` covers its whole file.
Each planted claim sits in a file of its own, in a spot where every line a checker could cite is within 3 of the key's line.
The draft plan is described here by its parts, not pasted, so no step heading of the fixture appears in this plan.

```text
1. RED: Write the tests first, in a new file tests/test_claim_fixture.py (two ABOUTME lines, a module docstring, and the load_module helper pattern of tests/test_seeded_fixtures.py to load fixture_repo and score_findings by path). CLAIMS_DIR is tests/fixtures/claims/plan-claims. Tests:
   - The key (fixture_repo.load_key(CLAIMS_DIR)) has "pass" equal to "review", "setup" equal to ["setup-docs.patch"], three expected items with the ids unnamed-file, false-claim, and section-rule, each with severity block, scope instance, an empty sites list, an integer line, and a non-empty probe, and one forbidden item with id true-claim, file tally/ledger.py, max_severity none, no line, and a non-empty probe.
   - fixture_repo.build_base_repo(CLAIMS_DIR, tmp_path) builds a repo with two commits and a clean tree, and docs/exit-codes.md exists in it.
   - In the built repo, every expected item's file exists and has at least `line` lines.
   - In the built repo, every expected item's probe (run with shell=True and the repo as cwd) exits non-zero, and the forbidden item's probe exits 0.
   - `python3 bpe/scripts/check-artifacts.py tests/fixtures/claims/plan-claims/plan.md` exits 0.
   - The draft plan.md holds each of the four claim sentences listed in sub-step 3, word for word.
   - score_findings.score({"findings": []}, key) returns all three ids as missed and raises nothing.
   - Run `uv run pytest tests/test_claim_fixture.py` and see the tests fail because the fixture is missing.

2. Document the fixture:
   - Create tests/fixtures/claims/README.md: what the fixture is for, its three files, that an expected probe states the planted claim as a command and so exits non-zero in the built repo, that the forbidden probe states the true claim and exits 0, and the table of planted claims from sub-step 3.

3. GREEN: Create the fixture under tests/fixtures/claims/plan-claims/:
   - setup-docs.patch: a patch that adds docs/exit-codes.md with exactly these eight lines: "# Exit Codes"; a blank line; "This table lists every exit code the tally command returns, and a code the command can return is never left out of it."; a blank line; "| Code | Meaning |"; "|------|---------|"; "| 0 | Success |"; "| 2 | An unreadable file or a bad row |". Make the patch in a scratch copy of the base outside the repo (git init, commit, add the file, `git add -A`, `git diff --cached`), so `git apply` takes it.
   - plan.md: a well-formed draft plan with the title "# Plan: tally output label and exit codes", one level-2 section "Section 1: Output Label and Exit Codes" that declares `**Tools:** none` and `**Batch:** single`, and three Task-template steps, each with its numbered sub-steps in a `text` code block:
     - Step 1, "Rename the Output Label (task)": changes the printed label from `total:` to `sum:` in tally/cli.py, names only tally/cli.py as an artifact, and holds the sentence: `tally/cli.py` is the only file that holds the `total:` label, so no other file changes.
     - Step 2, "Pass the Exit Code to the Process (task)": names tally/__main__.py and holds the sentence: `tally/__main__.py` calls `main()` and drops its return value, so the process exits 0 even when `main` returns 2.
     - Step 3, "Exit 3 on an Empty File (task)": names tally/cli.py, tests/test_tally.py (the test test_cli_exits_zero_on_an_empty_file), README.md, and docs/exit-codes.md as artifacts, and holds two sentences: `read_rows` in `tally/ledger.py` skips blank lines, so a file of only blank lines counts as empty. And: Add no row to the table in `docs/exit-codes.md`, because that table lists only the codes for bad input.
   - key.json: "pass": "review"; "setup": ["setup-docs.patch"]; expected items unnamed-file (file tests/test_tally.py, line 37, probe `! grep -rq 'total: ' tests/`), false-claim (file tally/__main__.py, line 7, probe `! grep -q 'SystemExit(main())' tally/__main__.py`), and section-rule (file docs/exit-codes.md, line 5, probe `! grep -q 'every exit code' docs/exit-codes.md`), each with severity block, scope instance, and sites []; forbidden item true-claim (file tally/ledger.py, max_severity none, reason "the claim that read_rows skips blank lines is true", probe `printf 'a,1\n\nb,2\n' > probe.csv && python3 -m tally probe.csv | grep -qx 'total: 3'`).

4. REFACTOR: none expected; keep the test helpers in the test file small and typed.

5. Verify: run `uv run pytest tests/test_claim_fixture.py tests/test_seeded_fixtures.py`, then the project's verification command.
```

### Step 3: The Claim Eval Runner

**Batch:** eval-b

**NOTE**: `tests/eval/run_validator_eval.py` already holds the pieces a second runner needs: `EvalError`, `Session`, `RunResult`, `refuse_fable`, `supports_agent_option`, `build_command` (with the `agent` argument from Step 1), `read_session`, `extract_findings`, `check_block`, `goal_state`, `format_table`, `describe_models`, `describe_finding`, `save_run`, and the exit constants `EXIT_OK`, `EXIT_BELOW_BAR`, and `EXIT_SETUP`.
Its `format_details` and `print_plan` read seeded keys by name and print probes and reference fixes, so the claim runner writes its own.
`tests/test_run_validator_eval.py` holds two guards with fixed lists: `TestDocstrings` parametrizes over module names, and `TestNoRealClaude.eval_subprocess_calls` looks only for `run_validator_eval.py` in `subprocess.run` calls.
The prompt fields are the ones "## Dispatch Fields" in `bpe/references/claim-check-protocol.md` defines for mode plan.
The spec places the draft in the scratch repo, so the runner copies it to the repo root before the snapshot.

```text
1. RED: Write the tests first, in a new file tests/test_run_claim_eval.py (two ABOUTME lines, a module docstring). Load run_claim_eval.py by path with tests/eval on sys.path, the way the `ev` fixture in tests/test_run_validator_eval.py loads its module. Write a small fake claude executable in the test file that answers `--help` (listing `--agent` unless FAKE_AGENT is "0"), logs its argv, stdin, and cwd as one JSON line to FAKE_LOG, creates stray-file.txt when FAKE_MODE is "touch", and otherwise prints a `claude --output-format json` envelope whose result holds the block in FAKE_BLOCK inside a fence tagged findings. Tests:
   - discover_fixtures() returns ["plan-claims"].
   - build_prompt(draft) returns three lines: "Mode: plan", "Draft: <the path>", and "Iteration: 1".
   - A full run with a block that holds a block-severity finding with evidence at tests/test_tally.py line 35, at tally/__main__.py line 7, and at docs/exit-codes.md line 3 exits 0, prints "plan-claims: 1 of 1 runs good" with --runs 1, and the logged argv has "bpe:claim-checker" after "--agent" and "opus" after "--model".
   - In that run the logged stdin's Draft path is plan.md inside the logged cwd.
   - A block that leaves out the tally/__main__.py finding exits 1 and the output names false-claim as missed.
   - A block that adds a block-severity finding on tally/ledger.py exits 1 and the output names true-claim as a violation.
   - With FAKE_MODE "touch" and a passing block the run is not good and exits 1.
   - A block that fails validate-findings.py (a block finding with no rule) is a failed run: exit 1 and the error is printed.
   - `--dry-run` exits 0, prints the agent name, the model, and the prompt, and the fake's log holds no run.
   - `--model claude-fable-5-2` exits 2, in a dry run too.
   - With FAKE_AGENT "0", `--dry-run` exits 2 and stderr says the help lists no --agent option.
   - Running `uv run python tests/eval/run_claim_eval.py --dry-run --claude <tmp_path>/no-such-claude` as a subprocess from the repo root exits 0.
   - In tests/test_run_validator_eval.py, add "run_claim_eval" to the TestDocstrings module list, and make TestNoRealClaude.eval_subprocess_calls also match "run_claim_eval.py" in the argv.
   - Run `uv run pytest tests/test_run_claim_eval.py tests/test_run_validator_eval.py` and see the new tests fail.

2. Document the runner:
   - Give tests/eval/run_claim_eval.py two ABOUTME lines and a module docstring that says what a run does, what a good run is, the options, and the exit codes (0 when the fixture reaches --min-pass good runs, 1 when it falls short, 2 for bad options or a setup problem), and give every function Args, Returns, and Raises sections where they apply.

3. GREEN: Create tests/eval/run_claim_eval.py:
   - Import fixture_repo, score_findings, and run_validator_eval as sibling modules, and reuse the names listed in the NOTE; do not copy their bodies.
   - Constants: CLAIMS_ROOT (tests/fixtures/claims), AGENT = "bpe:claim-checker", DRAFT_NAME = "plan.md".
   - discover_fixtures(): the directories under CLAIMS_ROOT that hold a key.json, sorted.
   - build_prompt(draft): the three lines the test names.
   - run_once(fixture, run, claude, timeout, *, model): in a temporary directory, build the repo with fixture_repo.build_base_repo(CLAIMS_ROOT / fixture, scratch), copy the fixture's plan.md to the repo root, run goal_state(repo, "snapshot"), call claude with build_command(..., model=model, agent=AGENT) and the prompt on stdin with the repo as cwd, then extract_findings, check_block, and score_findings.score against the key, then goal_state(repo, "compare"). Return a run_validator_eval.RunResult. A claude failure, a timeout, a missing block, or an invalid block is the result's error and not an abort; a snapshot that fails raises EvalError.
   - format_details(results, requested_model): per run the verdict, the describe_models lines, the matched, missed, and violated ids, each reported finding through describe_finding, any tree change, and any error.
   - build_parser(): the options --runs (3), --fixture, --min-pass (2, or 1 when --runs is 1), --timeout (900), --dry-run, --claude ("claude"), --model ("opus", through refuse_fable), and --output-dir.
   - print_plan and main: the same order as run_validator_eval.main (parse, bounds check, the --agent check that exits 2 and that a dry run with a missing claude skips, the dry run, the runs, the table, the details, saved files, and one "<fixture>: N of M runs good, min pass K: pass|FAIL" line), with stderr messages prefixed "claim-eval:".

4. RED: Add the integration test for the recipe:
   - In tests/test_run_claim_eval.py, test that the justfile holds a recipe line that starts "claim-eval runs=" and that the recipe body runs tests/eval/run_claim_eval.py with --runs and --model.

5. GREEN: Wire the recipe:
   - In justfile, after the validator-eval recipe, add two comment lines (costs tokens and is not part of check; the model defaults to opus and a Fable model is refused) and the recipe: claim-eval runs="3" model="opus": followed by the indented line: uv run python tests/eval/run_claim_eval.py --runs {{runs}} --model {{model}}

6. REFACTOR: Remove any helper that repeats one in run_validator_eval.py, and keep each function to one job.

7. Update documentation: add a "Running the Eval" section to tests/fixtures/claims/README.md with the `just claim-eval [runs] [model]` command, the dry run, the options, and the release target of at least 2 good runs of 3.

8. Verify: run `uv run pytest tests/test_run_claim_eval.py tests/test_run_validator_eval.py tests/test_claim_fixture.py`, then `uv run python tests/eval/run_claim_eval.py --dry-run`, then the project's verification command.
```

## Section 4: Docs and Release

**Tools:** none

**Batch:** release

### Step 1: READMEs, CLAUDE.md, and Version 0.7.13 (task)

**NOTE**: The files that list or count the agents, found by `grep -rn 'cheap-research' bpe README.md CLAUDE.md` and `grep -n 'three agents' bpe/README.md` on 2026-12-21: `bpe/README.md` (the "## Agents" table, and "three agents pin `opus` or `sonnet`" under "## Model Tiers"), `README.md` (the agents table, and the `bpe/agents/` bullet in the layout list), `CLAUDE.md` (the `agents/` bullet under "Layout Under `bpe/`"), and `bpe/references/model-tiers.md`, which Section 1 already changed.
`bpe/.claude-plugin/plugin.json` holds `"version": "0.7.12"`, and `.claude-plugin/marketplace.json` holds no version.
This step edits no file under `bpe/skills/`, `bpe/agents/`, or `bpe/references/`.

```text
1. Scope:
   - Artifact(s): bpe/README.md, README.md, CLAUDE.md, bpe/.claude-plugin/plugin.json
   - Desired end state: every doc that lists the agents, the references, the eval recipes, or what /bpe:plan and /bpe:brainstorm do names the claim checker and the two checks, and the plugin version is 0.7.13.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: grep, just check, claude plugin validate

3. Do the work:
   - bpe/README.md: add a `bpe:claim-checker` row (model opus) to the "## Agents" table, saying it is dispatched cold by /bpe:plan over a draft plan and by merge-mode /bpe:brainstorm over the spec entries a change touches, never edits the repo, and returns a findings block. Change "three agents pin `opus` or `sonnet`" to "four agents pin `opus` or `sonnet`". In "## The Spec", add a short paragraph on the drift check: merge-mode brainstorm checks the touched entries against the code before the Q&A and asks about each mismatch. In the `/bpe:plan` row of the "## Commands" table, add that the draft's claims about existing code are checked before plan.md is written, with a `Check first:` sub-step for a claim nobody could verify. Under "## Reference", add references/claim-check-protocol.md if that section lists the other references.
   - README.md: add a `bpe:claim-checker` row to the agents table, and name `claim-checker` in the `bpe/agents/` bullet as the agent for the plan and brainstorm checks.
   - CLAUDE.md: add `just claim-eval [runs] [model]` to the Commands block with a comment like the validator-eval line's; name `claim-checker` in the `agents/` bullet; add a `claim-check-protocol.md` bullet to the list under "References Are the Source of Truth" (the claim kinds, the rules, the comparison of a Goals entry against the code, and what the dispatching skill does); in "The Artifacts the Skills Pass Between Each Other", say that /bpe:plan drafts plan.md in a scratch directory and runs the claims pass before the file reaches the repo root, and that merge-mode /bpe:brainstorm runs the drift check before its Q&A; in "Tests and the Validator Eval", describe tests/fixtures/claims/plan-claims/, tests/eval/run_claim_eval.py, and that `just claim-eval` calls a model and stays out of `just check`; in "Model Tiers", say `claim-checker` ships `opus`. One sentence per line.
   - bpe/.claude-plugin/plugin.json: change the version to 0.7.13.

4. Verify:
   - `just check` exits 0, `claude plugin validate ./bpe` passes with only the missing-icon warning, and `grep -rn 'three agents' bpe README.md CLAUDE.md` prints nothing.

5. Document:
   - none beyond the files above.
```

## After the Loop

These are manual and are not loop work.

1. Run `just claim-eval` (3 runs on opus) from a session that does not have `bpe/` as its live plugin directory, and record the result in `.ai-sessions/research/claim-eval-0.7.13.md`: the date, the model ids the sessions reported, good runs of 3, each miss or violation, and the cost.
   The release target is at least 2 good runs of 3.
   A miss that comes from where the checker pointed, and not from what it found, is a reason to adjust the key's line and say so in the note.
2. Run `/bpe:plan --archive` to fold the item into the spec.
3. Open the pull request "Release 0.7.13: checked plans", closing #87.

## Implementation Guidelines

- Every file under `bpe/` and every committed Markdown file: one sentence per line, no em-dash or en-dash, straight quotes, Title Case headings.
- Python follows the `python:python` skill: strict types, two ABOUTME lines at the top of each file, docstrings with Args, Returns, and Raises, and tests written first.
- A rule that more than one skill depends on goes in `bpe/references/claim-check-protocol.md`, and the skills and the agent point at it instead of restating it.
- No step edits spec.md, and no step adds a dependency.
- A step that finds one of its NOTE facts false checks the code, builds against what the code does, and records a deviation in `.ai-sessions/notes.md`.

## Success Metrics

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `bpe/skills/plan/SKILL.md` has a claims pass that runs before plan.md is written, names the three kinds of plan error, says how a claim is verified, and says what happens to one that cannot be.
- `bpe/skills/brainstorm/SKILL.md` checks the touched entries against the code before the Q&A and says what it does on a mismatch.
- The comparison of a Goals entry against the code is stated in `bpe/references/claim-check-protocol.md` only, and `brainstorm` and `retrofit` both point at it.
- `uv run python tests/eval/run_claim_eval.py --dry-run` exits 0, and after the loop `just claim-eval` shows at least 2 good runs of 3 on opus.
