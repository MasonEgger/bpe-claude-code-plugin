# Session Management

This file is the single source of truth for the format and workflow of the records in `.ai-sessions/`. The `/bpe:session-summary`, `/bpe:execute-plan`, and `/bpe:handoff` commands, the step-executor, and the validators read it directly via `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`. It also canonically documents spec.md: the full section order (see "Spec Section Order (spec.md)" below) and the `## Starting context`, `## Available tooling`, `## Invariants`, `## Roadmap / phase log`, and `## Goals` sections (each defined in its own section below), which `/bpe:brainstorm` and `/bpe:retrofit` write, and the plan-archive routine that `/bpe:plan --archive` runs (see "Plan Archives" below).

## Purpose

Keep the few records a repo needs in its `.ai-sessions/` directory: the notes file for a plan's deviations and owner items, the decisions file, research, and short-lived handoffs.
A retro is written only when the user asks for one.

## Directory Structure

All of these live in `.ai-sessions/` at the project root:

- `.ai-sessions/notes.md`: the committed notes file for the plan in flight (see "Notes File (notes.md)" below)
- `.ai-sessions/retro/session-{YYYYMMDD}-{HHMM}-{slug}.md`: gitignored retros, written only on request (see "Retro Files" below)
- `.ai-sessions/decisions.md`: the committed, append-only record of every answer the owner gave in a brainstorm or retrofit (see "Decisions File (decisions.md)" below)
- `.ai-sessions/decisions-pending.md`: gitignored working file that holds a session's answers until the spec is confirmed (see "Decisions File (decisions.md)" below)
- `.ai-sessions/research/`: research notes
- `.ai-sessions/goal/`: the goal loop's state file and saved findings blocks; `goal-state.py` creates it with its own `.gitignore`, so it is never committed and needs no line in the repo's `.gitignore`
- `.ai-sessions/handoffs/handoff-{YYYYMMDD}-{HHMM}-{slug}.md`: short-lived forward-looking documents written by `/bpe:handoff` (see "Handoff files" below)

Create the directory with `mkdir -p .ai-sessions` (or `mkdir -p .ai-sessions/retro`) if it does not exist.

## Retro Files

A retro is a look back at one working session.
`/bpe:session-summary` writes one when the user asks for it.
No skill, agent, or commit step writes a retro as part of a commit.
Retros live in `.ai-sessions/retro/`, and that directory is gitignored: the skill adds the line `.ai-sessions/retro/` to `.gitignore` when it is missing and says so.

### Naming Convention

Files follow the pattern: `.ai-sessions/retro/session-{timestamp}-{slug}.md`

- **Timestamp**: Generate via `date +%Y%m%d-%H%M`. Do not substitute `date` invocations or shell time variables.
- **Slug**: 2-3 word kebab-case description of the session's primary focus. When a session has no clear single focus, use `mixed-work`.

### Retro Template

```markdown
# Retro: {Descriptive Title}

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
```

### Goal Context Populating Rule

Include the **Goal Context** section only when the session was driven by `/goal` (typically set up via `/bpe:goal`). Detect this by checking whether a `/goal …` invocation appears in the conversation, or whether the orchestrator-loop pattern from `/bpe:goal` was used. Populate from what's visible in the parent transcript:

- **Condition**: copy the exact condition string from the `/goal` invocation. If multiple goals ran in one session, list each.
- **Mode**: read from the orchestrator block's "Mode:" line, or infer (`step` if one item, `section` if one labeled group, `full` if the whole plan).
- **Outcome**: `converged` if the evaluator declared success; `cleared by user` if `/goal clear` was run; `failed` (with reason) if the loop stopped on a subagent `Failure:` report; `spun` if it kept going without making progress.
- **Turn count / dispatches / steps**: count from the transcript. Approximate is fine.

Omit any individual field that's genuinely unknowable. Omit the whole section if no goal ran.

## Integration with BPE Workflow

### `/bpe:execute-plan` Startup

At startup `/bpe:execute-plan` reads plan.md, todo.md, and the notes file when it exists.
It reads the last five commit subjects (`git log -5 --format='%h %s'`) for orientation only, and it reads no session summary or retro.
It takes its skills from the project's stack and the `Skills` of the step's `**Tools:**` block.

### Relationship to `/bpe:handoff`

For mid-session, forward-looking baton passes (handing the conversation to a fresh agent without finishing the current work), use `/bpe:handoff` instead of writing a retro. Handoffs live in `.ai-sessions/handoffs/` so the next agent can find them without being told a path, but they are **not** durable artifacts. They are intended to be deleted once consumed.

### Keeping a Lesson

