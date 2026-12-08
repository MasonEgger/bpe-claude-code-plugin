# Spec Package: BPE 0.7.5 Review Loop

The work package for this release, moved verbatim from spec.md on 2026-12-08 when spec.md was migrated to the canonical layout.
It is a record of what the release set out to build, not a description of the plugin today; for that, read `## Goals` in spec.md.

## 0.7.5 Review Loop (2026-12-03, requested; revised 2026-12-04)

The fourth patch release of the 0.7 line, and a change to the order triaged on 2026-11-03.
It covers the review-loop half of #61 (validators never execute the code under review) and the four small defects in #63.
The plan-format half of #61 (acceptance cases written at plan time, a `Probes:` line), parallel focused validators, and class rules carried into implement dispatches are 0.7.6.
The review renderer (#17) moves from 0.7.5 to the release after 0.7.6, and this repo's `/bpe:retrofit --resync` moves with it to the end of the line.

The aim, in Mason's words from the 2026-12-03 design session: treat the validator as the senior engineer and the step executor as the junior one; correctness comes first; an ideal batch takes one validation pass, two or three when it is hard; the loop never sits waiting on permission to keep going.

This package was revised on 2026-12-04 after an adversarial review, saved in `.ai-sessions/research/review-0.7.5-spec-adversarial.md`.
The first draft is commit `9db2788`.
The review found a wrong total, a misread cause, and three decisions that would have shipped unreviewed changes; "Design Decisions" below marks what changed and why.

### Evidence

The design rests on two measured runs.
The round counts and the idle gap were read with `goal-run-report.py`.
The finer counts come from the review's reading of the same transcripts and were not re-verified a second time.

**A 9-step goal run in another repo (2026-12-03, installed 0.7.3):**

- Steps 2 to 9 took 3, 3, 4, 4, 5, 3, 7, and 3 validation rounds: 32 for 8 steps, a mean of 4.0.
- 51 percent of 589 subagent minutes went to validating and fixing.
- The cap stopped the run five times, and four of those had a reproduced behavior defect open.
  One stop sat idle for more than 6 hours over a single test-quality warning.
- The validators were already running the code in 32 of 34 passes, because the orchestrator's dispatch prompts allowed it.
  None wrote into the repo or ran a mutating git command.
  So execution was present and the rounds still multiplied.
- 28 block and warn findings were raised after pass 1 (5 blocks, 23 warns), against 52 in pass 1.
  - 19 sat in code or text a fix round had written or should have updated.
  - 9 sat in original batch code, each a further instance of a class pass 1 had already flagged.
  - 3 were taste.
- The executor was not ignoring the class.
  19 of the 22 fix prompts told it to sweep the class, every implement prompt named the recurring class, and a sweep test existed by the sixth step.
  The class still recurred in seven of eight steps, and the sweeps themselves produced findings: one turned a one-rule fix into seven new rules, one of which rejected valid output.
- The re-checks that confirmed a one-line fix cost 3.4 subagent minutes in total.
  The cost was the stop, not the re-check.
- The last step was run by hand with several changes at once: three focused validators in parallel, fixes scoped to the findings with no sweeps, guard tests required at implement time, re-checks scoped to the fix delta, a stronger executor, and a ruling Mason made mid-run that a defect reachable only through hand-written malformed input is carried as a warning and not fixed.
  It closed in one review round and two small re-checks, and it used the most subagent minutes of any step.
  About 12 of the 28 later findings were of the kind that ruling demoted.
- 18 of 34 validator passes failed `validate-findings.py` on a length cap at least once.
- The orchestrator's context compacted 15 times in 18 hours, and no CHECKPOINT was echoed.

**The 0.7.4 run in this repo (2026-11-22):**

- 20 validator passes for 8 validated batches, 2.5 a batch.
- 7 of 8 first passes were warn-only, and 3 of those 7 re-checks found more.
  In the worst of them every new finding was in text the fix had just changed.
- The final sweep ran the new scripts, against the rule, and caught the release's one block.
- The gate was `pytest`, which tests no prose, in a repo that is mostly prose.

**What the evidence says.**

- Letting validators run code is necessary and does not by itself reduce rounds.
- Fix rounds are the largest source of later findings, and wide "fix the class" sweeps by the executor made that worse.
- A fix that nobody re-reads is where this loop has failed before (lessons of 2026-11-11 and 2026-11-13).
- Whether a defect is reachable did more for the round count than any loop rule.
- The permission wait, not the number of passes, is what cost the hours.

### Goal

Ten work items, in two phases.
Phase 1 is items 1 and 2; it is small, and it gives a before-picture on this repo.

1. **The #63 fixes, and what a stop does.**
   - The Archive routine writes no `**Shipped:**` line for a plan with unchecked items.
   - `just check` and CI run the same Python versions.
   - The playbook names `git stash push -u` as the fallback for a denied reset.
   - `references/validator-protocol.md` gains one table of every path that ends a batch or a run: trigger, retry rule, and what the owner does.
     It covers the open-bug stop, a malformed findings block, a Validator-Failure, an executor Failure, a failed finalize verification, a tree-check violation, the 50-completion cap, CHECKPOINT, and a denied reset.
   - The playbook and `skills/goal/SKILL.md` say what the orchestrator does when the `/goal` stop hook rejects a stop, for every stop and not only CHECKPOINT.
     The plan's first step tests what the stop hook accepts in a scratch repo; the wording follows what the test shows.
2. **Measurement.**
   - `scripts/goal-run-report.py` reports, per batch: validator passes, whether pass 3 was reached, the stop reason, subagent minutes and tokens, idle time between dispatches, and context compactions.
     Test-first, with a fixture transcript.
   - It also reports findings raised against a batch after that batch finalized (final-sweep findings attributed to the batch that introduced the file and line).
     That is the number for correctness; rounds are only the number for cost.
   - `.ai-sessions/research/` gets a baseline note: 4.0 passes a step in the measured run, 2.5 a batch in this repo's 0.7.4 run, and the five cap stops.
3. **Validators run the code.**
   - `agents/validator.md`, `agents/final-validator.md`, and `references/validator-protocol.md` drop "never runs tests" and "linters are the only subprocesses".
   - The ban is reworded: no `Edit` or `Write`, no dispatching agents, and no git command that changes HEAD, a ref, the real index, the stash, or the working tree.
     Git commands that use a temporary index (`GIT_INDEX_FILE`) are allowed and named.
   - A validator may run entry points, CLIs, single tests, and scratch scripts against inputs it writes itself.
   - Probe rules: every file the validator writes lives in the batch's probes directory, a `mktemp -d` path outside the repo; the command's working directory is the repo root only when the code needs it; no bytecode or cache writes where a flag or variable prevents them; never install into the project environment; no network unless the plan's Tools block allows it.
   - To try a fix, the validator exports the dirty tree with `GIT_INDEX_FILE=<tmp> git checkout-index -a --prefix=<probes>/tree/` and edits that copy.
     There is no `git worktree`, so nothing is left under `.git`.
   - The verification command at finalize stays the executor's gate.
4. **The tree check.**
   - Before each validator dispatch the orchestrator records a tuple: the working tree's id (temporary-index snapshot), HEAD, the real index's tree, the stash count, and the worktree count.
     It compares the tuple after the dispatch.
   - On a mismatch it classifies before it stops:
     - new untracked paths only: the executor deletes them, and the findings stand;
     - batch files changed: the executor restores those paths from the recorded tree, and the validator is dispatched again once;
     - HEAD, index, or stash changed, or a second violation: stop.
   - A validator that returns no report is dispatched again alone when the tuple is unchanged; the batch is not reset.
5. **Severity by evidence, reach, and consumer.**
   `references/validator-protocol.md` "Severity guidance" is rewritten, with "Linter-sourced findings", "Spec fences", "MCP-unavailable findings", and the schema example brought into line.
   - **Behavior** is run-time output, and any file an agent or a program loads and acts on: code, a skill, an agent prompt, a reference a skill reads, a template, a config.
     **Written** is what only a maintainer reads: comments, internal names, maintainer docs, test style.
     In a repo like this one, most of the text is behavior.
   - `block`: behavior is wrong, the validator can show it, and a user or a producer the spec or the plan names can trigger it.
     Showing it means a command and its output, or static evidence: a `grep` or `diff` proving two loaded files state one rule differently, or that a procedure runs a command its own allowed tools do not cover.
     A broken spec fence is a `block`.
     A cited rule whose violation changes run-time behavior and cannot be staged in scratch (a race, an injection path) is a `block` with the consequence stated.
   - `warn`: something written is wrong while behavior is right, or a declared skill, MCP, or linter rule is broken without a behavior change.
   - `info`: shown but not reachable by anyone the spec or plan names; outside what the step promised; a suspicion the validator could not show; or a preference.
     A suspicion may ask for a test of the named case as a follow-up.
   - The rule is symmetrical: a finding whose evidence shows wrong, reachable behavior is never graded below `block`.
   - The project supplies the specifics, and the plugin ships no catalog of defect types.
6. **Findings schema.**
   Test-first, starting with characterization tests for `validate-findings.py`, which has none today.
   - `evidence` is an object: `command` (run from the repo root, may point into the probes directory), `expect`, and `observed` (capped).
     A probe exits non-zero while the defect is present and zero when it is gone, so rerunning probes yields a list of exit codes, and a probe can join the suite as a regression test.
   - `scope` is `instance` or `class`; a class finding carries `sites`, the complete list, or `sites_command`, the command that prints it.
   - `patch_path` and `patch_sha256` name a proven patch file in the probes directory; the body never travels in the block.
   - Top-level `batch`, `round`, `tree`, and `probes_dir` tie a block to its dispatch.
   - A `block` graded on behavior must carry `evidence`; fence, linter, and orchestrator-synthesized blocks are exempt by `rule`.
   - Canonical output keeps every new key.
   - A block that fails only on a length cap is retried until it passes; the measured failure rate on caps was over half.
7. **Class findings: the reviewer owns the list.**
   - When one rule applies at more than one site, the validator reports one `scope: class` finding with the complete site list or the command that prints it.
   - The executor fixes the listed sites and adds a guard where one fits.
     It does not sweep further; the measured sweeps created defects.
   - Confirm reruns the enumeration and compares it with what the guard covers, so a guard that asserts a constant fails confirm.
   - "No mechanical guard fits" is an allowed answer for prose and layout, with the full list.
   - This repo gets its own guard for its recurring class: a pytest that fails when a retired phrase appears under `bpe/`, `README.md`, or `CLAUDE.md`, fed by a small list the release maintains.
8. **Rounds: review, confirm, confirm, stop.**
   This replaces "Iteration cap".
   - **Review (pass 1)** is the hunt: the whole diff, with probes, everything in one pass.
   - Every fix round is scoped to the findings.
   - After a fix round the orchestrator computes the fix delta.
     A delta is **confined** when the verdict was warn-only, every changed file is one the findings named or a test file, and the delta is under a line bound set at plan time.
     A confined delta finalizes with no validator pass.
     Any other delta gets **confirm**.
   - **Confirm (pass 2)** reruns the probes, checks class enumerations and guards, and reads the fix delta in full.
     It raises findings on the delta and on anything still open.
     A reproduced, reachable bug it meets anywhere is still a `block`.
   - When a pass-1 `block` is still open at confirm, the validator may leave a proven patch file; the executor applies it, owns it, and it is reviewed in pass 3 like any fix.
   - **Second confirm (pass 3)** is scoped to what was open at pass 2 and the second fix delta.
     Clean or confined nits: finalize.
     A reproduced bug still open: stop, with the RESUME block as today.
   - A test the validator asked for that fails before the fix turns the round into a `block` round.
   - Finalize-red recovery is rewritten in rounds in the playbook, `skills/goal/SKILL.md`, and `templates/goal.md.tmpl`.
   - `mode=finalize` carries the last validated findings block, and the executor refuses to commit over an open `block`.
   - No path waits on permission to continue.
   - `info` findings go to the commit body and to a `## Follow-Ups` section of the batch's session summary, defined in `references/session-management.md`.
9. **The executor's self-check, and loop state.**
   - Before every Implement-Report and every Fix-Report the executor runs the verification command and every declared `Linters:` command, greps docs, READMEs, frontmatter descriptions, and help text for wording its change made stale, and removes narration of how the code got there.
     The report carries a `Self-check:` line with each command and its exit code.
     The Tools block text stops calling linters validator-only.
   - The orchestrator keeps a state file outside the working tree at a path derived from the repo and branch: batch, round, the tuple from item 4, validator ids, the probes directory, class enumerations, and the deltas that finalized without a confirm.
     This reverses the 0.7.3 decision against persisted loop state, because the state is no longer one counter and one id, and the measured orchestrator compacted 15 times.
   - A findings block whose `tree` is not the recorded one is dropped as stale.
   - The orchestrator waits for or stops outstanding validators before a CHECKPOINT.
10. **The final sweep, the fixtures, docs, and version.**
    - The final sweep is one `final-validator` that runs code over the branch diff, reads every `## Follow-Ups` section, and reads every delta the state file lists as finalized without a confirm.
      It follows the same rounds.
      Step mode has no sweep, so in step mode every fix delta gets a confirm.
    - Three seeded fixtures under `tests/`, each a small project, a diff, and an answer key: a first review (two instances of one class, one behavior bug, one stale doc line, one unreachable defect that must grade `info`), a fix delta with a planted regression, and a nit fix that changes behavior.
      A `just` recipe runs the repo copy of the validator against each several times and reports the pass rate against the key.
      It costs tokens and is not part of `just check`.
    - The new loop is exercised by a goal run on a scratch project with `claude --plugin-dir ./bpe`, because this release's own goal run executes the installed plugin and so measures the old loop.
    - The plan walks each new flow end to end before any step is written: step, section, and full mode, the cold fallback, finalize-red, an interruption, and a CHECKPOINT (lesson of 2026-11-11).
    - `CLAUDE.md`, both READMEs, and `plugin.json` at 0.7.5.

### Design Decisions

Decisions from the 2026-12-03 session, revised on 2026-12-04.
Mason delegated the open choices on 2026-12-04 with one instruction: pick whatever gets to correct.

- Decision: validators run code.
  Why: #61's failed run, the 0.7.4 sweep that was better for breaking the rule, and an orchestrator that overrode the rule by hand.
- Decision: the release is mostly about the loop rules.
  Why: the measured run had execution in 32 of 34 passes and still averaged 4.0 rounds a step.
- Decision: the validator works in scratch and never changes the tree, HEAD, index, or stash; the orchestrator checks a tuple, classifies a mismatch, and repairs before it stops.
  Why: the batch under review is uncommitted, so a cleanup command can destroy it.
  Revised: a bare tree id misses a commit and an ignored file, and a stray cache file would have stopped sound work.
- Decision: severity is graded by evidence, reach, and who consumes the file.
  Why: a content rubric is unbounded, and three questions apply anywhere.
  Revised: the first draft's line (behavior versus written) graded a broken skill as a nit, because text is behavior here, and it graded unreachable crashes as bugs, the opposite of Mason's mid-run ruling.
  Reach is now part of `block`, and static evidence counts.
- Decision: a fix is re-read unless its delta is confined (reverses Mason's 2026-12-03 choice of no re-check for nits; taken under the 2026-12-04 delegation).
  Why: in this repo's 0.7.4 run, 3 of 7 re-checks after a warn-only pass found more, all in text the fix had changed, and two lessons record the same failure.
  The saving from skipping was 3.4 minutes; the risk was shipping it.
- Decision: no patch round (drops the first draft's proposal; taken under the delegation).
  Why: it committed reviewer-written code that nobody reviewed, proved only against its author's probes.
  A validator may still leave a proven patch for the executor to apply and own, and that fix is reviewed.
- Decision: the reviewer enumerates a class and the executor fixes the listed sites.
  Why: executor sweeps were already happening, did not close the class, and created defects.
- Decision: pass 1 hunts; confirm reads the probes, the guards, and the delta.
  Why: a fresh hunt each pass finds something new each time.
  Accepted cost: defects in original code that pass 1 misses wait for the final sweep, and the report counts them.
- Decision: a reproduced, reachable bug open at pass 3 stops the run (Mason, 2026-12-03, over parking it).
  Why: later steps should not be built on a known defect.
  The stop is the loop's ordinary stop; it adds no notification step, because a stopped session already surfaces to Mason (2026-12-04).
- Decision: every stop has a row in one table, and the stop-hook behavior is tested before it is written down.
  Why: the first draft said "one case only" and added five more; the stop hook has rejected stops 13 and about 45 times in two runs.
- Decision: one validator per pass in 0.7.5; the focused trio is 0.7.6 (reverses Mason's 2026-12-03 choice to scale with the diff; taken under the delegation).
  Why: its one data point came with five other changes, and it needs a merge rule, a wait rule, and entry points the `Probes:` line will supply.
- Decision: loop state is written to a file.
  Why: state held in a context that compacts is lost, and the 0.7.4 orchestrator already wrote itself one.
- Decision: the executor self-checks before every report.
  Why: Mason's direction that stale docs are the executor's job, and the fact that fix rounds, not implement rounds, wrote most of the later defects.
- Decision: two phases in one release, #63 and measurement first.
  Why: the open-bug stop depends on the stop-hook answer, and the report gives a before-picture.
- Decision: success is a distribution and a correctness count, not one target.
  Why: a replay of the measured run under these rules gives about 2.7 passes a step, not 2, and a low round count can hide defects moved to the sweep.
- Decision: #17 and the resync move after 0.7.6.

### Open Questions

- What the `/goal` stop hook accepts as a stop.
  Phase 1 tests it.
- The line bound for a confined delta.
- Which package tools rewrite a lockfile or leave untracked files when a probe runs, which decides how often the tree check repairs.

### Constraints

- `deps: frozen`: the scripts and hooks stay stdlib-only; no dependency changes.
- `paths: bpe/**, tests/**, CLAUDE.md, README.md, justfile, .github/workflows/**`
- The loop never edits this repo's `spec.md`, which stays in the pre-0.7 layout.
- The three agent files have no character budget.
  Decided 2026-12-07, replacing the 10,000-character limit this package started with: that limit moved text into the protocol files without removing it, left compressed restatements in the agent files that drifted from the protocols, and had fixes chosen by byte count.
  An agent file holds the role, the hard invariants, which mode does what, and the report formats it emits; procedure lives in its protocol reference and is not restated in the agent file.
  `tests/test_agent_prompts.py` trips when an agent file passes 15,000 characters, so growth is noticed; the number is a tripwire, and wording is never shortened to fit it.
- A rendered `goal.md` stays under 4,000 characters.
- One dispatch per turn, one commit per batch, SHA verification, and one writer in the tree all hold.
- A validator never edits, stages, commits, pushes, or cleans the working tree.
- Shipped frontmatter stays alias-only.
- Python behavior changes are test-first under `just check`.
- Python: per the python:python skill. Prose: per the user's writing hard rules.

### Tools

**Skills:** plugin-dev:agent-development, plugin-dev:skill-development, python:python

**MCPs:** none

**Verification command:** `just check`

### Verification

The goal loop's gate, checkable by reading files or running commands:

- `just check` passes on every Python version CI runs, including the characterization tests and new-key tests for `validate-findings.py`, the report columns, and the retired-phrase test.
- The retired-phrase test lists "never runs tests", "only subprocesses", "Iteration cap", "convergence extension", and "validator-only", and passes.
- `references/validator-protocol.md` has the stops table, the tuple check with its three mismatch classes, the reworded ban with the allowed temporary-index commands, the probe rules, and the rounds with the confined-delta rule.
- "Severity guidance" defines behavior by consumer, includes reach and static evidence, and states the symmetry rule.
- `references/step-executor-protocol.md` defines the self-check for both reports, the scoped fix, the listed-sites rule, and the refusal to commit over an open `block`.
- `references/session-management.md` defines `## Follow-Ups`.
- Finalize-red reads in rounds in the playbook, the goal skill, and `templates/goal.md.tmpl`.
- The Archive routine's Shipped step is conditional on convergence; `just check` and CI name the same Python versions; the playbook names the stash fallback.
- `wc -c` on the three agent files reports under 15,000 for each, the tripwire in `tests/test_agent_prompts.py`.
- `plugin.json` version is 0.7.5.

Run by hand before the PR, because they cost tokens or need a live loop:

- The three fixtures, several runs each, with the pass rate recorded.
- A goal run on a scratch project with `--plugin-dir ./bpe`, read with the new report and set beside the baseline note.
- The stop-hook test from Phase 1, with what it showed.

### Non-goals for This Package

- No plan-format change: acceptance cases and the `Probes:` line are 0.7.6.
- No parallel validators.
- No validator-applied patch, and no second writer in the tree.
- No parking of an open bug to continue the run.
- No catalog of defect types in the plugin.
- No change to the checkpoint thresholds.
- No change to the review renderer (#17).

### Deferred

- 0.7.6: plan-time acceptance cases and the `Probes:` line; three focused validators on large batches, with a merge rule and a wait-for-all rule; class rules and guards carried into implement dispatches.
- Parking an open bug as an unchecked todo item; revisit if stops are still common after 0.7.5.
- Raising the executor's default tier; the one fast step had a stronger executor and five other changes.
- The review renderer (#17), then this repo's `/bpe:retrofit --resync`.
