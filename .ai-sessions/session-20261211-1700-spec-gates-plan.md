# Session Summary: Spec and Plan for Spec Gates

**Date**: 2026-12-11
**Duration**: about 2 hours, most of it waiting on answers
**Conversation Turns**: 6 (close the issues, pick the next rock, brainstorm, plan, commit)
**Estimated Cost**: not measured
**Model**: claude-fable-5-2; `/bpe:brainstorm` and `/bpe:plan` both ran on the session's model

## Key Actions

- Closed #64 and #71 after PR #76 merged, and recorded on #74 that the owner calls it tech debt and not a high priority.
- Agreed that #65 is the next piece of work, and split it into three packages: spec gates first, then the rule inventory, then loop gates.
- Ran `/bpe:brainstorm` in merge mode for the first package.
  spec.md gains the `spec gates` Upcoming item, 21 Planned sentences across four entries (one of them new, Artifact Gate Hooks), three Invariants, one Non-goal, and eight Deferred lines that hold the rest of #65.
- Ran `/bpe:plan`: plan.md and todo.md for 0.7.8, three sections and 13 steps.

## Decisions the Owner Made

- A spec is strict by default; an older spec opts out with a visible legacy line.
- All nine canonical sections are required, and the legacy line exempts them too.
- `**Upcoming:**` holds only items with Planned sentences; work named for later goes in `**Deferred:**`.
- Every exact-match rule is a hard failure, the Open Work cell included.
- The hook reports after each write and blocks the end of a turn once; it never denies a write.
- The hooks act only when the repo root holds a 0.7-layout spec.md, and the Stop hook checks only root artifacts that differ from HEAD.
- No `bpe.toml` for now: nothing needs a setting, and an opt-in file cannot be the signal for a repo where no skill ran.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| "Close the two issues" | Closed #64 and #71, commented on #74 | Four issues open |
| "the next big rock is issue #75" | Read the open issues | #75 is the merged release PR; #65 was meant |
| `/bpe:brainstorm` | Seven questions, then a merged spec through scratch, check, diff | spec.md saved on the owner's confirm |
| `/bpe:plan` | Plan for the one Upcoming item | plan.md and todo.md pass the checker |

## Efficiency Insights

**What went well:**
- Running the proposed rules against this repo's own spec before asking about them found that the spec quotes the Planned marker in backticks, which became a rule (a marker in a code span is not a marker).

**What could improve:**
- The first draft of the merged spec put a Planned sentence under Component boundaries, outside Goals, where neither the new rules nor `/bpe:plan` would read it.

## Observations

- The skills put a confirmed spec in place with `cp` through Bash, which a Write or Edit hook never sees; that is why the Stop hook checks against git and not against a list of writes.
- `/bpe:brainstorm` today lets `**Upcoming:**` hold items with no Planned sentences, which contradicts the check #65 asks for; the plan changes the skill.
- The plan adds one thing the spec does not state, a `--hard-only` flag on the checker, because the hook has to tell hard failures from warnings.

## Follow-Ups

- After the loop: a live check of the hook on Sonnet in a scratch repo, a read-only run of the new checker over the owner's other specs, and a comment on #65.

## Suggested Skills for Next Session

- `plugin-dev:hook-development`: Section 2 builds a hook on two events.
- `python:python`: Sections 1 and 2 are Python.
