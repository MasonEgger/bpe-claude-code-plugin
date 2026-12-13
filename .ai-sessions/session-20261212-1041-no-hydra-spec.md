# Session Summary: Spec for the No-Hydra Rule

**Date**: 2026-12-12
**Duration**: about 1 hour, most of it waiting on answers
**Conversation Turns**: 2 (the owner's rule, `/bpe:brainstorm`)
**Estimated Cost**: not measured
**Model**: claude-fable-5-2, on the installed 0.7.8 plugin

## Goal Context

After three final sweeps on 0.7.8 each left a deferred finding that became an issue, the owner said: "An agent that produces a new bug should not just leave the new bug. It should fix it. No one would be allowed to submit code that submits more bugs knowingly."
He asked for the rule to be built into BPE as 0.7.9.

## Key Actions

- Ran `/bpe:brainstorm` in merge mode: spec.md gains the `no hydra` Upcoming item, 14 Planned sentences across six entries, one Invariant, one Non-goal, and three Deferred lines.
- Reworded the existing Invariant about filing follow-ups as issues, so it covers only what is recorded for the owner and then wanted as tracked work.

## Decisions the Owner Made

- `info` is redefined as owner-only, with a required reason; anything the run introduced, or whose fix is small, is at least a `warn` and takes the fix path the loop already has.
- A pre-existing defect is large only when its fix needs a design choice, crosses a fence, or reworks code the plan step never touched.
- An executor fixes a defect it knows of in its own work or fails the step; a report may not say Ready over one. The same holds for `/bpe:execute-plan`.
- Owner items surface as one `Needs you` list in the closing message, and nothing is filed.
- Three owner reasons (`pre-existing-large`, `decision`, `environment`); a preference is not a finding, and an unproven suspicion is probed or goes in `notes`.
- One new validator-eval fixture (`fix-now`) and one new loop-eval scenario (`owner-item`), with both evals live on opus after the loop.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| `/bpe:brainstorm` | Four questions, one combined confirm, a merged spec | spec.md saved on the owner's confirm; checker exit 0 |

## Efficiency Insights

**What went well:**
- Redefining `info` instead of adding a flag keeps every route the loop evals already cover; the change is in grading, not in routing.

**What could improve:**
- The Planned sentences are appended to their entries, so the old sentences they supersede (the `info` definition, the one-line rule) still stand above them until the fold-in.

## Observations

- This was the first spec edit under the 0.7.8 hook: the spec went in through `cp`, and the checker passed it.
- The executor's `Known-defects:` rule cannot be measured by the loop harness, since a real executor decides what to admit; unit tests and reading the live runs cover it.

## Suggested Skills for Next Session

- `plugin-dev:agent-development`: the validator and executor agent files change.
- `python:python`: `validate-findings.py`, the harness, and the fixture.
