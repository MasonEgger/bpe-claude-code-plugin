# Session Management

This file is the single source of truth for the format and workflow of session artifacts in `.ai-sessions/`. The `/bpe:session-summary`, `/bpe:execute-plan`, and `/bpe:handoff` commands all read it directly via `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`. It also canonically documents spec.md: the full section order (see "Spec Section Order (spec.md)" below) and the `## Starting context`, `## Available tooling`, `## Invariants`, `## Roadmap / phase log`, and `## Goals` sections (each defined in its own section below), which `/bpe:brainstorm` and `/bpe:retrofit` write, and the plan-archive layout that `/bpe:plan --archive` writes (see "Plan Archives (accomplishment.md)" below).

## Purpose

Track structured session history and accumulated lessons in the project's `.ai-sessions/` directory. Write session summaries after each work session. Maintain `lessons.md` with reusable insights organized in a hybrid chronological/categorical format.

## Directory Structure

All session artifacts live in `.ai-sessions/` at the project root:

- `.ai-sessions/lessons.md`: accumulated cross-session learnings
- `.ai-sessions/decisions.md`: the committed, append-only record of every answer the owner gave in a brainstorm or retrofit (see "Decisions File (decisions.md)" below)
- `.ai-sessions/decisions-pending.md`: gitignored working file that holds a session's answers until the spec is confirmed (see "Decisions File (decisions.md)" below)
- `.ai-sessions/session-{YYYYMMDD}-{HHMM}-{slug}.md`: individual session summaries (e.g. `session-20260101-0900-plugin-setup.md`)
- `.ai-sessions/handoffs/handoff-{YYYYMMDD}-{HHMM}-{slug}.md`: short-lived forward-looking documents written by `/bpe:handoff` (see "Handoff files" below)
- `.ai-sessions/implementation-notes.md`: gitignored mid-step deviations log written by `bpe:step-executor` (see "implementation-notes.md Format" below)
- `.ai-sessions/{slug}/`: one archived plan per directory, written by `/bpe:plan --archive`; holds the retired `plan.md`, `todo.md`, and an `accomplishment.md` (see "Plan Archives (accomplishment.md)" below)

Create the directory with `mkdir -p .ai-sessions` (or `mkdir -p .ai-sessions/handoffs`) if it does not exist.

## Session Summary Files

### Naming Convention

Files follow the pattern: `session-{timestamp}-{slug}.md`

- **Timestamp**: Generate via `date +%Y%m%d-%H%M`. Do not substitute `date` invocations or shell time variables.
- **Slug**: 2-3 word kebab-case description of the session's primary focus. When a session has no clear single focus, use `mixed-work`.

### Session Summary Template

```markdown
# Session Summary: {Descriptive Title}

**Date**: {YYYY-MM-DD}
**Duration**: {approximate duration}
**Conversation Turns**: {count}
**Estimated Cost**: {estimate based on token usage}
**Model**: {model used}

## Goal Context

_Omit this section entirely if the session was not driven by `/goal` / `/bpe:goal`._

- **Condition**: {the exact /goal condition string used, ≤200 chars}
- **Mode**: {step | section | full}
- **Outcome**: {converged | cleared by user | failed: <reason> | spun without converging}
- **Turn count**: {number}
- **Subagent dispatches**: {number of `bpe:step-executor` invocations}
- **Steps completed**: {N of M unchecked items checked off}

## Key Actions

- {Action 1 with brief description of outcome}
- {Action 2 with brief description of outcome}
- ...

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| {User's prompt or command} | {What Claude did} | {Result} |
| ... | ... | ... |

## Efficiency Insights

**What went well:**
- {Efficient approach or good tool usage}

**What could improve:**
- {Missed opportunity or inefficiency}

**Course corrections:**
- {Any mid-session changes in approach}

## Process Improvements

- {Specific, actionable suggestion for future sessions}
- ...

## Observations

- {Interesting patterns, noteworthy moments, or highlights}
- ...

## Deviations from Plan

_Optional. Holds the bullets absorbed from `.ai-sessions/implementation-notes.md` for the step the summary covers. Leave this section out when there are none._

- {Plan said / Deviated / Impact, as the notes file records them}
- ...

## Follow-Ups

_Optional. Leave this section out when the dispatch carried no `Info findings:` block, or when the block holds no finding: a `<base>..<head>` pair line (an unconfirmed delta) is not a finding and gets no bullet. The section holds only owner items, the `info` findings that need the owner (each carries an `owner_reason`). A summary never lists under it something the run could have fixed._

- {<file>[:<line>] (<rule>, <owner_reason>): <message>, one bullet per `info` finding; the final sweep matches a finding to a bullet by the key in `validator-protocol.md` "## Final Sweep", and the final sweep re-reports the bullets that still hold, which feeds the closing `Needs you` list built per `validator-protocol.md` "### The Needs-You List"}
- ...

## Suggested Skills for Next Session

- {Skill name (e.g. `python:python`): one-line note on why it matters for the likely next step}
- ...
```

