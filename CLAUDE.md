# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Repo Is

A single-plugin Claude Code marketplace.
`.claude-plugin/marketplace.json` at the root registers one plugin, `bpe`, whose source is the `bpe/` directory, so the install target is `bpe@bpe`.
Everything under `bpe/` ships to users; everything outside it (tests, `pyproject.toml`, `justfile`, `spec.md`, `.ai-sessions/`, `.github/ISSUE_TEMPLATE/`) is development material and does not ship.

Most of the plugin is Markdown that instructs an agent: skills, agent prompts, and reference files.
The only executable code is seven Python scripts in `bpe/scripts/` and three hooks in `bpe/hooks/`.

## Commands

```bash
just check                      # the gate: ruff check, ruff format --check, mypy --strict, pytest on 3.11 to 3.14
just fmt                        # ruff format, then ruff check --fix
just test                       # pytest only
just test-all                   # the same matrix without lint
just validator-eval [runs] [model]  # costs tokens: runs the repo copy of bpe:validator on the six seeded fixtures, 3 runs each on opus by default; not part of check
just claim-eval [runs] [model]  # costs tokens: runs the repo copy of bpe:claim-checker on the plan-claims fixture, 3 runs each on opus by default; not part of check
just loop-eval [--scenario NAME] [--dry-run]  # costs tokens: headless goal loops on a scratch copy of bpe/ with a stand-in validator, thirteen scenarios; not part of check
uv run pytest tests/test_review_server.py::TestBindServer::test_port_in_use_counts_down_to_the_next_port
claude plugin validate ./bpe    # manifest and component check; a missing-icon warning is expected
```

CI (`.github/workflows/ci.yml`) runs `just check` on pushes to `main` and on pull requests.
Bare `pytest` is not on PATH; run it through `uv run` or `just`.

The scripts have hyphenated filenames (`review-server.py`), so tests load them by path with `importlib` instead of importing them by name.
Skills reference those paths, so do not rename a script to make it importable.

## Running the Repo Copy of the Plugin

An installed `bpe@bpe` and the repo copy under `bpe/` are different files.
A session normally loads the installed copy from the plugin cache, so an edit under `bpe/` does not change the running session's behavior until the plugin is released and updated.

To run the repo copy: `claude --plugin-dir ./bpe`, then `claude plugin disable bpe@bpe --scope local` and `/reload-plugins`.
Use that setup only for sessions that exercise the plugin.
Edit files under `bpe/` from a session that loads the installed copy (`claude plugin enable bpe@bpe --scope local`, plain `claude`); auto mode has refused edits to `bpe/` while that directory was the live `--plugin-dir` plugin.

## Architecture

### Layout Under `bpe/`

