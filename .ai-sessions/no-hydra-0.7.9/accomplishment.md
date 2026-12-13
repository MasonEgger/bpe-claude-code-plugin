# Accomplishment: BPE 0.7.9, No Hydra

**Archived**: 2026-12-12
**Convergence**: converged (11 of 11 items checked)

## Spec Slice

The `**Upcoming:**` item `no hydra` in spec.md: a run fixes every defect it introduced and every small one it finds, and records for the owner only what needs the owner.
The item had fourteen `Planned (no hydra):` sentences in the Validation, Goal Loop, Interactive Execution, Session Records, Issues, and Validator Eval entries.
In short: `info` is owner-only and carries a required `owner_reason` (`pre-existing-large`, `decision`, or `environment`); a defect the run introduced, or whose fix is small, is at least a `warn`; a preference is not a finding; executor reports carry a `Known-defects:` line and `/bpe:execute-plan` holds the same rule; a run closes with a `Needs you` list and files nothing; `## Follow-Ups` holds only owner items; `issue-format.md` says when not to file an issue; and the evals gain the `fix-now` fixture and the `owner-item` scenario.
Two of the sentences were reworded on the branch after owner decisions on 2026-12-12: owner reasons come first at the sweep as everywhere, and the `fix-now` key caps the large defect at `info` instead of requiring it.
11 steps across 4 sections, run as one full-mode `/bpe:goal` loop on the installed 0.7.8 plugin on 2026-12-12, with one final sweep, then the two live evals and one commit by hand.
Merged as PR #80 (`46f0962`, squashed) on 2026-12-12.

## What Got Done

- Section 1 (batch owner-info, `2c3022d`): `validate-findings.py` requires `owner_reason` on an `info` finding and refuses it on a `warn` or `block`; "## Severity guidance" in `validator-protocol.md` states the owner-only rule, the two fix-now tests, and that a preference is not reported; both validator agent files carry the invariant; the one-line `info` correction is retired.
- Section 2 (batch known-defects, `613f2b5`): both executor reports carry `Known-defects:`, the playbook sends a report back once when the line is absent or names a defect, "## Stops" has the row, and `/bpe:execute-plan` does not check an item off over a known defect.
- Section 3 (batch closing-list, `e20e720`): the closing `Needs you` list (or `Needs you: nothing.`), the Follow-Ups bullet shape with `<owner_reason>`, the session-summary rule for a hand run, and "When Not to File an Issue" in `issue-format.md` with both issue skills pointing at it.
- Section 4 (batches evals-a `383e396` and evals-b `c35d192`): the scorer reads `owner_reason`, `min_severity`, a `none` cap, and a whole-file forbidden entry; the `fix-now` fixture; the `owner-item` loop scenario; both READMEs, CLAUDE.md, the justfile comments, and `plugin.json` at 0.7.9.
- Final sweep (`444bc67`): 2 block, 5 warn, and 1 owner item at pass 1; 2 warn at pass 2; clean at pass 3. It ruled on a deferral the executor found itself, carried the sweep's last deferrals into the list, and tightened the issue check and the scorer's key checks.
- The loop made 17 validator passes and 3 sweep passes with no stop, and the goal ended on its own.
- After the loop, by hand (`59f2e7d`): the live validator eval on opus, 14 of 15 runs good, every fixture at 2 of 3 or better, `fix-now` 3 of 3 (`.ai-sessions/research/validator-eval-0.7.9.md`, $11.68); the live loop eval on opus, all ten scenarios reached on the first run (`.ai-sessions/research/loop-eval-0.7.9.md`, $29.89); and the two owner decisions applied.
- `just check` on the final branch: 1549 passed, 1 skipped, on Python 3.11 to 3.14.

## Deferred or Dropped

- Still on `**Deferred:**`: asking the owner about each owner item at the end of an interactive run, a hook that checks the `Known-defects:` line (#65, third package), and a line-count definition of a large pre-existing defect.
- Not covered by any run: the Known-defects send-back (all 21 executor reports in the live loop eval read `Known-defects: none`), a deferral the executor found itself, a deferral at the sweep's last fix round, and `bpe:final-validator` under the validator eval.
- Dropped from the plan: the `fix-now` key's third expected entry (an `info` with `pre-existing-large`), replaced by a forbidden entry capped at `info`; and the Mermaid edge label change, because an info-only verdict still goes to finalize.

## Notable Decisions

- Owner, in the brainstorm: `info` redefined as owner-only with no new verdict or route; two tests make a defect at least a `warn`; three owner reasons; a preference is not a finding; the executor fixes what it knows of or fails the step; one `Needs you` list and nothing filed.
- Owner, after the run: owner reasons come first at the sweep as everywhere, so a recorded owner item that still holds stays `info`; and the `fix-now` key keeps its cap on the large defect.
- Orchestrator, during the known-defects review, listed in PR #80: `Known-defects:` names only what the executor has neither fixed nor deferred, so a Ready report always reads `none`; one send-back per dispatch of either kind; a returned report repeats the first report's `Sites:`, `Deferred:`, and `Reproduced:`.
- Orchestrator, during the closing-list review: the list is built from the final sweep's findings in full and section modes and from the step's own in step mode; a deferral no pass ruled on is recorded as `decision`; a summary with no finding has no `## Follow-Ups` section.
- Orchestrator, during the evals reviews: the scorer gained `min_severity`, `max_severity: none`, and whole-file forbidden entries; first-review's cap became `none`; the issue check reads a stated set of command forms and the note template lists the rest.
- Small `info` findings were fixed in the round that found them, following the owner's rule, although the loop ran on the 0.7.8 rules.

## Files Touched

- bpe/scripts/validate-findings.py
- bpe/references/validator-protocol.md
- bpe/references/step-executor-protocol.md
- bpe/references/session-management.md
- bpe/references/issue-format.md
- bpe/agents/validator.md
- bpe/agents/final-validator.md
- bpe/agents/step-executor.md
- bpe/skills/execute-plan/SKILL.md
- bpe/skills/session-summary/SKILL.md
- bpe/skills/goal/SKILL.md
- bpe/skills/new-issue/SKILL.md
- bpe/skills/gh-issue/SKILL.md
- bpe/README.md
- README.md
- CLAUDE.md
- bpe/.claude-plugin/plugin.json
- spec.md
- tests/eval/score_findings.py
- tests/eval/canned_findings.py
- tests/eval/run_loop_eval.py
- tests/eval/run_validator_eval.py
- tests/eval/fixture_repo.py
- tests/eval/loop/note-template.md
- tests/fixtures/seeded/fix-now/
- tests/fixtures/seeded/first-review/key.json
- tests/fixtures/seeded/README.md
- tests/retired-phrases.txt
- tests/test_validate_findings.py
- tests/test_agent_prompts.py
- tests/test_issue_format.py
- tests/test_loop_eval.py
- tests/test_run_validator_eval.py
- tests/test_score_findings.py
- tests/test_seeded_fixtures.py
- .ai-sessions/research/validator-eval-0.7.9.md
- .ai-sessions/research/loop-eval-0.7.9.md

## Lessons Cross-Reference

- none captured: the run added nothing to `.ai-sessions/lessons.md`.
