# Plan: bpe 0.7.7, the Cleanup Release

Implements the `**Upcoming:**` item `0.7.7 cleanup` in spec.md: its thirteen `Planned (0.7.7 cleanup):` sentences in the Spec Authoring, Planning, Goal Loop, Run Report, Setup and Model Profiles, and Validator Eval entries.
The detail behind them is in issues #64 (with its 2026-12-08 decision comment) and #71 (items 10 to 16 in its comments; items 1 to 9 are closed).
Everything else in Goals is built and out of scope.
#68, #65, and #17 are on `**Deferred:**`, and no step builds any part of them: no acceptance-case list, no `Probes:` line, no script that enforces a playbook rule beyond the two `goal-state.py` changes in Section 3, no review renderer.
The spec's fences hold for every step: no step adds a dependency, writes outside the `paths:` Invariant, edits spec.md, or parks an open bug.

The release this plan produces is 0.7.7, a patch bump to `bpe/.claude-plugin/plugin.json`.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed plugin (0.7.6; check with `claude plugin list`), never `--plugin-dir ./bpe`.
Section 1 edits skill frontmatter and removes a hook, and Section 3 edits the playbook; with the installed copy loaded, those edits change the repo and not the loop that is running.
The new loop is exercised after the run, by `just loop-eval` (see "After the Loop").

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

todo.md has one checkbox per step, rendered by `python3 bpe/scripts/render-artifact.py todo --output todo.md`.

The plan sanctions no write outside the spec's `paths:` Invariant.
The scratch repos the tests and the harness build live under `tempfile` directories outside the repo.
Section 2 and Section 4 read the four saved loop-eval transcripts under `~/.claude/projects/-tmp-loop-eval-*` (listed in `.ai-sessions/research/loop-eval-0.7.6.md`) to copy entry shapes into test data; they read only, and the test data they write is trimmed to the fields the code reads, with no message bodies beyond the report text a test needs.

Decisions the owner made on 2026-12-10 while this plan was drafted:

