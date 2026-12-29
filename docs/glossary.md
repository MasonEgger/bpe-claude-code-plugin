# Glossary

The words BPE uses, in the order you meet them.

## Files

- **Spec** (`spec.md`): the permanent description of the project as it behaves today, edited in place.
- **Plan** (`plan.md`): the steps that build one slice of the spec, written as prompts. Deleted when the work is archived.
- **Todo** (`todo.md`): one checkbox per plan step, rendered from the plan by a script.
- **Notes file** (`.ai-sessions/notes.md`): what a run learned that the plan did not say. It holds deviations and owner items, and it is emptied into the spec at archive time.
- **Decisions file** (`.ai-sessions/decisions.md`): every answer given during a brainstorm, each with an id. It is only ever appended to.

## In the Spec

- **Fence**: a rule every change must stay inside. The spec has three: Invariants (rules that always hold), Non-goals (things the project never does), and Deferred (things it is not doing now).
- **Upcoming item**: a named piece of work that is specified but not built.
- **Planned sentence**: a spec sentence that starts `Planned (item):`. It describes behavior the named item will build, and it loses the prefix when the item ships.
- **Known gap**: a spec sentence that says where the code falls short of the spec.
- **Drift**: a place where the spec says one thing and the code does another.
- **Drift check**: the comparison of spec entries against the code that runs before a merge-mode brainstorm asks its questions.

## In the Plan

- **Step**: one unit of work in the plan, small enough to review.
- **Feature step**: a step done test first. Its title has no marker.
- **Task step**: a checklist step for work where a test adds nothing, such as config or docs. Its title ends in `(task)`.
- **Section**: a group of steps under one heading, with its own list of tools for the reviewer.
- **Tools block**: the skills, MCP servers, and linters a section's reviewer uses. `Tools: none` means the section gets no per-batch review.
- **Evidence file**: the quoted lines of code a code reader collects for one plan section before the plan is drafted.
- **Claim**: a sentence in a plan step that says how existing code behaves.
- **Claims pass**: the check of a draft plan's claims against the code, before the plan reaches the repo.
- **Check first**: a sub-step that tells the executor to verify a claim nobody could confirm at plan time.

## In a Goal Run

- **Orchestrator**: your own session during a goal run. It dispatches agents one at a time and edits nothing.
- **Executor**: the agent that writes code, applies fixes, and commits.
- **Validator**: the agent that reviews a batch and never edits the repo.
- **Batch**: the steps reviewed and committed together, usually one plan section. A batch of one is a step.
- **Pass**: one review of a batch. Pass 1 is the full review.
- **Findings block**: the validator's structured result, checked by a script before it is accepted.
- **Block**: a finding that must be fixed before the batch can commit, such as shown wrong behavior.
- **Warn**: a finding that is fixed in the same run but does not stop the batch.
- **Info**: a finding only the owner can settle. It is recorded and never applied.
- **Fix round**: the executor applying the findings of one pass.
- **Confined fix**: a small fix that touched only the files the findings named. It needs no second review during the batch, and the final sweep reads it later.
- **Confirm**: a later pass that checks only the fix and what was still open.
- **Simplify round**: a fix round where the executor may restructure code, used when findings keep landing on the last fix.
- **Finalize**: the executor's last job on a batch: run the tests, commit once, and push.
- **Final sweep**: the review of the whole branch at the end of a run, which runs the code and tries to break it.
- **Owner item**: something recorded for you because the run could not settle it.
- **Needs you list**: the owner items a finished run ends with.
- **Deviation**: a place where a step departed from the plan, recorded in the notes file.
- **Stop**: any point where the run ends before the goal is met and tells you what to do.
- **Checkpoint**: a stop caused by a nearly full context window. It is a pause and not a failure.
- **Goal condition**: the sentence at the top of `goal.md` that says when the run is done.

## Afterwards

- **Archive**: `/bpe:plan --archive`. It turns the Planned sentences into current behavior, records the plan under Shipped, and deletes the plan and todo.
- **Fold-in**: the part of the archive that edits the spec's feature entries.
- **Merge mode**: `/bpe:brainstorm` on a project that already has a spec. It edits the spec for one change.