### Goal Context Populating Rule

Include the **Goal Context** section only when the session was driven by `/goal` (typically set up via `/bpe:goal`). Detect this by checking whether a `/goal …` invocation appears in the conversation, or whether the orchestrator-loop pattern from `/bpe:goal` was used. Populate from what's visible in the parent transcript:

- **Condition**: copy the exact condition string from the `/goal` invocation. If multiple goals ran in one session, list each.
- **Mode**: read from the orchestrator block's "Mode:" line, or infer (`step` if one item, `section` if one labeled group, `full` if the whole plan).
- **Outcome**: `converged` if the evaluator declared success; `cleared by user` if `/goal clear` was run; `failed` (with reason) if the loop stopped on a subagent `Failure:` report; `spun` if it kept going without making progress.
- **Turn count / dispatches / steps**: count from the transcript. Approximate is fine.

Omit any individual field that's genuinely unknowable. Omit the whole section if no goal ran.

### Suggested Skills Populating Rule

The "Suggested Skills for Next Session" section gives the next `/bpe:execute-plan` run an explicit hint about which skills to invoke at its hardened skill-loading step. Populate it based on what the *next* step needs, not a log of what the current session loaded. Include a skill if the next step will need it (whether or not the current session used it); omit a skill the current session used incidentally if the next step will not need it. For example, if the current session edited Python tooling but the next step is documentation cleanup, omit `python:python` and include only the docs-relevant skills. Omit the section entirely only if the next session genuinely needs no skills.

## Lessons Learned (lessons.md)

### Hybrid Format

The `lessons.md` file uses a hybrid structure combining chronological and categorical organization:

- **Recent section**: The 10 most recent lessons, newest first. Provides quick access to fresh insights.
- **Category sections**: Lessons organized by topic (Python, Testing, Git, Tooling, Architecture, Workflow, Debugging, etc.). Provides lookup by domain.

Each lesson entry includes a date in parentheses: `- Lesson text (YYYY-MM-DD)`

### Lessons.md Template

Use this skeleton when initializing a new `lessons.md`. Category sections are created on demand; the template intentionally does not prescribe a fixed set. Categories are flat top-level (`##`) headings; do not nest them under a `## Categories` parent.

```markdown
# Lessons Learned

## Recent
<!-- 10 most recent lessons, newest first -->
- {Most recent lesson} ({YYYY-MM-DD})

<!--
Category sections live below. Create each one only when at least one
lesson belongs to it. Use the most specific applicable category.
Common starting points: Python, Testing, Git, Tooling, Architecture,
Workflow, Debugging. Other valid examples: Infrastructure,
Documentation, Performance, Security, DevOps, Plugin Development.
Omit categories with zero entries.
-->

## {Category}
- {Lesson} ({YYYY-MM-DD})
```

### Capturing Lessons

When identifying lessons from a session:

1. Focus on **specific, actionable insights**, not generic advice.
2. Prefer concrete over abstract: "Use `just check` instead of running linters individually" beats "Run linters efficiently".
3. **Deduplicate** against existing entries; update wording and date if substantially similar.
4. Keep the Recent section to 10 entries maximum; move older entries to categories only.
5. Create new category headings as needed; use judgment for the most specific fit.

### Category Guidelines

- Create categories as needed; the list above is a starting point, not exhaustive.
- A lesson belongs in the most specific applicable category.
- If a lesson fits multiple categories, pick one; avoid duplicating across categories.
- Categories with zero entries can be omitted from the file.
- Common additional categories: Infrastructure, Documentation, Performance, Security, DevOps, Plugin Development.

### Lesson Quality Examples

**Good lessons (specific, actionable):**
- Use `uv run --script` for standalone Python scripts; no virtualenv needed (2026-02-24)
- The ruff formatter handles import sorting; no need to configure isort separately (2026-02-25)
- Always read the most recent `.ai-sessions/` summary before starting execute-plan (2026-02-25)
- Ansible `--check` flag prevents accidental changes during testing (2026-02-24)

**Bad lessons (too generic, not actionable):**
- Python is good for scripting
- Always write tests
- Use version control
- Read documentation

## Integration with BPE Workflow

### `/bpe:execute-plan` Step 2: Find the Most Recent Summary