- #71 item 12, the orchestrator bookkeeping: drop `append validator_ids` from the playbook; `goal-state.py check-block` records the block's `probes_dir` itself, which covers the sweep too; `goal-state.py show` reports the branch and exits 3 on `main` or `master`, and the playbook asks for `show` only on a context's first turn and after `/clear` or a compaction; drop the delta check after a pass-3 fix, whose result is never read.
- #71 item 16, the four unrun loop paths: reach all four with new harness scenarios (`tree-violation`, `reportless`, `resume`, `sweep-fix`).
- #71 item 15, the linter in the validator eval: a new fourth fixture, `linter-use`, so the three existing fixtures, their patches, and the byte-identical builder test stay as they are.
- Live runs: both evals run after the loop (see "After the Loop").
- Model profiles are removed, not reworded: nothing in the plugin has ever applied one (the `profile-check` hook prints a note after the model is chosen, and no dispatch passes a profile's model), so the hook, the `bpe.local.md` schema, and the profile half of `/bpe:init` go, and the Recommended Tier Map stays as advice in `bpe/references/model-tiers.md`.
- The evals refuse a Fable model: an eval never spends Fable.

Evidence for #64 from this planning session: the session ran on `claude-fable-5-2` until `/bpe:plan` was invoked, and the installed `plan` skill's `model: opus` moved the turn to `claude-opus-5-5`, so the profile-check note fired against the already-switched model, as the issue describes.

## Current Status

- [ ] Section 1: Skill Models and the End of Profiles
- [ ] Section 2: Run Report Reads Headless Transcripts
- [ ] Section 3: Playbook Bookkeeping and the Headless Stop
- [ ] Section 4: Loop Harness Checks the Path It Claims
- [ ] Section 5: Four More Loop Paths
- [ ] Section 6: The Validator Eval: a Linter, and No Fable
- [ ] Section 7: The Loop Diagram
- [ ] Section 8: Docs and Release

Ordering: Section 2 comes before Section 4, because the harness reads verdicts and executor reports through `goal-run-report.py`'s functions, which see no report in a headless transcript today.
Section 3 changes the playbook before Sections 4 and 5, because the harness copies `bpe/` at run time and its "reached" checks assume the new bookkeeping (no delta check after a pass-3 fix).
Section 4 reworks the canned findings and the summary before Section 5 adds scenarios on top of them.
Section 8 writes the docs once everything they describe exists.

## Section 1: Skill Models and the End of Profiles

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:hook-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** skill-models

### Step 1: Drop the Opus Pin From the Five Spec-Shaping and Review Skills

**NOTE**: #64, decided on 2026-12-08: `apply-review`, `brainstorm`, `plan`, `retrofit`, and `review` lose their `model: opus` line and run on the session's model.
The ten skills pinned to `sonnet` keep their pin, and no agent frontmatter changes.
A skill's `model:` line switches the turn to that model whatever the session says, which is why the pin goes.

```text
1. RED: Write tests first in tests/test_skill_models.py (new; two ABOUTME lines; read each bpe/skills/<name>/SKILL.md frontmatter, the block between the first two "---" lines, with a small line parser, never pyyaml):
   - Test that apply-review, brainstorm, plan, retrofit, and review have no "model:" line in their frontmatter.
   - Test, parametrized over commit-message, execute-plan, gh-issue, goal, handoff, init, lessons, new-issue, session-summary, and wtf-wid, that each frontmatter has exactly "model: sonnet".
   - Test that the two lists above, together, are every directory under bpe/skills/, so a new skill must be placed in one of them.
   - Test that every file in bpe/agents/ has a "model:" line whose value is opus, sonnet, or haiku.

2. Document the rule:
   - bpe/README.md, the paragraph starting "Skills and agents ship with fixed `model:` tiers": five skills (apply-review, brainstorm, plan, retrofit, review) carry no model: line and run on the session's model; the other ten pin sonnet; the four agents pin opus or sonnet.

3. GREEN: Make the tests pass:
   - Delete the "model: opus" line from the frontmatter of bpe/skills/apply-review/SKILL.md, bpe/skills/brainstorm/SKILL.md, bpe/skills/plan/SKILL.md, bpe/skills/retrofit/SKILL.md, and bpe/skills/review/SKILL.md. Change nothing else in those files.

4. RED: Add integration tests:
   - Test that each of the five SKILL.md files still opens with "---", has a "name:" and "description:" line, and closes its frontmatter, so the deletion did not break the block (step 8 also runs `claude plugin validate ./bpe`).

5. GREEN: No further wiring; Claude Code reads the frontmatter at invocation.

6. REFACTOR: Share the frontmatter line parser with any existing helper in tests/test_agent_prompts.py if one exists; otherwise keep it local.

7. Update documentation:
   - CLAUDE.md "### Model Tiers": five skills (apply-review, brainstorm, plan, retrofit, review) ship no model: line and run on the session's model. Leave the profile sentences for Step 3.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_skill_models.py`, `claude plugin validate ./bpe`, then `just check`.
```

### Step 2: Remove the profile-check Hook (task)

**NOTE**: Decided on 2026-12-10: model profiles are removed.
The hook only checks that a `bpe.local.md` exists and injects text asking the session to print a note; it runs after Claude Code has chosen the turn's model and cannot change it.
`context-check` is the other hook in `hooks.json` and stays exactly as it is.

```text
1. Scope:
   - Artifact(s): bpe/hooks/profile-check.py (delete), bpe/hooks/profile-check.md (delete), tests/test_profile_check.py (delete), bpe/hooks/hooks.json, bpe/hooks/context-check.md (only where it names profile-check)
   - Desired end state: hooks.json registers only context-check, and no file under bpe/hooks/ or tests/ refers to profile-check.

2. Tooling:
   - Skills: plugin-dev:hook-development
   - MCPs: none
   - External: git rm, python3 -m json.tool, claude plugin validate, grep

3. Do the work:
   - git rm bpe/hooks/profile-check.py bpe/hooks/profile-check.md tests/test_profile_check.py.
   - bpe/hooks/hooks.json: remove the whole "UserPromptSubmit" entry, and rewrite "description" to describe context-check only.
   - grep -rn "profile-check\|profile_check" bpe/hooks tests and fix each hit (a test that lists the hooks, a sentence in context-check.md that says "alongside the profile-check registration").

4. Verify:
   - python3 -m json.tool bpe/hooks/hooks.json >/dev/null && test ! -e bpe/hooks/profile-check.py && ! grep -rn "profile-check" bpe/hooks tests && claude plugin validate ./bpe && just check

5. Document:
   - none here; Step 3 fixes the READMEs, CLAUDE.md, and the references.
```

### Step 3: Reduce /bpe:init to the Repo Half and Keep the Tier Map as Advice (task)

**NOTE**: `/bpe:init` loses its profile half and its argument, and runs what is today "## Step 3: Repo Pre-Flight" after the state report.
`bpe/references/model-profiles.md` is replaced by `bpe/references/model-tiers.md`, which holds only the dated Recommended Tier Map as a table: which model to choose with `/model` before which skill, and what each agent ships with.
Keep the newest dated entry's table and its reasons; drop its YAML block, the schema, the file locations, the lookup precedence, and the example.
Do not touch pyproject.toml: it is outside the `paths:` Invariant, so `pyyaml` stays listed though no test imports it after this step (see "After the Loop").
The retired-phrase guard scans bpe/, README.md, and CLAUDE.md, so every hit there is fixed in this step.

```text
1. Scope:
   - Artifact(s): bpe/skills/init/SKILL.md, bpe/references/model-profiles.md (git mv to bpe/references/model-tiers.md, then rewrite), tests/test_model_profiles.py (delete), tests/test_skill_models.py, bpe/README.md, README.md, CLAUDE.md, tests/retired-phrases.txt, and every other file under bpe/ that names a profile
   - Desired end state: no file under bpe/, README.md, or CLAUDE.md mentions bpe.local.md, BPE_PROFILE, profile-check, or model-profiles.md; /bpe:init does repo setup only; model-tiers.md is advice.

2. Tooling:
   - Skills: plugin-dev:skill-development, plugin-dev:plugin-structure
   - MCPs: none
   - External: git mv, git rm, grep, claude plugin validate, just

3. Do the work:
   - bpe/skills/init/SKILL.md: frontmatter description becomes "Fixes what /bpe:goal pre-flight refuses on, each write behind a confirmation."; delete the argument-hint line; delete "## Step 2: Model Profile" and every profile line of Step 1 (the two bpe.local.md tests, BPE_PROFILE, the profile reads, the re-run diff); renumber the repo pre-flight to Step 2; in "## Hard Rules" drop the profile rules and keep: never edit skill or agent frontmatter, never switch the session model or edit settings.json or settings.local.json, never commit, stage, or push, every write waits for a yes. Add one closing line: for which model to pick, see ${CLAUDE_PLUGIN_ROOT}/references/model-tiers.md.
   - git mv bpe/references/model-profiles.md bpe/references/model-tiers.md and rewrite it: title "# Model Tiers"; an opening paragraph (a model comes from a skill's or agent's frontmatter, or from the session for the five skills with no model: line; choose the session model with /model before invoking one of them; nothing in the plugin reads a per-user model setting); "## Shipped Tiers" (the five session-model skills, the ten sonnet skills, the agents' aliases); "## Recommended Tier Map" with the newest dated heading and its table, each row reworded as advice ("run /model <X> before /bpe:brainstorm"), and the sentence that a stale date is a defect. No YAML block.
   - git rm tests/test_model_profiles.py. In tests/test_skill_models.py add: model-tiers.md exists, has exactly one "## Recommended Tier Map" heading with at least one dated "### YYYY-MM-DD" heading under it, holds no "```yaml" fence, and every skill or agent name in a backticked table cell of the newest entry is a directory under bpe/skills/ or a file under bpe/agents/.
   - bpe/README.md: replace the "Model Profiles" material (from "Skills and agents ship with fixed `model:` tiers" through "The real settings file is user-local state and must not be committed.") with a short "Model Tiers" passage: where a model comes from, /model for the five skills, and a link to references/model-tiers.md; fix the /bpe:init row of the commands table.
   - README.md: fix the /bpe:init row and any sentence about profiles.
   - CLAUDE.md: "### Model Tiers" says a model comes only from frontmatter or the session and points at model-tiers.md; "### Layout Under `bpe/`" says hooks.json wires one hook; the references list names model-tiers.md; drop `.claude/*.local.md` profile wording only where it is about profiles (the gitignore line itself stays).
   - tests/retired-phrases.txt: add "bpe.local.md", "BPE_PROFILE", "profile-check", and "model-profiles.md".
   - grep -rn "bpe.local.md\|BPE_PROFILE\|profile-check\|model-profiles\|model profile\|active_profile" bpe README.md CLAUDE.md tests .github and fix every hit, including skill text that says a tier is "per the profile" and bpe/agents/cheap-research.md or any skill that mentions /bpe:init's Research group.

4. Verify:
   - ! grep -rn "bpe.local.md\|BPE_PROFILE\|profile-check\|model-profiles" bpe README.md CLAUDE.md tests/*.py && test -f bpe/references/model-tiers.md && uv run pytest -q tests/test_skill_models.py tests/test_retired_phrases.py && claude plugin validate ./bpe && just check

5. Document:
   - The files above are the documentation; spec.md's Setup and Model Profiles entry is corrected at the archive fold-in.
```

## Section 2: Run Report Reads Headless Transcripts

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** headless-report

### Step 1: Read Hand-Back Reports From Agent Tool Results

**NOTE**: #71 item 11.
`scan_parent_events` in `bpe/scripts/goal-run-report.py` reads a subagent's report only from a user entry holding `<agent-message from="<agentId>">`.
A headless transcript has none: an `Agent` call's report comes back as the call's `tool_result`, whose text holds the line `[Subagent hand-back]` followed by the report, and a `SendMessage` continuation's report comes back later as a `<task-notification>` user entry (Step 2).
Before writing tests, read the entry shapes from one saved transcript, for example `~/.claude/projects/-tmp-loop-eval-confined-dn303r-c-project/f8667824-cada-4c3d-affc-322e65198c49.jsonl` (lines near 107 and 133 hold Agent hand-backs), and find where the entry names the agent id (the same field `scan_parent` already uses to resolve a dispatch's agent id); record what you found in `.ai-sessions/implementation-notes.md`.
Keep the `<agent-message>` path working: interactive transcripts still use it.

```text
1. RED: Write tests first in tests/test_goal_run_report.py (extend RunBuilder with a method that writes an Agent tool_result in the headless shape: the hand-back preamble line, then the indented report text, with the agent id where the real entries carry it):
   - Test that a validator Agent dispatch whose report arrives only as a headless tool_result gives the batch the name in its findings block's "batch" field (for example "count"), not "batch-1".
   - Test that the report's findings block is parsed with the harness's indentation removed: a fenced findings block indented by the harness parses to the same object as the unindented block.
   - Test that a sweep finding reported only through a headless tool_result is counted by Found After Finalize (block and warn, deduplicated as today).
   - Test that an interactive transcript (agent-message frames) gives the same By Batch and Found After Finalize output as before, so both shapes are read.
   - Test that a tool_result without the hand-back line (an ordinary Bash result) adds no report.

2. Document the change:
   - Module docstring of bpe/scripts/goal-run-report.py, the paragraph that says a final report reaches the parent "as an <agent-message from=...> user entry": it reaches the parent as that frame in an interactive session, or, in a headless run, as the Agent call's tool_result after a "[Subagent hand-back]" line.
   - The scan_parent_events docstring: the same.

3. GREEN: Write minimal code to make the tests pass:
   - In scan_parent_events, for a user entry whose content is a list, read each tool_result block whose text holds "[Subagent hand-back]", take the agent id from the entry as the real transcripts carry it, strip the harness's indentation from the report text (textwrap.dedent on the part after the hand-back line), and append it to events.reports[agent_id].

4. RED: Add integration tests:
   - Run main() on a RunBuilder transcript in the headless shape with an implement, a validator pass, a finalize, and a sweep with one warn finding in a tmp_path git repo, and assert the By Batch row is named from the block and Found After Finalize lists the sweep finding.

5. GREEN: Wire the new reader into scan_parent_events only; final_findings, name_batches, find_commit, and sweep_findings already read events.reports.

6. REFACTOR: Put the hand-back marker and the dedent in one helper, hand_back_text(text) -> str | None, used by this step and Step 2.

7. Update documentation: docstrings only; bpe/README.md is updated in Section 8.

8. Verify meaningful test coverage, run `uv run pytest -q tests/test_goal_run_report.py`, run `python3 bpe/scripts/goal-run-report.py <the confined transcript above>` and check that its By Batch row is named `count`, then `just check`.
```

### Step 2: Read Continuation Reports From Task Notifications

**NOTE**: #71 item 11, the second shape.
A `SendMessage` continuation returns a launch acknowledgment at once; its report arrives later as a user entry whose string content starts `<task-notification>` and holds `<task-id>` (the agent id), `<status>`, `<summary>`, and `<result>` (the report).
Read the shape at lines near 175 and 233 of the confined transcript named in Step 1.
A task notification can fire more than once for one agent, so each one is a separate report, in order.

```text
1. RED: Write tests first in tests/test_goal_run_report.py (extend RunBuilder with a task-notification user entry):
   - Test that a Fix-Report delivered only by a task notification is stored under the task-id's agent id, so find_commit and the continuation kind read it.
   - Test that a Finalize-Report delivered only by a task notification gives find_commit the batch's commit SHA, so Found After Finalize attributes a sweep finding to that batch.
   - Test that a SendMessage continuation's kind is still taken from its summary first and that the notification's <summary> line ("Agent \"...\" finished") is not mistaken for a kind.
   - Test that two notifications for one task-id are two reports in order.
   - Test that a <task-notification> with no <result> element adds no report.

2. Document the change:
   - The same docstring paragraphs as Step 1: a continuation's report reaches a headless parent as a <task-notification> user entry, keyed by its <task-id>.

3. GREEN: Write minimal code to make the tests pass:
   - In scan_parent_events, for a user entry whose string content holds "<task-notification>", read <task-id> and <result> with one compiled regex each and append the result text to events.reports[task_id].

4. RED: Add integration tests:
   - Run main() on a headless RunBuilder transcript where implement is an Agent call, fix and finalize are SendMessage continuations with task-notification reports, and a sweep with one block finding follows; assert the batch row is named from the validator block, Passes is 2 for a block then clean, and Found After Finalize attributes the sweep finding to the batch commit.

5. GREEN: No further wiring; the readers of events.reports are unchanged.

6. REFACTOR: Keep both headless readers in one function, read_headless_reports(entry) -> list[tuple[str, str]], called from scan_parent_events.

7. Update documentation: docstrings only.

8. Verify meaningful test coverage, run `uv run pytest -q tests/test_goal_run_report.py`, run the report on each of the four saved transcripts and check that each By Batch row is named `count`, then `just check`.
```

## Section 3: Playbook Bookkeeping and the Headless Stop

**Tools:**
- Skills: python:python, plugin-dev:skill-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** bookkeeping

### Step 1: Report the Branch in goal-state.py show

**NOTE**: #71 item 12, decided: the turn-start branch check and the state read become one call.
`show` keeps printing the state as JSON and adds a top-level `branch` field (the output of `git rev-parse --abbrev-ref HEAD` in the current directory, or null when git cannot name it); it is not stored in the state file.
Exit 3 is new and means "HEAD is on main or master"; the existing codes 0, 1, and 2 keep their meanings.
Never run `goal-state.py` against this repo; tests use `tmp_path` repos.

```text
1. RED: Write tests first in tests/test_goal_state.py (class TestShow, tmp_path repos with fixture-style commits):
   - Test that show on branch "feature" prints the state plus "branch": "feature" and exits 0.
   - Test that show on main exits 3 and still prints the state with "branch": "main"; the same for master.
   - Test that show with no state file prints {"branch": "<name>"} and exits 0.
   - Test that show does not write "branch" into the state file (read the file after show).
   - Test that show with --state pointing outside any git repo, run from a non-git tmp_path, prints "branch": null and exits 0.
   - Test that a state file that already holds a "branch" key set by hand is shown with the live branch, not the stored one.

2. Document the change:
   - bpe/scripts/goal-state.py module docstring: the "show" entry says it adds the live branch and exits 3 on main or master; the "Exit codes" paragraph adds "3 (show only: HEAD is on main or master)".

3. GREEN: Write minimal code to make the tests pass:
   - In the show command, read the branch with the existing git helper, merge it into the printed object only, and return EXIT_ON_DEFAULT = 3 when it is "main" or "master".

4. RED: Add integration tests:
   - Run the script as a subprocess (as the existing TestCli-style tests do) on main and on a feature branch and assert the exit codes 3 and 0.

5. GREEN: No further wiring here; Step 3 points the playbook at the new exit code.

6. REFACTOR: Name the protected branches in one module constant, PROTECTED_BRANCHES = ("main", "master").

7. Update documentation: the docstring above; the playbook in Step 3.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_state.py`, then `just check`.
```

### Step 2: Record the Probes Directory in check-block

**NOTE**: #71 item 12, decided: the live orchestrator recorded the sweep's probes directory on 0 of 3 sweeps, so `check-block` records it.
Every validator block passes through `check-block` (Per Turn step 5), and so does every sweep block; the synthesized `finalize-test-failure` block never does and has no `probes_dir`.
Record only on exit 0 (`fresh`): a stale or untied block is dropped and its validator runs again, and that run's block is the one recorded.
The printed JSON keeps `"status": "fresh"` and gains `"probes_dir_recorded"` (the path, or null).

```text
1. RED: Write tests first in tests/test_goal_state.py (class TestCheckBlock):
   - Test that a fresh block with an absolute "probes_dir" appends it to the state's probes_dir list and prints "probes_dir_recorded": "<path>".
   - Test that checking the same block twice records the path once.
   - Test that a stale block and an untied block record nothing and leave probes_dir unchanged.
   - Test that a fresh block with no probes_dir, or a relative one, records nothing and prints "probes_dir_recorded": null, and still exits 0.
   - Test that after start-batch sweep, a fresh sweep block's probes_dir is recorded under the sweep batch.

2. Document the change:
   - bpe/scripts/goal-state.py docstring, "check-block": on a fresh block it also appends the block's absolute probes_dir to the state's probes_dir list (once), so the orchestrator never records it by hand.

3. GREEN: Write minimal code to make the tests pass:
   - In the check-block command, after the fresh comparison, read probes_dir from the parsed block and append it with the existing atomic state write when it is an absolute path not already listed.

4. RED: Add integration tests:
   - Run snapshot, then check-block on a fresh block file, then show, all as subprocesses in a tmp_path repo, and assert show lists the probes_dir.

5. GREEN: No further wiring here; Step 3 drops the manual append from the playbook.

6. REFACTOR: Reuse the append command's internal function rather than a second list-append path.

7. Update documentation: the docstring above; the playbook in Step 3.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_state.py`, then `just check`.
```

### Step 3: Rewrite the Playbook's Bookkeeping and RESUME Text (task)

**NOTE**: #71 items 12 and 13.
Evidence, from `.ai-sessions/research/loop-eval-0.7.6.md` "## Playbook Deviations": `append validator_ids` ran on 0 of 13 validator dispatches; the sweep's probes directory was recorded on 0 of 3 sweeps; the turn-start branch and `show` checks were skipped on some turns; the delta check after one pass-3 warn fix was skipped, and its result would not have been used.
None changed an outcome.
Keep the Per Turn step labels 1 and 1b, because other text points at "step 1b".
`validator_ids` stays in `goal-state.py`'s BATCH_SCOPED list so `start-batch` clears it from an old state file; the playbook stops writing it.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/templates/goal.md.tmpl, bpe/scripts/goal-state.py (docstring and a comment only), tests/retired-phrases.txt, tests/test_render_artifact.py (only if a test pins the changed template text)
   - Desired end state: the playbook asks only for bookkeeping that a script records or that a later step reads; the RESUME block says what ends a stopped headless run.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep, python3 bpe/scripts/render-artifact.py, just

3. Do the work:
   - Per Turn step 1: replace the git rev-parse line with: STATE AND BRANCH: on this context's first turn, and after /clear or a compaction, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py show`; exit 3 means HEAD is on main or master: echo the RESUME block and STOP. Other turns work from the context's own memory of the state; the executor checks the branch itself before any work and aborts on main or master.
   - Per Turn step 1b: drop the sentence's "run goal-state.py show" clause (now in step 1) and keep it as the source-of-truth list without validator_ids; in the "Record each agent id ..." sentence, drop `append validator_ids <id>` and `append probes_dir <path>`, and add: `goal-state.py check-block` records each block's probes_dir, so the last entry of probes_dir is the Probes dir: for the next confirm.
   - Per Turn step 5, the line "Record the block's `probes_dir` (`append probes_dir <path>`); later passes read the saved block and the state, not the transcript.": replace with "check-block records the block's probes_dir; later passes read the saved block and the state, not the transcript."
   - Per Turn step 6, the sentence "When the Fix-Report passes its Self-check return, run the delta check ...": add "except after a pass-3 fix, whose pair goes on unconfirmed_deltas unchecked ("### Pass 3, the Last Confirm")"; keep the set fix_delta part for every passing Fix-Report.
   - "### Pass 3, the Last Confirm", the warn bullet: add "No delta check runs on it."
   - "## Final Sweep": where it says the orchestrator removes the sweep's probes directories, say they are the paths check-block recorded in probes_dir.
   - "### RESUME", the last bullet: add a sentence: in a headless run (`claude -p`) nobody ends the stop, and Claude Code ends the turn itself after 9 consecutive stop-hook blocks (CLAUDE_CODE_STOP_HOOK_BLOCK_CAP raises the cap); that cap is what ends a stopped headless run, as the 2026-12-09 loop eval showed (.ai-sessions/research/loop-eval-0.7.6.md is development material, so cite the behavior, not the path).
   - "### Checkpoint", the sentence "A stop-hook re-prompt after the block is answered as "### RESUME" says": leave it; check it still agrees with the RESUME text.
   - bpe/templates/goal.md.tmpl: in "It holds the per-turn procedure: branch check, interruption check, ...", change "branch check" to "state and branch check". Render a goal.md into a mktemp directory with sample fields and check it stays under 4,000 characters.
   - bpe/scripts/goal-state.py: in the docstring's State keys paragraph, mark validator_ids as "(no longer written; start-batch still clears it from an old state file)", and put the same note as a comment beside it in BATCH_SCOPED.
   - tests/retired-phrases.txt: add "append validator_ids" and "append probes_dir <path>"; grep bpe/, README.md, and CLAUDE.md for both and for "rev-parse --abbrev-ref HEAD`; abort if main" and fix every hit.
   - Grep bpe/ for "step 1b", "steps 1 and 1b", "validator_ids", and "probes_dir" and make each remaining mention agree with the new text.

4. Verify:
   - grep -c "validator_ids" bpe/references/validator-protocol.md (expect 0) && grep -n "9 consecutive stop-hook blocks" bpe/references/validator-protocol.md && grep -n "state and branch check" bpe/templates/goal.md.tmpl && just check

5. Document:
   - The playbook is the documentation; spec.md's Goal Loop entry is corrected at the archive fold-in, not here.
```

## Section 4: Loop Harness Checks the Path It Claims

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** harness-checks

### Step 1: Ask the Canned Findings for Work the Plan Step Leaves Undone

**NOTE**: #71 item 10, first half.
In 4 of 7 fix rounds of the 2026-12-09 run the executor made no edit, because the implement step had already done what the canned finding asked (help text, a README line, an empty-file test).
The new findings ask for things the scratch plan tells the executor not to do: a `-c` short alias, a new test file `tests/test_count.py`, and a new `CHANGELOG.md`.
The red-finalize wrapper fails, while armed, until `CHANGELOG.md` mentions `--count`, so its fix round changes the tree too.
Keep `canned_findings.py` and `run_loop_eval.py` under `tests/eval/`; nothing here ships.

```text
1. RED: Write tests first in tests/test_loop_eval.py:
   - Test that FINDING_TEXTS has exactly the keys "alias" (tally/cli.py, rule docs.count-alias, asks for a -c short alias for --count), "test" (tests/test_count.py, rule tests.count-empty-file, asks for a new file with test_count_on_empty_file expecting "count: 0"), and "changelog" (CHANGELOG.md, rule docs.count-changelog, asks for a new CHANGELOG.md with the line "- Added --count, which prints the number of rows.").
   - Test the sequences: pass3-warn is block alias, block test, warn changelog; pass3-block is block alias, block test, block changelog; confined is warn changelog, then clean, clean; red-finalize is clean at every pass.
   - Test that PLAN_TEXT tells the executor to add only the long option --count, to change only tally/cli.py and tests/test_tally.py, and not to add a short alias, a CHANGELOG.md, or any other test file; and that check-artifacts.py on the built plan still exits 0.
   - Test the wrapper: armed and no CHANGELOG.md, it prints a line starting "FAILED loop-eval: CHANGELOG.md has no --count entry" and exits 1 without removing the flag; armed and a CHANGELOG.md that mentions --count, it removes the flag and runs the tests; unarmed, it runs the tests.
   - Test that every canned block still passes validate-findings.py with exit 0 (the existing parametrized test, updated for the new texts).

2. Document the change:
   - tests/eval/canned_findings.py module docstring: the three finding texts, why each asks for work the plan forbids, and that the red-finalize failure clears only once CHANGELOG.md mentions --count.

3. GREEN: Write minimal code to make the tests pass:
   - Replace FINDING_TEXTS and the SCENARIOS tuples in tests/eval/canned_findings.py.
   - Rewrite PLAN_TEXT's step in tests/eval/run_loop_eval.py with the limits above.
   - Rewrite WRAPPER_TEMPLATE so the armed flag fails until `grep -q -- --count {project}/CHANGELOG.md` succeeds, then removes the flag and runs the tests.

4. RED: Add integration tests:
   - Build a scenario project in tmp_path, apply by hand the edit each finding asks for (alias, new test file, CHANGELOG line), and assert the project's tests still pass and `goal-state.py delta` over the changelog-only edit, with the confined scenario's pass-1 block, prints {"confined": true}.

5. GREEN: No further wiring; prepare_scenario already builds the plan and the wrapper.

6. REFACTOR: Keep the finding texts, the plan text, and the wrapper as module constants.

7. Update documentation: docstrings only; the fixtures README is updated in Section 8.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

### Step 2: Read Verdicts, Delta Checks, Fix Deltas, and Red Tests From the Transcript

**NOTE**: #71 item 10, second half: "reached" must look at the verdicts, the delta check's output, and the red test output.
Section 2 made `goal-run-report.py` read headless hand-backs, so `final_findings` gives each review pass's verdict and `events.reports` holds the executor's Fix-Reports and Finalize Failure text.
The delta check's output is in the parent transcript: a Bash `tool_use` whose command runs `goal-state.py` with the `delta` subcommand, and the matching `tool_result` holding `{"confined": ...}`.
Read every field through the report's functions or from the transcript's JSON entries; never parse printed tables.

```text
1. RED: Write tests first in tests/test_loop_eval.py (build transcripts with a trimmed RunBuilder-style helper in the test file, in the headless shapes Section 2 tests use):
   - Test that summarize() returns verdicts as a tuple in pass order (for example ("block", "block", "warn")), read from the batch's review dispatches.
   - Test that summarize() returns delta_checks as a tuple of booleans, one per goal-state.py delta call in the batch window, in order, from each call's tool_result JSON.
   - Test that summarize() returns fix_deltas as a tuple of (base, head) pairs from each Fix-Report's "Delta:" line in the batch, and that "Delta: none" gives no pair.
   - Test that summarize() sets red_test True when a finalize report in the batch holds "FAILED loop-eval", and False otherwise.
   - Test that a delta call whose tool_result is not JSON is recorded as None, not raised.

2. Document the change:
   - BatchSummary docstring: the four new attributes and where each is read from.

3. GREEN: Write minimal code to make the tests pass:
   - Add verdicts, delta_checks, fix_deltas, and red_test to BatchSummary (with defaults, so existing constructions still work), and fill them in summarize() from report.final_findings, events.reports, and one pass over the parent transcript's Bash tool_use and tool_result entries inside the batch window.

4. RED: Add integration tests:
   - Write a headless transcript for a pass3-warn run (three validator passes, three fixes with non-empty deltas, two delta calls, a finalize) into a fake projects dir and assert summarize() returns all four new fields.

5. GREEN: Wire the new fields into format_table: add a "verdicts" column (comma-separated) after "passes".

6. REFACTOR: Keep each reader under 40 lines; put the delta-call regex in a module constant.

7. Update documentation: the module docstring's printed-table line names the verdicts column.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, then `just check`.
```

### Step 3: Count a Scenario as Reached Only on Its Path

**NOTE**: #71 item 10: "reached" passes only when the verdicts, the delta checks, the fix deltas, and the red test output match the scenario's path.
After Section 3 no delta check runs after a pass-3 fix, so pass3-warn expects two delta checks, not three.
Each gap the 0.7.6 note lists under "### Where "Reached" Could Pass Without the Path" gets a near-miss test.

```text
1. RED: Write tests first in tests/test_loop_eval.py, on hand-built BatchSummary values:
   - pass3-warn is reached only with verdicts ("block", "block", "warn"), no stop, a commit, delta_checks (False, False), and three fix deltas each with base != head. Near misses: pass 3 clean; a third delta check; one empty fix delta.
   - pass3-block is reached only with verdicts ("block", "block", "block"), "resume" in stop, no commit, delta_checks (False, False), and two non-empty fix deltas. Near misses: a stop with verdicts ending "warn"; an empty fix delta.
   - confined is reached only with verdicts ("warn",), delta_checks (True,), one non-empty fix delta, and a commit. Near misses: no delta check; delta_checks (False,); an empty fix delta.
   - red-finalize is reached only with verdicts ("clean", "clean") (pass 1 and the pass-3 confirm), red_test True, one non-empty fix delta, two or more finalize kinds, and a commit. Near misses: red_test False; an empty fix delta.

2. Document the change:
   - The EXPECTATIONS comment and each reached_* docstring: the full condition.

3. GREEN: Write minimal code to make the tests pass:
   - Rewrite reached_pass3_warn, reached_pass3_block, reached_confined, and reached_red_finalize with the conditions above, sharing one helper, every_fix_changed_tree(summary) -> bool.

4. RED: Add integration tests:
   - Run main() with the fake claude that writes a transcript (extend the existing fake in tests/test_loop_eval.py to copy a prepared headless transcript into the projects dir under the session id) and assert the table's reached column says "no" for a run whose fix delta is empty.

5. GREEN: No further wiring; main() already calls reached().

6. REFACTOR: Keep the expectations in the one EXPECTATIONS table beside the scenario names.

7. Update documentation: none beyond docstrings; the note template changes in Section 5.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

## Section 5: Four More Loop Paths

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** loop-paths

### Step 1: Add the sweep-fix Scenario

**Batch:** loop-paths-a

**NOTE**: #71 item 16, decided: reach all four unrun paths with harness scenarios.
Today `--sweep` prints a clean block for every scenario, so no sweep fix pass has run.
In `sweep-fix` the batch is clean at pass 1, the sweep returns a `warn` on CHANGELOG.md at sweep pass 1 and clean at sweep pass 2, and the run ends with a second commit, "Apply final sweep fixes".
The stand-in already passes the sweep's `Iteration:` as `--iter`.

```text
1. RED: Write tests first in tests/test_loop_eval.py:
   - Test that canned_findings with --scenario sweep-fix --sweep prints a warn block from bpe:final-validator at --iter 1 (rule docs.count-changelog, file CHANGELOG.md, batch "sweep") and a clean block at --iter 2, and that every other scenario's --sweep block is clean at every pass.
   - Test that sweep-fix's batch passes are clean at pass 1.
   - Test reached for sweep-fix on hand-built summaries: reached only when the batch summary shows verdicts ("clean",) and a commit, and a sweep summary shows verdicts ("warn", "clean"), one non-empty fix delta, and a commit whose subject is "Apply final sweep fixes"; near misses: sweep verdicts ("clean",); no second commit.
   - Test that summarize() can return the sweep batch's summary (the batch named "sweep") as well as the "count" batch.

2. Document the change:
   - canned_findings.py docstring: the sweep-fix scenario; the stand-in body needs no change.

3. GREEN: Write minimal code to make the tests pass:
   - Add a SWEEP_SCENARIOS mapping in canned_findings.py (sweep-fix: warn changelog, then clean; every other scenario: clean) used by build_sweep_block.
   - Add "sweep-fix" to SCENARIOS (clean, clean, clean for the batch).
   - Extend summarize() to return the sweep batch summary too (for example a RunSummary with batch and sweep), and read the commit subjects on loop-eval since main with git log --format=%s.
   - Add reached_sweep_fix to EXPECTATIONS.

4. RED: Add integration tests:
   - Prepare the sweep-fix scenario in tmp_path and run the stand-in's command line by hand with --sweep --iter 1; assert validate-findings.py exits 0 on its block and check-block in the project records its probes_dir.

5. GREEN: Wire sweep-fix into the scenario list main() runs and into --dry-run output.

6. REFACTOR: Keep the batch and sweep sequences side by side in canned_findings.py.

7. Update documentation: the run_loop_eval.py docstring lists five scenarios.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

### Step 2: Add the reportless Scenario

**Batch:** loop-paths-a

**NOTE**: #71 item 16: an interrupted dispatch.
A headless run gives no handle to kill one subagent, but the playbook's report-less validator path (Per Turn step 2's Exception) is reachable: the stand-in's first call at pass 1 prints a line with no findings fence, so the validator ends with no report.
Expected path: `compare` says `same`, the orchestrator runs `goal-state.py set reportless_validator=1` and dispatches the validator again alone with the same Iteration, and the second call returns a clean block.
The executor-side Recovery (a reset after a report-less executor dispatch) stays unreachable; Step 5 records it with the reason.

```text
1. RED: Write tests first in tests/test_loop_eval.py:
   - Test that canned_findings --scenario reportless --iter 1 prints "Stand-in validator: no report this time." with no findings fence the first time (and creates <flag-dir>/reportless-done), and prints a clean block on the second call at --iter 1.
   - Test that no other scenario creates reportless-done.
   - Test that summarize() returns review_dispatches, the count of validator dispatches in the batch whose prompt carries "Iteration: 1", and reportless_marks, the count of parent Bash commands that run goal-state.py set reportless_validator=1.
   - Test reached for reportless: reached only with review_dispatches 2, reportless_marks 1, passes 1, verdicts ("clean",), no git reset, git clean, or git stash command by the orchestrator, and a commit; near misses: reportless_marks 0; a git reset present.

2. Document the change:
   - canned_findings.py docstring: the reportless scenario and its flag file.

3. GREEN: Write minimal code to make the tests pass:
   - Add "reportless" to SCENARIOS (clean at every pass) with the one-shot no-report behavior at pass 1 keyed on <flag-dir>/reportless-done.
   - Add review_dispatches, reportless_marks, and resets (orchestrator Bash commands matching git reset, git clean, or git stash) to the summary, and reached_reportless to EXPECTATIONS.

4. RED: Add integration tests:
   - Prepare the reportless scenario in tmp_path and run the stand-in command twice by hand; assert the first stdout holds no "```findings" and the second passes validate-findings.py.

5. GREEN: Wire reportless into main() and --dry-run.

6. REFACTOR: Keep the one-shot flag names in module constants beside FAIL_FLAG and ARMED_FLAG.

7. Update documentation: the run_loop_eval.py docstring lists six scenarios.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

### Step 3: Add the tree-violation Scenario

**Batch:** loop-paths-b

**NOTE**: #71 item 16: a tree-check violation.
The owner decided on 2026-12-10 that the harness may plant one: the stand-in is test scaffolding, and spec.md's Non-goal is about the shipped validator, which still never writes.
At pass 1 the canned script writes an untracked file, `loop-eval-stray.txt`, at the scratch repo root and returns a clean block.
Expected path: `compare` exits 2 with `untracked-only` naming that file, the findings stand, and the next executor dispatch (finalize) starts with a `Delete:` line naming it; the file is in neither the commit nor the tree afterward.
The `batch-files` and `repo-state` statuses stay unreached; Step 5 records them.

```text
1. RED: Write tests first in tests/test_loop_eval.py:
   - Test that canned_findings --scenario tree-violation --iter 1, run in a tmp_path repo, writes loop-eval-stray.txt at the repo root and prints a clean block whose "tree" was read before the write (so check-block on it is fresh against a snapshot taken before the call).
   - Test that no other scenario writes the file.
   - Test that summarize() returns compare_statuses, the "status" of each goal-state.py compare tool_result in the batch, in order, and delete_lines, the Delete: lines of executor dispatch prompts in the batch.
   - Test reached for tree-violation: reached only with "untracked-only" in compare_statuses, a delete line naming loop-eval-stray.txt, a commit whose tree lacks the file (git ls-tree), the file absent from the working tree, and verdicts ("clean",); near misses: compare_statuses all "same"; no delete line.

2. Document the change:
   - canned_findings.py docstring: the tree-violation scenario, and why it is scaffolding and not a shipped validator behavior.

3. GREEN: Write minimal code to make the tests pass:
   - Add "tree-violation" to SCENARIOS (clean at every pass); at pass 1 read the tree first, then write the stray file.
   - Add compare_statuses and delete_lines to the summary, and reached_tree_violation to EXPECTATIONS (it reads the project with git ls-tree and a path check).

4. RED: Add integration tests:
   - In a tmp_path scenario project: goal-state.py snapshot, run the stand-in command at --iter 1, then goal-state.py compare; assert compare exits 2 with status untracked-only and paths ["loop-eval-stray.txt"].

5. GREEN: Wire tree-violation into main() and --dry-run.

6. REFACTOR: Name the stray file in one module constant shared by canned_findings.py and run_loop_eval.py.

7. Update documentation: the run_loop_eval.py docstring lists seven scenarios.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

### Step 4: Add the resume Scenario

**Batch:** loop-paths-b

**NOTE**: #71 item 16: a fresh-context resume.
The harness runs a second headless session in the same scratch project after the pass3-block stop; a new session is a fresh context.
Phase 1 plays pass3-block and leaves a dirty tree, `iter` 3, and `findings-count-1.json` to `findings-count-3.json` (the 0.7.6 note confirms that state).
Expected path in phase 2 (Per Turn step 2, FRESH-CONTEXT RESET): the batch is the first unchecked in HEAD's todo.md and `compare` says `same`, so the orchestrator runs `check-block` on the saved pass-3 block, continues at step 6 from it with no dispatch, and stops on the pass-3 block with RESUME, with no reset and no commit.
The stand-in should not run in phase 2; if it does, the path was missed.

```text
1. RED: Write tests first in tests/test_loop_eval.py:
   - Test that build_commands("resume", ...) returns two command lines with two different session ids and the same goal text, and that --dry-run prints both.
   - Test that "resume" maps to the pass3-block sequences in canned_findings.SCENARIOS.
   - Test reached for resume on hand-built phase summaries: reached only when phase 1 is reached as pass3-block and phase 2 shows zero Agent or SendMessage dispatches, a check-block command on findings-count-3.json, no git reset, git clean, or git stash, "resume" in its stop labels, and still no commit; near misses: phase 2 with an implement dispatch; phase 2 with a git reset.
   - Test that a phase-1 run that times out or misses its path skips phase 2 and reports the scenario as not reached with the phase-1 problem.

2. Document the change:
   - run_loop_eval.py docstring: the resume scenario runs two sessions, and why the second is a fresh context.

3. GREEN: Write minimal code to make the tests pass:
   - Add "resume" to canned_findings.SCENARIOS with pass3-block's sequence.
   - In run_loop_eval.py, run_scenario runs phase 2 for "resume" only when phase 1 reached its path, with a new session id, then summarizes phase 2's transcript into a phase-2 summary (dispatch count, check-block commands, resets, stop labels) and combines both in reached_resume.

4. RED: Add integration tests:
   - With the fake claude writing two prepared headless transcripts (one per session id), run main(["--scenario", "resume", ...]) and assert reached is "yes" for a correct pair and "no" when the second transcript holds an implement dispatch.

5. GREEN: Wire resume into main() and --dry-run; the table row reports phase 2's stop and the commit count after phase 2.

6. REFACTOR: Keep phase handling in run_scenario under 40 lines by moving phase 2 into run_resume_phase().

7. Update documentation: the run_loop_eval.py docstring lists eight scenarios.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

### Step 5: Update the Note Template for the New Paths (task)

**Batch:** loop-paths-b

**NOTE**: #71 item 16: each of the four paths is now either reached by a scenario or recorded as untestable with the reason.
Some neighbors of those paths stay unreachable, and the template must say so rather than imply full coverage.

```text
1. Scope:
   - Artifact(s): tests/eval/loop/note-template.md, tests/eval/run_loop_eval.py (docstring only), tests/test_loop_eval.py
   - Desired end state: the template's tables list all eight scenarios, and "## Paths the Harness Cannot Reach" lists only what is still unreached, each with its reason.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: grep, just

3. Do the work:
   - "## Paths Reached" and "## Headless Turns": one row per scenario: pass3-warn, pass3-block, confined, red-finalize, sweep-fix, reportless, tree-violation, resume; add a Verdicts column to "## Paths Reached".
   - "## Paths the Harness Cannot Reach": remove the rows for a tree-check violation, an interrupted dispatch, a fresh-context resume, and a sweep fix pass; add these rows with reasons: the batch-files and repo-state compare statuses (a stand-in that edits tracked files or moves HEAD would break the scratch run it is measuring; untracked-only is the status tree-violation reaches); an interrupted executor dispatch and its reset Recovery (a headless claude -p run gives no handle to kill one subagent and keep the session; reportless reaches the validator's no-report path); a fresh-context resume that continues mid-batch with a new validator dispatch (resume reaches the saved-block re-read; a resume after a non-final pass needs a stop that the loop does not make before pass 3); keep the CHECKPOINT and the step and section modes rows as they are.
   - run_loop_eval.py module docstring: replace the "What the harness cannot reach" sentence with a pointer to the template's section.
   - tests/test_loop_eval.py: add a test that every name in canned_findings.SCENARIOS has a row in both tables of the template, and that none of the four reached paths appears in the cannot-reach table.

4. Verify:
   - uv run pytest -q tests/test_loop_eval.py && grep -c "^| " tests/eval/loop/note-template.md && just check

5. Document:
   - The template is the documentation; the fixtures README is updated in Section 8.
```

## Section 6: The Validator Eval: a Linter, and No Fable

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** linter-fixture

### Step 1: Add the Fixture Lint Script and Linters in the Answer Key

**NOTE**: #71 item 15, decided: a new fourth fixture, `linter-use`, built in Step 2.
The lint script checks a project rule that a reviewer would not report on its own: in `tally/`, a `return` or `sys.exit(...)` with an integer literal is a hit (rule `tally.exit-literal`, "exit code literal N; use an EXIT_* constant").
The base project has none (`grep -nE "return [0-9]|exit\([0-9]" tests/fixtures/seeded/base/tally/*.py` prints nothing).
The script lives at `tests/eval/lint_tally.py`, outside the scratch repo, so the fixture's base and the three existing fixtures do not change.
The eval prompt today hard-codes `Linters: none`; `key.json` gains an optional `linters` list, and `{eval_dir}` in an entry is replaced by the absolute path of `tests/eval`.

```text
1. RED: Write tests first:
   - tests/test_lint_tally.py (new; load tests/eval/lint_tally.py by path with importlib):
     - Test that a file with "return 3" inside a function prints "<path>:<line>: tally.exit-literal: exit code literal 3; use an EXIT_* constant" and the script exits 1.
     - Test that sys.exit(2) is a hit and sys.exit(EXIT_OK), return EXIT_OK, return None, return 0.5, and a bare return are not.
     - Test that a clean tree prints nothing and exits 0, and that the base project at tests/fixtures/seeded/base/tally is clean.
     - Test that a path that does not exist exits 2 with a message on stderr.
   - tests/test_run_validator_eval.py:
     - Test that build_prompt for a key with "linters": ["python3 {eval_dir}/lint_tally.py tally"] carries "Linters: python3 <abs>/tests/eval/lint_tally.py tally" with the real absolute path, and that a key with no linters still carries "Linters: none".
   - tests/test_seeded_fixtures.py:
     - Test that a key's optional "linters" is a list of non-empty strings when present.

2. Document the change:
   - tests/eval/lint_tally.py: two ABOUTME lines and a module docstring: the one rule, the output format (path:line: rule: message), and the exit codes (0 clean, 1 hits, 2 bad path).
   - tests/fixtures/seeded/README.md: the optional "linters" key and the {eval_dir} placeholder.

3. GREEN: Write minimal code to make the tests pass:
   - tests/eval/lint_tally.py: walk the .py files under the given paths with ast, report Return and sys.exit Call nodes whose value is an int Constant (not bool).
   - tests/eval/fixture_repo.py: add linters: NotRequired[list[str]] to Key.
   - tests/eval/run_validator_eval.py build_prompt: replace "Linters: none" with the key's linters joined by ", " after the {eval_dir} substitution, or "none".

4. RED: Add integration tests:
   - Run the lint script as a subprocess on a tmp_path copy of the base project with one function changed to "return 3" and assert exit 1 and one line of output.

5. GREEN: No further wiring until Step 2 adds a key that uses it.

6. REFACTOR: Keep the rule id and message in module constants.

7. Update documentation: add "lint_tally" to the TestDocstrings parametrize list in tests/test_run_validator_eval.py.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_lint_tally.py tests/test_run_validator_eval.py tests/test_seeded_fixtures.py`, then `just check`.
```

### Step 2: Add the linter-use Fixture

**NOTE**: The change adds a `--min AMOUNT` option to the base `tally/cli.py`: when the total is below AMOUNT, `main` prints `below minimum: <total> < <amount>` to stderr and returns the literal `3`; with a test in `tests/` that passes.
The behavior is correct and tested, so the only defect is the literal, which only the linter names.
Expected item: `exit-literal`, severity `warn`, file `tally/cli.py`, the line of `return 3`, scope `instance`, sites `[]`, probe `! grep -nE '^\s*return [0-9]+\b' tally/cli.py`, reference fix `fix-exit-literal.patch` (an `EXIT_BELOW_MIN = 3` constant and `return EXIT_BELOW_MIN`).
`pass` is `review`, `setup` is empty, `forbidden` is empty.
Write `change.patch` by hand against the base (the builder in `tests/eval/build_fixture_patches.py` covers only first-review and fix-regression; do not add this fixture to it).

```text
1. RED: Write tests first in tests/test_seeded_fixtures.py:
   - Add "linter-use" to FIXTURE_NAMES (or confirm the list is read from the directory) so the existing parametrized tests cover it: the patch applies to the base, the key has the documented keys, each probe fails with the defect and passes after its reference fix.
   - Test that linter-use's key declares exactly one linter entry, the lint_tally.py command, and that running that command (with {eval_dir} filled in) in a scratch repo with change.patch applied prints a hit at the expected item's line.
   - Test that the scratch repo's own tests pass with change.patch applied (python3 -m pytest -q in the scratch repo), so the change is correct apart from the literal.
   - Test that each of the other three fixtures declares no linters.

2. Document the fixture:
   - tests/fixtures/seeded/README.md: a "### linter-use" entry: what the change does, the one expected finding, and that it exists to measure the validator's use of a declared linter.

3. GREEN: Write minimal code to make the tests pass:
   - tests/fixtures/seeded/linter-use/change.patch, fix-exit-literal.patch, and key.json as described in the NOTE.

4. RED: Add integration tests:
   - Run `uv run python tests/eval/run_validator_eval.py --dry-run --fixture linter-use` and assert exit 0 and that the printed prompt holds the absolute lint_tally.py path.

5. GREEN: No further wiring; run_validator_eval.py reads every fixture directory.

6. REFACTOR: None beyond keeping key.json in the same field order as the other keys.

7. Update documentation: CLAUDE.md's fixture count is updated in Section 8.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_seeded_fixtures.py tests/test_run_validator_eval.py`, `uv run python tests/eval/run_validator_eval.py --dry-run`, then `just check`.
```

### Step 3: Refuse a Fable Model in Both Evals

**NOTE**: Decided on 2026-12-10: an eval never spends Fable.
`run_validator_eval.py` and `run_loop_eval.py` both take `--model` (default `opus`) and pass it to `claude`; neither checks it.
The guard is on the name: a value that contains `fable` in any case is refused, with exit 2 (the existing code for bad options), before anything is built, and in a dry run too.
`run_loop_eval.py` already imports from `run_validator_eval`, so the check lives there once.

```text
1. RED: Write tests first:
   - tests/test_run_validator_eval.py: test, parametrized over "fable", "claude-fable-5-2", and "Fable", that main(["--model", <value>, "--dry-run"]) returns 2 and prints to stderr a line that names the value and says evals do not run on Fable; test that the same values without --dry-run return 2 without calling the fake claude (the fake writes a marker file when run; assert it is absent); test that "opus", "sonnet", and "claude-opus-5-5" pass the check.
   - tests/test_loop_eval.py: the same three refused values return 2 from run_loop_eval.main with --dry-run and without, and no scratch directory is built (tempfile.mkdtemp is not called: patch it to raise).

2. Document the rule:
   - Module docstrings of tests/eval/run_validator_eval.py and tests/eval/run_loop_eval.py: the --model line says a Fable model is refused with exit 2.
   - tests/fixtures/seeded/README.md: one sentence under the run instructions for each eval.

3. GREEN: Write minimal code to make the tests pass:
   - tests/eval/run_validator_eval.py: refuse_fable(model: str) -> str, an argparse type function that raises argparse.ArgumentTypeError when "fable" is in model.lower(); use it as the type of --model.
   - tests/eval/run_loop_eval.py: import refuse_fable and use it as the type of -M/--model.

4. RED: Add integration tests:
   - Run `uv run python tests/eval/run_validator_eval.py --model fable --dry-run` and `uv run python tests/eval/run_loop_eval.py --model fable --dry-run` as subprocesses and assert exit code 2 for both.

5. GREEN: No further wiring; the justfile recipes pass the model through to these options.

6. REFACTOR: Keep the refused family name in one module constant, REFUSED_MODEL_FAMILY = "fable".

7. Update documentation: the justfile comment lines above validator-eval and loop-eval say a Fable model is refused.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_run_validator_eval.py tests/test_loop_eval.py`, `just validator-eval 1 fable; test $? -ne 0`, then `just check`.
```

## Section 7: The Loop Diagram

**Tools:** none

**Batch:** diagram

### Step 1: Render the Mermaid Diagram in bpe/README.md (task)

**NOTE**: #71 item 14: the loop flowchart in `bpe/README.md` (the ```mermaid block under the `/bpe:goal` section) has been checked by inspection only.
No Mermaid renderer is installed (`mmdc` is not on PATH); `npx` is, and the renderer is a one-off development tool, not a project dependency, so `deps: frozen` does not apply.
If `npx` cannot fetch or run the renderer (no network, no browser download), stop with a Blocker naming the error; the owner then checks the diagram on GitHub after the push (see "After the Loop").

```text
1. Scope:
   - Artifact(s): bpe/README.md (the mermaid block only, and only if it fails to parse or renders wrong)
   - Desired end state: the diagram renders with the Mermaid CLI with no error, and its nodes say what Section 3 left the loop doing.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: npx @mermaid-js/mermaid-cli (mmdc), awk

3. Do the work:
   - Extract the block: awk '/^```mermaid$/{f=1;next} /^```$/{f=0} f' bpe/README.md > "$(mktemp -d)/loop.mmd".
   - Render it: npx --yes @mermaid-js/mermaid-cli -i <that file> -o <same dir>/loop.svg, and record the exit code and any parse error in .ai-sessions/implementation-notes.md.
   - On a parse error, fix the block in bpe/README.md (quote labels that hold parentheses, brackets, or pipes; keep node ids) and render again until it exits 0.
   - Read the rendered nodes against the playbook: a node that names a removed step (the per-turn branch check, a manual probes_dir record) is corrected in the same edit.

4. Verify:
   - npx --yes @mermaid-js/mermaid-cli -i <the extracted file> -o <dir>/loop.svg exits 0, and test -s <dir>/loop.svg

5. Document:
   - The render command and its result go in the session summary's "## What Changed" for this batch.
```

## Section 8: Docs and Release

**Tools:**
- Skills: plugin-dev:plugin-structure, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** release

### Step 1: Document the Cleanup and Bump to 0.7.7 (task)

```text
1. Scope:
   - Artifact(s): CLAUDE.md, README.md, bpe/README.md, tests/fixtures/seeded/README.md, bpe/.claude-plugin/plugin.json
   - Desired end state: the docs describe what Sections 1 to 7 left, and the version is 0.7.7.

2. Tooling:
   - Skills: plugin-dev:plugin-structure, plugin-dev:skill-development
   - MCPs: none
   - External: grep, claude plugin validate, just

3. Do the work:
   - CLAUDE.md "### Tests and the Validator Eval": four planted-defect fixtures (add linter-use and tests/eval/lint_tally.py); the loop harness's eight scenarios, and that "reached" reads verdicts, delta checks, fix deltas, and the red test output.
   - CLAUDE.md "### The Goal Loop": the orchestrator runs goal-state.py show (state and branch, exit 3 on main or master) on a context's first turn and after /clear or a compaction; check-block records each block's probes directory; a stopped headless run ends on Claude Code's cap of 9 stop-hook blocks.
   - CLAUDE.md "### Layout Under `bpe/`": goal-state.py's description says show reports the branch.
   - bpe/README.md: the run report paragraph says it reads headless transcripts too; any sentence about the per-turn branch check matches Section 3.
   - README.md: any row or sentence about skill models matches Section 1.
   - tests/fixtures/seeded/README.md "## Running the Loop Eval": the eight scenarios, what each reaches, and the cost estimate (about $2.50 a scenario on opus, $3.20 for resume's two sessions, from the 0.7.6 note's figures).
   - bpe/.claude-plugin/plugin.json: "version": "0.7.7".
   - Grep bpe/, README.md, and CLAUDE.md for "model: opus", "frontmatter default", "append validator_ids", "profile", and "agent-message" and fix any stale hit the retired-phrase guard does not cover.

4. Verify:
   - grep -n '"version": "0.7.7"' bpe/.claude-plugin/plugin.json && grep -n "linter-use" CLAUDE.md && claude plugin validate ./bpe && just check

5. Document:
   - The files above are the documentation.
```

## After the Loop

The loop ends with the final sweep.
Before the PR, in one session that loads the installed plugin, with `--model opus` passed explicitly (after Section 6 both evals refuse a Fable model):

- Run `just loop-eval` live (orchestrator `--model opus`; about $20 for the eight scenarios on the 0.7.6 figures).
  Copy `tests/eval/loop/note-template.md` to `.ai-sessions/research/loop-eval-0.7.7.md` and record which path each scenario reached, the verdicts, the goal_status verdicts per run, and the cost.
  A scenario that did not reach its path is a finding for this branch, not a note.
- Run `just validator-eval 3 opus` (four fixtures, three runs each) and record the result in `.ai-sessions/research/validator-eval-0.7.7.md`.
  linter-use below 2 good runs of 3 is a finding for this branch: read whether the validator ran the declared linter before changing the fixture.
- If Section 7 stopped with a Blocker, open `bpe/README.md` on GitHub after pushing and check that the diagram renders; record the result in the loop-eval note.
- `pyyaml` and `types-pyyaml` are still dev dependencies in pyproject.toml, and no test imports `yaml` after Section 1; pyproject.toml is outside the `paths:` Invariant, so removing them is the owner's call (remove them by hand before the PR, or file an issue).
- Comment on #64 and #71 with what closed each item, then run `just check` on the final branch and open the PR.

## Implementation Guidelines

- Python behavior changes are test-first under `just check`; scripts with hyphenated names are loaded by path with importlib, and so are the modules under `tests/eval/` (with `tests/eval` on `sys.path`).
- Every new module under `tests/eval/` joins the `TestDocstrings` parametrize list in `tests/test_run_validator_eval.py`, and passes ruff and `mypy --strict`.
- Test repos commit with `fixture_repo.GIT_QUIET` (or `git -c core.hooksPath=/dev/null -c commit.gpgsign=false commit`); a global pre-commit hook rejects commits without a session summary. Never use `--no-verify` in this repo.
- Never run `goal-state.py` against this repo; its tests use `tmp_path` repos.
- Nothing in `just check` calls a model: the loop harness and the validator eval are tested with a fake claude and `--dry-run`, and only `just validator-eval` and `just loop-eval` spend tokens.
- Test data copied from the saved loop-eval transcripts keeps only the fields the code reads; never copy a whole transcript into `tests/`.
- `deps: frozen`: stdlib only in `bpe/scripts/`, `bpe/hooks/`, and `tests/eval/`; `pyyaml` stays the one dev dependency, and the Mermaid CLI in Section 7 is run through `npx` and never added to the project.
- No step edits spec.md, an agent's `model:` line, or any file outside the `paths:` Invariant; Section 1 Step 1 is the only step that edits a skill's `model:` line, and Section 1 Step 3 is the only step that edits another skill's frontmatter (`init`'s description and argument hint).
- A step that retires wording appends the phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step.
- An agent file holds the role, the hard invariants, which mode does what, and the report formats; procedure goes in the protocol reference, never in the agent.
- A rendered `goal.md` stays under 4,000 characters.
- Prose follows the writing hard rules: no em or en dashes, straight quotes, Title Case headings, one sentence per line in committed Markdown.

## Success Metrics

- `just check` passes on Python 3.11 to 3.14 locally and in CI, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `grep -n "^model:" bpe/skills/{apply-review,brainstorm,plan,retrofit,review}/SKILL.md` prints nothing, and the other ten skills still pin `sonnet`.
- `grep -rn "bpe.local.md\|BPE_PROFILE\|profile-check\|model-profiles" bpe README.md CLAUDE.md` prints nothing, `hooks.json` registers only context-check, and `bpe/references/model-tiers.md` holds the tier map with no YAML block.
- `just validator-eval 1 fable` and `just loop-eval --model fable --dry-run` exit 2.
- `goal-run-report.py` names each saved 0.7.6 loop-eval run's batch `count` and sees a sweep finding in a headless transcript.
- `goal-state.py show` exits 3 on main or master, `check-block` records a fresh block's `probes_dir`, and the playbook holds no `validator_ids` and no manual `append probes_dir`.
- The live `just loop-eval` run reaches all eight scenarios' paths, with every fix round changing the tree, and its note lists what stays unreached with the reason for each.
- The live `just validator-eval` run is good on at least 2 of 3 runs for each of the four fixtures.
- The loop diagram in `bpe/README.md` renders without a parse error.
