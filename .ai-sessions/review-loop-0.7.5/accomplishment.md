# Accomplishment: BPE 0.7.5 Review Loop

**Archived**: 2026-12-08
**Convergence**: converged (29 of 29 items checked)

## Spec Slice

The `## 0.7.5 Review Loop (2026-12-03, requested; revised 2026-12-04)` work package in spec.md, all ten items: #63's four defects and the stops table, run measurement, validators that run the code (#61, loop half), the findings schema and severity by reach, class findings and the executor self-check, review-confirm-confirm-stop rounds, follow-ups and an attack-pass final sweep, seeded validator fixtures, and docs plus the version bump.
29 steps across 9 sections, run as full-mode `/bpe:goal` loops on the installed 0.7.4 plugin on 2026-12-04 and 2026-12-05, with a final sweep.
Merged as PR #67 (`d864519`, squashed) on 2026-12-07, closing #61 and #63. Open follow-ups are in #66.

## What Got Done

- - Section 1 (#63): the stop-hook behavior recorded in `.ai-sessions/research/stop-hook-behavior.md`, a `## Stops` table in the playbook, no Shipped line for an unconverged plan, and the same Python versions locally and in CI.
- Section 2: `goal-run-report.py` reports passes, stops, idle time, and compactions per batch, and findings raised after a batch finalized; the baseline is `.ai-sessions/research/baseline-0.7.5-review-loop.md`.
- Section 3 (#61): `bpe/scripts/goal-state.py` (tree tuple, loop state file, stale-block and confined-delta checks), probe rules that let validators run code in a scratch copy, a snapshot and compare around every validator dispatch, and a retired-phrases guard.
- Section 4: `validate-findings.py` characterized by tests, then the `evidence`, `scope`, `sites`, patch, and dispatch keys, length-cap failures on exit 3, and severity graded by reach.
- Section 5: class findings (one finding with every site) and the executor's self-check before each report.
- Section 6: the iteration cap replaced by review, confirm, confirm, stop; finalize-red recovery in rounds with a `Last verdict:` commit guard; loop state kept in the state file.
- Section 7: a `## Follow-Ups` section in session summaries, one-line info fixes applied in the fix round, and the final sweep as an attack pass reading unconfirmed deltas.
- Section 8: three seeded fixtures over a `tally` base project, `tests/eval/score_findings.py` with answer keys, and `just validator-eval`.
- Section 9: CLAUDE.md, both READMEs, and `plugin.json` at 0.7.5.
- Final sweep: three passes (block plus warn counts 4, 1, 2) stopped at the 0.7.4 cap; the remaining warns were fixed by hand (`71f90ea`), a rerun found two more (`624251f`), then clean. It found the cause of the intermittent `test_goal_state.py` failures: the temp-index copy lost its mtime, so git's racy-clean check missed same-size edits.
- After the loop: the context-check hook moved to a fixed 1,000,000-token window and the playbook is read once per context (`301916e`); the eval report names the model and missed items (`71080ff`, `400c5e8`); the first-review fixture was rebuilt so its class is a real class (`0ce9f86`); the eval ran 9 of 9 good on opus (`c427817`); three scratch goal runs on the 0.7.5 loop (`ff282dc`); the goal condition lost its lessons clause (`4e07d9a`); `goal-run-report.py` reads stops, rejections, and continuation agents correctly (`d7b1210`, `52e7586`); the agent prompt character limit became a one-place rule (`329e554`). A last final-validator pass over those commits returned clean.
- Commits on the branch, oldest first: `9db2788` and `1fa7ed9` and `c2e9921` spec, `d4a215a` and `771ec5e` plan, `1f837ca`, `e9c7d68`, `e7d9255`, `1c0aad8`, `7ea0ecc`, `f6588e8`, `a3c298f`, `f3874e1`, `301916e`, `d73c730`, `3902931`, `71f90ea` sweep, `624251f`, `71080ff`, `400c5e8`, `0ce9f86`, `c427817`, `ff282dc`, `4e07d9a`, `d7b1210`, `329e554`, `52e7586`.

## Deferred or Dropped

- - The 0.7.6 items the spec defers: plan-time acceptance cases, the `Probes:` line, the focused trio, and carried class rules (#61, plan half).
- The release's own goal run used the installed 0.7.4 loop, as the plan intended. The 0.7.5 loop has run only on three scratch `tally` projects; most of its paths (pass 3, a confined fix, a failed finalize, a tree-check violation, an interrupted dispatch, a resume, a CHECKPOINT, a sweep fix pass) have never run live.
- The CHECKPOINT and RESUME clause in `goal.md.tmpl` is accepted by the `/goal` evaluator only some of the time.
- Five recovery-text gaps in `validator-protocol.md`, a durable record for a clean sweep's info findings, an audit of the agent files against the one-place rule, the eval's fallback agent path, and the fixture build script are open.
- All of the above are tracked in #66, with three more info findings from the last sweep added as a comment.

## Notable Decisions

- - Mason delegated the spec's open choices on 2026-12-04 ("whatever gets us to correct"): rounds are review, confirm, confirm, stop; a fix is re-read unless its delta is confined; one validator per pass in 0.7.5.
- A false CHECKPOINT at a reported 96 percent (a real 19 percent of a 1M window) stopped the first goal run; Mason chose a fixed 1,000,000-token window over a per-user setting, so a smaller model fails at its own limit.
- On "Fix it", the orchestrator committed the final sweep's work by hand after the 0.7.4 cap stopped the sweep, instead of re-running the loop.
- The first-review fixture was rebuilt as a real class (sibling readers with no shared code) rather than re-keyed as an instance, to keep class coverage in the eval.
- Open items go in an issue, not a PR body (#66).
- The 10,000-character agent prompt limit, a general guideline adopted in 0.7.4, was replaced on 2026-12-07 by the one-place rule and a 15,000-byte tripwire; spec.md was edited by hand for it on Mason's instruction.

## Files Touched

- - Shipped, new: `bpe/scripts/goal-state.py`.
- Shipped, changed: `bpe/references/validator-protocol.md`, `bpe/references/step-executor-protocol.md`, `bpe/references/session-management.md`; `bpe/agents/step-executor.md`, `validator.md`, `final-validator.md`; `bpe/scripts/goal-run-report.py`, `validate-findings.py`; `bpe/hooks/context-check.py` and `.md`; `bpe/skills/goal/SKILL.md`, `plan/SKILL.md`, `session-summary/SKILL.md`; `bpe/templates/goal.md.tmpl`; `bpe/README.md`; `bpe/.claude-plugin/plugin.json`.
- Development: `tests/eval/` (new), `tests/fixtures/seeded/` (new), `tests/conftest.py`, eleven test files (six new), `tests/retired-phrases.txt`, `justfile`, `.github/workflows/ci.yml`, `CLAUDE.md`, `README.md`, `spec.md`.
- Research notes: `.ai-sessions/research/stop-hook-behavior.md`, `baseline-0.7.5-review-loop.md`, `review-0.7.5-spec-adversarial.md`, `validator-eval-0.7.5.md`, `scratch-goal-runs-0.7.5.md`.

## Lessons Cross-Reference

- Lessons added to `.ai-sessions/lessons.md` during this release (2026-12-03 to 2026-12-07) include:
- A copy of the git index must keep its mtime, or git's racy-clean check misses a same-size edit; this was the intermittent goal-state test failure.
- The context-check hook cannot read the window size from the transcript.
- A fix pass that writes new rules can raise the next pass's count.
- A seeded fixture's answer key must agree with its own reference fix, and a class is a class only when no single edit fixes both sites.
- An eval that only prints counts cannot be acted on.
- To force a fix round in a loop test, use a stand-in validator, not a trap in the plan.
- The `/goal` evaluator logs verdicts as `goal_status` attachments, and accepts a stop only some of the time.
- A character cap on an agent prompt does not make it focused.
- Open items go in a GitHub issue, never in a PR body.