Before beginning work in `/bpe:execute-plan`, check whether `.ai-sessions/` exists. If it does, identify the most recent session summary by sorting filenames lexicographically; the embedded `{YYYYMMDD}-{HHMM}` timestamp makes lexicographic order equal chronological order. Do not rely on filesystem mtime, which can be misleading after edits or git operations. Read that summary in full before beginning implementation.

### `/bpe:execute-plan` Step 3: Honor "Suggested Skills for Next Session"

If the latest summary contains a "Suggested Skills for Next Session" section, treat its entries as inputs to the hardened skill-loading step. Invoke those skills in addition to any the agent identifies from the current tech stack; the previous session's recommendation is a hint, not a cap.

### Relationship to `/bpe:handoff`

For mid-session, forward-looking baton passes (handing the conversation to a fresh agent without finishing the current work), use `/bpe:handoff` instead of writing a session summary. Handoffs live in `.ai-sessions/handoffs/` so the next agent can find them without being told a path, but they are **not** durable artifacts. They are intended to be deleted once consumed.

## Handoff files

### Naming and location

Handoff files follow the pattern: `.ai-sessions/handoffs/handoff-{timestamp}-{slug}.md`

- **Timestamp**: same `date +%Y%m%d-%H%M` rule as session summaries.
- **Slug**: 2-3 word kebab-case description of the focus the next session will pick up. Use `general` if there is no clear single focus.

### Lifecycle

Handoffs follow a three-step lifecycle, each step driven by an explicit subcommand:

1. `/bpe:handoff create [focus]`: write the document at the end of a session.
2. `/bpe:handoff continue`: at the start of the next session, read the document and prime the conversation. This is pure-read; it does not delete the file.
3. `/bpe:handoff close`: delete the document once the handoff has been picked up and is no longer useful. This is the primary cleanup path.

`/bpe:session-summary` keeps a safety-net scan: at the end of a session, it checks `.ai-sessions/handoffs/` for any leftover `.md` files and prompts the user about cleanup, so stale handoffs do not slip into a commit if `close` was forgotten.

### Cleanup paths

- **Primary**: `/bpe:handoff close`, explicit deletion after the handoff has been consumed.
- **Safety net**: `/bpe:session-summary`, end-of-session scan that prompts about any remaining handoffs.

In both cases: default to keep on uncertainty; delete only on explicit confirmation.

### Gitignore guidance

`.ai-sessions/handoffs/` may or may not be tracked depending on project preference. If handoffs should never be committed, add `.ai-sessions/handoffs/` to `.gitignore`. Otherwise, lean on the cleanup prompts to remove individual handoffs once consumed.

### Not auto-read

Unlike session summaries, handoffs are **not** auto-read by `/bpe:execute-plan` at startup. The next agent should run `/bpe:handoff continue` to read an existing handoff, then `/bpe:handoff close` once the work has been picked up. If `/bpe:execute-plan` notices a leftover handoff file, it points the user at `/bpe:handoff continue` rather than consuming the file itself.

## implementation-notes.md Format

`.ai-sessions/implementation-notes.md` is the deviations log: a short-lived scratch file where `bpe:step-executor` Mode: implement records mid-step departures from plan.md, so that context survives to the finalize dispatch (which runs with a fresh context).

- **Purpose**: mid-step deviation tracking. When implement work departs from plan.md's prescription (edge case, blocked path, better approach found mid-work), the deviation and its consequence are recorded when they happen instead of dying with the dispatch.
- **Format**: one `## Step N` heading per affected step, followed by a bullet list: `- Plan said: <what>`, `- Deviated: <what actually happened>`, `- Impact: <consequence>`. Steps with no deviation get no section.
- **Lifecycle**: created by Mode: implement (its deviations-log step) when the first deviation occurs. Absorbed during Mode: finalize: the session-summary procedure extracts the step's section into a `## Deviations from Plan` section of the session summary, then removes the absorbed section from implementation-notes.md, deleting the file when no sections remain. Gitignored; never staged.

## Plan Archives (accomplishment.md)

`/bpe:plan --archive` retires a finished or superseded plan into `.ai-sessions/<slug>/`.
`--archive` alone archives and then stops: it preserves the plan without generating a fresh one, and `/bpe:plan` writes a new plan on a later run when you are ready.
`--archive --regen` archives first and then regenerates in the same run.
This section is the canonical definition of the archive layout and the accomplishment.md format; the plan skill's Archive routine conforms to it.

### Archive Layout

```
.ai-sessions/
  <slug>/                 e.g. init, v1, add-user-auth
    plan.md
    todo.md
    accomplishment.md
```

