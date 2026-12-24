---
name: retrofit
description: "Retrofit a BPE-compatible spec.md onto an existing project that lacks one, or resync an existing spec.md to the code, migrating a pre-0.7 spec to the canonical section order along the way, or marking a spec legacy when the user chooses that over a rebuild, and on one yes removing the old session summaries, archived plan and todo copies, and tracked lesson files. Reads repo state and runs a shortened Q&A focused on gaps, recording each answer as a decision the spec cites."
disable-model-invocation: true
argument-hint: "[--replace | --resync]"
---

# Retrofit Command

Add a BPE-compatible spec.md to an existing project that never went through `/bpe:brainstorm`.
Most of what a spec needs already lives in the repo; read it there instead of asking.
The shortened Q&A covers only the gaps the repo cannot answer: intent, direction, and scope.
The resulting spec.md matches the format `/bpe:brainstorm` produces, so `/bpe:plan` consumes either without knowing which skill wrote it.
With `--resync`, retrofit instead reconciles an existing spec.md to what the code does now, migrates a pre-0.7 spec to the canonical section order, refreshes any vendored rules, and offers to remove the old session summaries, archived plan and todo copies, and tracked lesson files (see Resync Mode and Old Records).
When the existing spec fails the checker, resync can instead add the legacy line, restoring the canonical section order when `spec-section-order` is among the failures, only on the user's choice.
Retrofit never writes the legacy line into a spec it creates.
It records the user's answers as decisions and tags the spec with their ids (see "Recording Decisions" below).

## Recording Decisions

Retrofit records each answer the way `/bpe:brainstorm` does ("Recording Decisions" in its SKILL.md), in the format `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` defines under "Decisions File (decisions.md)".
After each answer (the blindspot answer, each shortened Q&A answer, each part of the single confirm, and each confirmation in resync steps 1 to 5, which come before the spec write; the vendored-file confirmations of resync step 6 are not decisions and are not recorded), append one entry to `.ai-sessions/decisions-pending.md` before the next question, numbered from the highest id in `.ai-sessions/decisions.md` and the pending file.
Add the pending file to `.gitignore` when the line is missing, and say so.
At startup, when a pending file exists, show its entries and ask whether to resume from them or discard them.
The spec's sentences carry the same `[D-NNNN]` tags, and every scratch check runs against a scratch decisions file, `<scratch-dir>/decisions.md`, built from the committed file plus the pending entries.
Every exit that writes spec.md (new spec, `--replace`, resync) ends in one step: the entries the scratch decisions file adds beyond the committed file (the pending entries and any withdrawing entry, in id order) are appended to `.ai-sessions/decisions.md` (created with a `# Decisions` heading when absent), the scratch spec is moved to the repo root, and the pending file is removed.
With `--replace` and in resync that step follows "Writing spec.md" in the reference; a new spec with no spec.md shows no diff, so it runs as soon as the scratch check passes.
A new entry takes the next id after the highest in the committed file and the pending file, so the committed file counts up by one with or without pending entries.
When the spec write showed a diff and got a no, the pending file stays.

## Procedure

1. **Guard against clobbering.**
   Check for spec.md at the repo root.
   If it does not exist, proceed in new-spec mode.
   If it exists and `--resync` is in $ARGUMENTS, proceed in resync mode (see Resync Mode); the spec is edited in place, never overwritten.
   If it exists and `--replace` is in $ARGUMENTS, proceed in new-spec mode; step 5 replaces the file as "Writing spec.md" says.
   If it exists and neither flag is present, refuse: tell the user a spec.md already exists, that `/bpe:retrofit --resync` reconciles it to the code and `/bpe:retrofit --replace` replaces it as "Writing spec.md" says, then stop.

