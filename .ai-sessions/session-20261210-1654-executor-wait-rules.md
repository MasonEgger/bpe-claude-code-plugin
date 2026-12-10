# Session Summary: Make the Executor's Wait Rule One It Can Follow

**Date**: 2026-12-10
**Duration**: about 20 minutes
**Conversation Turns**: 2 (the question, "Do them")
**Estimated Cost**: not measured
**Model**: claude-fable-5-2

## Key Actions

- Named the cause of the timers executors leave behind: the protocol said "run the command in the foreground", `just check` takes about six minutes, and the Bash tool's default timeout is two, so the harness moved the gate to the background and each executor improvised a wait.
- `bpe/references/step-executor-protocol.md` "How to run a command" now names the Bash `timeout` parameter (600000, ten minutes) for the verification command and any command over two minutes.
- The same section says what to do when a command is backgrounded anyway: end the turn with no tool call and let the harness wake the agent. `tail -f` and monitors join the banned waits.
- `bpe/references/validator-protocol.md` gives a validator's probes the same rule, and "## Interrupted dispatches" tells the orchestrator two things: a notice that an agent has background work of its own is neither a report nor an interruption, and an agent that repeats a report already handled is stopped with `TaskStop`, with a cold dispatch if the batch needs another mode.
- `bpe/agents/step-executor.md` carries the one-line invariant, and spec.md gained the Planned sentence through scratch, check, and diff.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| "How should we fix the executors" | Three layers proposed, two more set aside | Owner chose the three |
| "Do them" | Wording in two protocols and one agent file | `just check` exit 0, 1025 passed |

## Efficiency Insights

**What went well:**
- The run's own reports held the cause: one executor wrote that the harness had moved its gate runs to the background after 180 seconds.

**What could improve:**
- The 0.7.6 fix for this (#71 item 7) banned the wrong behavior without checking that the right one was possible. A rule for an agent should be tried against the tool limits the agent works under.

## Observations

- This is wording only. Nothing enforces it; a hook that blocks `sleep` in an executor's Bash calls belongs with #65, which is deferred.
- Not done: a shorter gate in implement and fix (one interpreter, the full matrix at finalize). It would cut each wait to under two minutes and changes what "tests pass" means mid-batch.
- No goal run has used the new wording yet, so whether it holds is unknown until the next run.

## Suggested Skills for Next Session

- `plugin-dev:agent-development`: if the next run shows executors still waiting with timers.