- **Slug**: 2-3 word kebab-case, proposed from plan.md's stated goals and the checked todo items (`init` or `v1` for a project's first archive). The user confirms or edits the slug before any file moves.
- **plan.md / todo.md**: the retired files, moved verbatim from the repo root. Do not edit them during the move.
- **accomplishment.md**: written fresh at archive time per the template below. It is the durable record of what the plan achieved; the moved files are the raw material.
The `## Spec Slice` is captured before the Archive routine's fold-in rewrites `## Goals`, because after the fold-in the `Planned (ITEM):` sentences it quotes are gone from the spec.

### accomplishment.md Template

```markdown
# Accomplishment: {Descriptive Title}

**Archived**: {YYYY-MM-DD}
**Convergence**: {converged | partial: N of M items checked | failed: <one-line reason>}

## Spec Slice

{The spec.md slice this plan implemented: copied when short, summarized when long}

## What Got Done

- {Checked todo item or commit subject}
- ...

## Deferred or Dropped

- {Unchecked item or mid-flight cut, with a one-line reason}
- ...

## Notable Decisions

- {Mid-execution decision worth remembering, e.g. from session summaries' Deviations from Plan sections}
- ...

## Files Touched

- {path}
- ...

## Lessons Cross-Reference

- {Pointer to lessons.md entries captured during this plan, quoted or dated, or "none captured"}
```

