# Session Summary: Batch known-defects, Executors Do Not Report Ready Over a Known Defect

**Date**: 2026-12-12
**Duration**: about 75 minutes
**Conversation Turns**: 5 dispatches (implement, fix, fix, finalize, plus the findings read in each)
**Estimated Cost**: not measured
**Model**: claude-sonnet-5-5, on the installed 0.7.8 plugin

## Goal Context

- **Condition**: `/goal @goal.md` for the 0.7.9 no-hydra plan, full mode
- **Mode**: full
- **Outcome**: batch converged after two fix rounds and a clean pass 3 confirm
- **Turn count**: 4 for this executor
- **Subagent dispatches**: 4 (`implement`, `fix` twice, `finalize`)
- **Steps completed**: 5 of 11 (Section 1, Steps 1 to 3; Section 2, Steps 1 and 2)

## Key Actions

- Step 1: both executor reports (Implement-Report, Fix-Report) carry a required `Known-defects:` line between `Self-check:` and the next field, and the executor's hard invariants say never to report Ready over a defect it knows of. The playbook (Per Turn step 4 and "## Stops") sends such a report back once as a Known-defects return.
- Step 1: `step-executor.md` shows the line in both formats and states the invariant in one sentence. The one-line `info` rule was already gone from `step-executor-protocol.md` (Section 1), so nothing was left to remove there.
- Step 2: `execute-plan` gained a step 10 that stops before checking an item off over a known defect; the old steps 10 and 11 are now 11 and 12, and the protocol's mention of the steps that ask the user was renumbered.
- Fix round 1 (6 findings): every sentence that exempts a Self-check return now names the Known-defects return too, guarded by a grep test over both reference files; the Restore-only report names `Known-defects: none`.
- Fix round 2 (3 findings): a new "### Reports From a Return" section gives every Fix-Report and Implement-Report field a value for a return; the delta-check trigger reads `Deferred: none` on the first report and any return's report; the two Stops rows became one.
- Tests: 11 new tests in `tests/test_agent_prompts.py`, each written before its edit; `just check` ended at 1330 passed.
- No change was needed in `goal-run-report.py` (it names no report fields) or in the loop harness (its fake reports assert no exact shape).

## Deviations from Plan

The review asked for rules the plan did not spell out, and the orchestrator chose them from spec.md's Planned sentence. The owner has not reviewed them yet.

- Plan said: add a `Known-defects:` line that lists each defect the executor knows of, and send a report with anything but `none` back once.
- Deviated: `Known-defects:` lists only what the executor has neither fixed nor deferred, so a Ready report always reads `none`. A defect it cannot fix goes on `Deferred:` (fix mode, as `<file>: <reason>` for its own finds) or in the `Failure:` block (implement mode). Otherwise a deferral would always end in a Failure.
- Impact: the executor's side lives once in `step-executor-protocol.md`, mirrored in one sentence in the agent file.

- Plan said: a Known-defects return beside the Self-check return, a second such report is a Failure.
- Deviated: there is one send-back per dispatch, of either kind. A report that trips both checks gets one return carrying both lines, and a report that answers a return and still fails either check is a Failure. "## Stops" has one merged row.
- Impact: no case has two outcomes.

- Plan said: nothing about the values in a returned report.
- Deviated: a returned report repeats the first report's `Sites:`, `Deferred:`, and `Reproduced:`, and keeps the first report's `Delta:` base. An executor's own deferral routes to a confirm like any other, and the delta-check trigger reads `Deferred: none` on the first report and any return's report.
- Impact: the orchestrator stores and routes on the passing report, so the whole round's values survive a return.

- Plan said: the work is the Known-defects return only.
- Deviated: the same fix closed an older gap. The existing Self-check return was dropping the first report's class `Sites:` (it reported `Sites: none`, and the orchestrator stores `class_sites` from the passing report).
- Impact: a class finding's sites now reach the confirm after a Self-check return.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| `mode=implement`, Steps 1 and 2 | Protocol, agent file, playbook, skill edits and five tests | `just check` exit 0, 1318 passed |
| `mode=fix`, pass 1 (2 block, 4 warn) | Six guard tests first (all failed), then the edits | `just check` exit 0, 1324 passed |
| `mode=fix`, pass 2 (1 block, 2 warn, two repeated classes) | Six tests first (all failed), the new return-report section, merged Stops row | `just check` exit 0, 1330 passed |
| `mode=finalize`, `Last verdict: clean` | Session summary, one signed commit, push | see the commit |

## Efficiency Insights

**What went well:**
- A grep test over "every line naming the Self-check return also names the Known-defects return" caught three sites the validator had not listed.

**What could improve:**
- `just check` takes about two minutes and was moved to the background each time; it finishes in the foreground only when the harness wakes the session.
- Pass 1 fixed the return's report fields one finding at a time and pass 2 found the same class again; a per-field table for the whole return should have been the first fix.

**Course corrections:**
- The first return-report fix set `Sites: none` and `Reproduced: none`, which the orchestrator would have stored over the first report's values.

## Process Improvements

- When a rule adds a second kind of return, walk every field the orchestrator stores or routes on before writing the report text.

## Observations

- The playbook now stores and routes on the returned report, so the return line must carry the first report's values; a cold fallback has no other copy.

## Suggested Skills for Next Session

- `plugin-dev:agent-development`: Section 3 edits the playbook's closing message and records.
- `plugin-dev:skill-development`: later sections edit skills that read the findings contract.
