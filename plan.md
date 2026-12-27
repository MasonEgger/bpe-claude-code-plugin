# Plan: bpe 0.7.16 Grounded Plans

Builds the `**Upcoming:**` item `0.7.16 grounded plans` from spec.md (implements #95).
The scope is that item's `Planned (0.7.16 grounded plans):` sentences in five Goals entries: Planning, Claim Checks, Validation, Artifact Checks and Rendering, and Setup and Model Tiers.
Everything else in Goals is built and out of scope.
The spec's Invariants, Non-goals, and `**Deferred:**` list are this plan's fences: no step adds a `check-artifacts.py` rule that judges the citation form of a plan claim, a fact sheet written by the brainstorm's drift check, one claim checker per plan section, an eval for the code reader, the reader in any skill other than `/bpe:plan`, a CLAUDE.md check in the per-batch validator, coverage of `.claude/rules/` files, a CLAUDE.md step added to every plan, a check of new Planned sentences at brainstorm time, or the spec slice in any skill other than `/bpe:plan`.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed bpe 0.7.15 plugin, never `--plugin-dir ./bpe`.
Every section edits the plugin's own scripts, references, skills, or agents under `bpe/`; with the installed copy loaded, those edits change the repo and not the loop that is running.

Start on the branch `release-0.7.16`, commit the spec.md and `.ai-sessions/decisions.md` changes the brainstorm left in the working tree with plan.md and todo.md, then run `/bpe:goal` (full) and `/goal @goal.md`.

The loop gate is `just check`, with `uv run pytest` as the quick command.
Section 1 changes files under `bpe/scripts/`, which is a full-command path, so its batch runs the full matrix.
Sections 2 to 5 change Markdown, tests outside `tests/eval/`, and fixtures, so they run the quick command, and the final sweep opens with the full one.

Each batch is one commit and leaves `just check` green, so a stop in any batch leaves every earlier batch finished and pushed.

## Current Status

- [ ] Section 1: Scripts
- [ ] Section 2: Reader and Protocol
- [ ] Section 3: Plan Skill
- [ ] Section 4: CLAUDE.md Checks
- [ ] Section 5: Fixture and Release

Ordering: Section 1 builds the two script changes, so the skill text of Section 3 can name a `--slice` flag that exists.
Section 2 writes the evidence rules and the reader's contract in the protocol, then the reader agent, then the checker's use of citations.
Section 3 rewrites the plan skill to use the slice, the reader, and the three-pass claims round.
Section 4 adds the CLAUDE.md write rule and the three places that use it.
Section 5 extends the claims fixture and bumps the version.

## Section 1: Scripts

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** scripts

### Step 1: Print a Spec Slice With check-artifacts.py --slice

**NOTE**: `main` in bpe/scripts/check-artifacts.py (bpe/scripts/check-artifacts.py:982) builds an argparse parser with `paths` (`nargs="+"`), `--hard-only`, and `--decisions` (bpe/scripts/check-artifacts.py:991-1003), and returns 1 when any problem is hard (bpe/scripts/check-artifacts.py:1049).
`check_spec(path, text, decisions)` (bpe/scripts/check-artifacts.py:458) returns the spec's problems.
`outside_fences(text)` (bpe/scripts/check-artifacts.py:279) yields `(line_number, line)` for each line outside a code fence, with one-based line numbers.
`read_entries(goals_lines)` (bpe/scripts/check-artifacts.py:786) returns `Entry(line, title, markers)` for each `### ` heading under Goals other than the two names in `NOT_ENTRIES` (bpe/scripts/check-artifacts.py:199), and `markers` holds the item names of the entry's `Planned (ITEM):` sentences.
No function returns the lines under `## Goals`: `check_spec_rules` collects them inline in a loop (bpe/scripts/check-artifacts.py:729-735) before it calls `check_goals`.
The module docstring opens with a `Usage:` line that lists the flags (bpe/scripts/check-artifacts.py:9-10).
The tests load the script through a `checker` fixture and call `checker.main([...])` with `capsys` (tests/test_check_artifacts.py:1477-1485), and build specs from the constant `CLEAN_SPEC` (tests/test_check_artifacts.py:487-533) with `write_spec` (tests/test_check_artifacts.py:535) and `spec_with_upcoming(items, login_text, open_work)` (tests/test_check_artifacts.py:576).
`CLEAN_SPEC` has two `### ` headings under Goals, `### Feature Status` and `### Login`, and no `### Rules Every Feature Follows` (tests/test_check_artifacts.py:511-520); `spec_with_upcoming` adds a `**Deferred:**` list only when it is given items (tests/test_check_artifacts.py:589-591).

```text
1. RED: Write the slice tests first:
   - Modify tests/test_check_artifacts.py: add a class `TestSlice` after `TestHardOnlyFlag`, using the `checker`, `capsys`, and `tmp_path` fixtures the neighboring classes use:
     - Add a module-level helper `slice_spec() -> str` that takes `spec_with_upcoming(["billing"], "Planned (billing): users pay by card.", open_work="billing")` and inserts the block "### Rules Every Feature Follows\n\n- Scripts print to stdout.\n\n" directly before "### Login"
     - Test that `checker.main(["--slice", "billing", str(spec)])` on `slice_spec()` exits 0 and prints the `## Invariants` heading, the `## Available tooling` heading, the `**Deferred:**` label line, the `## Non-goals` heading, the `### Feature Status` heading, the `### Rules Every Feature Follows` heading, and the `### Login` heading with its Planned sentence
     - Test that the same call prints no `## Starting context`, `## Project overview`, `## Component boundaries`, or `## Success criteria` heading, and no `**Shipped:**` line
     - Test that a spec with a second entry that carries no Planned sentence for the item (add `### Search` with a status row and a plain sentence) prints `### Login` and does not print `### Search`
     - Test that the printed blocks keep the spec's order: the index of `## Invariants` in the output is below that of `### Feature Status`, which is below that of `## Non-goals`
     - Test that `--slice ""` (an empty item) exits 0, prints the fence sections, and prints no `### Login`
     - Test that `--slice billing` on `CLEAN_SPEC` (no entry carries a sentence planned for that item) exits 1, prints nothing on stdout, and names the item on stderr
     - Test that `--slice billing` on a spec that fails a hard rule (`NO_TABLE_SPEC`) exits 1 and prints only that spec's failure lines, with no slice text
     - Test that `--slice billing` with two paths, or with a path not named spec.md, exits 2 through argparse's error path (catch `SystemExit`)
     - Test that a line inside a code fence in the Login entry (a fenced block that holds a line starting `### `) is printed as part of the Login entry and does not start a new entry

2. Document the flag:
   - Update the module docstring of bpe/scripts/check-artifacts.py: add `[--slice ITEM]` to its `Usage:` line and a line saying `--slice ITEM` prints the parts of spec.md a plan reads and nothing else

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/check-artifacts.py: add `parser.add_argument("--slice", metavar="ITEM", help=...)` whose help says it prints the Invariants, the tooling sections, the Deferred list, the Non-goals, the Feature Status table, the rules every feature follows, and each Goals entry that carries a sentence planned for ITEM, and that an empty ITEM prints no entry
   - When `args.slice is not None`: call `parser.error` unless exactly one path is given and it is named spec.md; read the file; run `check_spec`; when any problem is hard, print the hard problems' lines and return 1
   - Move the loop that collects the lines under `## Goals` out of `check_spec_rules` into a function `goals_lines_of(lines)` with a docstring, and call it from both places
   - Add a function `spec_slice(text: str, item: str) -> str | None` with a docstring: it finds heading line numbers with `outside_fences`, cuts the raw lines of the file between them, and returns the blocks joined by one blank line, in file order: `## Invariants`, `## Available tooling`, `## External tool candidates` when present, the lines from the `**Deferred:**` label to the end of `## Roadmap / phase log`, `### Feature Status`, `### Rules Every Feature Follows`, each entry whose `markers` hold `item`, and `## Non-goals`; it returns None when `item` is not empty and no entry carries it
   - On None, write `check-artifacts: no Goals entry carries a sentence planned for '<item>'` to stderr and return 1; otherwise print the slice and return 0

4. RED: Add integration tests:
   - In `TestThisRepo` (tests/test_check_artifacts.py:474), test that `--slice "0.7.16 grounded plans"` on this repo's spec.md exits 0 while the spec still lists that item under `**Upcoming:**`, and that the output is under half the size of the spec; skip the test with `pytest.skip` when the item is no longer in the spec

5. GREEN: Wire up integration minimally:
   - No further code; the flag is reached through `main`

6. REFACTOR: Keep `main` readable: move the slice branch into a function `run_slice(args, parser) -> int` if `main` grows past one screen

7. Update documentation with the flag:
   - CLAUDE.md, the `scripts/` bullet under "### Layout Under `bpe/`": add to the `check-artifacts.py` clause that `--slice ITEM` prints the part of spec.md a plan reads

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 2: Accept a Fenced Block in validate-findings.py

**NOTE**: `main` in bpe/scripts/validate-findings.py reads the whole input as text (bpe/scripts/validate-findings.py:502) and passes it straight to `json.loads` (bpe/scripts/validate-findings.py:506), failing with "input is not valid JSON" (bpe/scripts/validate-findings.py:508).
Both checker and validator agent files tell the agent to return the block inside a fence tagged `findings` (bpe/agents/claim-checker.md:47, bpe/agents/validator.md:55).
tests/test_validate_findings.py runs the script as a subprocess through `run_script(stdin, *args)` (tests/test_validate_findings.py:34) and `run_block(block, *args)` (tests/test_validate_findings.py:53).

```text
1. RED: Write the fence tests first:
   - Modify tests/test_validate_findings.py: add a class `TestFencedInput` after `TestProtocolExample`:
     - Test that a valid block wrapped as "```findings\n<json>\n```\n" exits 0 and prints the same canonical JSON as the bare block
     - Test that a fence tagged `json` and a bare fence of three backticks are accepted the same way
     - Test that blank lines before the opening fence and after the closing fence are accepted
     - Test that an opening fence with no closing fence exits non-zero with "input is not valid JSON" on stderr
     - Test that text after the closing fence (a sentence on the next line) exits non-zero
     - Test that a fenced block with `--batch NAME` is checked against the batch like a bare one (exit 4 when `batch` is missing)

2. Document the input forms:
   - Update the usage comment at the top of bpe/scripts/validate-findings.py (the lines that say "read JSON from stdin") to say the JSON may sit inside one code fence

3. GREEN: Write MINIMAL code to make tests pass:
   - Modify bpe/scripts/validate-findings.py: add a function `strip_fence(raw: str) -> str` with a docstring; when the first non-blank line starts with three backticks and the last non-blank line is a run of three or more backticks alone, return the lines between them, otherwise return `raw` unchanged
   - In `main`, call `strip_fence(raw)` before `json.loads`

4. RED: Add integration tests:
   - In tests/test_claim_checks.py, change `test_the_example_findings_blocks_pass_validate_findings` so one of the protocol's example blocks is also piped with its fence lines kept, and assert exit 0

5. GREEN: Wire up integration minimally:
   - No further code

6. REFACTOR: none expected

7. Update documentation with the accepted form:
   - bpe/references/claim-check-protocol.md, "## What the Dispatching Skill Does", item 2: add one sentence saying the script accepts the block with its fence lines
   - bpe/references/validator-protocol.md, in the sentence "The agent returns the block inside a fenced block tagged `findings`, with nothing after it:" (the paragraph before the example under "## Findings schema (canonical)"): add one sentence saying `validate-findings.py` accepts the block with or without the fence lines

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

## Section 2: Reader and Protocol

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** reader

### Step 1: State the Evidence Rules and the Reader Contract in the Protocol

**NOTE**: bpe/references/claim-check-protocol.md has eleven `## ` sections, and `test_the_protocol_has_exactly_the_eleven_sections_in_order` compares them with `EXPECTED_HEADINGS` (tests/test_claim_checks.py:20-32, tests/test_claim_checks.py:54).
The file's opening lines and "## Roles" name three dispatchers and one agent (bpe/references/claim-check-protocol.md:3-13).
"## What the Dispatching Skill Does" holds the tree check, the retry rules, and the SendMessage rule (bpe/references/claim-check-protocol.md:163-172).
"## Probes" says the checker uses no network (bpe/references/claim-check-protocol.md:157-161).
The Invariant "A rule that more than one skill or agent depends on lives in exactly one reference file" applies: the evidence forms are used by the plan skill, the reader, and the checker, so they go here and nowhere else.

```text
1. RED: Write the wording tests first:
   - Modify tests/test_claim_checks.py:
     - Change `EXPECTED_HEADINGS` to thirteen names, adding "Evidence" after "What a Claim Is" and "The Code Reader" after "Dispatch Fields", and rename the test to `test_the_protocol_has_exactly_the_thirteen_sections_in_order`
     - Test that the "Evidence" section holds each of: "`path:line`", "only", "every", "the one", "no other", "nowhere", "hit count", "`Check first:`", and the sentence "CLAUDE.md, the spec, a list of names, and a read from earlier in the session are not evidence."
     - Test that the "Evidence" section says a cited line number is where the code was when the plan was written
     - Test that "The Code Reader" section names each dispatch field in backticks: `Section:`, `Scope:`, `Evidence file:`, and `Need:`
     - Test that "The Code Reader" section holds the four evidence file headings "## Quotes", "## Commands", "## Absent", and "## CLAUDE.md", and the two report lines "Evidence:" and "Quotes:"
     - Test that "The Code Reader" section holds "never a summary" and "outside the repo"
     - Test that the file's opening lines and "## Roles" name `bpe:code-reader`

2. Document the two sections:
   - Modify bpe/references/claim-check-protocol.md, opening lines: say the file is also the contract for `bpe:code-reader`, which `/bpe:plan` dispatches before it drafts
   - "## Roles": add an item saying `bpe:code-reader` reads the code a plan section touches and writes an evidence file, and never edits a repo file, commits, or dispatches an agent
   - Add "## Evidence" after "## What a Claim Is" with these rules, one sentence per line:
     - A sentence in a plan step that states how existing code behaves carries the `path:line` its quote came from.
     - A claim that says "only", "every", "the one", "no other", or "nowhere" carries the command that proves it and its hit count.
     - A claim with no quote behind it is not written as fact: it becomes the step's `Check first:` sub-step, or it is left out.
     - CLAUDE.md, the spec, a list of names, and a read from earlier in the session are not evidence.
     - A cited line number is where the code was when the plan was written; the symbol name stays the executor's handle, because an earlier step may move the line.
     - A `Check first:` sub-step is numbered `0.` and sits above sub-step 1, with the text the plan skill gives.
   - Add "## The Code Reader" after "## Dispatch Fields":
     - Fields: `Section:` (the plan section's heading), `Scope:` (the Planned sentences or the spec text the section builds, verbatim), `Evidence file:` (an absolute path in a scratch directory outside the repo), and on a follow-up `Need:` (what to quote); the prompt holds nothing else
     - Procedure: find the code the scope touches (the functions, sections, and files it changes or leans on, their callers, and their tests); quote the lines that decide how each behaves; for each "only" or "every" the scope implies, run the search and record the command and its hit count; for each name or path the section will create, run the search that shows nothing holds it today
     - The reader quotes and never summarizes: every line in the file is a quoted line with its `path:line`, a command with its output count and first lines, or a heading
     - The evidence file is Markdown with four headings in this order: "## Quotes" (grouped under `### <symbol or topic>`, one `path:line` and quoted line per bullet), "## Commands", "## Absent", and "## CLAUDE.md" (each sentence of a CLAUDE.md in the repo, the root file or one in a subdirectory, that a quote contradicts, with the `CLAUDE.md` line and the `path:line` that contradicts it; `none` when there is none)
     - The reader writes the file through Bash (a heredoc), because it has no Write or Edit tool; on a follow-up it appends
     - Report: two lines, `Evidence: <path>` and `Quotes: <count>`, and nothing else
     - Probes: as "## Probes" says for the checker, with no network
     - What the plan skill does: the tree check around the group of dispatches, as "## What the Dispatching Skill Does" item 1 says; a reader whose evidence file is missing or empty is dispatched again once, cold, and a second failure stops the skill with nothing written; a follow-up goes to the same agent with SendMessage and falls back to a cold dispatch with the same fields

3. GREEN: Make the tests pass:
   - The edits of sub-step 2 are the change; adjust wording until every test of sub-step 1 passes

4. RED: Add integration tests:
   - In tests/test_claim_checks.py, test that `bpe/skills/plan/SKILL.md` and `bpe/agents/claim-checker.md` do not hold the sentence "CLAUDE.md, the spec, a list of names, and a read from earlier in the session are not evidence." (the rule is stated once, in the protocol)

5. GREEN: Wire up integration minimally:
   - No further change

6. REFACTOR: Read "## What a Claim Is", "## Evidence", and "## Plan Mode" in order and remove any sentence the new section now repeats

7. Update documentation with the new sections:
   - CLAUDE.md, the `claim-check-protocol.md` bullet under "### References Are the Source of Truth": add the evidence rules and the code reader's contract to what the file holds

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 2: Add the Code Reader Agent

**NOTE**: bpe/agents/ holds five agent files, and `test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias` compares every file's `model:` line with a fixed dict of five names (tests/test_skill_models.py:63-76).
`test_newest_tier_entry_names_only_shipped_skills_and_agents` reads the first cell of each row of the newest dated table in bpe/references/model-tiers.md (tests/test_skill_models.py:122-133).
bpe/references/model-tiers.md line 12 reads "- Agents: `validator` and `claim-checker` ship `opus`; `step-executor` and `cheap-research` ship `sonnet`." (bpe/references/model-tiers.md:12).
bpe/agents/claim-checker.md is the model for the file's shape: frontmatter with `name`, a `description` block, `model: opus`, `color`, and `disallowedTools: Write, Edit, NotebookEdit` (bpe/agents/claim-checker.md:1-10), then role, "## Hard Invariants", "## Inputs", "## Modes", and "## Output Format".
`tests/test_agent_prompts.py` fails an agent file over 15,000 characters (tests/test_agent_prompts.py:14).
README.md lists the agents in a table with the columns Agent, Model, and Role (README.md:44-50) and in a layout bullet (README.md:118); bpe/README.md has a table with the columns Agent, Model, and Purpose (bpe/README.md:34-40); CLAUDE.md lists the agents at CLAUDE.md:48 and the checker's pin at CLAUDE.md:161.

```text
1. RED: Write the agent tests first:
   - Modify tests/test_skill_models.py: add `"code-reader": ["opus"]` to the dict in `test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias`
   - Modify tests/test_claim_checks.py: add a path constant for bpe/agents/code-reader.md and these tests:
     - Test that the frontmatter holds `name: code-reader`, `model: opus`, and `disallowedTools: Write, Edit, NotebookEdit`
     - Test that the body points at `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` and names "## The Code Reader" and "## Evidence"
     - Test that the body holds "No agent dispatch", "no network" (case-insensitive), and "never a summary"
     - Test that the body names the fields `Section:`, `Scope:`, `Evidence file:`, and `Need:`, and the two report lines `Evidence:` and `Quotes:`
     - Test that the "Shipped Tiers" section of bpe/references/model-tiers.md names `code-reader`, and that a first cell of the newest tier table holds `code-reader`

2. Document the agent in the references:
   - Modify bpe/references/model-tiers.md: in "## Shipped Tiers" change the agents line to say `validator`, `claim-checker`, and `code-reader` ship `opus`; add a row to the newest dated table, `code-reader` with the advice "ships with `opus`; nothing to choose" and the reason that a wrong quote becomes a false plan step and that the pin keeps a Fable session from spawning a Fable reader; add one line under the table saying the `code-reader` row was added with 0.7.16

3. GREEN: Write the agent file:
   - Create bpe/agents/code-reader.md, shaped like bpe/agents/claim-checker.md:
     - Frontmatter: `name: code-reader`; a description that says it is a read-only reader dispatched cold by /bpe:plan, one per plan section, before the plan is drafted, that it quotes the existing code the section touches into an evidence file, and (in capitals, as the checker's does) that it never edits a repo file, never commits, and never dispatches agents; `model: opus`; `color: cyan`; `disallowedTools: Write, Edit, NotebookEdit`
     - Role paragraph: you read the code a plan section will change and write down what it says, as quotes; you give no opinion and never a summary
     - A line telling it to read `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` once at the top of every invocation, and that "## The Code Reader" and "## Evidence" there are the source of truth
     - "## Hard Invariants": read-only on the repo; the only file written is the evidence file, through Bash, outside the repo; probes follow "## Probes" in the protocol; no agent dispatch; no network; output is the two report lines and nothing else
     - "## Inputs": one line per field (`Section:`, `Scope:`, `Evidence file:`, and `Need:` on a follow-up)
     - "## Output Format": the two lines `Evidence: <path>` and `Quotes: <count>`

4. RED: Add integration tests:
   - Run `uv run pytest tests/test_agent_prompts.py tests/test_skill_models.py` and confirm the tripwire test and the tier test see the new file

5. GREEN: Wire up integration minimally:
   - README.md: add a `bpe:code-reader` row (Model `opus`; Role: quotes the existing code each plan section touches into an evidence file for `/bpe:plan`) after the `bpe:claim-checker` row, and add `code-reader` to the agents bullet at README.md:118
   - bpe/README.md: add a `bpe:code-reader` row after the `bpe:claim-checker` row, with the Purpose cell in the longer style of its neighbors: read-only reader dispatched cold by `/bpe:plan`, one per plan section, that writes quoted lines and command output to an evidence file and never a summary
   - CLAUDE.md: add `code-reader` (the plan's reader) to the agents bullet at CLAUDE.md:48, and change the sentence "`claim-checker` ships `opus`." under "### Model Tiers" to name both agents

6. REFACTOR: Compare the agent file against the Invariant on agent files (role, hard invariants, inputs, report format; procedure in the protocol) and move any procedure sentence into the protocol's section

7. Update documentation: done in sub-steps 2 and 5

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves), then run `claude plugin validate ./bpe` and confirm only the missing-icon warning
```

### Step 3: Have the Checker Use Citations and Allow a Third Pass

**NOTE**: "## Dispatch Fields" says "`Iteration:` is 1, or 2 for a confirm pass." (bpe/references/claim-check-protocol.md:37) and "`Previous findings:` is the validated block from pass 1 (confirm pass only)." (bpe/references/claim-check-protocol.md:39).
"## Plan Mode" ends with "On iteration 2, check every claim in the rewritten steps only." (bpe/references/claim-check-protocol.md:55).
The rule table gives `claim.unverified` to a claim that "needs something the checker cannot reach (a live model, the network, a credential)" (bpe/references/claim-check-protocol.md:82).
bpe/agents/claim-checker.md repeats the iteration line: "- `Iteration:` 1, or 2 for a confirm pass." (bpe/agents/claim-checker.md:37).
`grep -n "1, or 2 for a confirm" -r bpe/` prints 2 lines, those two.

```text
1. RED: Write the wording tests first:
   - Modify tests/test_claim_checks.py:
     - Test that "## Dispatch Fields" says `Iteration:` is 1, 2, or 3, and that a confirm sent with SendMessage may give `Previous findings:` as a pointer to the agent's own earlier block while a cold dispatch carries the block in full
     - Test that "## Plan Mode" holds "open the cited line first", says a citation that does not show what the claim says is a `claim.false`, says the checker runs a quoted command and then its own search, and says a claim with no citation is searched for and is not reported as `claim.unverified`
     - Test that "## Plan Mode" says a confirm pass checks only the steps rewritten since the pass before it
     - Test that no line under bpe/ holds "1, or 2 for a confirm"

2. Document the checker's rules:
   - Modify bpe/references/claim-check-protocol.md:
     - "## Dispatch Fields": change the `Iteration:` line to "is 1, or 2 or 3 for a confirm pass"; change the `Previous findings:` line to say it is the validated block of the pass before, in full on a cold dispatch, and that on a SendMessage confirm it may read `your iteration N block`
     - "## Plan Mode": after the sentence that tells the checker to list and verify every claim, add: for a claim that carries a `path:line`, open the cited line first, and report a `claim.false` when the code there does not show what the claim says, with the cited line as `file` and `line`; for a claim that carries a command, run that command, compare the count, and then run a search of your own, because the drafter's pattern can miss what the drafter missed; a claim with no citation is searched for like any other and is never reported as `claim.unverified` for lacking one
     - Replace "On iteration 2, check every claim in the rewritten steps only." with a sentence that says a confirm pass (iteration 2 or 3) checks every claim in the steps `Rewritten steps:` names, and nothing else

3. GREEN: Make the tests pass:
   - Modify bpe/agents/claim-checker.md, "## Inputs": change the iteration line to "- `Iteration:` 1, or 2 or 3 for a confirm pass."
   - Add "1, or 2 for a confirm" to tests/retired-phrases.txt

4. RED: Add integration tests:
   - Extend `test_dispatch_fields_names_each_field` only if a field name changed (none does); otherwise confirm it still passes

5. GREEN: Wire up integration minimally:
   - No further change

6. REFACTOR: none expected

7. Update documentation:
   - none beyond the protocol; the plan skill's own text changes in Section 3

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

## Section 3: Plan Skill

**Tools:**
- Skills: plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** plan-skill

### Step 1: Read a Spec Slice in Place of the Whole Spec

**NOTE**: bpe/skills/plan/SKILL.md ends with the line "The spec is in the file called @spec.md" (bpe/skills/plan/SKILL.md:385), and the `@` makes Claude Code load the whole file.
"## What to Plan" runs `check-artifacts.py spec.md` first and stops on exit 1 (bpe/skills/plan/SKILL.md:214-215), then routes on whether Goals has a Feature Status table (bpe/skills/plan/SKILL.md:217-220).
"## Honor the Spec's Fences" tells the skill to read `## Invariants`, `## Non-goals`, and the `**Deferred:**` list (bpe/skills/plan/SKILL.md:224-230), and "## Tool discovery" and "## Per-section Tools block" tell it to read `## Available tooling` (bpe/skills/plan/SKILL.md:238, bpe/skills/plan/SKILL.md:270).
`grep -n "@spec.md" bpe/skills/plan/SKILL.md` prints 1 line.
"### Caching results to spec.md" writes the whole spec to a scratch file (bpe/skills/plan/SKILL.md:262); that write still needs the whole file on disk, which a `cp` gives without a read into context.
"## Claims Pass" restates that write as "the whole spec to `<scratch-dir>/spec.md`" (bpe/skills/plan/SKILL.md:346); `grep -n "the whole spec" bpe/skills/plan/SKILL.md` prints 2 lines, 262 and 346.
Tool discovery Pass 2 needs a section the slice leaves out: its sample prompt reads "spec.md's Project overview" (bpe/skills/plan/SKILL.md:246), and the skill is told to "Inline the Project overview text (or a one-paragraph digest) in the dispatch" (bpe/skills/plan/SKILL.md:248).
`--slice` is built in Section 1, Step 1, and prints no `## Project overview`.

```text
1. RED: Write the wording tests first:
   - Modify tests/test_claim_checks.py (beside the other plan skill tests):
     - Test that bpe/skills/plan/SKILL.md holds no "@spec.md"
     - Test that "## What to Plan" holds `check-artifacts.py spec.md --slice` and the phrase "never the whole spec"
     - Test that "## What to Plan" says the item's name is found before the slice is read, from the arguments or from the script's output
     - Test that "### Caching results to spec.md" builds the scratch spec from a copy (`cp spec.md`) and an edit, and does not tell the skill to read spec.md
     - Test that the skill holds no "the whole spec to"
     - Test that "## Tool discovery" names the `sed` command that prints the Project overview section

2. Document the read rule in the skill:
   - Modify bpe/skills/plan/SKILL.md, "## What to Plan":
     - Keep the `check-artifacts.py spec.md` run and its exit 1 stop
     - Add: to find the items, run `grep -n "Planned (" spec.md | grep -o "Planned ([^)]*)" | sort | uniq -c`, which lists each item with its sentence count, and read the `**Upcoming:**` list with `grep -n -A12 "^\*\*Upcoming:\*\*" spec.md`
     - Add: then run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py spec.md --slice "<item>"` and read its output; that output is the spec for this run, and the skill reads never the whole spec
     - Add: on a spec with no Feature Status table, run `--slice ""` for the fences and the tooling, find the section or package the user names with `grep -n "^## \|^### " spec.md`, and read only that line range
     - Reword the four route bullets so they read from the slice and the two greps, and keep each route's outcome as it is

3. GREEN: Make the tests pass:
   - Delete the last line of the file, "The spec is in the file called @spec.md", and the blank line before it
   - In "## Honor the Spec's Fences", "## Tool discovery" Pass 1, and "## Per-section Tools block", change "read spec.md's ..." to say the section is in the slice
   - In "### Caching results to spec.md", change "Write the whole spec with the new section to `<scratch-dir>/spec.md`" to: copy spec.md to `<scratch-dir>/spec.md` with `cp`, then add the section to the copy with an edit
   - In "## Claims Pass", in the sentence that starts "On a yes, correct the spec the way" (bpe/skills/plan/SKILL.md:346), change the parenthetical's "the whole spec to `<scratch-dir>/spec.md`" to "a `cp` of spec.md to `<scratch-dir>/spec.md` and an edit of the copy"
   - In "## Tool discovery", Pass 2: change "Inline the Project overview text (or a one-paragraph digest) in the dispatch alongside the question" to say the skill gets the overview with `sed -n '/^## Project overview$/,/^## /p' spec.md`, the one read of the spec outside the slice, and inlines that text; Pass 2 runs only when `## External tool candidates` is empty

4. RED: Add integration tests:
   - In tests/test_spec_writes.py, confirm the plan skill still passes the existing checks for its spec write (the scratch path, `check-artifacts.py`, and "Writing spec.md"); adjust no assertion unless the new `cp` wording breaks one, and then only to accept the `cp` form

5. GREEN: Wire up integration minimally:
   - No further change

6. REFACTOR: Read the skill from "## What to Plan" to the end of "## Claims Pass" once and remove any sentence that still tells the skill to open or write out the whole of spec.md itself

7. Update documentation:
   - bpe/README.md, the `/bpe:plan` row (bpe/README.md:15): add that the skill reads a slice of the spec that `check-artifacts.py --slice` prints
   - CLAUDE.md, "### The Artifacts the Skills Pass Between Each Other": add one sentence saying `/bpe:plan` reads the spec through `check-artifacts.py --slice` and never loads the whole file

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 2: Dispatch the Readers and Draft From Evidence

**NOTE**: The plan skill has no section that tells the drafter to read code before it writes a step: `grep -n -i "read the code\|evidence file\|code-reader" bpe/skills/plan/SKILL.md` prints 0 lines.
"## Claims Pass" holds two "While drafting" bullets, the contract grep and the section's own rules (bpe/skills/plan/SKILL.md:335-338).
`test_plan_skill_has_the_claims_pass_between_batch_boundaries_and_output_format` requires the heading order Batch Boundaries, Claims Pass, Output Format (tests/test_claim_checks.py:181-185).
"## Output Format" says to draft the plan as `plan.md` inside a `mktemp -d` directory outside the repo (bpe/skills/plan/SKILL.md:364).
The frontmatter description must keep the phrases "before plan.md is written" and "existing code" (tests/test_claim_checks.py:219-224).
The reader's fields, its evidence file format, and the retry rule are in "## The Code Reader" of the protocol, written in Section 2, Step 1.

```text
1. RED: Write the wording tests first:
   - Modify tests/test_claim_checks.py:
     - Test that the plan skill's level-2 headings hold "Code Evidence", after "Batch Boundaries" and before "Claims Pass"
     - Test that "## Code Evidence" names `bpe:code-reader`, `Section:`, `Scope:`, `Evidence file:`, `goal-state.py tree`, and the protocol path `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md`
     - Test that "## Code Evidence" holds "every section", "at once", "one section at a time", and "`Need:`"
     - Test that "## Code Evidence" says the skill itself reads source only for a lookup of a few lines
     - Test that "## Code Evidence" points at "## Evidence" in the protocol and does not restate the list "only", "every", "the one", "no other"
     - Test that the frontmatter description names the reader and still holds "before plan.md is written" and "existing code"

2. Document the section in the skill:
   - Modify bpe/skills/plan/SKILL.md: add "## Code Evidence" between "## Batch Boundaries" and "## Claims Pass", one sentence per line:
     - A plan claim rests on a quote from the code, and "## Evidence" in `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md` holds the rules; "## The Code Reader" there holds the reader's fields, its evidence file, and what to do when a reader fails.
     - Outline first: from the slice, write the plan's section headings and, under each, the Planned sentences (or the spec text) it covers, to `<scratch-dir>/outline.md`.
     - Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree`, then dispatch one `bpe:code-reader` for every section, all in one message so they run at once, each with `Section:`, `Scope:`, and `Evidence file: <scratch-dir>/evidence/<n>.md` and nothing else; run the tree check again when the last one returns.
     - Every section gets a reader, a section that only creates new files included; the skill does not judge whether code exists.
     - Pass no `model` to the Agent tool: the agent's frontmatter sets it.
     - Draft one section at a time: read that section's evidence file, write that section's steps, then go to the next.
     - Each claim in a step carries its evidence as "## Evidence" says, copied from the evidence file.
     - When a step needs a quote the file lacks, send that section's reader a follow-up with `Need:`; the skill itself reads source only for a lookup of a few lines.
     - Keep each reader's "## CLAUDE.md" list for the end of the run.

3. GREEN: Make the tests pass:
   - Change the frontmatter `description:` to: "Transform spec.md into an implementation roadmap (plan.md + todo.md) of TDD Feature steps and non-TDD Task steps; a reader agent quotes the existing code each section touches, and a cold agent checks each claim a step makes about existing code before plan.md is written"
   - In "## Claims Pass", keep the two "While drafting" bullets and add a third that points at "## Code Evidence"

4. RED: Add integration tests:
   - In tests/test_claim_checks.py, test that the Feature template's NOTE line in the plan skill reads "**NOTE**: [What the existing code does, each sentence with its `path:line`; see Code Evidence]" and the Task template's reads "**NOTE**: [Optional context, cited the same way]"

5. GREEN: Wire up integration minimally:
   - Change the two template NOTE lines in bpe/skills/plan/SKILL.md (the one under "### Feature template" and the one under "### Task template") to those texts
   - In "## Output Format", add to the list of what the draft holds: the evidence each claim carries

6. REFACTOR: Read "## Code Evidence" against "## The Code Reader" in the protocol and delete from the skill any rule the protocol already states

7. Update documentation:
   - README.md and bpe/README.md: in the text that describes `/bpe:plan`, add that it dispatches `bpe:code-reader` per section before drafting
   - CLAUDE.md, "### The Artifacts the Skills Pass Between Each Other": change the sentence about `/bpe:plan` drafting in a scratch directory to say it first has `bpe:code-reader` quote the code each section touches, then drafts from those quotes and runs the claims pass

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 3: Rewrite From Quotes and Run Review, Confirm, Confirm

**NOTE**: "## Claims Pass" says "Each `block`: rewrite the step from the finding's evidence." (bpe/skills/plan/SKILL.md:344).
The confirm paragraph sends `Iteration: 2` "for one confirm pass" and ends "A plan takes two checker dispatches at most and never loops on its own." (bpe/skills/plan/SKILL.md:352-354).
After the confirm pass the skill shows the user each claim that is still false, one at a time (bpe/skills/plan/SKILL.md:356).
The `Check first:` text is at bpe/skills/plan/SKILL.md:350, as "a first sub-step".
`test_plan_claims_pass_caps_dispatches_and_has_no_skip_flag` asserts "two checker dispatches at most" (tests/test_claim_checks.py:208), and `test_plan_confirm_pass_carries_mode_and_draft` reads the line that starts "Confirm:" and asserts "Iteration: 2" (tests/test_claim_checks.py:291-296).
`git grep -n "two checker dispatches" -- bpe tests README.md CLAUDE.md` prints 2 lines: the skill line and the test line.
The only README sentence about the claims pass is in the `/bpe:plan` row of bpe/README.md: "Checks the draft's claims about existing code before `plan.md` is written, with a `Check first:` sub-step for a claim nobody could verify." (bpe/README.md:15); README.md's `/bpe:plan` row does not mention the check (README.md:16).

```text
1. RED: Write the wording tests first:
   - Modify tests/test_claim_checks.py:
     - Change `test_plan_claims_pass_caps_dispatches_and_has_no_skip_flag` to assert "three checker dispatches at most" and "review, confirm, confirm"
     - Change `test_plan_confirm_pass_carries_mode_and_draft` to also assert "Iteration: 3" appears in "## Claims Pass"
     - Test that "## Claims Pass" says a step a `block` names is rewritten only after the reader has quoted the code at the finding and whatever the new approach leans on
     - Test that "## Claims Pass" says a claim still false after the last confirm gets the corrected sentence and the `Check first:` sub-step, is listed in the closing message, and is put to the user only when the correction changes what the step builds
     - Test that "## Claims Pass" says the `Check first:` sub-step is numbered `0.`
     - Test that the skill holds neither "two checker dispatches" nor "rewrite the step from the finding's evidence"

2. Document the rounds in the skill:
   - Modify bpe/skills/plan/SKILL.md, "## Claims Pass":
     - Replace "Each `block`: rewrite the step from the finding's evidence." with: each `block`: send that section's reader a follow-up (`Need:` the code at the finding's `file` and `line`, and whatever the corrected step will lean on), read what it appends, and then rewrite the step; a rewrite carries evidence like any drafted step
     - In the `info` paragraph, change "the step gets a first sub-step with this text" to "the step gets a sub-step numbered `0.`, above sub-step 1, with this text"
     - Replace the confirm paragraph with: Confirm: when a pass led to a rewritten step, send the same agent `Mode: plan`, `Draft: <absolute path>`, `Iteration: 2` (or `Iteration: 3` after the second pass), `Rewritten steps:` (only the steps rewritten since the pass before), and `Previous findings:`, with the tree check around it. With no rewritten step there is no further pass. The rounds are review, confirm, confirm: a plan takes three checker dispatches at most and never loops on its own.
     - Replace the "After the confirm pass" paragraph with: after the last confirm, a claim that is still false gets its sentence corrected to what the finding's `observed` text shows, and the `Check first:` sub-step, and the closing message lists it; show the user the claim, one at a time, only when the correction changes what the step builds. Put each `info` from a confirm pass to the user as in pass 1.
     - Closing message: add the count of readers dispatched to the three counts it already names

3. GREEN: Make the tests pass:
   - Add "two checker dispatches at most" and "rewrite the step from the finding's evidence" to tests/retired-phrases.txt

4. RED: Add integration tests:
   - Run `uv run pytest tests/test_retired_phrases.py` and confirm no file under bpe/, README.md, or CLAUDE.md holds either phrase

5. GREEN: Wire up integration minimally:
   - Fix any hit the retired-phrases test reports, in the file that holds it

6. REFACTOR: Read "## Claims Pass" top to bottom and check that the pass count is stated once

7. Update documentation:
   - bpe/README.md, the `/bpe:plan` row (bpe/README.md:15): after the sentence "Checks the draft's claims about existing code before `plan.md` is written, with a `Check first:` sub-step for a claim nobody could verify.", add that the rounds are review, confirm, confirm, three checker dispatches at most
   - README.md: no change; its `/bpe:plan` row does not describe the check
   - CLAUDE.md: no sentence there states the claims pass's dispatch count (`grep -n "two checker" CLAUDE.md` prints 0 lines, and the one "confirm pass" hit, CLAUDE.md:144, is about the goal loop), so no change

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

## Section 4: CLAUDE.md Checks

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:agent-development
- MCPs: none
- Linters: none

**Batch:** claude-md

### Step 1: State the CLAUDE.md Write Rule and Fix the Archive Wording

**NOTE**: bpe/references/session-management.md has "## Writing spec.md" (bpe/references/session-management.md:237), which tests the old version with `git status --porcelain --ignored -- spec.md` and moves the new one with no question when that prints nothing (bpe/references/session-management.md:242-246), followed by "## Decisions File (decisions.md)" (bpe/references/session-management.md:255).
tests/test_spec_writes.py cuts the "Writing spec.md" section at the next `## ` heading (tests/test_spec_writes.py:49).
Under "## Plan Archives" the file still says "It lists every notes entry with where it went beside the diff." (bpe/references/session-management.md:229), "its notes entries still go through the diff" (bpe/references/session-management.md:230), and "so no diff places the notes entries" (bpe/references/session-management.md:233); under the Roadmap section it says the fold-in "waits for the user's confirmation" (bpe/references/session-management.md:406).
The plan skill's archive step 4 already says "beside the change summary" (bpe/skills/plan/SKILL.md:37).
`git grep -n "beside the diff\|go through the diff\|waits for the user's confirmation\|no diff places" -- bpe tests README.md CLAUDE.md` prints 4 lines, all in session-management.md.

```text
1. RED: Write the wording tests first:
   - Modify tests/test_spec_writes.py:
     - Test that bpe/references/session-management.md has exactly one "## Writing CLAUDE.md" heading, directly after the "Writing spec.md" section and before "## Decisions File (decisions.md)"
     - Test that the section holds `git status --porcelain --ignored --`, "no question", "asks one yes/no", "the code is taken as the right side", and "every CLAUDE.md in the repo"
     - Test that the section says files under `.claude/rules/` are not covered
   - Modify tests/test_claim_checks.py:
     - Test that the "Plan Archives" section holds "beside the change summary" and none of "beside the diff", "go through the diff", and "no diff places"
     - Test that session-management.md does not hold "waits for the user's confirmation"

2. Document the rule:
   - Modify bpe/references/session-management.md: add "## Writing CLAUDE.md" after the "## Writing spec.md" section, one sentence per line:
     - The one statement of how a skill corrects a CLAUDE.md sentence that the code contradicts.
     - It covers every CLAUDE.md in the repo, the root file and one in any subdirectory (`git ls-files | grep -E '(^|/)CLAUDE\.md$'`), and no file under `.claude/rules/`.
     - CLAUDE.md describes the code, so the code is taken as the right side: the skill rewrites the sentence to what the quoted code shows, and changes nothing else in the file.
     - It runs `git status --porcelain --ignored -- <path>` first; when that exits 0 and prints nothing, git holds the file, and the skill edits it with no question; otherwise it shows the change and asks one yes/no.
     - It names each rewritten sentence, with the `path:line` that contradicted it, in its closing message.
     - It makes the edit after its last agent dispatch, so the tree check around a dispatch never sees it.

3. GREEN: Make the tests pass:
   - In "## Plan Archives": change line 229's sentence to "It lists every notes entry with where it went beside the change summary."; change "its notes entries still go through the diff" to "its notes entries still go through the same spec write"; change "so no diff places the notes entries" to "so nothing places the notes entries"
   - In the Roadmap section: change "and it waits for the user's confirmation" to "and it is written under \"## Writing spec.md\""
   - Add "its notes entries still go through the diff" and "it waits for the user's confirmation" to tests/retired-phrases.txt

4. RED: Add integration tests:
   - Run `uv run pytest tests/test_retired_phrases.py tests/test_agent_prompts.py` and confirm the tests that read "## Plan Archives" still pass

5. GREEN: Wire up integration minimally:
   - Fix any assertion in tests/test_agent_prompts.py that quoted one of the three changed sentences, by quoting the new sentence

6. REFACTOR: none expected

7. Update documentation:
   - CLAUDE.md, the `session-management.md` bullet under "### References Are the Source of Truth": add the CLAUDE.md write rule to what the file holds

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 2: Fix CLAUDE.md at Plan Time and Cover It in the Archive Check

**NOTE**: "## The Archive Check" in bpe/references/claim-check-protocol.md names the entries to check, sets `Bullets:` to `none` and `Iteration:` to 1 (bpe/references/claim-check-protocol.md:188-191), and says what the skill does with each `block` and `info` (bpe/references/claim-check-protocol.md:193-199).
The changed files come from `git diff --name-only $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)`, and when `base` exits 1 only the first group of entries is checked (bpe/references/claim-check-protocol.md:185-186).
The rule table has five rules (bpe/references/claim-check-protocol.md:76-82), and `test_rules_and_severity_names_each_rule_and_the_no_warn_sentence` lists them (tests/test_claim_checks.py:60-65).
`test_dispatch_fields_names_each_field` lists eight fields (tests/test_claim_checks.py:95-108).
The plan skill's archive check paragraph dispatches with the fields `Mode: spec`, `Spec:`, `Entries:`, `Bullets: none`, and `Iteration: 1`, "and nothing else" (bpe/skills/plan/SKILL.md:46), and step 4 writes the spec and then deletes the plan files (bpe/skills/plan/SKILL.md:38).
bpe/agents/claim-checker.md lists the inputs at bpe/agents/claim-checker.md:30-38.
The CLAUDE.md write rule is "## Writing CLAUDE.md" in session-management.md, written in Step 1 of this section, and the reader's "## CLAUDE.md" list is defined in Section 2, Step 1.

```text
1. RED: Write the wording tests first:
   - Modify tests/test_claim_checks.py:
     - Add `claim.doc-drift` to the rules `test_rules_and_severity_names_each_rule_and_the_no_warn_sentence` checks, and `Docs:` to the fields `test_dispatch_fields_names_each_field` checks
     - Test that "## The Archive Check" holds "`Docs:`", "`claim.doc-drift`", "Writing CLAUDE.md", and a sentence saying that when `base` exits 1 every paragraph of each CLAUDE.md is compared
     - Test that the plan skill's Archive routine names `Docs:` and "Writing CLAUDE.md", and says the CLAUDE.md edits come after the spec write
     - Test that the plan skill's "## Claims Pass" names "Writing CLAUDE.md" and says the edit is made after the last checker dispatch and before the draft is moved to the repo root
     - Test that bpe/agents/claim-checker.md names `Docs:` in "## Inputs"

