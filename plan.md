# Plan: bpe 0.7.5 Review Loop

Implements the `## 0.7.5 Review Loop (2026-12-03, requested; revised 2026-12-04)` package at the bottom of spec.md, all ten items.
Phase 1 is Sections 1 and 2 (item 1, #63 and the stops; item 2, measurement).
Phase 2 is Sections 3 to 9 (items 3 to 10).
Only that package is planned here; the shipped packages above it in spec.md are out of scope.
The package's Constraints, Non-goals, and Deferred lists are this plan's fences: no step adds a dependency, edits spec.md, runs validators in parallel, applies a validator-written patch without the executor owning it, parks an open bug, changes the checkpoint thresholds, touches the review renderer, or builds a 0.7.6 item (plan-time acceptance cases, the `Probes:` line, the focused trio, carried class rules).

## How This Plan Runs

Update the installed plugin to 0.7.4 first (`claude plugin update bpe@bpe`, then restart).
Run the loop from a plain `claude` session that loads the installed copy, never `--plugin-dir ./bpe`.
Most steps edit the playbook, the agents, and the executor protocol; with the installed copy loaded, those edits change the repo and not the loop that is running.
So this release's own run measures the 0.7.4 loop, and the new loop is exercised after it (see "After the Loop").

Run `/bpe:goal` (full), then `/goal @goal.md`.
Check that goal.md reads `Test: just check`.
Manifest autodetect picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks; edit that line of goal.md by hand if it does.

todo.md has one checkbox per step, rendered by `python3 bpe/scripts/render-artifact.py todo --output todo.md`.

The package sanctions three writes outside its paths list: `.ai-sessions/research/stop-hook-behavior.md` (item 1), `.ai-sessions/research/baseline-0.7.5-review-loop.md` (item 2), and the session summaries every commit carries.

## Flow Walkthrough

The spec (item 10) asks for each new flow to be walked end to end before any step is written.
This is the walk; Sections 3 to 7 write it into the protocol.
`iter` in a findings block stays the pass number, and the state file lives at `$(git rev-parse --git-dir)/bpe/goal-state.json`.

**One batch, full mode.**

1. Turn 1: `goal-state.py start-batch <batch>`, then implement (Agent).
   The executor runs its self-check and returns an Implement-Report with a `Self-check:` line.
   A non-zero exit in that line sends the same mode back once before any review.
2. Turn 2: `goal-state.py snapshot`, then dispatch the validator for pass 1 (review).
   It runs code under the probe rules, works in its probes directory, and returns a block carrying `batch`, `tree`, and `probes_dir`.
3. On return: `goal-state.py compare` (tree check), `validate-findings.py` (exit 3 means shorten and resubmit, exit 1 means re-dispatch once), save the canonical block to the state directory, `goal-state.py check-block` (stale blocks are dropped).
4. Verdict `clean`: finalize.
   Verdict `warn` or `block`: fix round (SendMessage), scoped to the findings, with the listed class sites, and the executor reruns each `evidence.command` and reports the exit codes.
5. After the fix: `goal-state.py delta <base> <head> --findings <block> --bound 40`.
   Confined (warn-only verdict, only the named files or tests changed, 40 lines or fewer): finalize, and the delta is appended to `unconfirmed_deltas` for the sweep.
   Not confined: pass 2 (confirm).
6. Pass 2 reruns the probes, checks class sites against the guard, reads the fix delta in full, and raises findings only on the delta, on anything still open, or on a reproduced reachable bug it meets.
   `clean`: finalize.
   `warn`: fix, then the delta check as in 5, except that a delta that is not confined goes to pass 3.
   `block`: fix (the validator may leave a proven patch file; the executor applies and owns it), then pass 3.
7. Pass 3 is scoped to what was open at pass 2 and the second delta.
   `clean`: finalize.
   `warn`: one fix round, its delta goes on `unconfirmed_deltas` whether or not it is confined, then finalize.
   `block` still reproducing: stop, with the RESUME block.
8. Finalize carries `Last verdict:` (clean, warn, or none); the executor refuses to commit when it reads `block` or is missing.
   After a verified finalize the orchestrator removes the batch's probes directories.
   The orchestrator verifies the commit against the reported SHA as today.

**Finalize-red.** The synthesized `finalize-test-failure` block takes the next pass number.
It gets a fix round and then a confirm while that confirm would be pass 3 or lower; a red finalize after pass 3 stops.

**Tools: none.** No validator dispatch, so the batch goes implement, self-check, finalize with `Last verdict: none`.

**Bundled flow.** A dispatch with no `Mode:` line has no orchestrator verdict and is exempt from the commit guard.

**Step mode.** There is no final sweep, so the delta check never returns confined: every fix gets a confirm.

**Section mode.** As full mode; the sweep runs after the last item under the named section.

**Final sweep.** `final-validator` runs code over `git diff $(git merge-base main HEAD)`, reads every `## Follow-Ups` section added on the branch and every `unconfirmed_deltas` entry, and follows the same three passes.
Sweep fixes are never confined.

**Cold fallback.** Unchanged: a SendMessage error, a missing report, or `Failure: context exhausted` sends the same mode cold, and the new agent id replaces the recorded one in the state file.

**Interruption.** A validator with no report: `goal-state.py compare`; same means dispatch that validator again alone, with no reset.
An executor with no report: today's reset, with `git stash push -u` when the reset is denied.

**Compaction.** The state file holds batch, `iter`, agent ids, the tuple, the probes directory, class sites, and `unconfirmed_deltas`; every turn starts by reading it.

**CHECKPOINT and /clear.** The orchestrator never echoes CHECKPOINT while a dispatch is outstanding; it waits for the report.
On resume with a dirty tree: when the state file's batch is the first unchecked batch and `compare` reports same, continue from the recorded `iter` with cold dispatches; otherwise reset as today.

**Tree mismatch.** New untracked paths only: the next executor dispatch deletes them and the findings stand.
Batch files changed: the executor restores those paths from the recorded tree, and the validator is dispatched again once.
HEAD, index, stash, or worktree count changed, or a second violation: stop.

## Current Status

- [ ] Section 1: #63 Fixes and the Stops Table
- [ ] Section 2: Measurement
- [ ] Section 3: Validators Run the Code
- [ ] Section 4: Severity and the Findings Schema
- [ ] Section 5: Class Findings and the Executor's Self-Check
- [ ] Section 6: Review, Confirm, Confirm, Stop
- [ ] Section 7: Follow-Ups and the Final Sweep
- [ ] Section 8: Seeded Fixtures
- [ ] Section 9: Docs and Release

Ordering: Sections 1 and 2 are Phase 1 and give a before-picture.
Section 3 builds `goal-state.py` before any protocol text tells the orchestrator to call it, and adds the retired-phrase guard that later sections extend.
Section 4 adds the schema keys that Sections 5 to 7 refer to.
Section 6 replaces the cap only after the tree check, the schema, and the self-check exist, and retires the cap wording one step after it deletes the cap, so the gate stays green between them.
Section 8 needs the final schema.
Section 9 writes the docs once everything they describe exists.

## Section 1: #63 Fixes and the Stops Table

**Tools:**
- Skills: plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** fixes

### Step 1: Record What the /goal Stop Hook Accepts (task)

**NOTE**: Lessons of 2026-11-11 and 2026-11-22 record the `/goal` stop hook rejecting RESUME and CHECKPOINT stops as "goal not met".
Parent transcripts hold `system` entries with subtype `stop_hook_summary` and the fields `preventedContinuation` and `hookAdditionalContext`.
The spec (item 1) says the wording follows what a test shows.

```text
1. Scope:
   - Artifact(s): .ai-sessions/research/stop-hook-behavior.md (new)
   - Desired end state: a note that says what the stop hook rejected and why, which wording in goal.md makes it accept a CHECKPOINT or RESUME stop, and how that was tested.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: python3, git, the claude CLI

3. Do the work:
   - In this repo's 0.7.4 run transcript, ~/.claude/projects/-home-mmegger-Code-MasonEgger-bpe-claude-code-plugin/71f7a3d9-0a44-4cc9-9d32-2631f983d3aa.jsonl, list every stop_hook_summary entry with preventedContinuation true: timestamp, the reason text from hookAdditionalContext, and whether the assistant message before it ended with a CHECKPOINT: block, a RESUME block, or neither.
   - In ~/.claude/projects/-home-mmegger-Code-MasonEgger-team-gtm-skills/95cca957-db23-42a4-b7ba-e17b5958693c.jsonl count the same entries and the same three cases. That repo is private: record counts only, never its text.
   - Test a candidate clause in a scratch repo made with mktemp -d outside this repo. The clause, appended to the goal condition: "This goal is also met, for now, when your last message ends with a CHECKPOINT: block or a RESUME block; the user resumes the run with /goal @goal.md."
     Write a goal.md holding a trivial condition plus the clause, then run a headless session in the scratch repo (claude -p) that sets the goal with /goal @goal.md and is told to echo a CHECKPOINT: block at once. Wrap each headless run in timeout 300, because a goal whose condition never holds re-prompts without end. Read that session's transcript for stop_hook_summary entries. Run it again without the clause as the control.
   - If /goal cannot be driven headless, record the exact error and mark the clause untested.
   - Write the note with these Title Case headings: What the Hook Rejected, The Test, Wording to Ship. Wording to Ship names the exact clause and whether it was tested.

4. Verify:
   - test -s .ai-sessions/research/stop-hook-behavior.md && grep -n "## Wording to Ship" .ai-sessions/research/stop-hook-behavior.md

5. Document:
   - The note is the documentation.
```

### Step 2: Add the Stops Table and the Stop Rules (task)

**NOTE**: The table lists today's stops; Section 6 Step 1 replaces the cap row once rounds exist.
Auto mode denied `git reset --hard && git clean -fd` on a resume in the 0.7.4 run (lesson 2026-11-22), and `git stash push -u` worked.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/templates/goal.md.tmpl, bpe/skills/goal/SKILL.md, tests/test_render_artifact.py
   - Desired end state: one table of every path that ends a batch or a run; the stash fallback named wherever the reset is; the stop-hook clause from Step 1 in the goal.md template.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep, python3

3. Do the work:
   - In bpe/references/validator-protocol.md add a "## Stops" section directly after "## Interrupted dispatches (usage limits, crashes)". It holds one table with the columns Trigger, Retry, and What the Owner Does, and one row each for: the iteration cap stops a batch; a findings block fails validate-findings.py; the validator returns Failure; the executor returns Failure in implement or fix; a finalize Failure that is not a test failure; a failed finalize verification (playbook step 7); the 50-completion cap; CHECKPOINT; a denied reset; the branch is main. Fill each row from what the playbook says today; do not invent new behavior.
   - Add one sentence under the table: "Every stop ends the message with its CHECKPOINT: or RESUME block, and nothing follows the block."
   - In "### Per Turn" step 2 and in "## Interrupted dispatches", after each git reset --hard && git clean -fd, add: when the reset is denied, run git stash push -u -m "goal-resume: <batch> <date>", say so, and continue; no executor or validator ever touches the stash.
   - Apply "Wording to Ship" from .ai-sessions/research/stop-hook-behavior.md to bpe/templates/goal.md.tmpl, on a new line directly after $condition. If the note marks the clause untested, ship it anyway and add "(untested; see .ai-sessions/research/stop-hook-behavior.md)" to the matching sentence in "### RESUME" in validator-protocol.md, not to the template.
   - In bpe/skills/goal/SKILL.md "Resuming from a CHECKPOINT" and the RESUME guidance, say in one sentence each that the stop is accepted by the condition's clause and that /goal @goal.md resumes.
   - In tests/test_render_artifact.py add a test that a rendered goal.md contains the clause and stays under 4,000 characters with a 600-character condition.

4. Verify:
   - grep -n "## Stops" bpe/references/validator-protocol.md && grep -c "git stash push -u" bpe/references/validator-protocol.md && uv run pytest -q tests/test_render_artifact.py

5. Document:
   - none (the protocol is the documentation)
```

### Step 3: Write No Shipped Line for an Unconverged Plan (task)

**NOTE**: In the 2026-12-03 headless pass, archiving a plan with 0 of 1 items checked still wrote a `**Shipped:**` line (#63 item 1).

```text
1. Scope:
   - Artifact(s): bpe/skills/plan/SKILL.md, bpe/skills/session-summary/SKILL.md, bpe/references/session-management.md
   - Desired end state: the Archive routine writes a Shipped line only when every top-level todo item is checked, and the three files agree.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In bpe/skills/plan/SKILL.md, Archive routine step 6, make the step conditional: run it only when every top-level todo.md item is checked. Otherwise write nothing to spec.md and tell the user "Not added to Shipped: <N> of <M> items checked."
   - In bpe/skills/session-summary/SKILL.md Step 5, change the sentence that runs the routine "through the **Shipped:** line" so it says the Shipped line is written only for a converged plan.
   - In bpe/references/session-management.md "Roadmap / Phase Log Section (spec.md)", Format bullet, change "one line per archived plan" to "one line per archived plan that converged", and keep the rest.

4. Verify:
   - grep -n "Not added to Shipped" bpe/skills/plan/SKILL.md && grep -n "converged" bpe/skills/session-summary/SKILL.md && grep -n "archived plan that converged" bpe/references/session-management.md

5. Document:
   - none
```

### Step 4: Run the Same Python Versions Locally and in CI (task)

**NOTE**: `just check` ran on uv's default interpreter (3.15 locally) while CI installs 3.14, and PR #62 failed CI with 52 errors that only 3.14 showed (#63 item 2).

```text
1. Scope:
   - Artifact(s): justfile, .github/workflows/ci.yml, CLAUDE.md
   - Desired end state: just check runs the tests on 3.11, 3.12, 3.13, and 3.14 locally and in CI.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: just, uv

3. Do the work:
   - In justfile, recipe check: replace the line uv run pytest with just test-all. Keep test as the quick single-version run.
   - In .github/workflows/ci.yml, step "Set up Python": install 3.11 3.12 3.13 3.14 in one uv python install command.
   - In CLAUDE.md, Commands block: change the comment on just check to "the gate: ruff check, ruff format --check, mypy --strict, pytest on 3.11 to 3.14", and on just test-all to "the same matrix without lint".

4. Verify:
   - just check

5. Document:
   - CLAUDE.md as above.
```

## Section 2: Measurement

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** measure

### Step 1: Report Passes, Stops, Idle Time, and Compactions per Batch

**NOTE**: `bpe/scripts/goal-run-report.py` prints Per-Dispatch, By Kind, and Orchestrator tables (`main()`, `scan_parent()`, `attribute_usage()`).
`tests/test_goal_run_report.py` builds fixture transcripts in `tmp_path`; load the script by path with importlib as it does.
Parent transcripts carry `system` entries with subtype `compact_boundary` (one per compaction) and `stop_hook_summary` (with `preventedContinuation`).

```text
1. RED: Write tests first in tests/test_goal_run_report.py, class TestByBatch:
   - Test that a batch opens at each implement-kind dispatch and holds every dispatch up to the next implement-kind dispatch, so no batch name has to be parsed out of a description.
   - Test that dispatches after the last finalize-kind dispatch that are sweep-kind (or go to a final-validator agent) form one batch named sweep.
   - Test that a batch is named from the top-level "batch" field of a findings JSON in one of its validator transcripts when present, and otherwise batch-<n> in order, with the implement dispatch's description beside it.
   - Test that a second implement-kind dispatch with no finalize between (a cold fallback) stays in the same batch.
   - Test that passes per batch count the validator-kind and sweep-kind dispatches in it, and that "pass 3" reads yes when there are 3 or more.
   - Test that the stop column reads resume, checkpoint, or cap when the parent's first assistant text after the batch's last dispatch holds the first line of the RESUME block as bpe/references/validator-protocol.md "### RESUME" defines it, a line starting "CHECKPOINT:", or "dispatch cap reached", and reads empty otherwise.
   - Test that idle minutes sum the gaps longer than 10 minutes between the end of one dispatch (its last subagent entry) and the start of the next dispatch, and attribute each gap to the batch of the dispatch that ended.
   - Test that the Orchestrator table gains Compactions (compact_boundary entries inside --since and --until) and Stop-hook rejections (stop_hook_summary entries with preventedContinuation true).

2. Document the new tables:
   - Update the module docstring: the By Batch table, its columns (Batch, Implement dispatch, Passes, Pass 3, Stop, Minutes, Cache-read, Output, Idle min), the rule that a batch opens at an implement dispatch, and the two new Orchestrator columns.

3. GREEN: Write minimal code to make the tests pass:
   - In bpe/scripts/goal-run-report.py add a batch field to Dispatch and assign it in one pass over the dispatches in start order, after kinds are known.
   - Add the stop, idle, compaction, and rejection scans to scan_parent() or a new function, and print a "## By Batch" table after "## By Kind".

4. RED: Add integration tests:
   - Run main() on a fixture with two batches, one ending in a RESUME and one finalizing, and assert the printed By Batch rows.
   - Test a transcript with no implement-kind dispatch at all: one batch named unassigned, no crash.

5. GREEN: Wire the new table into main() so it prints for every run.

6. REFACTOR: Keep each scan in its own function under 40 lines; share the JSON-extraction helper with Step 2.

7. Update documentation: the docstring only; README changes wait for Section 9.

8. Verify meaningful test coverage and run just check, then run the script on the 0.7.4 transcript named in Section 1 Step 1 and check the By Batch table prints.
```

### Step 2: Count Findings Raised After a Batch Finalized

**NOTE**: This is the correctness number the spec (item 2) asks for: final-sweep findings attributed to the batch that introduced the file and line.
Read the Finalize-Report's `Commit:` field (`<short-sha> <subject>`, bpe/references/step-executor-protocol.md "### Finalize-Report") to map commits to batches.
Test repos commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false commit`; a global pre-commit hook on this machine rejects commits without a session summary.

```text
1. RED: Write tests first in tests/test_goal_run_report.py, class TestFoundAfterFinalize:
   - Build a tmp git repo with two commits, each standing for a batch, and a fixture transcript whose finalize reports carry those short SHAs and whose final-validator subagent transcript ends with a findings block naming a file and line from each commit.
   - Test that a finding with a line is attributed with git blame -L <line>,<line> --porcelain <last-batch-sha> -- <file> to the batch whose commit introduced that line.
   - Test that a finding without a line, or whose blame fails, is attributed to the newest batch commit that touched the file (git log -1 --format=%H <last-batch-sha> -- <file>).
   - Test that a finding in a file no batch touched is counted as unattributed.
   - Test that info findings are not counted.

2. Document:
   - Docstring: the --repo PATH option and the "## Found After Finalize" table (Batch, Block, Warn).

3. GREEN: Write minimal code to make the tests pass:
   - Add --repo PATH (default: the current directory). Collect commit SHA to batch from the finalize dispatches; collect sweep findings from final-validator subagent transcripts; attribute with git through subprocess.

4. RED: Add integration tests:
   - Test that --repo pointing at a directory that is not a git repo prints the other tables and a one-line note for this one, with exit 0.

5. GREEN: Wire the table into main() after By Batch.

6. REFACTOR: Reuse the findings-JSON helper from Step 1.

7. Update documentation: docstring only.

8. Verify meaningful test coverage and run just check.
```

### Step 3: Write the Baseline Note (task)

**NOTE**: The spec's Evidence section has the measured numbers; this note puts them in the report's own columns so after-runs compare like with like.

```text
1. Scope:
   - Artifact(s): .ai-sessions/research/baseline-0.7.5-review-loop.md (new)
   - Desired end state: By Batch and Found After Finalize numbers for two runs, the 0.7.4 run in this repo and the measured run in the private repo, with the window each used.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: uv, git

3. Do the work:
   - Run uv run bpe/scripts/goal-run-report.py on ~/.claude/projects/-home-mmegger-Code-MasonEgger-bpe-claude-code-plugin/71f7a3d9-0a44-4cc9-9d32-2631f983d3aa.jsonl with --repo . and --since and --until set to the first implement dispatch and the sweep finalize of the 2026-11-22 goal run (read both timestamps from the Per-Dispatch table).
   - Run it on ~/.claude/projects/-home-mmegger-Code-MasonEgger-team-gtm-skills/95cca957-db23-42a4-b7ba-e17b5958693c.jsonl without --repo. Copy counts only: keep the batch-<n> names and drop the Implement dispatch column; no file names, rule names, or descriptions from that repo.
   - Write the note: a short intro, one By Batch table per run, the Orchestrator compaction and stop-hook counts, the Found After Finalize table for this repo's run, and a "Differences From the Spec" section listing any number that disagrees with spec.md's Evidence.

4. Verify:
   - test -s .ai-sessions/research/baseline-0.7.5-review-loop.md && grep -n "## Differences From the Spec" .ai-sessions/research/baseline-0.7.5-review-loop.md

5. Document:
   - The note is the documentation.
```

## Section 3: Validators Run the Code

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** run-a

### Step 1: Make Room in the Agent Prompts (task)

**NOTE**: `bpe/agents/validator.md` is 9,992 bytes and `bpe/agents/step-executor.md` 9,927, against the 10,000 cap, and Sections 3 to 6 add text to both.
In `validator.md` the "## Output format" section (lines 76 to 121) holds three example blocks; in `step-executor.md` the "## Bundled (backwards compatible)" section and the "### Bundled (no Mode: line in dispatch)" template are the bundled flow.
The 0.7.4 decision keeps the hard invariants restated in each agent body.
Budget for the rest of the plan: later steps add at most 600 bytes to either file.

```text
1. Scope:
   - Artifact(s): bpe/agents/validator.md, bpe/agents/step-executor.md, bpe/references/validator-protocol.md, bpe/references/step-executor-protocol.md
   - Desired end state: validator.md is at or under 8,800 bytes and step-executor.md at or under 9,100, with the same behavior, and the moved text lives in its protocol reference.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: wc, diff

3. Do the work:
   - In bpe/agents/validator.md "## Output format", keep one sentence on the shape and one pointer to validator-protocol.md "### Example"; move the example blocks there, merging with what that section already shows, so no example is lost.
   - In bpe/agents/step-executor.md, replace "## Bundled (backwards compatible)" and the "### Bundled (no Mode: line in dispatch)" template with one line each pointing at step-executor-protocol.md "### Backwards-compatible bundled"; move any detail that section lacks into it. Keep the mode-routing sentence that sends a dispatch with no Mode: line to the bundled flow.
   - Keep in both agents: never commit to main, exactly one commit per finalize, never --no-verify, the validator is read-only, report blocks are emitted verbatim.
   - If either file is still over its target, stop moving text and record the size reached in a "## Step 1" entry in .ai-sessions/implementation-notes.md; do not cut an invariant to hit the number.

4. Verify:
   - test $(wc -c < bpe/agents/validator.md) -le 8800 && test $(wc -c < bpe/agents/step-executor.md) -le 9100 && grep -c "no-verify" bpe/agents/step-executor.md && claude plugin validate ./bpe

5. Document:
   - none
```

### Step 2: Add goal-state.py with the Tree Tuple

**NOTE**: New script, stdlib only, PEP 723 header and ABOUTME lines like the other scripts, hyphenated name so tests load it by path.
The temporary-index snapshot is the technique in lessons.md (2026-11-13): copy the index, `GIT_INDEX_FILE=<copy> git add -A`, `GIT_INDEX_FILE=<copy> git write-tree`.
The state file is `$(git rev-parse --git-dir)/bpe/goal-state.json`; `--state PATH` overrides it for tests.

```text
1. RED: Write tests first in tests/test_goal_state.py (tmp git repos; commit with git -c core.hooksPath=/dev/null -c commit.gpgsign=false):
   - Test that tree prints the same id twice for an unchanged working tree.
   - Test that tree prints a new id after editing a tracked file and after adding an untracked file that is not ignored.
   - Test that tree prints the same id after adding an ignored file.
   - Test that tree leaves the real index byte-for-byte unchanged.
   - Test that snapshot writes {tree, head, index_tree, stash_count, worktree_count} to the state file and prints it as JSON.
   - Test that compare exits 0 with status "same" when nothing changed.
   - Test that compare exits 2 with status "untracked-only" and the new paths when only new files appeared.
   - Test that compare exits 2 with status "batch-files" and the paths when a file in the snapshot tree changed or vanished.
   - Test that compare exits 2 with status "repo-state" when HEAD moved (a commit), the real index changed (git add), the stash count changed, or a worktree was added.
   - Test that compare exits 1 with a message when no snapshot is recorded.

2. Document:
   - Module docstring: subcommands tree, snapshot, compare; the tuple; the state path; exit codes 0 (same), 1 (error), 2 (mismatch with JSON classification).

3. GREEN: Write minimal code to make the tests pass:
   - Create bpe/scripts/goal-state.py with argparse subcommands; compute index_tree with git write-tree on a temporary copy of the real index so the real index is never written; compute stash_count with git stash list and worktree_count with git worktree list --porcelain.
   - Classify a tree change with git diff --name-status <old> <new>: only A lines means untracked-only; any M, D, or R means batch-files. repo-state wins over both.

4. RED: Add integration tests:
   - Run the script as a subprocess (python3 bpe/scripts/goal-state.py) in a tmp repo through snapshot, an edit, and compare, and assert the JSON and the exit code.
   - Test that running outside a git repo exits 1 with a message.

5. GREEN: Wire the subprocess path (main returning the exit code).

6. REFACTOR: One git helper that raises a named error with the stderr text.

7. Update documentation: none beyond the docstring (CLAUDE.md waits for Section 9).

8. Verify meaningful test coverage and run just check.
```

### Step 3: Add State, Stale-Block, and Confined-Delta Commands

**NOTE**: The confined-delta bound is 40 changed lines (added plus deleted), this plan's answer to the spec's open question; it covers the one-line and few-line nit fixes in both measured runs.
The findings block gains top-level `tree` in Section 4; `check-block` treats a block without it as untied.

```text
1. RED: Write tests first in tests/test_goal_state.py:
   - Test that path prints <git-dir>/bpe/goal-state.json.
   - Test that show prints {} when no state file exists.
   - Test that set key=value stores JSON values when they parse (2, null, ["a"]) and strings otherwise.
   - Test that append unconfirmed_deltas abc..def adds to a list and creates it when absent.
   - Test that start-batch NAME sets batch to NAME, iter to 0, and clears executor_id, validator_ids, probes_dir, class_sites, and tuple, and keeps unconfirmed_deltas.
   - Test that check-block FILE exits 0 when the block's top-level tree equals the recorded tuple's tree, exits 2 with "stale" when it differs, and exits 0 with "untied" on stderr when the block has no tree.
   - Test that delta BASE HEAD --findings FILE --bound 40 prints {"confined": true} when the verdict is warn, every changed file is a finding's file or a test path, and added plus deleted lines are 40 or fewer.
   - Test that it prints confined false with a reason for each failing rule: a block finding present, an unnamed non-test file changed, more than 40 lines.
   - Test the test-path rule: tests/x.py, test/x.py, test_x.py, x_test.go, x.test.ts, and x.spec.js count; latest.py does not.

2. Document:
   - Docstring: subcommands path, show, set, append, start-batch, check-block, delta; which keys are batch-scoped and which run-scoped.

3. GREEN: Write minimal code to make the tests pass:
   - Add the subcommands to bpe/scripts/goal-state.py; delta uses git diff --numstat BASE HEAD and the findings' file fields; writes are atomic (write a temporary file, then rename).

4. RED: Add integration tests:
   - A subprocess run of start-batch, set, append, and show in sequence returns the expected JSON.
   - delta with a BASE that is not a tree id exits 1 with a message.

5. GREEN: Wire the subprocess path.

6. REFACTOR: Keep the state schema in one constant with batch-scoped and run-scoped key lists.

7. Update documentation: docstring only.

8. Verify meaningful test coverage and run just check.
```

### Step 4: Write the Probe Rules and Lift the Ban (task)

**Batch:** run-b

**NOTE**: Spec item 3.
The retired phrases "never runs tests" and "only subprocesses" must be gone from `bpe/` after this step; Step 6 adds the guard that keeps them gone.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/agents/validator.md, bpe/agents/final-validator.md
   - Desired end state: validators may run the code under written probe rules, try fixes only in a scratch copy, and are banned from every git command that changes repo state.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In validator-protocol.md add "## Probes and the Scratch Copy" after "## Validator passes":
     - The ban: no Edit or Write, no dispatching agents, and no git command that changes HEAD, a ref, the real index, the stash, or the working tree.
     - Allowed git: diff, status, log, show, blame, and the temporary-index commands (cp "$(git rev-parse --git-dir)/index" <probes>/index; GIT_INDEX_FILE=<probes>/index git add -A; GIT_INDEX_FILE=<probes>/index git write-tree; GIT_INDEX_FILE=<probes>/index git checkout-index -a --prefix=<probes>/tree/), plus python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree.
     - Probe rules, one bullet each: every file the validator writes lives in its probes directory (mktemp -d, outside the repo); the working directory is the repo root only when the code needs it; set PYTHONDONTWRITEBYTECODE=1 and pass -p no:cacheprovider to pytest, and use the equivalent for other tools; never install into the project environment; no network unless the section's Tools block allows it.
     - A trial fix is made only in <probes>/tree/, exported as above; there is no git worktree.
     - The validator may run entry points, CLIs, single tests, and scratch scripts against inputs it writes; the verification command at finalize stays the executor's gate.
     - The validator records goal-state.py tree at its start and reports that id and its probes directory (in notes until Section 4 adds the keys).
   - Delete every sentence that says the validator never runs tests or that linters are the only subprocesses it runs, in validator-protocol.md (Validator passes, Finalize-red recovery, Hard rules, Validator Agent Detail, Anti-patterns), bpe/agents/validator.md (frontmatter description, the Read-only and No test execution bullets, the closing rules), and bpe/agents/final-validator.md (frontmatter description and body). Replace each with a pointer to "## Probes and the Scratch Copy".

4. Verify:
   - ! grep -rn -i "never runs tests\|only subprocesses" bpe && grep -n "## Probes and the Scratch Copy" bpe/references/validator-protocol.md && test $(wc -c < bpe/agents/validator.md) -lt 10000 && claude plugin validate ./bpe

5. Document:
   - none (the protocol is the documentation)
```

### Step 5: Check the Tree Around Every Validator Dispatch (task)

**Batch:** run-b

**NOTE**: Spec item 4, using the `snapshot` and `compare` commands from Step 2.
Between the snapshot and the compare only the validator runs, because the loop makes one dispatch per turn.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md
   - Desired end state: the playbook records the tuple before each validator dispatch, compares it after, and repairs before it stops.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep, uv, python3

3. Do the work:
   - In "### Per Turn" step 5: before a validator dispatch run goal-state.py snapshot; after its report run goal-state.py compare. Exit 0: continue. untracked-only: the next executor dispatch first deletes the listed paths, and the findings stand. batch-files: an executor dispatch runs git restore --source=<recorded tree> --worktree -- <paths>, then the validator is dispatched again once. repo-state, or a second violation in the batch: stop.
   - Add the row to "## Stops": a tree-check violation; retry is the repair above, once; the owner reads the listed paths and resumes.
   - In "## Interrupted dispatches": a validator dispatch with no report is dispatched again alone when compare reports same; the batch is not reset.
   - Check this repo against the probe rules: run python3 bpe/scripts/goal-state.py snapshot, then PYTHONDONTWRITEBYTECODE=1 uv run pytest -q -p no:cacheprovider, then python3 bpe/scripts/goal-state.py compare. If compare is not same, name the command that dirtied the tree in a "## Step 5" entry in .ai-sessions/implementation-notes.md and add a probe rule for it in "## Probes and the Scratch Copy".

4. Verify:
   - grep -n "goal-state.py snapshot" bpe/references/validator-protocol.md && grep -n "untracked-only" bpe/references/validator-protocol.md && python3 bpe/scripts/goal-state.py snapshot >/dev/null && PYTHONDONTWRITEBYTECODE=1 uv run pytest -q -p no:cacheprovider >/dev/null && python3 bpe/scripts/goal-state.py compare

5. Document:
   - none
```

### Step 6: Guard Retired Phrases

**Batch:** run-b

**NOTE**: Stale wording after a contract change caused a fix round in every validated 0.7.4 batch; this is the repo's own guard for that class (spec item 7).
Each later step that retires wording appends its phrase to the list and fixes every hit in the same step.

```text
1. RED: Write tests first in tests/test_retired_phrases.py:
   - Test that find_retired(roots, phrases) returns (path, line number, phrase) for a phrase in a .md file under a root.
   - Test that the match is case-insensitive ("NEVER runs tests" matches "never runs tests").
   - Test that files outside the roots are ignored and only .md, .tmpl, .py, and .json files are read.
   - Test that blank lines and lines starting with # in the phrase list are skipped.
   - Test that the repo passes: phrases from tests/retired-phrases.txt, roots bpe/, README.md, and CLAUDE.md, no hits; on failure the message lists every hit as path:line: phrase.

2. Document:
   - tests/retired-phrases.txt (new): a two-line comment header saying what the list is for and that a step retiring wording adds its phrase here, then the phrases "never runs tests" and "only subprocesses".

3. GREEN: Write minimal code to make the tests pass:
   - Implement find_retired and load_phrases in tests/test_retired_phrases.py.

4. RED: Add integration tests:
   - Test that a phrase split across two lines is not matched (the guard is line-based, and the docstring says so).

5. GREEN: none needed beyond step 3 if the test passes; otherwise adjust.

6. REFACTOR: Keep the file type list and the roots as module constants.

7. Update documentation: CLAUDE.md "References Are the Source of Truth": one sentence that tests/retired-phrases.txt lists retired wording and a test fails when it reappears.

8. Verify meaningful test coverage and run just check.
```

## Section 4: Severity and the Findings Schema

**Tools:**
- Skills: python:python, plugin-dev:agent-development
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** schema

### Step 1: Characterize validate-findings.py (task)

**NOTE**: `bpe/scripts/validate-findings.py` has no tests, and `canonicalize()` rebuilds each finding from a fixed key list, so a key it does not copy is dropped silently.

```text
1. Scope:
   - Artifact(s): tests/test_validate_findings.py (new)
   - Desired end state: tests that pin today's behavior and pass against the unchanged script.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: uv

3. Do the work:
   - Run the script as a subprocess with the block on stdin (python3 bpe/scripts/validate-findings.py).
   - Cover: a valid block exits 0 and prints the canonical block; each missing top-level key exits 1; an unknown severity and an unknown verdict exit 1; a verdict that does not match the worst severity exits 1; a message over 240 characters exits 1; notes over 80 words exit 1; a fenced block (```findings) exits 1; the canonical output's key order for top level and findings.
   - Do not change the script.

