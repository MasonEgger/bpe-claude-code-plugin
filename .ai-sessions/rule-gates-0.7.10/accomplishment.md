# Accomplishment: BPE 0.7.10, Rule Gates

**Archived**: 2026-12-14
**Convergence**: converged (16 of 16 items checked)

## Spec Slice

The `**Upcoming:**` item `rule gates` in spec.md: a one-time rule audit, four gates chosen from what went wrong in the 0.7.7 to 0.7.9 runs, and the rest of #65 closed.
The item had 21 `Planned (rule gates):` sentences in the Spec Authoring, Artifact Checks and Rendering, Goal Loop, Validation, Stale Install Warning, Validator Eval, and Rule Inventory entries.
In short: the executor runs the test command only through `goal-state.py run-tests`, which records the command, exit code, and tree id, and `validate-report.py` checks every executor report against the protocol tables and that record; a goal run checks a findings block with `validate-findings.py --batch <name>`, which requires `tree` and `batch`, and a `block` finding needs a `rule`; the authoring skills record each owner answer as a decision id in `.ai-sessions/decisions.md`, spec sentences cite the ids, and `check-artifacts.py` fails a spec that drops or invents one; the `install-check` `SessionStart` hook warns when the marketplace checkout holds a newer plugin version than the installed copy, with no network call; `just loop-eval` gains the `untied-block` scenario and a read of each executor's reports; and the rule audit is a one-time note, not a standing tested artifact.
The Rule Inventory sentences were rewritten on the branch after the owner's rulings D-0016 to D-0018 on 2026-12-13 and 2026-12-14: the tested inventory built in Section 5 was removed by Section 7 and replaced by `.ai-sessions/research/rule-audit-0.7.10.md`.
16 steps across 7 sections, run as one full-mode `/bpe:goal` loop on the installed 0.7.9 plugin on 2026-12-13 and 2026-12-14, with two final sweeps, then the two live evals, the live hook checks, and two commits by hand.
Pull request #81 from `release-0.7.10`, which closes #65; not merged at archive time.

## What Got Done

- Section 1 (batches report-gate-a `67b1ed5` and report-gate-b `90fe8f2`): `goal-state.py run-tests` records each test run in the state file, `validate-report.py` checks an executor report against the protocol tables and the recorded run, and the playbook puts every report behind the script with one `Report return:` send-back per dispatch.
- Section 2 (batch findings-gate, `6bceee2`): `validate-findings.py --batch` requires `tree` and a matching `batch` (exit 4), a `block` finding needs a `rule`, and the playbook and both validators run the flag.
- Section 3 (batch decision-ids, `02b3e92`): `check-artifacts.py --decisions` with the `decision-uncited`, `decision-unknown`, and `decisions-format` rules, the gitignored `decisions-pending.md`, and the authoring skills recording decisions.
- Section 4 (batch install-check, `d9c2752`): the `install-check` `SessionStart` hook and its doc.
- Section 5 (batches inventory-a to inventory-e, `f2763a3`, `2c327bb`, `3c65b76`, `cf05daf`, `81e0bd0`): a tested rule inventory of 2,836 rows over the skills, references, agent files, and templates. Section 7 removed it; the rows stay in history at `81e0bd0`.
- Section 6 (batch release, `a0b0669`): the `untied-block` loop scenario, the harness's read of executor reports through `validate-report.py --shape-only`, both READMEs, CLAUDE.md, and `plugin.json` at 0.7.10.
- Section 7 (planning commit `cf9bf3d`, batch audit-note `a1938a6`): `tests/rules/` and its test removed and `.ai-sessions/research/rule-audit-0.7.10.md` written. The branch went from about 34,000 added lines to about 6,100.
- First final sweep (`9a38392`): 3 block and 4 warn at pass 1, 1 block and 2 warn at pass 2, 1 warn at pass 3. The three blocks were ways to get a bad report past `validate-report.py`, and no batch review had caught them.
- After the loop, by hand (`c06a782`): the live validator eval on opus, 14 of 15 runs good, every fixture at 2 of 3 or better (`.ai-sessions/research/validator-eval-0.7.10.md`); the live loop eval on opus, all eleven scenarios reached on the first run, 32 executor reports passing the shape check (`.ai-sessions/research/loop-eval-0.7.10.md`); and the two live hook checks (`.ai-sessions/research/install-check-0.7.10.md`).
- Second final sweep (`204610e`), a rerun after a `/clear`: 1 warn and 1 owner item at pass 1, clean at pass 2. `parse_tests` refuses a `Tests:` value whose command part holds an arrow followed by a digit.
- By hand (`cd0b810`): two warns from a sweep block the rerun dropped. A file that is not UTF-8 is one problem line (`artifact-unreadable`, or `decisions-format` for the decisions file) instead of a traceback, and an empty `rule` exits 1 at any severity.
- The loop made 29 validator passes across the eleven first batches with no stop.
- `just check` on the final branch: 1879 passed, 1 skipped, on Python 3.11 to 3.14.