BPE keeps no lesson file.
A lesson is kept by proposing an edit to the file that acts on it: the project CLAUDE.md, a rules file, or a skill or reference of the project.
The edit is made only on a yes.
A goal run has no user to ask, so it records the lesson as an owner item with `owner_reason: decision` whose message names the file and the edit (see "Notes File (notes.md)").

## Handoff files

### Naming and location

Handoff files follow the pattern: `.ai-sessions/handoffs/handoff-{timestamp}-{slug}.md`

- **Timestamp**: same `date +%Y%m%d-%H%M` rule as retros.
- **Slug**: 2-3 word kebab-case description of the focus the next session will pick up. Use `general` if there is no clear single focus.

### Lifecycle

Handoffs follow a three-step lifecycle, each step driven by an explicit subcommand:

1. `/bpe:handoff create [focus]`: write the document at the end of a session.
2. `/bpe:handoff continue`: at the start of the next session, read the document and prime the conversation. This is pure-read; it does not delete the file.
3. `/bpe:handoff close`: delete the document once the handoff has been picked up and is no longer useful. This is the primary cleanup path.

### Cleanup paths

- `/bpe:handoff close`: explicit deletion after the handoff has been consumed.

Default to keep on uncertainty; delete only on explicit confirmation.

### Gitignore guidance

`.ai-sessions/handoffs/` may or may not be tracked depending on project preference. If handoffs should never be committed, add `.ai-sessions/handoffs/` to `.gitignore`. Otherwise, lean on the cleanup prompts to remove individual handoffs once consumed.

### Not auto-read

Handoffs are **not** auto-read by `/bpe:execute-plan` at startup. The next agent should run `/bpe:handoff continue` to read an existing handoff, then `/bpe:handoff close` once the work has been picked up. If `/bpe:execute-plan` notices a leftover handoff file, it points the user at `/bpe:handoff continue` rather than consuming the file itself.

## Notes File (notes.md)

`.ai-sessions/notes.md` is the committed record of what a plan's run learned that the plan did not say.
It has two sections, `## Deviations` and `## Owner Items`, and each section is present only when it has an entry.
A batch with no entry does not touch the file, and the file does not exist until the first entry.
The file has no title line: it starts with its first section heading.
`plan.md` and `todo.md` never carry a deviation or an owner item.

**Deviations.**
An entry is a `### <plan section>, Step N` heading followed by three bullets, written when a step departs from plan.md (an edge case, a blocked path, a better approach found mid-work):

```markdown
## Deviations

### Section 2, Step 1

- Plan said: <what>
- Deviated: <what actually happened>
- Impact: <consequence>
```

**Owner items.**
An owner item is an `info` finding that needs the owner, one bullet each:

```markdown
## Owner Items

- <file>[:<line>] (<rule>, <owner_reason>): <message>
```

The section never holds something the run could have fixed.
A `<base>..<head>` pair line (an unconfirmed delta) is not an owner item and gets no bullet; it goes in the commit body only.
A lesson is an owner item with `owner_reason: decision` whose message names the file to edit and the edit (see "Keeping a Lesson").
The final sweep matches a finding to a bullet by the key in `validator-protocol.md` "## Final Sweep", and the closing `Needs you` list is built per `validator-protocol.md` "### The Needs-You List".

**Who writes it.**
The executor in `implement` and `fix` modes appends the deviations.
The executor in `finalize` mode appends the owner items.
`/bpe:execute-plan` appends a deviation for an interactive step.

**Who reads it.**
Every executor mode reads it at its opening reads, `bpe:validator` reads it as accepted context, the final sweep checks its owner items, and the Archive routine's fold-in reads both sections.

**Lifecycle.**
The file is committed with the work that adds to it.
The Archive routine deletes it after the fold-in (see "Plan Archives").
`/bpe:plan --regen` deletes it with the plan it belonged to, after listing its entries and one yes, so a discarded plan's entries are never read as the next plan's.

## Plan Archives

`/bpe:plan --archive` retires a finished or superseded plan.
`--archive` alone archives and then stops: it retires the plan without generating a fresh one, and `/bpe:plan` writes a new plan on a later run when you are ready.
`--archive --regen` archives first and then regenerates in the same run.
This section is the canonical definition of the Archive routine; the plan skill conforms to it.
An archive is no directory and no `accomplishment.md`: the routine moves nothing into `.ai-sessions/`.
Archive directories that earlier releases wrote keep their `accomplishment.md` and `spec-package.md`.

**The routine.**