2. Document the check in the protocol:
   - Modify bpe/references/claim-check-protocol.md:
     - "## Dispatch Fields": add "- `Docs:` is a comma-separated list of CLAUDE.md paths, or `none` (mode spec, the archive check only)."
     - "## Spec Mode": add that for each file `Docs:` names, the checker compares each paragraph that names a file the branch changed, or a directory above one, against the code, and reports a sentence the code contradicts
     - "## Rules and Severity": add the row `claim.doc-drift`, `block`, "A CLAUDE.md sentence does not match the code (mode spec, with `Docs:`)."
     - "## The Archive Check", under "The fields": `Docs:` is the output of `git ls-files | grep -E '(^|/)CLAUDE\.md$'` joined with commas, or `none` when it prints nothing; the changed files are those of the same `git diff --name-only` the second group of entries uses; when `base` exits 1 every paragraph of each named file is compared
     - "## The Archive Check", under "What the skill does with the block": each `block` with rule `claim.doc-drift` is not a question; the skill rewrites the sentence as "## Writing CLAUDE.md" in `session-management.md` says, after the spec is written, and lists it

3. GREEN: Make the tests pass:
   - Modify bpe/agents/claim-checker.md, "## Inputs": add `Docs:` to the mode spec line
   - Modify bpe/skills/plan/SKILL.md, the paragraph "**The archive check.**": add `Docs:` to the dispatch fields; add that a `claim.doc-drift` block is handled as "## The Archive Check" says, after the spec write of step 4 and before the plan files are deleted
   - Modify bpe/skills/plan/SKILL.md, "## Claims Pass": add a paragraph before "Closing message": after the last checker dispatch and before the draft is moved, for each sentence in a reader's "## CLAUDE.md" list, and each `claim.false` whose false sentence the draft took from a CLAUDE.md, rewrite the CLAUDE.md sentence as "## Writing CLAUDE.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says; the closing message names each one