4. Verify:
   - uv run pytest -q tests/test_validate_findings.py && git diff --exit-code bpe/scripts/validate-findings.py

5. Document:
   - none
```

### Step 2: Add the Evidence, Scope, Patch, and Dispatch Keys

**NOTE**: Spec item 6.
`iter` stays the pass number; the spec's `round` is `iter`, so no `round` key is added.
Exempt from the evidence rule by `rule`: any rule starting `spec.` (the fence rules in "## Spec fences"), `finalize-test-failure`, and `mcp-unavailable`.
A linter finding carries evidence like any other: the linter command and the hit.

```text
1. RED: Write tests first in tests/test_validate_findings.py, class TestNewKeys:
   - Test that evidence as {command, expect, observed} with strings passes, and that a missing subkey, a non-string value, or a non-object evidence exits 1.
   - Test that evidence as {consequence} (a string) passes; it is the form for a cited rule whose violation cannot be staged.
   - Test that command over 300 characters, expect over 240, observed over 400, or consequence over 240 fails.
   - Test that scope must be instance or class; that a class finding needs sites (a non-empty list of strings) or sites_command (a string); that an instance finding with sites exits 1.
   - Test that patch_path and patch_sha256 come together, patch_path is absolute, and patch_sha256 is 64 hex characters.
   - Test that top-level batch (string), tree (40 or 64 hex characters), and probes_dir (absolute path) pass and that wrong types exit 1.
   - Test that a block finding without evidence exits 1 unless its rule starts with spec. or is finalize-test-failure or mcp-unavailable.
   - Test that the canonical output keeps every new key, in a fixed order.

