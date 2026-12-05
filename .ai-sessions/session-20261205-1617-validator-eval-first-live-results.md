# Session Summary: First Live Validator Eval Results and the Tree-Change Report

**Date**: 2026-12-05
**Duration**: about 15 minutes
**Conversation Turns**: 1 (the user ran the eval; this is the read of its output)
**Estimated Cost**: not measured for this session; the eval run itself reported $2.53 for 3 sessions
**Model**: claude-fable-5-2

## Key Actions

- Read the first detailed eval run: `--fixture first-review --runs 3 --output-dir /tmp/validator-eval`, 0 of 3 good.
- Confirmed the model report works against a real session: all three ran on `claude-opus-5-5`, at $0.78 to $0.92 and 7 or 8 turns each, so `--model` holds with `--agent` and the JSON field names are right.
- Found why first-review fails every run: the key expects `unchecked-int-class` as a class finding at tally/by_name.py:15 and :30, but the fixture's own reference fix for that item (fix-class.patch) is one edit at tally/cli.py:40, and the validator reported the defect there, as an instance, with a reproducing command, in all three runs.
- Found three defects in first-review's change.patch that the fixture did not plan: tally/cli.py:40 also crashes on a missing file, tally/by_name.py:11 skips the two-field check and prints before the error, and the `named:` share at tally/by_name.py:24 divides names by rows. The validator reported them as extras.
- Two of three runs changed the repo, and the report could not say how, so the run record and the report now carry what `goal-state.py compare` printed (status and paths).

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| (user ran the first-review eval, 3 runs) | Read the report and the three saved records; applied the fixture patch in a scratch copy | Cause of the miss found in the fixture's key |
| (follow-on) | Tests first, then the tree-change line and record field | `just check` exit 0 (371 passed on 3.11 to 3.14) |

## Efficiency Insights

**What went well:**
- With the reported findings printed next to the missed key item, the cause took one read: the same defect, a different location and scope.

**What could improve:**
- The fixture tests in tests/test_seeded_fixtures.py check that each probe fails before its reference fix and passes after, but not that the reference fix touches the sites the key names. That check would have caught this at build time.

## Observations

- No run reported a class finding. This fixture cannot tell whether the validator under-reports classes, because its one class item is not a class.

## Follow-Ups

- Decide how to repair first-review: rebuild the unchecked-int item as a real class (two independent sites, a reference fix that edits both) and remove the three unplanned defects, or re-key it as an instance at tally/cli.py:40 and accept that no fixture then covers class findings.
- fix-regression carries first-review's change.patch as its setup, so it inherits the same unplanned defects and must be regenerated with it.
- Rerun the eval after the repair to see what the two tree changes were.

## Suggested Skills for Next Session

- `python:python`: the fixture rebuild and any test added to tests/test_seeded_fixtures.py.
