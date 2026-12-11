# Accomplishment: BPE 0.7.7, the Cleanup Release

**Archived**: 2026-12-11
**Convergence**: converged (20 of 20 items checked)

## Spec Slice

The `**Upcoming:**` item `0.7.7 cleanup` in spec.md: drop the `opus` pin from the five spec-shaping and review skills and remove model profiles (#64), close the items the 0.7.6 goal run left (#71, items 10 to 16), and make the evals refuse a Fable model.
The item began with ten `Planned (0.7.7 cleanup):` sentences and ended with eighteen, in the Spec Authoring, Planning, Goal Loop, Run Report, Setup and Model Profiles, and Validator Eval entries; the eight added during the release came from the owner's decisions and from what reviews and live evals turned up.
20 steps across 8 sections, run as one full-mode `/bpe:goal` loop on the installed 0.7.6 plugin on 2026-12-10, with a final sweep and a full rerun of it, then 16 commits made by hand at the owner's direction, each change reviewed by `bpe:final-validator`.
Merged as PR #75 (`88c2eef`, squashed) on 2026-12-11.

## What Got Done

- Section 1: `apply-review`, `brainstorm`, `plan`, `retrofit`, and `review` carry no `model:` line; model profiles are gone (the `profile-check` hook and its tests, the `bpe.local.md` schema, the profile half of `/bpe:init`); `references/model-tiers.md` replaces `model-profiles.md` and holds the tier map as advice.
- Section 2: `goal-run-report.py` reads subagent reports from a headless transcript (Agent tool results and task notifications).
- Section 3: `goal-state.py show` reports the branch and exits 3 on main or master; `check-block` records a fresh block's probes directory; the playbook drops `append validator_ids` and the per-turn branch command, and its RESUME text names Claude Code's cap of 9 stop-hook blocks.
- Section 4: the loop harness's canned findings ask for work the plan step leaves undone, and a scenario counts as reached only when the verdicts, delta checks, fix deltas, and red test output match its path.
- Section 5: four scenarios (`sweep-fix`, `reportless`, `tree-violation`, `resume`), a `shlex`-based reader of orchestrator commands, and a note template that lists what the harness still cannot reach. This batch took all three passes on one cause, reading shell text with patterns.
- Section 6: `tests/eval/lint_tally.py`, the `linter-use` fixture, and a `linters` key in the answer key; a finding in the batch made the validator read its linters from the dispatch's `Linters:` field, with plan.md as the fallback.
- Section 7: the loop diagram in `bpe/README.md` rendered with the Mermaid CLI and needed no change.
- Section 8: CLAUDE.md, both READMEs, the fixtures README, and `plugin.json` at 0.7.7.
- Final sweep: pass 1 warn, a fix round, pass 2 clean, committed as "Apply final sweep fixes". The `/goal` evaluator did not accept a clean pass that was a confirm scoped to the fix delta, so the sweep was rerun from pass 1 over the whole branch; it returned clean with two info findings, recorded as "Record final sweep follow-ups".
- Before the loop, by hand: both eval harnesses refuse a `--model` that names Fable (`refuse_fable`), with exit 2.
- After the loop, by hand: the four sweep follow-ups fixed (calls inside `$(...)`, `else` and `timeout` and `uv run`, `/bpe:init` writing spec.md through scratch and diff, the tier map's unreachable advice); `final-validator` carries no `model:` line and inherits the goal session's model; `pyyaml` removed from the dev dependencies; the executor's wait rule names the Bash timeout and says what to do with a backgrounded command, and the orchestrator stops an agent that repeats a report.
- After the loop, from the live evals: the validator eval went 12 of 12 on opus; the loop eval reached 3 of 8 on its first run because the scratch plan forbade what the canned findings asked for, and all nine scenarios took their paths by the fourth run ($40.96 in all).
- After the loop, from what those runs showed: no delta check after a `block` verdict; a `Reproduced:` line in the Fix-Report for a finding whose asked-for test failed before the fix; a fix round that leaves a finding open is never confined (`goal-state.py delta` answers "not confined" for an empty delta, a deferred finding gets a confirm that receives the executor's `Deferred:` line, a deferred `block` is never regraded, and the deferral is kept in the state file); and a ninth loop-eval scenario, `deferred`.
- A dry test of the 0.7.7 plugin in a scratch workspace on 2026-12-11: `/bpe:goal` wrote goal.md headless and a two-batch loop with the real validator converged in about 5 minutes.
- Commits on the branch before the squash, oldest first: `0cd8673` plan, `cdbff5c`, `6e71ddf`, `ea97f39`, `e4a0297`, `52ac188`, `dcb6138`, `def3beb`, `a49d3ba`, `ac11d6d`, `da13714`, `05bb4de` sweep, `fb803fb` sweep rerun, then `91e31b9`, `b2b0dcf`, `a923d2d`, `112e6e2`, `ca90eb6`, `608ba02`, `990009a`, `c2a526f`, `17e2505`, `46ee9f7`, `1bc8bba`, `fec378e`, `39d19e0`, `59c710f`, `4eac986`, `4797f1d`.

## Deferred or Dropped

- No run has exercised these, and the pull request lists them as not verified: the `Reproduced:` line, a deferred `block`, a deferral whose reason does not hold, a real validator's ruling on a deferral (the eval's stand-in is canned), the repeat-report rule, and the wait rule under a gate longer than two minutes.
- The playbook has no rule for a finding that contradicts the plan beyond the executor's deferral; in the first live loop eval one orchestrator stopped on its own judgment before the fix round.
- The loop harness still cannot reach the `batch-files` and `repo-state` compare statuses, an interrupted executor dispatch and its reset, a mid-batch fresh-context resume, a CHECKPOINT, or step and section modes.
- `resume` reads as reached on a re-read of its third live run's transcripts with the corrected harness, not on a fourth live run.
- #74, prune tests that no longer earn their place in `just check`: the gate grew from 539 tests to 1,142 in this release, and the harness's command reader carries about 120 tested shapes.
- The run report classes a sweep dispatch whose description begins "Final" as kind `other`, and `CLAUDE_PLUGIN_ROOT` is empty in the orchestrator's shell, so it finds the scripts from goal.md's path; both were seen in the dry test and neither is filed.

## Notable Decisions

- Mason chose to remove model profiles instead of rewording the hook's note, once a grep showed nothing had ever applied one, and to keep the tier map as advice.
- Mason ruled that an eval never runs on Fable, and had the guard built by hand before the goal run.
- Mason proposed dropping the `model:` line from `final-validator` so the sweep follows the goal session's model, in place of pinning Fable in frontmatter.
- On the bookkeeping the live orchestrator skipped, Mason chose a mix: drop what nothing reads, and have a script record the rest. The same rule later dropped the delta check after a block verdict.
- Mason chose harness scenarios for all four unrun loop paths, a new fixture for the linter, and both live evals after the loop.
- Mason chose a `Reproduced:` field in the Fix-Report over dropping the reproduced-bug rule, and the reviewer's proven patch over reverting the command reader.
- Mason's question about the 3 of 8 is what surfaced the deferred-finding defect; the loop eval note had recorded the symptom and it had been read as a harness matter.
- The four sweep follow-ups were fixed inside the release at Mason's direction, not filed, and `pyyaml` was removed by hand because pyproject.toml is outside the spec's `paths:` Invariant.

## Files Touched

- Shipped, changed: `bpe/references/validator-protocol.md`, `step-executor-protocol.md`; `bpe/agents/step-executor.md`, `validator.md`, `final-validator.md`; `bpe/scripts/goal-state.py`, `goal-run-report.py`; `bpe/hooks/hooks.json`, `context-check.md`; `bpe/templates/goal.md.tmpl`; six skills (`apply-review`, `brainstorm`, `plan`, `retrofit`, `review`, `init`); `bpe/README.md`; `bpe/.claude-plugin/plugin.json`.
- Shipped, added or removed: `bpe/references/model-tiers.md` replaces `model-profiles.md`; `bpe/hooks/profile-check.py` and `profile-check.md` removed.
- Development: `tests/eval/run_loop_eval.py`, `canned_findings.py`, `run_validator_eval.py`, `fixture_repo.py`, `lint_tally.py` (new), `tests/eval/loop/note-template.md`; `tests/fixtures/seeded/linter-use/` (new) and the fixtures README; `tests/test_skill_models.py` and `tests/test_lint_tally.py` (new), `tests/test_profile_check.py` and `tests/test_model_profiles.py` (removed), six test files changed; `tests/retired-phrases.txt`; `justfile`; `pyproject.toml` and `uv.lock`; `CLAUDE.md`; `README.md`; `spec.md`.
- Research notes: `.ai-sessions/research/loop-eval-0.7.7.md` and `validator-eval-0.7.7.md` (new).

## Lessons Cross-Reference

- Lessons added to `.ai-sessions/lessons.md` during this release (2026-12-10 to 2026-12-11):
- Before rewording or testing a broken mechanism, grep for what reads it.
- A test of a harness that spends money must not be able to reach the real thing when it fails.
- Reading free-form shell with patterns fails one shape at a time; use a real tokenizer, one place that decides what counts as a call, stated limits, and a fail-safe.
- An agent with no `model:` line inherits the session that dispatches it; remove the pin before adding a mechanism.
- A rule for an agent must be possible under the tool limits the agent works with.
- A commit made by hand after a reviewed loop gets a review of its own before anything is measured with it.
- An eval scenario must not set its subject against itself, and a harness should read a call's output before its command text.
- When an eval shows the system doing something wrong, that is a finding about the system even when a bad scenario caused it.