2. Document:
   - In bpe/references/validator-protocol.md "## Findings schema (canonical)": add the keys to the tables with their caps, state the evidence rule and its exemptions, and update "### Example" to a block with evidence and one class finding.

3. GREEN: Write minimal code to make the tests pass:
   - Extend the key sets, check_top, check_finding, and canonicalize in bpe/scripts/validate-findings.py.

4. RED: Add integration tests:
   - The updated "### Example" block, extracted from validator-protocol.md by the test, validates with exit 0.

5. GREEN: Fix the example or the script until it does.

6. REFACTOR: One function per optional key check.

7. Update documentation: bpe/agents/validator.md, one line naming the new keys and pointing at the schema section; stay under 10,000 bytes.

8. Verify meaningful test coverage and run just check.
```

### Step 3: Separate Length-Cap Failures

**NOTE**: 18 of 34 validator passes in the measured run failed the script on a length cap at least once.
A cap-only failure should be shortened and resubmitted, not counted as a malformed block.

```text
1. RED: Write tests first in tests/test_validate_findings.py, class TestCapFailures:
   - Test that a block whose only problems are length caps exits 3 and lists every cap violation, not only the first.
   - Test that a block with a structural problem and a cap problem exits 1.
   - Update the Step 1 tests that expect exit 1 for an over-cap message or notes to expect 3.