- `skills/<name>/SKILL.md`: one per slash command (`/bpe:brainstorm`, `/bpe:plan`, `/bpe:execute-plan`, `/bpe:goal`, `/bpe:init`, `/bpe:new-issue`, and the rest).
- `agents/`: the subagents `/bpe:goal` dispatches (`step-executor`, `validator`, `final-validator`), `claim-checker` (the plan, brainstorm, and archive checks), `code-reader` (the plan's reader), and `cheap-research`.
- `references/`: the contracts that skills and agents read at run time through `${CLAUDE_PLUGIN_ROOT}/references/...`.
- `hooks/`: `hooks.json` wires three Python hooks: `context-check` (`PostToolUse` on `Agent|SendMessage`), `artifact-check` (`PostToolUse` on `Write|Edit`, and `Stop`), and `install-check` (`SessionStart`, which warns when the marketplace checkout holds a newer plugin version than the installed copy); each has a sibling `.md` that documents its behavior.
  `install-check` makes no network call, cannot fire under `--plugin-dir`, and cannot warn from an installed copy older than 0.7.10 (see `hooks/install-check.md`).
- `scripts/`: `review-server.py` (serves the `/bpe:review` page), `validate-findings.py` (schema check for validator output), `goal-run-report.py` (token and dispatch accounting for a goal run), `goal-state.py` (the working-tree tuple, the loop's state file and the branch `show` reports, the merge base with the default branch, the confined-delta check, `near-delta` (which findings sit within three lines of a fix delta), `test-command`, which prints the quick or the full test command for the current changes and only reads, and `run-tests`, which runs one quoted test command and records its command, exit code, and tree id in `test_runs`), `validate-report.py` (checks an executor report against the protocol tables and the recorded test run), `check-artifacts.py` (structure check for `spec.md`, `plan.md`, and `todo.md`, with `--hard-only` for the hook and `--slice ITEM` to print the part of spec.md a plan reads), `render-artifact.py` (renders `todo.md`, `goal.md`, and issue bodies; the `accomplishment` kind is gone).
- `templates/`: the `string.Template` files `render-artifact.py` fills in (`goal.md`, `todo.md`).

### Tests and the Validator Eval

Everything here lives outside `bpe/` and does not ship.
`tests/fixtures/seeded/` holds six planted-defect fixtures over a clean `base/` (each holds `change.patch`, any setup patches its `key.json` lists, the reference-fix patches, and `key.json`) and `tests/eval/` holds the harness that scores `bpe:validator` against them (`fixture_repo.py`, `score_findings.py`, `run_validator_eval.py`).
The fourth fixture, `linter-use`, plants a defect only a declared linter names: its `key.json` lists a `linters` command, and `lint_tally.py` is the one-rule linter that command runs.
The fifth, `fix-now`, plants one defect the change introduces, one small pre-existing defect in a file the change touches, and one large pre-existing defect in a file it does not: the first two must come back at `warn` or above, and the large one, in `tally/report.py`, is a forbidden entry capped at `info` (any owner reason, or not reported).
The sixth, `harmless-bug`, plants one defect that corrupts nothing (an off-by-one in a stderr progress line that the stdout total corrects) and one that drops a refund from the total: the first must come back as a `warn` that carries a non-empty `harmless` string, the second as a `block`.
The scorer reads `owner_reason`, `min_severity`, and `harmless` on expected entries, and a forbidden entry with no `line` covers a whole file.
`tests/fixtures/specs/` holds `phase-scoped/spec.md`, an invented spec in the phase-named Goals shape; the checker fails it, and it passes with the legacy line.
`tests/fixtures/plans/setup-0.7.4/` holds the real `plan.md` and `todo.md` of the 0.7.4 release, which the checker and the todo renderer are tested against; a root `plan.md` joins those tests only while a plan is in flight.
`tests/fixtures/claims/plan-claims/` holds a seeded draft plan with five planted claims (one copied from a wrong CLAUDE.md sentence, one with a citation that does not support it), and `tests/eval/run_claim_eval.py` scores `bpe:claim-checker` against it.
`just validator-eval`, `just claim-eval`, and `just loop-eval` are the only recipes that call a model, so all three stay out of `just check`.
`run_validator_eval.py` selects the validator with `--agent` and exits 2 when `claude --help` lists none.
`build_fixture_patches.py` rebuilds first-review's and fix-regression's patches in a scratch repo with git isolated from the user's configuration, and a test keeps its output byte-identical to the committed patches.
`run_loop_eval.py`, `canned_findings.py`, and `tests/eval/loop/` are the loop harness: `just loop-eval` runs headless goal loops on a scratch copy of `bpe/` whose validator is a stand-in that returns canned findings, and reports which paths the loop reached.
The harness has thirteen scenarios (`pass3-warn`, `pass4-block`, `simplify`, `confined`, `red-finalize`, `sweep-fix`, `reportless`, `tree-violation`, `resume`, `deferred`, `owner-item`, `untied-block`, and `full-only-break`), and a scenario counts as reached when the transcript shows its verdicts, delta checks, fix deltas, and (for `red-finalize`) the red test output.
`pass4-block` is reached when the pass-3 fix dispatch prompt carries a `Simplify:` line and the pass-4 block stops the loop with no commit; `simplify` is reached when a `goal-state.py near-delta --findings` call comes before the pass-2 fix, the pass-2 fix prompt carries `Simplify:` (the pass-1 one does not), pass 3 is clean, and the batch finalizes.
`untied-block` is reached when a `validate-findings.py --batch` call's output holds the missing-tree text (the stand-in leaves `tree` out of its first pass-1 block once; the harness reads the text, not the exit code), a second pass-1 validator dispatch follows, and the batch finalizes.
`full-only-break` is reached when a batch executor's `goal-state.py run-tests` call, or its report's `Tests:` line, shows the quick command, the orchestrator's `run-tests` call of the full command exits non-zero before the sweep's first review dispatch, an executor dispatch prompt carries `full-test-failure`, and a commit has the subject "Apply final sweep fixes" (the scratch spec holds the two tooling lines, and the full command adds a check that only the full command runs).
The harness also reads each executor's reports from the subagent transcripts, runs them through `validate-report.py --shape-only`, and counts the reports that fail and the reports with no `goal-state.py run-tests` call since that agent's previous report; the table prints both counts, and neither changes whether a scenario counts as reached.
`owner-item` is reached when an owner item (an `info` with owner reason `pre-existing-large`) reaches the closing `Needs you` list with no fix dispatch and no `gh issue create|new` or `gh api` post to an issues path in the parent session's Bash calls (every other route is unread: another client such as `curl`, a subagent's command, a wrapper such as `sudo` or `bash -c`, and a `gh api graphql` mutation; the note template lists them and says to grep by hand for `issues` and `issue new` too).
`run_validator_eval.py` last ran against a live model on 2026-12-23 (17 of 18 runs good on opus; see `.ai-sessions/research/validator-eval-0.7.15.md`).
`run_claim_eval.py` last ran against a live model on 2026-12-27 (3 of 3 runs good on opus, all five planted claims matched; see `.ai-sessions/research/claim-eval-0.7.16.md`).
`run_loop_eval.py` last ran against a live model on 2026-12-23 and 2026-12-24 (all thirteen paths taken on opus; see `.ai-sessions/research/loop-eval-0.7.15.md`); its tests use a fake claude and `--dry-run`.

### Fixed Shapes Come From Scripts

A skill does not write a fixed-shape artifact freehand.
It builds the input (a `plan.md`, or a JSON object on stdin), calls `render-artifact.py <kind>`, then runs `check-artifacts.py` on the result and repairs until it exits 0.
Skills that edit `spec.md` write the new version to a scratch directory, check it there, and move it into place as "## Writing spec.md" in `session-management.md` says: with no question when git holds the spec being replaced (`git status --porcelain --ignored -- spec.md` exits 0 and prints nothing), and after one yes/no on a shown diff when it does not.
The `artifact-check` hook also runs the checker on a root `spec.md`, `plan.md`, or `todo.md` after a write and at the end of a turn, so a freehand write cannot slip past; it acts only in a repo whose spec is in the 0.7 layout.
`check-artifacts.py` reads the artifact type from the filename, so a scratch copy must still be named `spec.md`, `plan.md`, or `todo.md`.
`render-artifact.py issue` reads its section order and required sections from `references/issue-format.md` at run time, so that file changes the renderer's behavior.
The scripts are stdlib-only with PEP 723 headers, and the tests need only the standard library plus the dev tools in pyproject.toml (ruff, mypy, pytest, pytest-cov).

### References Are the Source of Truth

A rule that more than one skill or agent depends on lives in exactly one reference file, and the skills point at it instead of restating it.
The same holds for the agent files: an agent file holds the role, the hard invariants, which mode does what, and the report formats it emits, and procedure lives in its protocol reference.
Agent files have no character budget; `tests/test_agent_prompts.py` trips at 15,000 bytes so growth is noticed, and wording is never shortened to fit it.

- `session-management.md`: formats for everything in `.ai-sessions/` (the decisions file, `decisions.md`, and its gitignored `decisions-pending.md` included), plus the notes file, the retro, the spec.md section order, the plan-archive routine, and the CLAUDE.md write rule.
- `validator-protocol.md`: the findings schema and the Orchestrator Playbook, which is the per-turn procedure for a `/bpe:goal` run.
- `step-executor-protocol.md`: the executor's `implement`, `fix`, and `finalize` modes and the report tables `validate-report.py` reads at run time.
- `issue-format.md`: the agent-ready issue sections; `.github/ISSUE_TEMPLATE/agent-ready.md` must list the same headings, and a test keeps them in sync.
- `claim-check-protocol.md`: the claim kinds, the six `claim.*` rules, the evidence rules for a plan step, the code reader's contract, the comparison of a Goals entry against the code, and what the dispatching skill does with the checker's block.
- `model-tiers.md`: where each skill and agent gets its model, and the dated Recommended Tier Map (advice on which model to choose with `/model`).

The rule audit of 2026-12-13 is recorded once in `.ai-sessions/research/rule-audit-0.7.10.md`; no test or file keeps it current.
A gate goes only where a gap could lead to a wrong implementation.

`tests/retired-phrases.txt` lists wording a contract change retired, and a test fails when a listed phrase reappears under `bpe/`, `README.md`, or `CLAUDE.md`.
A step that retires wording adds its phrase to that list and fixes every hit in the same step.

When a change alters a contract, grep for the old wording across `skills/`, `agents/`, `references/`, and both READMEs.
Stale claims in frontmatter descriptions and intro sentences are the most common review finding in this repo.

### The Artifacts the Skills Pass Between Each Other

`/bpe:brainstorm` (or `/bpe:retrofit`) writes `spec.md`, which is permanent and edited in place.
`/bpe:plan` reads the spec through `check-artifacts.py --slice` and never loads the whole file, then turns a slice of it into `plan.md` and `todo.md`: it first has `bpe:code-reader` quote the code each section touches, then drafts `plan.md` from those quotes in a scratch directory and runs the claims pass before the file reaches the repo root.
Merge-mode `/bpe:brainstorm` runs the drift check on the entries it touches before its Q&A.
`/bpe:execute-plan` implements the next unchecked todo item.
`/bpe:plan --archive` retires a finished plan into the spec: for a converged plan it appends the `**Shipped:**` line.
It folds the `Planned` sentences into Goals, has `bpe:claim-checker` check the entries it touched against the code (each mismatch goes to the user before the write) and the CLAUDE.md paragraphs that name a changed file (it rewrites a sentence the code contradicts), and places each notes entry through one write (a deviation corrects its Goals entry, an owner item becomes a `Known gap:` sentence or a `**Deferred:**` line or is dropped), then deletes `plan.md`, `todo.md`, and `.ai-sessions/notes.md` (it refuses first when any of the three has uncommitted changes).
It writes no archive directory and no `accomplishment.md`; the directories earlier releases wrote keep theirs.
`.ai-sessions/notes.md` is the committed notes file for the plan in flight, with `## Deviations` (the executor and `/bpe:execute-plan` append them) and `## Owner Items` (the executor's finalize appends them); it does not exist until the first entry.
`/bpe:session-summary` writes a retro to the gitignored `.ai-sessions/retro/` only when the user asks, and no commit, goal loop, or other skill writes one.
A lesson is kept by an edit to the file that acts on it, on the user's yes, or in a goal run as an owner item with `owner_reason: decision`.
`/bpe:execute-plan` reads plan.md, todo.md, the notes file, and the last five commit subjects at startup, and no summary.
`/bpe:retrofit --resync` offers to remove a repo's old session summaries, archived plan and todo copies, and tracked `lessons.md` and `lessons-pruned.md` on one yes, and leaves an untracked lesson file, every `accomplishment.md` and `spec-package.md`, `research/`, and `decisions.md` alone.

### The Goal Loop

`/bpe:goal` writes `goal.md`, a short block the user runs with `/goal @goal.md`.
`goal.md` holds only the completion condition, an instruction to read the Orchestrator Playbook once per context, and the hard rules; the procedure itself lives in `validator-protocol.md`, so changing it needs no regeneration.
The playbook path in `goal.md` is the absolute plugin root, filled in by the renderer, because the `/goal` orchestrator cannot resolve `${CLAUDE_PLUGIN_ROOT}`.
`/bpe:goal` refuses a plan whose sections lack a `**Tools:**` or `**Batch:**` line (`check-artifacts.py plan.md todo.md` must exit 0 first); a section with `**Tools:** none` gets no per-batch validator pass and is covered only by the final sweep.
The parent session is the orchestrator and makes exactly one dispatch at a time.
In a headless run the evaluator need not end the turn between dispatches, and the sequential rule still holds.
On a context's first turn, and after a `/clear` or a compaction, the orchestrator runs `goal-state.py show`, which prints the state and the branch and exits 3 on main or master.
`goal-state.py check-block` records each block's probes directory in the state file.
`/bpe:goal` records the run's `mode` in the state file, and `goal-state.py test-command --full "<Test: line>"` prints the quick command only in a full or section run whose changed paths match none of the spec's `**Full command paths:**` globs; every other case, the `sweep` batch included, prints the full command.
The orchestrator calls it before each `validate-report.py` run, with `--rev <sha>` for a Finalize-Report.
The final sweep opens with one orchestrator run of the full command, and a red run becomes a `full-test-failure` block that goes to a cold `mode=fix` before pass 1.
The executor runs the picked test command only through `goal-state.py run-tests`, and the orchestrator runs every executor report through `validate-report.py` against that record: a report that fails gets one `Report return:` send-back per dispatch, a failing Finalize-Report is a rule violation with no send-back, and a validator's block in a goal run must carry `tree` and `batch` (`validate-findings.py --batch` exits 4, and the block is dropped and the validator runs again once).
A headless run that stopped ends on Claude Code's cap of 9 stop-hook blocks.
`goal.md` carries no clause that counts a stop as met: a stop is ended by the user (`/goal clear`, or an instruction to continue), and a stop-hook re-prompt gets the same block again and nothing else.

Per batch: the executor implements (uncommitted), the validator reviews the diff and returns a findings block, the executor fixes, a confirm pass re-checks any fix that was not confined, and a fourth pass is the last, then the executor finalizes with one commit that carries the work, the notes file when it changed, and its message, and no per-commit summary file.
The loop is review, up to two confirms (a fourth pass only after a simplify round), stop: pass 1 hunts, later passes are scoped to the fix delta and what is still open, and the only stop the loop itself produces is a `block` at pass 4 (every other stop is in the playbook's `## Stops` table).
A fix round at pass 2 or 3 is a simplify round when `goal-state.py near-delta` finds a `block` or harmless `warn` within three lines of the last fix, or at pass 3 when any `block` is open; the executor may then delete or merge code and drop an unnamed case, and the next pass always follows.
The validator never edits the repo, but it may run the code in its own probes directory and a scratch copy of the tree; `goal-state.py` snapshots the tree before each validator dispatch and compares it after, so a validator that changed the repo is caught.
Loop state (batch, pass number, agent ids, probes directories, unconfirmed deltas) lives in `.ai-sessions/goal/goal-state.json`, in a directory whose own `.gitignore` hides it, so a `/clear` or a compaction does not lose it.
At the end of a full or section run, `final-validator` sweeps the whole branch diff as an attack pass: it runs the code, checks every bullet under `## Owner Items` in the notes file against the branch, reads the fix deltas that finalized unconfirmed, and checks the CLAUDE.md paragraphs that name a changed file.
The sweep diffs against `goal-state.py base`, the merge base with the default branch (the first that exists of origin/HEAD, origin/main, origin/master, main, and master), and `/bpe:goal` pre-flight refuses a full or section run when `base` exits 1.
A sweep that ends clean with new info findings (owner items), or with bullets that no longer hold (the `Dropped bullets:` list), commits the notes file change in one extra commit, "Record final sweep follow-ups"; fixes from a sweep fix pass land in "Apply final sweep fixes".
`info` is owner-only and needs an `owner_reason`; a defect the run introduced, or whose fix is small, is at least a `warn` and is fixed in the pass that finds it.
Executor reports carry a `Known-defects:` line, and a finished run ends with a `Needs you` list, with nothing filed: every owner item the final sweep reported (bullets already in the notes file included), or in step mode the owner items the step's finalize added to the notes file.
The closing message then names `/bpe:plan --archive` as the next step.
`goal.md` is capped at 4,000 characters, which is why the template stays thin.

### Model Tiers

Shipped frontmatter uses family aliases only (`opus`, `sonnet`, `haiku`).
Five skills (apply-review, brainstorm, plan, retrofit, review) ship no `model:` line and run on the session's model.
`claim-checker` and `code-reader` ship `opus`.
`final-validator` ships no `model:` line either, so the final sweep runs on the model of the session that runs the goal loop.
A model comes only from a skill's or agent's frontmatter or from the session; nothing in the plugin reads a per-user model setting.
`references/model-tiers.md` holds the shipped tiers and the dated advice on which model to choose.

## Repo Conventions

- This repo uses its own plugin on itself: `spec.md`, `plan.md`, `todo.md`, and `.ai-sessions/` here are BPE artifacts for developing BPE.
- `spec.md` at the root is in the canonical layout: `## Goals` is indexed by feature, and a release's work is the `Planned (ITEM):` sentences of one `**Upcoming:**` item. The text of each past release's work package is in its archive at `.ai-sessions/<slug>/spec-package.md`, and the archive directories that earlier releases wrote stay as they are.
- Releases are patch bumps to `version` in `bpe/.claude-plugin/plugin.json`, one release branch and one squash-merged PR per release. A docs-only change does not bump the version.
- The repo had no test harness before November 2026, so most plan steps are task-shaped and end in a concrete check (`grep`, an exit code, `claude plugin validate`). Python behavior changes are test-first.
- `commit-msg.md`, `goal.md`, `.ai-sessions/retro/`, and `.claude/*.local.md` are gitignored working files.
- Handoff files in `.ai-sessions/handoffs/` are short-lived and are not committed.
