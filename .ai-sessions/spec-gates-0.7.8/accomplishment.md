# Accomplishment: BPE 0.7.8, Spec Gates

**Archived**: 2026-12-12
**Convergence**: converged (13 of 13 items checked)

## Spec Slice

['The `**Upcoming:**` item `spec gates` in spec.md: hard cross-reference and section checks for spec.md, a legacy line for older specs, and hooks that run the checker on every artifact write and at the end of a turn (#65, first package).', "The item began with twenty-one `Planned (spec gates):` sentences and ended with twenty-four, in the Spec Authoring, Planning, Artifact Checks and Rendering, Artifact Gate Hooks, and Goal Loop entries; the three added on 2026-12-12 cover the `upcoming-item-name` and `roadmap-upcoming-missing` rules, the fence reading, and the goal condition's sweep clause.", "13 steps across 3 sections, run as one full-mode `/bpe:goal` loop on the installed 0.7.7 plugin on 2026-12-11, with three final sweeps, then one commit made by hand at the owner's direction.", 'Merged as PR #78 (`47b1775`, squashed) on 2026-12-12.']

## What Got Done

- Section 1: `check-artifacts.py` is strict by default on a 0.7-layout spec, with `<!-- bpe-spec: legacy -->` as the one opt-out; `spec-section-missing` requires the nine canonical sections; `goals-status-table`, `goals-status-columns`, and `goals-marker` are hard; five new hard rules compare exact strings (`planned-unknown-item`, `upcoming-unplanned`, `status-row-no-entry`, `entry-no-status-row`, `status-open-work`); a marker inside an inline code span is not a marker; a fixture with the shape of the spec that passed on 2026-11-30 exits 1.
- Section 2: `bpe/hooks/artifact-check.py`, registered on `PostToolUse` (`Write|Edit`) and on `Stop`: it reports hard failures after a write to a root artifact, holds the end of a turn once for a root artifact that differs from HEAD, and is silent outside a BPE repo and whenever it cannot run its check; the checker gained `--hard-only`.
- Section 3: the reference, the brainstorm, retrofit, gh-issue, plan, and init skills, both READMEs, CLAUDE.md, and `plugin.json` at 0.7.8.
- Final sweep 1: 4 block, 1 warn, 4 info (two reserved headings matched by prefix, double-backtick code spans, same-titled entries collapsing, the gh-issue plan route); clean on its confirm.
- Final sweep 2, a rerun from pass 1 because the `/goal` evaluator would not count a sweep that ended clean on a confirm: 1 warn (the hook's PEP 723 header named Python 3.9); clean on pass 3.
- Final sweep 3: 2 block (the reference's own Goals example failed the checker; an Upcoming item named with backticks could never be marked), fixed with the `upcoming-item-name` rule; clean on pass 3. The owner chose to stop there and cleared the goal.
- After the loop, by hand: a live check of the hook in two Sonnet sessions in scratch repos, and the new checker run read-only over 42 other local specs (33 pre-0.7 and unchanged, 9 failing), recorded in `.ai-sessions/research/artifact-hook-0.7.8.md`.
- After the loop, by hand, at the owner's request: the sweeps' deferred findings fixed on the branch (fences read by character and length in the checker and in `render-artifact.py`; `roadmap-upcoming-missing`; `* ` and `+ ` bullets read as Upcoming items; the goal condition's sweep clause reworded to the sweep's last pass). Issues #77 and #79 were closed by it.
- Commits on the branch before the squash, oldest first: `605783b` spec and plan, `c5571c7`, `a2e7aee`, `f129dde`, `7670c1a`, `42167c3` sweep 1, `94722b8` live-check note, `74477fd` sweep 2, `03cb278` sweep 3, `28b4ee7` by hand.

## Deferred or Dropped

- The rest of #65 stays on `**Deferred:**`: the rule inventory, loop gates, decision ids, and the stale-install warning.
- Not covered by any run: a spec put in place through Bash in a live session, and the hook inside a `/bpe:goal` run.

## Notable Decisions

- Owner, in the brainstorm: strict by default with a visible legacy line; all nine sections required; `**Upcoming:**` holds only items with Planned sentences; every exact-match rule is hard; one hook script on two events that never denies a write; the BPE-repo signal is a 0.7-layout spec.md at the repo root; no `bpe.toml`.
- Orchestrator, during the contracts review, listed in PR #78 for the owner: a pre-0.7 spec is treated as before the release; the Feature Status table decides planning and the fold-in, and the legacy line only softens the checker; `/bpe:init` stops on a spec that already fails; the legacy repair also restores section order.
- Owner, during sweep 3: ban backticks in Upcoming item names instead of making the marker reader accept them.
- Owner, after sweep 3: stop after the fix and confirm instead of sweeping until a first pass is clean, then fix the deferred findings on the branch instead of filing more issues.
- The plan's assumption about how a command hook hands text to the model (exit 2 with stderr, `systemMessage` on stdout) held in the live check.

## Files Touched

- bpe/scripts/check-artifacts.py
- bpe/scripts/render-artifact.py
- bpe/hooks/artifact-check.py
- bpe/hooks/artifact-check.md
- bpe/hooks/hooks.json
- bpe/references/session-management.md
- bpe/skills/brainstorm/SKILL.md
- bpe/skills/retrofit/SKILL.md
- bpe/skills/gh-issue/SKILL.md
- bpe/skills/plan/SKILL.md
- bpe/skills/init/SKILL.md
- bpe/skills/goal/SKILL.md
- bpe/README.md
- README.md
- CLAUDE.md
- bpe/.claude-plugin/plugin.json
- spec.md
- tests/test_check_artifacts.py
- tests/test_artifact_check.py
- tests/test_spec_writes.py
- tests/test_render_artifact.py
- tests/test_loop_eval.py
- tests/eval/run_loop_eval.py
- tests/retired-phrases.txt
- tests/fixtures/specs/
- .ai-sessions/research/artifact-hook-0.7.8.md

## Lessons Cross-Reference

- none captured: every Finalize-Report of the run said `Lessons: none`.