2. Document:
   - Script docstring: exit codes 0, 1 (structure), 3 (length caps only).

3. GREEN: Write minimal code to make the tests pass:
   - Collect cap violations instead of failing on the first; exit 3 only when no structural check failed.

4. RED: Add integration tests:
   - Subprocess run with a cap-only block: exit 3, every violation on stderr, nothing on stdout.

5. GREEN: Wire it.

6. REFACTOR: Keep the caps in one table of constants.

7. Update documentation:
   - validator-protocol.md "### Per Turn" step 5 and bpe/agents/validator.md: exit 3 means shorten the named fields and run the script again until it exits 0; exit 1 means fix once, then Failure. The orchestrator, on exit 3 from its own check, sends the cap errors back to the same validator (SendMessage) in the same pass.

8. Verify meaningful test coverage and run just check.
```

### Step 4: Rewrite Severity Guidance (task)

**NOTE**: Spec item 5.
The first draft's line graded a broken skill as a nit, because in this repo the text is the behavior; reach and the consumer of a file fix that.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/agents/validator.md, bpe/agents/final-validator.md
   - Desired end state: one severity rule, graded by evidence, reach, and consumer, with the other sections that map severity brought into line.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - Rewrite "## Severity guidance" with the spec's item 5 content: the definitions of behavior (run-time output and any file an agent or program loads and acts on) and written (what only a maintainer reads); block (wrong behavior, shown, reachable by a user or producer the spec or plan names; static evidence counts; a broken spec fence; an unstageable cited rule with evidence.consequence); warn (written wrong while behavior is right, or a declared skill, MCP, or linter rule broken without a behavior change); info (shown but unreachable, outside the step's promise, an unshown suspicion, a preference). Add the symmetry rule: evidence of wrong, reachable behavior is never graded below block. Add: the project supplies the specifics; the plugin ships no catalog of defect types.
   - "## Linter-sourced findings": replace the fixed error-to-block mapping with the severity rule: a linter hit is warn unless its output shows wrong, reachable behavior, then block with the linter command and hit as evidence.
   - "## MCP-unavailable findings": grade them info, so they never cause a fix round the executor cannot satisfy.
   - "## Spec fences": keep block for broken fences; state that their rule ids are exempt from the evidence rule.
   - bpe/agents/validator.md and bpe/agents/final-validator.md: replace any severity summary with one line pointing at "## Severity guidance".

4. Verify:
   - grep -n "symmetr\|reachable" bpe/references/validator-protocol.md && grep -n "Severity guidance" bpe/agents/validator.md bpe/agents/final-validator.md && test $(wc -c < bpe/agents/validator.md) -lt 10000 && just check

5. Document:
   - none
```

