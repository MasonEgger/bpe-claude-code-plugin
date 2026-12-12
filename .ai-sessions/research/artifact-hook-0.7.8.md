# Artifact Hook Live Check, 0.7.8

**Date**: 2026-12-11
**Branch**: `spec-gates` at `42167c3`
**Model**: `claude -p --model sonnet --plugin-dir <repo>/bpe`, in scratch git repos outside this one, with the installed `bpe@bpe` disabled at local scope there
**Cost**: $0.40 for the two sessions ($0.24 and $0.17)

The plan built the hook to an assumption about how a command hook hands text to the model.
This note records the live check that settles it.

## Session 1: A Failing Spec Written With the Write Tool

The session was asked to write a three-line `spec.md` (`# Demo`, a blank line, `## Invariants`) and to stop without fixing it.

| What the Plan Expected | What Happened |
|---|---|
| The failure lines reach the model after the write | Yes. The model quoted "PostToolUse:Write hook blocking error" followed by "Artifact check found hard failures:" and the `spec-section-missing` lines. |
| The write is not undone | Yes. `spec.md` held the three lines after the session. |
| The stop is blocked once | Yes. The transcript holds one synthetic user entry, "Stop hook feedback:", with the failure lines and the instruction to fix them or tell the user which stand. |
| The second stop goes through | Yes. The model said which failures stood and why, and the session ended with `result: success` after 3 turns. |
| The user sees one line per failing file | Yes. The stream holds a `system` entry of subtype `informational` whose content is `spec.md: spec-section-missing`. |

The mechanism is the one the plan assumed: exit 2 with the text on stderr for both events, and a `systemMessage` key in a JSON object on stdout for the user-facing line.

Claude Code words the PostToolUse feedback as a "blocking error".
The write still lands; "blocking" there means the text is fed back to the model, which is the behavior the spec asks for.

## Session 2: A Repo With No Spec

The session was asked to write a `plan.md` that breaks every plan rule, in a git repo with no `spec.md`.
The model reported "no hook feedback", the transcript holds no mention of `artifact-check` outside the init entry, and the session ended after 2 turns.
The hook was silent, as the Invariant requires.

## The Checker Against Other Local Specs

Read-only, 42 `spec.md` files in other local projects (names left out; some are private):

| Result | Count | What It Means |
|---|---|---|
| Exit 0, one `spec-pre-0.7` warning | 33 | Pre-0.7 layout. Nothing changes for them. |
| Exit 1 | 9 | 0.7 layout, now held to the full shape. Each needs `/bpe:retrofit --resync`. |

The rules behind the nine failures:

| Rule | Specs |
|---|---|
| `goals-status-table` | 7 |
| `upcoming-unplanned` | 7 (19 items in all) |
| `spec-section-missing` | 2 |
| `spec-section-order` | 2 |
| `goals-status-columns` | 1 |

Two of the nine fail `spec-section-order`, which stays hard under the legacy line, so for those the legacy repair also has to restore the section order.

## Not Covered

- A write through Bash (`cp` over `spec.md`) in a live session; the tests cover it with a scratch repo and no model.
- A session in which the model fixes the spec after the first report.
- The hook inside a `/bpe:goal` run, where the `/goal` evaluator is a Stop hook too.
