# BPE Plugin

## Starting context

Recorded 2026-12-08, when this spec was migrated to the canonical layout, in answer to "Where are you starting from with BPE right now?":

I use bpe all the time and I'm trying to get all the bugs I've identified patched before I continue work. I've actually halted work to get this patched as there were massive inefficiencies and bugs with it

## Project overview

BPE (Brainstorm-Plan-Execute) is a Claude Code plugin that runs software and non-code work through one discipline: a permanent spec, a plan of small steps written as prompts, and execution one step at a time or in an autonomous loop with a review gate.
It ships as the single plugin `bpe` in a one-plugin marketplace, so the install target is `bpe@bpe`.
The plugin is mostly Markdown that instructs an agent (skills, agent prompts, and reference contracts), with a small set of standard-library Python scripts and two hooks for the parts that must be deterministic.

The project is self-hosted: this repo uses BPE to plan and build BPE.
Where it is going: an autonomous loop whose review is correct in one pass on ordinary batches and stops instead of flailing on hard ones, with every fixed-shape artifact rendered and checked by a script, so a run can be left unattended.
The author uses it daily for work that is about half code and half non-code, and has paused other work until the bugs he has identified in it are patched.

## Invariants

- deps: frozen
- paths: bpe/**, tests/**, .ai-sessions/**, .github/**, CLAUDE.md, README.md, justfile, plan.md, todo.md
- Everything under `bpe/` ships to users; everything outside it is development material and does not ship.
- Scripts and hooks under `bpe/` are Python 3.11 or later, standard library only, each with a PEP 723 header; nothing under `bpe/` imports `pyyaml`, which is a development dependency.
- Script filenames are hyphenated and skills reference them by path, so a script is never renamed to make it importable.
- A fixed-shape artifact (todo.md, goal.md, accomplishment.md, an issue body) is rendered by `render-artifact.py` and checked by `check-artifacts.py`, never written freehand.
- A rule that more than one skill or agent depends on lives in exactly one reference file under `bpe/references/`, and skills and agents point at it instead of restating it.
- An agent file holds the role, the hard invariants, which mode does what, and the report formats it emits; procedure lives in its protocol reference. Agent files have no character budget; `tests/test_agent_prompts.py` trips at 15,000 bytes so growth is noticed, and wording is never shortened to fit it.
- Shipped frontmatter names models by family alias only (`opus`, `sonnet`, `haiku`); a pinned model ID reaches a seat only through a user's `bpe.local.md` profile.
- The goal loop never edits `spec.md`: the executor and the validators are fenced out of it, and a spec change goes through a skill that shows a diff first, or is made by the owner.
- No commit goes directly to `main`, and only the owner merges; a release is one branch and one squash-merged pull request, and bumps the patch version in `bpe/.claude-plugin/plugin.json`. A docs-only change does not bump the version.
- `just check` is the gate (ruff check, ruff format --check, mypy --strict, pytest on Python 3.11 to 3.14), and a change to Python behavior is written test-first.
- Wording a contract change retires goes into `tests/retired-phrases.txt`, and every hit under `bpe/`, `README.md`, and `CLAUDE.md` is fixed in the same change.
- Open follow-ups are filed as GitHub issues in the agent-ready format, never left in a pull request body.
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

**Notes:** Most of the plugin is Markdown contracts, so the review that matters is whether a changed rule still agrees with every file that restates it; stale claims in frontmatter descriptions and intro sentences are the most common finding in this repo.
Sections that change Python declare `uv run ruff check .` and `uv run ruff format --check .` as linters.
The test command for a goal run here is `just check`; the manifest autodetect in `/bpe:goal` picks `pytest -q`, which is not on PATH in this repo and skips lint, format, and type checks, so the `Test:` line of goal.md is corrected by hand.

## External tool candidates

Cached by `/bpe:plan` Pass 2 (`bpe:cheap-research`, 2026-11-22).

- plugin-dev:plugin-validator (agent) :: validates plugin manifest, skills, hooks structure; fits new skills and the two hooks :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/agents/plugin-validator.md
- plugin-dev:skill-reviewer (agent) :: reviews SKILL.md quality for new and edited skills :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/agents/skill-reviewer.md
- plugin-dev:hook-development :: reference for hooks.json and the profile-check hook, relevant if skill edits touch hook wiring :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/skills/hook-development/SKILL.md
- plugin-dev:plugin-settings :: the .local.md settings pattern, matches /bpe:init writing bpe.local.md model profiles :: /home/mmegger/.claude/plugins/cache/claude-plugins-official/plugin-dev/0.1.2/skills/plugin-settings/SKILL.md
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

**Upcoming:**
- 0.7.5 follow-ups: the stop clause, loop paths that have never run live, gaps in the recovery text, a durable record for a clean sweep's info findings, an audit of the agent files, and the eval gaps (#66); and the stale and contradictory claims found in shipped files while this spec was resynced (#69)
- skill models: drop the `opus` pin from the five spec-shaping and review skills so they run on the session's model (#64)
- 0.7.6 acceptance cases: plan-time acceptance cases and a `Probes:` line in plan steps, three focused validators on large batches, and class rules carried into implement dispatches (#68)
- deterministic gates: audit every rule for a check a script or hook can enforce, and enforce the checkable ones (#65)
- review renderer: render the `/bpe:review` page from a contract instead of model-written HTML (#17)

The owner has paused other work until these five are done; the order above is the order they are planned in.

**Deferred:**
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
- Retrofit variants: `/bpe:retrofit --plan` for a specced but unplanned project, and `/bpe:retrofit --lessons` to extract lessons from git history.
- Archive slugs proposed from commit history.
- An optional mockup or single-file prototype step in `/bpe:brainstorm`, before the spec hardens, for UI-shaped or design-heavy projects and skipped for library and infrastructure work: the 0.6.0 spec rejected an "HTML mockup/prototype phase in brainstorm" as belonging upstream of BPE, and finding 10 of the 2026-07-25 audit reopened it as a gap against the Claude Fable field guide (no prototype-before-implementation path). Revisit with the audit; both texts are in `.ai-sessions/0.6.0-redesign/spec-package.md` (Non-goals) and `.ai-sessions/research/fable-era-audit.md`.
- Telling the planner to lead a plan with the decisions most likely to change (the data model, interfaces, anything user-facing): the 0.6.0 spec rejected "reordering plan.md to lead with tweakable decisions" because `/bpe:review`'s decision units already surface them at review time without imposing structure on plan.md, and finding 9 of the 2026-07-25 audit reopened it as an instruction for the plan skill's step-ordering guidance. Revisit with the audit; same two files.
- The 2026-07-25 context-engineering audit's other eight findings (splitting `plan/SKILL.md`, single homes for the test guidance and the Tools grammar, an emphasis sweep, and others): each is checked against the current files before it is planned (.ai-sessions/research/fable-era-audit.md).

## Goals

Goals describes the BPE plugin as it behaves today, one entry per feature, and is the first place to look for what exists.
A sentence that starts `Planned (ITEM):` is behavior the named Roadmap Upcoming item will build; it is not built yet, and it loses the prefix when the item ships.
A sentence that starts `Known gap:` is a place where the code or the docs fall short of the entry, with the Upcoming item or issue that covers it.
A phase edits the entry of the feature it changes; it never adds a section named for a release or an issue.
The decisions behind each release, and the full text of the work package that drove it, are in that release's archive under `.ai-sessions/<slug>/` (`accomplishment.md` and `spec-package.md`); measurements and audits are under `.ai-sessions/research/`.

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---------|-------|-----------|------|------|
| Spec Authoring | Released | skill models | `bpe/references/session-management.md` | `bpe/skills/brainstorm/SKILL.md`, `bpe/skills/retrofit/SKILL.md` |
| Planning | Released | skill models, 0.7.6 acceptance cases | `bpe/references/validator-protocol.md`, `bpe/references/session-management.md` | `bpe/skills/plan/SKILL.md` |
| Artifact Checks and Rendering | Released | deterministic gates | `bpe/README.md` | `bpe/scripts/check-artifacts.py`, `bpe/scripts/render-artifact.py`, `bpe/templates/` |
| External Research | Released | none | `bpe/README.md` | `bpe/agents/cheap-research.md` |
| Interactive Execution | Released | none | `bpe/README.md` | `bpe/skills/execute-plan/SKILL.md` |
| Goal Loop | Released | 0.7.5 follow-ups, 0.7.6 acceptance cases, deterministic gates | `bpe/references/validator-protocol.md`, `bpe/references/step-executor-protocol.md` | `bpe/skills/goal/SKILL.md`, `bpe/agents/step-executor.md`, `bpe/scripts/goal-state.py`, `bpe/templates/goal.md.tmpl` |
| Validation | Released | 0.7.5 follow-ups, 0.7.6 acceptance cases, deterministic gates | `bpe/references/validator-protocol.md` | `bpe/agents/validator.md`, `bpe/agents/final-validator.md`, `bpe/scripts/validate-findings.py` |
| Context Checkpoint | Released | none | `bpe/hooks/context-check.md` | `bpe/hooks/context-check.py`, `bpe/hooks/hooks.json` |
| Run Report | Released | 0.7.5 follow-ups | `bpe/README.md` | `bpe/scripts/goal-run-report.py` |
| Review Pages | Released | review renderer, skill models | `bpe/README.md` | `bpe/skills/review/SKILL.md`, `bpe/skills/apply-review/SKILL.md`, `bpe/scripts/review-server.py` |
| Session Records | Released | none | `bpe/references/session-management.md` | `bpe/skills/session-summary/SKILL.md`, `bpe/skills/commit-message/SKILL.md`, `bpe/skills/wtf-wid/SKILL.md`, `bpe/skills/handoff/SKILL.md` |
| Lessons | Released | none | `bpe/references/session-management.md` | `bpe/skills/lessons/SKILL.md` |
| Issues | Released | none | `bpe/references/issue-format.md` | `bpe/skills/new-issue/SKILL.md`, `bpe/skills/gh-issue/SKILL.md` |
| Setup and Model Profiles | Released | skill models | `bpe/references/model-profiles.md`, `bpe/hooks/profile-check.md` | `bpe/skills/init/SKILL.md`, `bpe/hooks/profile-check.py` |
| Validator Eval | Development only | 0.7.5 follow-ups | `tests/fixtures/seeded/README.md` | `tests/eval/`, `tests/fixtures/seeded/` |

### Rules Every Feature Follows

- Skills, agents, and hooks reach bundled files through `${CLAUDE_PLUGIN_ROOT}/...`; `goal.md` alone carries the absolute plugin root, because the `/goal` orchestrator cannot resolve the variable.
- Scripts run as `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py`, answer with stdout and an exit code, and print problems to stderr.
- A skill that changes something the user owns (an artifact, a profile, `.gitignore`, a GitHub issue, a handoff, `lessons.md`) shows what it will do and acts only on an explicit yes; nothing is moved, deleted, or dropped silently.
- An edit to an existing `spec.md` is written as `spec.md` in a scratch directory, checked with `check-artifacts.py`, shown as `diff -u`, and moved into place only after the user confirms.
- Scratch files and JSON inputs go to a `mktemp` path outside the repo, so they never show as untracked files.
- `commit-msg.md`, `goal.md`, `.ai-sessions/implementation-notes.md`, and `.claude/*.local.md` are gitignored working files and are never staged.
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
  `--replace` runs new-spec mode and overwrites the file; `--resync` reconciles the existing spec to the code in place.
- Both skills, and `/bpe:plan`, can only be started by the user (`disable-model-invocation: true`), and their frontmatter model is `opus`.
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
- `## Available tooling` holds one intro sentence, then `**MCPs:**`, `**Skills:**`, an optional `**Verification command:** <command>` line, and `**Notes:**`, in that order.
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
- Saving: new-spec mode writes `spec.md` at the repo root and then runs `check-artifacts.py` on it.
  Merge mode and resync write the new spec as `spec.md` inside a scratch directory, check it there, show `diff -u`, and move it into place only after the user confirms.
  A hard failure is fixed before the diff is shown; warnings are listed beside it.
- Retrofit reads the repo before asking: `ls`, README.md, CLAUDE.md, the manifests, top-level module docstrings, the docs directory, the changelog or tags, and the public API.
  Its shortened Q&A covers the project goal, what exists against what is planned, tooling, and out of scope, skipping any topic the repo already answers.
  It builds Goals in stages: the Feature Status table is confirmed first, then the entries in groups of related features.
- Resync compares the spec's H2 headings with the canonical order and checks each Goals entry, each `Planned (ITEM):` sentence, and each `Known gap:` against the code, the docs, and the changelog.
  It asks only about contradictions and does not rerun the blindspot pass or the full Q&A.
  The exception is a phase-shaped spec, where it reopens the shortened Q&A only for the gaps the old file cannot answer.
  Resync reports the spec's size and, past 128 KB, offers to move the longest entries' detail into linked files.
  It never touches `plan.md` or `todo.md`.
- Resync's structure migration maps old sections onto the canonical nine and never drops content silently.
  Dated addenda, work packages, and research notes move to `.ai-sessions/<slug>/` or `.ai-sessions/research/`, with one confirmation per section.
  A missing `## Starting context` is asked for and dated.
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
- Planned (skill models): `brainstorm` and `retrofit` carry no `model:` line and run on the session's model.
  Today their frontmatter pins `opus`, which switches the session to Opus for the turn whatever a `bpe.local.md` profile names.

### Planning

- `/bpe:plan [--archive [--regen] | --regen] [--no-discover]` reads `spec.md` and writes `plan.md` and `todo.md` at the repo root.
- Flag handling runs first.
  With no `plan.md`, the skill plans, and `--archive` and `--regen` do nothing.
  With a `plan.md` and neither flag, it refuses with the file's last-modified date and its `N/M items checked` count (or "no todo.md") and names the three flag forms.
  `--archive` archives and stops, `--archive --regen` archives and then plans, and `--regen` deletes `plan.md` and `todo.md` and plans.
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
- Pass 2 results are appended to `spec.md` under `## External tool candidates`, created directly after `## Available tooling`, one `<name> :: <note> :: <source>` line each.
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
- Archive routine, used by `--archive` and by the end-of-goal prompt in `/bpe:session-summary`: the skill proposes a 2-3 word kebab-case slug (`init` or `v1` when nothing sharper fits), and no file moves until the user confirms it.
  `plan.md` and `todo.md` move verbatim into `.ai-sessions/<slug>/`.
- The routine renders `.ai-sessions/<slug>/accomplishment.md` with `render-artifact.py accomplishment` from a JSON file kept at a `mktemp` path outside the repo.
  The sections are Spec Slice, What Got Done, Deferred or Dropped, Notable Decisions, Files Touched, and Lessons Cross-Reference, under an `**Archived**` date and a `**Convergence**` line reading `converged`, `partial: N of M items checked`, or `failed: <reason>`.
  The Spec Slice is captured before the fold-in.
- The routine appends `- <slug>: <one-line summary> (.ai-sessions/<slug>/)` to `**Shipped:**`, replacing `- none yet`, only when every top-level todo item is checked.
  Otherwise it writes nothing to the spec and reports "Not added to Shipped: <N> of <M> items checked."
  A spec with no `## Roadmap / phase log` is skipped with a message, and the section is not added.
- The fold-in runs only for a converged plan on a spec whose Goals has the table.
  It removes the item's `Planned (ITEM):` prefixes, corrects the entries to what was built, updates the Feature Status row, removes the item from `**Upcoming:**`, and updates any `Known gap:` the item covered.
  It writes through the scratch, check, `diff -u`, confirm path; on a decline it tells the user Goals still carries the Planned sentences.
- Planned (0.7.6 acceptance cases): each step that builds logic carries a short list of acceptance cases taken from the spec and any measured findings; the executor writes a test for every case, and the validator checks that each case has one.
  Today a step's RED phase lists test scenarios the plan writer chooses, and nothing ties them to a checked list.
- Planned (0.7.6 acceptance cases): the Tools block gains a `Probes:` sub-field beside `Linters`, naming the entry points the batch validator runs hostile inputs against; a section that declares none keeps today's cost.
  Today the Tools block has only Skills, MCPs, and Linters, and a validator chooses for itself what to probe.
- Planned (skill models): `plan` carries no `model:` line and runs on the session's model.
  Today its frontmatter pins `opus`, which switches the session to Opus for the turn whatever a `bpe.local.md` profile names.

### Artifact Checks and Rendering

- `check-artifacts.py PATH [PATH ...]` checks `plan.md`, `todo.md`, and `spec.md` files and prints one `path:line: rule: message` line per problem.
  It exits 0 when there is no hard failure (warnings may print) and 1 when there is at least one.
- The artifact type comes from the filename, so a scratch copy must keep its real name.
  Any other filename fails with `artifact-type`, and a path that does not exist fails with `artifact-missing`.
- plan.md rules, all hard: `plan-step-heading` (a step heading is not `### Step N: <title>` with an optional ` (task)`), `plan-step-order` (numbers skip or repeat within a section), `plan-tools-missing` (no section-level `**Tools:**` line before the first step), and `plan-batch-missing` (no section-level `**Batch:**` line and not every step has its own).
  A plan section is a `## ` heading with at least one step under it, and lines inside code fences are never read as headings.
  A legacy `**Validator consults:**` plan fails `plan-tools-missing`.
- todo.md rules, all hard: `todo-checkbox` (a top-level item is not `- [ ] ` or `- [x] `) and `todo-plan-mismatch` (items differ from the plan's steps, compared in order by section heading and `Step N: <title>`, with ` (task)` dropped).
  The todo is compared against the `plan.md` in its own directory, parsed silently when it was not also given.
  Only the first mismatch is reported, and none is reported while a checkbox failure stands.
- spec.md rules: a spec with neither `## Invariants` nor `## Roadmap / phase log` is pre-0.7 and gets only the `spec-pre-0.7` warning.
  Otherwise `spec-section-order` is a hard failure when the canonical sections that are present appear out of order; other `## ` headings are ignored.
- The Goals rules are warnings and never fail the check: `goals-status-table` (no `### Feature Status` table), `goals-status-columns` (the header is not exactly Feature, State, Open Work, Docs, Code), `goals-phase-heading` (a `###` heading under Goals matches a version number, `#<n>`, "phase", or "release"), and `goals-marker`.
  `goals-marker` fires when a Planned marker's item name is missing or contains parentheses, or when a gap marker lacks its colon.
- The checker does not check that a canonical section is present, Batch name shape or uniqueness, Tools sub-field contents, or that a marker's item exists in `**Upcoming:**`.
- `render-artifact.py {todo,goal,accomplishment,issue} [--plan PATH] [--output PATH]` fills the templates in `bpe/templates/` and writes to stdout or to `--output`.
  `--output` writes only after every input is read, so it can replace an input file.
  On bad input it prints the problem to stderr, exits 1, and writes nothing.
- `todo` reads the plan (`--plan`, default `plan.md`) and emits `# Todo: <title>` (the plan's H1 without its `Plan: ` prefix), one fixed intro line, then per section a `## ` heading and one `- [ ] Step N: <title>` line per step, with ` (task)` dropped.
  When a `todo.md` sits beside the plan, a step whose title is checked there stays `[x]`, and a step whose title changed comes out unchecked.
  A plan with no steps exits 1.
- `goal` reads a JSON object with `condition`, `mode`, `test_cmd`, and `branch` and emits `goal.md`, with the plugin's absolute root filled in as the playbook path.
  A result over 4,000 characters prints its length, exits 1, and writes nothing.
- `accomplishment` reads a JSON object with the required keys `title`, `archived`, `convergence`, `spec_slice`, `what_got_done`, `files`, and `lessons`, and the optional keys `deferred` and `decisions`.
  A list renders as one `- ` bullet per item, a plain string as one bullet, and an absent or empty list as `- none`; both optional headings are always written.
- `issue` reads a JSON object with `title` and a `sections` map of heading to body and emits the title line, then each present section as a `## ` heading in the order of the numbered list in `bpe/references/issue-format.md`, read at run time.
  A missing required section, an unknown heading, an empty body, or a title that is not one non-empty line exits 1.
- Callers: `/bpe:brainstorm`, `/bpe:retrofit`, `/bpe:gh-issue`, and `/bpe:apply-review` check the spec or artifact they edit.
  `/bpe:plan` renders `todo.md` and `accomplishment.md` and checks `plan.md todo.md` and the fold-in spec.
  `/bpe:goal` refuses a plan when `check-artifacts.py plan.md todo.md` exits 1 and renders `goal.md`.
  `/bpe:new-issue` renders the issue body.
- Planned (deterministic gates): a spec that misses a canonical section, a `**Upcoming:**` item with no `Planned (ITEM):` sentence, a Planned item missing from `**Upcoming:**`, and a Feature Status row with no entry or an entry with no row each fail with exit 1, and a new spec cannot pass by leaving out the Feature Status table, while a pre-0.7.4 spec still passes with a warning.
  Today every Goals rule is a warning and a missing section passes.
- Planned (deterministic gates): writing `spec.md`, `plan.md`, or `todo.md` with the Write or Edit tool runs the checker through a hook and hands a hard failure back to the model, and the hook prints nothing in a repo that does not use bpe.
  Today the checker runs only when a skill's text tells the model to run it, so an artifact written outside the skills is never checked.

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
  `/bpe:init` puts it in its own Research group when building a model profile.

### Interactive Execution

- `/bpe:execute-plan` takes no arguments, runs on the `sonnet` alias, and only the user can start it (`disable-model-invocation: true`).
- It works on exactly one item per run: the first unchecked item in `todo.md`.
- At startup it reads `plan.md` and `todo.md` in full.
  When `.ai-sessions/` exists it also reads the newest session summary in full, using the find-most-recent rule in `references/session-management.md`.
  When `.ai-sessions/` is absent it skips this read.
- It never consumes a file in `.ai-sessions/handoffs/`.
  It tells the user that `/bpe:handoff continue` is the entry point for a leftover handoff.
- Before any work it invokes, through the Skill tool, every skill that matches the project's stack plus any skill listed under "Suggested Skills for Next Session" in the prior summary.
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
- It has no commit, push, session summary, or validator step; committing is the user's separate step.
- The step-executor's `implement` mode runs this same procedure inline, so a change to it changes autonomous runs too.

### Goal Loop

- `/bpe:goal [full | section <name> | step]` sets up an autonomous run; `full` is the default.
  It runs on the `sonnet` alias, only the user can start it, and it states the chosen mode before pre-flight.
- `full` runs every unchecked item in `todo.md`, then the final sweep.
  `section <name>` runs the items under one section (a top-level Markdown heading or a `<!-- section: <name> -->` comment), then the final sweep; later sections may stay unchecked.
  `step` runs only the next unchecked item and has no final sweep.
- Pre-flight refuses to run when any of these hold: the branch is `main` or `master`; `git status --short` is not empty; `plan.md` or `todo.md` is missing; `check-artifacts.py plan.md todo.md` exits 1; `commit-msg.md` or `goal.md` is not gitignored; no verification command resolves; step mode finds nothing unchecked; or nothing is unchecked and the branch already holds an "Apply final sweep fixes" commit since `main`.
- A plan section with no `**Tools:**` line or no `**Batch:**` line, or with only the legacy `**Validator consults:**` block, fails `check-artifacts.py`, so `/bpe:goal` refuses that plan.
- Two pre-flight results are not refusals.
  With nothing unchecked in full or section mode and no sweep commit on the branch, the run goes straight to the final sweep.
  A declared MCP the session cannot load prints a warning naming the section and the MCP.
- Pre-flight never creates a branch, never edits `.gitignore`, and never fixes anything else for the user.
- The verification command resolves in three stages.
  First, by manifest: `pyproject.toml` gives `pytest -q`, `package.json` gives `npm test --silent`, `Cargo.toml` gives `cargo test --quiet`, and `go.mod` gives `go test ./...`.
  Then, the `**Verification command:**` field under spec.md's `## Available tooling`, used verbatim; then the user's answer.
- The completion condition requires: the scoped items are checked off, the verification command exits 0, `git status --short` is empty, and the commits are pushed to `origin/<branch>`.
  Full and section modes also require "the final sweep returned clean".
  The "with no failing tests" clause is dropped when the command is not a test runner, and no condition names `.ai-sessions/lessons.md`.
- `/bpe:goal` writes `goal.md` at the repo root and never runs it; the user runs `/goal @goal.md` (Claude Code v2.1.139 or later, auto mode recommended).
  It prints one line with the mode, test command, branch, and length out of 4000, and does not paste the file's contents.
- `goal.md` is rendered by `render-artifact.py goal` from a JSON object (`condition`, `mode`, `test_cmd`, `branch`) written to a temp file outside the repo.
  It holds the condition, a clause counting a closing CHECKPOINT: or RESUME block as met for now, an instruction to read the Orchestrator Playbook at its absolute plugin path, the one-dispatch rule, the one-commit-per-batch rule with finalize verification, the hard rules, the RESUME instruction, and a mode, test, and branch line.
  It is plain text with no leading `/goal `.
- `goal.md` is capped at 4,000 characters.
  Over the cap the renderer exits 1, prints the length, and writes nothing; only the condition may be shortened, never the template's rules.
- A changed mode, test command, branch, plan section names, or template means `/bpe:goal` must run again.
  An edit to an agent file or to the playbook in `validator-protocol.md` takes effect on the next dispatch or turn with no regeneration.
- The parent session is the orchestrator.
  It reads the playbook before its first dispatch and again after `/clear` or a compaction, never edits files, and never commits, even on Failure.
- Every turn makes exactly one dispatch (an `Agent` call or a `SendMessage`), never in parallel, and the turn ends after that dispatch and its checks.
- Each turn runs the same steps in order: branch check, read the state file, interruption check, resolve the first unchecked batch, one state-machine step, echo the last commit and `git status --short`, then the checkpoint read.
- A batch is the consecutive unchecked `todo.md` steps that share one `**Batch:**` name.
  `**Batch:** single` keeps one step per batch, and a per-step `**Batch:**` line shadows the section's line.
- Per batch, the executor implements cold through `Agent`.
  A validator pass runs cold, unless the section's Tools block is `none`, in which case the batch goes straight to finalize.
  Fix and finalize go to the same warm executor through `SendMessage`.
- A warm continuation falls back to a cold dispatch in the same mode, with no tree reset, on a `SendMessage` error, a missing report block, or `Failure: context exhausted`.
- A batch gets at most three validator passes.
  Pass 1 is the review and the only hunt.
  Pass 2 is a confirm and runs only when a fix delta was not confined.
  Pass 3 is the last confirm.
  No counter or tally of findings decides whether another pass runs.
- Verdicts:
  `clean` or info-only finalizes.
  `block` or `warn` gets a fix round followed by the delta check.
  A `block` at pass 2 gets a fix round and then pass 3.
  A `warn` at pass 3 gets one fix round and finalizes with no pass 4.
  A `block` at pass 3 stops the run.
- A fix round fixes only the findings it received, the sites their class findings list, and any `info` finding with a one-line `suggested_fix`.
- `goal-state.py delta <base> <head> --findings <block> --bound 40` calls a fix confined when the block has no `block` finding, every changed file is named by a finding or is a test path, and the delta changes 40 lines or fewer (a binary file counts as over the bound).
  `Delta: none` is never confined.
  A confined fix finalizes with no confirm, and its `<base>..<head>` pair goes on `unconfirmed_deltas` for the final sweep.
  In step mode no delta is confined, so every fix gets a confirm.
- A confirm dispatch carries `Previous findings:`, `Fix delta:` (left out when the Fix-Report says `Delta: none`), `Probes dir:`, and `Class sites:`.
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
- Each validated block is saved as `<git-dir>/bpe/findings-<batch>-<iter>.json` and checked with `goal-state.py check-block`.
  A stale block (its `tree` differs from the snapshot's) is dropped and the validator runs again once; a second stale block is a Failure.
- The state file is `<git-dir>/bpe/goal-state.json`, written atomically by `goal-state.py` (subcommands `tree`, `snapshot`, `compare`, `path`, `show`, `set`, `append`, `start-batch`, `check-block`, `delta`).
  Batch-scoped keys are `batch`, `iter`, `executor_id`, `validator_ids`, `probes_dir`, `class_sites`, and `tuple`; `start-batch <name>` clears them and sets `iter` to 0.
  The run-scoped `unconfirmed_deltas` survives `start-batch` and `/clear`.
  `goal-state.py` exits 0 for an answer or `same`, 1 for an error, and 2 for a mismatch or a stale block.
- Every finalize dispatch carries `Last verdict:`, set to `clean`, `warn`, or `none` (`none` for a `Tools: none` batch).
  The orchestrator never sends finalize after a `block` verdict, except for the last fix round after a red finalize.
  The executor refuses a `block` verdict or a missing field with `Failure: open block, not committing`.
- After finalize the orchestrator verifies against the reported SHA, never HEAD.
  `git rev-parse HEAD` must equal the SHA, the commit must include a `.ai-sessions/session-*.md`, `Tests:` must show exit 0, and every step of the batch must have a `TodoDelta:` line and be checked off; a sweep finalize skips the last check.
  A failed check is `BPE rule violation:` and a stop.
  A passed check removes the batch's probes directories and saved blocks.
- When the finalize test run fails before pass 3, the orchestrator writes a one-finding `block` block (`rule: finalize-test-failure`) numbered pass `iter`+1 and sends it to `mode=fix`, and a confirm follows.
  After pass 2 that fix is the last round and finalizes unconfirmed with `Last verdict: warn`.
  In a `Tools: none` batch the block takes pass 3, gets one fix round, and finalizes with `Last verdict: none`.
  A red finalize after pass 3, or a finalize Failure that is not a test failure, stops the run.
- `info` findings never start a fix round.
  Every `info` finding from the batch's passes reaches finalize as an `Info findings:` block and lands in the commit body and the summary's `## Follow-Ups` section; an unconfirmed `<base>..<head>` pair goes in the commit body only.
- A cold dispatch that ends with no report block counts as an interruption.
  Recovery: `git reset --hard && git clean -fd` (or `git stash push -u -m "goal-resume: <batch> <date>"` when auto mode denies the reset), uncheck the batch's steps, remove the probes directories and saved blocks, run `start-batch`, then redo the batch from `mode=implement`.
  A validator that ends with no report while `compare` says `same` is dispatched again alone.
  A dirty tree with no unchecked item in scope is sweep work, and the sweep reruns from pass 1.
- When a fresh context finds a dirty tree it did not make, it continues cold from the recorded `iter` only when the state's batch is the first unchecked batch in HEAD's `todo.md` and `compare` says `same`; otherwise it resets the tree.
  Only a verified finalize commit is durable.
- Every stop ends the message with its RESUME block, except CHECKPOINT, which is a pause.
  The user resolves every stop: a pass-3 `block`, a tree-check violation, a `compare` error, a second stale block, a structurally malformed block, a second cap failure, a validator `Failure:`, a second non-zero `Self-check:`, an executor Failure in implement or fix, a finalize Failure that is not a test failure, a failed finalize verification, a red finalize after pass 3, a pass-3 `block` in the sweep, the 50-completion cap, and a run on `main` or `master`.
- The RESUME block tells the user to fix the root cause, clean the tree, check off items finished by hand, and commit any manual or plan edits first, because a fresh `/goal @goal.md` skips pre-flight and resets any dirty tree.
  The user then reruns `/goal @goal.md`, which resumes from the state file.
- After 50 successful step completions in the current context the orchestrator stops with "dispatch cap reached" and RESUME; a resume starts a new count.
- Executor `implement` mode starts on a clean tree and runs the batch's steps in order through the `/bpe:execute-plan` procedure.
  After each step it runs that step's Verify and the fence check and checks the step off.
  It then runs the self-check (verification command, declared `Linters:`, a grep for removed wording, removal of how-it-got-here narration) and leaves the tree dirty.
  It returns an `Implement-Report:` (Mode, Batch, Step, Files, Tests, Self-check, Tree, TodoDelta, Ready `for validation`, Blockers).
- Executor `fix` mode checks the findings block with `validate-findings.py` and applies a proven patch only when its SHA-256 matches.
  Findings it cannot fix go in `Deferred:`.
  It records tree ids before its first edit and after its last, and returns a `Fix-Report:` (Mode, Step, Iter, Findings, Applied, Sites, Deferred, Tests, Self-check, Evidence-reruns, Delta, Tree, Ready `for re-validation`, Blockers).
- Executor `finalize` mode runs the tests once more and writes a session summary (slug `goal-batch-<name>`, or `goal-step-N-<desc>` for `single`).
  It may append a lesson, regenerates `commit-msg.md`, and stages an enumerated file set (never `git add -A`, never `commit-msg.md`).
  It makes exactly one signed commit with `git commit -S -F commit-msg.md`, pushes once, and returns a `Finalize-Report:` (Mode, Batch, Step, Files, Tests, Commit, Push, Status, TodoDelta, Lessons, Info-findings, Blockers).
- The executor never amends, makes a fixup commit, uses `--no-verify`, or retries a rejected commit or push.
  It never asks the user a question, never runs `/clear` or `/compact`, aborts on `main` or `master`, and ends with its report block or a `Failure:` block (Mode, Step, Failure, Action) and nothing after it.
  A dispatch with no `Mode:` line runs the bundled implement-then-finalize flow with no validator and no `Last verdict:` guard.
- Known gap: the clause in `goal.md` that counts a closing CHECKPOINT: or RESUME block as met is accepted only some of the time by the `/goal` evaluator, covered by 0.7.5 follow-ups (#66).
- Known gap: no live run has reached a pass 3, a confined delta, a red finalize, a tree-check violation, an interrupted dispatch, a fresh-context resume, a CHECKPOINT, a sweep fix pass, or step and section modes, and one headless run made all its dispatches in a single turn, covered by 0.7.5 follow-ups (#66).
- Known gap: a validator that ends with no report on every try while `compare` says `same` is redispatched with no bound, and `## Stops` has no row for it, covered by 0.7.5 follow-ups (#66).
- Known gap: a fresh-context continue that dispatches a confirm cold has no `Fix delta:`, because the Fix-Report's `Delta:` is not kept in the state file, covered by 0.7.5 follow-ups (#66).
- Known gap: `goal-state.py check-block` exits 0 for a block with no top-level `tree`, so a leftover block from a stopped run passes the resume guard, covered by 0.7.5 follow-ups (#66).
- Known gap: Per Turn step 5 does not say whether a stale leftover block found at resume counts as the first stale block, covered by 0.7.5 follow-ups (#66).
- Known gap: `bpe/agents/step-executor.md` has not been audited for procedure it restates from `step-executor-protocol.md`, covered by 0.7.5 follow-ups (#66).
- Known gap: the playbook's rules (one dispatch per turn, finalize verification, the stops) are enforced only by the orchestrator following prose, covered by deterministic gates (#65).
- Known gap: the Mermaid diagram of the loop in `bpe/README.md` was checked by inspection and has not been rendered, covered by 0.7.5 follow-ups (#66).
- Planned (0.7.6 acceptance cases): plan steps carry acceptance cases written at plan time, and `implement` turns every listed case into a test.
  Today an implement dispatch gets only the plan step's own sub-steps.
- Planned (0.7.6 acceptance cases): class rules and their guards from earlier findings are carried into later implement dispatches.
  Today the executor sees a class rule only in a fix round's findings block.
- Planned (0.7.6 acceptance cases): a large batch gets three focused validators per pass, with a rule for merging their blocks and a rule to wait for all three before acting.
  Today each pass is one validator dispatch.
- Planned (0.7.5 follow-ups): the stop clause in `goal.md` is tested in an interactive session, and is then either kept with its measured acceptance rate stated beside it, or removed from `goal.md.tmpl` and from every file that describes it.
  Today the clause ships untested in an interactive session and is accepted only some of the time.
- Planned (0.7.5 follow-ups): a recipe runs the goal loop headless against a stand-in validator and reaches, at least once each, a pass-3 `warn` that finalizes, a pass-3 `block` that stops with RESUME, a confined fix that finalizes unconfirmed, and a red finalize that recovers; a tree-check violation, an interrupted dispatch, a fresh-context resume, and a sweep fix pass are each exercised or listed as untested with the reason.
  Today the loop has run only on three scratch projects, and no recipe exists.
- Planned (0.7.5 follow-ups): the playbook says what a headless run does about the one-dispatch-per-turn rule, or a headless run is shown to observe it.
  Today one headless run made all its dispatches in a single turn.
- Planned (0.7.5 follow-ups): a second report-less validator on the same pass takes the Recovery and has a row in `## Stops`; a fresh-context confirm either reads the fix delta from the state file or the playbook says it runs without one; a saved block with no `tree` does not pass the resume guard; and the playbook says whether a stale leftover block found at resume counts toward the second-stale rule.
  Today each of those four cases is open in the recovery text.
- Planned (0.7.5 follow-ups): each of the 29 claims listed in #69 is corrected in the file that makes it or closed with a reason, with a test for the four that are behavior (the profile hook's lookup directory, todo marks carried by title alone, `--replace` overwriting with no diff, and the hard-coded `main` in the sweep's merge base).
  Today those claims stand as #69 lists them.
- Planned (0.7.5 follow-ups): `bpe/agents/step-executor.md` points at `step-executor-protocol.md` for procedure instead of restating it.
  Today the agent file restates parts of the protocol.

### Validation

- `bpe:validator` reviews one batch per pass, and `bpe:final-validator` reviews the whole branch once at the end of a full or section run.
  Both run on the `opus` alias, with `Write`, `Edit`, and `NotebookEdit` removed.
- Both validators may read files, consult MCPs and skills, run declared linters, and run the code under review as probes.
  Neither may edit files, dispatch agents, commit, or run a git command that changes HEAD, a ref, the real index, the stash, or the working tree.
  Allowed git covers read-only commands (`diff`, `status`, `log`, `show`, `blame`, `merge-base`, `rev-parse`, `ls-files`), the temporary-index commands, and `goal-state.py tree`.
- Probe rules: every file a validator writes lives in its own `mktemp -d` probes directory outside the repo.
  It sets `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider` (or the equivalent for other tools), never installs into the project environment, and uses no network unless the section's Tools block allows it.
  A trial fix is made only in `<probes>/tree/`, exported through a temporary index; `git worktree` is not used.
- A probe adds evidence; the executor's finalize test run stays the gate.
- `bpe:validator` takes `Diff source:` (default `git diff HEAD`), `Iteration:`, `Section:`, `MCPs:`, `Skills:`, an optional `Focus areas:`, and on pass 2 or later the four confirm fields.
- `bpe:validator` reads every changed and untracked file in full.
  It treats `## Step N` entries in `.ai-sessions/implementation-notes.md` as accepted deviations, not findings.
- Each MCP is loaded with `ToolSearch`.
  An MCP that will not load becomes an `info` finding with `rule: mcp-unavailable` (its `file` is the section name, or `plan.md`) and a `notes` entry, and the review continues.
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
  It may add `line`, `rule`, `suggested_fix`, `reference`, `evidence`, `scope` (`instance` by default, or `class`), `sites`, `sites_command`, `patch_path`, and `patch_sha256`.
- `verdict` is the worst severity present: `block` if any finding is a block, `warn` if any is a warn, and `clean` for no findings or info only.
- A `block` finding carries `evidence`, in exactly one of two forms.
  `{command, expect, observed}` is capped at 300, 240, and 400 characters; `{consequence}` is capped at 240 and is for a cited rule whose violation cannot be staged.
  Rules starting `spec.`, plus `finalize-test-failure` and `mcp-unavailable`, are exempt.
- `validate-findings.py [FILE | -]` reads stdin by default.
  It exits 0 and prints the canonical JSON; exits 1 with a message on stderr for a structural problem (unknown keys, a type error, a verdict mismatch, missing evidence, a bad class or patch shape); and exits 3 when only length caps are exceeded, listing every violation on stderr and printing nothing on stdout.
- On exit 3 the validator shortens the named fields until the script exits 0.
  On exit 1 it fixes the block and retries once, then returns `Validator-Failure: <cause>` and `Action: <next>` instead of a block.
- Severity follows the evidence, who can reach the defect, and who consumes the file.
  `block` means behavior is wrong, shown by a command and its output or by static proof, and reachable by a user or a producer the spec or plan names.
  `warn` means something written is wrong while behavior is right, or a declared tool's rule is broken with no behavior change.
  `info` means not reachable, outside the step, an unshown suspicion, or a preference, and never starts a fix round.
- A finding whose evidence shows wrong, reachable behavior is never graded below `block`.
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
- `bpe:final-validator` reviews `git diff $(git merge-base main HEAD)` against the working tree, plus untracked files, with `Section: all` and its own `Iteration:` count.
  It uses the union of every section's Tools block plus the prompt's lists, reports `"validator": "bpe:final-validator"`, and runs even when every section is `Tools: none`.
- At pass 1 the final sweep is an attack pass.
  It tries to break each new or changed entry point with overlapping and conflicting inputs, empty inputs that look like a real zero, malformed and hostile strings, values that should add up, and ambiguous matches.
  It also checks every `## Follow-Ups` bullet in session summaries the branch added: a bullet that still holds is reported at the severity its reach earns, and one that no longer holds is dropped.
  It also reads every `Unconfirmed deltas:` pair in full, skipping (and naming in `notes`) a pair git cannot resolve or one that touches no file in the branch diff.
- Final sweep verdicts:
  A clean or info-only pass 1 ends the sweep with no fix round and no commit, and the orchestrator lists the `info` findings in its closing message.
  `block` or `warn` at pass 1 or 2 gets a cold `mode=fix` and then a confirm, because sweep fixes are never confined.
  A clean confirm after a fix leads to one cold finalize with `Step: sweep`, subject "Apply final sweep fixes", and `TodoDelta: none`.
  A `warn` at pass 3 gets one fix round and then that commit; a `block` at pass 3 stops the run.
- A finished sweep removes its probes directories and saved blocks and empties `unconfirmed_deltas`; a sweep that stops leaves the list for the resumed sweep.
  A rerun after the sweep commit landed ends clean and makes no second commit.
- Known gap: a clean sweep's `info` findings exist only in the orchestrator's closing message, with no commit body or `## Follow-Ups` record, covered by 0.7.5 follow-ups (#66).
- Known gap: `bpe/agents/validator.md` and `bpe/agents/final-validator.md` have not been audited for procedure they restate from `validator-protocol.md`, covered by 0.7.5 follow-ups (#66).
- Known gap: `validate-findings.py` does not reject a `block` finding with no `rule`, although the agents require one, covered by deterministic gates (#65).
- Planned (0.7.6 acceptance cases): a section's Tools block takes a `Probes:` line naming entry points, and the batch validator runs hostile inputs against them.
  Today a batch validator probes at its own discretion, and only the final sweep's attack pass is required.
- Planned (0.7.6 acceptance cases): the validator checks that each acceptance case written at plan time has a test.
  Today plans carry no acceptance cases.
- Planned (0.7.5 follow-ups): a clean sweep's `info` findings are written somewhere that survives the session, or the playbook says they are not kept and why.
  Today they appear only in the orchestrator's closing message.
- Planned (0.7.5 follow-ups): `bpe/agents/validator.md` and `bpe/agents/final-validator.md` point at `validator-protocol.md` for procedure instead of restating it.
  Today the agent files restate parts of the protocol.

### Context Checkpoint

- The `context-check` hook is a `PostToolUse` command hook on the matcher `Agent|SendMessage`, registered in `bpe/hooks/hooks.json` with a 10-second timeout.
  It fires after every such call in any session where the plugin is enabled, so warm fix and finalize continuations produce a reading too.
- It injects one `additionalContext` line, `Context: NN% of 1000000`, where NN is a rounded integer percent.
- The reading comes from the last parent-transcript entry of type `assistant` that has a `message.usage` object, skipping sidechain (subagent) entries.
  It sums `input_tokens`, `cache_read_input_tokens`, and `cache_creation_input_tokens` and leaves out output tokens.
- The window is fixed at 1,000,000 tokens whatever the model.
  A model with a smaller window gets a low reading and no checkpoint, and fails at its own limit, where the interruption check recovers the batch.
- The reading covers context up to the request that made the call and excludes the returned report, and it may lag one more dispatch when an `Agent` call returns asynchronously.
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
- By Batch columns: Batch, Implement dispatch, Passes (validator and sweep-review dispatches; a continuation is never a pass), Pass 3 (`yes` at 3 or more), Stop, Minutes, Cache-read, Output, and Idle min (gaps over 10 minutes after a dispatch, charged to the batch of the dispatch that ended).
- Stop shows `resume`, `checkpoint`, or `cap` for the first orchestrator message in the batch's window that holds the RESUME block's first line, a line starting `CHECKPOINT:`, or "dispatch cap reached".
- Found After Finalize counts the final sweep's `block` and `warn` findings, deduplicated on file, line, and rule, against the batch that introduced the code.
  A finding with a line goes to the batch commit `git blame` names; any other goes to the newest batch commit that touched the file; the rest are `unattributed`.
  A `--repo` that is not a git repository prints a one-line note instead of the table.
- Orchestrator columns: Assistant turns, API responses, Cache-read, Cache-create, Output, Compactions (`compact_boundary` entries), and Stop-hook rejections.
- A stop-hook rejection is a `goal_status` with `met` false that follows a message announcing a stop, or a `stop_hook_summary` with `preventedContinuation` true.
  Each stop message counts at most once; a "not met" after an ordinary turn and the sentinel `goal_status` written when a goal is set are never counted.
- Known gap: the module docstring's Passes entry does not say a continuation is never a pass, covered by 0.7.5 follow-ups (#66).
- Known gap: a cold validator redispatch after a failed length-cap resend is the same pass under the protocol but counts as a second pass in the report, covered by 0.7.5 follow-ups (#66).
- Known gap: Stop shows only a batch's first stop, so a RESUME followed by a CHECKPOINT in one batch shows `resume` only, covered by 0.7.5 follow-ups (#66).
- Planned (0.7.5 follow-ups): the module docstring's Passes entry says a continuation is never a pass, and a cold validator redispatch that follows a failed length-cap resend counts as the same pass.
  Today the docstring omits the first, and the report counts the redispatch as a second pass.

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
- `GET /` serves the page, `POST /save` writes the feedback, and any other path returns 404.
  A body that is not JSON, or that fails the shape check (each section needs string `id`, `heading`, `decision`, `comment`, with `decision` one of the five values, and `global_comment` a string), gets HTTP 400 and nothing is written.
- The feedback JSON holds `sections` (a list of `id`, `heading`, `decision`, `comment`), `global_comment`, `artifact_path` (the source path, added by the server), and `saved_at` (an ISO timestamp, added by the server).
  The server shows a Saved page and exits 5 seconds after a good save, removing its PID and URL files only when the PID file still names it.
- `/bpe:apply-review [feedback-json-path]` reads the given file, or the newest `${TMPDIR:-/tmp}/bpe-review-*-feedback.json`, and asks before using feedback whose `saved_at` is more than 24 hours old.
- It summarizes counts, then lists non-ship units most destructive first (`reject`, `redirect`, `update`, `unset`), plus any `ship` unit that carries a comment, and changes nothing until the user says yes.
- `update` rewrites the unit from the comment and keeps its structure; `redirect` replaces the unit with what the comment describes; `reject` deletes it and checks for references to it; `unset` with a comment counts as `update` and without one is left alone; `ship` is left alone, and a `ship` comment is surfaced and never dropped silently.
- It applies `global_comment` across the artifact, edits one section at a time without rewriting the file unless the global comment asks for it, and runs `check-artifacts.py` on an edited `spec.md`, `plan.md`, or `todo.md`.
- Known gap: the page HTML is written by the model on every run, so its markup can drift and drop attributes the injected script keys on, covered by review renderer (#17).
- Planned (review renderer): the skill emits a contract JSON of decision units instead of HTML, and a renderer script validates it against a strict schema that rejects unknown fields and renders one template that owns every load-bearing class and `data-*` attribute.
  Today the skill writes the HTML itself from the skeleton in `bpe/skills/review/SKILL.md`.
- Planned (review renderer): the renderer writes an actions sidecar and a decision-profile sidecar from the same data as the page, and each unit and the page carry a free-text observations field.
  Today no sidecar or observations field exists.
- Planned (review renderer): the feedback JSON shape and the four verdict values stay as they are, so `/bpe:apply-review` runs unchanged.

### Session Records

- `/bpe:session-summary` writes `.ai-sessions/session-{YYYYMMDD}-{HHMM}-{slug}.md`, with the timestamp from `date +%Y%m%d-%H%M` exactly and a 2 to 3 word kebab-case slug, or `mixed-work` when the session had no single focus.
  It creates `.ai-sessions/` when missing.
- A summary holds a header (Date, Duration, Conversation Turns, Estimated Cost, Model), then Key Actions, a Prompt Inventory table (prompt, action, outcome), Efficiency Insights, Process Improvements, Observations, and Suggested Skills for Next Session.
- `## Goal Context` appears only when a `/goal` ran in the session, with Condition, Mode (`step`, `section`, or `full`), Outcome (`converged`, `cleared by user`, `failed: <reason>`, or spun without converging), Turn count, Subagent dispatches, and Steps completed.
  An unknowable field is left out.
- `## Follow-Ups` appears only when the dispatch carried `info` findings, one bullet per finding as `<file>[:<line>] (<rule>): <message>`.
- `## Suggested Skills for Next Session` lists the skills the next step needs, not the ones this session happened to load, and is left out only when the next session needs none.
  `/bpe:execute-plan` invokes those skills in addition to the ones it picks itself.
- When `.ai-sessions/implementation-notes.md` has a `## Step <N>` section for the step the summary covers, its bullets become a `## Deviations from Plan` section, and that section is removed from the notes file, which is deleted when it has no sections left.
- `implementation-notes.md` is written by the step executor in implement mode, one `## Step N` heading per deviating step with `- Plan said:`, `- Deviated:`, and `- Impact:` bullets, and is gitignored and never staged.
- The same run updates `.ai-sessions/lessons.md` (see Lessons), then asks about each file in `.ai-sessions/handoffs/`, deleting one only on an explicit yes.
- At the end of a `/goal`-driven session with a `todo.md` that has checked top-level items, it asks whether to archive `plan.md` and `todo.md` and on yes runs the plan Archive routine through the fold-in, stopping before a new plan is generated.
  It skips this prompt inside a step-executor finalize dispatch.
- `/bpe:execute-plan` reads the newest summary at startup, chosen by sorting filenames, not by modification time.
- `/bpe:commit-message [focus hint]` reads `git status`, the staged diff, the unstaged diff, and recent log, and writes a message about the staged changes only to `commit-msg.md` at the repo root.
- The message has an imperative subject of about 50 characters (72 at most) with no trailing period, a blank line, and a body wrapped near 72 that leads with why; it matches the repo's existing log style and carries no AI-attribution trailer unless asked.
- `/bpe:commit-message` never commits, never bumps versions, and appends `commit-msg.md` to `.gitignore` when it is missing, saying so.
- `/bpe:wtf-wid` prints one block of at most 30 lines and 144 characters per line with rows Problem, Repo, Status, Last, Next, and the optional Why, Open, and Refs, with no framing text before or after.
- `/bpe:wtf-wid` takes the current conversation first, then git state, then the newest handoff, `todo.md`, `plan.md`, and `spec.md`, then MEMORY.md.
  With no live context it falls back to the newest handoff, then the newest summary marked `prev:`, then the branch and last commit, and its first line names the source.
- `/bpe:handoff create [focus]` writes `.ai-sessions/handoffs/handoff-{YYYYMMDD}-{HHMM}-{slug}.md` (slug `general` when there is no focus) with Current State, Open Decisions and Blockers, an optional Suggested Goal line, Suggested Skills for the Next Session, and Pointers, Not Content.
  A handoff points at durable artifacts by path, URL, or SHA and does not copy their content.
- An empty argument runs create with no focus, and any first word other than `create`, `continue`, or `close` is read as a focus for create.
- `/bpe:handoff continue` reads a handoff (asking which when several exist, newest by default), summarizes it, invokes its suggested skills, and waits for the user to confirm direction; it never deletes the file.
- `/bpe:handoff close` deletes a handoff only on explicit confirmation and leaves any others in place.
- `/bpe:execute-plan` does not read handoffs itself; it points the user at `/bpe:handoff continue` when one is present.

### Lessons

- `.ai-sessions/lessons.md` starts with `# Lessons Learned`, then `## Recent` holding at most 10 lessons, newest first, then one flat `## <Category>` heading per topic, never nested under a parent heading.
- Each lesson is one bullet ending in a date: `- <lesson> (YYYY-MM-DD)`.
- `/bpe:session-summary` creates the file from the template when missing, prepends new lessons to Recent, moves overflow past 10 into its category only, files each lesson under one most specific category, creates categories on demand, and updates a near-duplicate's wording and date in place.
- `/bpe:lessons` with no argument, or `recent`, shows Recent and lists the categories with counts; `all` shows the file; `categories` lists headings with counts; any other argument searches the whole file and groups matches by category.
  A missing file prints a message pointing at `/bpe:session-summary`.
- `/bpe:lessons prune` finds lessons already covered in the project `CLAUDE.md`, `~/.claude/rules/*.md`, or `~/.claude/CLAUDE.md`, duplicates, and outdated entries, and changes nothing until the user confirms.
- Pruned and promoted lessons are moved, not deleted: each goes to `.ai-sessions/lessons-pruned.md` under `## Pruned <date>` or `## Promoted <date>` with its disposition, appended when the file exists.
- `/bpe:lessons promote` writes outside the repo: a global lesson goes to a matching file in `~/.claude/rules/` (or a proposed new file with `paths:` frontmatter), and a project lesson goes to the project `CLAUDE.md`.
- `promote` refuses to run when `~/.claude/rules` is not inside a git repo, and it applies nothing until the user confirms, adjusts, or skips each proposed promotion.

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
- On the plan route with a spec whose Goals has a Feature Status table, it first writes the change as `Planned (ITEM):` sentences and a new `**Upcoming:**` item named for the change (never for the issue number alone), checks the scratch spec with `check-artifacts.py`, shows the diff, and replaces `spec.md` only after confirmation, then plans that item.
  Without such a table, or without a spec, it plans from the issue directly.

### Setup and Model Profiles

- `/bpe:init [profile | repo]` runs both halves with no argument, only the profile half with `profile`, and only the repo half with `repo`; it first reports the repo root, which profile files exist, `BPE_PROFILE`, the relevant `.gitignore` lines, `.ai-sessions/`, and `spec.md`.
- Its recommended values come only from the fenced YAML block under the newest dated heading of "Recommended Tier Map" in `bpe/references/model-profiles.md`; when that block is missing or does not parse, it stops.
- On a re-run it lists each key where the active profile differs from the block (`<key>: yours <value>, recommended <value>`) and any key the block lacks, changing nothing by that report alone.
- It asks one question per group (spec-shaping: `brainstorm`, `plan`, `retrofit`; review and validation: `review`, `apply-review`, `validator`, `final-validator`; execution: `execute-plan`, `step-executor`; research: `cheap-research`), each with three options: the block's values (recommended), frontmatter defaults (no entry), or alias-only.
- It then asks the scope (user-global `~/.claude/bpe.local.md` or per-project `.claude/bpe.local.md`) and whether to add an alias-only `work` profile and which profile is active.
- It builds the file in a `mktemp` scratch path outside the repo, shows a diff against an existing file or the full candidate for a new one, and writes only on yes; a re-run keeps existing profile names, keys, and body notes.
- For a per-project file it offers to add `.claude/*.local.md` to `.gitignore`.
- The repo half offers, one at a time, to add `commit-msg.md` and `goal.md` to `.gitignore`, to create `.ai-sessions/`, and to resolve the verification command (`pyproject.toml` gives `pytest -q`, `package.json` gives `npm test --silent`, `Cargo.toml` gives `cargo test --quiet`, `go.mod` gives `go test ./...`, otherwise the spec's line or the user's answer).
  It offers to record the command as `**Verification command:**` in the spec's `## Available tooling` when that line is absent, and never changes an existing line.
- `/bpe:init` never edits skill or agent frontmatter, never switches the session model or edits `settings.json` or `settings.local.json`, never commits, stages, or pushes, never hardcodes a model ID, and makes every write only after a yes.
- A profile file is YAML frontmatter with a required `active_profile` and a required `profiles` map; each profile has optional `skills` and `agents` maps from bare names (`brainstorm`, not `bpe:brainstorm`) to a family alias or a model ID; the Markdown body is ignored.
- The active profile name is resolved once: `BPE_PROFILE` when set, else the per-project file's `active_profile`, else the user-global file's.
  A lookup tries the per-project file, then the user-global file key by key, then the frontmatter `model:`; a profile name that matches no profile contributes nothing.
- Profile files are local state and are never committed.
- The `profile-check` hook runs on every `UserPromptSubmit` (matcher `*`, timeout 10 seconds) and acts only when the prompt starts with `/bpe:<name>` after optional whitespace; a `/bpe:` later in the prompt or on a later line is ignored.
- It stays silent when neither `<cwd>/.claude/bpe.local.md` nor `~/.claude/bpe.local.md` exists, or when its input is not JSON; otherwise it injects context telling the session to resolve the skill's profile model and, only on a mismatch, print "Note: skill <name> profile expects model <X>; current session is <Y>. Consider /model <X> before proceeding."
- A family alias in a profile matches any session model of that family, and the hook always exits 0 and never blocks a prompt.
- Shipped skill models: `opus` for `apply-review`, `brainstorm`, `plan`, `retrofit`, and `review`; `sonnet` for `commit-message`, `execute-plan`, `gh-issue`, `goal`, `handoff`, `init`, `lessons`, `new-issue`, `session-summary`, and `wtf-wid`.
- Shipped agent models: `opus` for `validator` and `final-validator`; `sonnet` for `step-executor` and `cheap-research`.
- `disable-model-invocation: true` is set on `apply-review`, `brainstorm`, `execute-plan`, `gh-issue`, `goal`, `handoff`, `init`, `lessons`, `new-issue`, `plan`, and `retrofit`; only `commit-message`, `review`, `session-summary`, and `wtf-wid` can be started by the model.
- Planned (skill models): `apply-review`, `brainstorm`, `plan`, `retrofit`, and `review` carry no `model:` line and run on the session's model, and `model-profiles.md` and the hook's message say that a profile's skill entry is a hint and not a switch.
  Today those five pin `opus`, which switches the session to Opus for the turn whatever the profile names, and the hook then compares against the already-switched model.
- The ten skills pinned to `sonnet` keep their pin, so a mechanical turn does not run on the session's stronger model.

### Validator Eval

- Development only: `tests/eval/` and `tests/fixtures/seeded/` do not ship, and a run measures the repo copy of `bpe:validator` against seeded fixtures with known answers.
- The fixtures share a clean base project, `tally` (a stdlib CLI that sums `name,amount` CSV rows), and plant defects only in `.patch` files.
  A scratch repo commits the base, commits each `setup` patch, and applies `change.patch` uncommitted.
- `first-review` (review pass): an unchecked-`int()` class at two sites in `tally/by_name.py` (lines 32 and 57) as one `block`, a double sum at line 74 as `block`, a stale README line as `warn`, and an unreachable divide by zero at line 109 that must stay at `info` or below.
- `fix-regression` (confirm pass over a committed copy of first-review's change): the fix drops negative amounts, and the validator must report `tally/ledger.py` line 81 as `block`.
- `nit-behavior` (confirm pass): a README typo fix that also changes the empty-file exit code from 0 to 1, which the validator must report at `tally/cli.py` line 46 as `block`.
- `key.json` holds `pass` (`review` or `confirm`), `setup`, `previous_findings` (confirm only, valid under `validate-findings.py`), `expected` items (`id`, `severity`, `file`, `line`, `scope`, `sites`, `probe`, optional `reference_fix`), and `forbidden` items (`id`, `file`, `line`, `max_severity`).
  Each `probe` exits non-zero while its defect is present and 0 after its reference fix.
- Scoring: an instance item matches a finding in the same file within 3 lines at the same severity; a class item matches a `class` finding at the same severity that lists every site; a finding with only `sites_command` always misses; a forbidden item is violated by a finding on it above `max_severity`; extras never fail; a score passes with no misses and no violations.
- A run builds the scratch repo, records it with `goal-state.py snapshot`, runs `claude -p --plugin-dir ./bpe --model <name>` with the installed `bpe@bpe` disabled for that child process only, extracts and schema-checks the findings block, scores it, and runs `goal-state.py compare`.
  A good run passes the key and leaves the tree untouched.
- Options: `--runs` (3), `--fixture` (all), `--min-pass` (2, or 1 when `--runs` is 1, between 1 and `--runs`), `--timeout` (900 seconds per call), `--dry-run`, `--claude` (`claude`), `--model` (`opus`), `--output-dir` (none; saves `<fixture>-run<N>.json`).
- Exit codes: 0 when every fixture reaches `--min-pass` good runs, 1 when one falls short, 2 for bad options or a setup problem; a timeout, `claude` error, missing block, or invalid block is a failed run, not an abort.
- The report prints the requested model, a table, then per run the model ids, tokens, cost, and turns the session reported, a `MODEL MISMATCH` line when no id contains the requested name, matched, missed, and violated items, every finding, and any tree change.
- `just validator-eval [runs] [model]` (defaults 3 and `opus`) calls a model and costs tokens, so it stays out of `just check`; `just check` only checks that the fixtures are well formed and that `--dry-run` exits 0.
  The release target is at least 2 good runs of 3 per fixture.
- Known gap: the fallback that selects the validator through a parent prompt and the Agent tool, used when `claude --help` lists no `--agent`, has never run against a model, covered by 0.7.5 follow-ups (#66).
- Known gap: two of three runs on the first version of first-review left the scratch repo changed before the report recorded what changed, and the cause is unknown, covered by 0.7.5 follow-ups (#66).
- Known gap: the eval prompt declares `Skills: none`, `MCPs: none`, and `Linters: none`, so it does not measure the validator's use of a section's tools, covered by 0.7.5 follow-ups (#66).
- Known gap: the script that built first-review's patches from the base project is not in the repo, covered by 0.7.5 follow-ups (#66).
- Planned (0.7.5 follow-ups): the fallback agent-selection path has run once against a model or is removed, and the script that builds first-review's patches from the base project is under `tests/eval/` and reproduces the committed patches byte for byte.
  Today the fallback has never run against a model, and the build script is not in the repo.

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

## Component boundaries

- **Skills** (`bpe/skills/<name>/SKILL.md`): one per slash command, the only entry points a user types.
  A skill reads the user's arguments and the repo, and writes artifacts or dispatches agents.
  It owns its own procedure and points at references for every shared rule.
- **Agents** (`bpe/agents/`): the subagents the goal loop and the discovery passes dispatch.
  `step-executor` is the only agent that edits the tree and commits; `validator` and `final-validator` read the tree and return a findings block; `cheap-research` reads the web and returns a list.
  Input is a dispatch prompt; output is one report block the orchestrator parses.
- **References** (`bpe/references/`): the contracts skills and agents read at run time through the plugin root.
  `session-management.md` owns every format under `.ai-sessions/` and the layout of spec.md; `validator-protocol.md` owns the findings schema and the Orchestrator Playbook; `step-executor-protocol.md` owns the executor's modes and reports; `issue-format.md` owns the issue sections; `model-profiles.md` owns the profile schema and the dated tier map.
- **Scripts** (`bpe/scripts/`): the deterministic parts.
  `check-artifacts.py` and `render-artifact.py` check and render fixed-shape artifacts; `validate-findings.py` checks a findings block; `goal-state.py` holds the loop's tree tuple and state file; `goal-run-report.py` measures a run from its transcripts; `review-server.py` serves the review page.
  Each takes arguments or stdin and answers with stdout and an exit code, so a skill or an orchestrator can branch on it.
- **Hooks** (`bpe/hooks/`): `profile-check` adds the profile lookup to each `/bpe:<name>` invocation, and `context-check` reports how full the orchestrator's context is after each dispatch.
  Both report only and never block a tool call.
- **Templates** (`bpe/templates/`): the `string.Template` files `render-artifact.py` fills.
- **Development harness** (outside `bpe/`, not shipped): `tests/` with the `just check` gate, the seeded validator fixtures and eval under `tests/fixtures/seeded/` and `tests/eval/`, CI, and this repo's own BPE artifacts (`spec.md`, `plan.md`, `todo.md`, `.ai-sessions/`).

The artifacts are the seams between components: `spec.md` (written by the authoring skills, read by planning and the validators), `plan.md` and `todo.md` (written by planning, read by execution and the loop), `goal.md` (written by `/bpe:goal`, read by `/goal`), the findings block (written by validators, checked by `validate-findings.py`, read by the orchestrator and the executor), and the session summaries and lessons (written at each commit, read at the start of the next session).

## Success criteria

- `just check` exits 0, and `claude plugin validate ./bpe` passes with only the missing-icon warning.
- Every `/bpe:<name>` skill in `bpe/skills/` resolves in a session that loads the plugin.
- `check-artifacts.py` exits 0 on the spec.md, plan.md, and todo.md the skills write, and a rendered goal.md is under 4,000 characters.
- A `/bpe:goal` run on a small project converges: every todo item checked, one signed commit per batch with a session summary, a clean tree, and a final sweep with no block or warn.
- `just validator-eval` shows the validator good on at least 2 of 3 runs for each seeded fixture, with the scratch repo untouched.
- No phrase in `tests/retired-phrases.txt` appears under `bpe/`, `README.md`, or `CLAUDE.md`.
- A reader can tell what the plugin does from `## Goals` here, and how it is built from `CLAUDE.md`, without either repeating the other.