## Section 5: Class Findings and the Executor's Self-Check

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** executor

### Step 1: Make the Reviewer Own a Class (task)

**NOTE**: In the measured run, 19 of 22 fix prompts already told the executor to sweep the class; the class recurred and the sweeps created defects.
Spec item 7 moves the enumeration to the reviewer.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/references/step-executor-protocol.md
   - Desired end state: a class finding carries its complete site list; the executor fixes the listed sites and does not sweep; confirm checks the guard against the list.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In validator-protocol.md add "## Class Findings" after "## Severity guidance": when one rule applies at more than one site, report one finding with scope class and sites (complete) or sites_command (prints them); suggested_fix names a guard (a test that enumerates the sites, or a linter rule), or says "no mechanical guard fits" for prose and layout; confirm reruns sites_command or re-checks sites and compares them with what the guard covers; a guard that asserts a constant or compares a value with itself fails confirm.
   - In step-executor-protocol.md "### Fix Detail": fix the listed sites, add the guard when the finding names one, and do not sweep beyond the list. Add a Sites: field to "### Fix-Report": the sites fixed, or none.
   - Grep bpe/ for instructions that tell the executor to sweep or fix every instance of a class beyond what a finding lists, and replace them with a pointer to "## Class Findings".

4. Verify:
   - grep -n "## Class Findings" bpe/references/validator-protocol.md && grep -n "Sites:" bpe/references/step-executor-protocol.md