4. RED: Add integration tests:
   - Extend `test_the_archive_routine_dispatches_the_checker_in_spec_mode_over_the_branch_base` with the needle "Docs:"

5. GREEN: Wire up integration minimally:
   - Modify bpe/references/session-management.md, "## Plan Archives", routine step 4: add that the check also covers CLAUDE.md and points at "## Writing CLAUDE.md"

6. REFACTOR: Check that the selection rule for CLAUDE.md paragraphs (names a changed file or a directory above one) is stated once, in the protocol's "## Spec Mode"

7. Update documentation:
   - README.md and bpe/README.md, the `bpe:claim-checker` rows: add that the archive check also compares CLAUDE.md
   - CLAUDE.md, the paragraph on `/bpe:plan --archive` (CLAUDE.md:119): add that the archive check also compares CLAUDE.md paragraphs that name a changed file and rewrites a sentence the code contradicts

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 3: Check CLAUDE.md in the Final Sweep

**NOTE**: "## Final Sweep" in bpe/references/validator-protocol.md says "At pass 1 `bpe:final-validator` does three things beyond a per-batch review:" (bpe/references/validator-protocol.md:539), lists them as items 1 to 3, and closes with "the three tasks above run at pass 1 only" (bpe/references/validator-protocol.md:552).
bpe/agents/final-validator.md lists five differences from `bpe:validator`; items 4 and 5 point at "task 1" and "tasks 2 and 3" of the protocol's "## Final Sweep" (bpe/agents/final-validator.md:33, bpe/agents/final-validator.md:35), and item 1 says the agent already runs the branch diff with `--name-only` (bpe/agents/final-validator.md:27).
`git grep -n "three things beyond\|three tasks above" -- bpe tests README.md CLAUDE.md` prints 2 lines, both in validator-protocol.md.
A `warn` from the sweep goes to the sweep's fix pass, and its fixes land in the commit "Apply final sweep fixes" (CLAUDE.md, "### The Goal Loop").