2. **Read repo state.**
   Run `ls` at the repo root.
   Read README.md if present.
   Read CLAUDE.md if present.
   Read whichever manifest files exist: package.json, pyproject.toml, go.mod, Cargo.toml.
   If the language is detectable from the manifests, read the top-level module docstrings (or equivalent package-level docs) of the main source directories.
   Go deeper than that, because step 5 writes one Goals entry per feature and an entry needs the surface, the contract, the options and defaults, and the decided rules: read the docs directory, the changelog (a `CHANGELOG.md`, release notes, or the git tags), and the public API (exported names, CLI commands and flags, endpoints, slash commands, files the project writes).
   For a large repo, list the features first and read each feature's code and docs when its entry is drafted.
   Use what these reveal to pre-fill draft answers, so the Q&A in step 4 asks only about gaps.
   Derive Invariants candidates from the same read; the repo is a higher-signal source than negating interview answers.
   The manifests give the tech stack (language, runtime, primary frameworks, package manager) as prose bullets.
   A lockfile (uv.lock, package-lock.json, Cargo.lock, go.sum) makes `- deps: frozen` a candidate; propose it only when the dependency set looks settled, and never silently.
   The main source directories make `- paths: <dir>/**[, <dir>/**]` a candidate.
   Anything README.md or CLAUDE.md states as mandatory or forbidden is a prose candidate as written.
   These candidates go to the single confirm in step 4, not to their own question.

3. **Blindspot pass.**
   Run this pass BEFORE the shortened Q&A. It calibrates the rest of the session to what the user already knows. Same shape as `/bpe:brainstorm` Step 0; `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` documents the resulting `## Starting context` section canonically.
   1. Ask ONE question about the user's starting context: domain familiarity, prior attempts at this idea, experience with this codebase. The repo state from step 2 informs the question; it does not answer it.
   2. Given the answer, surface 3-5 unknown-unknowns: questions the user probably doesn't know to ask, framed as "you may want to consider" rather than "you must answer". The user may engage with any, all, or none of them.
   3. Keep the user's context answer verbatim; step 5 writes it into spec.md under `## Starting context`. Do not paraphrase; the plan writer and validator calibrate against the user's own words.
   4. Proceed to the shortened Q&A in step 4.

