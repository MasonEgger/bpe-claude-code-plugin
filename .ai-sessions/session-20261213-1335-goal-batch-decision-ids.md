# Session Summary: Decision Ids (Section 3)

**Date**: 2026-12-13
**Duration**: about 90 minutes
**Conversation Turns**: 10
**Estimated Cost**: not measured
**Model**: Sonnet 5.5

## Goal Context

- **Condition**: full-mode goal loop for the 0.7.10 plan (Section 3 batch decision-ids)
- **Mode**: full
- **Outcome**: converged for this batch
- **Turn count**: 10
- **Subagent dispatches**: 5 (implement, two fixes, finalize, plus validators)
- **Steps completed**: 2 of 2 in this batch

## Key Actions

- Added three rules to `check-artifacts.py`: `decision-uncited`, `decision-unknown`, and `decisions-format`. `--decisions PATH` selects the file; the default is `.ai-sessions/decisions.md` beside the spec. Hard on a strict spec, warnings on a legacy one, silent on a pre-0.7 spec and with no file.
- Wrote the checker tests first in `tests/test_check_artifacts.py`, plus a hook test in `tests/test_artifact_check.py`; this repo's spec with D-0001 to D-0015 passes and dropping one tag fails.
- Added "Decisions File (decisions.md)" to `session-management.md`.
- Brainstorm and retrofit record each answer in `.ai-sessions/decisions-pending.md`, tag the spec, and move the entries into `decisions.md` in one step with the spec. Plan, gh-issue, apply-review, and init pass `--decisions` on their scratch checks. `tests/test_spec_writes.py` pins it.
- Fix round 1: an appended entry whose header does not parse was dropped silently, so the parser now reads every line after the first entry. Fix round 2 closed the id numbering, pending-move, and decisions-format classes across the skills and the reference.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| Mode: implement, decision-ids | Both plan steps, test-first | just check green |
| Mode: fix, iter 1 | Unparsed-entry gate, new-spec move, id order, resync scope | Applied |
| Mode: fix, iter 2 | Closed decision-ids, decisions-pending-move, decisions-format classes | Applied |
| Mode: finalize | Final test run, summary, one commit | Done |

## Efficiency Insights

**What went well:**
- Writing the variant tests first reproduced the silent-drop bug before the fix.

**What could improve:**
- The first pass wrote the skill prose for the merge path only; new-spec and resync exits came back as findings.

**Course corrections:**
- Every exit that writes spec.md now goes through a scratch directory.

## Process Improvements

- Walk every exit of a skill that writes an artifact, not the one the plan names.

## Observations

- `just check` runs about 2.5 minutes and moves to the background past 180 seconds; the harness wakes the executor on exit.

## Deviations from Plan

Contract choices the fix rounds made that plan.md and spec.md did not spell out, for the owner to review:

- Plan said: pending entries move into decisions.md after the confirmed diff.
  Deviated: in new-spec mode (no existing spec.md, so no diff to confirm) brainstorm and retrofit append the entries, move the scratch spec to the root, and remove the pending file in one step as soon as the scratch check passes. Merge mode, `--replace`, and resync run that step only after the user confirms the diff.
  Impact: the root spec.md never cites an id the committed decisions.md lacks, so the artifact-check hook stays quiet.
- Plan said: the plan fold-in appends a `Withdraws:` entry on confirmation.
  Deviated: the fold-in stops, and tells the user to resume or discard the pending brainstorm or retrofit, when `.ai-sessions/decisions-pending.md` exists and a tagged decision would be dropped. Otherwise its `Withdraws:` entry takes the next id after decisions.md.
  Impact: a committed entry cannot skip ids a pending file holds.
- Plan said: ids count up by one from D-0001.
  Deviated: every new entry, a `Withdraws:` entry included, takes the next id after the highest in decisions.md and the pending file, and entries are appended in id order. The reference adds that a skill appending outside a brainstorm or retrofit run (the plan fold-in) does so only when no pending file exists.
  Impact: the committed file counts up by one with or without pending entries.
- Plan said: retrofit records each confirmation in resync.
  Deviated: retrofit records the confirmations of resync steps 1 to 5, which come before the spec diff. The vendored-file confirmations of resync step 6 are not decisions and are not recorded.
  Impact: no pending entry is left uncited after the spec moves.
- Plan said: `decisions-format` covers the listed id, answer, and link cases.
  Deviated: it also fires on a line after the first entry that is neither an entry header nor indented (a header with no date, a bad date, no colon, a `*` bullet, or a code fence). Free prose and fenced examples before the first entry stay free.
  Impact: a malformed appended entry can no longer drop a decision silently. A trailing unindented prose line in decisions.md now fails the check.

## Suggested Skills for Next Session

- python:python
- plugin-dev:skill-development