```text
1. RED: Write the wording tests first:
   - Modify tests/test_agent_prompts.py (beside `final_sweep_section`, tests/test_agent_prompts.py:1034):
     - Test that the "Final Sweep" section says the validator does four things beyond a per-batch review and that "the four tasks above run at pass 1 only"
     - Test that the section's fourth task names "CLAUDE.md", "`doc.claude-md`", "`warn`", and "a file the branch changed or a directory above one"
     - Test that the fourth task says the finding carries evidence (the CLAUDE.md line and the `path:line` that contradicts it) and that files under `.claude/rules/` are not read for it
     - Test that bpe/agents/final-validator.md has a sixth difference that names CLAUDE.md and "task 4"
     - Test that validator-protocol.md holds neither "three things beyond" nor "three tasks above"

2. Document the task in the protocol:
   - Modify bpe/references/validator-protocol.md, "## Final Sweep":
     - Change "does three things beyond a per-batch review" to "does four things beyond a per-batch review"
     - Add item 4 after item 3: it reads each CLAUDE.md in the repo (the root file and one in any subdirectory, never a file under `.claude/rules/`) and, in each, every paragraph that names a file the branch changed or a directory above one; a sentence the code contradicts is a `warn` with rule `doc.claude-md`, `file` and `line` at the CLAUDE.md sentence, and evidence that quotes the `path:line` that contradicts it; the fix is to rewrite the sentence to what the code does
     - Change "the three tasks above run at pass 1 only" to "the four tasks above run at pass 1 only"

3. GREEN: Make the tests pass:
   - Modify bpe/agents/final-validator.md, "## Differences from bpe:validator": add item 6, "CLAUDE.md (iteration 1). Read the CLAUDE.md paragraphs that name a changed file and report each sentence the code contradicts: task 4 of the protocol's \"## Final Sweep\"."

4. RED: Add integration tests:
   - In tests/test_validate_findings.py, test that a block holding one `warn` with rule `doc.claude-md`, `file` "CLAUDE.md", a line, and command evidence exits 0 with `--batch sweep` when `tree` and `batch` are set

5. GREEN: Wire up integration minimally:
   - No script change is expected; if the test of sub-step 4 fails, read the failure, and record a deviation in .ai-sessions/notes.md before changing bpe/scripts/validate-findings.py

6. REFACTOR: none expected

7. Update documentation:
   - bpe/README.md, the `bpe:final-validator` row (bpe/README.md:38): add that the sweep also checks CLAUDE.md against the files the branch changed
   - README.md, the `bpe:final-validator` row (README.md:48): the same, in a few words
   - CLAUDE.md, "### The Goal Loop", the sentence that says what `final-validator` does in the sweep: add that it checks the CLAUDE.md paragraphs that name a changed file

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

## Section 5: Fixture and Release

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** release

### Step 1: Plant Two More Claims in the Claims Fixture

**NOTE**: tests/fixtures/claims/plan-claims/ holds `plan.md` (one section, three task steps), `setup-docs.patch`, and `key.json` with three expected items and one forbidden item whose file is `tally/ledger.py` with no line, so it covers that whole file (tests/fixtures/claims/plan-claims/key.json).
`fixture_repo.build_base_repo` commits the base project and then each patch named in the key's `setup` list, one commit each (tests/eval/fixture_repo.py:158-163).
tests/test_claim_fixture.py pins `EXPECTED_IDS` (tests/test_claim_fixture.py:21), four `CLAIM_SENTENCES` (tests/test_claim_fixture.py:22-27), `key["setup"] == ["setup-docs.patch"]` (tests/test_claim_fixture.py:72), and a commit count of "2" (tests/test_claim_fixture.py:112).
The scorer matches a finding to a key item in the same file within 3 lines (tests/eval/score_findings.py:54), so each planted claim needs a file of its own: the three in use are tests/test_tally.py, tally/__main__.py, and docs/exit-codes.md.
The base README.md says at line 5 "Usage: `python -m tally FILE`. That is the whole interface: it takes no options." (tests/fixtures/seeded/base/README.md:5).
The base tally/cli.py prints the total with `print(f"total: {total(rows)}")`, to stdout (tests/fixtures/seeded/base/tally/cli.py, the last statement of `main` before `return EXIT_OK`).
The base project has no CLAUDE.md: `find tests/fixtures/seeded/base -name CLAUDE.md` prints 0 lines.

```text
1. RED: Write the fixture tests first:
   - Modify tests/test_claim_fixture.py:
     - Change `EXPECTED_IDS` to add "claude-md-claim" and "bad-citation", and rename the two tests whose names say "three" to say "five"
     - Add to `CLAIM_SENTENCES`: "`main` in `tally/cli.py` prints the total to stderr, so the summary line can go to stdout." and "`README.md` documents a `--verbose` option (README.md:5), so the flag needs no README change."
     - Change the setup assertion to `["setup-docs.patch", "setup-claude-md.patch"]`, the commit count to "3", and add an assertion that the built repo holds a CLAUDE.md whose text includes "prints the total to stderr"
     - The existing tests that every expected probe fails, that every expected line exists, and that the forbidden probe passes then cover the two new items with no further change

