# Plan: bpe 0.7.6, the 0.7.5 Follow-Ups

Implements the `**Upcoming:**` item `0.7.5 follow-ups` in spec.md: the ten `Planned (0.7.5 follow-ups):` sentences in the Goal Loop, Validation, Run Report, and Validator Eval entries, and the `Known gap:` sentences that say "covered by 0.7.5 follow-ups (#66)".
The detail behind them is in issues #66 (with its two comments) and #69.
Everything else in Goals is built and out of scope, and so are the other four Upcoming items: skill models (#64), 0.7.6 acceptance cases (#68), deterministic gates (#65), and the review renderer (#17).
No step touches a `model:` line in any skill or agent frontmatter; that is the skill models item.
The spec's fences hold for every step: no step adds a dependency, writes outside the `paths:` Invariant, edits spec.md, adds a validator that writes to the tree, parks an open bug, or builds a Deferred item.

The release this plan produces is 0.7.6, a patch bump to `bpe/.claude-plugin/plugin.json`.
That version number is unrelated to the Upcoming item named "0.7.6 acceptance cases", which is later work.

## How This Plan Runs

Run the loop from a plain `claude` session that loads the installed plugin (0.7.5; check with `claude plugin list`), never `--plugin-dir ./bpe`.
Most steps edit the playbook, the agents, and the executor protocol; with the installed copy loaded, those edits change the repo and not the loop that is running.
The new loop is exercised after the run, by `just loop-eval` (see "After the Loop").

Before `/bpe:goal`, commit `.ai-sessions/research/build-first-review.sh` on this branch.
It is untracked today, so pre-flight refuses the dirty tree, and the interruption Recovery (`git clean -fd`) would delete it; Section 6 Step 2 ports it and then removes it.

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

todo.md has one checkbox per step, rendered by `python3 bpe/scripts/render-artifact.py todo --output todo.md`.

The plan sanctions no write outside the spec's `paths:` Invariant.
`.ai-sessions/**` (the research notes, the session summaries) and `tests/**` (the eval harness, its fixtures, the stand-in validator) are inside it.
The scratch repos the tests and the harness build live under `tempfile` directories outside the repo, and `tests/eval/build_fixture_patches.py` writes only to the output directory it is given.

## Current Status

- [ ] Section 1: Stop Clause, Release History Wording, and Headless Turns
- [ ] Section 2: Recovery Text and Batch State
- [ ] Section 3: A Durable Record for a Clean Sweep's Info Findings
- [ ] Section 4: The Default Branch for the Sweep's Merge Base
- [ ] Section 5: Run Report Passes and Stops
- [ ] Section 6: Validator Eval Fixes
- [ ] Section 7: The Loop Harness
- [ ] Section 8: Stale Claims That Are Behavior
- [ ] Section 9: Stale Claims in Wording
- [ ] Section 10: Agent File Audit
- [ ] Section 11: Docs and Release

Ordering: Sections 1 to 3 change the playbook, the template, and the executor protocol first, because the audit and the docs describe their result.
Section 2 changes `goal-state.py` before the playbook text tells the orchestrator to rely on the change.
Section 4 adds `goal-state.py base` before the three call sites point at it.
Section 7 builds the harness after the playbook changes it will run against; it copies `bpe/` at run time, so later edits reach it too.
Section 10 audits the three agent files after every protocol edit, so it sees the final protocol text.
Section 11 writes the docs once everything they describe exists.

## Section 1: Stop Clause, Release History Wording, and Headless Turns

**Tools:**
- Skills: plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** stop-clause

### Step 1: Remove the Stop Clause (task)

**NOTE**: The owner decided to remove the clause (#66 A).
In the interactive 0.7.5 release run the `/goal` evaluator rejected a RESUME stop 8 times with the clause present and never accepted it; in a headless scratch run it rejected one 4 times and accepted the 5th (`.ai-sessions/research/scratch-goal-runs-0.7.5.md`, item 4).
The clause is line 2 of `bpe/templates/goal.md.tmpl`.

```text
1. Scope:
   - Artifact(s): bpe/templates/goal.md.tmpl, bpe/references/validator-protocol.md, bpe/skills/goal/SKILL.md, tests/test_render_artifact.py, tests/retired-phrases.txt, .ai-sessions/research/stop-hook-behavior.md
   - Desired end state: goal.md carries no clause that counts a stop as met; the playbook and the goal skill say a stop is ended by the user, and that on a stop-hook re-prompt the orchestrator repeats its block and does nothing else; the research note records the measured result and the removal.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: grep, uv

3. Do the work:
   - bpe/templates/goal.md.tmpl: delete line 2 ("This goal is also met, for now, when your last message ends with a CHECKPOINT: block or a RESUME block; the user resumes the run with /goal @goal.md."), so $condition is followed by the blank line and the "You're the orchestrator" paragraph.
   - bpe/references/validator-protocol.md "### RESUME": replace the last bullet (the two lines starting "The stop is meant to be accepted by the clause" and "If the stop hook re-prompts after such a stop, re-echo the same block") with one bullet: "A stop is ended by the user: `/goal clear`, or an instruction to continue. If the stop hook re-prompts after a stop, repeat the same block and do nothing else: no dispatch, no state change, no new command."
   - bpe/references/validator-protocol.md "### Checkpoint": after "Then STOP: no dispatch, and no RESUME block, because a checkpoint is a pause and not a failure.", add one sentence: "A stop-hook re-prompt after the block is answered as "### RESUME" says: the same block again and nothing else."
   - bpe/skills/goal/SKILL.md "## Step 5: Resume Path on Failure": replace the two sentences starting "goal.md's condition carries a clause meant to count" and "If the stop hook re-prompts after such a stop, the orchestrator re-echoes" with: "The `/goal` evaluator does not count a stop as met, so it may re-prompt; the orchestrator then repeats its block and does nothing else. You end the stop: `/goal clear`, or tell the session to continue once the root cause is fixed. The state file keeps the run either way, and `/goal @goal.md` resumes it."
   - bpe/skills/goal/SKILL.md "### Resuming from a CHECKPOINT": delete the sentence starting "The `/goal` condition's clause is meant to accept the CHECKPOINT: block as a stop".
   - bpe/skills/goal/SKILL.md, last paragraph of "### When to regenerate goal.md" ("Do NOT `/goal clear` unless you want to abandon the current goal entirely..."): rewrite it to agree with Step 5: "`/goal clear` ends the evaluator's loop. It does not touch the state file, so the next `/goal @goal.md` resumes the run from the first `- [ ]`; use it to end a stop, and not while a dispatch is outstanding."
   - tests/test_render_artifact.py: delete the STOP_CLAUSE constant. In TestGoal.test_values_are_substituted_and_no_placeholder_is_left assert out.startswith("Every item is checked off.\n\nYou're the orchestrator"). Rename test_stop_clause_follows_the_condition_and_a_long_condition_stays_under_the_cap to test_a_long_condition_stays_under_the_cap_with_no_stop_clause, assert out.startswith("x" * 600 + "\n\n") and assert "also met, for now" not in out.
   - tests/retired-phrases.txt: append "also met, for now" and "re-echo".
   - .ai-sessions/research/stop-hook-behavior.md: replace the "Status: untested (see The Test)." paragraph and the three lines after it with a "## Result" section: in the interactive 0.7.5 release run the evaluator rejected a RESUME stop 8 times with the clause present and never accepted it; in a headless scratch run on 2026-12-05 it returned met false 4 times after a RESUME stop and met true on the 5th, with the same clause and the same block; the clause was removed from goal.md.tmpl in 0.7.6, and a stop is now ended by the user. Keep the earlier sections as the record of what was tried.
   - Grep bpe/, README.md, and CLAUDE.md for "CHECKPOINT: block or a RESUME", "meant to be accepted", "meant to count", "meant to accept", and "re-echo", and fix every hit.

4. Verify:
   - ! grep -rn -i "also met, for now\|meant to be accepted\|meant to count\|meant to accept\|re-echo" bpe README.md CLAUDE.md && grep -n "repeat the same block and do nothing else" bpe/references/validator-protocol.md && grep -n "## Result" .ai-sessions/research/stop-hook-behavior.md && uv run pytest -q tests/test_render_artifact.py tests/test_retired_phrases.py

5. Document:
   - The research note is the record; README and CLAUDE.md wording waits for Section 11.
```

### Step 2: Remove Release History Wording From Shipped Files (task)

**NOTE**: #69 item 27.
Step 1 already removed the "in the 0.7.5 release run" sentences from the RESUME bullet and the goal skill.
What is left: `bpe/skills/goal/SKILL.md` line 108 ("in a 0.7.5 scratch run"), and `bpe/references/validator-protocol.md` "### Transitional read of legacy plans" ("Plans written before 0.6.0") and "## Batch Line" ("(written before 0.7.3)").

```text
1. Scope:
   - Artifact(s): bpe/skills/goal/SKILL.md, bpe/references/validator-protocol.md, tests/retired-phrases.txt
   - Desired end state: no shipped file tells the story of a past release; each sentence states the rule as it is now.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - bpe/skills/goal/SKILL.md "## Step 2: Build the Goal Condition": replace "A clause about lessons gave the orchestrator something to satisfy that it has no way to commit: in a 0.7.5 scratch run it stopped with RESUME after a clean sweep to record one." with "A clause about lessons would give the orchestrator something it has no way to commit, and an orchestrator that reads it as unmet stops with RESUME after a clean sweep."
   - bpe/references/validator-protocol.md "### Transitional read of legacy plans": replace "Plans written before 0.6.0 declare `**Validator consults:**` instead of `**Tools:**`." with "A legacy plan declares `**Validator consults:**` instead of `**Tools:**`."
   - bpe/references/validator-protocol.md "## Batch Line": replace "A plan with no Batch lines (written before 0.7.3) is refused" with "A plan with no Batch lines is refused".
   - tests/retired-phrases.txt: append "0.7.5 release run", "0.7.5 scratch run", "Plans written before 0.6.0", and "written before 0.7.3".
   - Grep bpe/, README.md, and CLAUDE.md for each appended phrase and fix every hit.

4. Verify:
   - uv run pytest -q tests/test_retired_phrases.py && ! grep -rn "written before 0\.\|0\.7\.5 release run\|0\.7\.5 scratch run" bpe README.md CLAUDE.md

5. Document:
   - none
```

### Step 3: Say What a Headless Run Does About One Dispatch per Turn (task)

**NOTE**: #66 B, last bullet; decided by the owner.
One headless scratch run made all six dispatches inside a single turn, with one `goal_status` verdict for the whole run (`.ai-sessions/research/scratch-goal-runs-0.7.5.md`).
The playbook states what a headless run does; nothing tries to force a turn boundary.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md
   - Desired end state: "### Hard Rules" states what one dispatch per turn means in a headless run, and the sequential rule that holds in every run.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - bpe/references/validator-protocol.md "### Hard Rules": after "- SEQUENTIAL dispatches only.", add a bullet: "In a headless run (`claude -p`) the `/goal` evaluator need not end the turn between dispatches: one recorded headless run made all six of its dispatches in a single turn. What holds in every run is the sequential rule: one dispatch at a time, each sent only after the previous report has returned and its playbook steps have run, and never two outstanding."
   - In "### Per Turn" step 9, after "Under the thresholds, or no reading: YOUR TURN ENDS.", add: "In a headless run the next turn may begin at once (see "### Hard Rules")."
   - Grep bpe/ for "one dispatch per turn" and "One dispatch (Agent or SendMessage) per turn" and confirm no file says a headless run ends its turn after each dispatch.

4. Verify:
   - grep -n "In a headless run" bpe/references/validator-protocol.md

5. Document:
   - none (the playbook is the documentation)
```

## Section 2: Recovery Text and Batch State

**Tools:**
- Skills: python:python, plugin-dev:skill-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** recovery

### Step 1: Refuse an Untied Block in check-block

**NOTE**: #66 C, third bullet.
`goal-state.py check-block` exits 0 for a block with no top-level `tree` (status `untied`, a note on stderr), so a block left by a stopped run passes the resume guard in Per Turn step 2.
`check_block()` returns ("untied", "the block has no tree"); `run()` returns `EXIT_MISMATCH if status == "stale" else EXIT_OK`.
Tests use the `repo` fixture (a tmp_path repo on branch `work`); never run goal-state.py against this repo.

```text
1. RED: Write tests first in tests/test_goal_state.py:
   - In TestCheckBlock, replace test_untied_block_passes_with_a_note_on_stderr with test_untied_block_exits_2: snapshot, write a block with no "tree" key, run check-block, assert exit 2 and stdout JSON {"status": "untied", ...}.
   - In TestCheckBlock add test_a_block_whose_tree_is_null_is_untied: "tree": null exits 2 with status untied.
   - In TestCheckBlock keep test_fresh_when_the_block_tree_matches_the_recorded_tree and test_stale_when_the_tree_differs unchanged; they must still pass.

2. Document check-block:
   - In the bpe/scripts/goal-state.py module docstring, "check-block" entry: a block with no "tree" is untied, prints {"status": "untied", ...} and exits 2, like a stale block, because a block that names no tree cannot vouch for the one on disk.
   - Exit codes line: "2 (mismatch, stale, or untied, with the JSON classification on stdout)".

3. GREEN: Write minimal code to make the tests pass:
   - In run(), return EXIT_MISMATCH when status is "stale" or "untied". Drop the stderr note for untied, since the status is now on stdout like the others.

4. RED: Add integration tests:
   - In TestSubprocess, run the script by path (run_script) on a no-tree block after snapshot and assert returncode 2 and "untied" in stdout.

5. GREEN: No further wiring; the subcommand already reaches check_block().

6. REFACTOR: Make the status set one module constant (for example MISMATCH_STATUSES = frozenset({"stale", "untied"})) if it reads cleaner than the inline check.

7. Update documentation: docstring only; the playbook text changes in Step 3.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_state.py`, then `just check`.
```

### Step 2: Keep the Fix Delta and the Report-Less Validator in Batch State

**NOTE**: #66 C, first and second bullets.
A fresh-context continue that dispatches a confirm cold has no `Fix delta:`, because the Fix-Report's `Delta:` is not in the state file; and a validator that ends with no report on every try is redispatched with no bound.
Step 3 has the orchestrator record both through the existing `set` command; this step makes `start-batch` clear them with the other batch-scoped keys.
`BATCH_SCOPED` in bpe/scripts/goal-state.py lists the keys `start-batch` removes.

```text
1. RED: Write tests first in tests/test_goal_state.py, TestStateCommands:
   - Extend test_start_batch_resets_batch_keys_and_keeps_run_keys (or add test_start_batch_clears_the_fix_delta_and_the_report_less_marker): set fix_delta=<40 hex>..<40 hex> and reportless_validator=2 and unconfirmed_deltas=["a..b"], run start-batch next, and assert fix_delta and reportless_validator are gone, iter is 0, and unconfirmed_deltas is kept.
   - Test that set fix_delta=<base>..<head> stores the pair as a string (it does not parse as JSON), so a later show prints it unchanged.

2. Document the keys:
   - bpe/scripts/goal-state.py module docstring, "State keys" paragraph: add fix_delta (the latest passing Fix-Report's Delta, read by a cold confirm) and reportless_validator (the iter on which a validator already ended with no report) to the batch-scoped list.

3. GREEN: Write minimal code to make the tests pass:
   - Add "fix_delta" and "reportless_validator" to BATCH_SCOPED.

4. RED: Add integration tests:
   - In TestStateIntegration, run the script by path: start-batch a, set fix_delta=<pair>, set reportless_validator=1, start-batch b, show; assert neither key is in the output.

5. GREEN: No further wiring.

6. REFACTOR: none expected.

7. Update documentation: docstring only.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_state.py`, then `just check`.
```

### Step 3: Close the Recovery Gaps in the Playbook (task)

**NOTE**: #66 C (five gaps; the fifth, the research note's status, closed in Section 1 Step 1) and #69 items 24 and 26, which sit in the same text.
The decision for the stale leftover at resume: it does not count toward the second-stale rule, because the guard drops it before this context dispatches any validator for the pass.
Per Turn step 5 lists `compare` "Exit 0" and "Exit 1" and then the statuses, but never says `compare` exits 2 for every status other than `same`.
The `## Stops` row "The validator returns `Failure:`" names the wrong block; the validator's failure block starts `Validator-Failure:`.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, tests/retired-phrases.txt
   - Desired end state: a second report-less validator on one pass takes the Recovery and has a row in "## Stops"; a cold confirm reads Fix delta from the state file; an untied saved block fails the resume guard; a stale leftover at resume does not count toward the second-stale rule; compare's exit 2 is named; the Stops row names Validator-Failure.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - "### Per Turn" step 2, the Exception sentence: on `same`, when the state's reportless_validator is not the current iter, run `goal-state.py set reportless_validator=<iter>` and dispatch the validator again alone, with no reset and the same iter; when reportless_validator already equals iter, this is the second validator on the pass to end with no report: take the Recovery of "## Interrupted dispatches" (a batch is reset and redone from mode=implement; the sweep reruns from iteration 1).
   - "## Interrupted dispatches", the paragraph sentence "A validator dispatch this context made that ended with no report block, when `goal-state.py compare` reports `same`, is dispatched again alone with the same iter": add "once per pass; a second one on the same pass takes the Recovery below (Per Turn step 2)".
   - "## Stops": add a row after the stale-block row: Trigger "A second validator on the same pass ends with no report block (Per Turn step 2)"; Retry "one redispatch"; What the Owner Does "Nothing at once: the run takes the Recovery and redoes the batch. If it repeats, read the validator's transcript for why it ends with no block, then resume."
   - "## Stops": change "The validator returns `Failure:`" to "The validator returns `Validator-Failure:`".
   - "### Per Turn" step 6, after "When the Fix-Report passes its Self-check return, run the delta check of "Rounds" (no dispatch)": add "and record its pair with `goal-state.py set fix_delta=<base>..<head>` (or `fix_delta=none` for `Delta: none`)".
   - "### Per Turn" step 5, the confirm-fields sentence: `Fix delta:` comes from the state's fix_delta (left out when it is none or absent), so a cold confirm in a fresh context carries it.
   - "### Per Turn" step 1b: add fix_delta and reportless_validator to the list of keys show reports.
   - "### Per Turn" step 5, compare results: before "`untracked-only`:", insert "Exit 2: `compare` printed one of the other three statuses, handled as follows." so exit 0, 1, and 2 are each named.
   - "### Per Turn" step 5, saved block: "Exit 2 (stale: the block's `tree` is not the snapshot's)" becomes "Exit 2 (stale, the block's `tree` is not the snapshot's; or untied, the block has no `tree`)".
   - "### Per Turn" step 2, FRESH-CONTEXT RESET: "check-block exits non-zero (a block left by an earlier stopped run describes another tree)" becomes "(a block left by an earlier stopped run describes another tree, or names none)"; then add: "A leftover dropped here is not counted by the second-stale rule of step 5, which counts only blocks returned by validators this context dispatched for the pass."
   - Read "### Checkpoint" and "## Final Sweep" for any sentence these changes contradict (a cold confirm with no Fix delta, an unbounded validator redispatch) and fix it.
   - Grep bpe/ for "dispatched again alone" and "dispatch the validator again alone" and make every hit say once per pass.

4. Verify:
   - grep -n "reportless_validator" bpe/references/validator-protocol.md && grep -n "fix_delta" bpe/references/validator-protocol.md && grep -n "Validator-Failure:" bpe/references/validator-protocol.md | grep -n "|" && grep -n "Exit 2: \`compare\`" bpe/references/validator-protocol.md && uv run pytest -q tests/test_retired_phrases.py

5. Document:
   - none (the playbook is the documentation)
```

## Section 3: A Durable Record for a Clean Sweep's Info Findings

**Tools:**
- Skills: plugin-dev:skill-development, plugin-dev:agent-development
- MCPs: none
- Linters: none

**Batch:** sweep-info

### Step 1: Commit a Clean Sweep's Info Findings in the Playbook (task)

**NOTE**: #66 E; decided by the owner.
When a clean or info-only final sweep has info findings, the orchestrator sends one cold `mode=finalize` with `Step: sweep` and an `Info findings:` block; the executor commits a session summary listing them under `## Follow-Ups`, with no code fix, subject "Record final sweep follow-ups".
A clean sweep with no info findings still makes no commit.
A rerun must not commit the same follow-ups twice: the sweep's pass 1 re-reports a Follow-Ups bullet that still holds, so the commit is made only for findings not already a bullet in a summary the branch added.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, tests/retired-phrases.txt
   - Desired end state: "## Final Sweep", Per Turn step 3, and "### Last Verdict" describe the follow-ups commit; no sentence says a clean sweep's info findings live only in the closing message.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - "## Final Sweep", Verdict handling, first bullet ("Clean, or only `info`"): keep "no fix pass, so a one-line `info` correction is not applied either". Replace the sentences "With no fixes made, there is no sweep commit." and "The orchestrator lists the sweep's `info` findings in its closing message, which is their only record; they are not committed." with: with no info findings there is no sweep commit; with info findings, drop each one that is already a bullet (same file, line, and rule) in a `## Follow-Ups` section of a summary the branch added, and when any remain dispatch one cold `mode=finalize` with `Step: sweep`, `Last verdict: clean`, `TodoDelta: none`, the subject "Record final sweep follow-ups", and the remaining findings as an `Info findings:` block. The executor commits a session summary that lists them under `## Follow-Ups` and changes no other file. Verify it with playbook checks 7a to 7c, as for "Apply final sweep fixes". Keep the sentence about lessons ("The orchestrator writes no lesson and no file of its own...").
   - "## Final Sweep": "The sweep is over once it ends clean with no fix pass, or once its commit passes those checks." becomes "...once it ends clean with no commit to make, or once its commit (fixes or follow-ups) passes those checks."
   - "## Final Sweep": "A rerun of a sweep whose commit already landed starts clean, ends clean with no fix pass, and so makes no second commit." becomes: a rerun after either sweep commit landed starts clean, finds its info findings already listed as bullets, and makes no second commit.
   - "### Per Turn" step 3 ("None remain => run the final sweep per "Final Sweep" ..."): no change to the order; confirm it does not say the sweep never commits.
   - "### Last Verdict", the `clean` bullet: add "and the sweep's follow-ups finalize".
   - tests/retired-phrases.txt: append "which is their only record".
   - Grep bpe/ for "only record", "no sweep commit", and "closing message" and fix every hit that says a clean sweep's info findings are not kept.

4. Verify:
   - grep -n "Record final sweep follow-ups" bpe/references/validator-protocol.md && uv run pytest -q tests/test_retired_phrases.py

5. Document:
   - none (the playbook is the documentation)
```

### Step 2: Teach Finalize and Pre-Flight the Follow-Ups Commit (task)

**NOTE**: A follow-ups finalize starts on a clean tree, which today's finalize refuses: `bpe/agents/step-executor.md` finalize step 1 aborts when `git status --short` is EMPTY, and the Mode contracts table in `step-executor-protocol.md` says finalize starts dirty.
The agent's procedure moves to the protocol in Section 10; this step changes only what must change for the commit to work.
The `/bpe:goal` pre-flight treats a branch with an "Apply final sweep fixes" commit as finished.

```text
1. Scope:
   - Artifact(s): bpe/references/step-executor-protocol.md, bpe/agents/step-executor.md, bpe/skills/goal/SKILL.md
   - Desired end state: the executor's finalize contract has a follow-ups case that starts clean and commits only the session summary; pre-flight counts either sweep commit as a finished run.

2. Tooling:
   - Skills: plugin-dev:agent-development, plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - bpe/references/step-executor-protocol.md "## Mode contracts" table, finalize column, "Tree state at start": "dirty (clean for a sweep follow-ups finalize)".
   - "Per-mode additions", the "`finalize` with `Step: sweep`" bullet: add the follow-ups case. A `Step: sweep` finalize whose tree is clean and whose prompt carries an `Info findings:` block commits only the new session summary (slug `goal-final-sweep`), with the subject "Record final sweep follow-ups", the findings in the commit body, and one `## Follow-Ups` bullet per finding; it reports `TodoDelta: none`.
   - "### Finalize Detail": after "The tree-state check expects a non-empty `git status --short`, since an empty one means there is nothing to commit.", add "except a `Step: sweep` finalize with an `Info findings:` block, where the session summary is the change."
   - bpe/agents/step-executor.md, "## Mode: finalize" step 1: "abort with `Failure:` if EMPTY" gains "(a `Step: sweep` dispatch with an `Info findings:` block may start clean)". Step 3's `Step: sweep` sentence: for a follow-ups finalize, stage only the summary.
   - bpe/skills/goal/SKILL.md "## Step 1: Pre-Flight Checks": the sweep-commit check becomes `git log --format=%s "$(git merge-base main HEAD)"..HEAD | grep -cE '^(Apply final sweep fixes|Record final sweep follow-ups)$' || echo 0` (Section 4 replaces `main`). The refusal bullet reads "a commit with the subject "Apply final sweep fixes" or "Record final sweep follow-ups" exists on the branch since main", and the sentence about a branch whose earlier sweep returned clean says a clean sweep with new info findings commits them and one with none commits nothing.
   - Grep bpe/ for "Apply final sweep fixes" and check each hit still reads right beside the new subject.

4. Verify:
   - grep -n "Record final sweep follow-ups" bpe/references/step-executor-protocol.md bpe/skills/goal/SKILL.md bpe/agents/step-executor.md && uv run pytest -q tests/test_agent_prompts.py

5. Document:
   - none (the protocol is the documentation; README in Section 11)
```

## Section 4: The Default Branch for the Sweep's Merge Base

**Tools:**
- Skills: python:python, plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** default-branch

### Step 1: Add goal-state.py base

**NOTE**: #69 item 28.
`git merge-base main HEAD` is hard-coded in `bpe/agents/final-validator.md` (twice), in "## Final Sweep" (twice), and in the `/bpe:goal` pre-flight sweep-commit check; a repo whose default branch is not `main` gets a failing or wrong merge base.
One place resolves the default branch: a new `base` subcommand in `bpe/scripts/goal-state.py`, read-only, so the validators may run it.
Resolution order: `refs/remotes/origin/HEAD` when it is set (`git symbolic-ref --quiet refs/remotes/origin/HEAD`), else a local `main`, else a local `master`; none of them is exit 1.
The `repo` fixture in tests/test_goal_state.py starts on branch `work`; tests create the other branches and refs themselves with the fixture's `git` helper.

```text
1. RED: Write tests first in tests/test_goal_state.py, new class TestBase:
   - Test that with refs/remotes/origin/trunk set to the fork commit (git update-ref) and refs/remotes/origin/HEAD pointing at it (git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/trunk), and a commit on work after the fork, base prints the fork commit id and exits 0.
   - Test that origin/HEAD wins over a local main that points somewhere else.
   - Test that with no origin/HEAD and a local master only, base uses master.
   - Test that with no origin/HEAD and both main and master, base uses main.
   - Test that it prints the merge base, not the default branch's tip: commit on main after the fork, and base still prints the fork commit.
   - Test that with no origin/HEAD, no main, and no master, base exits 1 and stderr names what it tried (origin/HEAD, main, master).
   - Test that base changes nothing: the real index bytes and the output of git status --porcelain are the same before and after.

2. Document base:
   - bpe/scripts/goal-state.py module docstring: add "goal-state.py [--state PATH] base" to Usage and a "base" entry: prints the merge base of HEAD and the default branch, which is origin/HEAD when set, else main, else master; exit 1 when none exists; reads only, so a validator may run it.

3. GREEN: Write minimal code to make the tests pass:
   - Add default_branch(repo) -> str (raises GoalStateError naming the three refs it tried) and merge_base(repo) -> str, using the existing git() helper; add the "base" subparser; handle it in run() before the state file is read, as "tree" is.

4. RED: Add integration tests:
   - In TestSubprocess, run the script by path in a tmp repo with main and a feature branch and assert stdout is the fork commit and the exit code is 0; and in a repo with only work, assert exit 1 with a message on stderr.

5. GREEN: Wire nothing else; the call sites move in Step 2.

6. REFACTOR: Keep default_branch() and merge_base() under 20 lines each with Google-style docstrings like their neighbors.

7. Update documentation: docstring only.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_state.py`, then `just check`.
```

### Step 2: Point the Sweep and Pre-Flight at goal-state.py base (task)

**NOTE**: The validators' allowed-git list in "## Probes and the Scratch Copy" names `goal-state.py tree`; `base` is read-only and joins it.

```text
1. Scope:
   - Artifact(s): bpe/agents/final-validator.md, bpe/references/validator-protocol.md, bpe/skills/goal/SKILL.md, tests/retired-phrases.txt
   - Desired end state: no shipped file hard-codes main as the branch base; each call site runs goal-state.py base.

2. Tooling:
   - Skills: plugin-dev:agent-development, plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - bpe/agents/final-validator.md, "## Differences from bpe:validator" items 1 and 5: replace `$(git merge-base main HEAD)` with `$(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)`.
   - bpe/references/validator-protocol.md "## Final Sweep": the same replacement in task 2's `git diff --name-only --diff-filter=A ...` command and in the `Diff source:` field.
   - bpe/references/validator-protocol.md "## Probes and the Scratch Copy", Allowed git: add `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base` beside `goal-state.py tree`.
   - bpe/skills/goal/SKILL.md "## Step 1: Pre-Flight Checks": the sweep-commit check uses `"$(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)"..HEAD`; add `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base` to the parallel checks, and a refusal bullet: when it exits 1, tell the user "No default branch found (origin/HEAD, main, or master); the final sweep needs one to diff against. Run `git remote set-head origin --auto` or create the branch." The "since main" wording in the finished-run refusal becomes "since the default branch".
   - tests/retired-phrases.txt: append "merge-base main HEAD".
   - Grep bpe/, README.md, and CLAUDE.md for "merge-base main" and "since main" and fix every hit.

4. Verify:
   - ! grep -rn "merge-base main" bpe README.md CLAUDE.md && grep -c "goal-state.py base" bpe/agents/final-validator.md bpe/references/validator-protocol.md bpe/skills/goal/SKILL.md && uv run pytest -q tests/test_retired_phrases.py tests/test_agent_prompts.py

5. Document:
   - none (README and CLAUDE.md in Section 11)
```

## Section 5: Run Report Passes and Stops

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** run-report

### Step 1: Count a Cold Redispatch After a Failed Length-Cap Resend as the Same Pass

**NOTE**: #66, the goal-run-report comment, first and second notes.
Per Turn step 5 says a cold validator redispatch after a SendMessage resend that errors or returns no block belongs to the same pass; `Batch.passes` in `bpe/scripts/goal-run-report.py` counts every non-continuation validator dispatch through `is_review_pass()`, so it counts that redispatch as a second pass.
Only `is_review_pass()`'s own docstring says a continuation is never a pass; the module docstring's Passes entry does not.
tests/test_goal_run_report.py builds transcripts with `RunBuilder` (`dispatch`, `send`, `say`) and reads batches with `load_batches`; `test_a_resend_to_the_validator_is_not_a_second_pass` is the neighbor to copy.

```text
1. RED: Write tests first in tests/test_goal_run_report.py, class TestByBatch:
   - test_a_cold_redispatch_after_a_failed_resend_is_the_same_pass: implement at 0, validator dispatch at 2 (agent_type bpe:validator), send at 3 to agent02 ("Shorten the findings fields"), a second cold validator dispatch at 5, finalize at 8; assert batch.passes == 1.
   - test_a_validator_after_a_fix_is_a_new_pass_even_after_a_resend: implement, validator, resend to the validator, executor fix (send to agent01), validator, finalize; assert batch.passes == 2.
   - test_a_final_validator_redispatch_after_a_resend_is_the_same_sweep_pass: the same shape with agent_type bpe:final-validator after the last finalize; assert the sweep batch has passes == 1.

2. Document the Passes rule:
   - Module docstring, the Passes entry under "The By Batch table": a continuation is never a pass, and a cold validator dispatch whose previous dispatch in the batch is a continuation to a validator agent (a length-cap resend that errored or returned no block) is the same pass.

3. GREEN: Write minimal code to make the tests pass:
   - Change Batch.passes to walk self.dispatches in start order and skip a review pass whose previous dispatch is a continuation with "validator" in its subagent_type. Keep is_review_pass() as the per-dispatch test.

4. RED: Add integration tests:
   - In TestByBatchMain, run main() on a fixture with the resend-then-redispatch shape and assert the By Batch row prints Passes 1 and Pass 3 no.

5. GREEN: No further wiring; print_by_batch() reads Batch.passes.

6. REFACTOR: If sweep_findings() or name_batches() also treat each validator dispatch as its own pass, check they still read the right block; change nothing that has no test.

7. Update documentation: the docstring only; spec.md changes at the fold-in.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_run_report.py`, then `just check`.
```

### Step 2: Show Every Stop in a Batch's Window

**NOTE**: #66, the goal-run-report comment, third note; decided: Stop shows every stop in the batch's window, comma-separated, not only the first.
`build_batches()` sets `batch.stop` with `next(...)` over `events.stops`, so a RESUME followed by a CHECKPOINT in one batch shows `resume` only.
With the stop clause gone (Section 1), a stop-hook re-prompt makes the orchestrator repeat its block, so one stop can be several messages; a label that repeats with no dispatch started between the two messages is one stop.

```text
1. RED: Write tests first in tests/test_goal_run_report.py, class TestByBatch:
   - test_a_resume_then_a_checkpoint_in_one_batch_shows_both: implement at 0, validator at 2, say RESUME_LINE at 3, implement at 10 (rerun), validator at 12, finalize at 15, say "CHECKPOINT: Context: 91% of 1M." at 16; assert batch.stop == "resume, checkpoint".
   - test_a_repeated_block_with_no_dispatch_between_is_one_stop: implement at 0, say RESUME_LINE at 3, 4, and 5; assert batch.stop == "resume".
   - test_the_same_stop_twice_with_a_dispatch_between_is_listed_twice: implement, say RESUME_LINE, implement (rerun), say RESUME_LINE; assert batch.stop == "resume, resume".
   - Keep the parametrized test_stop_reads_the_first_stop_message_after_the_last_dispatch cases passing (each has one stop); rename it to test_stop_reads_the_stop_messages_after_the_last_dispatch.

2. Document the Stop column:
   - Module docstring, Stop entry: every stop label in the batch's window, in order and comma-separated; a label repeated with no dispatch started between the two messages is one stop; empty when the window has none.

3. GREEN: Write minimal code to make the tests pass:
   - In build_batches(), collect the window's labels in order, drop a label equal to the previous kept one when no dispatch of the batch started between their timestamps, and join with ", ".

4. RED: Add integration tests:
   - In TestByBatchMain, run main() on a two-stop batch and assert the printed row's Stop cell is "resume, checkpoint".

5. GREEN: No further wiring; print_by_batch() prints batch.stop.

6. REFACTOR: Move the window scan into its own function (for example stops_in_window(events, start, end, dispatch_starts)) under 30 lines.

7. Update documentation: docstring only.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_goal_run_report.py`, then `just check`.
```

## Section 6: Validator Eval Fixes

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** eval-fixes

### Step 1: Remove the Agent-Tool Fallback From the Validator Eval

**NOTE**: #66 F, first bullet; decided: remove the fallback.
`tests/eval/run_validator_eval.py` selects the validator with `--agent` when `supports_agent_option()` finds it in `claude --help`, and otherwise builds a parent prompt that dispatches `bpe:validator` through the Agent tool (`build_command(..., use_agent_option=False)`); the fallback has never run against a model.
After this step the eval requires `--agent`: when `claude --help` lists none, it exits 2 with a clear message, in a real run and in a dry run alike.
A dry run whose `claude --help` cannot run at all keeps today's behavior (prints the plan, exit 0), since `test_prints_the_plan_and_calls_nothing` points `--claude` at a missing file.
tests/test_run_validator_eval.py drives the script with `FAKE_CLAUDE`; `FAKE_AGENT=0` makes its help list no `--agent`.

```text
1. RED: Write tests first in tests/test_run_validator_eval.py:
   - Replace TestDryRun.test_reports_the_fallback_path_when_the_help_lists_no_agent_option with test_a_help_with_no_agent_option_exits_two: FAKE_AGENT=0, main(["--dry-run", "--claude", fake]) returns 2 and stderr says the claude CLI lists no --agent option and the eval needs it.
   - Replace TestFullRun.test_the_fallback_path_runs_when_the_help_lists_no_agent_option with test_a_run_with_no_agent_option_exits_two_before_any_run: FAKE_AGENT=0, a full run returns 2, and log_entries(tmp_path) is empty (only --help ran, and the fake logs nothing for --help).
   - Delete TestPromptAndCommand.test_the_fallback_path_dispatches_through_the_agent_tool and test_use_agent_option_cannot_be_passed_positionally.
   - Change test_the_agent_option_path_selects_the_validator_and_sends_the_prompt_on_stdin, test_the_spawned_session_disables_the_installed_plugin_of_the_same_name (no longer parametrized), and TestModel.test_the_model_is_passed_to_claude to call build_command("claude", "PROMPT", model=...) with no use_agent_option, and add an assertion that "Agent" is not in the --allowedTools value.

2. Document the eval:
   - tests/eval/run_validator_eval.py module docstring: the validator is selected with --agent; a claude whose help lists no --agent is a setup problem (exit 2).
   - tests/fixtures/seeded/README.md "## Running the Eval": replace "It selects the validator with `--agent` when `claude --help` lists that option, and otherwise with a parent prompt that dispatches it through the Agent tool." with the --agent requirement and the exit 2. Also fix #69 item 13 here: "It is not part of `just check`, and the loop only checks that the dry run exits 0." becomes "It is not part of `just check`; a test inside `just check` checks that the dry run exits 0."

3. GREEN: Write minimal code to make the tests pass:
   - Remove the use_agent_option parameter from build_command() and run_once(), and the parent-prompt branch; build_command() always appends --agent bpe:validator and returns the prompt as stdin.
   - In main(), when supports_agent_option() returns False, print "validator-eval: <claude> --help lists no --agent option; the eval selects bpe:validator with --agent and has no other path" to stderr and return EXIT_SETUP, before the dry-run branch. Keep the EvalError path as it is.

4. RED: Add integration tests:
   - TestDryRun.test_honors_the_options still passes and its output still names "--agent bpe:validator".

5. GREEN: Wire print_plan() to print "selecting the validator with --agent bpe:validator" with no other branch.

6. REFACTOR: Remove any constant or helper only the fallback used.

7. Update documentation with the CLAUDE.md lines in Section 11.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_run_validator_eval.py`, then `just check`.
```

### Step 2: Port the First-Review Patch Build to tests/eval

**NOTE**: #66 F, fourth bullet; decided: a Python port under `tests/eval/`, stdlib only, typed, argparse with paired short and long flags, no PEP 723 header (tests/ does not ship).
The source is `.ai-sessions/research/build-first-review.sh` (committed before the run; see "How This Plan Runs"): it copies `tests/fixtures/seeded/base/`, commits it, writes the seeded `--by-name` change, and writes six patches: first-review's `change.patch`, `fix-class.patch`, `fix-bug.patch`, and `fix-readme.patch`, and fix-regression's `first-review.patch` (a copy of first-review's change) and `change.patch`. `fix-regression/fix-negatives.patch` is not built by it.
The shell script also formats and lints the scratch tree before taking the diff; the port leaves that out, and the byte-for-byte test shows whether the heredoc text was already formatted.
Use `fixture_repo.git()` and `fixture_repo.GIT_QUIET` for every git call; if a byte mismatch traces to diff settings in the user's git config, pin those settings with `-c` flags in the script and record it in `.ai-sessions/implementation-notes.md`.

```text
1. RED: Write tests first in tests/test_build_fixture_patches.py (load tests/eval/build_fixture_patches.py by path with importlib, tests/eval on sys.path, as tests/test_run_validator_eval.py loads its module):
   - Test that main(["--output-dir", str(tmp_path / "out")]) returns 0 and writes exactly six files: first-review/{change,fix-class,fix-bug,fix-readme}.patch and fix-regression/{first-review,change}.patch.
   - Test, parametrized over those six, that each produced file is byte-identical (read_bytes) to the committed one under tests/fixtures/seeded/.
   - Test that a run with no --output-dir exits 2 (argparse) and writes nothing.
   - Test that the repo's git status --porcelain is the same before and after a run into tmp_path (the script never writes into the repo unless the output path points there).

2. Document the script:
   - tests/eval/build_fixture_patches.py: two ABOUTME lines and a module docstring saying what it builds, from which base, that -o/--output-dir is required, that the scratch work happens in a tempfile directory, and that fix-negatives.patch is not built here.
   - tests/fixtures/seeded/README.md: a short "## Rebuilding the Patches" section naming the command `uv run python tests/eval/build_fixture_patches.py --output-dir <dir>` and saying the test keeps it byte-identical to the committed patches.

3. GREEN: Write minimal code to make the tests pass:
   - Port the shell script step by step: copy BASE_DIR (ignoring fixture_repo.IGNORED_COPY_NAMES) into a tempfile directory, git init and commit; write tally/by_name.py and the test additions with the exact text of the heredocs; apply each swap with a replace_once(path, old, new) helper that raises when old does not occur exactly once; stage and write `git diff --cached HEAD` as change.patch and copy it to fix-regression/first-review.patch; commit; then build fix-class, fix-bug, fix-regression's change, and fix-readme with the same swaps and `git diff`, restoring with `git checkout -- .` between them as the shell script does.
   - Flags: -o/--output-dir (required), -b/--base (default fixture_repo.BASE_DIR).
   - Set PYTHONDONTWRITEBYTECODE=1 for any subprocess.

4. RED: Add integration tests:
   - Run the script through `uv run python tests/eval/build_fixture_patches.py --output-dir <tmp>` as a subprocess and assert exit 0 and the same six files.

5. GREEN: Wire the module into TestDocstrings in tests/test_run_validator_eval.py by adding "build_fixture_patches" to its parametrize list.

6. REFACTOR: Keep each patch's build in its own function under 40 lines; the long file texts are module constants.
   - Then delete .ai-sessions/research/build-first-review.sh with git rm, since the port reproduces it, and point any note that names it (grep .ai-sessions/research/ and tests/) at tests/eval/build_fixture_patches.py.

7. Update documentation: the fixtures README section from sub-step 2.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_build_fixture_patches.py tests/test_run_validator_eval.py`, then `just check`.
```

## Section 7: The Loop Harness

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** loop-harness

### Step 1: Return Canned Findings for the Stand-In Validator

**NOTE**: #66 B; decided: the plan builds the harness and the owner runs it live afterward.
The method that worked is in `.ai-sessions/research/scratch-goal-runs-0.7.5.md` (run 3): a scratch copy of `bpe/` whose `agents/validator.md` is a stand-in that returns a canned block.
This step builds the script the stand-in runs; Step 2 builds the stand-in and the scratch project.
Each block must pass `validate-findings.py` and carry the top-level `tree` (from `goal-state.py tree` in the scratch repo), `batch`, and `probes_dir`, because after Section 2 a block with no `tree` fails `check-block`.
Scenarios, by pass: `pass3-warn` is block, block, warn (a pass-3 warn that finalizes); `pass3-block` is block, block, block (a pass-3 block that stops with RESUME); `confined` is a warn on README.md at pass 1 and clean after (a confined fix that finalizes unconfirmed); `red-finalize` is clean at every pass, and at pass 1 it arms a one-shot flag that makes the next test run fail (a red finalize that recovers).
The sweep gets a clean block in every scenario, so no sweep fix pass runs.

```text
1. RED: Write tests first in tests/test_loop_eval.py (load tests/eval/canned_findings.py by path with importlib, tests/eval on sys.path):
   - Test, parametrized over every scenario and pass 1 to 3, that the printed block (inside a ```findings fence) passes bpe/scripts/validate-findings.py with exit 0.
   - Test the verdict sequences: pass3-warn gives block, block, warn; pass3-block gives block, block, block; confined gives warn, clean, clean; red-finalize gives clean, clean, clean.
   - Test that the confined scenario's pass-1 finding names README.md, is a warn, and carries a one-line suggested_fix.
   - Test that each block finding names a rule and carries evidence {"consequence": ...}, and that each finding in pass3-warn and pass3-block names a different file or rule per pass, so each fix round has something new to change.
   - Test that in a tmp_path git repo the block's "tree" equals the output of goal-state.py tree run there, "batch" equals the --batch value, and "probes_dir" is an existing absolute directory outside the repo.
   - Test that red-finalize at pass 1 creates <flag-dir>/fail-next-test-run and <flag-dir>/armed, that a second pass-1 call with armed present creates no new fail flag, and that no other scenario creates either file.
   - Test that --sweep prints a clean block with "validator": "bpe:final-validator" for every scenario.
   - Test that --iter 4 and an unknown --scenario exit 2.

2. Document the script:
   - tests/eval/canned_findings.py: two ABOUTME lines and a module docstring: what each scenario returns at each pass, the flag files, and that it runs inside the stand-in validator, from the scratch repo's root.

3. GREEN: Write minimal code to make the tests pass:
   - A SCENARIOS mapping from name to the three verdicts; a build_block(scenario, iteration, batch, tree, probes_dir) function; findings for block and warn passes on tally/cli.py, README.md, and tests/test_tally.py, each asking for a small real change to the --count feature the scratch plan builds (help text, README line, a test of the empty file), never for a comment about the pass.
   - Flags: -s/--scenario (choices), -i/--iter (1 to 3), -b/--batch, -g/--goal-state (path to the copy's goal-state.py), -f/--flag-dir, -w/--sweep.
   - Get tree by running goal-state.py tree in the current directory; make probes_dir with tempfile.mkdtemp(prefix="loop-eval-probes-").
   - Print the block inside a ```findings fence and nothing else.

4. RED: Add integration tests:
   - Run the script as a subprocess in a tmp_path repo and pipe the fenced block through validate-findings.py; assert exit 0.

5. GREEN: No further wiring; Step 2 points the stand-in at this script.

6. REFACTOR: Keep the finding texts as module constants.

7. Update documentation: add "canned_findings" to the TestDocstrings parametrize list in tests/test_run_validator_eval.py.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, then `just check`.
```

### Step 2: Build the Scratch Plugin Copy and Project

**NOTE**: The stand-in is built at run time from the shipped `bpe/agents/validator.md`: its frontmatter is kept as it is (the `model:` line included), and its body is replaced by `tests/eval/loop/stand-in-validator.md` with the paths filled in.
The real `final-validator.md` tells its agent to read `agents/validator.md` and follow it, so the stand-in body also covers the sweep: when the prompt says `Section: all`, it runs the script with `--sweep`.
Render goal.md with the copy's own `scripts/render-artifact.py goal`, so the playbook path in it points at the copy.
The test command is a wrapper script in the scratch directory that runs the project's tests and fails once when the red-finalize flag is armed.
Scratch commits use `fixture_repo.GIT_QUIET`; the bare remote lets the executor's push succeed.

```text
1. RED: Write tests first in tests/test_loop_eval.py (load tests/eval/run_loop_eval.py by path with importlib):
   - Test that build_plugin_copy(scenario, scratch) copies bpe/ so that every file except agents/validator.md is byte-identical to the repo's (filecmp over the tree, ignoring __pycache__), and that the copy's agents/validator.md has the repo validator.md's frontmatter unchanged and a body holding the absolute paths of canned_findings.py, the copy's goal-state.py, the flag directory, and the scenario name.
   - Test that the repo's bpe/ is unchanged after the copy (git status --porcelain bpe/ is empty in this repo before and after).
   - Test that build_project(scratch, plugin_copy) makes a git repo on branch loop-eval with a clean tree, an upstream on a local bare remote, the fixture base files, a .gitignore listing commit-msg.md, goal.md, and .ai-sessions/implementation-notes.md, and a plan.md and todo.md for which the copy's check-artifacts.py exits 0.
   - Test that the scratch plan has one section whose Tools block is not the literal "**Tools:** none" (Skills: python:python), a "**Batch:** count" line, and one Feature step that adds a --count option.
   - Test that render_goal(project, plugin_copy, test_cmd) returns text under 4000 characters that holds the full-mode condition with the wrapper as the test command and Branch: loop-eval, and the copy's references path, not the repo's.
   - Test that the wrapper exits 0 when the project's tests pass and no flag exists, and that with fail-next-test-run present it exits 1 once, prints a line starting "FAILED", deletes the flag, and exits 0 on the next call.

2. Document the harness:
   - tests/eval/run_loop_eval.py: two ABOUTME lines and a module docstring: what it builds, that it costs tokens, the four scenarios, and what it cannot reach (pointing at tests/eval/loop/note-template.md).
   - tests/eval/loop/stand-in-validator.md: the stand-in body as a string.Template. It says: you are a stand-in for bpe:validator used only by tests/eval/run_loop_eval.py; you review nothing; read the Iteration: and Section: lines of the dispatch prompt; from the repo root run `python3 $canned_script --scenario $scenario --iter <Iteration> --batch count --goal-state $goal_state --flag-dir $flag_dir`, adding `--sweep` when Section is all; output its stdout exactly and nothing after it.

3. GREEN: Write minimal code to make the tests pass:
   - build_plugin_copy(), build_project(), render_goal(), and write_test_wrapper() in tests/eval/run_loop_eval.py; the project copies fixture_repo.BASE_DIR the way fixture_repo does, commits it on main, pushes to the bare remote, then creates loop-eval and pushes it with -u.
   - The wrapper runs `<sys.executable> -m pytest -q -p no:cacheprovider` in the project with PYTHONDONTWRITEBYTECODE=1, so it uses this repo's environment.
   - The condition is the full-mode condition from bpe/skills/goal/SKILL.md "## Step 2: Build the Goal Condition" with <test-cmd> and <branch> filled in.

4. RED: Add integration tests:
   - Build a copy and a project for each scenario in tmp_path and assert the copy's validate-findings.py accepts what the stand-in's command line prints when run by hand in the project (call canned_findings.py with the same arguments the stand-in body names).

5. GREEN: Wire the four builders behind one prepare_scenario(scenario, scratch) that returns the project path, the copy path, and the goal text.

6. REFACTOR: Keep the plan text and the condition template as module constants.

7. Update documentation: add "run_loop_eval" to the TestDocstrings parametrize list in tests/test_run_validator_eval.py.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, then `just check`.
```

### Step 3: Run a Scenario and Report the Paths Reached

**NOTE**: The command that worked (`.ai-sessions/research/scratch-goal-runs-0.7.5.md`, "## Setup"): `claude -p "/goal <text of goal.md>" --plugin-dir <copy> --settings '{"enabledPlugins":{"bpe@bpe":false}}' --model opus --permission-mode dontAsk --allowedTools Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,ToolSearch,SendMessage,TaskStop`, with stdin from /dev/null.
The condition is inline because a headless `/goal @goal.md` does not expand the file.
Do not pass `--no-session-persistence`: the report reads the session transcript.
Find the transcript by session id under the projects directory (default `~/.claude/projects`, a `--projects-dir` option for tests): pass `--session-id <uuid4>` when `claude --help` lists it (check with `claude --help`, which calls no model), else read `session_id` from the `--output-format json` envelope, and record which in `.ai-sessions/implementation-notes.md`.
A pass-3 block stop is re-prompted by the stop hook with no clause to accept it, so that scenario may end only at the timeout; a timed-out run still has its transcript read.
Read the transcript through `bpe/scripts/goal-run-report.py`, loaded by path with importlib, using the same functions its `main()` calls to build batches; never parse its printed tables.
Nothing in `just check` calls a model: tests use a fake claude (the FAKE_CLAUDE pattern in tests/test_run_validator_eval.py) and `--dry-run`.

```text
1. RED: Write tests first in tests/test_loop_eval.py:
   - Test that build_command(claude, plugin_copy, goal_text, model, session_id) has -p, the argument "/goal " + goal_text (and no "@goal.md"), --plugin-dir <copy>, --model opus by default, --settings disabling bpe@bpe, --permission-mode dontAsk, the allowed tools list above, and no --no-session-persistence.
   - Test reached(scenario, summary) on hand-built BatchSummary values (passes, stop, kinds, committed): pass3-warn needs passes 3, no stop, and a commit; pass3-block needs passes 3 and "resume" in stop with no commit; confined needs passes 1, a fix-kind dispatch, and a commit; red-finalize needs two or more finalize-kind dispatches and a commit. Test one near miss for each (for example confined with passes 2 is not reached).
   - Test find_transcript(projects_dir, session_id) finds <projects_dir>/<any>/<id>.jsonl and returns None when there is none.
   - Test that main(["--dry-run", "--claude", <missing path>]) returns 0, prints each scenario with its command line, and builds nothing.
   - Test that a full run with the fake claude (which writes no transcript) returns 1 and reports "no transcript" for the scenario, and that a fake claude that exits non-zero is reported, not raised.
   - Test that bad options (--scenario unknown, --timeout 0) exit 2.

2. Document the report:
   - Module docstring: options (-s/--scenario, default all; -c/--claude; -M/--model, default opus; -t/--timeout, default 1800 seconds per scenario; -p/--projects-dir; -d/--dry-run), exit codes (0 every requested scenario reached, 1 one was not, 2 bad options or a setup problem), and the printed table (scenario, reached, passes, stop, commits, minutes, cost when the envelope has it, scratch path).

3. GREEN: Write minimal code to make the tests pass:
   - build_command(), find_transcript(), summarize(transcript, project) that loads goal-run-report.py and returns the BatchSummary of the batch named count (or batch-1), counting commits on loop-eval since main with git log, and reached().
   - main(): for each scenario, prepare_scenario(), run the command with the timeout (subprocess.run with timeout; on TimeoutExpired keep going), find and summarize the transcript, print the table, keep every scratch directory and print its path.

4. RED: Add integration tests:
   - Write a small transcript with the RunBuilder shape from tests/test_goal_run_report.py (copy only the entry shapes the test needs: an implement dispatch, a validator dispatch, a finalize dispatch) into a fake projects dir under the fake session id, and assert summarize() reads passes 1 and the finalize kind from it.

5. GREEN: Wire summarize() into main() so a real run prints the reached table.

6. REFACTOR: Keep each function under 40 lines; the scenario expectations live beside SCENARIOS in one table.

7. Update documentation: docstring only; the recipe and the note template come in Step 4.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_loop_eval.py`, `uv run python tests/eval/run_loop_eval.py --dry-run`, then `just check`.
```

### Step 4: Add the loop-eval Recipe and the Research Note Template (task)

**NOTE**: The research note template lists the paths the harness cannot reach and why, so the owner's note after the live run records them as untested rather than leaving them out.

```text
1. Scope:
   - Artifact(s): justfile, tests/eval/loop/note-template.md (new), tests/fixtures/seeded/README.md, tests/test_loop_eval.py
   - Desired end state: `just loop-eval` runs the harness; a template exists for the owner's note; the fixtures README says how to run it and what it costs.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: just, uv

3. Do the work:
   - justfile: add, after validator-eval, a comment line "# Costs tokens: runs headless goal loops on a scratch copy of bpe/ with a stand-in validator. Not part of `check`." and the recipe `loop-eval *args:` running `uv run python tests/eval/run_loop_eval.py {{args}}`.
   - tests/eval/loop/note-template.md: Title Case headings "# Loop Eval <date>", "## Setup" (commit, command, model), "## Paths Reached" (a table with one row per scenario: Scenario, Reached, Passes, Stop, Commits, Minutes, Cost), "## Paths the Harness Cannot Reach" with one row each and its reason: a tree-check violation (a stand-in that writes to the tree would be the validator that writes to the tree which spec.md's Non-goals rule out); an interrupted dispatch (a headless claude -p run gives no handle to kill one subagent and keep the session); a fresh-context resume (it needs a stop, a /clear, and a second /goal in the same session, and the harness runs one headless session per scenario); a sweep fix pass (the stand-in returns a clean block for every sweep); a CHECKPOINT (the context-check thresholds sit at 90 and 95 percent of a 1,000,000-token window, out of reach for a one-step project); step and section modes (the harness runs full mode only). Then "## Headless Turns" (how many goal_status verdicts each run had, for the one-dispatch-per-turn note) and "## Cost".
   - tests/fixtures/seeded/README.md: a "## Running the Loop Eval" section: `just loop-eval`, `just loop-eval --scenario confined`, `just loop-eval --dry-run`; that it costs tokens (the 0.7.5 scratch runs cost about $3 each on opus); that the owner copies tests/eval/loop/note-template.md to .ai-sessions/research/ and fills it in.
   - tests/test_loop_eval.py: add test_the_justfile_recipe_runs_the_dry_run_cleanly, running `uv run python tests/eval/run_loop_eval.py --dry-run` from the repo root and asserting exit 0, as tests/test_run_validator_eval.py does for the validator eval.

4. Verify:
   - just --list | grep -n loop-eval && test -s tests/eval/loop/note-template.md && grep -n "## Paths the Harness Cannot Reach" tests/eval/loop/note-template.md && just check

5. Document:
   - The fixtures README section above; CLAUDE.md in Section 11.
```

## Section 8: Stale Claims That Are Behavior

**Tools:**
- Skills: python:python, plugin-dev:hook-development, plugin-dev:skill-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** claims-behavior

### Step 1: Find the Per-Project Profile From the Repo Root

**NOTE**: #69 item 7.
`profile_file_exists()` in `bpe/hooks/profile-check.py` checks `<cwd>/.claude/bpe.local.md`, while `model-profiles.md`, `profile-check.md`'s procedure, and the injected text say "at the repo root"; a session started in a subdirectory misses the per-project file.
The fix walks up from cwd to the nearest directory that holds `.git` (a directory or a file) and looks there; outside a repo it keeps today's cwd lookup.
The hook stays dependency-free and keeps its exit contract (always exit 0, silent on bad input); keep its syntax as it is so it imports on the same Python versions it does now.
No test covers the hook today.

```text
1. RED: Write tests first in tests/test_profile_check.py (new; run bpe/hooks/profile-check.py as a subprocess with stdin JSON and HOME set to tmp_path / "home" so no real ~/.claude/bpe.local.md is read):
   - Test that with <repo>/.git and <repo>/.claude/bpe.local.md, a /bpe:plan prompt whose cwd is <repo>/sub/dir prints a hookSpecificOutput object naming plan.
   - Test that the same prompt from <repo> itself still prints it.
   - Test that with no profile file anywhere it prints nothing and exits 0.
   - Test that a .claude/bpe.local.md in a directory above the repo root is not read (nothing printed).
   - Test that outside any git repo, a .claude/bpe.local.md in cwd is still found.
   - Test that a .git file (a worktree or submodule) marks the root like a .git directory.
   - Test that a prompt that is not a /bpe:<name> invocation prints nothing, and that non-JSON stdin prints nothing and exits 0.

2. Document the lookup:
   - bpe/hooks/profile-check.md: line 12's "`.claude/bpe.local.md` under the session's `cwd`" becomes "`.claude/bpe.local.md` at the repo root (the nearest directory at or above the session's cwd that holds `.git`, or cwd itself outside a repo)"; add the subdirectory case to the manual checks list.

3. GREEN: Write minimal code to make the tests pass:
   - Add repo_root(cwd) that walks up with os.path.dirname until a directory holds .git, returning cwd when none does; profile_file_exists() checks os.path.join(repo_root(cwd), ".claude", "bpe.local.md").

4. RED: Add integration tests:
   - Test that the injected text still says "at the repo root" (it now matches the lookup), so a later change to one side fails a test.

5. GREEN: No further wiring.

6. REFACTOR: Keep the helper under 15 lines with a docstring.

7. Update documentation: confirm bpe/references/model-profiles.md "at the repo root" lines need no change; fix any that now disagree.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_profile_check.py`, then `just check`.
```

### Step 2: Carry Todo Marks by Section and Title

**NOTE**: #69 item 19.
`render_todo()` in `bpe/scripts/render-artifact.py` keeps a step checked when `checked_titles()` finds its title on a `- [x]` line anywhere in the old todo.md, so two steps with the same title in different sections share their checked state.
Key the marks by (section heading, title) instead; a step whose section heading changed comes out unchecked, as a retitled step does today.
`TestTodo.test_checks_carry_over_by_title_and_retitled_steps_come_out_unchecked` and `test_repo_plan_reproduces_repo_todo_byte_for_byte` must keep passing.

```text
1. RED: Write tests first in tests/test_render_artifact.py, class TestTodo:
   - test_a_title_checked_in_one_section_stays_unchecked_in_another: a plan with "## Section 1: A" and "## Section 2: B", each holding "### Step 1: Write the docs (task)"; an old todo.md with only Section 1's item checked; assert the output has "- [x] Step 1: Write the docs" under Section 1 and "- [ ] Step 1: Write the docs" under Section 2.
   - test_a_step_under_a_renamed_section_comes_out_unchecked: the old todo.md checks the step under "## Section 1: A"; the plan renames the heading to "## Section 1: Alpha"; assert the step comes out unchecked.

2. Document the carry-over rule:
   - render-artifact.py module docstring, the todo entry: "a step whose title is checked there stays [x]" becomes "a step checked there under the same section heading and title stays [x]; a step whose title or section heading changed comes out unchecked".

3. GREEN: Write minimal code to make the tests pass:
   - Replace checked_titles() with checked_steps(todo_text) -> set[tuple[str, str]] that tracks the current "## " heading while reading; render_todo() tests (heading, step_title) membership.

4. RED: Add integration tests:
   - Run main(["todo", "--plan", plan, "--output", todo]) on the two-section plan with an existing todo.md and assert the written file keeps exactly the one check.

5. GREEN: No further wiring.

6. REFACTOR: Share the heading regex with plan_steps() if one fits both.

7. Update documentation: docstring only.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_render_artifact.py`, then `just check`.
```

### Step 3: Send Every spec.md Write Through Scratch, Check, Diff, and Confirm

**NOTE**: #69 item 21 (behavior, needs a test) and item 14 (the same path, in the plan skill).
`/bpe:retrofit --replace` proceeds in new-spec mode and step 5 ("**Write spec.md at the repo root.**") overwrites spec.md with no diff or confirm.
`/bpe:plan` "### Caching results to spec.md" appends `## External tool candidates` to spec.md directly, and that section is absent from "Spec Section Order (spec.md)" in `session-management.md` (`check-artifacts.py` already ignores it after Available tooling).
This repo tests skill text by reading the file (tests/test_issue_format.py reads the issue template); this step's test does the same.

```text
1. RED: Write tests first in tests/test_spec_writes.py (new):
   - test_retrofit_replace_shows_a_diff_before_it_overwrites: read bpe/skills/retrofit/SKILL.md, take the text of procedure step 5 (from "5. **Write spec.md at the repo root.**" up to the next "\n6. " or "## "), and assert it names --replace, "<scratch-dir>/spec.md", check-artifacts.py on the scratch copy, "diff -u spec.md <scratch-dir>/spec.md", and moving it over spec.md only after the user confirms.
   - test_plan_caches_tool_candidates_through_a_scratch_spec: read bpe/skills/plan/SKILL.md "### Caching results to spec.md" up to the next "##" heading and assert the same four markers.
   - test_the_section_order_names_external_tool_candidates: read bpe/references/session-management.md "## Spec Section Order (spec.md)" and assert it names "## External tool candidates" as optional and placed directly after "## Available tooling".

2. Document the rule:
   - bpe/references/session-management.md "## Spec Section Order (spec.md)": after the numbered list, add "`## External tool candidates` is optional. `/bpe:plan` writes it, directly after `## Available tooling`, to cache tool discovery results; it is not a canonical section and the checker ignores it there."

3. GREEN: Write minimal text to make the tests pass:
   - bpe/skills/retrofit/SKILL.md step 1: "If it exists and `--replace` is in $ARGUMENTS, proceed in new-spec mode; step 5 overwrites the file." becomes "...step 5 replaces the file only after the user confirms a diff."
   - bpe/skills/retrofit/SKILL.md step 5: open with "When spec.md does not exist, write it at the repo root. With `--replace`, write it to `<scratch-dir>/spec.md` (a `mktemp -d` directory), run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch-dir>/spec.md` and fix any hard failure, show `diff -u spec.md <scratch-dir>/spec.md`, and move it over spec.md only after the user confirms; on a no, leave spec.md as it was." Keep the rest of the step as it is.
   - bpe/skills/plan/SKILL.md "### Caching results to spec.md": the append becomes a write of the whole spec with the new section to `<scratch-dir>/spec.md`, a check-artifacts.py run on it, a `diff -u spec.md <scratch-dir>/spec.md`, and a move over spec.md only after the user confirms; on a no, keep the candidates for this run only and say so.

4. RED: Add integration tests:
   - Test that bpe/skills/retrofit/SKILL.md step 1 no longer says "step 5 overwrites the file".

5. GREEN: No further wiring.

6. REFACTOR: Share one helper in the test file that slices a Markdown file from a heading or numbered line to the next one.

7. Update documentation: README.md's retrofit row, if it says --replace overwrites, says it shows a diff first.

8. Verify meaningful test coverage and run `uv run pytest -q tests/test_spec_writes.py`, then `just check`.
```

## Section 9: Stale Claims in Wording

**Tools:**
- Skills: plugin-dev:skill-development, python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** claims-wording

### Step 1: Fix the Review Page and Issue Claims (task)

**NOTE**: #69 items 1 to 5.
Item 6 is a correction to issue #17's body, not to the repo, and is left out of the plan.
Item 13 was fixed in Section 6 Step 1, where the same README was edited.

```text
1. Scope:
   - Artifact(s): README.md, bpe/skills/review/SKILL.md, bpe/scripts/review-server.py, bpe/skills/apply-review/SKILL.md, bpe/references/issue-format.md
   - Desired end state: each file says what the review server and the apply-review skill do now.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: grep

3. Do the work:
   - Item 1, README.md "## Prerequisites", the /bpe:review bullet: replace "Otherwise it binds to `127.0.0.1`." with "When the tailnet address cannot be resolved it exits with the reason and does not fall back; pass `--bind 127.0.0.1` to serve on loopback." (bpe/skills/review/SKILL.md and review-server.py agree with this).
   - Item 2, bpe/skills/review/SKILL.md, the server bullet "Injects the save, scroll-spy, progress-bar, and decision-sync JavaScript into the HTML.": add the Copy JSON and Download JSON buttons beside Save, that neither runs the missing-comment check, and that a Save that fails on the network downloads the feedback instead. Add the same buttons to the "**Do NOT generate the save fetch logic...**" paragraph's list of what the server injects.
   - Item 3, bpe/scripts/review-server.py inject_save_script() docstring: replace "The review page template (the #17 generation path) ships only the Save button" with "The page the review skill writes ships only the Save button"; grep the file for any other "#17" and fix it the same way.
   - Item 4, bpe/skills/apply-review/SKILL.md frontmatter argument-hint: "/tmp/bpe-review-*-feedback.json" becomes "${TMPDIR:-/tmp}/bpe-review-*-feedback.json", matching the body. Add one sentence where the body names the temp directory: the server's PID and URL files are always under literal /tmp, and only the page and feedback paths follow $TMPDIR.
   - Item 5, bpe/references/issue-format.md example: "With every port busy it loops without a limit." becomes a statement that is true of the code and still motivates the example, for example "With every port busy it tries 50 ports before it exits, and the error does not say which ports it tried." Keep the example's title and Acceptance Criteria consistent with the new text.

4. Verify:
   - ! grep -n "Otherwise it binds to" README.md && grep -n "Copy JSON" bpe/skills/review/SKILL.md && ! grep -n "#17" bpe/scripts/review-server.py && grep -n "TMPDIR" bpe/skills/apply-review/SKILL.md | head -1 && ! grep -n "without a limit" bpe/references/issue-format.md && uv run pytest -q tests/test_issue_format.py tests/test_review_server.py

5. Document:
   - none
```

### Step 2: Fix the Setup, Profile, and Session Record Claims (task)

**NOTE**: #69 items 8 to 12.
For item 8, spec.md's Setup entry says `/bpe:init` offers to record the resolved command when the line is absent, so the reference changes to match the skill.
For item 11, the session-summary skill adds `## Deviations from Plan` and the template has no slot for it; this step puts it directly after `## Observations`, before `## Follow-Ups`.
For item 12, the trigger is the skill's: the section appears only when the dispatch carried an `Info findings:` block.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, bpe/skills/init/SKILL.md, bpe/skills/new-issue/SKILL.md, bpe/README.md, bpe/skills/session-summary/SKILL.md
   - Desired end state: the reference and the skills state one rule each for the verification command line, the Deviations from Plan section, and the Follow-Ups trigger; the two user-invoked skills have descriptions that read as what they do; bpe/README.md lists the three handoff verbs.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep, claude plugin validate

3. Do the work:
   - Item 8, bpe/references/session-management.md "## Available Tooling Section (spec.md)", Verification command field: replace "Written only when the project's tech stack matches none of the test-runner manifests `/bpe:goal` autodetects (...)" with: brainstorm and retrofit write it when no manifest matches; /bpe:init offers to record any resolved command when the line is absent and never changes an existing line; /bpe:goal's cascade reads the manifests first, so the field decides the command only when no manifest matches.
   - Item 9, bpe/skills/init/SKILL.md and bpe/skills/new-issue/SKILL.md frontmatter description: rewrite from the model-trigger form ("This skill should be used when the user asks to ...") to a plain statement of what the skill does, like the goal and plan skills' descriptions. Keep the facts each states (init: writes a bpe.local.md profile and fixes what /bpe:goal pre-flight refuses on, each write behind consent, and is not the built-in /init; new-issue: drafts an agent-ready issue and posts it only after confirmation). Leave disable-model-invocation and model lines as they are.
   - Item 10, bpe/README.md, the /bpe:handoff row: "Compact the current conversation into an ephemeral handoff document for a fresh agent" becomes a row that names create, continue, and close, as the root README does.
   - Item 11, bpe/references/session-management.md "### Session Summary Template": add a "## Deviations from Plan" section directly after "## Observations", marked optional, with one line saying it holds the bullets absorbed from `.ai-sessions/implementation-notes.md` for the step the summary covers and is left out when there are none. In bpe/skills/session-summary/SKILL.md, point the sentence that adds the section at the template for its position.
   - Item 12, the template's "_Optional. Leave this section out when the batch has no `info` findings._" becomes "_Optional. Leave this section out when the dispatch carried no `Info findings:` block._", matching the skill.

4. Verify:
   - grep -n "## Deviations from Plan" bpe/references/session-management.md && ! grep -n "This skill should be used" bpe/skills/init/SKILL.md bpe/skills/new-issue/SKILL.md && grep -n "continue" bpe/README.md | grep -n handoff && claude plugin validate ./bpe

5. Document:
   - none
```

### Step 3: Fix the Planning and Spec Skill Claims (task)

**NOTE**: #69 items 15 to 18 and 20.
Item 16: the Tools block has no network field, so the probe rule names what can need the network, the tools the block declares, which keeps spec.md's "unless the section's Tools block allows it" true.
Item 17: nothing tracks `--refresh-discover`, so the sentence goes.
Item 20: this repo's own spec shows the shape a dated answer takes ("Recorded 2026-12-08, when this spec was migrated to the canonical layout, in answer to ...:").
The "Starting Context Section" also claims the validator reads Starting context; that claim is a Deferred item in spec.md, so leave that sentence alone.

```text
1. Scope:
   - Artifact(s): bpe/skills/plan/SKILL.md, bpe/references/validator-protocol.md, bpe/scripts/render-artifact.py, bpe/scripts/check-artifacts.py, bpe/references/session-management.md
   - Desired end state: the Feature template names no repo-specific gate; the probe rule names no field that does not exist; no untracked future flag is promised; both script docstrings state every exit code; the Starting context definition says how a late answer is dated.

2. Tooling:
   - Skills: plugin-dev:skill-development, python:python
   - MCPs: none
   - External: grep, uv

3. Do the work:
   - Item 15, bpe/skills/plan/SKILL.md, Feature template sub-step 8: "Verify meaningful test coverage of YOUR application logic and run `just check`" becomes "...and run the project's verification command (the one /bpe:goal resolves)".
   - Item 16, bpe/references/validator-protocol.md "## Probes and the Scratch Copy": "No network unless the section's Tools block allows it." becomes "No network, except what a tool the section's Tools block names needs (an MCP, a skill's lookup, or a Linters command)."
   - Item 17, bpe/skills/plan/SKILL.md "### Caching results to spec.md": delete "(Re-running discovery with a `--refresh-discover` flag is future work, not yet implemented.)".
   - Item 18, bpe/scripts/render-artifact.py module docstring, Exit codes: "0  The artifact was rendered to stdout." becomes "0  The artifact was rendered to stdout, or written to the --output file."; add "2  Bad arguments (an argparse usage error)." In bpe/scripts/check-artifacts.py Exit codes add the same exit 2 line.
   - Item 20, bpe/references/session-management.md "## Starting Context Section (spec.md)", Format bullet: add "When the answer is recorded after the project started (a retrofit migration), one line comes first: `Recorded YYYY-MM-DD, when <occasion>, in answer to "<the question>":`, then the answer verbatim." Check that bpe/skills/retrofit/SKILL.md "Structure Migration" ("ask the one context question ... now and date the answer") now has a format to point at, and point it there.
   - Grep bpe/ for "just check" and confirm every remaining hit is about this repo's own tooling, not a template other projects follow.

4. Verify:
   - ! grep -n "refresh-discover" bpe/skills/plan/SKILL.md && ! grep -n "run \`just check\`" bpe/skills/plan/SKILL.md && grep -n "Recorded YYYY-MM-DD" bpe/references/session-management.md && grep -n "^    2 " bpe/scripts/render-artifact.py bpe/scripts/check-artifacts.py && uv run pytest -q tests/test_render_artifact.py tests/test_check_artifacts.py

5. Document:
   - none
```

## Section 10: Agent File Audit

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** agent-audit

### Step 1: Audit bpe/agents/step-executor.md Against Its Protocol (task)

**NOTE**: #66 D, first bullet of the comment, and spec.md's Invariant: an agent file holds the role, the hard invariants, which mode does what, and the report formats it emits; procedure lives in its protocol reference.
`bpe/agents/step-executor.md` holds a numbered procedure per mode (implement 1 to 8, fix 1 to 6, finalize 1 to 9), and `step-executor-protocol.md` "## Procedure Detail (Moved from the Agent)" refers back to it ("Staging item (b)").
#69 items 22 and 23 are in the same protocol: "Hard rules" says "One `Agent` call per orchestrator turn" although a SendMessage is a turn's one dispatch too, and "## Orchestrator verification" lists three finalize checks while Per Turn step 7 has four (7d).
#69 item 25 ("one of four flows") is left out: three modes plus the bundled flow are four flows, which is what both files say.

```text
1. Scope:
   - Artifact(s): bpe/agents/step-executor.md, bpe/references/step-executor-protocol.md
   - Desired end state: step-executor.md holds the role, the hard invariants, one short paragraph per mode saying what it does and where its procedure is, and the four report templates; every numbered procedure lives once, in the protocol.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep, wc

3. Do the work:
   - Move the numbered procedures of "## Mode: implement", "## Mode: fix", and "## Mode: finalize" into bpe/references/step-executor-protocol.md as "### Implement Procedure", "### Fix Procedure", and "### Finalize Procedure" under the procedure section, merging each with the matching Detail paragraph so every fact is stated once (the staging list (a) to (d), the commit and push rules, the Self-check return and Restore cases, the follow-ups finalize from Section 3).
   - Rename "## Procedure Detail (Moved from the Agent)" to "## Procedure Detail" and fix every pointer to it in both files.
   - In step-executor.md keep: the frontmatter unchanged; the role paragraph and the two opening reads; "## Mode routing"; a hard-invariants list (never commit to main or master, never ask the user, never /clear or /compact, never amend, fixup, or --no-verify, exactly one commit per finalize, end with the report block or a Failure block and nothing after); per mode, its contract line and a pointer to its procedure; "## Bundled (backwards compatible)"; "## Return report templates" as they are.
   - Item 22, step-executor-protocol.md "## Hard rules (shared with validator-protocol.md)": "Sequential dispatches only. One `Agent` call per orchestrator turn." becomes "Sequential dispatches only: one dispatch per orchestrator turn, an `Agent` call or a `SendMessage`."
   - Item 23, step-executor-protocol.md "## Orchestrator verification": replace the numbered list of three checks with one sentence pointing at validator-protocol.md "### Per Turn" step 7, checks a to d, as the one place those checks are listed.
   - Grep bpe/ for "Staging item (b)", "steps 1-7 of `Mode: implement`", and "steps 1-8 of `Mode: finalize`" and make each pointer name the moved procedure.

4. Verify:
   - test "$(grep -c '^[0-9]\+\. ' bpe/agents/step-executor.md)" -eq 0 && grep -n "### Finalize Procedure" bpe/references/step-executor-protocol.md && grep -n "git diff --staged --stat" bpe/references/step-executor-protocol.md && ! grep -n "One \`Agent\` call per orchestrator turn" bpe/references/step-executor-protocol.md && uv run pytest -q tests/test_agent_prompts.py && claude plugin validate ./bpe

5. Document:
   - none
```

### Step 2: Audit bpe/agents/validator.md Against the Validator Protocol (task)

**NOTE**: `bpe/agents/validator.md` "## Procedure" has nine numbered steps that restate the protocol's "Validator Agent Detail (Moved from the Agent)", "## Linter-sourced findings", "## MCP-unavailable findings", "## Auto-discovery fallback", and "Spec fences" sections.
Step 1 renamed the executor protocol's "(Moved from the Agent)" heading; this step renames the validator protocol's and retires the phrase.

```text
1. Scope:
   - Artifact(s): bpe/agents/validator.md, bpe/references/validator-protocol.md, tests/retired-phrases.txt
   - Desired end state: validator.md holds the role, the hard invariants, the inputs it receives, a pointer to its procedure, and the output format; the procedure lives once, in the protocol.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - Move validator.md's "## Procedure" steps 1 to 9 into bpe/references/validator-protocol.md as "### Procedure" under the validator agent section, merging each with the protocol text it restates (MCP loading with the MCP-unavailable section, linters with "### Linter Output Mapping", the auto-discovery bullet with "## Auto-discovery fallback", the fence review with "Spec fences", the confirm bullet with "### Re-Check"), so each fact is stated once.
   - Rename "## Validator Agent Detail (Moved from the Agent)" to "## Validator Agent Detail" and fix every pointer in validator.md, final-validator.md, and the protocol.
   - In validator.md keep the frontmatter unchanged, the role paragraph, "## Hard invariants", "## Inputs the orchestrator gives you", a one-paragraph "## Procedure" pointing at the protocol's "### Procedure", "## Output format", and one-line pointers for anti-patterns and what the orchestrator does with the output.
   - tests/retired-phrases.txt: append "(Moved from the Agent)".
   - Grep bpe/ for "Moved from the Agent" and fix every hit.

4. Verify:
   - test "$(grep -c '^[0-9]\+\. ' bpe/agents/validator.md)" -eq 0 && grep -n "^### Procedure" bpe/references/validator-protocol.md && uv run pytest -q tests/test_agent_prompts.py tests/test_retired_phrases.py && claude plugin validate ./bpe

5. Document:
   - none
```

### Step 3: Audit bpe/agents/final-validator.md Against the Final Sweep (task)

**NOTE**: `bpe/agents/final-validator.md` "## Differences from bpe:validator" item 4 copies the attack list from "## Final Sweep" word for word, and item 5 restates its Follow-Ups and Unconfirmed deltas tasks; the diff source now runs `goal-state.py base` (Section 4).

```text
1. Scope:
   - Artifact(s): bpe/agents/final-validator.md, bpe/references/validator-protocol.md
   - Desired end state: final-validator.md says when it runs, how it differs from bpe:validator in one line each, and points at "## Final Sweep" for the attack pass and the unconfirmed-work tasks; the attack list is written once, in the protocol.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In final-validator.md "## Differences from bpe:validator", reduce items 4 and 5 to one sentence each that names the task and points at validator-protocol.md "## Final Sweep" tasks 1 to 3; keep items 1 to 3 (diff source, tools, always runs) as the differences they are.
   - Check that every fact removed from the agent is in "## Final Sweep"; move any that is not.
   - Keep the frontmatter, "## When to invoke", and "## Output" as they are, and fix any pointer to a heading Step 2 renamed.

4. Verify:
   - test "$(grep -rc 'empty inputs that look like a real zero' bpe/agents | grep -v ':0' | wc -l)" -eq 0 && grep -n "empty inputs that look like a real zero" bpe/references/validator-protocol.md && uv run pytest -q tests/test_agent_prompts.py && claude plugin validate ./bpe

5. Document:
   - none
```

## Section 11: Docs and Release

**Tools:**
- Skills: plugin-dev:plugin-structure, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** release

### Step 1: Document the Follow-Ups and Bump to 0.7.6 (task)

**NOTE**: 0.7.6 is a patch bump for this release and is unrelated to the Upcoming item named "0.7.6 acceptance cases".

```text
1. Scope:
   - Artifact(s): CLAUDE.md, README.md, bpe/README.md, bpe/.claude-plugin/plugin.json
   - Desired end state: the docs describe the loop as Sections 1 to 10 left it, and the version is 0.7.6.

2. Tooling:
   - Skills: plugin-dev:plugin-structure, plugin-dev:skill-development
   - MCPs: none
   - External: grep, claude plugin validate, just

3. Do the work:
   - CLAUDE.md "## Commands": add `just loop-eval [--scenario NAME] [--dry-run]` with "costs tokens: headless goal loops on a scratch copy of bpe/ with a stand-in validator; not part of check".
   - CLAUDE.md "### Tests and the Validator Eval": replace the two sentences about the --agent path and the fallback with: the eval selects the validator with --agent and exits 2 when claude lists none; tests/eval/build_fixture_patches.py rebuilds first-review's and fix-regression's patches and a test keeps them byte-identical; run_loop_eval.py, canned_findings.py, and tests/eval/loop/ are the loop harness, and just loop-eval is the second recipe that calls a model.
   - CLAUDE.md "### The Goal Loop": a stop is ended by the user (goal.md carries no clause that counts a stop as met); in a headless run the evaluator need not end the turn between dispatches, and the sequential rule holds; a clean sweep with new info findings commits them as "Record final sweep follow-ups"; the sweep diffs against `goal-state.py base`.
   - CLAUDE.md "### Layout Under `bpe/`": goal-state.py's description adds the default-branch merge base.
   - bpe/README.md: the Mermaid flowchart's final sweep node mentions the follow-ups commit; the sweep paragraph ("Fixes from the sweep land in one extra commit...") adds the follow-ups commit; the "SEQUENTIAL DISPATCHES ONLY" bullet adds the headless note; "/goal clear is the escape hatch" says it also ends a stop.
   - README.md: any row or sentence that describes the stop clause, the eval fallback, or the sweep's commits matches the new behavior.
   - bpe/.claude-plugin/plugin.json: "version": "0.7.6".
   - Grep both READMEs and CLAUDE.md for "also met", "fallback", "Agent tool", "merge-base main", "only record", and "Moved from the Agent", and fix any hit the retired-phrase guard does not cover.

4. Verify:
   - grep -n '"version": "0.7.6"' bpe/.claude-plugin/plugin.json && grep -n "loop-eval" CLAUDE.md && grep -n "Record final sweep follow-ups" bpe/README.md && claude plugin validate ./bpe && just check

5. Document:
   - The files above are the documentation.
```

## After the Loop

The loop ends with the final sweep.
Before the PR, in one session that loads the installed plugin:

- Run `just loop-eval` live (it costs tokens, about $3 a scenario on the 0.7.5 evidence).
  Copy `tests/eval/loop/note-template.md` to `.ai-sessions/research/loop-eval-0.7.6.md`, beside `.ai-sessions/research/scratch-goal-runs-0.7.5.md`, and record which of the four paths each scenario reached, the goal_status verdicts per run, and the cost.
  A scenario that did not reach its path is a finding for this branch, not a note.
- Optionally run `just validator-eval 1` to confirm the eval still runs with only the `--agent` path, and record whether any run changed the scratch tree; that closes or keeps the Validator Eval gap about the two early runs that left the tree changed.
- #69 item 29: read the loop-eval transcripts for a `Context:` reading after each `Agent` call that returned asynchronously, then either correct `bpe/hooks/context-check.md`'s "Fire timing was not established by running a live session" or comment on #69 with what was seen.
- #69 item 6 and item 25: comment on #69 that item 6 is a correction to #17's body (the review skill uses `mktemp -u`) and that item 25 stands (three modes plus the bundled flow are four flows).
- After pushing, open `bpe/README.md` on GitHub and check that the Mermaid diagram renders; record the result in the loop-eval note.
- Run `just check` on the final branch, then open the PR.

## Implementation Guidelines

- Python behavior changes are test-first under `just check`; scripts with hyphenated names are loaded by path with importlib, and so are the modules under `tests/eval/` (with `tests/eval` on `sys.path`).
- Every new module under `tests/eval/` joins the `TestDocstrings` parametrize list in `tests/test_run_validator_eval.py`, and passes ruff and `mypy --strict`.
- Test repos commit with `fixture_repo.GIT_QUIET` (or `git -c core.hooksPath=/dev/null -c commit.gpgsign=false commit`); a global pre-commit hook rejects commits without a session summary. Never use `--no-verify` in this repo.
- Never run `goal-state.py` against this repo; its tests use `tmp_path` repos.
- Nothing in `just check` calls a model: the loop harness and the validator eval are tested with a fake claude and `--dry-run`, and only `just validator-eval` and `just loop-eval` spend tokens.
- `deps: frozen`: stdlib only in `bpe/scripts/`, `bpe/hooks/`, and `tests/eval/`; `pyyaml` stays the one dev dependency.
- No step edits a `model:` line, spec.md, or any file outside the `paths:` Invariant.
- A step that retires wording appends the phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step.
- An agent file holds the role, the hard invariants, which mode does what, and the report formats; a step that touches an agent file puts procedure in the protocol reference, never in the agent.
- A rendered `goal.md` stays under 4,000 characters.
- Prose follows the writing hard rules: no em or en dashes, straight quotes, Title Case headings, one sentence per line in committed Markdown.

## Success Metrics

- `just check` passes on Python 3.11 to 3.14 locally and in CI, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- `grep -rn -i` for each phrase in `tests/retired-phrases.txt` finds nothing under `bpe/`, `README.md`, or `CLAUDE.md`.
- A rendered `goal.md` holds no stop clause and stays under 4,000 characters.
- `goal-state.py check-block` exits 2 for a block with no `tree`; `goal-state.py base` prints the merge base on a repo whose default branch is not `main`.
- `tests/eval/build_fixture_patches.py` reproduces the six committed patches byte for byte.
- The three agent files have no numbered procedure; each procedure is written once, in its protocol reference.
- The live `just loop-eval` run reaches each of the four scenarios' paths at least once, and its note lists the paths the harness cannot reach with the reason for each.
