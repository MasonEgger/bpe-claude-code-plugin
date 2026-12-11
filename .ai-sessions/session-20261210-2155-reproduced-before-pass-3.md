# Session Summary: Scope the Reproduced Rule to Passes 1 and 2

**Date**: 2026-12-10
**Duration**: about 20 minutes
**Conversation Turns**: 0 new (continuing "do them all")
**Estimated Cost**: not measured
**Model**: claude-fable-5-2; the confirm ran on `bpe:final-validator` (opus, from the installed 0.7.6 plugin)

## Key Actions

- A confirm of `17e2505` returned one block, one warn, and one info on the new `Reproduced:` text.
- Block: a `warn` at pass 3 whose Fix-Report named a rule had three routes in the playbook: a confirm (which would be a pass 4), a finalize, and a stop as a block round. The rule is now scoped to passes 1 and 2 in the Per-batch flow, Per Turn step 6, "### Pass 1, the Review", and the Fix-Report table; "### Pass 3, the Last Confirm" and the Final Sweep paragraph say the line adds no pass there.
- Warn: the Fix-Report table limited `Reproduced:` to `warn` findings while Fix Procedure step 3 did not. Both now say each finding the executor fixed, whatever its severity.
- Info, applied: the executor writes and runs every asked-for test before the round's first edit to anything else, because one finding's fix can make another finding's test pass.
- The reviewer confirmed the earlier findings closed and that `checked_saved_block` holds; `just check` exits 0 (1097 passed, 1 skipped on Python 3.11 to 3.14).

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| (continuing) confirm of the Reproduced field | Scoped the rule and aligned the two protocols | Gate green |

## Efficiency Insights

**What went well:**
- The reviewer's finding named every line that stated a route, so the fix was a set of known sentences.

**What could improve:**
- I added a rule that reroutes a round without walking it through each pass. A routing rule has to be read against every pass and the sweep before it is written down.

## Observations

- The verdict of a reproduced `warn` stays `warn`; only its routing before pass 3 changes. A reproduced bug found at pass 3 finalizes unconfirmed and reaches the sweep through `unconfirmed_deltas`, as any pass-3 warn fix does.
- Still to do: the PR.

## Suggested Skills for Next Session

- `plugin-dev:agent-development`: if the next goal run shows executors misusing `Reproduced:`.