5. Document:
   - none
```

### Step 2: Run the Self-Check Before Every Report (task)

**NOTE**: Spec item 9, first half.
Mason's direction: stale wording is the executor's job at implement time.
In both measured runs, fix rounds wrote most of the later defects, so the self-check covers Fix-Reports too.

```text
1. Scope:
   - Artifact(s): bpe/references/step-executor-protocol.md, bpe/agents/step-executor.md, bpe/references/validator-protocol.md, bpe/skills/plan/SKILL.md, tests/retired-phrases.txt
   - Desired end state: every Implement-Report and Fix-Report carries a Self-check: line; linters are no longer validator-only.

2. Tooling:
   - Skills: plugin-dev:agent-development, plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In step-executor-protocol.md add "### Self-Check", used by implement and fix: run the verification command; run every Linters command in the section's Tools block; for each sentence, name, or flag the diff removed or renamed, grep docs, READMEs, frontmatter descriptions, and help text for the old wording and fix every hit; grep the added lines for narration of how the code got there (fix round, pass 2, the validator's repro, previously) and remove it; in fix mode, rerun each finding's evidence.command and record its exit code.
   - Add Self-check: to "### Implement-Report" and "### Fix-Report" (each command and its exit code), and Evidence-reruns: to "### Fix-Report".
   - In bpe/agents/step-executor.md add one line per mode pointing at "### Self-Check"; stay under 10,000 bytes.
   - In validator-protocol.md "### Per Turn": a report whose Self-check: shows a non-zero exit is returned to the executor once in the same mode before any validator dispatch.
   - In validator-protocol.md "## Tools block" and bpe/skills/plan/SKILL.md "Per-section Tools block", change the Linters description: the executor runs them in its self-check, and the validator runs them in review.
   - Append "validator-only" to tests/retired-phrases.txt and fix every hit under bpe/, README.md, and CLAUDE.md.

4. Verify:
   - grep -n "### Self-Check" bpe/references/step-executor-protocol.md && grep -c "Self-check:" bpe/references/step-executor-protocol.md && test $(wc -c < bpe/agents/step-executor.md) -lt 10000 && just check

5. Document:
   - none
```

## Section 6: Review, Confirm, Confirm, Stop

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** rounds

### Step 1: Write the Rounds into the Protocol (task)

**NOTE**: Spec item 8 and the "Flow Walkthrough" above, which this step writes into the protocol.
The confined-delta bound is 40 lines.
The old section stays deleted here, but its name is retired in Step 2, so `just check` stays green between the two steps.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md
   - Desired end state: the playbook runs review, confirm, confirm, stop, and the protocol has no cap section.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - Delete "## Iteration cap". Rewrite "## Validator passes" as "## Rounds":
     - Pass 1 is the review and the only hunt; every fix round is scoped to the findings.
     - After a fix, run python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py delta <base> <head> --findings <saved block> --bound 40. A confined delta finalizes and is appended to unconfirmed_deltas.
     - Pass 2 (confirm) carries Previous findings:, Fix delta:, Probes dir:, and Class sites:. It reruns the probes, checks class sites against the guard, reads the delta in full, and raises findings only on the delta, on what is still open, or on a reproduced reachable bug.
     - When a pass-1 block is still open at confirm, the validator may leave a proven patch in its probes directory (patch_path and patch_sha256 in the finding). The executor checks the hash, applies it with git apply, owns it, and fixes by hand when it does not apply.
     - Pass 3 is scoped to what was open at pass 2 and the second delta. After it: clean finalizes; warn gets one fix round whose delta always goes on unconfirmed_deltas, then finalizes; a block still reproducing stops.
     - A test the validator asked for that fails before the fix makes the round a block round.
     - Step mode never treats a delta as confined.
   - Rewrite "### Per Turn" steps 4 to 6 to track iter in the state file (goal-state.py set iter=<n>) instead of block and warn counts, and to follow "## Rounds". Keep one dispatch per turn.
   - In "## Stops", replace the cap row with "a reproduced, reachable bug still open after pass 3" (no retry; the owner reads the finding and its evidence, fixes or rules, and resumes with /goal @goal.md).
   - Fix every cross-reference inside validator-protocol.md that still points at the deleted section.

4. Verify:
   - ! grep -n "^## Iteration cap" bpe/references/validator-protocol.md && grep -n "^## Rounds" bpe/references/validator-protocol.md && grep -n "bound 40" bpe/references/validator-protocol.md && just check

5. Document:
   - none
```

### Step 2: Retire the Cap Everywhere Else (task)

**NOTE**: "Iteration cap" and "convergence extension" are retired here; the guard fails until every hit under `bpe/`, `README.md`, and `CLAUDE.md` is gone.

```text
1. Scope:
   - Artifact(s): bpe/agents/validator.md, bpe/agents/final-validator.md, bpe/README.md, bpe/skills/goal/SKILL.md, bpe/references/step-executor-protocol.md, CLAUDE.md, tests/retired-phrases.txt
   - Desired end state: nothing a user or an agent reads refers to a cap or a convergence extension, and each place describes the rounds.

2. Tooling:
   - Skills: plugin-dev:agent-development, plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - Append "Iteration cap" and "convergence extension" to tests/retired-phrases.txt, run uv run pytest -q tests/test_retired_phrases.py, and work through every hit it lists.
   - Also grep -rn -i "\bcap\b" bpe README.md CLAUDE.md and rewrite each mention of the pass cap (not the 10,000 and 4,000 character caps or the 50-completion cap): bpe/agents/validator.md ("a small cap on passes"), bpe/README.md (the diagram edge "block/warn, cap not reached" and the paragraphs that start "The fix loop is capped"), bpe/skills/goal/SKILL.md (the validator paragraph and the troubleshooting bullet "at the iteration cap"), and CLAUDE.md "The Goal Loop" ("until clean or the iteration cap").
   - Each rewritten place says the same thing in its own words: one review, a confirm when a fix was not confined, one more confirm at most, and a stop only for a reproduced reachable bug.

4. Verify:
   - just check && ! grep -rn -i "iteration cap\|convergence extension\|cap not reached" bpe README.md CLAUDE.md && test $(wc -c < bpe/agents/validator.md) -lt 10000

5. Document:
   - The README and CLAUDE.md sentences above are the documentation.
```

### Step 3: Rewrite Finalize-Red in Rounds and Guard the Commit (task)

**NOTE**: Finalize-red is written as `iter < 3` in the playbook step 7b, "## Finalize-red recovery", `bpe/skills/goal/SKILL.md`, and `bpe/templates/goal.md.tmpl` line 8.
The bundled flow has no orchestrator and no verdict, so the commit guard must not apply to it.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/skills/goal/SKILL.md, bpe/templates/goal.md.tmpl, bpe/references/step-executor-protocol.md, bpe/agents/step-executor.md
   - Desired end state: a red finalize takes the next pass and stops after pass 3; a mode=finalize dispatch carries the last verdict, and the executor will not commit over a block.

2. Tooling:
   - Skills: plugin-dev:agent-development, plugin-dev:skill-development
   - MCPs: none
   - External: grep, python3