## Deferred or Dropped

- Still on `**Deferred:**`: `goal-state.py run-tests` for linter and other Self-check commands, decision ids for edits made by `/bpe:gh-issue` or `/bpe:apply-review`, a backfill of ids for earlier releases, a hook on session summaries, `lessons.md`, handoffs, or `commit-msg.md`, and a gate on the one-dispatch-at-a-time rule.
- Dropped after it was built: the tested rule inventory, its rendered view, and its keep-current test (D-0016, D-0018).
- Not gated: the audit note names two rules that pass the owner's test for a gate (one commit per finalize; saving the validated block before `check-block`) and one that passes in part (the tree snapshot before a fix's first edit).
- Not covered by any run: the `Report return:` send-back, a deferral the executor found itself, a deferral at the sweep's last fix round, and the stale-install line as a user sees it on screen.
- Noted by sweep validators and not graded a defect: under `--shape-only` a `Tests:` line like `x → one (a → 0 b)` exits 0; an exit code written in prose and joined by a comma to a later passing entry gets through `validate-report.py`; a state file nested about 200,000 levels deep ends in a RecursionError with exit 1.
- The hand commit `cd0b810` had no validator pass of its own.

## Notable Decisions

- Owner, D-0016 (2026-12-13): cut the inventory down before the sweep; it was 27,000 of the branch's 33,900 added lines.
- Owner, D-0017 (2026-12-13): a gate goes only where a gap could lead to a wrong implementation.
- Owner, D-0018 (2026-12-14): keep the audit note only; the rows stay in history.
- Orchestrator, during the report-gate-b review: a Finalize-Report that fails `validate-report.py` is a rule violation with no send-back, because the commit is already made; the check covers every report, a Failure block included; a verification command that is the `Test:` command is not run a second time in the Self-Check.
- Orchestrator, during the decision-ids review: in new-spec mode the pending entries move with the spec in one step; the plan fold-in stops when `decisions-pending.md` exists and a tagged decision would be dropped.
- Orchestrator, during inventory-d: two executors invented future timestamps for their summaries, so the batch renamed both files and recorded the failure in `.ai-sessions/research/summary-timestamps-0.7.10.md`.
- The loop ran on the installed 0.7.9 rules, so its own executors reported without `validate-report.py` and its validators' blocks were checked without `--batch`; the new gates were exercised by the live evals.

## Files Touched

- bpe/scripts/goal-state.py
- bpe/scripts/validate-report.py
- bpe/scripts/validate-findings.py
- bpe/scripts/check-artifacts.py
- bpe/hooks/install-check.py
- bpe/hooks/install-check.md
- bpe/hooks/hooks.json
- bpe/hooks/artifact-check.md
- bpe/references/validator-protocol.md
- bpe/references/step-executor-protocol.md
- bpe/references/session-management.md
- bpe/agents/validator.md
- bpe/agents/final-validator.md
- bpe/agents/step-executor.md
- bpe/skills/brainstorm/SKILL.md
- bpe/skills/retrofit/SKILL.md
- bpe/skills/plan/SKILL.md
- bpe/skills/goal/SKILL.md
- bpe/skills/init/SKILL.md
- bpe/skills/gh-issue/SKILL.md
- bpe/skills/apply-review/SKILL.md
- bpe/README.md
- README.md
- CLAUDE.md
- bpe/.claude-plugin/plugin.json
- spec.md
- .gitignore
- .ai-sessions/decisions.md
- .ai-sessions/research/ (rule-audit, validator-eval, loop-eval, install-check, and summary-timestamps notes for 0.7.10)
- tests/eval/run_loop_eval.py, tests/eval/canned_findings.py, tests/eval/loop/note-template.md
- tests/retired-phrases.txt
- tests/ (test_validate_report.py and test_install_check.py added; nine other test files changed)

## Lessons Cross-Reference

- 2026-12-13: have an agent that sees only the files review a fresh spec and plan against the real code before a goal run on a contract change.
- 2026-12-13: an append-only record under a hard "every entry is cited" rule needs a way to settle an entry that never lands.
- 2026-12-13: read the real format of a field before specifying a check on it.
- 2026-12-14: read a leftover findings block before deleting it.
- Memory notes from the run: audits are one-time notes; gates only where critical.
