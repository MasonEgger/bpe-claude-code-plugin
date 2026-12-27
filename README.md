# BPE for Claude Code

A [Claude Code](https://docs.anthropic.com/en/docs/claude-code) plugin that packages the Brainstorm-Plan-Execute loop.
Build a spec through dialogue, break it into right-sized TDD steps, then execute them one at a time with continuity across context windows.

This repository is a single-plugin marketplace: the plugin is `bpe` and the marketplace is also `bpe`, so the install target reads `bpe@bpe`.

The `python` plugin formerly hosted here moved to a private marketplace in July 2026 (v2.0.0); the last public version was 0.1.0.

## Commands

| Command | Purpose |
|---|---|
| `/bpe:brainstorm` | Iterative Q&A to develop a project specification (`spec.md`), or to merge a change into an existing one as feature entries and Planned sentences |
| `/bpe:retrofit` | Retrofit a BPE-compatible `spec.md` onto an existing project that lacks one, via a shortened Q&A focused on the gaps; `--resync` reconciles an existing spec to the code and, on one yes, removes the old session summaries, archived plan and todo copies, and tracked lesson files |
| `/bpe:plan` | Transform spec into an implementation roadmap (`plan.md` + `todo.md`) of TDD Feature steps and checklist Task steps; dispatches `bpe:code-reader` per section before drafting |
| `/bpe:execute-plan` | Implement the next unchecked step as written: RED-GREEN-REFACTOR for Feature steps, Scope/Tooling/Do/Verify/Document for Task steps; checks the diff against the spec's fences before marking it done |
| `/bpe:goal` | Wrap the loop in an autonomous `/goal` run: dispatches a fresh subagent per batch (a batch of one is a step), gates each one behind a validator that reviews the diff and may run the code but never edits the repo, commits per batch |
| `/bpe:gh-issue` | Fetch a GitHub issue and route to brainstorm or plan based on whether it follows the issue format |
| `/bpe:new-issue` | Draft a GitHub issue in the agent-ready format and post it only after confirmation |
| `/bpe:init` | Fix what `/bpe:goal` pre-flight refuses on, each write behind consent |
| `/bpe:commit-message` | Generate a commit message explaining what was changed |
| `/bpe:review` | Generate an HTML view of `spec.md` / `plan.md` / `todo.md` and serve it locally for visual review with annotations; for `spec.md` it shows only the units the diff touches (against HEAD when the spec has uncommitted changes, else the merge base) and `--all` shows every unit |
| `/bpe:apply-review` | Load saved review feedback and apply changes to the reviewed artifact |
| `/bpe:handoff` | `create` writes an ephemeral handoff for a fresh agent; `continue` reads an existing one to prime a new session; `close` deletes a consumed handoff |
| `/bpe:session-summary` | Write a retro of the session to the gitignored `.ai-sessions/retro/`, only when you ask for one |
| `/bpe:wtf-wid` | "WTF was I doing?" A fits-on-screen recap of the current session for fast re-entry |

The loop: Brainstorm a spec through dialogue, Plan it into right-sized steps, Execute one step at a time, then Review the work and record its deviations and owner items in the notes file.
Everything else in the table serves that spine.
The spec is permanent and edited in place; it carries the project's invariants, its non-goals, and the work deferred for later, which together fence every phase.
On shared repos brainstorm can vendor your own rules into the repo so contributors' agents follow them; the plugin README's "The Spec" and "Vendored Rules" sections have the details.
A hook checks `spec.md`, `plan.md`, and `todo.md` against the same rules the skills write by, after each write and at the end of a turn, in repos that have a 0.7-layout spec; the plugin README's "Artifact Gate" section has the details.
A third hook warns at session start when the marketplace checkout holds a newer plugin version than the installed copy; it warns only in a BPE repo and only once the installed copy is 0.7.10 or later.
`/bpe:review` and `/bpe:apply-review` give you an interactive HTML pass over the BPE artifacts themselves.
`/bpe:handoff` and `/bpe:wtf-wid` exist because a run outlives any single context window.
Format specs and workflow rules for `.ai-sessions/` live in `bpe/references/session-management.md`, read directly by the relevant skills.

## Autonomous Mode

`/bpe:goal` runs the Execute phase unattended on top of Claude Code's `/goal` primitive (requires v2.1.139+).
The parent session orchestrates and dispatches one subagent per batch (a batch of one is a step), so the parent transcript stays small and each batch starts from a fresh context.

| Agent | Model | Role |
|---|---|---|
| `bpe:step-executor` | sonnet | Executes one batch of plan steps per dispatch (a batch of one is a step) in `implement`, `fix`, or `finalize` mode |
| `bpe:validator` | opus | QA gate between implement and finalize; checks the uncommitted diff against declared tools and the spec's fences, may run the code in a scratch copy, returns structured findings. Never edits the repo |
| `bpe:final-validator` | the goal session's model | The same review over the whole branch diff, once, at the end of a full or section run, as an attack pass that also checks CLAUDE.md |
| `bpe:claim-checker` | opus | Read-only check of a draft plan's claims and of the spec entries a change touches (the archive check also compares CLAUDE.md), for `/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:plan --archive` |
| `bpe:code-reader` | opus | Quotes the existing code each plan section touches into an evidence file for `/bpe:plan` |
| `bpe:cheap-research` | sonnet | External lookups for `/bpe:plan`, `/bpe:brainstorm`, and `/bpe:retrofit` |

The validator is dispatched by the orchestrator, not invoked directly.
It never edits, never commits, and its findings route back to a `fix` dispatch before the step is allowed to commit.
The loop is one review, up to two confirms, and a fourth pass only after a simplify round at pass 3.
Only a `block` at the fourth pass stops the review loop; the other ways a run stops are in the playbook's `## Stops` table.
The final sweep lands its fixes in one extra commit, or, when it ends clean with new owner items (`info` findings), records them in the notes file in a follow-ups commit.
The goal condition names the project's full test command.
A spec can add a quick command and the paths that need the full one.
In a full or section run, a batch that touches none of those paths runs the quick command.
The final sweep opens with the full command.
The orchestrator accepts an executor report only when `validate-report.py` passes it, and a validator's findings block only when it carries a `tree` and the dispatch's `batch`.
A finished run ends with a `Needs you` list, and nothing is filed as an issue: in full and section runs it holds every owner item the final sweep reported (ones already recorded in the notes file included), and in step mode the owner items the step's finalize added to the notes file.
A stop is ended by the user.
`/bpe:goal` refuses to run on `main`, requires a clean tree, and enforces exactly one commit per batch (a batch of one is a step).
Full contracts and the loop diagram are in the [plugin README](bpe/README.md#autonomous-mode).

## Installation

### Add the Marketplace

Register this repository as a Claude Code marketplace:

```
/plugin marketplace add MasonEgger/bpe-claude-code-plugin
```

### Install the Plugin

```
/plugin install bpe@bpe
```

### Browse Available Plugins

You can also use the interactive plugin manager to discover and install:

```
/plugin
```

Navigate to the **Discover** tab to see all available plugins from registered marketplaces.

### Update Plugins

To pull the latest changes from this repository:

```
/plugin marketplace update bpe
```

### Upgrading From `mmegger-plugins`

The marketplace was renamed from `mmegger-plugins` to `bpe` before 1.0, when this repo dropped to a single plugin.
Claude Code keys marketplaces by name, so an existing registration does not follow the rename.
Remove the old one and re-add:

```
/plugin marketplace remove mmegger-plugins
/plugin marketplace add MasonEgger/bpe-claude-code-plugin
/plugin install bpe@bpe
```

## Repository Structure

- `.claude-plugin/marketplace.json`: plugin registry for Claude Code
- `bpe/.claude-plugin/plugin.json`: BPE plugin manifest
- `bpe/skills/<name>/SKILL.md`: BPE skills (invoked as `/bpe:<name>`)
- `bpe/agents/`: subagents (`step-executor`, `validator`, and `final-validator` for `/bpe:goal`; `claim-checker` for the plan, brainstorm, and archive checks; `code-reader` for the plan's evidence; `cheap-research` for the spec and plan skills)
- `bpe/scripts/`: bundled helper scripts (`review-server.py` for `/bpe:review`, `validate-findings.py` for the validator schema, `goal-state.py` for the loop's tree check and state file, `validate-report.py` for executor reports (checked against the test run `goal-state.py run-tests` recorded), `goal-run-report.py` for run accounting, `check-artifacts.py` and `render-artifact.py` for the spec, plan, todo, and issue formats)
- `bpe/hooks/`: the `context-check`, `artifact-check`, and `install-check` hooks, each with a sibling `.md`
- `bpe/references/`: plugin-bundled reference docs that skills read directly (e.g. `session-management.md`)

## Prerequisites

- **`/bpe:gh-issue`**: `gh` CLI installed and authenticated
- **`/bpe:review`**: Python 3 (uses stdlib only; no extra packages). If `tailscale` is installed and the daemon is up, the review server binds to the local tailnet IP so the page is reachable from other tailnet devices (phone, second laptop).
  When the tailnet address cannot be resolved it exits with the reason and does not fall back; pass `--bind 127.0.0.1` to serve on loopback.

## License

MIT
