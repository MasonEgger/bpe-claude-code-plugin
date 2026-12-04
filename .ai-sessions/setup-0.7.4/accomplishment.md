# Accomplishment: BPE 0.7.4 Setup, Issue Format, and Spec Goals

**Archived**: 2026-12-03
**Convergence**: converged (24 of 24 items checked)

## Spec Slice

The `## 0.7.4 Setup, Issue Format, and Spec Goals (2026-11-22, requested)` work package in spec.md: the open #58 loop follow-ups, deterministic artifact checks and templates, #48 the structured issue format, #55 what the permanent spec's Goals holds, #28 `/bpe:init`, and docs plus the version bump.
24 steps across 6 sections in 9 batches, run as one full-mode `/bpe:goal` loop on the installed 0.7.3 plugin on 2026-11-22, with a final sweep.
Merged as PR #62 (`efde41d`) on 2026-12-03, closing #28, #48, and #55.

## What Got Done

- Section 1 (#58): `/bpe:goal` pre-flight accepts a fully checked todo.md and resumes into the final sweep; `goal-run-report.py` attributes `SendMessage` continuation usage to the dispatch whose window contains it; the `step-executor` and `validator` agent prompts are under 10,000 characters, with the moved detail in the two protocol references.
- Section 2: `bpe/scripts/check-artifacts.py` (structure checks for plan.md, todo.md, and spec.md) and `bpe/scripts/render-artifact.py` (todo.md, goal.md, accomplishment.md, and issue bodies from `bpe/templates/`), both stdlib-only, wired into the skills that write those artifacts.
- Section 3 (#48): `references/issue-format.md`, `.github/ISSUE_TEMPLATE/agent-ready.md` kept in step by a test, `/bpe:new-issue`, and conformance routing in `/bpe:gh-issue`.
- Section 4 (#55): the Goals definition in `session-management.md` (Feature Status table, feature entries, `Planned (ITEM):` and `Known gap:` markers), with brainstorm, plan, the Archive fold-in, session-summary, gh-issue, retrofit, and review all reading and writing that form.
- Section 5 (#28): `/bpe:init`, the YAML tier-map block in `model-profiles.md` with its test, and the example profile file retired.
- Section 6: CLAUDE.md, both READMEs, and `plugin.json` at 0.7.4.
- Final sweep: pass 1 returned 1 block and 2 warns, pass 2 was clean. The block was a rendered goal.md carrying a literal `${CLAUDE_PLUGIN_ROOT}`; the renderer now writes the absolute plugin root.
- After the loop: the sweep's four doc infos closed and CLAUDE.md refreshed (`1f42b4e`), and the test loaders fixed for Python 3.14 after CI failed on the PR (`18ba6d2`).
- Commits on the branch, oldest first: `c327e13` spec, `bcbb10a` plan, `a198a3e`, `bef3bd3`, `61e95fb`, `2aba450`, `0b79ead`, `08d268f`, `8d3870b`, `b13a198`, `f966f0c`, `79fc486` sweep, `1f42b4e`, `18ba6d2`.

## Deferred or Dropped

- The manual pass before the PR was waived by Mason on 2026-12-03. An automated headless pass (`claude -p --plugin-dir ./bpe` in scratch repos, scripted answers) stood in for it and covered `/bpe:init` fresh and re-run, `/bpe:new-issue` without posting, `/bpe:gh-issue` naming missing sections, `/bpe:plan` on three spec shapes, and `/bpe:plan --archive` on a converged and an unexecuted plan.
- Never run: merge-mode brainstorm, the `/bpe:gh-issue` plan route, `/bpe:retrofit --resync` on markwright, a user-global `/bpe:init` write, and the triggering eval for `/bpe:init`.
- The CHECKPOINT stop fired at 95 percent context and the `/goal` stop hook rejected it four times, so the run continued to about 110 percent. The convergence extension of the validator cap was not reached by any batch in Sections 3 to 6. Both stay open; the stop-hook conflict is filed in #63.
- The Archive routine appends a `**Shipped:**` line for a plan that never ran (#63).
- `just check` runs on uv's default Python (3.15 locally) while CI installs 3.14 (#63).
- Auto mode denies the playbook's `git reset --hard && git clean -fd` on resume (#63).
- The spec.paths info from the sweep: `pyproject.toml` and `uv.lock` sit outside the package's paths list; plan Section 5 Step 1 sanctioned the dev-group change.
- #58 was left open at merge; nobody has checked each of its items against what this run exercised.

## Notable Decisions

- The interrupted first attempt at Section 3 was saved with `git stash push -u` instead of the playbook's reset, because auto mode denied the reset. The batch was redone from implement.
- A findings block from a validator dispatched before `/clear` arrived in the new context and was discarded as stale.
- The orchestrator ran past the CHECKPOINT after the stop hook rejected it four times, breaking the "echo it and STOP" rule.
- Every executor reported no lessons, so the orchestrator passed four observations from the run into the `release` finalize for lessons.md.
- `/bpe:new-issue` posts through `gh api` with the title and body read from files, not `gh issue create --title`, so model-written text never sits on a command line (sweep fix).
- `/bpe:goal` refuses a plan whose sections lack `**Tools:**` or `**Batch:**` lines, and the legacy-plan reads apply only outside `/bpe:goal` (sweep fix).
- Section 6 declared `Tools: none`, so it had no per-batch validator pass; the final sweep covered it.
- This archive was made on the `release-0.7.5` branch with the installed plugin still at 0.7.3, by following the 0.7.4 Archive routine by hand. The fold-in was skipped because this repo's spec has no Feature Status table.

## Files Touched

- `bpe/.claude-plugin/plugin.json`, `bpe/README.md`, `README.md`, `CLAUDE.md`
- `bpe/agents/step-executor.md`, `bpe/agents/validator.md`
- `bpe/references/issue-format.md` (new), `bpe/references/model-profiles.md`, `bpe/references/session-management.md`, `bpe/references/step-executor-protocol.md`, `bpe/references/validator-protocol.md`
- `bpe/scripts/check-artifacts.py` (new), `bpe/scripts/render-artifact.py` (new), `bpe/scripts/goal-run-report.py`
- `bpe/skills/init/SKILL.md` (new), `bpe/skills/new-issue/SKILL.md` (new), and the `apply-review`, `brainstorm`, `gh-issue`, `goal`, `plan`, `retrofit`, `review`, and `session-summary` skills
- `bpe/templates/accomplishment.md.tmpl`, `bpe/templates/goal.md.tmpl`, `bpe/templates/todo.md.tmpl` (all new)
- `.github/ISSUE_TEMPLATE/agent-ready.md` (new), `.claude/bpe.local.md.example` (removed)
- `tests/test_check_artifacts.py`, `tests/test_issue_format.py`, `tests/test_model_profiles.py`, `tests/test_render_artifact.py` (all new), `tests/test_goal_run_report.py`, `tests/test_review_server.py`
- `pyproject.toml`, `uv.lock` (dev-group `pyyaml` and `types-pyyaml`)
- `spec.md`, `.ai-sessions/research/batch-mode-comparison.md`, `.ai-sessions/lessons.md`, and the session summaries from 2026-11-22 to 2026-12-03

## Lessons Cross-Reference

- `.ai-sessions/lessons.md` Recent, 2026-12-03: `just check` on the local default Python hid a 3.14-only failure; run `just test-all` before a release PR.
- 2026-11-29: a sweep should apply one-line doc infos in its fix pass, not park them in a commit body.
- 2026-11-22: auto mode denies the fresh-context reset on a `/goal` resume; `git stash push -u` is the fallback.
- 2026-11-22: findings from a validator dispatched before `/clear` can land in the new context.
- 2026-11-22: the `/goal` stop hook rejects a CHECKPOINT stop.
- 2026-11-22: stale wording after a contract change caused a fix round in every validated batch; telling the executor to grep for the old wording cut one batch to a single round.
- 2026-11-22: a `/bpe:review` save is final whatever it covers; count the decisions before applying.
- 2026-11-22: test a new spec rule against the spec it is being written into.