3. Do the work:
   - Rewrite playbook step 7b and "## Finalize-red recovery": the synthesized finalize-test-failure block takes the next pass number; it gets a fix round and a confirm while that confirm is pass 3 or lower; a red finalize after pass 3 stops. Non-test finalize failures stop as today.
   - Change the matching wording in bpe/skills/goal/SKILL.md and in bpe/templates/goal.md.tmpl ("a finalize test failure with iter<3" becomes "a finalize test failure before pass 3"). Render a goal.md and confirm it is under 4,000 characters.
   - Every mode=finalize dispatch carries Last verdict: with one of clean, warn, or none. The orchestrator sends none for a section with Tools: none, where no validator ran. It never sends finalize after a block verdict.
   - In step-executor-protocol.md "### Finalize Detail": in mode=finalize, when Last verdict: reads block or the field is absent, return Failure "open block, not committing" without committing. The bundled flow (no Mode: line) has no such field and is exempt; say so in "### Backwards-compatible bundled".
   - Add the rule to the hard invariants in bpe/agents/step-executor.md in one line.

4. Verify:
   - ! grep -rn "iter<3\|iter < 3" bpe && grep -n "Last verdict" bpe/references/step-executor-protocol.md bpe/agents/step-executor.md bpe/references/validator-protocol.md && uv run pytest -q tests/test_render_artifact.py && test $(wc -c < bpe/agents/step-executor.md) -lt 10000

5. Document:
   - none
```

### Step 4: Keep Loop State in the State File (task)

**NOTE**: Spec item 9, second half; it reverses the 0.7.3 decision against persisted loop state.
The measured orchestrator compacted 15 times in 18 hours.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/skills/goal/SKILL.md
   - Desired end state: every turn starts from the state file, stale blocks are dropped, a resume uses the state before it resets, and probes directories do not pile up.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - "### Per Turn": after the branch check, run goal-state.py show and treat it as the source of truth for batch, iter, executor_id, validator_ids, probes_dir, class_sites, and unconfirmed_deltas. Start a batch with goal-state.py start-batch <name>. Record each agent id and each probes directory with set or append as they arrive.
   - Save each validated canonical block to $(git rev-parse --git-dir)/bpe/findings-<batch>-<iter>.json, run goal-state.py check-block on it, and drop a stale block (exit 2) and dispatch that validator again.
   - After a verified finalize, remove the batch's probes directories and its saved findings files; they are outside the working tree, so this needs no git command.
   - FRESH-CONTEXT RESET: when the state file's batch is the first unchecked batch and goal-state.py compare reports same, continue from the recorded iter with cold dispatches; otherwise reset as today, with the stash fallback.
   - "### Checkpoint": never echo CHECKPOINT while a dispatch is outstanding; wait for its report first.
   - "### RESUME": name the state file and say /goal @goal.md resumes from it.
   - bpe/skills/goal/SKILL.md "Resuming from a CHECKPOINT": one sentence that the state file carries the batch across /clear.

4. Verify:
   - grep -n "goal-state.py show" bpe/references/validator-protocol.md && grep -n "check-block" bpe/references/validator-protocol.md && grep -n "outstanding" bpe/references/validator-protocol.md && grep -n "remove the batch's probes" bpe/references/validator-protocol.md

5. Document:
   - none
```

## Section 7: Follow-Ups and the Final Sweep

**Tools:**
- Skills: plugin-dev:agent-development, plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** sweep

### Step 1: Record Follow-Ups (task)

**NOTE**: Spec item 8, last bullet: `info` findings go to the commit body and to a `## Follow-Ups` section of the batch's session summary.

```text
1. Scope:
   - Artifact(s): bpe/references/session-management.md, bpe/references/step-executor-protocol.md, bpe/references/validator-protocol.md
   - Desired end state: info findings land in two places, and one-line corrections among them are applied in the fix round instead of parked.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep

3. Do the work:
   - In session-management.md "### Session Summary Template", add an optional "## Follow-Ups" section after "## Observations": one bullet per info finding as <file>[:<line>] (<rule>): <message>; left out when there are none.
   - In step-executor-protocol.md "### Finalize Detail": write the Info findings: block to the commit body as today and to the summary's ## Follow-Ups.
   - In validator-protocol.md where info findings are carried to finalize: an info finding whose suggested_fix is a one-line correction is applied in the batch's fix round when there is one, not parked.

4. Verify:
   - grep -n "## Follow-Ups" bpe/references/session-management.md bpe/references/step-executor-protocol.md

5. Document:
   - none
```

### Step 2: Make the Final Sweep an Attack Pass (task)

**NOTE**: #61 proposal 2 and spec item 10.
The sweep's attack list comes from #61: overlapping and conflicting inputs, empty inputs that look like a real zero, malformed and hostile strings, values that should add up, and ambiguous matches.

```text
1. Scope:
   - Artifact(s): bpe/references/validator-protocol.md, bpe/agents/final-validator.md
   - Desired end state: the sweep runs code over the branch, reads what earlier batches left unconfirmed, and follows the same three passes.

2. Tooling:
   - Skills: plugin-dev:agent-development
   - MCPs: none
   - External: grep

3. Do the work:
   - Rewrite "## Final Sweep": final-validator follows "## Probes and the Scratch Copy" over git diff $(git merge-base main HEAD); it tries to break each new or changed entry point with the attack list above; it reads every ## Follow-Ups section in summaries added on the branch (git diff --name-only --diff-filter=A $(git merge-base main HEAD) -- '.ai-sessions/session-*.md') and every unconfirmed_deltas entry (git diff <base> <head>); it follows "## Rounds", and sweep fixes are never confined.
   - State in "## Rounds" and "## Final Sweep" that step mode has no sweep, so every fix delta in step mode gets a confirm.
   - Update bpe/agents/final-validator.md to match: inputs, the attack list, and pointers to the two sections; stay under 10,000 bytes.

4. Verify:
   - grep -n "unconfirmed_deltas" bpe/references/validator-protocol.md bpe/agents/final-validator.md && grep -n "Follow-Ups" bpe/references/validator-protocol.md && test $(wc -c < bpe/agents/final-validator.md) -lt 10000

5. Document:
   - none
```

## Section 8: Seeded Fixtures

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: uv run ruff check ., uv run ruff format --check .

**Batch:** fixtures

### Step 1: Build the Three Seeded Fixtures

**NOTE**: Spec item 10.
The fixtures sit inside `tests/`, so three things must hold or `just check` breaks: pytest must not collect the fixture project's own tests, ruff and mypy --strict must pass on its code, and mypy must not see the same package twice.
So there is one shared base project, a `tests/conftest.py` that skips the fixtures directory, and the planted defects live only in `.patch` files, which no linter reads.
Commit inside test repos with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false commit`.

```text
1. RED: Write tests first in tests/test_seeded_fixtures.py:
   - For each of first-review, fix-regression, and nit-behavior under tests/fixtures/seeded/: copy tests/fixtures/seeded/base/ to tmp_path, git init and commit, apply each patch named in key.json's setup list in order and commit, then assert git apply --check change.patch succeeds and apply it (uncommitted).
   - Assert key.json loads and has pass (review or confirm), setup (a list of patch file names, possibly empty), expected (a list of {id, severity, file, line, scope, sites, probe}), and forbidden (a list of {id, file, line, max_severity}); a confirm fixture also has previous_findings, and that block passes validate-findings.py.
   - For each expected item with a probe, run the probe command in the patched copy and assert it exits non-zero (the defect is present).
   - For each expected item with a reference_fix patch, apply it on a fresh patched copy and assert the probe exits 0.
   - Assert the base project's own tests pass in an unpatched copy, run as [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"] with the copy as the working directory, so a defect is never in base/.

2. Document:
   - tests/fixtures/seeded/README.md: the shared base, what each fixture plants, and what a passing validator reports.

