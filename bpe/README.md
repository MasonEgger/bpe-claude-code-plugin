# BPE Plugin

Brainstorm-Plan-Execute development workflow with a spec that fences each phase, a lean notes file, and on-request retros.

## Overview

This plugin packages the BPE loop - a structured workflow for building software with Claude Code using test-driven development. It also keeps the few records a repo needs: a notes file for a plan's deviations and owner items, a decisions file, and a retro written only when you ask for one.

## Commands

| Command | Purpose |
|---|---|
| `/bpe:brainstorm` | Iterative Q&A to develop a project specification (`spec.md`). When a spec already exists, merges the change into it as feature entries and `Planned (ITEM):` sentences under a named `Upcoming:` item (change-only Q&A, a checked write with a diff only when the spec has uncommitted changes). Proposes invariants, sorts adjacent work into never / later / now, and on shared repos offers to vendor your rules for contributors; all confirmed in one question. Records each answer as a decision the spec cites (see "Decisions") |
| `/bpe:retrofit` | Retrofit a BPE-compatible `spec.md` onto an existing project that lacks one. Reads repo state (code, docs, changelog, public API), runs a shortened Q&A on the gaps, and builds feature-indexed Goals; pass `--resync` to reconcile an existing spec to the code (refresh vendored rules, and on one yes remove the repo's old session summaries, archived plan and todo copies, and tracked `lessons.md` and `lessons-pruned.md`, leaving an untracked lesson file, every `accomplishment.md` and `spec-package.md`, `research/`, and `decisions.md` alone), or `--replace` to replace it as a checked write (a diff and one yes only when the spec has uncommitted changes). Records its answers as decisions the same way (see "Decisions") |
| `/bpe:plan` | Transform spec into implementation roadmap (`plan.md` + `todo.md`). Refuses when `plan.md` already exists: pass `--archive` to retire it into the spec and stop (no archive directory is written), `--archive --regen` to retire it and then regenerate, or `--regen` to discard and regenerate. Dispatches `bpe:cheap-research` for external tool discovery by default; pass `--no-discover` to skip it. Reads a slice of the spec that `check-artifacts.py --slice` prints, and dispatches `bpe:code-reader` per section before drafting. Checks the draft's claims about existing code before `plan.md` is written, with a `Check first:` sub-step for a claim nobody could verify. The rounds are review, confirm, confirm, three checker dispatches at most. Drafts inside the spec's fences (Invariants, Non-goals, Deferred) and refuses to plan around them; `--archive` also records a converged plan under the spec's `Shipped:` list and folds its `Planned` sentences into Goals as current behavior, then has `bpe:claim-checker` check the entries it touched against the code and puts each mismatch to you before the spec is written. With a `### Feature Status` table in Goals, plans the named `Upcoming:` item's `Planned (ITEM):` sentences and stops when nothing is marked |
| `/bpe:execute-plan` | Implement one step at a time following the plan's sub-steps: TDD Feature steps or checklist Task steps. Checks the diff against the spec's fences before marking the step done |
| `/bpe:gh-issue` | Fetch a GitHub issue and route to brainstorm or plan based on whether it follows the issue format. The brainstorm route enters merge mode when `spec.md` exists; the plan route records the change as `Planned` sentences before planning |
| `/bpe:new-issue` | Draft a GitHub issue in the agent-ready format (imperative title, What Is Wanted, What We Already Know, Acceptance Criteria required) and post it only after confirmation |
| `/bpe:init` | Fix what `/bpe:goal` pre-flight refuses on, each write behind consent. Not the built-in `/init` |
| `/bpe:commit-message` | Generate a commit message explaining what was changed |
| `/bpe:session-summary` | Write a retro of the session to the gitignored `.ai-sessions/retro/`, only when you ask for one |
| `/bpe:handoff` | `create` writes an ephemeral handoff for a fresh agent; `continue` reads an existing one to prime a new session; `close` deletes a consumed handoff |
| `/bpe:review` | Generate an HTML view of `spec.md` / `plan.md` / `todo.md` and serve it locally for visual review with annotations; for `spec.md` it shows only the units the diff touches (against HEAD when the spec has uncommitted changes, else the merge base) and `--all` shows every unit |
| `/bpe:apply-review` | Load saved review feedback and apply changes to the reviewed artifact |
| `/bpe:wtf-wid` | WTF was I doing? Tight, fits-on-screen recap of the current session for fast re-entry |
| `/bpe:goal` | Wrap the BPE loop in a `/goal`-driven autonomous run. Pre-flights safety, writes the `/goal` argument to `goal.md`. Run with `/goal @goal.md` |

As of 0.6.0, BPE commands are implemented as skills.
Invocation is unchanged: each `/bpe:<name>` above works exactly as before.
The underlying file layout moved from `commands/<name>.md` to `skills/<name>/SKILL.md`.

## Agents

| Agent | Model | Purpose |
|---|---|---|
| `bpe:step-executor` | sonnet | Worker for `/bpe:goal` autonomous runs. Executes one batch of plan steps per invocation (a batch of one is a step) in `implement`, `fix`, or `finalize` mode. The same agent stays warm across a batch's modes through SendMessage. |
| `bpe:validator` | opus | QA reviewer dispatched cold between `implement` and `finalize`. Never edits the repo, but may run the code in a probes directory and a scratch copy. Checks the uncommitted diff against declared skills, MCPs, and linters, and against the spec's fences (Invariants, Non-goals, Deferred); returns a structured findings block. |
| `bpe:final-validator` | the goal session's model | Read-only QA reviewer dispatched once at the end of a `/bpe:goal` full or section run (the final sweep, never in step mode) over the whole branch diff, as an attack pass that runs the code. Uses the union of every section's Tools block plus the spec fences, and runs even when every section declared `Tools: none`. The sweep also checks CLAUDE.md against the files the branch changed. |
| `bpe:claim-checker` | opus | Read-only checker dispatched cold by `/bpe:plan` over a draft plan, by merge-mode `/bpe:brainstorm` over the spec entries a change touches, and by `/bpe:plan --archive` over the entries the fold-in touched and the CLAUDE.md paragraphs that name a changed file. Verifies each claim about existing code with a read, a grep, or a command in a scratch copy, never edits the repo, and returns a findings block. |
| `bpe:code-reader` | opus | Read-only reader dispatched cold by `/bpe:plan`, one per plan section, before the plan is drafted. Writes quoted lines and command output to an evidence file, never a summary, and never edits the repo. |
| `bpe:cheap-research` | sonnet | Fast, cheap external research: tool discovery, docs lookup, quick fact-checks. Dispatched by `/bpe:plan`, `/bpe:brainstorm`, and `/bpe:retrofit` when they need external info. |

## The BPE Loop

1. **Brainstorm** - Develop a thorough specification through iterative dialogue
2. **Plan** - Break the spec into right-sized implementation steps: TDD Feature steps for application logic, checklist Task steps for everything else
3. **Execute** - Implement steps one at a time, following the plan exactly
4. **Review & Record** - Review the work, record deviations and owner items in the notes file, and write a retro when you want one

## The Spec

`spec.md` is permanent.
It describes the project as it behaves today and what is planned, is edited in place as the project evolves, and is never replaced per phase; plans and todos are the per-phase artifacts, retired into the spec by `/bpe:plan --archive` when a phase ends.
`/bpe:brainstorm` and `/bpe:retrofit` write the same nine sections in the same order, so `/bpe:plan` consumes either:

| Section | Holds |
|---|---|
| `## Starting context` | Your context answer, verbatim |
| `## Project overview` | What the project is and where it is going |
| `## Invariants` | Rules that hold across every phase. Checkable ones carry a key prefix the validator enforces mechanically: `- deps: frozen` (no dependency changes without a spec change) and `- paths: src/**` (changes stay inside these paths). Everything else is prose a reader judges |
| `## Available tooling` | The MCPs, skills, and verification command the validator and executor use, plus an optional quick command and the paths that need the full one |
| `## Roadmap / phase log` | `Shipped:` (one line per converged archived plan, appended by `/bpe:plan --archive`), `Upcoming:` (specified work items, each with a Planned sentence, added by brainstorm, retrofit, the plan route of `/bpe:gh-issue`, or by hand), `Deferred:` (work deliberately not done now but worth revisiting) |
| `## Goals` | The project as it behaves today, indexed by feature (never by phase, release, or issue). Opens with a `### Feature Status` table (Feature, State, Open Work, Docs, Code), then `### Rules Every Feature Follows`, then one entry per feature holding its surface, contract, options, and decided rules. A sentence starting `Planned (ITEM):` is behavior the named `Upcoming:` item will build and has not built yet; one starting `Known gap:` is a place the code or docs fall short |
| `## Non-goals` | What the project never does |
| `## Component boundaries` | The independently implementable components, as they stand |
| `## Success criteria` | How a reader tells the project works, as a standing description |

Work the project is not doing sorts by commitment: never goes in Non-goals, not now goes in Deferred, now goes in Goals.
Brainstorm proposes the sort for the features an eager agent would otherwise bolt on (password reset next to login, rate limiting next to an endpoint), defaulting to Deferred, and you confirm in one question.
Non-goals plus Deferred is the scope fence for every phase: the plan writer drafts inside it, the executor checks its diff against it before marking a step done, and the validator checks it again in autonomous runs.

When a spec already exists, `/bpe:brainstorm` runs in merge mode: Q&A for the change only, which edits or adds feature entries and marks the new behavior `Planned (ITEM):` under an `Upcoming:` item, the merged spec written to a scratch file, checked, and saved in place with no question when git holds the spec being replaced, or after one yes/no on a diff when the spec has uncommitted changes; the run then prints what changed and recommends `/bpe:review spec`.
Before the Q&A, merge mode runs a drift check: it compares the entries the change touches with the code and asks about each mismatch.
`/bpe:plan` plans the named item's `Planned` sentences.
When a plan converges, `/bpe:plan --archive` folds that item into Goals: the `Planned` prefixes come off, the entries are corrected to what was built, and the status table and `Upcoming:` are updated; the touched entries are then checked against the code and each mismatch is put to you, and the spec is then written as the Writing spec.md rule says, with `/bpe:review spec` recommended.
A spec with a Feature Status table is planned by Upcoming item and folded in, whether or not it carries the legacy line (`<!-- bpe-spec: legacy -->`).
A legacy or pre-0.7 spec with no table is planned by the section or package you name, and the archive fold-in is skipped.
When the code has drifted from the spec, or Goals is still in the phase-named form, `/bpe:retrofit --resync` reads the repo again, reconciles the spec to it, and offers to rebuild Goals into entries.

## Artifact Gate

A hook, `hooks/artifact-check.py`, runs `check-artifacts.py` on `spec.md`, `plan.md`, and `todo.md` at a repo root, so a freehand write that breaks a rule is caught while the session can still fix it.
It runs on two events.
After a `Write` or `Edit` to one of those files it reports hard failures to the model.
At the end of a turn it checks the artifacts that differ from HEAD and blocks the stop once; the second stop goes through, with a message that names each file that still fails and its rules.
The hook acts only in a repo whose root holds a 0.7-layout `spec.md`, which is the signal that the repo is a BPE repo, and it is silent everywhere else.
It never denies or rewrites a write, and it prints nothing when it cannot run its check.
If you own a spec from before these rules, run `/bpe:retrofit --resync`: it offers to rebuild Goals into entries, or to add the legacy line, restoring the canonical section order when `spec-section-order` fails, and change nothing else.
`hooks/artifact-check.md` has the full behavior.

## Decisions

`/bpe:brainstorm` and `/bpe:retrofit` record each answer you give as an entry in `.ai-sessions/decisions.md`, numbered `D-0001`, `D-0002`, and so on, and the spec sentences that state a decision end with its tag, `[D-0001]`.
While a session runs, entries wait in `.ai-sessions/decisions-pending.md`, which is gitignored; the skill adds that line to `.gitignore` when it is missing.
`check-artifacts.py` holds the two files to each other with three rules: `decision-uncited` (an id no tag cites), `decision-unknown` (a tag with no entry), and `decisions-format` (a malformed file).
They are hard failures on a strict spec and warnings on a legacy one.
A spec is saved through a scratch directory, and in new-spec and merge mode alike the pending entries move into `decisions.md` in the same step as the spec, so the committed spec never cites an id the committed file lacks.
The plan fold-in stops when a pending decisions file exists and the fold-in would drop a tagged decision, because a committed entry cannot skip the ids the pending file holds; resume or discard that brainstorm or retrofit first.
`references/session-management.md` holds the format.

## Stale Install Warning

A `SessionStart` hook, `hooks/install-check.py`, warns when the marketplace checkout on your machine holds a newer version of this plugin than the installed copy, which happens after a marketplace refresh that did not update the plugin.
It prints one line naming both versions and the `claude plugin update bpe@bpe` command, only in a BPE repo, and it is silent in every other case.
It makes no network call, so it cannot see a release the checkout does not hold; it cannot fire in a session that loads the plugin with `--plugin-dir`; it cannot warn from an installed copy older than 0.7.10, which has no such hook; and it never updates anything.
`hooks/install-check.md` has the full behavior.

## Vendored Rules

On a shared repo (public remote, or a LICENSE plus a public-host remote), `/bpe:brainstorm` offers to copy the hard rules from your own skills and rules into the repo, so a contributor's agent follows them without having your skills.
You confirm the set in the same question as everything else.
On a solo or private repo nothing is written; the spec's Invariants just name the governing skill.

What it writes:

- `.claude/rules/vendored/<domain>.md`: a verbatim copy of the source's `## Hard Rules` block (or a confirmed extract when the source has none), with `paths:` frontmatter so it loads only for matching files. Claude Code discovers `.claude/rules/` recursively, so contributors get these automatically.
- One pointer bullet per file in `## Invariants`: `- Python: per .claude/rules/vendored/python.md`.
- `"claudeMdExcludes": ["**/.claude/rules/vendored/**"]` in your gitignored `.claude/settings.local.json`, so your own sessions skip the copies (your live skills are the source) while contributors load them. The exclusion is per machine.

Sources are your session skills, `~/.claude/rules/*.md`, and any file `~/.claude/CLAUDE.md` imports.
Craft rules for an artifact class the project produces are always proposed; doc-hygiene rules only when prose docs are a primary artifact; a source marked `never vendored` in its description is never proposed, which is where personal voice belongs.
Give a skill a `## Hard Rules` block (bullets only, self-contained, nothing private) and vendoring becomes a byte-for-byte copy; `/bpe:retrofit --resync` refreshes the copies from their sources with a diff.

## Session Management

Records live in `.ai-sessions/` at the project root:

- **notes.md** - The committed notes file for the plan in flight: `## Deviations` (where a step departed from the plan) and `## Owner Items` (findings only the owner can settle). Each section exists only when it has an entry, and the file does not exist until the first one.
  `/bpe:plan --archive` folds it into the spec and deletes it
- **retro/** - Retros from `/bpe:session-summary`, written only when you ask, and gitignored.
  No commit, no goal loop, and no other skill writes one
- **Lessons** - BPE keeps no lesson file.
  A lesson is kept by editing the file that acts on it (the project CLAUDE.md, a rules file, a skill or reference), on your yes.
  A goal run records it as an owner item instead
- **decisions.md** - The record of each answer you gave in a brainstorm or retrofit (see "Decisions")

Plan archives are no directory and no `accomplishment.md`: `/bpe:plan --archive` moves nothing into `.ai-sessions/`, and archive directories from earlier releases keep the files they hold.
`/bpe:execute-plan` reads plan.md, todo.md, the notes file when it exists, and the last five commit subjects at startup, and no summary or retro.
Format specs and workflow rules live in `references/session-management.md`, which the relevant skills read directly; it is a shared reference document, not a skill of its own.

## Autonomous Mode

Requires Claude Code v2.1.139+.

`/bpe:goal` wraps the BPE loop in Claude Code's `/goal` autonomous-execution primitive.
The parent session orchestrates; the work is delegated to the `bpe:step-executor` subagent, one batch per invocation (a batch of one is a step).
A batch is the consecutive unchecked `todo.md` steps that share one `**Batch:**` name in `plan.md`; `/bpe:goal` refuses a plan with no Batch lines.
The executor stays warm across a batch's modes: the parent starts it with an Agent call for `implement`, then sends `fix` and `finalize` to the same agent with SendMessage.
The validator is dispatched cold every time.
The parent's transcript stays small, and `/goal`'s evaluator watches it to decide when the run is complete.

```mermaid
flowchart TD
    A["/bpe:goal [full|section|step]"] --> B["Pre-flight checks<br/>(refuses on main, dirty tree, missing files)"]
    B --> C["Writes /goal argument to goal.md<br/>(condition + read instruction + hard rules)"]
    C --> D["User runs: /goal @goal.md"]
    D --> E["Parent loop: one dispatch at a time"]
    E --> F["Agent(bpe:step-executor mode=implement)<br/>whole batch, work left uncommitted"]
    F --> G{"Section's Tools<br/>block declares<br/>validators?"}
    G -->|yes| H["Agent(bpe:validator), cold<br/>never edits, may run code in scratch,<br/>consults declared skills/MCPs/linters<br/>+ the spec's fences; tree checked around it"]
    H -->|"block before pass 4, or warn"| I["SendMessage(mode=fix)<br/>to the warm executor"]
    I -->|"not confined: confirm pass, at most three"| H
    I -->|"confined fix, or a warn at pass 3 or 4"| J
    H -->|"block at pass 4"| X["Failure: echo evidence and RESUME, STOP"]
    G -->|no| J["SendMessage(mode=finalize)<br/>notes file when it changed, one commit per batch, push"]
    H -->|"clean or info-only"| J
    J --> M{"Context at a<br/>threshold?"}
    M -->|"yes"| N["CHECKPOINT: STOP<br/>user runs /clear, then /goal @goal.md"]
    M -->|"no"| K{"Unchecked items<br/>remain?"}
    K -->|yes| E
    K -->|no| L["Final sweep (full and section runs only)<br/>bpe:final-validator attack pass over the whole branch diff<br/>one extra commit for its fixes, or for its follow-ups"]
    L --> Z["/goal evaluator: condition met?"]
```

Modes:

- `full` (default): converges only when every item in `todo.md` is checked off, tests pass, and the final sweep's last pass returned clean. The main use case.
- `section <name>`: converges after every item in a labeled section is checked off, tests pass, and the final sweep's last pass returned clean.
- `step`: converges after one item, with no final sweep. Rarely useful; for a single interactive step, use `/bpe:execute-plan` instead. `step` is here for the case where you want the autonomous-mode contracts (SHA verification, one commit per batch, push) on one item.

Quick and full test commands:

- The spec's `## Available tooling` section may hold two optional lines, `**Quick command:** <command>` and `**Full command paths:** <glob>[, <glob>]`.
  A spec has both or neither (`check-artifacts.py` fails a lone line as `tooling-quick-pair`).
- `/bpe:goal` resolves the verification command through a cascade: the spec's `**Verification command:**` line first, then the test-runner manifest, then asking you.
  That command is the run's full command, and it is what the goal condition and goal.md's `Test:` line name.
- Each executor dispatch picks the command it runs with `goal-state.py test-command --full "<Test: line>"`.
  In a full or section run, a batch whose changed files (untracked, deleted, and both names of a moved file included) match none of the globs runs the quick command, and any other batch runs the full one.
  Step mode, a run with no recorded mode, and the final sweep always run the full command.
- The orchestrator picks the command again for each executor report, with `--rev <sha>` for a Finalize-Report because the tree is clean after the commit.
- The final sweep opens with one run of the full command, since a quick-command batch never ran it.
  A red run becomes a `full-test-failure` finding and goes to a cold `mode=fix` before pass 1.

Hard guarantees:

- **Refuses to run on `main`/`master`.** Create a feature branch first.
- The subagent commits with `git commit -S -F commit-msg.md`, then `git push`. If push fails, it stops cleanly with a `Failure:` report.
- Interrupted dispatches (usage-limit pause, crash, killed subagent) never leave half-finished work behind: on the next turn the orchestrator resets the tree to the last commit (`git reset --hard && git clean -fd`; if auto mode denies the reset, it stashes the tree as `goal-resume: <batch> <date>` instead), unchecks the batch's steps, and redoes the batch from `mode=implement`. A validator that dies on an unchanged tree is dispatched again once; a second validator on the same pass that ends with no report stops the run with a `Failure:` and RESUME. An interrupted final sweep reruns from iteration 1. The commit is the only durable unit.
- The orchestrator never runs `/clear` or `/compact` itself. The one allowed clear is the CHECKPOINT path: the `context-check` hook reports context use against a 1,000,000-token window after each dispatch, and at 90 percent after a verified finalize or 95 percent after any dispatch the orchestrator echoes a `CHECKPOINT:` block and stops without dispatching. You then run `/clear` and `/goal @goal.md`, which starts at the first unchecked item. A checkpoint is a pause, not a failure.
- `/goal clear` is the escape hatch, and it also ends a stop: after a `Failure:` or CHECKPOINT stop, the stop-hook may re-prompt, and the orchestrator repeats its block and does nothing else until you clear the goal or tell the session to continue. Subagent reports remain in the transcript for review.

The fix loop is one review, up to two confirms, and a fourth pass only after a simplify round at pass 3.
`iter` is the pass number on a batch, starting at 1.
Pass 1 reports every `block` and `warn` it can find, and every fix round after it is scoped to those findings.
A fix after a warn-only verdict that touches only the files the findings name (a class finding's `sites` included) or test files, and stays within 40 changed lines, is confined and finalizes with no further pass.
A fix that changed nothing, that defers a finding, or that reports a reproduced bug is never confined.
Any other fix gets a confirm that receives the previous findings, the fix delta, the probes directory, the class sites, and any finding the executor deferred, and raises findings only on that delta, on what is still open, or on a reproduced, reachable bug.
A fourth pass is the last; the only stop the review loop itself produces is a `block` at that pass, which the orchestrator surfaces as a `Failure:` with its evidence and echoes RESUME.
A fix round at pass 2 or 3 becomes a simplify round when a `block` (or a `warn` marked harmless) sits within three lines of the last fix, or, at pass 3, when any `block` is open; the executor then prefers deleting or merging code over another patch, and the next pass follows.
A `warn` at pass 3 with no simplify round gets one fix round and finalizes.
A shown bug that loses, changes, or exposes no data, blocks no action, and corrects itself is a `warn`, not a `block`.
In step mode every fix before the last round gets a confirm, since there is no final sweep.
The playbook's `## Stops` table lists every path that ends a batch or a run, with the retry it allows and what the owner does next.

A defect the run introduced, or whose fix is small, is at least a `warn`, so the pass that finds it also fixes it.
`info` is for the owner only: it never triggers a fix and carries an `owner_reason` of `pre-existing-large`, `decision`, or `environment`.
A preference is not a finding at all.
Every executor report goes through `scripts/validate-report.py` before the orchestrator acts on it.
The script checks the required fields, that `Known-defects:` reads `none`, that every `Self-check:` exit is 0, and that the `Tests:` line matches the run `goal-state.py run-tests` recorded for the picked test command (`goal-state.py test-command`; a command piped to something else, a different exit code, or a tree edited after the last recorded run fails).
A report that fails is sent back once, in the same mode, with a `Report return:` line that quotes the script's stderr; a second failing report stops the run.
A `Failure:` block gets no send-back, and neither does a failing Finalize-Report, whose commit is already made: that is a rule violation and stops the run.
The executor runs the picked test command only through `goal-state.py run-tests`, never bare or piped, so the record exists to compare against.
A validator's findings block in a goal run must carry `tree` and `batch`: `validate-findings.py --batch NAME` exits 4 on a block with no `tree`, no `batch`, or another batch's name, and the orchestrator drops that block and dispatches the validator again once.

Validators may run the code they review, in a probes directory and a scratch copy of the tree, and never edit the repo.
Around each validator dispatch the orchestrator runs `goal-state.py snapshot` and `goal-state.py compare`: `compare` reports one of four statuses.
`same` continues.
`untracked-only` (the validator added files): the findings stand and the next executor dispatch deletes the added paths first.
`batch-files` (a file in the snapshot changed or vanished): the pass is void, a `mode=fix` dispatch restores the files, and the validator is dispatched once more.
`repo-state` (HEAD, the real index, the stash count, or the worktree count changed), or a second violation in the same batch, stops the run.
The loop's state (batch, `iter`, agent ids, probes directories, unconfirmed fix deltas) lives in `.ai-sessions/goal/goal-state.json`, in a directory that git ignores, so a `/clear` or a compaction loses nothing.

In full and section runs, the final sweep follows the last todo item.
`bpe:final-validator` reviews the whole branch diff once, even when every section declared `Tools: none`.
The sweep is an attack pass: it runs the code and tries to break each new or changed entry point, checks every bullet under `## Owner Items` in the notes file against the branch as it stands, and reads every fix delta that finalized without a confirm.
If it reports `block` or `warn`, a cold `mode=fix` dispatch applies them and the sweep reruns, under the same rounds.
Fixes from the sweep land in one extra commit ("Apply final sweep fixes") with no todo items checked off.
A sweep that ends clean but reports new `info` findings (owner items) lands them in one extra commit ("Record final sweep follow-ups"): the notes file with the new bullets under `## Owner Items`, and no other file.
Findings that already appear as bullets in the notes file (same file, rule, and message, or same file, line, and rule when both carry a line) are dropped first and named in the closing message.
A bullet that no longer holds is removed from the notes file in that commit, through the `Dropped bullets:` list the orchestrator puts in the dispatch, and a sweep with nothing to add or remove makes no commit.
A finished run ends with a `Needs you` list, and the orchestrator files nothing for it; the closing message then names `/bpe:plan --archive` as the next step.
In full and section runs the list holds every owner item the final sweep reported, including ones already recorded as bullets in the notes file; in step mode it holds the owner items the step's finalize added to the notes file.
When there are none, the list is the line `Needs you: nothing.`
The sweep diffs against `goal-state.py base`, the merge base with the default branch (the first that exists of origin/HEAD, origin/main, origin/master, main, and master); in full and section mode `/bpe:goal` pre-flight refuses to start when no default branch exists.

`/bpe:goal` writes the assembled `/goal` argument to `goal.md` at the repo root: the condition, the instruction to read the orchestrator playbook in `references/validator-protocol.md` ("## Orchestrator Playbook") before the first dispatch and again only after a `/clear` or a compaction, and the hard rules, together under `/goal`'s 4000-character cap. You then run `/goal @goal.md`. Claude Code's `@` expansion inlines the file contents as the `/goal` argument, so no copy-paste is needed. The condition leads (the evaluator focuses on its AND clauses). `goal.md` is intended to be gitignored; `/bpe:goal` refuses to run if it isn't. The file MUST NOT start with `/goal ` since `@goal.md` already supplies the argument; the command writes the body only.

Three hard contracts the orchestrator enforces:

- **SEQUENTIAL DISPATCHES ONLY.** Exactly one dispatch at a time: either an `Agent` call or a `SendMessage` continuation (of the warm executor, or of the validator for a length-cap resend). In a headless run (`claude -p`) the `/goal` evaluator need not end the turn between dispatches, so one turn can hold several; each is still sent only after the previous report has returned and its playbook steps have run, and never two are outstanding. The Agent tool's standard guidance encourages parallel dispatches for independent work; that guidance does NOT apply here because todo.md items share state (todo.md checkmarks, git state, the test suite). Parallel dispatches corrupt all three. The orchestrator rules forbid parallel dispatches; the subagent has a defense-in-depth pre-flight that aborts on a non-empty `git status --short` (which a concurrent subagent would leave).
- **A finalize commit is verified by its reported SHA.** After each finalize dispatch, the orchestrator parses the `Commit:` SHA from the report and verifies that exact commit (not `HEAD`, which is unreliable if anything raced) against the report. No per-commit summary file is written: the commit carries the work, the notes file when it changed, and its message. Stops on a mismatch.
- **Exactly one commit per finalize dispatch, which is one per batch.** No follow-ups, no fixups, no amends, no `--no-verify`. If a subagent discovers something needs fixing after its commit lands, that's a `Failure:`; the orchestrator does NOT make the follow-up.

Put your session into auto mode before pasting so subagent tool calls don't prompt you mid-loop. The exact mechanism depends on your client (TUI users typically toggle this with a keyboard shortcut).

## Scripts

`scripts/` holds the stdlib-only helpers that skills and the loop call:

- `review-server.py`: serves the `/bpe:review` page.
- `validate-findings.py`: schema and length-cap check for a validator's findings block; `--batch NAME` also requires the block's `tree` and a matching `batch` (exit 4).
- `goal-state.py`: the working-tree tuple and the loop's state file (`show` also reports the branch and exits 3 on main or master), plus the confined-delta check, `near-delta` (prints a delta's added and removed line counts and the block findings, or harmless warns, that sit inside its hunks; it only reads), `test-command` (prints the quick or the full test command for the current changes, or for the paths of a commit with `--rev`; it only reads), and `run-tests`, which records each test run (run `python3 scripts/goal-state.py --help` for its subcommands).
- `validate-report.py`: checks an executor report's fields and, unless `--shape-only`, its `Tests:` line against the test run `goal-state.py run-tests` recorded; the required fields are read from `references/step-executor-protocol.md` at run time.
- `goal-run-report.py`: token and dispatch accounting for a goal run, by batch, with stops, idle time, and findings that surfaced after a finalize; it reads headless transcripts too, where reports arrive as Agent tool results and task notifications.
- `check-artifacts.py`: structure check for `spec.md`, `plan.md`, and `todo.md`.
  A 0.7-layout spec is held to hard rules (all nine sections, the Feature Status table, matching Upcoming items and Planned sentences, and status rows that match entries) unless it carries the legacy line `<!-- bpe-spec: legacy -->`, which turns them into warnings.
  Its decision rules (`decision-uncited`, `decision-unknown`, `decisions-format`) read `.ai-sessions/decisions.md`, or the file `--decisions PATH` names.
  `--hard-only` prints only the hard failures.
- `render-artifact.py`: renders `todo.md`, `goal.md`, and issue bodies.

## Model Tiers

A model comes from a skill's or agent's frontmatter, or from the session for the five skills with no `model:` line (apply-review, brainstorm, plan, retrofit, review).
The other nine skills pin `sonnet`, and five agents pin `opus` or `sonnet`.
`final-validator` runs on the goal session's model.
Choose the session model with `/model` before invoking one of the five.
The dated advice on which model to pick lives in [references/model-tiers.md](references/model-tiers.md).

## Installation

Install via the marketplace registered in this repo:

```
/plugin marketplace add MasonEgger/bpe-claude-code-plugin
/plugin install bpe@bpe
```

See the [top-level README](../README.md) for marketplace details and upgrade notes.

## Reference

- [How I Actually Use the Damn Thing](https://mason.dev/blog/how-i-actually-use-the-damn-thing/) - The BPE loop explained
- [What I Found Actually Works](https://mason.dev/blog/what-i-found-actually-works-with-ai/) - Prompts as code philosophy
- [Skills, Plugins, and MCP Oh My](https://mason.dev/blog/skills-plugins-and-mcp-oh-my/) - Claude Code customization approach