4. **Shortened Q&A.**
   One question at a time, same rule as `/bpe:brainstorm`.
   Cover four topics, skipping any the repo state from step 2 already answers:
   - Project goal: what the project does and where the user wants it to go.
   - Currently in place vs planned: which parts exist and work today, which are aspirational.
   - Tooling to declare: run the same pass `/bpe:brainstorm` runs, its "Tool discovery and the single confirm" section, inline.
     Enumerate candidate MCPs with `ToolSearch` using a domain-suited query, pick candidate skills from the session reminder list, build the vendoring proposal per brainstorm's Vendoring section, then ask ONE question with the same four parts brainstorm asks: tools to confirm, drop, or extend; the Invariants candidates from step 2 plus anything the Q&A surfaced; the scope sort from the out-of-scope topic below; and the vendoring proposal (omitted when the repo is private or nothing is vendorable).
     If the user wants suggestions for external tools not in the session, dispatch the `bpe:cheap-research` subagent via the Agent tool with a single research question naming the project domain; the agent returns a ranked list of at most 10 entries (`<name> :: <one-line relevance note> :: <source URL or path>`) or the line `no relevant results` followed by one sentence naming what was searched.
     Only confirmed entries go into spec.md.
     If the repo matches none of the test-runner manifests read in step 2 (package.json, pyproject.toml, go.mod, Cargo.toml), also ask for the exact verification command (e.g. `vale docs/` for a prose project) and record it as a `**Verification command:** <command>` line in the `## Available tooling` section, between `**Skills:**` and `**Notes:**`; `/bpe:goal`'s pre-flight reads this field first, before manifest autodetect.
     When the repo shows a slow full check (a version matrix: a CI matrix, tox or nox environments, or a loop over interpreters in a task runner; or browser or end-to-end tests), fold one more part into the same question: a `**Quick command:**` and the `**Full command paths:**` globs, and propose the full command too (the repo's matrix or end-to-end command) when no `**Verification command:**` line is being recorded, in the format "Available Tooling Section (spec.md)" of `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` gives.
     With no such signal, do not ask.
     A yes records both lines after `**Verification command:**` (written too when absent, since it names the full command) and before `**Notes:**`, through the scratch, check, and move path of step 5.
   - Out of scope: what the project deliberately does not do, ever, and, for each goal, the three to five adjacent features an eager agent would bolt on without being asked (brainstorm's Adjacency pass, run against the goals the repo and the Q&A establish). Propose never, not now, or now for each, defaulting to not now; the single confirm carries the sort.

5. **Write spec.md at the repo root.**
   Every write of spec.md, a new spec included, goes through a scratch directory: write it to `<scratch-dir>/spec.md` (a `mktemp -d` directory), build `<scratch-dir>/decisions.md` as "Recording Decisions" says, and run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch-dir>/spec.md --decisions <scratch-dir>/decisions.md`; fix any hard failure, and list warnings for the user.
   Then, in one step, append the entries the scratch decisions file adds beyond the committed file to `.ai-sessions/decisions.md`, move the scratch spec to the repo root, and remove the pending file, so the root spec.md never cites an id the committed file lacks.
   When spec.md does not exist, that step runs as soon as the check passes, since there is no diff to confirm.
   With `--replace`, move the scratch spec into place as "Writing spec.md" in the reference says; when that asked and got a no, leave spec.md as it was.
   With `--replace`, the Invariants pointer bullets go into the scratch spec, and the Vendoring writes (the vendored files and the `claudeMdExcludes` entry in settings.local.json) follow the spec write, and run when the spec write moved the spec; when the spec write asked and got a no, write none of them.
   Write the sections in the canonical order defined under "Spec Section Order (spec.md)" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`, the same order `/bpe:brainstorm` writes, under `# <title>`: `## Starting context`, `## Project overview`, `## Invariants`, `## Available tooling`, `## Roadmap / phase log`, `## Goals`, `## Non-goals`, `## Component boundaries`, `## Success criteria`.
   `## Starting context` records the step 3 context answer verbatim.
   `## Goals`, `## Component boundaries`, and `## Success criteria` describe the project as it behaves today, not the first build's wish list; "Goals Section (spec.md)" in the same reference is the canonical definition, so follow it instead of restating it here.
   Goals opens with the lead paragraph and the `### Feature Status` table, then `### Rules Every Feature Follows`, then one entry per feature at the depth that definition states, built from the step 2 read.
   Mark behavior the user named as planned with a `Planned (ITEM):` sentence tied to an `**Upcoming:**` item, and a place where the code or docs fall short with a `Known gap:` sentence.
   `## Component boundaries` describes the components as they stand, and `## Success criteria` states how a reader tells the project works, as a standing description with no per-phase lines.
   Stage the build, because a deep Goals is a long section: write the Feature Status table first and confirm it, then draft the entries and confirm them in groups of related features.
   The checker's warnings on Goals shape are advisory; list them for the user and fix the ones that are real.
   `## Project overview` carries the mission (what the project is and where the user wants it to go); there is no separate mission section.
   `## Invariants` holds the rules that hold across every phase: the tech stack the step 2 manifests reveal, plus every constraint the repo or the user marks as non-negotiable (dependencies not to add, patterns to follow, things the project must never do). One bullet per rule.
   `## Roadmap / phase log` starts with `**Shipped:**` listing one line per existing `.ai-sessions/<slug>/` archive (not `goal/`, `handoffs/`, `research/`, or `retro/`) as `- <slug>: <one-line summary> (.ai-sessions/<slug>/)`, or `- none yet` if there are none, `**Upcoming:**` with the named work items the user gave in step 4, each one named by the `Planned (ITEM):` sentences that cover it (or `- none`), and `**Deferred:**` with the step 4 out-of-scope answers that are not-now rather than never, one line each with a reason or trigger (or `- none`).
   `## Non-goals` records what the project deliberately does not do, ever; step 4's out-of-scope answers split between here (never) and `**Deferred:**` (not now).
   `## Available tooling` uses the exact section format `/bpe:brainstorm` writes:

   ```markdown
   ## Available tooling

   Tools the `bpe:validator` agent should consult when reviewing diffs in `/bpe:goal` runs. `/bpe:plan` propagates these to per-section declarations in plan.md.

   **MCPs:**
   - mcp__temporal-docs__search_temporal_knowledge_sources

   **Skills:**
   - temporal:temporal-developer
   - python:python

   **Notes:** Validator should focus on workflow non-determinism, activity heartbeats, and signal/query semantics in any code under `workflows/` and `activities/`.
   ```

   If the user says no validators apply at the project level, write the section with both lists empty and `**Notes:** No domain validators apply for this project. /bpe:plan will declare "**Tools:** none" for every section.` This still creates the section so plan.md has a known structure to read.

   When vendoring was confirmed in step 4, run the Vendoring procedure from `${CLAUDE_PLUGIN_ROOT}/skills/brainstorm/SKILL.md` inline before writing, so the vendored files, the Invariants pointer bullets, and the author's `claudeMdExcludes` entry land together; with `--replace` that happens after the spec write moved the spec.

## Resync Mode

`/bpe:retrofit --resync` is the corrective for spec drift, in both directions it happens: code that moved without the spec following, and a spec whose structure predates the canonical section order.
spec.md is permanent and edited in place, so drift accumulates between phases; resync reads the code again and reconciles the spec to it.

1. Read the whole existing spec.md, then run step 2 (Read repo state) against the current tree.
   Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py spec.md` on it.
   When it exits 1, show the failure lines and offer two repairs: rebuild Goals into entries and add the missing sections (the steps below), or add the legacy line `<!-- bpe-spec: legacy -->` under the `# ` title and change nothing else, except that it also restores the canonical section order when the failure lines include `spec-section-order` ("Legacy spec" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says what the line does).
   The legacy line is added only when the user chooses it, and through the same scratch, check, and move path as step 5.
2. Check structure: compare the spec's H2 headings against the canonical order under "Spec Section Order (spec.md)" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`.
   When sections are missing, renamed, or accreted beyond that list (a pre-0.7 spec, or one edited by hand), run the Structure Migration pass below and fold its output into the same scratch file as the content reconciliation: one scratch spec, one write.
3. Compare what the repo shows against what the spec claims, section by section: `## Project overview` against what the code does now, `## Invariants` against the manifests and lockfile, `## Available tooling` against the session (when the spec has neither `**Quick command:**` nor `**Full command paths:**` and the repo shows a version matrix or browser or end-to-end tests, offer the two lines as one question, and propose the full command too, written too when absent, as a `**Verification command:**` line, since it names the full command; when the spec has them, a glob that matches no path in the repo is a contradiction for step 4, and nothing changes without a yes), `**Shipped:**` against the `.ai-sessions/<slug>/` archives on disk.
   Check `## Goals` entry by entry, in this session, by the rule under "## Comparing a Goals Entry Against the Code" in `${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md`; resync dispatches no checker.
   Two checks are resync's own because they need the whole spec: whether the `**Upcoming:**` item of each `Planned (ITEM):` sentence still exists, and each feature the code has that no entry covers.
   A rebuild of Goals into entries removes the legacy line in the same write.
   When Goals has no `### Feature Status` table, or holds phase-, release-, or issue-named subsections, offer to rebuild it into the entry form.
   A rebuild is staged: the Feature Status table first, then the entries confirmed in groups of related features, so the user approves the Goals content in parts while the scratch spec is drafted, and the step 5 write stays the single point where anything is written.
   Report the size of spec.md; when it passes 128 KB, say so and offer to move the longest entries' detail into linked files under the docs, leaving the entry with the surface, contract, and a link.
4. Ask only about contradictions, plus the quick pair offer of step 3, one question at a time: a goal the code has plainly delivered or abandoned, an invariant the code no longer honors, a tool that no longer applies.
   Do not re-run the blindspot pass or the full Q&A; resync confirms reality, it does not re-plan intent.
   The one exception is the migration of a phase-shaped spec (Structure Migration step 4), which may re-open the Q&A topics the old file cannot answer.
5. Write the reconciled spec to `<scratch-dir>/spec.md` (the checker reads the artifact type from the filename), run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch-dir>/spec.md --decisions <scratch-dir>/decisions.md` on it (fix any hard failure before going on), and move it into place as "Writing spec.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says, with the checker's warnings listed beside the change summary.
   Superseded text is rewritten in place, never appended.
   The one step of "Recording Decisions" runs with the move: append the new decisions entries, move the scratch spec over spec.md, and remove the pending file.
   A rewrite keeps the `[D-NNNN]` tag on each sentence it rewrites.
   When a rewrite drops a tagged decision, the change summary names the id, and the skill adds an entry with a `Withdraws:` line and the reason to the scratch decisions file, at the next id after the committed file and the pending entries, so the scratch check sees it.
   It is appended to `.ai-sessions/decisions.md` with the pending entries, in id order.
6. If `.claude/rules/vendored/` exists, refresh it: for each vendored file, obtain the current source text per brainstorm's Vendoring step 3, write it to the scratch directory, and show `diff -u` against the vendored copy.
   Replace only the files the user confirms.
   Report any vendored file whose source can no longer be found (a renamed skill, a deleted rules file) rather than deleting it.
7. Do not touch plan.md or todo.md; resync is a spec operation.
   Phase content the Structure Migration pass relocates lands in `.ai-sessions/`, never in plan.md or todo.md.
8. Run "Old Records (resync only)" below.

### Structure Migration (pre-0.7 and hand-drifted specs)

Maps what exists, creates what is missing, and relocates what never belonged.
Content is preserved or moved with the user's confirmation, never silently dropped.

1. Map existing sections onto the canonical nine, preserving their content.
   Mission and overview prose goes to `## Project overview`.
   Requirement and design sections sort into `## Goals`, `## Component boundaries`, and `## Success criteria`; rewrite what lands there as current behavior in feature entries, per "Goals Section (spec.md)" in session-management.md, not as the phase text it came in as.
   Out-of-scope prose splits between `## Non-goals` (never) and `**Deferred:**` (not now); the user confirms that sort.
2. Classify what maps nowhere.
   Dated addenda, work packages, interview agendas, and research notes are phase content, not project law.
   Propose moving each into the existing `.ai-sessions/<slug>/` archive of the phase it drove, or into `.ai-sessions/research/` when no archive exists for it and for research material, one confirmation per section.
   The moves are written after the step 5 spec write, and wait for a yes of their own; when the spec write asked and got a no, nothing moves.
3. Create the missing sections.
   `## Starting context` absent: ask the one context question from Procedure step 3 now and record it with the dated lead line that "Starting Context Section" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` defines, so a later reader knows it was recorded at migration rather than at project start.
   `## Invariants`: derive candidates from the repo-state read plus everything the old spec stated as mandatory or forbidden, and confirm them in one question.
   `## Goals`: when the old spec has no project-level requirements (or only phase-named subsections), build it from the repo: the Feature Status table and `### Rules Every Feature Follows` first, then one entry per feature from the Procedure step 2 read, confirmed in groups, with the staging from Resync step 3.
   Behavior the old spec described as planned becomes a `Planned (ITEM):` sentence under an `**Upcoming:**` item the user names.
   `## Roadmap / phase log`: build `**Shipped:**` from the `.ai-sessions/<slug>/` archives on disk (`goal/`, `handoffs/`, `research/`, and `retro/` are not archives), one line each summarized from the archive's accomplishment.md; take `**Upcoming:**` from the user; fill `**Deferred:**` from the sort in step 1.
4. A phase-shaped spec, where the whole file describes one work package rather than the project, migrates the same way.
   The repo-state read and the Procedure step 4 topics supply the project-level content the old file cannot; this is the one case where resync re-opens the shortened Q&A, and only for those gaps.
   The file's phase content moves out per step 2, and nothing is dropped without the user seeing it in the change summary.

## Old Records (resync only)

Run this after the spec write is settled, whether it moved the spec or the user declined the diff it showed.
It reports the old records a repo still carries and removes three groups of them on one yes.

1. Count what is there:
   - Tracked session summaries: `git ls-files ':(glob).ai-sessions/session-*.md'`.
   - Archived plan and todo copies: `git ls-files ':(glob).ai-sessions/*/plan.md' ':(glob).ai-sessions/*/todo.md' ':(exclude).ai-sessions/research/*' ':(exclude).ai-sessions/handoffs/*' ':(exclude).ai-sessions/retro/*'`, which leaves the three directories that are not plan archives alone.
   - Tracked lesson files: `git ls-files ':(glob).ai-sessions/lessons.md' ':(glob).ai-sessions/lessons-pruned.md'`.
   - The byte total of each group.
   - Whether `.ai-sessions/implementation-notes.md` exists.
   - Whether `.ai-sessions/lessons.md` or `.ai-sessions/lessons-pruned.md` exists on disk without being in the third group (an untracked lesson file).
2. With nothing in the three groups, skip the question and print nothing about records, unless an untracked lesson file exists: then print one line that names it and says it is left alone because git does not track it.
3. Otherwise print one report: each group's file count and size, then one line for a leftover `implementation-notes.md` and one for an untracked lesson file, saying each is left alone.
   Ask one question: remove the three groups?
   On a yes, run `git rm` on the three groups and nothing else.
   On a no, remove nothing.
4. Never touched: an untracked `lessons.md` or `lessons-pruned.md`, every `accomplishment.md` and `spec-package.md`, `research/`, `decisions.md`, `handoffs/`, `retro/`, and the root `plan.md` and `todo.md`.
   Resync commits nothing, so the removal is staged and the user commits it.
