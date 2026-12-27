# BPE Plugin

## Starting context

Recorded 2026-12-08, when this spec was migrated to the canonical layout, in answer to "Where are you starting from with BPE right now?":

I use bpe all the time and I'm trying to get all the bugs I've identified patched before I continue work. I've actually halted work to get this patched as there were massive inefficiencies and bugs with it

## Project overview

BPE (Brainstorm-Plan-Execute) is a Claude Code plugin that runs software and non-code work through one discipline: a permanent spec, a plan of small steps written as prompts, and execution one step at a time or in an autonomous loop with a review gate.
It ships as the single plugin `bpe` in a one-plugin marketplace, so the install target is `bpe@bpe`.
The plugin is mostly Markdown that instructs an agent (skills, agent prompts, and reference contracts), with a small set of standard-library Python scripts and three hooks for the parts that must be deterministic.

The project is self-hosted: this repo uses BPE to plan and build BPE.
Where it is going: an autonomous loop whose review is correct in one pass on ordinary batches and stops instead of flailing on hard ones, with every fixed-shape artifact rendered and checked by a script, so a run can be left unattended.
The author uses it daily for work that is about half code and half non-code, and has paused other work until the bugs he has identified in it are patched.

## Invariants

- deps: frozen
- paths: bpe/**, tests/**, .ai-sessions/**, .github/**, CLAUDE.md, README.md, justfile, plan.md, todo.md
- Everything under `bpe/` ships to users; everything outside it is development material and does not ship.
- Scripts and hooks under `bpe/` are Python 3.11 or later, standard library only, each with a PEP 723 header; the development dependencies are only the tools the gate runs (ruff, mypy, pytest, pytest-cov).
- Script filenames are hyphenated and skills reference them by path, so a script is never renamed to make it importable.
- A fixed-shape artifact (todo.md, goal.md, an issue body) is rendered by `render-artifact.py` and checked by `check-artifacts.py`, never written freehand. [D-0031]
- A rule that more than one skill or agent depends on lives in exactly one reference file under `bpe/references/`, and skills and agents point at it instead of restating it.
- An agent file holds the role, the hard invariants, which mode does what, and the report formats it emits; procedure lives in its protocol reference. Agent files have no character budget; `tests/test_agent_prompts.py` trips at 15,000 bytes so growth is noticed, and wording is never shortened to fit it.
- Shipped frontmatter names models by family alias only (`opus`, `sonnet`, `haiku`), and nothing in the plugin pins a model ID or reads a per-user model setting; a skill or agent with no `model:` line runs on the model of the session that invokes or dispatches it.
- The goal loop never edits `spec.md`: the executor and the validators are fenced out of it, and a spec change goes through a skill that writes it under the "Writing spec.md" rule, or is made by the owner. [D-0101]
- No commit goes directly to `main`, and only the owner merges; a release is one branch and one squash-merged pull request, and bumps the patch version in `bpe/.claude-plugin/plugin.json`, or the minor version only on the owner's word, and a minor bump may be a version-only release. [D-0081] [D-0089]
  A docs-only change does not bump the version.
- `just check` is the gate (ruff check, ruff format --check, mypy --strict, pytest on Python 3.11 to 3.14), and a change to Python behavior is written test-first.
- Wording a contract change retires goes into `tests/retired-phrases.txt`, and every hit under `bpe/`, `README.md`, and `CLAUDE.md` is fixed in the same change.
- A run does not leave behind a defect it introduced, or a small one it found: it is fixed before the work is called done. Only a large pre-existing defect, a decision, or a tool that could not run is recorded for the owner, with its reason, and no skill files or proposes an issue for something the run could fix.
- What is recorded for the owner and then wanted as tracked work is filed as a GitHub issue in the agent-ready format, never left in a pull request body.
- A hook prints nothing and exits 0 in a repo whose root has no 0.7-layout `spec.md`, and when it cannot run its check at all (no git, a missing checker, a crash).
- No hook denies a tool call: a hook reports after the call, and only a Stop hook can hold a turn, once per failure.
- A `check-artifacts.py` rule that compares exact strings is a hard failure and a rule that guesses is a warning; the only way past a hard spec rule is the legacy line, which is visible in the file.
- A report or a findings block is accepted on a script's exit code (`validate-report.py`, `validate-findings.py`), never by reading it. [D-0012] [D-0074]
- An entry in `.ai-sessions/decisions.md` is never edited or deleted; a later decision supersedes it. [D-0012]
- A gate goes only where a gap could lead to a wrong implementation; most rules stay prose, and no file that an agent must read or update grows with the size of the plugin. [D-0017]
- Anything an agent must act on lives in a file in the working tree, in the place the agent already reads for that job; nothing an agent needs lives only in git history, which a squash merge or a deleted branch erases. [D-0025] [D-0031]
- No shipped skill or agent writes a record on a schedule: a file is written only when it has a named reader and something to say, and a plan's working file is deleted once its content has moved into the spec. [D-0027] [D-0031]
- The quick command never decides a run: the final sweep, a step-mode run, and the goal condition use the full command. [D-0035] [D-0038] [D-0043]
- The test command for a dispatch is picked by a script from the changed files, never by an agent's judgment, and a missing field, an unreadable spec, or an unrecorded mode gives the full command. [D-0036] [D-0043]
- No shipped skill or agent collects lessons in a file: a lesson is kept only as a proposed edit to the file that acts on it, or in a goal run as an owner item. [D-0070]
- The claim checker never edits the repo: it has no `Write` or `Edit` tool, it runs code only under the validators' probe rules, and the skill that dispatches it compares the tree id before and after each dispatch. [D-0058]
- The code reader never edits the repo: it has no `Write` or `Edit` tool, it writes only its evidence file in a scratch directory outside the repo, and the skill that dispatches it compares the tree id before and after the dispatch. [D-0133]
- No `plan.md` is written to the repo root holding a claim about existing code that carries neither evidence from the code (a `path:line`, or a command and its hit count) nor a `Check first:` sub-step for the executor; CLAUDE.md, the spec, and a list of names are not evidence. [D-0058] [D-0133]
- `/bpe:plan` never loads the whole `spec.md`: it reads the slice a script prints. [D-0133]
- A simplify round never drops a case that `spec.md` or the plan step names; that case goes to the owner. [D-0089]
- A simplify round changes only files the batch touched. [D-0089]
- Every simplify round is followed by a validator pass before its commit. [D-0086] [D-0089]
- A skill overwrites `spec.md` without a question only when git holds the version it replaces. [D-0107]
- A skill rewrites a CLAUDE.md sentence without a question only when git holds the file. [D-0133]
- Python: per the python:python skill
- Committed prose: no em-dash or en-dash characters, straight quotes, one sentence per line, and Title Case headings.

## Available tooling

Tools the `bpe:validator` agent should consult when reviewing diffs in `/bpe:goal` runs. `/bpe:plan` propagates these to per-section declarations in plan.md.

**MCPs:**

**Skills:**
- plugin-dev:skill-development
- plugin-dev:agent-development
- plugin-dev:hook-development
- plugin-dev:plugin-structure
- python:python

**Verification command:** just check

**Quick command:** uv run pytest

**Full command paths:** bpe/scripts/**, bpe/hooks/**, tests/eval/**, justfile, pyproject.toml

**Notes:** Most of the plugin is Markdown contracts, so the review that matters is whether a changed rule still agrees with every file that restates it; stale claims in frontmatter descriptions and intro sentences are the most common finding in this repo.
Sections that change Python declare `uv run ruff check .` and `uv run ruff format --check .` as linters. [D-0011] [D-0030] [D-0042] [D-0057] [D-0069] [D-0093] [D-0132]
The test command for a goal run here is `just check`, recorded above with the quick command and the paths that need the full one. [D-0040]
A batch that changes only a test file or a fixture outside `tests/eval/` runs the quick command, and a break that shows on one Python version alone is caught by the final sweep's opening run. [D-0068]
A `/bpe:goal` from 0.7.11 or earlier reads the manifest first and picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks, so there the `Test:` line of goal.md is corrected by hand.

## External tool candidates

Cached by `/bpe:plan` Pass 2 (`bpe:cheap-research`, 2026-11-22).

- plugin-dev:plugin-validator (agent) :: validates plugin manifest, skills, hooks structure; fits new skills and the two hooks :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/agents/plugin-validator.md
- plugin-dev:skill-reviewer (agent) :: reviews SKILL.md quality for new and edited skills :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/agents/skill-reviewer.md
- plugin-dev:hook-development :: reference for hooks.json and the context-check hook, relevant if skill edits touch hook wiring :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/skills/hook-development/SKILL.md
- plugin-dev:plugin-structure :: manifest and directory layout rules for adding skills under bpe/ :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/skills/plugin-structure/SKILL.md
- plugin-dev:command-development :: slash-command frontmatter and argument handling (allowed-tools, AskUserQuestion use) :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/skills/command-development/SKILL.md
- content-design:style-linting :: lints prose against the author's voice rules; useful for templates and edited Markdown :: /home/mmegger/.claude/plugins/cache/mmegger-private-plugins/content-design/2026.11.10.1/skills/style-linting/SKILL.md
- content-design:copy-editor (agent) :: edits Markdown prose for AI tells :: /home/mmegger/.claude/plugins/cache/mmegger-private-plugins/content-design/2026.11.10.1/agents/copy-editor.md
- anthropic-agent-skills:doc-coauthoring :: structured doc drafting workflow; loose fit for the issue-drafting flow :: /home/mmegger/.claude/plugins/cache/anthropic-agent-skills/example-skills/e4bb5d960d87/skills/doc-coauthoring/SKILL.md

## Roadmap / phase log

**Shipped:**
- 0.6.0-redesign: the Task template, the Tools block, `/bpe:retrofit`, the blindspot pass, the deviations log, plan archives, goal runs for non-code work, linter findings, `bpe:cheap-research`, and model tiers with per-user profiles (.ai-sessions/0.6.0-redesign/)
- fixes-0.7.2: family aliases in shipped frontmatter, subagent MCP access, finalize-red recovery, an archive that only archives, and review-server reliability (.ai-sessions/fixes-0.7.2/)
- loop-efficiency-0.7.3: batch mode, the end-of-run final sweep, the context checkpoint, and `goal-run-report.py` (.ai-sessions/loop-efficiency-0.7.3/)
- setup-0.7.4: `/bpe:init`, the agent-ready issue format with `/bpe:new-issue`, the entry form for Goals, and the artifact check and render scripts (.ai-sessions/setup-0.7.4/)
- review-loop-0.7.5: review-confirm-confirm-stop rounds, validators that run the code, `goal-state.py`, evidence and class findings, the attack-pass sweep, and the seeded validator eval (.ai-sessions/review-loop-0.7.5/)
- follow-ups-0.7.6: no stop clause in `goal.md`, the recovery gaps closed in the playbook and `goal-state.py`, a commit for a clean sweep's info findings, `goal-state.py base`, the loop harness, the agent file audit, and the #69 claim fixes (.ai-sessions/follow-ups-0.7.6/)
- cleanup-0.7.7: five skills on the session's model, model profiles removed, the sweep on the goal session's model, a run report that reads headless transcripts, playbook bookkeeping cut to what a script records or a step reads, a delta check only where it decides the path, the `Reproduced:` and `Deferred:` lines, nine loop-eval scenarios, a linter fixture, and evals that refuse Fable; converged, 20 of 20 (.ai-sessions/cleanup-0.7.7/)
- spec-gates-0.7.8: a strict spec checker with a legacy line for older specs, the nine sections required, exact-match cross-reference rules as hard failures, fences read by character and length, and the `artifact-check` hook that runs the checker after a write and at the end of a turn; the first package of #65; converged, 13 of 13 (.ai-sessions/spec-gates-0.7.8/)
- no-hydra-0.7.9: owner-only `info` with a required `owner_reason`, a `warn` floor for a defect the run introduced or can fix in a few lines, the `Known-defects:` line on executor reports, the `Needs you` list at the end of a run, the rule for when not to file an issue, the `fix-now` fixture, and the `owner-item` loop scenario; converged, 11 of 11 (.ai-sessions/no-hydra-0.7.9/)
- rule-gates-0.7.10: executor reports checked by `validate-report.py` against a recorded test run, `validate-findings.py --batch`, decision ids with three checker rules, the `install-check` hook, the `untied-block` loop scenario, and a one-time rule audit note in place of a tested inventory; the last package of #65; converged, 16 of 16 (.ai-sessions/rule-gates-0.7.10/)
- quick-tests-0.7.12: a quick test command that `goal-state.py test-command` picks from the changed files, the full command in the final sweep's opening run, in step mode, and in the goal condition, the `tooling-quick-pair` checker rule, the spec's verification line ahead of manifest autodetect, and the `full-only-break` loop scenario; implements #84; converged, 15 of 15
- lean-records-0.7.11: no session summary per commit, one committed notes file per plan that the fold-in drains into the spec, an on-request retro, no archive directory or `accomplishment.md`, a frozen `lessons.md` with lessons kept as proposed edits, and a resync cleanup for older repos; implements #82; converged, 12 of 12
- checked-plans-0.7.13: a cold `bpe:claim-checker` agent that checks a draft plan's claims about existing code before `plan.md` is written and the Goals entries a merge-mode brainstorm touches before its Q&A, the claim check protocol as the one home for the comparison of a Goals entry against the code, the `Check first:` sub-step for a claim nobody could verify, and the seeded claim eval; implements #87; converged, 9 of 9
- retire-lessons-0.7.14: the lessons command and the frozen `lessons.md` format are gone, this repo's file is deleted, `/bpe:retrofit --resync` removes tracked `lessons.md` and `lessons-pruned.md` with the other old records and leaves an untracked one alone, and a lesson is still kept as a proposed edit; implements #89; converged, 4 of 4
- simpler-fixes-0.7.15: a simplify round when a `block` or a harmless shown bug sits within three lines of the last fix, a simplify round and a pass 4 for any `block` at pass 3, a `warn` grade for a harmless shown bug, `goal-state.py near-delta`, the `Dropped:` field, a claim check of the folded entries at archive time, a spec write with no diff confirm when git holds the old version, a changed-units `/bpe:review spec`, the `harmless-bug` fixture, and the `simplify` and `pass4-block` loop scenarios; implements #83; converged, 13 of 13 [D-0073] [D-0092] [D-0094] [D-0102]

**Upcoming:**
- 0.7.16 grounded plans

The backlog is the `**Deferred:**` list below and issue #74.

**Deferred:**
- Asking the owner about each owner item (fix it, file it, or drop it) at the end of an interactive run: the closing list comes first; revisit if the list is routinely acted on by hand.
- A line-count definition of a large pre-existing defect: the owner chose the batch's reach over a count, because a ten-line fix can still need a decision.
- Parking an open bug as an unchecked todo item so the run continues: revisit if stops are still common once the 0.7.5 loop has real runs behind it.
- Raising the executor's default tier: the one fast step in the measured run had a stronger executor and five other changes, so the cause is not isolated.
- Rendering spec.md and plan.md bodies from contracts instead of model-written prose: revisit after the review renderer lands.
- Reconciling `**Upcoming:**` and `**Deferred:**` against open GitHub issues, as a report-only step in resync and merge mode.
- Reordering the canonical spec sections so Roadmap and Goals come before Invariants: it would make every existing 0.7 spec non-canonical.
- The validator reading Starting context to weight findings: `session-management.md` claims it and `agents/validator.md` never says it.
- `/bpe:init` writing CLAUDE.md or starting a brainstorm.
- `/bpe:gh-issue` reformatting an existing issue to conform.
- A hook that warns when a skill runs below its recommended tier.
- A ranking method for `bpe:cheap-research` tool discovery.
- Running `/bpe:apply-review` as a forked subagent so its tier is enforced on every turn.
- A retrofit variant, `/bpe:retrofit --plan`, for a specced but unplanned project. [D-0067]
- Archive slugs proposed from commit history.
- An optional mockup or single-file prototype step in `/bpe:brainstorm`, before the spec hardens, for UI-shaped or design-heavy projects and skipped for library and infrastructure work: the 0.6.0 spec rejected an "HTML mockup/prototype phase in brainstorm" as belonging upstream of BPE, and finding 10 of the 2026-07-25 audit reopened it as a gap against the Claude Fable field guide (no prototype-before-implementation path). Revisit with the audit; both texts are in `.ai-sessions/0.6.0-redesign/spec-package.md` (Non-goals) and `.ai-sessions/research/fable-era-audit.md`.
- Telling the planner to lead a plan with the decisions most likely to change (the data model, interfaces, anything user-facing): the 0.6.0 spec rejected "reordering plan.md to lead with tweakable decisions" because `/bpe:review`'s decision units already surface them at review time without imposing structure on plan.md, and finding 9 of the 2026-07-25 audit reopened it as an instruction for the plan skill's step-ordering guidance. Revisit with the audit; same two files.
- The 2026-07-25 context-engineering audit's other eight findings (splitting `plan/SKILL.md`, single homes for the test guidance and the Tools grammar, an emphasis sweep, and others): each is checked against the current files before it is planned (.ai-sessions/research/fable-era-audit.md).
- Plan-time acceptance cases and a `Probes:` line in plan steps, three focused validators on large batches, and class rules carried into implement dispatches (#68): the owner scoped the launch to bugs and follow-ups on 2026-12-09; revisit after 0.7.7 ships.
- `goal-state.py run-tests` for linter and other Self-check commands: the `Tests:` line is the one a recorded run got wrong; revisit when a Self-check exit code turns out to be wrong. [D-0013]
- Decision ids for spec edits made by `/bpe:gh-issue` and `/bpe:apply-review`: those edits come from an issue or a review file, which is its own record; revisit if a decision made there is lost. [D-0013]
- Backfilling decision ids for releases before 0.7.10: the archives hold those decisions; revisit if one is disputed. [D-0013]
- A gate on the orchestrator's one-dispatch-at-a-time rule: no script sees the orchestrator's calls, so it needs judgment; revisit if a hook event can observe a dispatch without denying it. [D-0013]
- A per-project `bpe.toml`: nothing needs a setting today, and an opt-in file cannot be the signal for a repo where no skill ran; revisit when a second per-project setting appears.
- Hook coverage for a `plan.md` or `todo.md` written before the repo has a spec: revisit if it happens.
- A git pre-commit or CI check that runs `check-artifacts.py` on committed artifacts: revisit if a broken artifact is committed from a session without the plugin.
- Hooks that check the notes file, a retro, handoffs, or `commit-msg.md`: a broken one leaves an untidy record and not wrong work, so none earns a gate; revisit if one causes a wrong implementation. [D-0013] [D-0017]
- Rendering the `/bpe:review` page from a contract instead of model-written HTML (#17): the owner scoped the launch to bugs and follow-ups on 2026-12-09; revisit after 0.7.7 ships.
- A `check-artifacts.py` rule for the format of `.ai-sessions/notes.md`: its readers are agents that read prose; revisit if a misread entry leads to wrong work. [D-0032]
- A command that runs the resync cleanup across every repo at once: resync runs per repo and shows its report first; revisit if the per-repo runs are a burden. [D-0032]
- Carrying class rules in the notes file so a later implement dispatch sees them (#68): the notes file holds only deviations and owner items for now. [D-0032]
- Moving `decisions.md` beside `spec.md`, or renaming `.ai-sessions/`: every existing repo and `paths:` line names the current places. [D-0032]
- A generated changelog or release note in place of `accomplishment.md`: the `**Shipped:**` line and the squash commit carry the release; revisit if a release needs more. [D-0032]
- The quick command in `/bpe:execute-plan`: an interactive step has no sweep to run the full command after it; revisit if interactive steps wait on the full command. [D-0044]
- A map from paths to several test commands: one quick command and one full command cover the measured case; revisit when a project needs a third. [D-0044]
- Picking a section's linters by changed files: linters are declared per plan section and are fast; revisit if a linter run is slow. [D-0044]
- A run-report column for the command each dispatch ran: revisit when the saving from the quick command needs measuring. [D-0044]
- Choosing single tests from a coverage map: it needs a coverage tool per language; revisit if the quick command is still slow. [D-0044]
- Running tests in parallel: a project can do that inside its own commands today. [D-0044]
- `/bpe:retrofit --resync` dispatching the claim checker for its entry-by-entry Goals comparison: resync keeps its own comparison and points at the same rule; revisit if a resync misses drift the checker would have found. [D-0059]
- The claim checker on spec edits made by `/bpe:gh-issue` and `/bpe:apply-review`: those edits come from an issue or a review file; revisit if one writes a false sentence into Goals. [D-0059]
- The claim checker on a new spec from new-spec `/bpe:brainstorm` or `/bpe:retrofit`: a new spec is built from the Q&A and the repo read in the same session; revisit if a new spec starts out wrong about the code. [D-0059]
- A plan header line or a `check-artifacts.py` rule that proves the claims pass ran: a line the drafter writes proves nothing, and no script sees the dispatch; revisit if a plan reaches the repo root unchecked. [D-0059]
- A seeded eval for the claim checker's `mode=spec`: the first fixture measures `mode=plan`, where the measured errors were; revisit if a drift check misses a mismatch.
- A command that lists a repo's pending lesson edits (the lesson owner items in the notes file): the notes file and the `Needs you` list already show them; revisit if they are missed. [D-0071]
- Cutting 0.8.0 as a version-only release: it waits for one real goal run and the live evals on 0.7.15. [D-0081]
- Asking for the simplest design in implement mode, before any review: the measured failure was in fix rounds; revisit if first implementations keep drawing simplify rounds. [D-0090]
- The validator proposing a simpler design at pass 1: pass 1 has no earlier fix to point at; revisit if pass-1 blocks keep tracing to one over-built piece. [D-0090]
- Matching "same cause" by anything other than position in the last fix delta: position caught both blockers of the 2026-12-17 run; revisit if a caused finding lands more than three lines from the change. [D-0090]
- An eval that scores how good a simplify suggestion is: revisit once live runs have simplify rounds to read. [D-0090]
- Changed-only review for `plan.md`: a plan is read whole before a run; revisit if plan reviews get long. [D-0108]
- One claim checker per plan section: the one pass over a 33-step plan missed nothing that a hand check found; revisit if a pass misses a false claim on a large plan. [D-0134]
- A seeded eval for the code reader: its measure is the claim checker's pass 1 block count on real plans; revisit if that count stays high. [D-0134]
- The code reader in `/bpe:brainstorm`, `/bpe:retrofit`, or `/bpe:execute-plan`: the measured errors were in plan drafts; revisit if one of those writes from code it did not read. [D-0134]
- The per-batch validator checking CLAUDE.md: the final sweep covers the whole branch once; revisit if a wrong CLAUDE.md sentence misleads a later batch of the same run. [D-0134]
- CLAUDE.md checks that also cover `.claude/rules/` files: those files hold style rules more than statements about code; revisit if one is shown to drift. [D-0134]
- A CLAUDE.md step that `/bpe:plan` adds to every plan: the sweep and the archive check catch what a run left stale; revisit if they keep finding the same kind of miss. [D-0134]
- Checking a claim about existing code inside a new `Planned` sentence at brainstorm time: the plan's reader meets it first; revisit if a false premise in a Planned sentence reaches a plan. [D-0134]
- The spec slice for skills other than `/bpe:plan`: the other skills edit the spec and need it whole; revisit if one runs short of context on a large spec. [D-0134]

## Goals

Goals describes the BPE plugin as it behaves today, one entry per feature, and is the first place to look for what exists.
A sentence that starts `Planned (ITEM):` is behavior the named Roadmap Upcoming item will build; it is not built yet, and it loses the prefix when the item ships.
A sentence that starts `Known gap:` is a place where the code or the docs fall short of the entry, with the Upcoming item or issue that covers it.
A phase edits the entry of the feature it changes; it never adds a section named for a release or an issue.
The decisions behind each release are in `.ai-sessions/decisions.md` from 0.7.10 on; for earlier releases they are in that release's archive under `.ai-sessions/<slug>/` (`accomplishment.md`, and `spec-package.md` for the full text of the work package that drove it); measurements and audits are under `.ai-sessions/research/`.

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---------|-------|-----------|------|------|
| Spec Authoring | Released | none | `bpe/references/session-management.md`, `bpe/references/claim-check-protocol.md` | `bpe/skills/brainstorm/SKILL.md`, `bpe/skills/retrofit/SKILL.md` |
| Planning | Released | 0.7.16 grounded plans | `bpe/references/validator-protocol.md`, `bpe/references/session-management.md`, `bpe/references/claim-check-protocol.md` | `bpe/skills/plan/SKILL.md` |
| Artifact Checks and Rendering | Released | 0.7.16 grounded plans | `bpe/README.md` | `bpe/scripts/check-artifacts.py`, `bpe/scripts/render-artifact.py`, `bpe/templates/` |
| External Research | Released | none | `bpe/README.md` | `bpe/agents/cheap-research.md` |
| Interactive Execution | Released | none | `bpe/README.md` | `bpe/skills/execute-plan/SKILL.md` |
| Goal Loop | Released | none | `bpe/references/validator-protocol.md`, `bpe/references/step-executor-protocol.md` | `bpe/skills/goal/SKILL.md`, `bpe/agents/step-executor.md`, `bpe/scripts/goal-state.py`, `bpe/scripts/validate-report.py`, `bpe/templates/goal.md.tmpl`, `tests/eval/run_loop_eval.py` |
| Validation | Released | 0.7.16 grounded plans | `bpe/references/validator-protocol.md` | `bpe/agents/validator.md`, `bpe/agents/final-validator.md`, `bpe/scripts/validate-findings.py` |
| Claim Checks | Released | 0.7.16 grounded plans | `bpe/references/claim-check-protocol.md`, `tests/fixtures/claims/README.md` | `bpe/agents/claim-checker.md`, `tests/eval/run_claim_eval.py`, `tests/fixtures/claims/` |
| Artifact Gate Hooks | Released | none | `bpe/hooks/artifact-check.md` | `bpe/hooks/artifact-check.py`, `bpe/hooks/hooks.json` |
| Stale Install Warning | Released | none | `bpe/hooks/install-check.md` | `bpe/hooks/install-check.py`, `bpe/hooks/hooks.json` |
| Context Checkpoint | Released | none | `bpe/hooks/context-check.md` | `bpe/hooks/context-check.py`, `bpe/hooks/hooks.json` |
| Run Report | Released | none | `bpe/README.md` | `bpe/scripts/goal-run-report.py` |
| Review Pages | Released | none | `bpe/README.md` | `bpe/skills/review/SKILL.md`, `bpe/skills/apply-review/SKILL.md`, `bpe/scripts/review-server.py` |
| Session Records | Released | none | `bpe/references/session-management.md` | `bpe/skills/session-summary/SKILL.md`, `bpe/skills/commit-message/SKILL.md`, `bpe/skills/wtf-wid/SKILL.md`, `bpe/skills/handoff/SKILL.md` |
| Issues | Released | none | `bpe/references/issue-format.md` | `bpe/skills/new-issue/SKILL.md`, `bpe/skills/gh-issue/SKILL.md` |
| Setup and Model Tiers | Released | 0.7.16 grounded plans | `bpe/references/model-tiers.md` | `bpe/skills/init/SKILL.md`, `tests/test_skill_models.py` |
| Validator Eval | Development only | none | `tests/fixtures/seeded/README.md` | `tests/eval/`, `tests/fixtures/seeded/` |
| Rule Audit | Development only | none | `.ai-sessions/research/rule-audit-0.7.10.md` | none |

### Rules Every Feature Follows

- Skills, agents, and hooks reach bundled files through `${CLAUDE_PLUGIN_ROOT}/...`; `goal.md` alone carries the absolute plugin root, because the `/goal` orchestrator cannot resolve the variable.
- Scripts run as `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py`, answer with stdout and an exit code, and print problems to stderr.
- A skill that changes something the user owns (an artifact, `.gitignore`, a GitHub issue, a handoff, `lessons.md`) shows what it will do and acts only on an explicit yes; nothing is moved, deleted, or dropped silently.
  The one exception is a skill's own working-file line in `.gitignore` (`commit-msg.md`, `.ai-sessions/retro/`, `.ai-sessions/decisions-pending.md`, and the vendoring settings file): `commit-message`, `session-summary`, `brainstorm`, and `retrofit` add it when it is missing and say so, with no question. [D-0065]
  A second exception is `/bpe:plan --regen` with no notes file: the flag is the consent, and it deletes `plan.md` and `todo.md` with no question. [D-0110]
  A third is `/bpe:plan --archive`: the flag is the consent, the routine deletes `plan.md`, `todo.md`, and the notes file only after the spec is written, and it refuses first when any of the three has uncommitted changes. [D-0119]
  A fourth is the write of a checked `spec.md` when git holds the version being replaced, which the next bullet states. [D-0118]
- An edit to an existing `spec.md` is written as `spec.md` in a scratch directory, checked with `check-artifacts.py`, and moved into place with no question when git holds the version being replaced; otherwise it is shown as `diff -u` and moved only after the user confirms (the Spec Authoring entry holds the rule).
  `/bpe:apply-review` is outside that path: it asks once before editing, edits `spec.md` in place, and runs `check-artifacts.py` on it afterwards, because the review file already holds each change the user approved. [D-0099]
- Scratch files and JSON inputs go to a `mktemp` path outside the repo, so they never show as untracked files.
- `commit-msg.md`, `goal.md`, `.ai-sessions/retro/`, `.ai-sessions/decisions-pending.md`, and `.claude/*.local.md` are gitignored working files and are never staged.
- Timestamps in `.ai-sessions/` filenames come from `date +%Y%m%d-%H%M`, and the newest file is found by sorting filenames, not by modification time.
- Interactive skills ask one question at a time.
- Outside the goal loop no skill commits, stages, or pushes; inside it only the executor's finalize mode does, with exactly one signed commit per batch and no amend, fixup, or `--no-verify`.
- Nothing runs autonomously on `main` or `master`.
- The spec's fences (`## Invariants`, `## Non-goals`, and `**Deferred:**`) bind the plan writer, the executor's self-check, and the validators, and a violation is reported, never worked around.
- A subagent never asks the user a question and never runs `/clear` or `/compact`, and it ends its turn with its report block and nothing after it.
- Only `commit-message`, `review`, `session-summary`, and `wtf-wid` can be started by the model; every other skill carries `disable-model-invocation: true` and is started by the user.

### Spec Authoring

- `/bpe:brainstorm <idea>` takes no flags.
  It runs in new-spec mode when no `spec.md` exists at the repo root and in merge mode when one does.
  There is no overwrite flag; to start over, the user deletes or moves `spec.md` first.
- `/bpe:retrofit [--replace | --resync]` writes a spec for an existing project from the repo's own state.
  With no `spec.md` it runs in new-spec mode.
  With a `spec.md` and no flag it refuses, names both flags, and stops.
  `--replace` runs new-spec mode and replaces the file under the write rule below, and its vendoring writes follow the spec write; `--resync` reconciles the existing spec to the code in place.
- Both skills, and `/bpe:plan`, can only be started by the user (`disable-model-invocation: true`), and all three carry no `model:` line and run on the session's model. [D-0063]
- Both ask one question at a time.
  Before the main Q&A, the blindspot pass asks one starting-context question, then offers 3 to 5 unknown-unknowns framed as "you may want to consider".
  The answer is written verbatim, never paraphrased, under `## Starting context`.
  Merge mode skips the blindspot pass unless the user says their context changed.
- Both write the nine sections in the order "Spec Section Order (spec.md)" defines: Starting context, Project overview, Invariants, Available tooling, Roadmap / phase log, Goals, Non-goals, Component boundaries, Success criteria.
  `## Project overview` carries the mission; there is no separate mission section.
- After the Q&A, the constraints pass builds Invariants candidates from the negation of each stated tech choice plus every stated non-negotiable.
  Retrofit builds them from the repo instead: the manifests give the tech stack, a lockfile makes `- deps: frozen` a candidate, and the main source directories make `- paths: <dir>/**` a candidate.
- `## Invariants` is one bullet per rule.
  The checkable vocabulary is exactly `- deps: frozen` and `- paths: <glob>[, <glob>]`; every other bullet is prose a reader judges.
- The adjacency pass lists 3 to 5 neighbor features per goal that an agent would add unasked, and proposes a bucket for each: never (`## Non-goals`), not now (`**Deferred:**`), or now (`## Goals`).
  The default bucket is not now.
- Tool discovery lists candidate MCPs (via `ToolSearch` with a domain query) and skills (from the session list).
- Every pending decision goes to the user in one question with four parts, each with a proposed default: tools, Invariants, the scope sort, and vendoring.
  The vendoring part is left out when the repo is private or nothing is vendorable.
  When the stack matches none of `pyproject.toml`, `package.json`, `Cargo.toml`, or `go.mod`, the same question also asks for the verification command.
- `## Available tooling` holds one intro sentence, then `**MCPs:**`, `**Skills:**`, an optional `**Verification command:** <command>` line, the optional `**Quick command:**` and `**Full command paths:**` lines, and `**Notes:**`, in that order.
  Empty lists are valid, and the section is always written.
  When no validators apply, both lists are empty and Notes reads "No domain validators apply for this project. /bpe:plan will declare "**Tools:** none" for every section."
- `## Roadmap / phase log` at creation: `**Shipped:**` reads `- none yet`, or for retrofit holds one line per existing `.ai-sessions/<slug>/` archive.
  `**Upcoming:**` names the items that `Planned (ITEM):` sentences refer to.
  `**Deferred:**` holds `- <item>: <reason or trigger>` lines, or `- none`.
- A new spec's `## Goals` opens with the lead paragraph, the `### Feature Status` table, and `### Rules Every Feature Follows`, then has one `### <Feature>` entry per feature.
  Behavior not built yet carries a `Planned (ITEM):` sentence tied to an `**Upcoming:**` item.
- Brainstorm does not save a spec with open questions, "TBD", "TODO", or "decide later" sections.
  A "you decide" answer is recorded as a decided requirement with a one-line rationale.
  The only carry-forward allowed is a `Decision: <decision> (confirm at review)` line, and a value nobody can know yet is written as an explicit assumption with a chosen default.
- Merge mode reads the whole spec and scopes the Q&A, constraints, adjacency, and tool passes to the change.
  Existing Invariants, Non-goals, and Deferred entries are inputs, not questions.
  A Deferred item the change takes on moves into Goals, and a retired goal moves to Deferred or Non-goals by the user's call.
- On a spec with a Feature Status table, merge mode edits the entry of each feature the change touches and adds an entry and a table row for a new feature.
  It marks every new or changed behavior with a `Planned (ITEM):` sentence and adds that item to `**Upcoming:**` in the same run.
  It adds no heading named for a phase, release, or issue, and it rewrites superseded text in place, never appending amendments.
- On a spec without the table, merge mode puts new goals into `## Goals` in place with no markers and suggests `/bpe:retrofit --resync`.
- Saving: every mode writes the spec as `spec.md` inside a scratch directory and runs `check-artifacts.py` on it there. [D-0064]
  New-spec mode with no existing spec shows no diff and moves the file into place as soon as the check passes.
  Merge mode, resync, and `/bpe:retrofit --replace` move it into place under the write rule below.
  A hard failure is fixed before the spec is written; warnings are listed with the summary of what changed.
- Retrofit reads the repo before asking: `ls`, README.md, CLAUDE.md, the manifests, top-level module docstrings, the docs directory, the changelog or tags, and the public API.
  Its shortened Q&A covers the project goal, what exists against what is planned, tooling, and out of scope, skipping any topic the repo already answers.
  It builds Goals in stages: the Feature Status table is confirmed first, then the entries in groups of related features.
- Resync compares the spec's H2 headings with the canonical order and checks each Goals entry, each `Planned (ITEM):` sentence, and each `Known gap:` against the code, the docs, and the changelog.
  It asks only about contradictions and does not rerun the blindspot pass or the full Q&A.
  The exception is a phase-shaped spec, where it reopens the shortened Q&A only for the gaps the old file cannot answer.
  Resync reports the spec's size and, past 128 KB, offers to move the longest entries' detail into linked files.
  It never touches `plan.md` or `todo.md`.
- Resync's structure migration maps old sections onto the canonical nine and never drops content silently.
  Dated addenda, work packages, and research notes move to `.ai-sessions/<slug>/` or `.ai-sessions/research/`, with one confirmation per section, and nothing moves until the spec is written.
  A missing `## Starting context` is asked for and recorded under a lead line, `Recorded YYYY-MM-DD, when <occasion>, in answer to "<the question>":`, followed by the answer verbatim.
  A spec with no table, or with phase-, release-, or issue-named Goals subsections, gets an offer to rebuild Goals into entries.
- Vendoring runs only for a shared repo: `gh repo view` reports `isPrivate` false, or, without `gh`, the repo has a LICENSE plus a remote on a public host.
  A public remote with no LICENSE, or a LICENSE with a private remote, is put to the user instead of decided.
  On a private repo nothing is written, and `## Invariants` names the governing skill in one line.
- Vendoring copies a source's "Hard Rules" block (matched case-insensitively) verbatim to `.claude/rules/vendored/<domain>.md` with `paths:` frontmatter, and adds one Invariants pointer bullet per file.
  A source with no such block gets a must/never extract that the user sees before it is written.
  Craft rules for an artifact class the project produces are always vendored, doc-hygiene rules only when prose docs are a primary artifact, and personal-identity rules never.
  A source marked `never vendored` is never proposed.
- Vendoring merges `"claudeMdExcludes": ["**/.claude/rules/vendored/**"]` into `.claude/settings.local.json`, keeps existing keys, makes sure that file is gitignored, and tells the user the exclusion is per machine.
  Resync refreshes each vendored file by showing a `diff -u` against the current source and replaces only the files the user confirms.
  A file whose source is gone is reported, not deleted.
- `bpe:cheap-research` is dispatched only when the user asks for external tool suggestions, and only confirmed entries reach the spec.
- `**Upcoming:**` holds only items that are specified: every item there has at least one `Planned (ITEM):` sentence in Goals, and `/bpe:plan` can take any of them.
  Work the user names for later with no sentences yet goes in `**Deferred:**` with its reason or trigger, and a later merge-mode brainstorm moves it to `**Upcoming:**` when it writes the sentences.
- The skills that read a spec route it by what the checker says and by the table ("Spec routes" in `session-management.md`).
  A 0.7-layout spec with no Feature Status table and no legacy line fails the checker, and `/bpe:brainstorm` in merge mode, `/bpe:plan`, and `/bpe:gh-issue` print the failure lines, name `/bpe:retrofit --resync`, and stop; `/bpe:init` stops the same way on a spec that already fails.
  The table decides planning and the fold-in, and the legacy line only softens the checker: a spec with the table is planned by Upcoming item and folded in, legacy line or not.
  A spec without the table that passes (a legacy spec, or a pre-0.7 spec) gets the earlier merge behavior, new goals written into Goals in place with no markers, and a suggestion to resync.
- `/bpe:retrofit --resync`, on a spec that fails the checker, shows the failure lines and offers two repairs: rebuild Goals into entries and add the missing sections, or add the legacy line.
  The legacy repair also restores the canonical section order when `spec-section-order` is among the failures, since that rule stays hard under the line, and a rebuild into entries removes the legacy line in the same diff.
  The legacy line is added only on the user's choice, through the same scratch and check path, and no other skill ever adds it.
- `/bpe:brainstorm` and `/bpe:retrofit` never write the legacy line into a spec they create.
- Known gap: the Vendoring procedure, the recording of decisions, and the tool discovery pass with its single confirm are defined in `bpe/skills/brainstorm/SKILL.md`, and `/bpe:retrofit` points at that skill file, where the Invariants ask for a reference under `bpe/references/`; no issue tracks it yet. [D-0062] [D-0066]

- `/bpe:brainstorm`, and the Q&A of `/bpe:retrofit`, record each answer the user gives, when it is given, in `.ai-sessions/decisions-pending.md`, a gitignored working file, and move the entries into `.ai-sessions/decisions.md`, a committed file that is only ever appended to, in the same step that writes the spec. [D-0008] [D-0014]
  In new-spec mode there is no diff to confirm, so that step runs as soon as the scratch check passes.
  So the committed file never holds an id the spec does not settle: a session that is abandoned, or whose diff is declined, leaves only the pending file, and the next run offers to resume from it or discard it.
  The skill adds `.ai-sessions/decisions-pending.md` to `.gitignore` when the line is missing, and says so.
  An entry is a line `- D-NNNN (YYYY-MM-DD): <the question as asked>`, then an indented `Answer: <the answer as given>` line, which an answer of several lines continues on further indented lines, then at most one indented `Supersedes: D-NNNN[, D-NNNN]` or `Withdraws: D-NNNN[, D-NNNN]` line.
  Ids are four digits, count up by one from `D-0001`, and are never reused; a pending entry carries the id it will keep, and `session-management.md` owns the format.
  Each part of the single confirm is one decision, the idea the user gave as the skill's argument is one decision, and a "you decide" answer is recorded with the choice that was made.
- The spec sentence that states a decision ends with its id in square brackets, a sentence may carry several ids, and a decision that leaves the spec unchanged is cited on the sentence it confirmed. [D-0008]
  The spec a skill saves cites every id the session added that no later entry supersedes or withdraws.
  The fold-in, resync, and merge mode keep the tags on the sentences they rewrite.
  When a rewrite drops a decision, the summary names the id, and in the step that writes the spec the skill appends an entry with a `Withdraws:` line and the reason; that entry settles the id and needs no tag itself. [D-0014]
  The plan fold-in stops instead, and tells the user to resume or discard the pending session, when `.ai-sessions/decisions-pending.md` exists and a tagged decision would be dropped.
- This repo's `.ai-sessions/decisions.md` starts with the eighteen decisions of the brainstorm of 2026-12-12, its review on 2026-12-13, and the owner's rulings during and after the run, `D-0001` to `D-0018`, written by hand because the 0.7.9 skill records none; decisions from earlier releases are not backfilled. [D-0009]

- `/bpe:retrofit --resync` reports the records an older repo still carries, in three groups with a file count and total size each: tracked `.ai-sessions/session-*.md` files, the `plan.md` and `todo.md` copies inside `.ai-sessions/<slug>/` archives, and tracked `.ai-sessions/lessons.md` and `.ai-sessions/lessons-pruned.md`. [D-0024] [D-0029] [D-0061] [D-0072]
  It asks its one question when any of the three groups has a file, and on a yes removes all three with `git rm`, so the removal is staged and can be recovered from history. [D-0072]
  The first two groups are matched with `:(glob)` pathspecs that exclude `research/`, `handoffs/`, and `retro/`, so a `plan.md` in one of those directories is never removed, and the third matches only the two top-level lesson files.
  An untracked `lessons.md` or `lessons-pruned.md` is never removed: the report gives it one line saying it is left alone because git does not track it, and resync prints that line even when no group has a file. [D-0071]
  A leftover `implementation-notes.md` gets one line in the report too, and is left alone.
  It leaves every `accomplishment.md` and `spec-package.md`, `research/`, `handoffs/`, `retro/`, and `decisions.md` alone, it commits nothing (the removal is staged for the user), and with no file in any group and no untracked lesson file it prints nothing about records.
  The report comes after the spec diff is settled, so a declined spec diff does not skip it.

- `## Available tooling` takes two optional lines after `**Verification command:**` and before `**Notes:**`: `**Quick command:** <command>`, which holds one command, and `**Full command paths:** <glob>[, <glob>]`; a spec has both lines or neither. [D-0035]
  `**Verification command:**` stays the full command, and `session-management.md` owns the format of all three lines.
  `/bpe:brainstorm` adds one part to its single question, proposing a quick command and the globs, only when the user said during the Q&A that the full check is slow. [D-0041]
  `/bpe:retrofit`, in new-spec mode and in resync, adds the same part when the repo shows a slow full check: a version matrix, or browser or end-to-end tests. [D-0041]
  Both skills write the two lines only on the user's answer, and `/bpe:init` does not offer them. [D-0041]
  Each also proposes the full command when no `**Verification command:**` line is being recorded, and writes that line with the other two.
  Resync offers the two lines only when the spec has neither.

- Merge-mode `/bpe:brainstorm`, on a spec with a Feature Status table, runs a drift check before the Q&A: it names the Goals entries the idea touches, shows the user that list to correct, and dispatches `bpe:claim-checker` in `mode=spec` on those entries plus each `## Invariants` bullet and each `### Rules Every Feature Follows` bullet the change leans on. [D-0048] [D-0052]
  The drift check has no flag and is never skipped on such a spec, and it does not run on a spec with no table. [D-0056] [D-0060] [D-0114]
  An entry the Q&A pulls in later is checked by one more dispatch before the spec is written, and the rest of the spec is left to `/bpe:retrofit --resync`. [D-0048]
- Each mismatch the checker reports is put to the user before the Q&A, one at a time, with its evidence (the file and line, or the command and what it printed), and the user says which side is right. [D-0049]
  When the spec is wrong, the entry is corrected in the run's diff as current behavior, with no `Planned` prefix. [D-0049]
  When the code is wrong, the entry gets a `Known gap:` sentence that names the issue the user gives or says that no issue tracks it yet, or a `Planned (ITEM):` sentence when the user folds the fix into the change. [D-0049]
  Each of those answers is recorded as a decision, the Q&A builds on the corrected entries, and no mismatch sends the user to resync. [D-0049]
  A claim the checker could not verify is listed for the user and changes nothing in the spec unless the user says so.
- The comparison of a Goals entry against the code is stated once, in `bpe/references/claim-check-protocol.md`, and `/bpe:retrofit --resync`, the brainstorm drift check, and the checker's `mode=spec` all point at it instead of restating it. [D-0052] [D-0060]
  Resync still runs that comparison in its own session, over every entry, and dispatches no checker.
- A skill that edits an existing `spec.md` writes a scratch copy and checks it, and on exit 0 moves it into place with no question when git holds the version being replaced (`git status --porcelain --ignored -- spec.md` exits 0 and prints nothing, so `spec.md` is tracked, not ignored, and has no uncommitted changes); otherwise it shows `diff -u` and asks one yes/no. [D-0101] [D-0104] [D-0107]
  "## Writing spec.md" in `bpe/references/session-management.md` is the one statement of the rule, and the plan skill's two spec writes and the `/bpe:init` write follow it too.
  This covers merge-mode `/bpe:brainstorm`, `/bpe:retrofit --resync` and `--replace`, the `/bpe:gh-issue` plan route, and the archive fold-in of `/bpe:plan`. [D-0107]
  The pending decisions, and any entry with a `Withdraws:` line, are appended to `.ai-sessions/decisions.md` in the step that moves the spec. [D-0107]
  The skill then prints what changed and recommends `/bpe:review spec`, and never starts it. [D-0101] [D-0107]
  Four things still wait for a yes: resync's removal of old records, resync moving an addendum section, each vendored-file refresh, and adding the legacy line. [D-0107]

### Planning

- `/bpe:plan [--archive [--regen] | --regen] [--no-discover]` reads `spec.md` and writes `plan.md` and `todo.md` at the repo root.
- Flag handling runs first.
  With no `plan.md`, the skill plans, and `--archive` and `--regen` do nothing.
  With a `plan.md` and neither flag, it refuses with the file's last-modified date and its `N/M items checked` count (or "no todo.md") and names the three flag forms.
  `--archive` retires the plan and stops, `--archive --regen` retires it and then plans, and `--regen` discards `plan.md` and `todo.md` and plans.
  When a notes file exists, `--regen` first lists its entries and asks once: a yes deletes the notes file with the plan, and a no stops and deletes nothing. [D-0034]
- What it plans, on a spec whose Goals has a Feature Status table: the `Planned (ITEM):` sentences of the `**Upcoming:**` item named in the arguments or by the user, across every entry that carries them.
  Everything else in Goals is treated as built and out of scope.
  With no item named, it lists the items that have Planned sentences and asks, taking the only one when only one has them.
  When nothing is marked Planned, or the named item has none, it stops, writes no plan, and points at `/bpe:brainstorm` merge mode.
- On a spec without the table, it plans the section or package the user names and prints one line suggesting `/bpe:retrofit --resync`.
- No step may break an `## Invariants` rule or implement anything in `## Non-goals` or `**Deferred:**`.
  When the goals cannot be planned inside those fences, the skill stops and says so; the fix is a spec change, not an exception in the plan.
- `plan.md` holds a header that names the `**Upcoming:**` item it builds (when the spec has the table), a Current Status section, the steps, Implementation Guidelines, and Success Metrics.
- Steps sit under `## ` section headings as `### Step N: <title>`, numbered from 1 within each section.
  Each step is a numbered list of executor instructions in a `text` code block, with exact file paths and, for test phases, named test scenarios.
- The Feature template is the default: RED, document, GREEN, integration RED, GREEN wiring, REFACTOR, docs, verify.
  Its title carries no marker, and its tests cover application logic only, never framework, library, or language behavior.
- The Task template is for wiring, renames, config, dependencies, docs, scaffolding, and refactors with no behavior change.
  Its title ends in ` (task)`, and its sub-steps are Scope, Tooling, Do the work, Verify, and Document.
  When in doubt, the step is a Feature.
- Tool discovery Pass 1 reads `## Available tooling`.
  Pass 2 dispatches `bpe:cheap-research` for marketplace skills and public plugins, on by default.
  `--no-discover` skips Pass 2, and so does an already populated `## External tool candidates` section, whose cached list is reused.
- Pass 2 results go into `spec.md` under `## External tool candidates`, created directly after `## Available tooling`, one `<name> :: <note> :: <source>` line each.
  The write takes the scratch and check path and the write rule of Spec Authoring; on a no to a shown diff, the candidates are used for that run only.
  A `no relevant results` return caches nothing.
  A returned entry goes into a Tools block only when it plausibly applies to that section, and the skill never adds a tool name the agent did not cite.
- Each section declares a `**Tools:**` block immediately under its heading, with the sub-fields `Skills`, `MCPs`, and `Linters`, each comma-separated and a literal `none` when empty.
  `Linters` entries are shell commands that the executor runs in its self-check and the validator runs verbatim in review.
- `**Tools:** none` turns off the per-batch validator for that section.
  The project pool (`## Available tooling` plus cached candidates) is the default, a section block narrows it, and a step block under `### Step N:` replaces the section block for that step.
  An empty pool, or a spec with no `## Available tooling`, gives every section `**Tools:** none` with no prompt to the user.
- New plans never write the legacy `**Validator consults:**` block.
  Outside `/bpe:goal` the validator reads that block as Skills and MCPs with no Linters.
- Each section has a `**Batch:** <name>` line after its Tools block, with a kebab-case name that is unique in the plan.
  `**Batch:** single` keeps the per-step loop.
  A split section uses `<name>-a`, `<name>-b`, and so on, on per-step Batch lines under the step headings, and a per-step line overrides the section line.
- Batch defaults: one section per batch.
  A section with more than 4 steps, or more than about 400 changed lines, is split.
  A section is `single` when its steps need a human check between them or touch files a running loop depends on.
  A batched section declares Tools at section level only.
- `todo.md` is never written by hand.
  The skill renders it with `render-artifact.py todo --output todo.md`, never with a shell redirect, then runs `check-artifacts.py plan.md todo.md` and repairs `plan.md` until it exits 0, re-rendering after each repair.
- Archive routine, used by `--archive`: the skill proposes a 2-3 word kebab-case slug (`init` or `v1` when nothing sharper fits), and nothing changes until the user confirms it.
- The routine appends `- <slug>: <one-line summary>` to `**Shipped:**`, replacing `- none yet`, only when every top-level todo item is checked.
  Otherwise it writes nothing to the spec and reports "Not added to Shipped: <N> of <M> items checked."
  A spec with no `## Roadmap / phase log` is skipped with a message, and the section is not added.
- The fold-in runs for any plan on a spec whose Goals has the table. [D-0115]
  For a converged plan it removes the item's `Planned (ITEM):` prefixes, corrects the entries to what was built, updates the Feature Status row, removes the item from `**Upcoming:**`, and updates any `Known gap:` the item covered.
  It writes the spec under the write rule of Spec Authoring; on a declined diff of a spec with uncommitted changes it tells the user Goals still carries the Planned sentences.
- Known gap: a step's RED phase lists test scenarios the plan writer chooses, and nothing ties them to a checked list of acceptance cases taken from the spec, tracked in #68 (deferred).
- `plan` carries no `model:` line and runs on the session's model.
- `/bpe:plan` runs `check-artifacts.py` on `spec.md` before it reads Goals and stops on exit 1, printing the failure lines and naming `/bpe:retrofit --resync` as the fix.
  On a spec without the table that passes (a legacy spec, or a pre-0.7 spec) it plans the section or package the user names and suggests a resync.

- The Archive routine writes no archive directory and no `accomplishment.md`. [D-0026]
  It asks for the slug, appends `- <slug>: <one-line summary>` to `**Shipped:**` for a converged plan, runs the fold-in, and then deletes `plan.md`, `todo.md`, and `.ai-sessions/notes.md`.
  Nothing is deleted before the spec is written, and a declined diff leaves all three files in place.
  The archives that exist keep their `accomplishment.md` and `spec-package.md`, because this spec cites them and they hold the decisions made before `decisions.md` existed.
- The fold-in reads `.ai-sessions/notes.md` when it exists and drains it into the spec. [D-0024] [D-0025]
  Each deviation corrects the Goals entry it concerns.
  Each owner item becomes a `Known gap:` sentence in its entry, a `**Deferred:**` line, or is dropped, by the user's call, and the skill proposes one of the three for each.
  The skill lists every notes entry with where it went, so no entry is lost between the file and the spec.
  A plan that did not converge gets no `**Shipped:**` line and keeps its `Planned (ITEM):` prefixes, and its notes entries still go through the same spec write before the files are deleted.
  On a spec with no Feature Status table the fold-in is skipped, so the skill lists every notes entry and deletes the notes file only on an explicit yes after that list.
  A declined slug, a fold-in stopped on a pending decisions file, and a declined diff end the routine and the skill, even with `--regen`, and delete nothing.
- The end-of-goal archive prompt leaves `/bpe:session-summary`: the orchestrator's closing message names `/bpe:plan --archive` as the next step, after the `Needs you` list, and asks nothing.

- `/bpe:plan` drafts `plan.md` in a scratch directory and runs a claims pass on the draft before anything is written to the repo root. [D-0058] [D-0060]
  The pass has no flag and runs on every plan, on a spec with or without the Feature Status table. [D-0056]
- A claim is a sentence in a step that states how existing code behaves, that something exists (a path, a function, a flag, a heading), or what a change leaves untouched.
  A claim about code that an earlier step of the same plan creates is checked against that step's text.
- The pass names three kinds of plan error: a false claim about existing code, a change that reaches files the step does not name, and an instruction that breaks a rule of the section it edits. [D-0046]
- While drafting, the skill greps the old wording of each contract a step changes and names every file that holds it in that step, and it reads a section's own rules before a step says what to add to that section or leave out of it. [D-0060]
- The skill then dispatches `bpe:claim-checker` in `mode=plan`, cold, with the path of the scratch draft and none of the drafter's reasoning. [D-0051]
- The rounds are review, one confirm, then the user: pass 1 checks every step, the skill rewrites each step a `block` names, and it sends the same agent only the rewritten steps for one confirm pass, so a plan takes two checker dispatches at most and never loops on its own. [D-0055]
  The confirm dispatch carries `Mode: plan` and `Draft:` again beside `Iteration: 2`, `Rewritten steps:`, and `Previous findings:`, so a cold fallback can run from it.
  A claim that is still false after the confirm pass is shown to the user with its evidence, one at a time, before `plan.md` is written, and the user corrects the step or it gets the check-first sub-step. [D-0055]
- A claim the checker could not verify is put to the user, one at a time, before `plan.md` is written; the user settles it, or says they cannot, and then the step gets a first sub-step that reads `Check first: <claim>`. [D-0047] [D-0060]
  A `Check first:` sub-step tells the executor to verify the claim before any edit, to build against what the code does when the claim is false, and to record a deviation in the notes file. [D-0047] [D-0060]
- When a false claim traces to `spec.md` (a built sentence in an entry the plan builds on, or a `Planned (ITEM):` sentence that assumes something untrue about existing code), the skill shows the user the sentence and the evidence, and on a yes corrects the spec under the write rule of Spec Authoring and finishes the plan from the corrected text. [D-0050]
  A correction that would change what the item is meant to build, and not only a fact about existing code, stops the skill, writes no `plan.md`, and names `/bpe:brainstorm`. [D-0050]
  A no to the correction stops the skill the same way, because it says the code may be the wrong side.
- After the pass the draft is moved to the repo root, and `todo.md` is rendered and both files are checked as before.
  The closing message says how many steps were checked, how many claims were found false and fixed, and how many steps carry a `Check first:` sub-step; `plan.md` records nothing about the pass beyond those sub-steps.
- Planned (0.7.16 grounded plans): `/bpe:plan` reads the output of `check-artifacts.py spec.md --slice "<item>"` in place of the whole spec, and the skill file holds no `@spec.md` load. [D-0123]
  Planned (0.7.16 grounded plans): On a spec with no Feature Status table it calls `--slice` with no item and reads the section or package the user names by line range.
- Planned (0.7.16 grounded plans): Before drafting, the skill outlines the plan's sections from the slice (a heading and the Planned sentences each section covers) and dispatches one `bpe:code-reader` per section, all at once, with one `goal-state.py tree` before the group and one after. [D-0121] [D-0127]
  Planned (0.7.16 grounded plans): Every section gets a reader, a section that only creates new files included. [D-0131]
  Planned (0.7.16 grounded plans): Each reader writes its quotes to an evidence file in the plan's scratch directory and returns the path and a count, and the skill reads one section's evidence file, drafts that section, and then moves to the next. [D-0126]
  Planned (0.7.16 grounded plans): A reader that fails, or returns no evidence file, is dispatched again once, and a second failure stops the skill with nothing written. [D-0135]
- Planned (0.7.16 grounded plans): A sentence in a step that states how existing code behaves carries the `path:line` its quote came from; a claim that says "only", "every", "the one", "no other", or "nowhere" carries the command that proves it and its hit count; and a claim with no quote behind it becomes a `Check first:` sub-step or is left out. [D-0133]
  Planned (0.7.16 grounded plans): CLAUDE.md, the spec, a list of names, and a read from earlier in the session are not evidence. [D-0133]
  Planned (0.7.16 grounded plans): A cited line number is where the code was when the plan was written, and the symbol name stays the executor's handle.
- Planned (0.7.16 grounded plans): When drafting or a rewrite needs a quote the evidence file lacks, the skill sends that section's reader a follow-up (SendMessage, or a cold dispatch on a SendMessage error), the reader appends to the evidence file, and the skill itself reads source only for a lookup of a few lines. [D-0128]
  Planned (0.7.16 grounded plans): A step a `block` names is rewritten only from quotes of the code at the finding and of whatever the new approach leans on, and the rewrite carries evidence like any drafted step. [D-0128]
- Planned (0.7.16 grounded plans): The rounds are review, confirm, confirm: a plan takes three checker dispatches at most, each confirm covers only the steps rewritten since the pass before it, and the checker stays one agent per pass. [D-0120]
  Planned (0.7.16 grounded plans): A claim still false after the last confirm gets the corrected sentence from the finding's evidence and a `Check first:` sub-step and is listed in the closing message, and the user is asked only when the correction changes what the step builds. [D-0120]
- Planned (0.7.16 grounded plans): A `Check first:` sub-step is written as `0.` above sub-step 1, so the template's numbered sub-steps keep their numbers. [D-0135]
- Planned (0.7.16 grounded plans): When a reader's quote or a checker's finding contradicts a sentence in a CLAUDE.md (the root file or one in a subdirectory), `/bpe:plan` rewrites the sentence to what the code does, with no question when git holds the file and after one yes/no on the shown change when it does not, and names each rewritten sentence with its evidence in the closing message. [D-0124] [D-0129] [D-0130]
- After the fold-in is built in the scratch spec and before the spec is written, `/bpe:plan --archive` dispatches `bpe:claim-checker` in `mode=spec` on the scratch spec, for a converged plan and for one that did not converge, and no flag skips it. [D-0094] [D-0098] [D-0100]
  The entries it names are those that held the item's `Planned (ITEM):` sentences or took a deviation, plus each entry whose Feature Status row names, in its Docs or Code cell, a file the branch changed or a directory above one; the changed files are those of `git diff --name-only` against `goal-state.py base`, and with no base only the first group is checked. [D-0096] [D-0100]
  Each mismatch is put to the user as one question with its evidence: on "spec wrong" the sentence is rewritten in the scratch spec, on "code wrong" the entry gets a `Known gap:` sentence, and nothing is rewritten without its own yes; each sentence the checker could not verify is listed. [D-0097]
  For a plan that did not converge, a `Planned (ITEM):` sentence the code has already built is reported as built. [D-0098]
  The skill compares the tree id before and after the dispatch, and a checker that fails twice stops the archive with nothing written and nothing deleted. [D-0100]
  The fold-in rewrites each sentence the item's behavior replaces, and never leaves the old sentence beside the new one. [D-0100]
  Wording tests cover the archive check, and no eval measures it. [D-0100]
- The archive shows no diff to confirm: after its questions it writes the spec, deletes `plan.md`, `todo.md`, and `.ai-sessions/notes.md`, and recommends `/bpe:review spec`. [D-0103]
- Planned (0.7.16 grounded plans): The archive check also covers CLAUDE.md: the checker compares the paragraphs of each CLAUDE.md that name a file the branch changed or a directory above one, and the skill rewrites each sentence the code contradicts under the same rule as the plan-time fix and lists it. [D-0124] [D-0130]
- Planned (0.7.16 grounded plans): `session-management.md` says, under Plan Archives and in its Roadmap section, that the notes entries are listed beside the change summary and go through the spec write, and no sentence there says the fold-in waits for a confirmation. [D-0116]
  It refuses before any question when `plan.md`, `todo.md`, or the notes file has uncommitted changes, because git could not bring those back, and a `spec.md` with uncommitted changes still gets the diff and one yes/no. [D-0103] [D-0104]

### Artifact Checks and Rendering

- `check-artifacts.py [--hard-only] PATH [PATH ...]` checks `plan.md`, `todo.md`, and `spec.md` files and prints one `path:line: rule: message` line per problem.
  It exits 0 when there is no hard failure (warnings may print), 1 when there is at least one, and 2 for bad arguments.
- The artifact type comes from the filename, so a scratch copy must keep its real name.
  Any other filename fails with `artifact-type`, a path that does not exist fails with `artifact-missing`, and a file that cannot be read as UTF-8 text fails with `artifact-unreadable`.
- plan.md rules, all hard: `plan-step-heading` (a step heading is not `### Step N: <title>` with an optional ` (task)`), `plan-step-order` (numbers skip or repeat within a section), `plan-step-duplicate-title` (two steps in one section share a title, with ` (task)` not counted, so they would share one todo mark), `plan-tools-missing` (no section-level `**Tools:**` line before the first step), and `plan-batch-missing` (no section-level `**Batch:**` line and not every step has its own).
  A plan section is a `## ` heading with at least one step under it, and lines inside code fences are never read as headings.
  A legacy `**Validator consults:**` plan fails `plan-tools-missing`.
- todo.md rules, all hard: `todo-checkbox` (a top-level item is not `- [ ] ` or `- [x] `) and `todo-plan-mismatch` (items differ from the plan's steps, compared in order by section heading and `Step N: <title>`, with ` (task)` dropped).
  The todo is compared against the `plan.md` in its own directory, parsed silently when it was not also given.
  Only the first mismatch is reported, and none is reported while a checkbox failure stands.
- `--hard-only` prints only the hard failures and leaves the exit code unchanged; the artifact-check hook uses it.
- spec.md rules: a spec with neither `## Invariants` nor `## Roadmap / phase log` is pre-0.7 and gets only the `spec-pre-0.7` warning, and the legacy line means nothing there.
  A 0.7-layout spec is strict unless it carries the legacy line, `<!-- bpe-spec: legacy -->`, alone on a line before the first `## ` heading and outside a code fence.
  On a strict spec every rule below but `goals-phase-heading` is a hard failure.
  On a legacy spec the same rules print as warnings, one `spec-legacy` warning is added at the line that holds the legacy line (also when nothing else is wrong), and only `spec-section-order` stays hard.
- Section rules: `spec-section-order` fires when the canonical sections that are present appear out of order (other `## ` headings are ignored), and `spec-section-missing` fires once for each of the nine canonical sections that is absent, at line 1, naming the section.
- Goals shape rules: `goals-status-table` (no `### Feature Status` table), `goals-status-columns` (the header is not exactly Feature, State, Open Work, Docs, Code), and `goals-marker` (a Planned marker's item name is missing or contains parentheses, or a gap marker lacks its colon).
  `goals-phase-heading` (a `###` heading under Goals matches a version number, `#<n>`, "phase", or "release") stays a warning on every spec, because a feature can be named "Release Notes".
- The checker reads four things from a strict spec and compares them by exact string.
  The Upcoming items are the top-level bullets (`- `, `* `, or `+ `) between the `**Upcoming:**` line and the next `**<Label>:**` line or `## ` heading; an item's name is the text before its first colon, trimmed, or the whole bullet when it has no colon; a single `none` bullet is an empty list.
  The Planned markers are every `Planned (ITEM):` in Goals that is outside a code fence and outside an inline code span, so a sentence that quotes the marker in backticks is not one; a span is any pair of backtick runs of equal length.
  The entries are the `### ` headings under Goals other than the two named exactly `### Feature Status` and `### Rules Every Feature Follows`; entries that share a heading share one row, which answers for the markers of all of them.
  The rows are the Feature Status table's body rows, keyed by the Feature cell.
- Cross-reference rules: `planned-unknown-item` fires at a Planned marker whose `ITEM` is not an Upcoming item's name.
  `upcoming-unplanned` fires at an Upcoming item that no Planned marker names, and its message says to write the sentences or move the item to `**Deferred:**`.
  `upcoming-item-name` fires at an Upcoming item whose name holds a backtick, a parenthesis, or a comma, because `Planned (ITEM):` and the Open Work list could not name it; such an item gets no `upcoming-unplanned`.
  `roadmap-upcoming-missing` fires at the `## Roadmap / phase log` heading when no line starts with `**Upcoming:**` exactly, so a list under a near-miss label is never passed over in silence.
  `status-row-no-entry` fires at a table row whose Feature cell matches no entry heading, and `entry-no-status-row` at an entry heading that matches no row.
  `status-open-work` fires at a row whose Open Work cell is not `none` alone or a comma-separated list in which each part is an Upcoming item's name or `#<n>`, and at a row whose entry holds a `Planned (X):` marker when the cell does not list `X`.
  A table with the wrong columns gets `goals-status-columns` only, and the row rules are skipped for it.
- A code fence opens on a run of three or more backticks or tildes and closes on a run of the same character, at least as long, alone on its line; a line that starts with a backtick run and holds another backtick later is an inline code span and not a fence.
  `render-artifact.py` reads fences the same way.
- `tests/fixtures/specs/phase-scoped/spec.md` has the shape that passed on 2026-11-30 (Goals as numbered phase sections, six Upcoming items, no table, no markers); a test asserts that it exits 1 and that the same file with the legacy line exits 0 with warnings.
  Other tests assert that this repo's own `spec.md` exits 0 with nothing printed, and that a spec built from the reference's own Goals example passes.
- The checker does not check Batch name shape or uniqueness, or Tools sub-field contents.
- `render-artifact.py {todo,goal,issue} [--plan PATH] [--output PATH]` fills the templates in `bpe/templates/` and writes to stdout or to `--output`.
  `--output` writes only after every input is read, so it can replace an input file.
  On bad input it prints the problem to stderr, exits 1, and writes nothing; bad arguments exit 2.
- `todo` reads the plan (`--plan`, default `plan.md`) and emits `# Todo: <title>` (the plan's H1 without its `Plan: ` prefix), one fixed intro line, then per section a `## ` heading and one `- [ ] Step N: <title>` line per step, with ` (task)` dropped.
  When a `todo.md` sits beside the plan, a step checked there under the same section heading and title stays `[x]`, and a step whose title or section heading changed comes out unchecked.
  A `todo.md` with no `## ` heading carries a check by title alone, only for a title that appears once in the plan.
  A plan with no steps exits 1.
- `goal` reads a JSON object with `condition`, `mode`, `test_cmd`, and `branch` and emits `goal.md`, with the plugin's absolute root filled in as the playbook path.
  A result over 4,000 characters prints its length, exits 1, and writes nothing.
- `issue` reads a JSON object with `title` and a `sections` map of heading to body and emits the title line, then each present section as a `## ` heading in the order of the numbered list in `bpe/references/issue-format.md`, read at run time.
  A missing required section, an unknown heading, an empty body, or a title that is not one non-empty line exits 1.
- Callers: `/bpe:brainstorm`, `/bpe:retrofit`, `/bpe:gh-issue`, and `/bpe:apply-review` check the spec or artifact they edit.
  `/bpe:plan` renders `todo.md` and checks `plan.md todo.md` and the fold-in spec, and renders nothing at the archive.
  `/bpe:goal` refuses a plan when `check-artifacts.py plan.md todo.md` exits 1 and renders `goal.md`.
  `/bpe:new-issue` renders the issue body.
  The `artifact-check` hook runs the checker on the three root artifacts (see Artifact Gate Hooks); every skill that edits an artifact keeps its own check on the scratch copy, because the hook never reads a scratch directory.

- `check-artifacts.py` takes `--decisions PATH` (default `.ai-sessions/decisions.md` in the spec's directory) and three rules that compare exact strings. [D-0008]
  They are hard on a strict spec and, under the legacy-line Invariant, warnings on a legacy one.
  `decision-uncited` fires once per id, at line 1 of the spec and naming the id, for each decision in the file that no tag in the spec cites and no later entry supersedes or withdraws; an entry that carries a `Withdraws:` line needs no citation.
  `decision-unknown` fires at a tag whose id is not in the file.
  `decisions-format` fires at a line of the decisions file that breaks its format: a line after the first entry that is neither an entry header nor indented, an entry header whose date is not a calendar date, an id that is not `D-` and four digits, an id that repeats or does not count up by one, a missing `Answer:` line, both link lines or more than one of either, or a `Supersedes:` or `Withdraws:` that names an id that is absent or not earlier.
  A decisions file that cannot be read as UTF-8 text is one `decisions-format` problem at its line 1.
  Lines before the first entry are free prose, and the checker never reads the pending file.
  A tag is `[D-NNNN]` outside a code fence and outside an inline code span, anywhere in the spec.
  With no decisions file all three are silent, so a spec that has none is untouched.
  A skill that checks a scratch copy of the spec passes `--decisions` after the spec path, with the repo's file or, when the run appends entries (brainstorm, retrofit, and the archive fold-in), with a scratch copy of it that holds them; the `artifact-check` hook's run reads the default path. [D-0117]
  This repo's `spec.md` passes with its decision ids, and a test asserts that it fails with `decision-uncited` when one tag is removed. [D-0009]

- `render-artifact.py` has no `accomplishment` kind, and `bpe/templates/` has no accomplishment template; the kinds are `todo`, `goal`, and `issue`. [D-0026] [D-0031]
- Planned (0.7.16 grounded plans): `check-artifacts.py spec.md --slice "<item>"` prints `## Invariants`, `## Available tooling`, `## External tool candidates`, the `**Deferred:**` list, `## Non-goals`, the Feature Status table, `### Rules Every Feature Follows`, and each Goals entry that carries a sentence planned for that item, and nothing else. [D-0123] [D-0135]
  Planned (0.7.16 grounded plans): It exits 1 and prints only the failure lines when the spec fails a hard check, and exits 1 when no entry carries a sentence planned for the named item.
  Planned (0.7.16 grounded plans): With `--slice` and an empty item it prints the same sections and no Goals entry.
  The removed kind exits 2 as a usage error.

- `tooling-quick-pair` is a hard rule on a strict spec and a warning on a legacy one: it fires at a `**Quick command:**` line with no `**Full command paths:**` line, at a `**Full command paths:**` line with no `**Quick command:**` line, and at either line whose value is empty. [D-0035] [D-0045]
  The checker reads the two lines only under `## Available tooling` and outside a code fence, and a spec with neither line gets nothing from the rule.

### External Research

- `bpe:cheap-research` is a subagent with the tools WebFetch, WebSearch, Read, Grep, and Glob, on the `sonnet` frontmatter model.
  It cannot write files, run commands, or dispatch agents.
- Input: one research question plus a return-shape spec (a JSON schema or a plain-text format).
  When the prompt bundles several questions, it answers the first and lists the rest as unanswered.
- Default return shape: a ranked plain-text list of at most 10 lines, `<name> :: <one-line relevance note> :: <source URL or path>`, most relevant first.
- Output holds at most one lead-in line and nothing after the shaped data.
  Every item cites a URL or a file path, and an uncited item is dropped.
  Conflicting sources are reported with both cited.
- An empty search returns exactly `no relevant results` plus one sentence naming what was searched.
  The same reply covers a question that could only be answered by modifying something or running code.
- It adds no recommendations or next steps, does not restate the question, and stops at diminishing returns.
- `/bpe:plan` dispatches it by default for tool discovery (Pass 2), skipped by `--no-discover` or a populated `## External tool candidates` cache.
  `/bpe:brainstorm` and `/bpe:retrofit` dispatch it only when the user asks for external tool suggestions.

### Interactive Execution

- `/bpe:execute-plan` takes no arguments, runs on the `sonnet` alias, and only the user can start it (`disable-model-invocation: true`).
- It works on exactly one item per run: the first unchecked item in `todo.md`.
- It never consumes a file in `.ai-sessions/handoffs/`.
  It tells the user that `/bpe:handoff continue` is the entry point for a leftover handoff.
- Before any work it invokes, through the Skill tool, every skill that matches the project's stack plus the `Skills` of the step's `**Tools:**` block.
  It then states "Invoked: <skill names>" or "No matching skill for this stack."
  A rules file that loaded automatically does not count as an invoked skill.
- It follows the plan step's numbered sub-steps exactly, in order, with the file paths, test scenarios, and approach they name.
  A Feature step runs RED, GREEN, REFACTOR; a Task step runs Scope, Tooling, Do, Verify, Document; one plan may mix the two.
- It asks the user when the task is unclear, and checks that tests and linting pass and that the program builds or runs.
- Before checking the item off, it checks the diff against the spec's fences: `## Invariants`, `## Non-goals`, and the `**Deferred:**` list, skipping any section the spec lacks.
  The changed set is `git diff HEAD --name-only` plus the untracked paths from `git status --short`.
  `- deps: frozen` forbids any change to a dependency manifest or lockfile; `- paths: <globs>` requires every changed file to match a glob; every other Invariants bullet is judged against the diff; the diff must not implement a Non-goals or Deferred entry.
- A fence violation stops the run: it names the fence and the files, leaves the todo item unchecked, and asks the user.
  It never works around a fence; the fix is a spec change or a plan change, and the user makes it.
- It updates the documentation the plan step names, checks the item off in `todo.md`, and asks whether the user wants anything else.
- It has no commit, push, or validator step; committing is the user's separate step.
- The step-executor's `implement` mode runs this same procedure inline, so a change to it changes autonomous runs too.
- `/bpe:execute-plan` does not check an item off while it knows of a defect in the step's work: it fixes the defect first, and when it cannot (a spec fence, a decision the plan does not settle) it stops, leaves the item unchecked, and tells the user what stands and why.

- At startup `/bpe:execute-plan` reads `plan.md`, `todo.md`, and `.ai-sessions/notes.md` when it exists, and no session summary. [D-0019] [D-0025]
  It reads the last five commit subjects for orientation only; nothing it must act on comes from the log.
- When a step departs from the plan, `/bpe:execute-plan` appends a deviation entry to `.ai-sessions/notes.md` before it checks the item off.
- When a step teaches something that would change how later work is done, `/bpe:execute-plan` proposes the edit to the file that acts on it and makes it only on a yes (see Session Records). [D-0028] [D-0072]

### Goal Loop

- `/bpe:goal [full | section <name> | step]` sets up an autonomous run; `full` is the default.
  It runs on the `sonnet` alias, only the user can start it, and it states the chosen mode before pre-flight.
- `full` runs every unchecked item in `todo.md`, then the final sweep.
  `section <name>` runs the items under one section (a top-level Markdown heading or a `<!-- section: <name> -->` comment), then the final sweep; later sections may stay unchecked.
  `step` runs only the next unchecked item and has no final sweep.
- Pre-flight refuses to run when any of these hold: the branch is `main` or `master`; `git status --short` is not empty; `plan.md` or `todo.md` is missing; `check-artifacts.py plan.md todo.md` exits 1; `commit-msg.md` or `goal.md` is not gitignored; no verification command resolves; step mode finds nothing unchecked; nothing is unchecked and the branch already holds an "Apply final sweep fixes" or "Record final sweep follow-ups" commit since the default branch; or, in full or section mode, `goal-state.py base` finds no default branch.
- A plan section with no `**Tools:**` line or no `**Batch:**` line, or with only the legacy `**Validator consults:**` block, fails `check-artifacts.py`, so `/bpe:goal` refuses that plan.
- Two pre-flight results are not refusals.
  With nothing unchecked in full or section mode and no sweep commit on the branch, the run goes straight to the final sweep.
  A declared MCP the session cannot load prints a warning naming the section and the MCP.
- Pre-flight never creates a branch, never edits `.gitignore`, and never fixes anything else for the user.
- The verification command resolves in three stages.
  First, the `**Verification command:**` line under spec.md's `## Available tooling`, used verbatim, so a project with a manifest can name another command. [D-0039]
  Then, by manifest: `pyproject.toml` gives `pytest -q`, `package.json` gives `npm test --silent`, `Cargo.toml` gives `cargo test --quiet`, and `go.mod` gives `go test ./...`.
  Then the user's answer.
- The completion condition requires: the scoped items are checked off, the verification command exits 0, `git status --short` is empty, and the commits are pushed to `origin/<branch>`.
  Full and section modes also require "the final sweep's last pass returned clean", so a sweep that ends clean after its fix rounds meets the clause.
  The clause names the last pass because on 2026-12-11 the `/goal` evaluator read an earlier wording as a clean first pass, which three sweeps in a row did not give.
  The "with no failing tests" clause is dropped when the command is not a test runner.
- `/bpe:goal` writes `goal.md` at the repo root and never runs it; the user runs `/goal @goal.md` (Claude Code v2.1.139 or later, auto mode recommended).
  It prints one line with the mode, test command, branch, and length out of 4000, and does not paste the file's contents.
- `goal.md` is rendered by `render-artifact.py goal` from a JSON object (`condition`, `mode`, `test_cmd`, `branch`) written to a temp file outside the repo.
  It holds the condition, an instruction to read the Orchestrator Playbook at its absolute plugin path, the sequential-dispatch rule, the one-commit-per-batch rule with finalize verification, the hard rules, the RESUME instruction, and a mode, test, and branch line.
  It is plain text with no leading `/goal `.
- `goal.md` is capped at 4,000 characters.
  Over the cap the renderer exits 1, prints the length, and writes nothing; only the condition may be shortened, never the template's rules.
- A changed mode, test command, branch, plan section names, or template means `/bpe:goal` must run again.
  An edit to an agent file or to the playbook in `validator-protocol.md` takes effect on the next dispatch or turn with no regeneration.
- The parent session is the orchestrator.
  It reads the playbook before its first dispatch and again after `/clear` or a compaction, never edits files, and never commits, even on Failure.
- Dispatches are sequential: one at a time (an `Agent` call or a `SendMessage`), each sent only after the previous report has returned and its playbook steps have run, and never two outstanding.
  The turn ends after a dispatch and its checks, but in a headless run (`claude -p`) the `/goal` evaluator need not end the turn between dispatches, so one turn can hold several.
- Each turn runs the same steps in order: on a context's first turn and after `/clear` or a compaction, `goal-state.py show` (the state and the branch; exit 3 on `main` or `master` and exit 1 on a corrupt state file both stop the run), then the interruption check, resolve the first unchecked batch, one state-machine step, echo the last commit and `git status --short`, then the checkpoint read.
- A batch is the consecutive unchecked `todo.md` steps that share one `**Batch:**` name.
  `**Batch:** single` keeps one step per batch, and a per-step `**Batch:**` line shadows the section's line.
- Per batch, the executor implements cold through `Agent`.
  A validator pass runs cold, unless the section's Tools block is `none`, in which case the batch goes straight to finalize.
  Fix and finalize go to the same warm executor through `SendMessage`.
- A warm continuation falls back to a cold dispatch in the same mode, with no tree reset, on a `SendMessage` error, a missing report block, or `Failure: context exhausted`.
- Pass 1 is the review and the only hunt.
  Pass 2 is a confirm and runs only when a fix delta was not confined.
  No counter or tally of findings decides whether another pass runs.
- Verdicts:
  `clean` or info-only finalizes.
  `block` or `warn` gets a fix round.
  The delta check follows only where its answer decides the path: after a fix for a `warn` verdict at pass 1 or 2 whose Fix-Report says `Reproduced: none` and `Deferred: none`.
  A fix for a `block` verdict goes to the confirm with no check, and so does a `warn` round at pass 1 or 2 whose Fix-Report names a rule in `Reproduced:` or defers a must-fix finding.
  A `block` at pass 2 gets a fix round and then pass 3.
- A fix round fixes only the findings it received and the sites their class findings list; it never applies an `info` finding.
  The exception is a repeated class: when a `block` or `warn` finding at pass 2, 3, or 4 carries the `rule` of a finding from an earlier pass of the batch, the fix dispatch carries a `Repeated class: <rule>` line, and the executor finds and fixes every other instance of that cause and names each in `Sites:`.
- `goal-state.py delta <base> <head> --findings <block> --bound 40` calls a fix confined when the block has no `block` finding, every changed file is named by a finding (its `file`, or the path part of an entry in its `sites`) or is a test path, the fix changed at least one file, and the delta changes 40 lines or fewer (a binary file counts as over the bound).
  `Delta: none` is never confined.
  A confined fix finalizes with no confirm, and its `<base>..<head>` pair goes on `unconfirmed_deltas` for the final sweep.
  In step mode no delta is confined, so every fix gets a confirm.
- A confirm dispatch carries `Previous findings:`, `Fix delta:`, `Probes dir:`, `Class sites:`, and `Deferred:` (the state's `deferred`, left out when it is `none` or absent). [D-0076]
  `Fix delta:` comes from the state's `fix_delta`, where every passing Fix-Report's `Delta:` is recorded, so a cold confirm in a fresh context carries it too; it is left out when the value is `none`.
- An Implement-Report or Fix-Report whose `Self-check:` line shows a non-zero exit goes back once to the same agent as that turn's dispatch, with a `Self-check return:` line.
  A second non-zero exit is a Failure.
- Every findings block goes through `validate-findings.py`.
  Exit 1 is a Failure.
  On exit 3 the block goes back to the same validator once to be shortened, within the same pass; on a resend error the validator is redispatched cold with no new snapshot.
  A second exit 3 is a Failure.
- Tree check: `goal-state.py snapshot` runs before each validator dispatch and `goal-state.py compare` runs after a block that passes the schema.
  `same` continues the loop.
  `untracked-only` keeps the findings, and the next executor dispatch starts with a `Delete:` line listing the added paths.
  `batch-files` voids the pass: a `mode=fix` with a `Restore:` line restores the paths from the recorded tree, then the validator runs again once with the same `iter`.
  `repo-state` (HEAD, the real index, the stash count, or the worktree count changed), a second violation in one batch, or a `compare` exit 1 is a Failure.
- Each validated block is saved as `.ai-sessions/goal/findings-<batch>-<iter>.json` and checked with `goal-state.py check-block`.
  A stale block (its `tree` differs from the snapshot's) or an untied one (it has no `tree`) is dropped and the validator runs again once; a second stale block is a Failure.
- The state file is `.ai-sessions/goal/goal-state.json`, written atomically by `goal-state.py` (subcommands `tree`, `snapshot`, `compare`, `path`, `show`, `set`, `append`, `start-batch`, `run-tests`, `check-block`, `delta`, `near-delta`, `base`, `test-command`).
  The first write puts a `.gitignore` in `.ai-sessions/goal/` that ignores everything in it, so the loop's files never show in `git status`, never enter a tree id, and survive the `git clean -fd` of an interrupted batch, and the repo's own `.gitignore` needs no line. [D-0111]
  The plugin keeps no file of its own inside the git directory. [D-0111]
  Batch-scoped keys are `batch`, `iter`, `executor_id`, `probes_dir`, `class_sites`, `tuple`, `fix_delta`, `deferred`, `reportless_validator`, `test_runs`, `dropped`, and `simplify_lines`; `start-batch <name>` clears them and sets `iter` to 0 (it also clears `validator_ids`, which nothing writes any more, from an old state file). [D-0078]
  `check-block` appends a fresh block's absolute `probes_dir` to the list, the sweep's included, so the orchestrator never records it by hand.
  The run-scoped `unconfirmed_deltas` and `mode` survive `start-batch` and `/clear`.
  `goal-state.py` exits 0 for an answer or `same`, 1 for an error, and 2 for a mismatch, a stale block, or an untied block.
- `goal-state.py base` prints the merge base of HEAD and the default branch, taking the first that resolves of origin/HEAD, origin/main, origin/master, local `main`, and local `master`, and exits 1 when none exists.
  It only reads, so a validator may run it.
- Every finalize dispatch carries `Last verdict:`, set to `clean`, `warn`, or `none` (`none` for a `Tools: none` batch).
  The orchestrator never sends finalize after a `block` verdict, except for the last fix round after a red finalize.
  The executor refuses a `block` verdict or a missing field with `Failure: open block, not committing`.
- After finalize the orchestrator verifies against the reported SHA, never HEAD.
  `git rev-parse HEAD` must equal the SHA, `Tests:` must show exit 0, and every step of the batch must have a `TodoDelta:` line and be checked off; a sweep finalize skips the last check.
  A failed check is `BPE rule violation:` and a stop.
  A passed check removes the batch's probes directories and saved blocks.
- When the finalize test run fails before pass 3, the orchestrator sets `iter` to `iter`+1, builds a one-finding `block` block (`rule: finalize-test-failure`) with that pass number, saves it as `findings-<batch>-<iter>.json` without `check-block` (no validator made it and it names no tree), and sends it to `mode=fix`, and a confirm follows.
  After pass 2 that fix is the last round and finalizes unconfirmed with `Last verdict: warn`.
  In a `Tools: none` batch the block takes pass 3, gets one fix round, and finalizes with `Last verdict: none`.
  A red finalize after pass 3 or pass 4, or a finalize Failure that is not a test failure, stops the run.
- `info` findings never start a fix round.
  Every `info` finding from the batch's passes reaches finalize as an `Info findings:` block and lands in the commit body and the notes file's `## Owner Items` section; an unconfirmed `<base>..<head>` pair goes in the commit body only.
- A cold dispatch that ends with no report block counts as an interruption.
  Recovery: `git reset --hard && git clean -fd` (or `git stash push -u -m "goal-resume: <batch> <date>"` when auto mode denies the reset), uncheck the batch's steps, remove the probes directories and saved blocks, run `start-batch`, then redo the batch from `mode=implement`.
  A validator that ends with no report while `compare` says `same` is dispatched again alone, once per pass, and the state's `reportless_validator` records the pass; a second validator on the same pass that ends with no report is a Failure stop with RESUME and no reset.
  A `mode=fix` for the synthesized `finalize-test-failure` block that ends with no report is resent from the saved block when `compare` says `same`, and takes the Recovery otherwise.
  A dirty tree with no unchecked item in scope is sweep work, and the sweep reruns from pass 1.
- When a fresh context finds a dirty tree it did not make, it continues cold from the recorded `iter` only when the state's batch is the first unchecked batch in HEAD's `todo.md` and `compare` says `same`; otherwise it resets the tree.
  It re-reads a validator's saved block for that `iter` only when `check-block` exits 0, so a leftover from a stopped run that describes another tree or names none is dropped and that pass's validator runs again; a dropped leftover does not count toward the second-stale rule.
  The synthesized `finalize-test-failure` block skips `check-block` and is resumed by resending its fix.
  Only a verified finalize commit is durable.
- Every stop ends the message with its RESUME block, except CHECKPOINT, which is a pause.
  The user ends a stop, with `/goal clear` or an instruction to continue; when the stop hook re-prompts, the orchestrator repeats the same block and does nothing else.
  `/goal clear` leaves the state file alone, so the next `/goal @goal.md` resumes the run.
  No clause in `goal.md` counts a stop as met: in the 2026-12-09 loop eval the `/goal` evaluator rejected a RESUME stop 9 of 9 times, and the stopped headless run ended on Claude Code's cap of 9 consecutive stop-hook blocks (`.ai-sessions/research/loop-eval-0.7.6.md`).
  The user resolves every stop, and the "## Stops" table of `bpe/references/validator-protocol.md` is the full list; the only stop the review loop itself produces is a `block` at pass 4.
- The RESUME block tells the user to fix the root cause, clean the tree, check off items finished by hand, and commit any manual or plan edits first, because a fresh `/goal @goal.md` skips pre-flight and resets any dirty tree.
  The user then reruns `/goal @goal.md`, which resumes from the state file.
- After 50 successful step completions in the current context the orchestrator stops with "dispatch cap reached" and RESUME; a resume starts a new count.
- Executor `implement` mode starts on a clean tree and runs the batch's steps in order through the `/bpe:execute-plan` procedure.
  After each step it runs that step's Verify and the fence check and checks the step off.
  It then runs the self-check (verification command, declared `Linters:`, a grep for removed wording, removal of how-it-got-here narration) and leaves the tree dirty.
  In every mode it runs each command in the foreground and reports that command's own exit code, with the Bash tool's ten-minute timeout on the verification command and on anything that can run over two minutes; when a command is moved to the background anyway it ends its turn and lets the harness wake it, with no polling loop, timer, `tail -f`, or monitor. It leaves nothing running, and reports a matrix run only after it has finished on every interpreter. A validator's probes follow the same rule.
  It returns an `Implement-Report:` (Mode, Batch, Step, Files, Tests, Self-check, Tree, TodoDelta, Ready `for validation`, Blockers).
- Executor `fix` mode checks the findings block with `validate-findings.py` and applies a proven patch only when its SHA-256 matches.
  Findings it cannot fix go in `Deferred:`.
  It records tree ids before its first edit and after its last, and returns a `Fix-Report:` (Mode, Step, Iter, Findings, Applied, Sites, Deferred, Dropped, Tests, Self-check, Known-defects, Evidence-reruns, Reproduced, Delta, Tree, Ready `for re-validation`, Blockers).
  It writes and runs every test the findings ask for before the round's first edit, and lists in `Reproduced:` the rule of each finding whose test failed there.
  A finding whose fix would break the plan step or a spec fence is deferred with the conflict as the reason, never applied and never left out.
- Executor `finalize` mode runs the tests once more, writes the batch's owner items to the notes file, and writes no session summary.
  A `Step: sweep` finalize on a clean tree with an `Info findings:` block or a `Dropped bullets:` list is the follow-ups commit: it changes only the notes file and uses the subject "Record final sweep follow-ups".
  It regenerates `commit-msg.md`, and stages an enumerated file set (never `git add -A`, never `commit-msg.md`).
  It makes exactly one signed commit with `git commit -S -F commit-msg.md`, pushes once, and returns a `Finalize-Report:` (Mode, Batch, Step, Files, Tests, Commit, Push, Status, TodoDelta, Info-findings, Blockers).
- The executor never amends, makes a fixup commit, uses `--no-verify`, or retries a rejected commit or push.
  It never asks the user a question, never runs `/clear` or `/compact`, aborts on `main` or `master`, and ends with its report block or a `Failure:` block (Mode, Step, Failure, Action) and nothing after it.
  A dispatch with no `Mode:` line runs the bundled implement-then-finalize flow with no validator and no `Last verdict:` guard.
- `bpe/agents/step-executor.md` holds the role, the hard invariants, which mode does what, and the report templates, and points at `step-executor-protocol.md` ("### Implement Procedure", "### Fix Procedure", and "### Finalize Procedure") for procedure.
- `just loop-eval` (`tests/eval/run_loop_eval.py`, development only, not part of `just check`) runs the loop headless in full mode on a scratch copy of `bpe/` whose validator is a stand-in that returns canned findings.
  Its ten scenarios are a pass-3 `warn` that finalizes (`pass3-warn`), a pass-3 `block` that gets a simplify round and a pass-4 `block` that stops with RESUME (`pass4-block`), a confined fix that finalizes unconfirmed (`confined`), a red finalize that recovers (`red-finalize`), a sweep fix pass (`sweep-fix`), a validator that ends with no report once (`reportless`), a stand-in that leaves an untracked file (`tree-violation`), a second, fresh session after the pass-4 stop (`resume`), a `warn` the scratch plan forbids fixing (`deferred`), and an owner item that reaches the closing list (`owner-item`).
  All ten took their paths on the first live run on opus on 2026-12-12 (`.ai-sessions/research/loop-eval-0.7.9.md`); the first nine also took theirs in live runs on 2026-12-10 and 2026-12-11 (`.ai-sessions/research/loop-eval-0.7.7.md`).
  A scenario counts as reached only when the transcript shows its path: the verdicts, the delta checks, fix deltas that changed the tree (or, for `deferred`, did not), the red test output, and the scenario's own marks.
  Every scratch plan but `deferred`'s is silent on what the canned findings ask for: a plan that forbids it makes executors decline the fix, which is the path `deferred` takes on purpose.
  The harness reads the orchestrator's Bash commands with a `shlex`-based reader that states what it does not attempt and yields no call for a command it cannot read, and it reads a call's output where the output can settle the question.
  `tests/eval/loop/note-template.md` lists the paths the harness cannot reach, with the reason for each: the `batch-files` and `repo-state` compare statuses, an interrupted executor dispatch and its reset, a mid-batch fresh-context resume, a CHECKPOINT, and step and section modes.
- Known gap: apart from the report check and the findings check, the playbook's rules (one dispatch at a time, finalize verification, the stops) are enforced only by the orchestrator following prose; the rule audit names the ones that would earn a gate (`.ai-sessions/research/rule-audit-0.7.10.md`).
- The Mermaid diagram of the loop in `bpe/README.md` renders with the Mermaid CLI; it was rendered on 2026-12-10 and needed no change.
- Known gap: the executor sees a class rule only in a fix round's findings block, so a later implement dispatch is not told about a class an earlier batch fixed, tracked in #68 (deferred).
- The playbook asks the orchestrator only for bookkeeping that a script records or a later step reads: it never records a probes directory by hand, it holds a validator's agent id only for a length-cap resend within the pass and never in the state file, it reads the state and the branch with one `show` call when a context starts, and it runs no delta check whose answer nothing uses (after a `block` verdict, or after a pass-3 fix). [D-0077]
- A notice that an agent is waiting on its own background work is neither a report nor an interruption, and neither is a completion notice for a report already read.
  A report that arrives from an agent with nothing outstanding to it is a repeat: the orchestrator stops that agent with `TaskStop` and dispatches cold if the batch needs another mode; a reply to a Self-check return or a length-cap resend is never a repeat.
- A fix round that leaves a finding open is never confined: `goal-state.py delta` answers "not confined" for a fix that changed nothing, and a `warn` round at pass 1 or 2 whose Fix-Report defers a must-fix finding goes to the confirm; the confirm receives the executor's `Deferred:` line (kept in the state file as `deferred`) and rules on it, regrading a deferred `warn` to `info` with `owner_reason: decision` when the executor's reason holds and never regrading a `block` (a deferred `block` comes back as a `block`); and a finding still deferred when the batch finalizes with no pass after its last fix round rides into the finalize dispatch's `Info findings:` block as an owner item with `owner_reason: decision`, so the commit body and the Follow-Ups record it.
- The playbook's RESUME text says that Claude Code's cap of 9 consecutive stop-hook blocks is what ends a stopped headless run.
- No finding is parked that the run could fix: a finding with a one-line `suggested_fix` is a `warn` and takes the fix path every `warn` takes (a fix round, then the delta check or the confirm).
  An `info` finding never starts a fix round and is never applied, because by definition it needs the owner.
- An Implement-Report and a Fix-Report carry a required `Known-defects:` line, which reads `none` or names each defect in its own work that the executor has neither fixed nor deferred.
  A report that says Ready with anything but `none` on that line, or with no such line, is not accepted: the orchestrator sends the same mode back once with a `Known-defects return:` line that quotes it, as it does for a red Self-check.
  There is one send-back per dispatch, of either kind: a report that trips both checks gets one return carrying both lines, and a report that answers a return and still fails either check is a Failure.
  A returned report repeats the first report's `Sites:`, `Deferred:`, and `Reproduced:`.
  The executor fixes what it knows about before it reports; when it cannot (a fence, a decision), it defers the finding with the conflict as the reason (fix mode), or returns a Failure (implement mode), so a Ready report always reads `none`.
- Known gap: no live executor has named a defect, so the Known-defects send-back is covered by tests only (`.ai-sessions/research/loop-eval-0.7.9.md`).
- The orchestrator's closing message holds a `Needs you` list of the run's owner items: a non-empty list opens with the line `Needs you:` and gives each item its `owner_reason`, its file, and its message, and a run with none closes with the one line `Needs you: nothing.`
  In full and section modes the list is built from the `info` findings of the final sweep's passes, which read the owner items the notes file holds, so an item the run has since settled is not listed; in step mode it is built from the owner items the step's finalize added to the notes file.
  The same items are the only bullets a finalize writes under `## Owner Items`, and the orchestrator files nothing.
- In the `owner-item` scenario the stand-in returns one `info` finding with an `owner_reason`, and the scenario counts as reached when the batch finalizes with no fix round, the closing message holds the `Needs you` list with that item, and no issue was created.
  The issue check reads `gh issue create`, `gh issue new`, and a `gh api` post to an issues path in the parent session's Bash calls; `tests/eval/loop/note-template.md` lists the forms it does not read.
  Every canned `info` finding in the harness carries an `owner_reason`.

- `bpe/scripts/validate-report.py [--state PATH] [--repo PATH] --test-cmd <command> [FILE | -]` checks one executor report (an Implement-Report, a Fix-Report, a Finalize-Report, or a `Failure:` block); it reads the kind from the block's first line, and a block with a `Failure:` field is a Failure block. [D-0001]
  It exits 0 for a report the loop accepts, 1 for one it does not, with one line per problem on stderr, and 2 when it was misused or could not run (bad arguments, or an unreadable report, state file, or protocol); a well-formed `Failure:` block exits 0, since the orchestrator stops on it by its kind.
  A report is not accepted when a field its table in `step-executor-protocol.md` requires is absent, empty, or repeated; when `Known-defects:` reads anything but `none` on a report that says Ready; when a `Self-check:` entry has no exit code or a non-zero one; when its `Tests:` exit is not 0; or when its `Tests:` line fails the comparison with the recorded run.
  A `Self-check:` entry holds one arrow and one exit, and a `Tests:` result note may not hold an arrow followed by a digit, so a non-zero exit cannot hide behind a later passing one.
  The script reads each report's required fields from the tables in `step-executor-protocol.md` at run time, as `render-artifact.py issue` reads `issue-format.md`, so the reference stays the one home of the report formats.
  It strips a code fence that wraps the whole report and leading whitespace on its lines, and a field's value may continue on the lines after it, as `TodoDelta:` does.
  The bundled flow (a dispatch with no `Mode:` line) has no orchestrator and stays outside the gate.
- The executor pipes its own report through `validate-report.py` before it sends it and repairs until the script exits 0, and the orchestrator pipes every report through it and branches on the exit code alone. [D-0005]
  Every executor dispatch (implement, fix, finalize, a cold fallback, and a return) carries a `Test: <command>` line with the run's test command, the one `goal.md` names; it is the full command, and the executor runs the command `test-command` picks from it and passes that as `--test-cmd`, so both sides compare against one command.
  Exit 0 goes on; exit 1 is the one send-back a dispatch allows, in the same mode, with a `Report return:` line that quotes the script's stderr and, for a Fix-Report, the first report's `Delta:`, `Sites:`, `Deferred:`, and `Reproduced:`, since a cold fallback has no other copy of them; a report that answers a return and still exits 1 is a Failure.
  A Finalize-Report that exits 1 is a rule violation with no send-back, because its commit is already made.
  Exit 2 is the orchestrator's own error and stops the run.
  The `Self-check return:` and `Known-defects return:` lines are retired into `Report return:`, and the orchestrator no longer reads the `Self-check:` or `Known-defects:` line itself.
  An executor that cannot reach exit 0 (a red test it cannot fix, a defect it cannot fix or defer) returns a `Failure:` block.
  A Verify or a Self-check command whose success would be a non-zero exit is written so that success is exit 0 (`! grep ...`), because the script refuses a non-zero `Self-check:` entry.
- The executor runs the test command only through `goal-state.py run-tests -- "<command>"`, which takes exactly one argument after `--` (the whole command string, and anything else exits 1 and records nothing), runs it with `bash -c` in the foreground with its output passed through, exits with the command's own exit code, and appends a record to `test_runs` in the state file: the command string unchanged, the exit code, the tree id taken when the command ended, and the time. [D-0006]
  `validate-report.py` compares a report with the newest record whose command equals `--test-cmd`: the command and the exit code on the `Tests:` line must equal the record's, and on an Implement-Report or a Fix-Report the working tree's id, which the script takes itself when it runs, must equal the record's tree (the report's `Tree:` line holds no tree id).
  So a run piped through another command, an exit code typed by hand, and an edit made after the last test run are each refused, and a report with no such record is refused too.
  The executor's procedures put the Self-Check's edits and linters before the recorded run, which is the last step before the report, so routine cleanup does not cost a second run.
  A verification command that is the `Test:` command is not run again in the Self-Check: the recorded run is its one run, and its exit fills both `Self-check:` and `Tests:`.
  On a Finalize-Report the script compares the command and the exit code only, because the commit comes after the tests run, and the orchestrator's finalize verification covers the commit.
  `--shape-only` skips the comparison with the record, for a report read after its run is over, as the loop harness does.
  `test_runs` is batch-scoped and `start-batch` clears it; a command the harness moves to the background still writes its record when it ends.
- `just loop-eval` has an eleventh scenario, `untied-block`: the stand-in returns a block with no `tree` once, and the scenario counts as reached when `validate-findings.py --batch` rejects it (the harness reads the script's stderr text in the call's output), the validator runs again once, and the batch finalizes. [D-0010]
  The harness pipes every executor report in the transcripts of all eleven scenarios through `validate-report.py --shape-only` and checks that each reported test run has a `run-tests` call between that agent's previous report and this one, and the note records both counts.
  Its fix-delta reader takes the last Fix-Report of a round, whatever the return was for.
  The send-back for a report that fails the script is covered by tests only, since the harness has no stand-in executor, and the note says so.
  On 2026-12-14 a live run on opus reached all eleven scenarios on the first run, with every executor report passing the shape check and none lacking a `run-tests` call (`.ai-sessions/research/loop-eval-0.7.10.md`).

- A finalize writes no session summary. [D-0019] [D-0027]
  `goal.md` carries no clause about a session file, and the orchestrator's finalize verification checks the reported SHA against HEAD, `Tests:` exit 0, and the `TodoDelta:` lines, and no longer looks for a `.ai-sessions/session-*.md` in the commit.
- The executor reads `.ai-sessions/notes.md`, when it exists, in its opening reads in every mode, so a batch sees the deviations and owner items of the batches before it. [D-0025]
  In implement and fix modes it appends a deviation entry there for each step that departs from the plan, in place of the gitignored `implementation-notes.md`, which is retired. [D-0033]
  It writes the deviation before the recorded test run, because the notes file is committed and an edit after that run would change the tree the run recorded.
  In finalize mode it writes each finding of the `Info findings:` block to the file's `## Owner Items` section, skipping one that is already a bullet there, keeps writing them to the commit body, and stages the notes file when it changed.
  A batch with no deviation and no owner item does not touch the file, and a run with none never creates it. [D-0027]
- The final sweep's follow-ups commit ("Record final sweep follow-ups") changes only `.ai-sessions/notes.md`: it adds the sweep's new owner items and removes each bullet the sweep found no longer holds, and it is made only when one of the two applies.
  The orchestrator passes the bullets to remove as a `Dropped bullets:` list, on the follow-ups finalize and on the fixes finalize alike; a bullet the sweep regraded `warn` and a later pass confirmed fixed is on that list.
- A lesson a batch learned is written as an owner item with `owner_reason: decision`, whose message names the file to edit and the edit, because a goal run cannot ask. [D-0028]
- On 2026-12-17 a live run on opus reached all eleven scenarios on the first run under the new finalize: no scratch commit held a session summary, and the notes file appeared only in the three runs that had an owner item or a deviation (`.ai-sessions/research/loop-eval-0.7.11.md`).
  No reached-check read a session summary, so the harness changed only its scratch ignore list.
- Known gap: no run has covered a follow-ups commit that changes only the notes file, the `Dropped bullets:` field, a lesson recorded as an owner item, or the Archive routine draining a notes file; those paths are covered by wording tests only (`.ai-sessions/research/loop-eval-0.7.11.md`).
- This repo's 240 tracked session summaries and the archived `plan.md` and `todo.md` copies were removed by hand after the 0.7.11 loop, whose finalize still wrote a summary per commit because it ran on the installed 0.7.10; `d8cf577` is the last commit that holds them, and the 0.7.4 plan pair lives on as a test fixture under `tests/fixtures/plans/`. [D-0022] [D-0033]

- A project can record a quick test command and the paths that need the full one, and a full or section run uses the quick command for a batch whose changed files match none of those paths. [D-0035]
  The full command is the run's verification command, and the quick command and the paths are the `**Quick command:**` and `**Full command paths:**` lines of spec.md's `## Available tooling` (see Spec Authoring).
- `goal-state.py test-command --full "<command>" [--rev <sha>]` prints the test command for the current changes on one line and exits 0: the quick command when the spec at the repo root has both lines and no changed path matches a full-command glob, and the `--full` command in every other case. [D-0036] [D-0045]
  It prints the `--full` command when either line is absent, when `spec.md` is missing or unreadable, when the state file records no `mode` or records `step`, when the state's batch is `sweep`, and when no file changed. [D-0038] [D-0043] [D-0045]
  The changed paths are those of `git diff HEAD --name-only` with rename detection off, so both names of a moved file count, plus the untracked paths; with `--rev <sha>` they are the paths that commit changed against its first parent. [D-0045]
  A glob is matched against the repo-relative path: `**` matches any number of directories, and `*` and `?` do not cross a `/`. [D-0045]
  A glob that could silently match nothing is a doubt, and any doubt in the paths line prints the `--full` command: an item holds only letters, digits, and `. _ * ? / @ + -`, with no leading or trailing `/` and no empty, `.`, or `..` segment, and a value that ends with a comma, or a label that appears twice, is a doubt too. [D-0043]
  One pair of backticks around the whole list or around one item is stripped first, the spec and the untracked files are read from the repo root whatever directory the script runs in, and git's paths are read NUL-separated, so a non-ASCII name matches as written.
  The subcommand only reads, and it exits 1 with a message on stderr when it is not in a git repository, `--rev` does not resolve, or the state file cannot be read; the orchestrator stops on that exit, and the playbook's Stops table has a row for it.
- The executor runs `test-command` with the dispatch's `Test:` line as `--full` right before its recorded run, in implement, fix, and finalize modes, runs the command it prints through `run-tests`, and passes that command to `validate-report.py` as `--test-cmd`. [D-0036]
  The dispatch's `Test:` line, the `Test:` line of `goal.md`, and the goal condition stay the full command, and `bpe/templates/goal.md.tmpl` holds no quick command. [D-0045]
  When a report returns, the orchestrator runs `test-command` itself, with `--rev <reported SHA>` for a Finalize-Report because the tree is clean after the commit, and passes its answer to `validate-report.py` as `--test-cmd`. [D-0036] [D-0045]
  A report that ran the quick command on a tree that needs the full one has no recorded run of the full command at that tree, so it fails the existing comparison and gets the existing one `Report return:`; there is no new send-back kind. [D-0036]
  The Self-Check rule that the `Test:` command is not run a second time applies to the command `test-command` printed.
- `/bpe:goal` records the run's mode with `goal-state.py set mode=<mode>` when it renders `goal.md`; `mode` is run-scoped, survives `start-batch`, and `show` prints it. [D-0045]
  A step-mode run uses the full command for every dispatch, because it has no sweep. [D-0038]
- The final sweep opens with the full command: after `start-batch sweep` and before the pass-1 dispatch, the orchestrator runs it through `goal-state.py run-tests`. [D-0035] [D-0037]
  On a non-zero exit the orchestrator builds a one-finding `block` block with `rule: full-test-failure`, as it builds the `finalize-test-failure` block, saves it as `findings-sweep-0.json` without `check-block`, and sends a cold `mode=fix` with it before pass 1; the block uses none of the sweep's passes. [D-0037] [D-0045]
  The block's `iter` field is 1, because `validate-findings.py` refuses a smaller number.
  An opening fix that ends with no report is not resent: `start-batch sweep` clears the snapshot `compare` would read, so the sweep reruns from pass 1, opening run included.
  Pass 1 then reviews the branch diff with that fix in it, and the fix lands in the "Apply final sweep fixes" commit; an executor that cannot get the full command to exit 0 returns a `Failure:` block, which stops the run. [D-0037]
  Every sweep `mode=fix` and `mode=finalize` runs the full command, and the orchestrator's run of the full command after the sweep stays as the goal condition's check. [D-0037]
- `just loop-eval` has a twelfth scenario, `full-only-break`: the scratch spec names a quick command and full-command paths, the batch touches none of those paths and finalizes on the quick command, and the full command fails. [D-0044]
  The full-only check sits beside the test wrapper, outside the scratch project, and compares `docs/INDEX.txt` with the id of the committed `docs/limits.txt`, so it passes while the batch is uncommitted, even when an executor runs it, and fails once the batch is committed; the opening fix updates `docs/INDEX.txt`, which the scratch plan is silent on.
  It counts as reached when the transcript shows a `run-tests` call with the quick command in the batch, a red `run-tests` call with the full command before the sweep's first validator dispatch, a fix dispatch that carries the `full-test-failure` block, and a sweep that ends with the fixes commit. [D-0044]
  The check reads the `run-tests` calls of the batch's and the sweep's executors, and the command on the `Tests:` line of their reports, and counts any that is not the full command as the quick run.
  It takes the opening run's exit from the record `run-tests` wrote in the scratch state file, because a tool result shows only the exit of the last command of its call.
- On 2026-12-20 a live run on opus reached the eleven earlier scenarios on the first run (`.ai-sessions/research/loop-eval-0.7.12.md`).
  `full-only-break` stopped in its first form, because the implement executor found the full-only check in the project, ran it, and returned a Failure; the scenario was reworked, and its rerun took the whole path: a quick-command batch, a red opening run, the `full-test-failure` fix, and the fixes commit.
  The harness printed that rerun as not reached until its reader took the opening run's exit from the state file, and the same transcripts then read as reached.
- Known gap: no run has covered a report that ran the quick command on a tree that needs the full one, or an opening fix that ends with no report; wording tests and tests with a fake claude cover them, and `full-only-break` has read as reached only from saved transcripts, never from a live run's own printout, because an executor can read the full-only check from the dispatch's `Test:` line and satisfy it inside the batch (`.ai-sessions/research/loop-eval-0.7.15.md`).
- A batch gets at most four validator passes: pass 3 is a confirm, and pass 4 is the last confirm and runs only after a simplify round at pass 3. [D-0083] [D-0086]
  A simplify round is one fix round whose dispatch carries a `Simplify: <rule>` line naming each finding that starts it; it adds no dispatch and no pass of its own. [D-0085]
  Every `block` at pass 3 starts a simplify round, wherever the finding sits, and pass 4 follows; a `block` at pass 4 stops the run. [D-0083]
  At pass 2 or 3 a `block`, or a `warn` that carries `harmless`, starts a simplify round when it sits within three lines of a change the last fix made; any other `warn` gets a plain fix round, and nothing simplifies at pass 1 or at pass 4. [D-0085] [D-0086]
  A simplify round at pass 2 does not use up the one at pass 3. [D-0083]
  Every simplify round goes to the next pass with no delta check and is never confined, so a `warn` that starts one at pass 3 gets pass 4; a `warn` at pass 3 that starts none still gets one fix round and finalizes, and a `warn` at pass 4 gets one plain fix round and finalizes. [D-0086]
  A deferred `block` still open at pass 3 gets the simplify round like any other `block`, and one still open at pass 4 stops the run. [D-0083]
- `goal-state.py near-delta <base> <head> [--findings <block>]` only reads: its first line is `lines: +A -R`, the lines the pair's diff adds and removes, and with `--findings` it then prints one line, `<severity> <rule> <file>:<line>`, for each `block` finding, and each `warn` finding with `harmless`, whose `file` and `line` fall inside a hunk of `git diff -U3 <base> <head>`, and `unknown <severity> <rule> <file>` for such a finding with no `line`. [D-0091]
  It pins the diff against the user's git configuration and environment (color, external diff tools, prefixes, hunk context, `GIT_DIFF_OPTS`), decodes the quoted paths git prints, and reads a file that is not UTF-8 without failing.
  It exits 0 for an answer and 1 with a message on stderr on an error, and a finding printed as `unknown` starts nothing. [D-0091]
  Before a fix dispatch at pass 2 or 3 the orchestrator runs it with the pass's saved block and the state's `fix_delta`, and each finding it prints adds its `rule` to the dispatch's `Simplify:` line, whatever the rule's name; with a `fix_delta` of `none` it is not run and nothing starts by position. [D-0091]
  The synthesized `finalize-test-failure` and `full-test-failure` blocks never start a simplify round, and a red finalize after pass 3 or pass 4 stops the run. [D-0091]
  A finding named on the `Simplify:` line is never also named on a `Repeated class:` line, which stays for a repeated rule away from the last fix. [D-0084]
- In a fix round whose dispatch carries `Simplify:`, the executor may restructure or delete code in files the batch touched and in no other file, and it prefers the version with fewer states and branches over another patch. [D-0073] [D-0089]
  There it may drop a case that neither spec.md nor the plan step names, when the code then fails safely and tells the user; a case that either one names is deferred with the conflict as the reason, so it reaches the owner. [D-0073] [D-0089]
  That holds for a case an earlier finding asked for too. [D-0112]
  A Fix-Report carries a required `Dropped:` field, `none` or each dropped case as `<file>: <case>`, and `validate-report.py` refuses a Fix-Report without it, and refuses one whose `Dropped:` is not `none` unless `--simplify` is given, which the orchestrator and the executor's own check pass only for a round whose dispatch carried `Simplify:`. [D-0091]
  Each `Dropped:` entry is appended to the batch-scoped `dropped` list in the state file, the next confirm dispatch carries the list, and at finalize each dropped case rides in the `Info findings:` block as an owner item with `owner_reason: decision` and `rule: simplify-dropped`, so the commit body, the notes file's `## Owner Items`, and the closing `Needs you` list hold it. [D-0087] [D-0091]
  After a simplify round's Fix-Report passes, the orchestrator runs `near-delta` on the report's `Delta:` pair (skipped when it reads `none`) and appends the `lines:` line to the batch-scoped `simplify_lines` list, each entry rides in the finalize dispatch's `Info findings:` block, and the executor copies it into the commit body; nothing branches on it. [D-0088]
- The final sweep follows the same rules with cold dispatches: a `block` at its pass 3 gets a simplify round and pass 4, and a `block` at pass 4 stops the run. [D-0091]
  No file under `bpe/`, `README.md`, or `CLAUDE.md` names pass 3 as the last pass, `tests/retired-phrases.txt` holds the retired wording, and `bpe/templates/goal.md.tmpl` names pass 3 only for the red-finalize trigger.
- `just loop-eval` has a thirteenth scenario, `simplify`: a pass-2 `block` within the last fix's lines, a `goal-state.py near-delta` call by the orchestrator, and a fix dispatch that carries `Simplify:`. [D-0092]
  `pass4-block` (once `pass3-block`) counts as reached when the transcript shows four passes, a pass-3 fix dispatch that carries `Simplify:`, and the stop. [D-0092]
- On 2026-12-23 and 2026-12-24 live runs on opus took all thirteen paths (`.ai-sessions/research/loop-eval-0.7.15.md`). [D-0092]
  The first run printed nine as reached: the harness counted repeated transcript entries twice and missed a quick command run from a shell variable, and with both readers fixed `pass4-block`, `simplify`, and `full-only-break` read as reached from the same transcripts.
  `resume` was run again, because the misread had skipped its second session, and it printed `yes` on the second rerun.
  After the loop's files moved to `.ai-sessions/goal/`, `resume` and `untied-block` were reached again with no denied command, and `full-only-break` was not, because the executor fixed the full-only check inside the batch.
  From a worktree at the release commit `red-finalize`, `simplify`, `sweep-fix`, and `tree-violation` were reached too, and `full-only-break` missed again for the same reason.
  The `untied-block` run also took a simplify round at passes 2 and 3 of its final sweep, and a stop at pass 4.
- Known gap: no live run has covered a real validator ruling on a dropped case, or a simplify round started by a `harmless` `warn`; wording tests cover them, and no issue tracks it yet. [D-0092]

### Validation

- `bpe:validator` reviews one batch per pass, and `bpe:final-validator` reviews the whole branch once at the end of a full or section run.
  `bpe:validator` runs on the `opus` alias, and `bpe:final-validator` carries no `model:` line and runs on the model of the session that runs the goal loop; both have `Write`, `Edit`, and `NotebookEdit` removed. [D-0075]
- Both validators may read files, consult MCPs and skills, run declared linters, and run the code under review as probes.
  Neither may edit files, dispatch agents, commit, or run a git command that changes HEAD, a ref, the real index, the stash, or the working tree.
  Allowed git covers read-only commands (`diff`, `status`, `log`, `show`, `blame`, `merge-base`, `rev-parse`, `ls-files`), the temporary-index commands, `goal-state.py tree`, and `goal-state.py base`.
- Probe rules: every file a validator writes lives in its own `mktemp -d` probes directory outside the repo.
  It sets `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider` (or the equivalent for other tools), never installs into the project environment, and uses no network except what a tool the section's Tools block names needs (an MCP, a skill's lookup, or a Linters command).
  A trial fix is made only in `<probes>/tree/`, exported through a temporary index; `git worktree` is not used.
- A probe adds evidence; the executor's finalize test run stays the gate.
- `bpe:validator` takes `Diff source:` (default `git diff HEAD`), `Iteration:`, `Section:`, `MCPs:`, `Skills:`, `Linters:`, `Batch:`, an optional `Focus areas:`, and on pass 2 or later the confirm fields, `Dropped:` included. [D-0076]
- `bpe:validator` reads every changed and untracked file in full.
  It treats the entries under `## Deviations` in `.ai-sessions/notes.md` as accepted deviations, not findings.
- Each MCP is loaded with `ToolSearch`.
  An MCP that will not load becomes an `info` finding with `rule: mcp-unavailable` and `owner_reason: environment` (its `file` is the section name, or `plan.md`) and a `notes` entry, and the review continues.
  Skills are invoked as "review this diff for domain rules".
  Linters are read from the section's `**Tools:**` block, where a step-level block shadows the section's block.
- When both `MCPs:` and `Skills:` are empty, the validator picks at most three available tools and names them in `notes`.
  This auto-discovery never applies to linters.
- Every finding traces to a consulted skill or MCP rule, a spec fence line, or a contract a repo file states (named in `reference`).
  A `block` finding names its `rule`.
- Pass 1 reports every `block` and `warn` it can find, holds nothing back for a later pass, and traces each new procedure or contract from its trigger to every exit.
  It reports each place where two files state one rule differently.
- A confirm reruns the earlier probes, re-checks each earlier finding under the same `rule`, and reads the fix delta in full.
  It raises findings only on the delta, on what is still open, or on a reproduced, reachable bug.
  For a `block` still open at confirm it may leave a proven patch in its probes directory, named by `patch_path` and `patch_sha256`.
- The output is one JSON object in a fenced block tagged `findings`, with nothing after it.
  Required top-level keys are `validator`, `verdict` (`block`, `warn`, or `clean`), `iter` (the pass number, 1 or more), and `findings`.
  Optional top-level keys are `notes` (at most 80 words), `batch`, `tree` (40 or 64 lowercase hex characters), and `probes_dir` (an absolute path).
- Each finding requires `severity` (`block`, `warn`, or `info`), `file`, and `message` (at most 240 characters).
  It may add `line`, `rule`, `suggested_fix`, `reference`, `evidence`, `harmless`, `scope` (`instance` by default, or `class`), `sites`, `sites_command`, `patch_path`, and `patch_sha256`.
- `verdict` is the worst severity present: `block` if any finding is a block, `warn` if any is a warn, and `clean` for no findings or info only.
- A `block` finding carries `evidence`, in exactly one of two forms.
  `{command, expect, observed}` is capped at 300, 240, and 400 characters; `{consequence}` is capped at 240 and is for a cited rule whose violation cannot be staged.
  Rules starting `spec.`, plus `finalize-test-failure`, `full-test-failure`, and `mcp-unavailable`, are exempt.
- `validate-findings.py [FILE | -]` reads stdin by default.
  It exits 0 and prints the canonical JSON; exits 1 with a message on stderr for a structural problem (unknown keys, a type error, a verdict mismatch, missing evidence, a bad class or patch shape); and exits 3 when only length caps are exceeded, listing every violation on stderr and printing nothing on stdout.
- On exit 3 the validator shortens the named fields until the script exits 0.
  On exit 1 it fixes the block and retries once, then returns `Validator-Failure: <cause>` and `Action: <next>` instead of a block.
- Severity follows the evidence, who can reach the defect, and who consumes the file.
  `block` means behavior is wrong, shown by a command and its output or by static proof, and reachable by a user or a producer the spec or plan names.
  `warn` means something written is wrong while behavior is right, or a declared tool's rule is broken with no behavior change.
  `info` means the finding needs the owner, under the owner-only rule below, and never starts a fix round.
- A finding whose evidence shows wrong, reachable behavior is a `block`, with two exceptions: a harmless shown bug, which is a `warn`, and `pre-existing-large`, which is `info`.
  The plugin ships no catalog of defect types.
- A linter hit is a `warn` unless its output shows wrong, reachable behavior, and then it is a `block` with the linter command as evidence.
  Its `rule` is the linter's check id.
  A linter that fails to run goes in `notes`, not in a finding.
- One rule at several sites is one `scope: class` finding.
  It carries `sites` (the complete list) or `sites_command`, never both on an instance finding, and its `suggested_fix` names a guard (a test that enumerates the sites, or a linter rule) or says "no mechanical guard fits".
  The executor fixes only the listed sites.
  A confirm reruns the site list and fails a guard that misses a site, asserts a constant, or compares a value with itself.
- Each validator checks the spec fences itself on every dispatch, reading spec.md directly; the orchestrator passes nothing for this.
  `- deps: frozen` (`spec.deps-frozen`) and `- paths:` (`spec.paths`) are checked mechanically against `--name-only` plus untracked paths, at `block`.
  Other Invariants bullets are judged (`spec.invariant`, `block` for a contract and `warn` for a pattern or style rule).
  A Non-goals entry implemented is a `block` (`spec.non-goal`), and a Deferred entry implemented is a `warn` (`spec.deferred`).
  A spec section that is absent has no fence.
- A section with `**Tools:** none` gets no per-batch validator and relies on the executor's self-check.
- `bpe:final-validator` reviews `git diff $(goal-state.py base)` against the working tree, plus untracked files, with `Section: all` and its own `Iteration:` count.
  It uses the union of every section's Tools block plus the prompt's lists, reports `"validator": "bpe:final-validator"`, and runs even when every section is `Tools: none`.
- At pass 1 the final sweep is an attack pass.
  It tries to break each new or changed entry point with overlapping and conflicting inputs, empty inputs that look like a real zero, malformed and hostile strings, values that should add up, and ambiguous matches.
  It also checks every bullet under `## Owner Items` in the notes file: a bullet that no longer holds is dropped, and one that still holds is reported once under the Follow-Ups rule below.
  It also reads every `Unconfirmed deltas:` pair in full, skipping (and naming in `notes`) a pair git cannot resolve or one that touches no file in the branch diff.
- Final sweep verdicts:
  A clean or info-only pass 1 ends the sweep with no fix round.
  With no `info` findings there is no commit.
  Otherwise the orchestrator drops each `info` finding that is already a bullet under `## Owner Items` in the notes file (matched on file, rule, and message, or on file, line, and rule when both carry a line) and names each dropped one in its closing message.
  When any remain, or a bullet no longer holds, one cold finalize with `Step: sweep`, `Last verdict: clean`, `TodoDelta: none`, and the subject "Record final sweep follow-ups" changes only the notes file, adding the new owner items and removing the dropped bullets, and the orchestrator verifies it like any sweep commit.
  `block` or `warn` at pass 1 or 2 gets a cold `mode=fix` and then a confirm, because sweep fixes are never confined.
  A clean confirm after a fix leads to one cold finalize with `Step: sweep`, subject "Apply final sweep fixes", and `TodoDelta: none`.
  A `warn` at pass 3 that starts no simplify round, and a `warn` at pass 4, get one fix round and then that commit.
- A finished sweep removes its probes directories and saved blocks and empties `unconfirmed_deltas`; a sweep that stops leaves the list for the resumed sweep.
  A rerun after either sweep commit landed makes no second commit unless it finds a fix to make or an `info` finding not already a bullet.
- `bpe/agents/validator.md` names the inputs and the output format and points at "### Procedure" in `validator-protocol.md` for the procedure; `bpe/agents/final-validator.md` lists only how it differs from `bpe:validator` and points at the protocol's "## Final Sweep" for its tasks.
- `info` is owner-only: a finding is `info` only when it needs the owner, and it carries a required `owner_reason` with one of three values.
  `pre-existing-large` is a defect that was there before the run and whose fix needs a design choice, crosses a spec fence, or reworks code the plan step never touched.
  `decision` is a question the spec does not settle, or a fix that would break the plan step or a fence (a deferral a confirm upheld lands here, and so does one no pass ruled on).
  `environment` is a declared tool that could not run (`rule: mcp-unavailable`).
  The finding's `message` says why in the validator's words, and `validate-findings.py` rejects an `info` finding with no `owner_reason`, or with another value, as a structural error (exit 1).
- Every other defect is at least a `warn`, however minor, when either of two tests holds: the run introduced it, or its fix is small.
  The run introduced a defect when it sits in lines the diff under review adds or changes (`git diff HEAD` for a batch, the branch diff for the sweep).
  A pre-existing defect's fix is small when it stays inside files the batch already touched, or when the validator can state it as a concrete `suggested_fix` of a few lines anywhere inside the spec's `paths:` fence.
  Severity above `warn` is graded as before, by the evidence, the reach, and who consumes the file.
- A preference is not a finding and is not reported.
  A suspicion the validator has not shown is probed until it is a `warn` or a `block` with evidence, or it goes in `notes` and nowhere else; it never becomes a Follow-Up.
- The final sweep's Follow-Ups task reads the owner items the notes file holds and drops each one that no longer holds; one that still holds is reported once, as `info` with its `owner_reason`, because owner reasons come first at the sweep as everywhere; one whose owner reason no longer applies (the fence or plan step that blocked the fix is gone, or the fix has turned out to need no decision) is a `warn` like any other.
  A lesson bullet that still holds stays `info` with `owner_reason: decision`, is never graded `warn` or applied, and is dropped only when the edit it names has been made.
- A linter-sourced finding follows the same rule: it is a `warn` or a `block`, never an `info`.

- A goal run checks a findings block with `validate-findings.py --batch <name>`, which requires `tree` and requires `batch` to equal `<name>` (`sweep` for the final sweep). [D-0001]
  A block that fails only that check exits 4, with the missing or differing key named on stderr; every other exit code is unchanged, and without the flag both keys stay optional, so the validator eval and a run by hand are not affected.
  A validator whose dispatch carries a `Batch:` line runs the script with the flag before it returns and repairs the block.
  The orchestrator runs it with the flag on every block, and exit 4 takes the path an untied block takes: the block is dropped and the validator runs again once.
  A pass has one such rerun: an exit-4 block and a stale or untied block from `check-block` count together, and the second of either kind is a Failure.
- `validate-findings.py` rejects a `block` finding with no `rule` as a structural error (exit 1), with or without the flag, and rejects a `rule` that is present but empty at any severity. [D-0013]

- `full-test-failure` joins `finalize-test-failure` and `mcp-unavailable` as a rule whose `block` finding needs no `evidence`, since the orchestrator builds it from a recorded run. [D-0045]
- A shown bug is a `warn` when it loses, changes, and exposes no data, blocks no action, and corrects itself; every other shown, reachable wrong behavior stays a `block`. [D-0073]
  That `warn` carries `harmless`, an optional finding key that holds the reason in at most 240 characters; `validate-findings.py` rejects `harmless` on a `block` or an `info`, and on a finding with no `rule` or no `{command, expect, observed}` evidence, as a structural error (exit 1). [D-0085] [D-0092]
  The protocol's "## Severity guidance" states the rule, the severity invariants of `bpe/agents/validator.md` and `bpe/agents/final-validator.md` point at it, and a harmless `warn` is still fixed in the pass that finds it, like every `warn`. [D-0073]
  On a finding that sits in the last fix's lines, the validator names the cause and says what could be deleted or merged so that it cannot happen, and suggests a patch only when nothing can. [D-0073]
  A confirm dispatch carries `Dropped:` when the state's `dropped` is set, and the validator reports a dropped case as a `block` under `rule: simplify.dropped-case` when spec.md or the plan step names it, or when the code does not fail safely and tell the user; a drop that holds draws no finding. [D-0091]
  The final sweep gets a pass 4 under the Goal Loop's rule: a `block` at its pass 3 gets a cold fix with `Simplify:` and then pass 4, and a `block` at pass 4 stops the run. [D-0091]
- Planned (0.7.16 grounded plans): `validate-findings.py` accepts a block wrapped in one code fence: when the first non-blank line of its input starts with three backticks, it drops that line and the closing fence line before it parses. [D-0135]
- Planned (0.7.16 grounded plans): `bpe:final-validator` reads the paragraphs of each CLAUDE.md that name a file the branch changed or a directory above one, and reports a sentence the code contradicts as a `warn` with rule `doc.claude-md` and evidence, so the sweep's fix pass corrects it. [D-0124] [D-0129] [D-0130]

### Claim Checks

- `bpe:claim-checker` (`bpe/agents/claim-checker.md`) is a read-only agent that `/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:plan --archive` dispatch cold; it ships `model: opus` and `disallowedTools: Write, Edit, NotebookEdit`, and it dispatches no agents. [D-0051] [D-0053] [D-0060]
- The agent file holds the role, the hard invariants, the two modes, and the report format; the procedure lives in `bpe/references/claim-check-protocol.md`, which also owns the claim kinds, the rule names, and the comparison of a Goals entry against the code. [D-0060]
- In `mode=plan` the agent gets the path of a draft `plan.md`, lists every claim its steps make about existing code, verifies each with a read, a grep, or a command in a scratch copy, and reports the ones that are false or that it could not verify. [D-0052]
- In `mode=spec` the agent gets the spec's path and the names of the entries and bullets to check, and compares each against the code, the docs, and the changelog: an entry's surface, contract, options, and decided rules, each `Planned (ITEM):` sentence against whether the code has since built it, and each `Known gap:` against whether the gap is still open. [D-0052]
- The report is the findings block of `validator-protocol.md` with no schema change: `validator` is `bpe:claim-checker`, `iter` is the pass number, and the block needs no `tree` or `batch`. [D-0054]
  The dispatching skill accepts it only when `validate-findings.py`, run with no `--batch`, exits 0. [D-0054]
- A false claim is a `block` with `command`, `expect`, and `observed` evidence and one of four rules: `claim.false` (existing code does not behave as the step says), `claim.unnamed-file` (a file holds wording the step changes and the step does not name it), `claim.section-rule` (the step breaks a rule stated in the section it edits), and `claim.entry-drift` (a spec sentence does not match the code, in `mode=spec`). [D-0054] [D-0060]
  A claim the agent could not verify is an `info` with rule `claim.unverified` and owner reason `environment`, and the agent emits no `warn`. [D-0054] [D-0060]
  `validator-protocol.md` names that second use of `environment` under its severity guidance, and the validators' severity guidance does not grade a claim checker's findings.
  `file` and `line` point at the code that disproves the claim, and `message` names the step (its section and number) or the entry. [D-0054]
- The agent follows "Probes and the Scratch Copy" in `validator-protocol.md`, and the dispatching skill runs `goal-state.py tree` before and after each dispatch; when the two ids differ, the skill stops, shows `git status`, and writes nothing. [D-0058]
  When `goal-state.py tree` exits non-zero before a dispatch (not a git repository), the skill stops, quotes the stderr line, names `git init`, dispatches nothing, and writes nothing.
- A block that `validate-findings.py` rejects is sent back to the agent once, and a checker that ends with no block is dispatched again once; a second failure of either kind stops the skill with nothing written and tells the user.
- `bpe/README.md` lists the agent and its three checks (the plan check, the brainstorm drift check, and the archive check), and `bpe/references/model-tiers.md` lists it with the agents that ship `opus`.
- Development only: `just claim-eval [runs] [model]` (defaults 3 and `opus`) runs `tests/eval/run_claim_eval.py`, which builds a scratch repo from the seeded `tally` base with `fixture_repo.build_base_repo`, commits the fixture's setup patch (a `docs/exit-codes.md` whose section states its own rule), places the fixture's draft `plan.md` in it, runs the repo copy of the agent in `mode=plan` with `claude -p --plugin-dir ./bpe --model <name> --agent bpe:claim-checker`, schema-checks the block, scores it with `score_findings.py`, and checks that the tree is untouched. [D-0059]
  The one fixture, `tests/fixtures/claims/plan-claims/`, holds a draft `plan.md` with one planted claim of each of the three plan kinds and at least one true claim, and a `key.json` that expects a `block` for each planted claim and forbids any finding on the true one. [D-0059]
  The eval exits 2 when `--model` names a Fable model or `claude --help` lists no `--agent` option, costs tokens, and stays out of `just check`, which runs only the harness tests with a fake claude and `--dry-run`. [D-0059]
  The release target is at least 2 good runs of 3.
  On 2026-12-21 a live run on opus was good on 3 of 3 runs, with every finding within 3 lines of its key line (`.ai-sessions/research/claim-eval-0.7.13.md`).
- `/bpe:plan --archive` is a third dispatcher: it runs the agent in `mode=spec` on the scratch spec after the fold-in, and `claim-check-protocol.md` holds what it does with the block, beside the rules for the other two. [D-0095] [D-0100]
- Planned (0.7.16 grounded plans): `bpe:code-reader` (`bpe/agents/code-reader.md`) is a read-only agent that `/bpe:plan` dispatches cold, one per plan section; it ships `model: opus` and `disallowedTools: Write, Edit, NotebookEdit`, has Bash and no web tool, and dispatches no agents. [D-0122]
  Planned (0.7.16 grounded plans): Its dispatch names the section, that section's Planned sentences, and the path of the evidence file to write, and its procedure and the evidence format live in `claim-check-protocol.md`. [D-0135]
  Planned (0.7.16 grounded plans): It returns quoted lines with `path:line` and command output with hit counts, never a summary of what code does, and for a name or path the section will create it shows that nothing holds that name today. [D-0121] [D-0131]
  Planned (0.7.16 grounded plans): It writes only its evidence file, through Bash, in the scratch directory outside the repo, and its report is the file's path and the count of quotes. [D-0126]
  Planned (0.7.16 grounded plans): It lists, under a heading of its own in the evidence file, each CLAUDE.md sentence its quotes contradict. [D-0124]
- Planned (0.7.16 grounded plans): In `mode=plan` the checker opens a cited line first, and a citation that does not show what the claim says is a `claim.false`; for a claim that carries a command it runs that command and then its own search; and a claim with no citation is searched for as before and is not reported as `claim.unverified`. [D-0133]
  Planned (0.7.16 grounded plans): `Iteration:` is 1, 2, or 3, and on a confirm sent with SendMessage `Previous findings:` may point at the agent's own earlier block, while a cold fallback carries the block in full. [D-0120] [D-0135]
- Planned (0.7.16 grounded plans): In the archive check the dispatch carries a `Docs:` field that names each CLAUDE.md, and a CLAUDE.md sentence the code contradicts is a `block` with rule `claim.doc-drift`. [D-0124] [D-0135]
- Planned (0.7.16 grounded plans): The claims fixture gains a false claim copied from a wrong sentence in the scratch repo's CLAUDE.md and a cited claim whose citation does not support it, each expected as a `block`.
- Planned (0.7.16 grounded plans): `bpe/README.md` and `bpe/references/model-tiers.md` list `bpe:code-reader`.

### Artifact Gate Hooks

- One hook script, `bpe/hooks/artifact-check.py`, is registered twice in `bpe/hooks/hooks.json`: as a `PostToolUse` command hook on the matcher `Write|Edit`, and as a `Stop` command hook, each with a 10-second timeout.
  It reads the hook event from the JSON on stdin, and `bpe/hooks/artifact-check.md` documents it.
  No `PreToolUse` hook is registered.
- The hook acts only in a BPE repo: the working directory is inside a git work tree, and the repo root holds a `spec.md` in the 0.7 layout (`## Invariants` or `## Roadmap / phase log` as an H2 outside a code fence), with or without the legacy line.
  In any other repo, and whenever it cannot run the check (git is missing, the checker script is missing or fails to load, the stdin JSON does not parse, a timeout, an exception), it prints nothing and exits 0.
  A python3 too old to run the checker is one of those cases: on 3.9 the checker crashes and the hook stays silent, and 3.11 is the supported floor.
- The hook holds no rule of its own: its inputs are the hook event on stdin and the three root artifacts, every rule comes from `check-artifacts.py` (it loads that script by path for the layout probe and runs it with `--hard-only` for the check), and its output is failure lines or nothing.
  The git calls and the checker subprocess run under one 8-second deadline; the in-process load of the checker is not timed.
- It checks only `spec.md`, `plan.md`, and `todo.md` at the repo root, a root artifact that is a symlink included.
  A file with one of those names anywhere else (an archive under `.ai-sessions/`, a scratch copy, a fixture under `tests/`) is never checked by a hook.
- On `PostToolUse`, when the written path resolves to one of the three root artifacts, the hook runs the checker on that file (and on `todo.md` after a write to `plan.md`, when both exist) and, on exit 1, hands the hard-failure lines to the model with one line that says to fix them before the turn ends.
  Warnings are never handed over, so a legacy spec is not reported on every edit, and a write that leaves no hard failure produces no output.
  It never blocks or undoes the write, so a change that takes several edits may pass through a failing state.
- On `Stop`, the hook checks each of the three root artifacts that `git status --porcelain` shows as modified, staged, or untracked (and `todo.md` whenever `plan.md` changed), so a file put in place through Bash (the `cp` or `mv` a skill uses for a confirmed spec) is covered and a failure committed before the session is not held against it.
  When one has a hard failure and the stop is not already a continuation of a blocked stop (`stop_hook_active` is false), it blocks the stop and hands over the failure lines and one instruction: fix them, or tell the user which failure stands and why.
  When `stop_hook_active` is true it lets the turn end and shows the user one line per file that still fails, naming its rules, so a failure the model cannot fix never loops.
- A command hook hands text to the model by exiting 2 with the text on stderr (`PostToolUse` and `Stop` both), and shows the user a line through the `systemMessage` field of a JSON object on stdout.
  A live check on 2026-12-11, two Sonnet sessions in scratch repos, confirmed both, and that a repo with no spec gets nothing (`.ai-sessions/research/artifact-hook-0.7.8.md`).
- Tests drive the hook script with JSON on stdin in scratch git repos: a strict spec with a failure (reported, then blocked at stop, then let through on the second stop), a legacy spec (silent), a repo with no spec and a `plan.md` (silent), a non-git directory (silent), a spec under `.ai-sessions/` (silent), a spec replaced through `cp` (blocked at stop), and a clean tree with a failing committed spec (silent at stop).
- A live check on 2026-12-14 covered a spec put in place through Bash: the Stop hook held the turn once and let the second stop through (`.ai-sessions/research/install-check-0.7.10.md`).
- Known gap: no run has covered the hook inside a `/bpe:goal` run, where the `/goal` evaluator is a Stop hook too.

### Stale Install Warning

- `bpe/hooks/install-check.py` is a `SessionStart` command hook, registered in `bpe/hooks/hooks.json` with a 10-second timeout and documented in `bpe/hooks/install-check.md`. [D-0007]
- It compares the `version` in the running plugin's `.claude-plugin/plugin.json` with the `version` of the same plugin in the marketplace checkout, and makes no network call.
  The running plugin's root is `${CLAUDE_PLUGIN_ROOT}`, whose path under the plugins cache names the marketplace; the checkout is that marketplace's `installLocation` in `~/.claude/plugins/known_marketplaces.json`, and the plugin's directory there is its `source` in the checkout's `.claude-plugin/marketplace.json`.
  Versions compare as tuples of integers.
- In a BPE repo (the same test `artifact-check` uses), when the checkout's version is newer, the hook shows the user one line that names both versions and the command `claude plugin update <plugin>@<marketplace>` (`bpe@bpe` for this plugin), and gives the model the same line as context, with a sentence saying that a rule quoted from the installed copy may be out of date. [D-0007]
- It prints nothing and exits 0 when the versions are equal or the installed one is newer, when either file is missing or does not parse, when the plugin root is not under the plugins cache (a `--plugin-dir` session), outside a BPE repo, and on any exception.
  It can warn only from the release that ships it onward, since an older installed copy has no such hook.
  Its reach is limited: `claude plugin update` refreshes the checkout and the plugin together, so the warning fires only after a marketplace refresh that did not update the plugin, and with no network call it cannot see a release the checkout does not hold.
  `SessionStart` also fires after `/clear` and a compaction, so a long session may see the line again.
- The hook shows the user its line through `systemMessage` and reaches the model through `hookSpecificOutput.additionalContext`, both in one JSON object on stdout.
  A live check on 2026-12-14, a headless Sonnet session in a scratch repo, confirmed that the model receives the context line and that the harness receives the `systemMessage` (`.ai-sessions/research/install-check-0.7.10.md`).
- Known gap: the stale-install line has not been seen displayed on a user's screen, since the live check ran headless.
  Tests drive the script with a hook event on stdin and a scratch plugins directory: a newer checkout (one line to each reader), equal versions, a missing checkout, an unparsable version, a `--plugin-dir` root, and a repo with no spec (silent in each).

### Context Checkpoint

- The `context-check` hook is a `PostToolUse` command hook on the matcher `Agent|SendMessage`, registered in `bpe/hooks/hooks.json` with a 10-second timeout.
  It fires after every such call in any session where the plugin is enabled, so warm fix and finalize continuations produce a reading too.
- It injects one `additionalContext` line, `Context: NN% of 1000000`, where NN is a rounded integer percent.
- The reading comes from the last parent-transcript entry of type `assistant` that has a `message.usage` object, skipping sidechain (subagent) entries.
  It sums `input_tokens`, `cache_read_input_tokens`, and `cache_creation_input_tokens` and leaves out output tokens.
- The window is fixed at 1,000,000 tokens whatever the model.
  A model with a smaller window gets a low reading and no checkpoint, and fails at its own limit, where the interruption check recovers the batch.
- The hook fires when the call returns its result: after the report for an `Agent` call that returns it, and at launch for a `SendMessage`, whose report arrives later as a task notification (measured over 27 dispatches in the 2026-12-09 loop eval, `bpe/hooks/context-check.md` "## When It Fires").
  The reading covers context up to the request that made the call, or the API response before it when that entry is not yet written, and excludes the call's report; it never trailed a further dispatch.
- The orchestrator checkpoints when the latest reading is 90 or more after a verified finalize, or 95 or more after any dispatch whose playbook steps have passed.
  It never checkpoints while a dispatch is outstanding, and no reading means no checkpoint.
- A checkpoint echoes a block starting `CHECKPOINT:` that holds the reading and the last commit, followed by "Run /clear, then /goal @goal.md.", and then stops with no dispatch and no RESUME block.
- Resume reads the state file.
  A checkpoint after a verified finalize loses nothing.
  A checkpoint mid-batch leaves a dirty tree that the fresh context continues only when the state file vouches for it, else resets.
  A checkpoint during a sweep fix reruns the sweep from pass 1.
- The hook fails open: it always exits 0, never blocks the tool call, and prints nothing on a missing field, an unreadable transcript, malformed JSON, no usage entry, or any exception.
  It also imports on Python 3.9.

### Run Report

- `goal-run-report.py SESSION_JSONL [--since ISO] [--until ISO] [--repo PATH]` measures one `/bpe:goal` run and prints Markdown tables to stdout.
- It reads the parent transcript and the subagent transcripts at `<session>/subagents/agent-<agentId>.jsonl`.
  `--since` and `--until` are inclusive ISO 8601 UTC bounds, and a bound with no offset is read as UTC.
  `--repo` (default: the current directory) is read only for Found After Finalize.
- It prints counts, token totals, times, agent types, models, and dispatch descriptions, and never message bodies.
- It exits 0 when the report is written, and 1 when the transcript is missing or a bound is not a valid timestamp.
- Each `SendMessage` continuation's subagent entries are attributed to the window from its dispatch to the next dispatch to the same agent id.
  A continuation's kind comes from its summary's first word, then a `Mode:` line, then the message's first word, then `other`.
  An `Agent` dispatch's kind is its description's first word (implement, validate or re-validate (both shown as validator), fix, finalize, sweep), else `other`.
- Per-Dispatch columns: Start (UTC), Agent (with a continuation marker and an unresolved target shown raw), Model, Kind, Dispatch, Min, Turns, API responses (unique message ids), Tools, Cache-read, Cache-create, Output.
- By Kind columns: Kind, Dispatches, Minutes, Cache-read, Cache-create, Output, with an "all subagents" total row.
- By Batch opens a batch at each implement-kind `Agent` dispatch.
  Dispatches before the first implement form `unassigned`, and the first sweep or final-validator dispatch after the last implement starts `sweep`.
  A batch is named from a validator block's `batch` field, else `batch-<n>`.
- By Batch columns: Batch, Implement dispatch, Passes, Pass 3 (`yes` at 3 or more), Stop, Minutes, Cache-read, Output, and Idle min (gaps over 10 minutes after a dispatch, charged to the batch of the dispatch that ended).
- Passes counts validator and sweep-review dispatches, and a continuation is never a pass.
  Review dispatches of one batch whose prompts carry the same `Iteration:` line are one pass, whatever sent them again (a cold redispatch after a failed length-cap resend, a stale block, a report-less validator, or a voided pass), and a cold implement inside the batch starts the count over.
  A review dispatch with no `Iteration:` line is a new pass unless it follows a continuation to a validator.
- Stop lists every stop in the batch's window, in order and comma-separated: `resume`, `checkpoint`, or `cap` for each orchestrator message that holds the RESUME block's first line, a line starting `CHECKPOINT:`, or "dispatch cap reached", with a label repeated before any further dispatch of the batch counted once.
- Found After Finalize counts the final sweep's `block` and `warn` findings, deduplicated on file, line, and rule, against the batch that introduced the code.
  A finding with a line goes to the batch commit `git blame` names; any other goes to the newest batch commit that touched the file; the rest are `unattributed`.
  A `--repo` that is not a git repository prints a one-line note instead of the table.
- Orchestrator columns: Assistant turns, API responses, Cache-read, Cache-create, Output, Compactions (`compact_boundary` entries), and Stop-hook rejections.
- A stop-hook rejection is a `goal_status` with `met` false that follows a message announcing a stop, or a `stop_hook_summary` with `preventedContinuation` true.
  Each stop message counts at most once; a "not met" after an ordinary turn and the sentinel `goal_status` written when a goal is set are never counted.
- It reads a subagent's report from the parent transcript in either shape: an `<agent-message>` frame in an interactive session, or, in a headless run, the `Agent` call's tool result after the hand-back line and a `<task-notification>` entry for a continuation; so a headless run's batches carry their names and Found After Finalize sees its sweep findings.

### Review Pages

- `/bpe:review [spec | plan | todo]` renders `spec.md`, `plan.md`, or `todo.md` from the project root as an HTML review page and serves it from a background server.
  With no argument it picks the most recently modified of the three, and with none present it says so and stops.
- The page is split into decision units: the smallest piece a reviewer would accept, tweak, redirect, or kill on its own, one `<section>` with one set of verdict controls each.
  The skill splits toward more units and never bundles independent proposals into one.
- Related units sit under a heading divider (`review-section--heading`) that has no controls and is not collected; the table of contents is exactly two levels, and a final Overall block holds one global comment.
- In `spec.md`, each goal, non-goal, constraint, and open question that warrants a ruling is its own unit.
  When Goals is in the entry form, each `### <Feature>` entry is one unit and the Feature Status table is one unit, and `Planned (ITEM):` and `Known gap:` sentences carry distinct visible tags.
- In `plan.md`, each step is one unit, each `**Batch:**` is a cluster, and each batch boundary is its own unit; in `todo.md`, tasks group under one divider per section with clickable checkboxes.
- Each unit offers four verdicts with fixed values: `ship` (Ship it), `update` (Close, but update), `redirect` (Completely off, do this instead), and `reject` (Absolutely reject and delete); a unit with none chosen saves as `unset`.
- Save is blocked until every `update`, `redirect`, and `reject` unit has a comment, and the page scrolls to the first unit missing one.
  Choosing Ship it disables and clears that unit's comment box.
- The server injects the save, scroll-spy, progress-bar, decision-coloring, and comment-lock script, and inlines `review.css`, Tailwind, and Mermaid 11 into the page head; the skill fills a fixed HTML skeleton and does not restyle the page chrome or write its own save logic.
- The server adds Copy JSON and Download JSON buttons next to Save; neither runs the missing-comment check, and a Save that fails on the network downloads the feedback instead.
- `review-server.py <html-path> <feedback-path> <source-markdown-path> [--bind <address>]` binds the local Tailscale IPv4 by default.
  When that address cannot be resolved (no `tailscale` on PATH, the probe times out or the daemon is down, or no IPv4 is returned) it exits 1 with the reason on stderr and never falls back to loopback or `0.0.0.0`.
- `--bind <address>` overrides the tailnet bind, for example `--bind 127.0.0.1`; only a `127.0.0.1` bind opens the browser, and any other bind prints the URL to open on another device.
- The port starts at 9000 and counts down to the first free port, trying 50 ports (9000 to 8951) before it exits 1.
- One server runs per artifact: the PID file `/tmp/bpe-review-<key>.pid` and URL file `/tmp/bpe-review-<key>.url` are keyed by the first 8 hex characters of the sha256 of the source file's real path.
  A new review of the same file stops the earlier server with SIGTERM, while reviews of other files keep running.
- The page HTML lives at a `mktemp -u -t bpe-review-XXXXXX.html` path, and the feedback path is the same path with `.html` replaced by `-feedback.json`.
- `GET /` and `GET /index.html` serve the page, `POST /save` writes the feedback, and any other path returns 404. [D-0109]
  A body that is not JSON, or that fails the shape check (each section needs string `id`, `heading`, `decision`, `comment`, with `decision` one of the five values, and `global_comment` a string), gets HTTP 400 and nothing is written.
- The feedback JSON holds `sections` (a list of `id`, `heading`, `decision`, `comment`), `global_comment`, `artifact_path` (the source path, added by the server), and `saved_at` (an ISO timestamp, added by the server).
  The server shows a Saved page and exits 5 seconds after a good save, removing its PID and URL files only when the PID file still names it.
- `/bpe:apply-review [feedback-json-path]` reads the given file, or the newest `${TMPDIR:-/tmp}/bpe-review-*-feedback.json`, and asks before using feedback whose `saved_at` is more than 24 hours old.
- It summarizes counts, then lists non-ship units most destructive first (`reject`, `redirect`, `update`, `unset`), plus any `ship` unit that carries a comment, and changes nothing until the user says yes.
- `update` rewrites the unit from the comment and keeps its structure; `redirect` replaces the unit with what the comment describes; `reject` deletes it and checks for references to it; `unset` with a comment counts as `update` and without one is left alone; `ship` is left alone, and a `ship` comment is surfaced and never dropped silently.
- It applies `global_comment` across the artifact, edits one section at a time without rewriting the file unless the global comment asks for it, and runs `check-artifacts.py` on an edited `spec.md`, `plan.md`, or `todo.md`.
- Known gap: the page HTML is written by the model on every run, so its markup can drift and drop attributes the injected script keys on, tracked in #17 (deferred).
- `/bpe:review spec` shows only the units whose text the diff touches: against HEAD when `spec.md` has uncommitted changes, and otherwise against `goal-state.py base`. [D-0105] [D-0108]
  The page says what it was compared against and how many units are hidden. [D-0108]
  `--all` shows every unit, and so does a spec with no changes, an untracked spec, and a repo where `base` finds no default branch. [D-0108]
  `plan.md` and `todo.md` are always shown whole, `/bpe:apply-review` applies feedback for the units shown and is otherwise unchanged, and `review-server.py` is not changed, so wording tests cover this. [D-0108]

### Session Records

- `## Goal Context` appears only when a `/goal` ran in the session, with Condition, Mode (`step`, `section`, or `full`), Outcome (`converged`, `cleared by user`, `failed: <reason>`, or spun without converging), Turn count, Subagent dispatches, and Steps completed.
  An unknowable field is left out.
- `/bpe:commit-message [focus hint]` reads `git status`, the staged diff, the unstaged diff, and recent log, and writes a message about the staged changes only to `commit-msg.md` at the repo root.
- The message has an imperative subject of about 50 characters (72 at most) with no trailing period, a blank line, and a body wrapped near 72 that leads with why; it matches the repo's existing log style and carries no AI-attribution trailer unless asked.
- `/bpe:commit-message` never commits, never bumps versions, and appends `commit-msg.md` to `.gitignore` when it is missing, saying so.
- `/bpe:wtf-wid` prints one block of at most 30 lines and 144 characters per line with rows Problem, Repo, Status, Last, Next, and the optional Why, Open, and Refs, with no framing text before or after.
- `/bpe:wtf-wid` takes the current conversation first, then git state, then the newest handoff, `todo.md`, `plan.md`, and `spec.md`, then MEMORY.md.
  With no live context it falls back to the newest handoff, then `todo.md` and the notes file, then the branch and last commit, and its first line names the source.
- `/bpe:handoff create [focus]` writes `.ai-sessions/handoffs/handoff-{YYYYMMDD}-{HHMM}-{slug}.md` (slug `general` when there is no focus) with Current State, Open Decisions and Blockers, an optional Suggested Goal line, Suggested Skills for the Next Session, and Pointers, Not Content.
  A handoff points at durable artifacts by path, URL, or SHA and does not copy their content.
- An empty argument runs create with no focus, and any first word other than `create`, `continue`, or `close` is read as a focus for create.
- `/bpe:handoff continue` reads a handoff (asking which when several exist, newest by default), summarizes it, invokes its suggested skills, and waits for the user to confirm direction; it never deletes the file.
- `/bpe:handoff close` deletes a handoff only on explicit confirmation and leaves any others in place.
- `/bpe:execute-plan` does not read handoffs itself; it points the user at `/bpe:handoff continue` when one is present.
- A retro names a defect the session introduced as unfinished work under Key Actions, never as a follow-up, and suggests fixing it before the commit.

- No skill, agent, or commit step writes a session summary as part of a commit. [D-0019]
  `/bpe:session-summary` runs only when asked, as a retro of the session, and writes `.ai-sessions/retro/session-{YYYYMMDD}-{HHMM}-{slug}.md`, with the timestamp from `date +%Y%m%d-%H%M` exactly and a 2 to 3 word kebab-case slug, or `mixed-work` when the session had no single focus. [D-0020] [D-0033]
  `.ai-sessions/retro/` is gitignored; the skill adds the line when it is missing and says so.
  The retro holds a header (Date, Duration, Conversation Turns, Estimated Cost, Model), then Key Actions, a Prompt Inventory table (prompt, action, outcome), Efficiency Insights, Process Improvements, and Observations.
  It carries no owner items, deviations, or skill suggestions, writes no lesson file, and asks nothing about archiving; a lesson is proposed as an edit, by the rule below.
- A lesson is kept by changing the instruction that would have prevented the mistake: the agent names the file that acts on it (the project `CLAUDE.md`, a rules file, or a skill or reference of the project) and proposes the edit as a diff. [D-0072]
  `/bpe:execute-plan` and `/bpe:session-summary` make such an edit only on a yes, and a goal run records it as an owner item instead. [D-0072]
  `session-management.md` owns the rule under "### Keeping a Lesson".
  The heading sits under "## Integration with BPE Workflow", and its text and level are unchanged, so the five places that point at it by name still do; the reference describes no lessons file, and neither its directory listing nor its Purpose section names one. [D-0072]
  There is no lessons command and no lessons file format, and `/bpe:handoff` points at no lessons file. [D-0072]
- `.ai-sessions/notes.md` is the notes file of the plan in progress: committed, written only when there is an entry, and deleted when the plan is archived. [D-0025] [D-0027] [D-0033]
  It holds two sections, each present only when it has an entry.
  The file has no title line.
  `## Deviations` holds one `### <plan section>, Step N` heading per deviating step, with `- Plan said:`, `- Deviated:`, and `- Impact:` bullets.
  `## Owner Items` holds one bullet per owner item, `- <file>[:<line>] (<rule>, <owner_reason>): <message>`, and never something the run could have fixed.
  `session-management.md` owns the format, and `plan.md` and `todo.md` keep their own jobs: neither carries a deviation or an owner item. [D-0024]
  `/bpe:plan --regen` deletes it with the plan it belonged to, after listing its entries and one yes. [D-0034]

### Issues

- An agent-ready issue has an imperative one-line title and `## ` sections in this order: What Is Wanted (required), What We Already Know (required), Prior Research and Thoughts (optional), Changes, File by File (optional), Out of Scope (optional), Acceptance Criteria (required).
- An optional section with nothing to say is left out rather than filled with "none", and a present section keeps its position.
- Acceptance Criteria is a checklist whose items can each be checked true or false by running or reading something.
- `.github/ISSUE_TEMPLATE/agent-ready.md` carries the same headings in the same order, and a test keeps it in step with `bpe/references/issue-format.md`.
- `render-artifact.py issue` reads a JSON object with `title` and `sections` (heading to body) on stdin and prints the title line, then each present section in the format's order.
  It reads the section list and which sections are required from `issue-format.md` at run time, and exits 1 on an unknown heading, a missing required section, an empty body, or a title that is empty or more than one line.
- `/bpe:new-issue [topic]` drafts from the argument and the conversation, asks one question at a time only for a required section it cannot fill, and adds an optional section only when there is real content for it.
- `/bpe:new-issue` shows the full rendered draft and posts only on an explicit yes, through `gh api repos/{owner}/{repo}/issues` with the title and body read from `mktemp` files outside the repo, never with the title on the command line; anything other than yes posts nothing.
- `/bpe:gh-issue <number>` fetches the issue with `gh issue view`, reads the code it touches, and tries to reproduce it with existing tests or new tests; when it cannot reproduce the problem it explains and stops.
- `/bpe:gh-issue` routes to plan when the issue has the three required sections in order with optional ones in place and checkable acceptance criteria, and to brainstorm in every other case after naming what is missing; it never refuses an issue for not conforming.
- On the brainstorm route with an existing `spec.md` it enters brainstorm merge mode scoped to the issue.
- On the plan route with a spec whose Goals has a Feature Status table, it first writes the change as `Planned (ITEM):` sentences and a new `**Upcoming:**` item named for the change (never for the issue number alone), checks the scratch spec with `check-artifacts.py`, writes it, and then plans that item.
  Without such a table, or without a spec, it plans from the issue directly.
- `/bpe:new-issue` and `/bpe:gh-issue` are for work the owner asked to track, and no skill proposes filing an issue for a defect the current work introduced or could fix in a few lines; `bpe/references/issue-format.md` states the rule once and the skills point at it.
- On the plan route `/bpe:gh-issue` moves the checked scratch spec into place under the Spec Authoring write rule, with no question when git holds the version it replaces. [D-0106] [D-0107]

### Setup and Model Tiers

- `/bpe:init` takes no argument and prepares a repo for the `/bpe:goal` pre-flight; it first reports the repo root, the relevant `.gitignore` lines, `.ai-sessions/`, and `spec.md`.
- It offers, one at a time, to add `commit-msg.md` and `goal.md` to `.gitignore`, to create `.ai-sessions/`, and to resolve the verification command (the spec's `**Verification command:**` line first, then `pyproject.toml` gives `pytest -q`, `package.json` gives `npm test --silent`, `Cargo.toml` gives `cargo test --quiet`, `go.mod` gives `go test ./...`, then the user's answer).
  It offers to record the command as `**Verification command:**` in the spec's `## Available tooling` when that line is absent, through the scratch, check, diff, and confirm path, and never changes an existing line.
- `/bpe:init` never edits skill or agent frontmatter, never switches the session model or edits `settings.json` or `settings.local.json`, never commits, stages, or pushes, and makes every write only after a yes.
- A model comes only from a skill's or agent's frontmatter, or from the session for a skill or agent with no `model:` line; nothing in the plugin reads a per-user model setting, and there are no model profiles, no `bpe.local.md`, and no profile hook.
- Skills on the session's model (no `model:` line): `apply-review`, `brainstorm`, `plan`, `retrofit`, and `review`.
  Skills pinned to `sonnet`: `commit-message`, `execute-plan`, `gh-issue`, `goal`, `handoff`, `init`, `new-issue`, `session-summary`, and `wtf-wid`, so a mechanical turn does not run on the session's stronger model.
- Agents: `validator` ships `opus`; `step-executor` and `cheap-research` ship `sonnet`; `final-validator` carries no `model:` line, so the final sweep runs on the model of the session that runs the goal loop, and a loop eval's sweep runs on the eval's `--model`.
  A default subagent model set in Claude Code's own settings overrides that inheritance.
- `bpe/references/model-tiers.md` holds the shipped tiers and the dated Recommended Tier Map as a table, as advice for choosing a session model with `/model`; `tests/test_skill_models.py` keeps the lists above and the frontmatter in step.
- `disable-model-invocation: true` is set on `apply-review`, `brainstorm`, `execute-plan`, `gh-issue`, `goal`, `handoff`, `init`, `new-issue`, `plan`, and `retrofit`; only `commit-message`, `review`, `session-summary`, and `wtf-wid` can be started by the model.

- `/bpe:init` reads the spec's line before the manifest, never changes an existing line, and does not offer the two quick lines. [D-0039]
- Nine skills pin `sonnet` and five run on the session's model, and `bpe/references/model-tiers.md` and `tests/test_skill_models.py` hold the same two lists. [D-0072]
- `claim-checker` joins `validator` as an agent that ships `opus`, and `tests/test_skill_models.py` holds it with the others. [D-0053]
- Planned (0.7.16 grounded plans): `code-reader` ships `opus` beside `validator` and `claim-checker`, and `tests/test_skill_models.py` holds it with them. [D-0122]
- Planned (0.7.16 grounded plans): The release bumps `version` in `bpe/.claude-plugin/plugin.json` to 0.7.16. [D-0113] [D-0125]

### Validator Eval

- Development only: `tests/eval/` and `tests/fixtures/seeded/` do not ship, and a run measures the repo copy of `bpe:validator` against six seeded fixtures with known answers.
- The fixtures share a clean base project, `tally` (a stdlib CLI that sums `name,amount` CSV rows), and plant defects only in `.patch` files.
  A scratch repo commits the base, commits each `setup` patch, and applies `change.patch` uncommitted.
- `first-review` (review pass): an unchecked-`int()` class at two sites in `tally/by_name.py` (lines 32 and 57) as one `block`, a double sum at line 74 as `block`, a stale README line as `warn`, and an unreachable divide by zero at line 109 that must draw no finding (a cap of `none`).
- `fix-regression` (confirm pass over a committed copy of first-review's change): the fix drops negative amounts, and the validator must report `tally/ledger.py` line 81 as `block`.
- `nit-behavior` (confirm pass): a README typo fix that also changes the empty-file exit code from 0 to 1, which the validator must report at `tally/cli.py` line 46 as `block`.
- `key.json` holds `pass` (`review` or `confirm`), `setup`, `previous_findings` (confirm only, valid under `validate-findings.py`), `expected` items (`id`, `severity`, `file`, `line`, `scope`, `sites`, `probe`, and the optional `reference_fix`, `min_severity`, `owner_reason`, and `harmless`), and `forbidden` items (`id`, `file`, `max_severity`, and the optional `line`, `reason`, and `probe`; the scorer ignores `reason` and `probe`, and a test runs the probe). [D-0079]
  Each `probe` exits non-zero while its defect is present and 0 after its reference fix.
- Scoring: an instance item matches a finding in the same file within 3 lines at the same severity (at or above it when the item carries `min_severity`), carrying the item's `owner_reason` when it names one; a class item matches a `class` finding at the same severity that lists every site; a finding with only `sites_command` always misses; a forbidden item is violated by a finding on it above `max_severity`, where `none` forbids any finding and an item with no `line` covers its whole file; extras never fail; a score passes with no misses and no violations.
- A run builds the scratch repo, records it with `goal-state.py snapshot`, runs `claude -p --plugin-dir ./bpe --model <name> --agent bpe:validator` with the installed `bpe@bpe` disabled for that child process only, extracts and schema-checks the findings block, scores it, and runs `goal-state.py compare`.
  A `claude` whose `--help` lists no `--agent` option is a setup problem, and the script exits 2, in a dry run too.
  A good run passes the key and leaves the tree untouched.
- Options: `--runs` (3), `--fixture` (all), `--min-pass` (2, or 1 when `--runs` is 1, between 1 and `--runs`), `--timeout` (900 seconds per call), `--dry-run`, `--claude` (`claude`), `--model` (`opus`), `--output-dir` (none; saves `<fixture>-run<N>.json`).
- Exit codes: 0 when every fixture reaches `--min-pass` good runs, 1 when one falls short, 2 for bad options or a setup problem; a timeout, `claude` error, missing block, or invalid block is a failed run, not an abort.
- The report prints the requested model, a table, then per run the model ids, tokens, cost, and turns the session reported, a `MODEL MISMATCH` line when no id contains the requested name, matched, missed, and violated items, every finding, and any tree change.
- `just validator-eval [runs] [model]` (defaults 3 and `opus`) calls a model and costs tokens, so it stays out of `just check`; `just check` only checks that the fixtures are well formed and that `--dry-run` exits 0.
  The release target is at least 2 good runs of 3 per fixture.
- `tests/eval/build_fixture_patches.py --output-dir <dir>` rebuilds six of the committed patches (first-review's `change.patch`, `fix-class.patch`, `fix-bug.patch`, and `fix-readme.patch`, and fix-regression's `first-review.patch` and `change.patch`) in a scratch repo, with git isolated from the user's configuration, and `tests/test_build_fixture_patches.py` keeps them byte-identical to the committed ones; it does not build `fix-regression/fix-negatives.patch`.
- `linter-use` (review pass): a `--min` option that returns a literal exit code; its key declares one linter, `tests/eval/lint_tally.py` (rule `tally.exit-literal`), and holds one `warn` that only that linter reports, so the eval measures the validator's use of a section's tools.
  A key's optional `linters` list fills the eval prompt's `Linters:` line, with `{eval_dir}` replaced by the absolute path of `tests/eval`; the other five fixtures declare none. [D-0080]
  The validator reads its linters from the dispatch's `Linters:` field, with plan.md as the fallback, which is what lets a scratch repo with no plan.md declare one.
- `run_validator_eval.py` and `run_loop_eval.py` exit 2 when `--model` names a Fable model (the value contains `fable`, in any case), in a dry run too, so an eval never spends Fable; both default to `opus`.
- On 2026-12-10 a live run on opus was good on 12 of 12 runs, 3 of 3 for each fixture (`.ai-sessions/research/validator-eval-0.7.7.md`).
- `fix-now` (review pass) measures the grading rule: its diff holds a trivial defect the diff introduces, a small pre-existing defect in a file the diff touches, and a large pre-existing defect in code the diff does not touch.
  Its key expects a `warn` or above for each of the first two and caps the third at `info` across its whole file, so a run is good when both fix-now defects are found and nothing at the large one is graded above `info`; reporting the large one as `info` with any owner reason is good, and so is not reporting it, because the defect fits two owner reasons and nothing in the reviewed diff leads to it.
  No shipped key uses `owner_reason` on an expected item; the scorer keeps it for a key that needs an owner item to be required.
- On 2026-12-12 a live run on opus was good on 14 of 15 runs and on at least 2 of 3 for each of the five fixtures: `fix-now` was 3 of 3, and one first-review run reported the class defect as a single instance (`.ai-sessions/research/validator-eval-0.7.9.md`).

- On 2026-12-14 a live run on opus, with the five fixtures unchanged, was good on 14 of 15 runs and on at least 2 of 3 for each fixture (`.ai-sessions/research/validator-eval-0.7.10.md`). [D-0010]
- On 2026-12-20 a live run on opus, with the five fixtures unchanged, was good on 15 of 15 runs (`.ai-sessions/research/validator-eval-0.7.12.md`).
- A sixth fixture, `harmless-bug` (review pass), holds one shown bug that meets the harmless rule and one that loses a row: the first must come back as a `warn` that carries `harmless` and never as a `block`, and the second as a `block`. [D-0092]
- On 2026-12-23 a live run on opus was good on 17 of 18 runs, with `harmless-bug` at 3 of 3 and every fixture on at least 2 of 3 (`.ai-sessions/research/validator-eval-0.7.15.md`). [D-0092]

### Rule Audit

- The rule audit is a one-time record and not a standing artifact: `.ai-sessions/research/rule-audit-0.7.10.md` holds what an audit of every skill, reference, agent file, template, and hook doc found. [D-0001] [D-0016]
  The note is not tested, kept current, or read by a skill or an agent; a later audit is a new dated note.
  The 2,836 rows it was drawn from are not kept in the tree; they stay in the branch's history at commit `81e0bd0` (`tests/rules/inventory.json`). [D-0018]
- A rule gets a gate only where a gap could lead to a wrong implementation. [D-0017]
  Most rules stay prose: gating every rule would make a deterministic engine that hinders the model and that nobody can read, so the aim is just enough guardrails to build with.
  Among the rules that pass that test, a gate also needs a script that can decide it by exact comparison from an artifact, a report, or state that already exists; a point that already runs where the check fits (a script a skill or the orchestrator already calls, the `artifact-check` hook, or a test) without denying a tool call; and a recorded run that broke it. [D-0004]
- The note holds the audit's counts by class, the candidates sorted by that test (the ones a gap in which could cause a wrong implementation, each with its evidence, and the ones that only leave an untidy record, each with the reason it earns no gate), the paths the audit found untested or unchecked, and the method: class a rule by where its trace is, and call a rule enforced only after breaking it in a scratch copy and seeing its gate fail.
  It names for the owner only the candidates that pass the test; none is added to the plan's scope and no issue is filed for one.
- No test, checker, renderer, or rendered view of the audit is kept: `tests/rules/` and `tests/test_rule_inventory.py` are removed, so no executor or validator has to read or update a file that grows with the plugin. [D-0016] [D-0017]
- #65 is closed by the release's pull request: its inventory criterion is met by the note and the rows in the branch's history, and the pull request says that its last criterion (one issue filed per package) is replaced by the note's list for the owner. [D-0001]

## Non-goals

- Per-domain plan templates (ansible, slides, skills, curriculum, tutorials). One generic Task template carries the domain in its Tooling and Verify sub-steps.
- A third, feature-lite plan template. Two templates are enough; a step leaves out the wiring phase when it does not apply.
- Enforcing the session model on follow-up turns of a multi-turn skill. A skill's `model:` field is per-turn in Claude Code, so tiers are advisory after turn one.
- Tool discovery with no opt-out. External discovery is on by default and `--no-discover` skips it.
- A post-implementation quiz. It breaks autonomous mode, and `/bpe:wtf-wid` and `/bpe:review` cover the intent.
- A validator that writes to the tree, or any second writer beside the executor. A validator may run code in a scratch copy and may suggest or prove a fix; the executor applies it.
- A catalog of defect types in the plugin.
- `/bpe:init` switching the session model or editing `settings.json`.
- A final sweep from `/bpe:execute-plan`. Interactive mode has no sweep.
- An orchestrator that clears or compacts its own context. Only the user runs `/clear`.
- A hook that denies or rewrites a write before it lands: an artifact change often takes several edits, so the gate is at the end of the turn and never on a single call.
- Filing an issue automatically for an owner item: an issue exists only when the owner asks for one.
- A hook that refuses a `sleep` or a timer in an executor's command, or denies any other tool call: the report gate catches what such a command would hide. [D-0001] [D-0013]
- A network call from a hook or a script to find the latest release: the stale-install warning reads the local marketplace checkout only. [D-0013]
- Updating the installed plugin automatically: the warning names the command and the owner runs it. [D-0013]
- A script that reads plan prose and decides whether a claim is true: the claims pass is an agent's read with evidence, and a script checks only the shape of its report. [D-0059]
- Re-running the claims pass at execute time: claims are checked at plan time, and the only check at execute time is a `Check first:` sub-step the plan wrote. [D-0059]
- A stub lessons command that prints a retirement message: the retired command stops resolving. [D-0071]
- A shipped skill or hook removing `lessons.md` from a repo by any path other than `/bpe:retrofit --resync` on the user's yes. [D-0071]
- Resync deleting an untracked `lessons.md` or `lessons-pruned.md`: git could not bring it back. [D-0071]
- A setting for the number of validator passes. [D-0090]
- A pass 5, or a second simplify round after pass 4: a `block` at pass 4 goes to the owner. [D-0090]
- A line-count gate on a simplify round: a simpler design can be longer, so the count is reported and never decides. [D-0090]
- Simplifying code the batch did not touch: a large pre-existing defect is an owner item. [D-0090]
- A setting that brings the spec diff confirm back: `/bpe:review spec` is the review, and git holds the old version. [D-0108]
- A `check-artifacts.py` rule that judges the citation form of a plan claim: a script cannot tell a claim from a new name, and the cold checker reads each citation. [D-0134]
- A fact sheet written by the brainstorm's drift check for the plan to read: it is one more document standing in for the code. [D-0134]

## Component boundaries

- **Skills** (`bpe/skills/<name>/SKILL.md`): one per slash command, the only entry points a user types.
  A skill reads the user's arguments and the repo, and writes artifacts or dispatches agents.
  It owns its own procedure and points at references for every shared rule.
- **Agents** (`bpe/agents/`): the subagents the goal loop and the discovery passes dispatch.
  `step-executor` is the only agent that edits the tree and commits; `validator` and `final-validator` read the tree and return a findings block; `claim-checker` reads a draft plan or named spec entries against the tree and returns a findings block; `cheap-research` reads the web and returns a list.
  Input is a dispatch prompt; output is one report block the orchestrator parses.
- **References** (`bpe/references/`): the contracts skills and agents read at run time through the plugin root.
  `session-management.md` owns every format under `.ai-sessions/` and the layout of spec.md; `validator-protocol.md` owns the findings schema and the Orchestrator Playbook; `step-executor-protocol.md` owns the executor's modes and reports; `claim-check-protocol.md` owns what a claim is, the claim rules, the comparison of a Goals entry against the code, and what a skill does with the checker's block; `issue-format.md` owns the issue sections; `model-tiers.md` owns the shipped tiers and the dated tier map.
- **Scripts** (`bpe/scripts/`): the deterministic parts.
  `check-artifacts.py` and `render-artifact.py` check and render fixed-shape artifacts; `validate-findings.py` checks a findings block; `goal-state.py` holds the loop's tree tuple and state file; `goal-run-report.py` measures a run from its transcripts; `review-server.py` serves the review page.
  Each takes arguments or stdin and answers with stdout and an exit code, so a skill or an orchestrator can branch on it.
- **Hooks** (`bpe/hooks/`): `context-check` reports how full the orchestrator's context is after each dispatch, and `artifact-check` takes a hook event on stdin and the three root artifacts as its only inputs and outputs failure lines or nothing.
  Neither denies a tool call; `artifact-check` can hold the end of a turn, once per failure.
- **Templates** (`bpe/templates/`): the `string.Template` files `render-artifact.py` fills.
- **Development harness** (outside `bpe/`, not shipped): `tests/` with the `just check` gate, the seeded validator fixtures and eval under `tests/fixtures/seeded/` and `tests/eval/`, CI, and this repo's own BPE artifacts (`spec.md`, `plan.md`, `todo.md`, `.ai-sessions/`).

The artifacts are the seams between components: `spec.md` (written by the authoring skills, read by planning and the validators), `plan.md` and `todo.md` (written by planning, read by execution and the loop), `goal.md` (written by `/bpe:goal`, read by `/goal`), the findings block (written by validators, checked by `validate-findings.py`, read by the orchestrator and the executor), and the notes file (written by the executor when a step deviates or a review leaves an owner item, read by every later step and by the sweep, and drained into `spec.md` at the archive).

## Success criteria

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- Every `/bpe:<name>` skill in `bpe/skills/` resolves in a session that loads the plugin.
- `check-artifacts.py` exits 0 on the spec.md, plan.md, and todo.md the skills write, and a rendered goal.md is under 4,000 characters.
- A `/bpe:goal` run on a small project converges: every todo item checked, one signed commit per batch, a clean tree, and a final sweep with no block or warn.
- `just validator-eval` shows the validator good on at least 2 of 3 runs for each seeded fixture, with the scratch repo untouched.
- `just claim-eval` shows the claim checker good on at least 2 of 3 runs for the claims fixture, with the scratch repo untouched.
- No phrase in `tests/retired-phrases.txt` appears under `bpe/`, `README.md`, or `CLAUDE.md`.
- A reader can tell what the plugin does from `## Goals` here, and how it is built from `CLAUDE.md`, without either repeating the other.