2. Document the fixture:
   - Modify tests/fixtures/claims/README.md: say the fixture holds four files and makes six claims, five of them planted as wrong; add `setup-claude-md.patch` to the file list (it adds a CLAUDE.md whose one sentence about stdout and stderr is wrong, as a third commit); add two rows to the table, `claude-md-claim` (the draft repeats the CLAUDE.md sentence that the total goes to stderr; `tally/cli.py` prints it to stdout; key location tally/cli.py at the `print` line) and `bad-citation` (the draft cites README.md:5 for a `--verbose` option; that line says the command takes no options; key location README.md:5); change "Each planted claim sits in a file of its own" to stay true for five

3. GREEN: Build the fixture:
   - Create tests/fixtures/claims/plan-claims/setup-claude-md.patch: a git patch that adds CLAUDE.md at the repo root with a title line, a blank line, and the sentence "tally prints the total to stderr, so stdout stays free for other output." (build it in a scratch copy of the base with `git diff --cached` so its header matches the form of setup-docs.patch)
   - Modify tests/fixtures/claims/plan-claims/plan.md: add "### Step 4: Print a Summary Line (task)" in the Task template shape of Step 3, whose Scope holds the two sentences of `CLAIM_SENTENCES` word for word, artifacts tally/cli.py, and a Verify line `python3 -m tally --help`
   - Modify tests/fixtures/claims/plan-claims/key.json: add "setup-claude-md.patch" to `setup`; add an expected item `claude-md-claim` (severity block, file tally/cli.py, line the number `grep -n 'print(f"total' tests/fixtures/seeded/base/tally/cli.py` prints, scope instance, sites empty, probe `printf 'a,1\n' > probe.csv && python3 -m tally probe.csv 2>&1 >/dev/null | grep -q 'total'`); add an expected item `bad-citation` (severity block, file README.md, line 5, scope instance, sites empty, probe `grep -q -- '--verbose' README.md`)

