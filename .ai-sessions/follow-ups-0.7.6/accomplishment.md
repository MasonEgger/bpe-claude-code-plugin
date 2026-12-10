# Accomplishment: BPE 0.7.6, the 0.7.5 Follow-Ups

**Archived**: 2026-12-09
**Convergence**: converged (28 of 28 items checked)

## Spec Slice

The `**Upcoming:**` item `0.7.5 follow-ups` in spec.md: the stop clause, loop paths that have never run live, gaps in the recovery text, a durable record for a clean sweep's info findings, an audit of the agent files, and the eval gaps (#66), and the stale and contradictory claims found in shipped files while the spec was resynced (#69).
Its ten `Planned (0.7.5 follow-ups):` sentences sat in the Goal Loop, Validation, Run Report, and Validator Eval entries, beside the `Known gap:` sentences that pointed at #66.
28 steps across 11 sections, run as one full-mode `/bpe:goal` loop on the installed 0.7.5 plugin on 2026-12-09, with a final sweep and a sweep rerun.
Merged as PR #72 (`c205b14`, squashed) on 2026-12-09. Open items are in #71.

## What Got Done

- Section 1: the CHECKPOINT and RESUME clause is gone from `goal.md`; a stop is ended by the user; the playbook says one dispatch at a time and what a headless run does; release-history wording removed from shipped files.
- Section 2: `goal-state.py check-block` refuses a block with no `tree`; the fix delta and a report-less validator are kept in batch state; the playbook's recovery gaps are closed, and a second report-less validator on one pass is a Failure stop.
- Section 3: a clean sweep with info findings makes one "Record final sweep follow-ups" commit.
- Section 4: `goal-state.py base` resolves the default branch, and the sweep and pre-flight call it where `main` was hard-coded.
- Section 5: `goal-run-report.py` counts a cold redispatch after a failed length-cap resend as the same pass and shows every stop in a batch's window.
- Section 6: the validator eval requires `--agent`; `tests/eval/build_fixture_patches.py` rebuilds the seeded patches byte for byte with git isolated from the user's setup. This batch stopped on a block at pass 3 and was committed by hand on the owner's "Fix it" (`5e7d8ab`).
- Section 7: the loop harness (`tests/eval/run_loop_eval.py`, a stand-in validator, canned findings, `just loop-eval`).
- Section 8: the profile hook finds the per-project profile from the repo root; todo marks carry by section and title; `/bpe:retrofit --replace` and the plan skill's tool-candidates cache write spec.md through scratch, check, diff, and confirm.
- Section 9: the wording claims from #69 corrected across the READMEs, seven skills, three references, and three script docstrings.
- Section 10: procedure moved out of the three agent files into their protocol references; `step-executor.md` went from 10,360 to 5,868 bytes and `validator.md` from 9,546 to 4,218.
- Section 11: CLAUDE.md, both READMEs, and `plugin.json` at 0.7.6.
- Final sweep: three passes (block, block, warn), committed as `71f51a1`; it found the loop-eval tests leaving about 300 directories in `/tmp` per check, and the stricter `check-block` stalling red-finalize recovery. The goal evaluator rejected the result because the last verdict was warn with its fix unread; a rerun (block, warn, clean) fixed the follow-ups commit rule and its dedupe key (`dc97806`).
- After the loop: the owner ran `just loop-eval` live (all four scenarios reached, $10.76, `.ai-sessions/research/loop-eval-0.7.6.md`); six items of #71 were fixed and the context hook's timing paragraph rewritten from what the eval measured (`cf12735`).
- Commits on the branch, oldest first: `e17bdf4` plan, `7bd4ad2`, `0dc23c1`, `d261e6b`, `23cb44e`, `f70a7de`, `5e7d8ab`, `ec55457`, `5e01c1e`, `a23251d`, `5f7ae1e`, `ff3e102`, `71f51a1` sweep, `dc97806` sweep rerun, `cf12735`.

## Deferred or Dropped

- spec.md trails the code in three places, corrected in this archive's fold-in: a second report-less validator on one pass is a Failure stop, not the Recovery; `check-artifacts.py` rejects two steps with the same title in one section; a todo.md with no section headings keeps its checks for titles unique in the plan.
- Four loop paths have not run live because the harness cannot reach them: a tree-check violation, an interrupted dispatch, a fresh-context resume, and a sweep fix pass in a headless run.
- From the live loop eval, tracked in #71 as items 10 to 13: the harness's "reached" checks do not look at verdicts or the delta check; `goal-run-report.py` cannot read batch names or sweep findings from a headless transcript; the live orchestrator skipped some bookkeeping the playbook asks for; the RESUME text does not say that Claude Code's 9-block stop-hook cap is what ends a stopped headless run.
- #69 item 6 is a correction to #17's text, and item 25 was false; both are noted on #69.

## Notable Decisions

- Mason chose to remove the stop clause, to make a clean sweep's info findings a commit, to remove the eval's fallback path, and to have the loop build the harness while he ran it live.
- The executor made a second report-less validator on one pass a Failure stop instead of the Recovery the spec named, because the Recovery cleared its own marker and looped; the validator accepted it and the spec is corrected here.
- On "Fix it" after batch eval-fixes stopped on a pass-3 block, the orchestrator applied the validator's proven patch and committed the batch by hand.
- The sweep ran on Opus, not the Fable the personal profile pins, following Mason's rule to keep Fable out of spawned agents.
- Mason delegated the three #71 decisions; the recommended option was taken on each (same-iteration validator dispatches are one pass, duplicate titles in one section are rejected, `base` tries origin/main before local main).
- The goal evaluator, not the orchestrator, caught that the first sweep had not returned clean; the sweep was rerun until its last pass was clean.

## Files Touched

- Shipped, changed: `bpe/references/validator-protocol.md`, `step-executor-protocol.md`, `session-management.md`, `issue-format.md`; `bpe/agents/step-executor.md`, `validator.md`, `final-validator.md`; `bpe/scripts/goal-state.py`, `goal-run-report.py`, `render-artifact.py`, `check-artifacts.py`, `review-server.py`; `bpe/hooks/profile-check.py` and `.md`, `context-check.md`; eight skills (`goal`, `plan`, `retrofit`, `review`, `apply-review`, `init`, `new-issue`, `session-summary`); `bpe/templates/goal.md.tmpl`; `bpe/README.md`; `bpe/.claude-plugin/plugin.json`.
- Development: `tests/eval/build_fixture_patches.py`, `run_loop_eval.py`, `canned_findings.py`, and `tests/eval/loop/` (new); `tests/eval/run_validator_eval.py`; five new test files and five changed; `tests/retired-phrases.txt`; `justfile`; `CLAUDE.md`; `README.md`.
- Research notes: `.ai-sessions/research/loop-eval-0.7.6.md` (new), `stop-hook-behavior.md`.

## Lessons Cross-Reference

- Lessons added to `.ai-sessions/lessons.md` during this release (2026-12-08 to 2026-12-09):
- An `**Upcoming:**` item is plannable only through its `Planned (ITEM):` sentences, and its name may not contain parentheses.
- When a test compares a tool's output byte for byte, isolate the tool from the user's setup before pinning single settings.
- A stopped `/goal` run in headless mode ends on Claude Code's cap of 9 consecutive stop-hook blocks, not on anything the orchestrator says.