Populate "What Got Done" from todo.md's checked top-level items and the plan's commit subjects (`git log --oneline` over the plan's branch).
Use "Deferred or Dropped" and "Notable Decisions" sparingly; `render-artifact.py` always writes both headings and renders an absent list as `- none`.

## Decisions File (decisions.md)

`.ai-sessions/decisions.md` records each answer the owner gave while `/bpe:brainstorm` or `/bpe:retrofit` ran, as asked and as answered.
It is committed, and it is only ever appended to: no entry is edited or deleted.
A spec sentence that states a decision ends with the decision's id in square brackets, so `check-artifacts.py` can fail a spec that drops one.

**The pending file.**
`.ai-sessions/decisions-pending.md` is the working file.
The skill appends each answer to it as the answer arrives, before the next question.
It is gitignored; the skill adds the line to `.gitignore` when it is missing and says so.
Its entries move into `decisions.md` in the same step that writes the confirmed spec, and the pending file is then removed.
A declined diff leaves the pending file where it is, so the next run can resume from it.
The checker never reads the pending file.
A pending entry carries the id it will keep.

**The entry format.**
The line `- D-NNNN (YYYY-MM-DD): <question>` starts the entry, an indented `Answer:` line gives the answer, and at most one indented `Supersedes:` or `Withdraws:` line follows.
Further indented lines continue the answer.
Lines before the first entry are free prose.

```markdown
# Decisions

- D-0001 (2026-12-13): What does the tool store, and where?
  Answer: Each record as one JSON line in a file under the user's data directory.
  The file is never rewritten, only appended to.
- D-0002 (2026-12-14): Should the tool also keep an index?
  Answer: Yes, rebuilt on start.
  Supersedes: D-0001
```

**Ids.**
An id is `D-` and four digits.
Ids count up by one from D-0001 and are never reused.
Every new entry, a withdrawing one included, takes the next id after the highest in `decisions.md` and the pending file, and entries are appended to `decisions.md` in id order, so the committed file always counts up by one.
A skill that appends to `decisions.md` outside a brainstorm or retrofit run (the plan fold-in) does so only when no pending file exists.

**Superseding and withdrawing.**
A later entry supersedes an earlier one with a `Supersedes:` line, or withdraws it with a `Withdraws:` line and a reason in its answer.
Either line lists one or more earlier ids, separated by commas, and an entry carries only one of the two.
A superseded or withdrawn id needs no citation in the spec.
A withdrawing entry needs no citation either.
A superseding entry is a decision of its own and needs one.

**Tags.**
A spec sentence that states a decision ends with its id in square brackets, written in the spec as `[D-0001]`, and one sentence may carry several.
A decision that leaves the spec unchanged is cited on the sentence it confirmed.
A tag inside a code fence or an inline code span does not count.
When a rewrite drops a tagged decision, the diff shown to the user names the id, and on confirmation the skill appends an entry that withdraws it.

**Checker rules.**
`check-artifacts.py` reads the file named by `--decisions`, and `.ai-sessions/decisions.md` beside the spec when the flag is absent.
With no such file all three rules are silent.
They are hard on a strict spec and warnings on a legacy one, and a pre-0.7 spec gets none.

- `decision-uncited`: an id in the file that no tag cites and no later entry supersedes or withdraws.
- `decision-unknown`: a tag whose id is not in the file.
- `decisions-format`: a file that cannot be read as UTF-8 text, reported at its line 1, or a malformed file, reported at the offending line: a line after the first entry that is neither an entry header nor indented (an entry header with no date, no colon, or a `*` bullet, or a code fence), an entry header whose date is not a calendar date, a bad or repeated id, an id that does not count up by one, an entry with no `Answer:`, both link lines or more than one, or a link to an id that is absent or not earlier.

Skills that check a scratch `spec.md` pass `--decisions` after the spec path, naming a scratch copy of the file when the run appends entries to it.

## Spec Section Order (spec.md)

`/bpe:brainstorm` and `/bpe:retrofit` both write spec.md, and `/bpe:plan` consumes either without knowing which skill wrote it, so both emit the same sections in the same order.
This list is canonical; the two skills conform to it.

1. `## Starting context`
2. `## Project overview`
3. `## Invariants`
4. `## Available tooling`
5. `## Roadmap / phase log`
6. `## Goals`
7. `## Non-goals`
8. `## Component boundaries`
9. `## Success criteria`

All nine sections are required.
The checker fails a strict spec that lacks one (`spec-section-missing`, one problem per missing section) and a spec whose sections come in another order (`spec-section-order`).
`## Project overview` carries the project's mission, what it is and where it is going; there is no separate mission section.
`## Starting context`, `## Available tooling`, `## Invariants`, `## Roadmap / phase log`, and `## Goals` are each defined in their own section below.
`## Goals` is the What: the project as it behaves today, one entry per feature, edited in place as the project evolves rather than appended to (see "Goals Section (spec.md)").
`## External tool candidates` is optional.
`/bpe:plan` writes it, directly after `## Available tooling`, to cache tool discovery results; it is not a canonical section and the checker ignores it there.
`## Non-goals` records what the project deliberately does not do, permanently.
`## Component boundaries` is a standing description of the project's independently implementable components, with their inputs, outputs, and responsibilities, edited in place.
`## Success criteria` is a standing description of how a reader tells the project works, edited in place.
Neither of those two is a per-phase list.
Work the project is not doing sorts into three places by commitment: never goes in `## Non-goals`, not now (revisit later) goes in the `**Deferred:**` list of `## Roadmap / phase log`, and now goes in `## Goals`.
Nothing phase-local lives outside the spec; a plan's scope is simply the steps it contains.

## Starting Context Section (spec.md)

The blindspot pass in `/bpe:brainstorm` (Step 0) and `/bpe:retrofit` (procedure step 3) records the user's starting-context answer in spec.md.
This section is the canonical definition of that record; both skills conform to it.

- **Format**: an H2 heading, `## Starting context`, followed by the user's context answer verbatim. Do not paraphrase, summarize, or clean up the user's words.
  When the answer is recorded after the project started (a retrofit migration), one line comes first:
  `Recorded YYYY-MM-DD, when <occasion>, in answer to "<the question>":`, then the answer verbatim.
- **Placement**: between `# <title>` and `## Project overview` in spec.md.
- **Purpose**: calibrates the plan writer and the validator. `/bpe:plan` reads it to pitch step granularity to what the user already knows; the `bpe:validator` agent reads it to weight findings against the user's stated familiarity.

## Available Tooling Section (spec.md)

The tool discovery pass in `/bpe:brainstorm` ("Tool discovery and the single confirm" section) and `/bpe:retrofit` (procedure step 4) records the user's confirmed validator tooling in spec.md.
This section is the canonical definition of that record; both skills conform to it.

- **Format**: an H2 heading, `## Available tooling`, followed by one intro sentence, then labeled fields in this order: `**MCPs:**` (bullet list), `**Skills:**` (bullet list), `**Verification command:**` (optional single line, see below), `**Notes:**` (free-form validator guidance). Empty MCP and skill lists are valid; the section still exists so plan.md has a known structure to read.
- **Placement**: after `## Invariants`, before `## Roadmap / phase log` in spec.md.
- **Purpose**: `/bpe:plan` propagates the MCP and skill lists to per-section `**Tools:**` declarations in plan.md (legacy plans: `**Validator consults:**`); `/bpe:goal` passes them to the `bpe:validator` agent when dispatching it.
- **Verification command field**: a single line, `**Verification command:** <command>`, e.g. `**Verification command:** vale docs/`.
  `/bpe:brainstorm` and `/bpe:retrofit` write it when the project's tech stack matches none of the test-runner manifests `/bpe:goal` autodetects (pyproject.toml, package.json, Cargo.toml, go.mod).
  `/bpe:init` offers to record any resolved command when the line is absent and never changes an existing line.
  `/bpe:goal`'s pre-flight resolves its verification command through a cascade: manifest autodetect, then this field, then asking the user, so the field decides the command only when no manifest matches.
  Exit 0 of the resolved command is the goal condition's success signal, so the command must succeed only when the work is verifiably done.

## Invariants Section (spec.md)

`/bpe:brainstorm` and `/bpe:retrofit` write this section at spec creation.
It is the project's rulebook: the constraints that hold across every phase, as opposed to the requirements of any one phase.

- **Format**: an H2 heading, `## Invariants`, followed by one bullet list, one rule per bullet, in two forms. Checkable rules carry a fixed key prefix so a validator can find them mechanically: `- deps: frozen` (no dependency changes without a spec change) and `- paths: <glob>[, <glob>]` (all changes stay inside these paths); that is the whole vocabulary for now. Every other bullet is prose a reader judges: the tech stack (language, runtime, primary frameworks, package manager), dependencies that must not be added, patterns that must be followed, things the project must never do. Rulebooks vendored into the repo get one pointer bullet each, `- Python: per .claude/rules/vendored/python.md`; when nothing is vendored, name the governing skill instead, `- Python: per the python:python skill`.
- **Placement**: after `## Project overview`, before `## Available tooling`.
- **Purpose**: project-level law. The plan writer and the executor honor these rules in every phase. They live in the repo rather than in any one person's private config, so a collaborator's agent works from the same rules.

## Roadmap / Phase Log Section (spec.md)

`/bpe:brainstorm` and `/bpe:retrofit` write this section at spec creation; merge-mode brainstorm and the plan route of `/bpe:gh-issue` add `**Upcoming:**` items later; the Archive routine in `/bpe:plan --archive` appends a `**Shipped:**` line when a converged plan is retired and, in its fold-in, removes the converged `**Upcoming:**` item.
spec.md is permanent and edited in place, so its body always describes current intent and never accumulates history.
This section is the one place the spec points at that history.

- **Format**: an H2 heading, `## Roadmap / phase log`, followed by three labeled lists. `**Shipped:**` holds one line per archived plan that converged, `- <slug>: <one-line summary> (.ai-sessions/<slug>/)`, oldest first. `**Upcoming:**` holds only specified items: each is a named work item with at least one `Planned (ITEM):` sentence in `## Goals`, and an item with none fails the checker (`upcoming-unplanned`).
An item name holds no backticks, parentheses, or commas (the checker fails it as `upcoming-item-name`), because `Planned (ITEM):` and the Open Work list could not name it.
The label is spelled `**Upcoming:**` exactly; a Roadmap with no such line fails as `roadmap-upcoming-missing`, because a list under any other label is never read.
An item is a top-level bullet under that label, written with `- `, `* `, or `+ `.
Work that is named but not yet specified goes in `**Deferred:**` instead, and moves to `**Upcoming:**` together with its Planned sentences.
An empty list is one bullet, `- none`.
The user can edit it by hand, and `/bpe:brainstorm` (new-spec mode for the first build's item, merge mode for later changes) and the plan route of `/bpe:gh-issue` add items to it.
The Archive routine's fold-in removes an item when its plan converged. `**Deferred:**` holds work the project is deliberately not doing now but may do later, one line each as `- <item>: <one-line reason or trigger>`; it is populated by the out-of-scope pass in `/bpe:brainstorm` and `/bpe:retrofit` (user-confirmed) and may read `- none`. At creation, `**Shipped:**` reads `- none yet` unless the repo already has archives.
- **Placement**: after `## Available tooling`, before `## Goals`.
- **Purpose**: an index into the plan archives, so a reader finds what each phase built without git archaeology, plus the forward roadmap when the user keeps one. `**Deferred:**` doubles as the backlog of likely future expansions and, together with `## Non-goals`, as the scope fence for every phase: work listed in either is out of scope until the user promotes it into `## Goals`. The Archive routine appends each shipped line; nothing else edits the shipped list.
When the Archive routine's fold-in runs, it also edits `**Upcoming:**` and `## Goals` (see "Goals Section (spec.md)").
The executor and the validator stay fenced out of `spec.md`, so the fold-in is the one post-run reconciliation, and it waits for the user's confirmation.

## Goals Section (spec.md)

`/bpe:brainstorm` and `/bpe:retrofit` write this section; merge-mode brainstorm, the plan route of `/bpe:gh-issue`, and the Archive routine's fold-in in `/bpe:plan --archive` edit it afterward.
It is the first place a fresh agent looks for what the project does, what is planned, and where it falls short.
This section is the canonical definition; the skills conform to it.

- **Format**: an H2 heading, `## Goals`, then a short lead paragraph, then `### Feature Status`, then `### Rules Every Feature Follows`, then one `### <Feature>` entry per feature or component.
  The lead paragraph says Goals describes the project as it behaves today, explains the two markers below, and points at any archives that hold decision records.
- **Placement**: after `## Roadmap / phase log`, before `## Non-goals`.
- **Index**: by feature or component, never by phase, release, or issue.
  A phase edits the entry of the feature it changes.
  It never adds a section named for a release or an issue.
- **Depth**: one entry per feature, holding what a planner needs to change the feature without reading the code.
  That is the user-visible surface (syntax, commands, endpoints), the output or contract others depend on, the options and their defaults, and the rules that were decisions, including what stays literal or is rejected.
  An entry holds no examples, no rationale, and no history; those live in the docs the Feature Status table links.
  For an application or a plugin the surface is whatever a user or a caller touches: screens, slash commands, files written.
- **`Planned (ITEM):` marker**: a sentence that starts `Planned (ITEM):` is behavior the named `**Upcoming:**` item will build.
  It is not built yet, and it loses the prefix when the item ships.
  `ITEM` is the item's name exactly as `**Upcoming:**` spells it.
  The marker sits inline on the sentence, because planned behavior written in the present tense reads as built.
  The `Planned` sentences of one item are that item's scope, which is the handle `/bpe:plan` plans from.
- **`Known gap:` marker**: a sentence that starts `Known gap:` is a place where the code or the docs fall short of the entry.
  It names the `**Upcoming:**` item or the issue that covers it.
- **`### Feature Status` table**: opens Goals, with exactly the columns Feature, State, Open Work, Docs, and Code.
  `State` carries release state (for example Unreleased or Released), `Open Work` names the Upcoming item or issue still touching the feature, and `Docs` and `Code` point at the files.
  `**Shipped:**` stays the archive index of converged plans; "shipped" there means the plan converged, not that the work was released.
  When the table and `**Shipped:**` disagree about release state, a reader trusts the table.
  No bpe skill runs at release time, so the project's own release checklist updates the `State` column.
- **`### Rules Every Feature Follows`**: cross-cutting behavior, stated once, as a bullet list.
  An entry does not repeat a rule from here.
- **Banned forms**: a heading named for a phase, release, or issue (`### 0.4.0 ...`, `### Active phase: ...`, `### Containers (Issue #30)`), and phase notes such as "renamed everywhere".
  A fix that changed a feature rewrites that feature's entry as current behavior.
- **Goals against CLAUDE.md**: Goals holds behavior and contract; CLAUDE.md holds how the code is built.
  Neither repeats the other.
- **Size**: there is no hard cap.
  `/bpe:retrofit --resync` reports when `spec.md` passes 128 KB and offers to move the longest entries' detail into linked files.
- **Legacy spec**: a 0.7-layout spec is held to every rule below unless it carries the legacy line, `<!-- bpe-spec: legacy -->`.
  The line sits alone on a line before the first `## ` heading (directly under the `# ` title is the usual place) and outside a code fence.
  It turns every hard spec rule into a warning except `spec-section-order`, and the checker adds one warning, `spec-legacy`.
  Only `/bpe:retrofit --resync` adds the line, and only when the user chooses it over rebuilding Goals.
  The repair also restores the canonical section order when the checker's failure lines include `spec-section-order`, which stays hard under the line, so the scratch check can reach exit 0.
  A rebuild of Goals into entries removes the legacy line in the same diff.
  Neither `/bpe:brainstorm` nor `/bpe:retrofit` writes it into a spec it creates.
- **Spec routes**: the skills that read a spec route on its state, and this bullet is the one place that states the routes.
  A spec with a Feature Status table is planned by `**Upcoming:**` item and folded in by the Archive routine, whether or not it carries the legacy line: the table decides, and the line only softens the checker.
  A spec with no table, either a legacy spec or a pre-0.7 spec (neither `## Invariants` nor `## Roadmap / phase log`, which the checker passes with `spec-pre-0.7`), is handled as it was before the spec checks existed.
  `/bpe:plan` plans the section or package the user names and suggests `/bpe:retrofit --resync`, and the Archive routine skips the fold-in.
  Merge-mode `/bpe:brainstorm` edits `## Goals` in place with no markers and suggests resync, and the plan route of `/bpe:gh-issue` skips the spec edit and plans from the issue.
  On a pre-0.7 spec the legacy line means nothing: the checker prints only `spec-pre-0.7`.
  A 0.7-layout spec with no table and no legacy line fails the checker, so every skill that reads it stops with the checker's lines and names `/bpe:retrofit --resync`.
  For a spec that already fails the checker before its own write, `/bpe:init` stops with the checker's lines, names resync, and does not repair a failure that was there before it ran.
- **Checker**: `scripts/check-artifacts.py` fails on these rules, which are hard: `spec-section-order`, `spec-section-missing`, `goals-status-table`, `goals-status-columns`, `goals-marker`, `status-row-no-entry`, `entry-no-status-row`, `status-open-work`, `planned-unknown-item`, `upcoming-unplanned`, `upcoming-item-name`, and `roadmap-upcoming-missing`.
  One rule is a warning, `goals-phase-heading`, because a heading rule has false positives ("OAuth 2.0") and false negatives ("### Active phase").
  A `Planned (ITEM):` inside an inline code span is text about markers, not a marker; a span opens on a run of backticks and closes on the next run of the same length, so a double-backtick span counts.
  An entry is any `###` heading under Goals other than the two exact headings `### Feature Status` and `### Rules Every Feature Follows`, so `### Feature Status Page` is an entry.
  Entries that share one heading share one status row, and the row's Open Work names the markers of all of them.
  An `Open Work` cell is `none` or a comma-separated list whose parts are each an `**Upcoming:**` item name or an issue number like `#65`, and it names every item that the entry marks `Planned (ITEM):`.
  `--hard-only` prints only the hard failures; the exit code does not change.
  A spec in the pre-0.7 layout gets one warning, `spec-pre-0.7`, and no other check.
- **Hook**: the artifact-check hook is a caller of the checker.
  It reports hard failures on a spec, plan, or todo at the repo root after a write and at the end of a turn; see `hooks/artifact-check.md`.
- **Reference shape**:

```markdown
## Goals

Goals describes <project> as it behaves today, one entry per feature, and is the first place to look for what exists.
A sentence that starts `Planned (ITEM):` is behavior the named Roadmap Upcoming item will build; it is not built yet, and it loses the prefix when the item ships.
A sentence that starts `Known gap:` is a place where the code or the docs fall short of the entry, with the Upcoming item or issue that covers it.
A phase edits the entry of the feature it changes; it never adds a section named for a release or an issue.
<pointers to the archives that hold decision records>

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---------|-------|-----------|------|------|
| tabs | Unreleased | containers fixes, #30 | `extensions/tabs.md` | `tabs.py` |

### Rules Every Feature Follows

- <cross-cutting behavior, stated once>

### <Feature>

- <the user-visible surface: syntax, commands, endpoints>
- <the output or contract others depend on>
- <options and defaults>
- <rules that were decisions, including what stays literal or is rejected>
  Planned (containers fixes): <behavior not built yet>.
  Today <what happens instead>.
```

## Vendored Rules (.claude/rules/vendored/)

`/bpe:brainstorm` writes this directory when the user confirms vendoring; `/bpe:retrofit` refreshes it on resync.
Vendoring copies the hard rules from the author's own sources (session skills, user-level rules in `~/.claude/rules/`, and files `~/.claude/CLAUDE.md` imports with `@path`) into the repo so that a collaborator's agent follows them without having those sources.
A source whose description or first line says `never vendored` is never proposed.
It is purely a sharing mechanism: it runs only for a shared repo (public remote, or a LICENSE plus a public-host remote), and on a solo or private repo nothing is written.

- **Layout**: one file per rulebook at `.claude/rules/vendored/<domain>.md` (`python.md`, `writing.md`, `tutorials.md`), with `paths:` frontmatter matching the artifact class the rules govern. Claude Code discovers `.claude/rules/` recursively, so these load for anyone working in the repo like any other rule.
- **Content**: a verbatim copy of the source's "Hard Rules" block, matched case-insensitively (or, when the source has none, a user-confirmed extract of its must/never rules). Never paraphrased, so the vendored file and the author's live copy are byte-identical and cannot disagree; staleness is corrected by resync, not by editing the vendored file.
- **Pointer**: each vendored file gets one bullet in `## Invariants`, `- Python: per .claude/rules/vendored/python.md`, so the spec names the rulebooks it depends on.
- **Author exclusion**: the author's live skills are the source, so loading the vendored copy too would duplicate them. Brainstorm merges `"claudeMdExcludes": ["**/.claude/rules/vendored/**"]` into the repo's gitignored `.claude/settings.local.json`; that setting matches globs against absolute paths and applies to rules files, so the author's sessions skip the directory while a collaborator's load it. The exclusion is per machine.
- **Buckets**: craft rules for an artifact class the project produces are always vendored; doc-hygiene rules only when prose docs are a primary artifact; personal-identity rules (the author's own voice) never.