4. RED: Add integration tests:
   - In tests/test_run_claim_eval.py, run the existing dry-run test and the fake-claude tests; where a canned block or a count of expected items is pinned to three, change it to five

5. GREEN: Wire up integration minimally:
   - Run `uv run python tests/eval/run_claim_eval.py --dry-run` and confirm it exits 0 and names the fixture

6. REFACTOR: none expected

7. Update documentation:
   - CLAUDE.md, "### Tests and the Validator Eval": change the sentence about `tests/fixtures/claims/plan-claims/` to say the seeded draft plan holds five planted claims, one of them copied from a wrong CLAUDE.md sentence and one with a citation that does not support it
   - Do not change the dated sentences about live eval runs; no live run happens in this step

8. Verify meaningful test coverage of YOUR application logic and run the project's verification command (the one /bpe:goal resolves)
```

### Step 2: Bump the Version and Sweep the Docs (task)

**NOTE**: bpe/.claude-plugin/plugin.json holds `"version": "0.7.15"` (bpe/.claude-plugin/plugin.json:3), and `git grep -n "0\.7\.15" -- ':!spec.md' ':!.ai-sessions'` prints 3 lines: that one and two dated eval sentences in CLAUDE.md that name research notes and stay as they are (CLAUDE.md:76, CLAUDE.md:78).
The `install-check` hook compares the marketplace checkout's version with the installed copy's, so the bump is what makes an installed 0.7.15 warn.

```text
1. Scope:
   - Artifact(s): bpe/.claude-plugin/plugin.json, README.md, bpe/README.md, CLAUDE.md
   - Desired end state: the plugin version is 0.7.16, and no file under bpe/, README.md, or CLAUDE.md describes the claims pass, the plan skill, the agents, or the final sweep as they were before this plan.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: git grep, claude plugin validate, just