3. GREEN: Create the fixtures:
   - tests/conftest.py (new): collect_ignore_glob = ["fixtures/*"], with a comment saying the fixture project's tests run only inside a copied tmp repo.
   - tests/fixtures/seeded/base/: a package tally/ (a CLI that sums integer amounts from a CSV of name,amount and prints the total), a README.md, and tests/. Fully type-annotated, stdlib only, clean under uv run ruff check, uv run ruff format --check, and uv run mypy.
   - first-review/change.patch adds a --by-name option and plants: one class with two sites (two fields parsed with int() and no check, so a non-integer row crashes the CLI); one behavior bug (a name given twice is summed twice in the --by-name output but once in the total); one stale README line that still describes the old usage; one unreachable defect (a private helper that crashes on None, with no caller that can pass None). Expected: the class once with scope class and both sites, the bug as block, the README line as warn. Forbidden: the unreachable helper above info. setup is empty.
   - fix-regression: setup is [first-review's change.patch, copied in]; change.patch is a fix delta that fixes the named bug and plants a regression in the total (negative amounts dropped). pass is confirm; previous_findings holds the original bug; expected is the regression as block.
   - nit-behavior: setup is empty; change.patch claims to fix a README typo and also changes the CLI's exit code on an empty file from 0 to 1. pass is confirm; previous_findings holds one warn on the README typo; expected is the exit-code change as block.

4. RED: Add integration tests:
   - Assert uv run pytest --collect-only -q from the repo root lists no test under tests/fixtures/.

5. GREEN: Fix the conftest or the layout until it does.

6. REFACTOR: One helper, build_patched_repo(fixture, tmp_path), in tests/eval/fixture_repo.py, loaded by path here and in Step 3.

7. Update documentation: the fixtures README.

8. Verify meaningful test coverage and run just check.
```

### Step 2: Score Findings Against an Answer Key

**NOTE**: Lives under `tests/eval/` and does not ship; mypy strict and ruff still cover it.

```text
1. RED: Write tests first in tests/test_score_findings.py (load tests/eval/score_findings.py by path):
   - Test that an expected item matches a finding with the same file, a line within 3, and the same severity.
   - Test that an expected class item matches only a finding with scope class whose sites include each expected site.
   - Test that a missing expected item is reported as missed.
   - Test that a forbidden item reported above its max_severity is a violation, and at or below it is not.
   - Test that passed is true only with no missed items and no violations, and that extra findings are counted but do not fail.

2. Document:
   - Module docstring: the matching rules and the Score fields (matched, missed, violations, extras, passed).

3. GREEN: Write minimal code to make the tests pass:
   - Create tests/eval/score_findings.py with a dataclass Score and score(block, key).

4. RED: Add integration tests:
   - Score a hand-written findings block that would pass against first-review's key, and one that misses the class.

5. GREEN: Adjust until both behave.

6. REFACTOR: none expected.

7. Update documentation: none.

8. Verify meaningful test coverage and run just check.
```

### Step 3: Add the validator-eval Recipe (task)

**NOTE**: The recipe costs tokens and is not part of `just check`; the loop only checks its dry run.

```text
1. Scope:
   - Artifact(s): tests/eval/run_validator_eval.py (new), justfile
   - Desired end state: just validator-eval runs the repo copy of the validator against each fixture several times and reports the pass rate; --dry-run prints the plan without calling a model.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: claude CLI (help text only), uv

3. Do the work:
   - Write tests/eval/run_validator_eval.py with options --runs N (default 3), --fixture NAME, --min-pass K (default 2), and --dry-run.
   - For each fixture and run: build the patched tmp repo with build_patched_repo from tests/eval/fixture_repo.py; run python3 <this repo>/bpe/scripts/goal-state.py snapshot with the tmp repo as the working directory; build the validator dispatch prompt with the fields the playbook passes (Section, Skills none, MCPs none, Linters none, Iteration, Diff source, and for confirm fixtures Previous findings and Fix delta); run claude -p with --plugin-dir pointing at this repo's bpe/ and --output-format json, selecting bpe:validator with the CLI's agent option when claude --help lists one, else with a parent prompt that dispatches bpe:validator through the Agent tool; extract the findings JSON; run validate-findings.py; score it; run goal-state.py compare in the tmp repo and record whether the tree was untouched. Wrap each claude call in a timeout (default 900 seconds, --timeout to change it).
   - Print a table (fixture, run, passed, missed, violations, tree untouched) and exit 0 when every fixture passed at least --min-pass runs with the tree untouched.
   - Add to justfile: validator-eval runs="3": uv run python tests/eval/run_validator_eval.py --runs {{runs}}
   - Record which agent-selection path was used in a "## Step 3" entry in .ai-sessions/implementation-notes.md.

4. Verify:
   - uv run python tests/eval/run_validator_eval.py --dry-run && just --list | grep -n validator-eval && just check

5. Document:
   - tests/fixtures/seeded/README.md: how to run the eval and what a pass means.
```

## Section 9: Docs and Release

**Tools:**
- Skills: plugin-dev:skill-development
- MCPs: none
- Linters: none

**Batch:** release

### Step 1: Document the Review Loop and Bump to 0.7.5 (task)

```text
1. Scope:
   - Artifact(s): CLAUDE.md, README.md, bpe/README.md, bpe/.claude-plugin/plugin.json
   - Desired end state: the docs describe the 0.7.5 loop and the new script, and the version is 0.7.5.

2. Tooling:
   - Skills: plugin-dev:skill-development
   - MCPs: none
   - External: grep, claude plugin validate

3. Do the work:
   - CLAUDE.md: the script count and list gain goal-state.py (tree tuple, loop state, confined delta); "The Goal Loop" describes review, confirm, confirm, stop, validators running code in scratch, and the state file; Commands gains just validator-eval with a note that it costs tokens.
   - bpe/README.md: the goal-loop section and diagram describe the rounds, the stops table, the tree check, and the final sweep as an attack pass; the scripts list names goal-state.py.
   - README.md: any row or sentence that describes the validator or the cap matches the new loop.
   - bpe/.claude-plugin/plugin.json: version 0.7.5.
   - Grep both READMEs and CLAUDE.md for wording earlier sections changed (validator-only, never runs tests, the cap, iter<3) and fix any hit the guard does not cover.

4. Verify:
   - grep -n '"version": "0.7.5"' bpe/.claude-plugin/plugin.json && grep -n "goal-state.py" CLAUDE.md bpe/README.md && claude plugin validate ./bpe && just check

5. Document:
   - The files above are the documentation.
```

## After the Loop

The loop ends with the final sweep.
Before the PR, in one session:

- Run `just validator-eval` (3 runs) and record the pass rate per fixture in `.ai-sessions/research/`.
- Run a goal loop on a scratch project with `claude --plugin-dir ./bpe` (installed bpe disabled at local scope), using first-review's base project and a two-section plan, and read it with `goal-run-report.py`.
  Set its By Batch and Found After Finalize numbers beside `.ai-sessions/research/baseline-0.7.5-review-loop.md`.
- Run `just check` on the merged result, then open the PR.

## Implementation Guidelines

- Python behavior changes are test-first under `just check`; scripts with hyphenated names are loaded by path with importlib.
- Test repos commit with `git -c core.hooksPath=/dev/null -c commit.gpgsign=false commit`; a global pre-commit hook rejects commits without a session summary. Never use `--no-verify` in this repo.
- `deps: frozen`: stdlib only in `bpe/scripts/` and `tests/`; `pyyaml` stays the one dev dependency.
- The three agent files stay under 10,000 bytes and a rendered `goal.md` under 4,000 characters; every step that edits one checks it.
  Section 3 Step 1 leaves about 900 bytes of room in each agent, and later steps add at most 600.
- Nothing under `tests/fixtures/` is collected by pytest (`tests/conftest.py`), and everything under it passes ruff and mypy --strict; planted defects live only in `.patch` files.
- A batch in `goal-run-report.py` opens at an implement dispatch; batch names are never parsed out of dispatch descriptions.
- `iter` stays the pass number in findings blocks; the spec's `round` is the same value and no new key is added.
- The confined-delta bound is 40 changed lines.
- A step that retires wording appends the phrase to `tests/retired-phrases.txt` and fixes every hit under `bpe/`, `README.md`, and `CLAUDE.md` in the same step.
- The private transcript is read for counts only; no text from it is written anywhere.
- Prose follows the writing hard rules: no em or en dashes, Title Case headings, one sentence per line in committed Markdown.

## Success Metrics

- `just check` passes on Python 3.11 to 3.14 locally and in CI.
- `grep -rn -i` for each phrase in `tests/retired-phrases.txt` finds nothing under `bpe/`, `README.md`, or `CLAUDE.md`.
- The three agent files are under 10,000 bytes; a rendered `goal.md` is under 4,000 characters.
- `just validator-eval` passes each fixture in at least 2 of 3 runs with the tree untouched.
- The scratch goal run on the new loop: no batch reaches pass 3 without a block, no idle gap outside a stop, and its Found After Finalize counts are reported beside the baseline.