1. Ask for a slug (2-3 word kebab-case, proposed from plan.md's stated goals and the checked todo items), and let the user confirm or edit it.
2. For a converged plan, append `- <slug>: <one-line summary>` to `**Shipped:**` in the spec's Roadmap.
3. Run the fold-in, which edits `## Goals` and `**Upcoming:**` (see "Goals Section (spec.md)") and reads the notes file.
   Each sentence the item's behavior replaces is rewritten, and never left beside the new one.
4. Run the archive check: dispatch `bpe:claim-checker` over the entries the fold-in touched, and put each mismatch to the user (see "The Archive Check" in `claim-check-protocol.md`).
   It also covers CLAUDE.md, and each rewrite follows "## Writing CLAUDE.md".
   It runs for a plan that did not converge too, and has no flag.
5. Write the spec as "## Writing spec.md" says, then delete plan.md, todo.md, and `.ai-sessions/notes.md`.
   Before any question, the routine refuses when one of those three has uncommitted changes, which `git status --porcelain -- plan.md todo.md .ai-sessions/notes.md` shows, because a deletion would then lose work git does not hold.
   When the spec write asked and got a no, all three stay.

**The fold-in's read of the notes file.**
Each deviation corrects its Goals entry.
Each owner item becomes a `Known gap:` sentence or a `**Deferred:**` line, or is dropped by the user's call.
The skill proposes one of the three for each owner item.
It lists every notes entry with where it went beside the change summary.
A plan that did not converge gets no `**Shipped:**` line and keeps its `Planned (ITEM):` prefixes, and its notes entries still go through the same spec write.

**A spec with no Feature Status table.**
The routine skips the fold-in there (see "Spec routes" under "Goals Section (spec.md)"), so nothing places the notes entries.
The skill lists every notes entry for the user instead, and deletes `.ai-sessions/notes.md` only on an explicit yes after that list.
Without a yes the file stays, so no entry is lost.

## Writing spec.md

The one statement of how a skill writes an existing spec.md.
A skill that edits an existing spec.md writes the new version as `spec.md` in a scratch directory (a `mktemp -d` directory outside the repo) and runs `check-artifacts.py` on it with `--decisions`.
Any hard failure is fixed first.
On exit 0 it runs `git status --porcelain --ignored -- spec.md`:

- When that command exits 0 and prints nothing, git holds the version being replaced, so the skill moves the scratch spec into place with no question.
- When it prints anything (uncommitted changes, an untracked spec, or an ignored one) or fails (outside a repo, for example), git does not hold the old spec, so the skill shows `diff -u spec.md <scratch>/spec.md`, says why it asks, and asks one yes/no.
  A no leaves everything as it was.

In the same step as the move, the skill appends the pending decisions and any entry with a `Withdraws:` line to `.ai-sessions/decisions.md` and removes the pending file.
It then prints what changed (the entries touched and the counts of added and changed lines) and recommends `/bpe:review spec`, and it never starts that command.

Still waiting for a yes: resync's removal of old records, resync moving an addendum section, each vendored-file refresh, and adding the legacy line.
`/bpe:apply-review` is unchanged: it keeps its one yes and edits the artifact in place.
A new spec with no spec.md shows no diff and runs the step as soon as the scratch check passes.

## Writing CLAUDE.md

The one statement of how a skill corrects a CLAUDE.md sentence that the code contradicts.
It covers every CLAUDE.md in the repo, the root file and one in any subdirectory (`git ls-files | grep -E '(^|/)CLAUDE\.md$'`), and no file under `.claude/rules/`.
CLAUDE.md describes the code, so the code is taken as the right side: the skill rewrites the sentence to what the quoted code shows, and changes nothing else in the file.
It runs `git status --porcelain --ignored -- <path>` first.
When that exits 0 and prints nothing, git holds the file, and the skill edits it with no question; otherwise it shows the change and asks one yes/no.
It names each rewritten sentence, with the `path:line` that contradicted it, in its closing message.
It makes the edit after its last agent dispatch, so the tree check around a dispatch never sees it.

## Decisions File (decisions.md)

`.ai-sessions/decisions.md` records each answer the owner gave while `/bpe:brainstorm` or `/bpe:retrofit` ran, as asked and as answered.
It is committed, and it is only ever appended to: no entry is edited or deleted.
A spec sentence that states a decision ends with the decision's id in square brackets, so `check-artifacts.py` can fail a spec that drops one.

**The pending file.**
`.ai-sessions/decisions-pending.md` is the working file.
The skill appends each answer to it as the answer arrives, before the next question.
It is gitignored; the skill adds the line to `.gitignore` when it is missing and says so.
Its entries move into `decisions.md` in the same step that writes the confirmed spec, and the pending file is then removed.
A no on a spec with uncommitted changes leaves the pending file where it is, so the next run can resume from it.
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
When a rewrite drops a tagged decision, the change summary names the id (the diff, when the write asks), and the skill appends an entry that withdraws it in the same step that moves the spec.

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

- **Format**: an H2 heading, `## Available tooling`, followed by one intro sentence, then labeled fields in this order: `**MCPs:**` (bullet list), `**Skills:**` (bullet list), `**Verification command:**` (optional single line, see below), `**Quick command:**` (optional), `**Full command paths:**` (optional), `**Notes:**` (free-form validator guidance). Empty MCP and skill lists are valid; the section still exists so plan.md has a known structure to read.
- **Placement**: after `## Invariants`, before `## Roadmap / phase log` in spec.md.
- **Purpose**: `/bpe:plan` propagates the MCP and skill lists to per-section `**Tools:**` declarations in plan.md (legacy plans: `**Validator consults:**`); `/bpe:goal` passes them to the `bpe:validator` agent when dispatching it.
- **Verification command field**: a single line, `**Verification command:** <command>`, e.g. `**Verification command:** vale docs/`.
  `/bpe:brainstorm` and `/bpe:retrofit` write it when the project's tech stack matches none of the test-runner manifests `/bpe:goal` autodetects (pyproject.toml, package.json, Cargo.toml, go.mod), and when the user accepts the quick pair below and the line is absent.
  `/bpe:init` offers to record any resolved command when the line is absent and never changes an existing line.
  `/bpe:goal`'s pre-flight resolves its verification command through a cascade: this field first, then manifest autodetect, then asking the user, so a project with a manifest can name another command.
  When the two lines below are present, this field is the full command.
  Exit 0 of the resolved command is the goal condition's success signal, so the command must succeed only when the work is verifiably done.
- **Quick command and full command paths fields**: `**Quick command:** <command>` holds one command.
  `**Full command paths:** <glob>[, <glob>]` holds comma-separated globs matched against repo-relative paths, where `**` matches any number of directories and `*` and `?` do not cross a `/`.
  A spec has both lines or neither: `check-artifacts.py` fails a lone line or an empty value as `tooling-quick-pair`.
  A goal run in full or section mode uses the quick command for a batch whose changed files match none of the globs.
  The final sweep, step mode, and the goal condition always use the full command.
  The picking procedure lives in `validator-protocol.md`.
  `/bpe:brainstorm` proposes the two lines only when the user said in the Q&A that the full check is slow.
  `/bpe:retrofit` (new-spec mode and resync) proposes them when the repo shows a version matrix or browser or end-to-end tests.
  Both write them only on the user's answer, and `/bpe:init` does not offer them.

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

- **Format**: an H2 heading, `## Roadmap / phase log`, followed by three labeled lists. `**Shipped:**` holds one line per archived plan that converged, `- <slug>: <one-line summary>`, oldest first (an entry from an earlier release may end with its archive path). `**Upcoming:**` holds only specified items: each is a named work item with at least one `Planned (ITEM):` sentence in `## Goals`, and an item with none fails the checker (`upcoming-unplanned`).
An item name holds no backticks, parentheses, or commas (the checker fails it as `upcoming-item-name`), because `Planned (ITEM):` and the Open Work list could not name it.
The label is spelled `**Upcoming:**` exactly; a Roadmap with no such line fails as `roadmap-upcoming-missing`, because a list under any other label is never read.
An item is a top-level bullet under that label, written with `- `, `* `, or `+ `.
Work that is named but not yet specified goes in `**Deferred:**` instead, and moves to `**Upcoming:**` together with its Planned sentences.
An empty list is one bullet, `- none`.
The user can edit it by hand, and `/bpe:brainstorm` (new-spec mode for the first build's item, merge mode for later changes) and the plan route of `/bpe:gh-issue` add items to it.
The Archive routine's fold-in removes an item when its plan converged. `**Deferred:**` holds work the project is deliberately not doing now but may do later, one line each as `- <item>: <one-line reason or trigger>`; it is populated by the out-of-scope pass in `/bpe:brainstorm` and `/bpe:retrofit` (user-confirmed) and may read `- none`. At creation, `**Shipped:**` reads `- none yet` unless the repo already has archives.
- **Placement**: after `## Available tooling`, before `## Goals`.
- **Purpose**: an index of the plans that converged, so a reader finds what each phase built without git archaeology, plus the forward roadmap when the user keeps one. `**Deferred:**` doubles as the backlog of likely future expansions and, together with `## Non-goals`, as the scope fence for every phase: work listed in either is out of scope until the user promotes it into `## Goals`. The Archive routine appends each shipped line; nothing else edits the shipped list.
When the Archive routine's fold-in runs, it also edits `**Upcoming:**` and `## Goals` (see "Goals Section (spec.md)").
The executor and the validator stay fenced out of `spec.md`, so the fold-in is the one post-run reconciliation, and it is written under "## Writing spec.md".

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