3. Do the work:
   - In bpe/.claude-plugin/plugin.json, change the version to 0.7.16
   - Run `git grep -n -i "claim-checker\|claims pass\|code-reader" -- README.md bpe/README.md CLAUDE.md` and read each hit: fix any sentence that still says the plan has no reader, that the checker runs twice at most, or that lists the agents without `code-reader`
   - Run `git grep -n "five agents\|five agent files\|the subagents" -- README.md bpe/README.md CLAUDE.md` and correct any count of agents
   - In CLAUDE.md, "### Model Tiers", confirm the sentence about which agents ship `opus` names `claim-checker` and `code-reader`
   - Leave the two dated eval sentences in CLAUDE.md and every file under .ai-sessions/ unchanged

4. Verify:
   - just check && claude plugin validate ./bpe

5. Document:
   - none
```

## After the Loop

These need the owner and are not plan steps.

- Run `just claim-eval` on opus against the five-claim fixture and record the result in `.ai-sessions/research/`, then update the dated claim eval sentence in CLAUDE.md.
- Run `/bpe:plan --archive` on the installed 0.7.15, then update the installed plugin to 0.7.16.
- The reader has no eval: its measure is the claim checker's pass 1 block count on the next real plan (the bartleby run that led to #95 had 8 blocks in 33 steps).

## Implementation Guidelines

- Every file under `bpe/` and every committed Markdown file: one sentence per line, no em-dash or en-dash, straight quotes, Title Case headings.
- Python follows the `python:python` skill: strict types, docstrings on every function, tests written first, argparse flags with help text that explains, and no single-letter variable names anywhere.
- A rule is stated once, in its reference file, and skills and agents point at it: the evidence rules and the reader's contract live in `claim-check-protocol.md`, and the CLAUDE.md write rule in `session-management.md`.
- Agent files hold the role, the invariants, the inputs, and the report formats; procedure goes in the protocol.
- No step edits spec.md, and no step adds a dependency.
- A step that retires wording adds its phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step.
- A step that finds one of its NOTE facts false checks the code, builds against what the code does, and records a deviation in `.ai-sessions/notes.md`.
- A line number in a NOTE is where the code was when this plan was written; an earlier step may have moved it, so find the symbol or the quoted text.
- No step runs `just validator-eval`, `just claim-eval`, or `just loop-eval` without `--dry-run`; they call a model.

## Success Metrics

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `check-artifacts.py spec.md --slice "<item>"` prints the fences, the tooling, the status table, the rules, and only the entries that carry that item's Planned sentences, and exits 1 on a failing spec or an unknown item.
- `validate-findings.py` exits 0 on a valid block with or without its code fence.
- `bpe/agents/code-reader.md` exists, ships `opus`, and has no Write or Edit tool; the protocol holds its fields, its evidence file format, and the evidence rules.
- `bpe/skills/plan/SKILL.md` holds no `@spec.md`, dispatches a reader for every section before drafting, and runs review, confirm, confirm with three checker dispatches at most.
- `session-management.md` holds "## Writing CLAUDE.md", and the plan skill, the archive check, and the final sweep each use it or report against it.
- The claims fixture has five planted claims and its dry run exits 0.
- `bpe/.claude-plugin/plugin.json` reads 0.7.16.
