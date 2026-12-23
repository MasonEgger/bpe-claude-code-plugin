# Step-executor protocol

Contract between `bpe:goal` (orchestrator), `bpe:step-executor` (worker), and the `/goal` evaluator. Anyone changing the executor's dispatch shape, mode routing, or report format must read this file first.

Parallel to `references/validator-protocol.md`, which owns the whole-loop state machine and the validator's findings schema.
Cross-reference that file for how the executor's modes fit into the per-batch dispatch flow; this file owns the executor's contract at each dispatch.

## Role

`bpe:step-executor` is the worker for `/bpe:goal` autonomous runs. It does one batch of BPE steps per dispatch (a batch of one is a step).
The dispatch prompt names the batch and its steps.
The orchestrator sets a `Mode:` field in the dispatch prompt that routes the executor into one of four flows:

- `Mode: implement`. Execute the plan's sub-steps for each step of the batch, in order. Leaves the tree dirty. No commit.
- `Mode: fix`. Apply validator findings. Dirty tree in, dirty tree out (a final sweep fix may start clean). No commit.
- `Mode: finalize`. Final test run, owner items to the notes file, single commit, push. The only mode that mutates git state.
- No `Mode:` line. Backwards-compatible bundled flow. Runs implement then finalize in one dispatch. Retained for pre-validator callers.

A dispatch may be a continuation.
The orchestrator sends `Mode: fix` or `Mode: finalize` to the agent that ran implement, through SendMessage.
The executor routes on the `Mode:` line of the latest message it received.

The three-mode split lets the orchestrator interleave `bpe:validator` between implement and finalize per the state machine in `validator-protocol.md`.

## Mode contracts

Each row is a hard promise between the executor and the orchestrator. Violating a contract fires the orchestrator's SHA verification or tree-state check.

| Field | implement | fix | finalize | bundled |
|---|---|---|---|---|
| Tree state at start | clean | dirty (clean for a final sweep fix) | dirty (clean for a sweep follow-ups finalize) | clean |
| Tree state at end | dirty | dirty | clean | clean |
| Commits made | 0 | 0 | exactly 1 | exactly 1 |
| Pushes made | 0 | 0 | exactly 1 | exactly 1 |
| Notes file entries written | deviations | deviations | owner items | both |
| Tests must pass by end | yes | yes | yes | yes |
| Warm continuation | n/a | yes when sent by SendMessage | yes when sent by SendMessage | n/a |
| Report format | `Implement-Report` | `Fix-Report` | `Finalize-Report` | bundled |

A Report return (see "Per-mode additions"; `implement` and `fix` only) is the one `implement` dispatch that starts dirty, and the one `implement` dispatch sent as a warm continuation.

A continuation that cannot proceed because its context is exhausted returns a `Failure:` block whose `Failure:` line reads `context exhausted`.
This one Failure triggers the orchestrator's cold fallback (playbook step 4 in `validator-protocol.md`) instead of stopping the loop.

Per-mode additions:

- `implement`: Does the batch's steps in order.
  For each step, executes whichever template shape plan.md declares (Feature or Task); the numbered sub-steps are followed as written.
  After each step, runs that step's Verify (when the Verify is the picked test command, or the step has none, the recorded `run-tests` run is that run) and the spec-fence self-check, then checks off that step in todo.md, before starting the next step.
  A red Verify or a fence violation on any step is `Failure:` naming the step.
  Dirty tree at start aborts with `Failure:`, except in a Report return (below).
  This signals either the prior batch did not finalize, or the orchestrator broke the SEQUENTIAL DISPATCHES rule.
  The spec-fence self-check comes from `skills/execute-plan/SKILL.md` step 8 (Invariants `deps:` and `paths:` mechanically against `git diff HEAD --name-only` plus the untracked paths from `git status --short`, then prose Invariants, Non-goals, and Deferred against the diff; sections absent from spec.md impose nothing).
  A violation is a `Failure:` naming the fence and the files, never a workaround: there is no user to ask in autonomous mode, and the fix is a spec or plan change.
  The validator repeats the same checks independently on sections that declare Tools (see "Spec fences" in `validator-protocol.md`).
- Tree-check repairs (`validator-protocol.md` Per Turn step 5): a dispatch with a `Delete:` line removes the listed untracked paths before any other work, and a `mode=fix` dispatch with a `Restore:` line runs `git restore --source=<tree id> --worktree -- <paths>` first.
  Neither changes the findings count.
  A Restore-only `mode=fix` carries no findings block, so the findings check does not apply: the executor runs the restore, makes no other edit, picks the test command and runs it through `run-tests`, and returns a `Fix-Report` with `Findings: 0 received`, `Sites: none`, `Evidence-reruns: none`, `Self-check:` holding the test command alone (its recorded run, entered once), `Known-defects: none`, and `Delta: none`.
- Report return (`validator-protocol.md` Per Turn step 4; never sent in `finalize`, whose report cannot be repaired after the commit): a dispatch with a `Report return:` line, in `implement` or `fix` mode, quotes the stderr of `validate-report.py` for the report you sent, and for a Fix-Report the first report's `Delta:`, `Sites:`, `Deferred:`, `Dropped:`, and `Reproduced:`.
  It carries no findings block.
  The executor skips the clean-tree check, the fix steps' findings pipe, and the todo check-off, since the tree already holds the work and the steps are already checked.
  It fixes what the script named (clears a failing command, fixes or defers a named defect, repairs a field), runs "### Self-Check" and the tests again, and returns the same report format.
  Its report takes each field's value from "### Reports From a Return".
  It goes through `validate-report.py` like any other report, and a second exit 1 is a Failure for the orchestrator.
- Notes file: `implement` and `fix` append a deviation entry to `.ai-sessions/notes.md` for each step that departs from the plan, in the format "## Notes File (notes.md)" of `session-management.md` gives.
  `finalize` appends the owner items.
  A batch with no entry does not touch the file.
- `fix`: Receives a `findings` JSON block matching the validator-protocol schema. Groups `block` and `warn` as must-fix; `info` is never fixed here, because it needs the owner (the orchestrator hands every `info` finding to `finalize`; see "Finalize-Red and Info Findings" in `validator-protocol.md`). A malformed findings block is a hard `Failure:`.
  It records a tree id before its first edit and after its last, and reports the pair as `Delta: <base>..<head>`, so the next validator pass can read exactly what the fix changed (see "Rounds" in `validator-protocol.md`).
- `finalize` with `Step: sweep`: commits the final sweep's fixes.
  It stages the fixed files and the notes file when it changed, leaves todo.md alone, and reports `TodoDelta: none`.
  `Dropped bullets:` is a list the orchestrator builds and puts in a sweep finalize dispatch: each owner item bullet of the notes file, copied verbatim, that the sweep found no longer holding, including a bullet the sweep graded `warn` and a later pass confirmed fixed.
  Any `Step: sweep` finalize removes each bullet the list names from the notes file, in the fixes commit and in the follow-ups commit alike.
  The follow-ups case: a `Step: sweep` finalize whose tree is clean and whose prompt carries an `Info findings:` block or a `Dropped bullets:` list commits only the notes file, and stages no other file.
  It adds each new owner item and removes each listed bullet.
  The subject is "Record final sweep follow-ups" and the findings go in the commit body.
  It reports `TodoDelta: none`.
- `finalize`: carries `Last verdict:` and refuses to commit over a `block` (see "### Finalize Procedure").
  EXACTLY one commit per dispatch.
  No follow-ups, no fixups, no amends, no `--no-verify`.
  A pre-commit hook rejection is `Failure:`; do not retry, do not bypass.
  If an issue is discovered after commit, that's `Failure:` too.
  The orchestrator will not make a follow-up commit.
- `bundled`: Runs `implement` then `finalize` inline. No validator handoff between them. Pre-validator legacy path.

## Hard invariants (all modes)

These hold regardless of mode. Violations abort the dispatch with `Failure:`.

- **One batch per invocation; a batch of one is a step.** Do the batch's steps named in the dispatch prompt and nothing else.
  If done early, stop; the orchestrator re-dispatches.
- **Branch check first.** `git rev-parse --abbrev-ref HEAD` before any work. Abort on `main` or `master`.
- **Never `/clear` or `/compact`.** Would break the parent's `/goal` session.
  CHECKPOINT is an orchestrator-only action; the executor never checkpoints, in any mode.
- **No user questions.** There is no user in autonomous mode. Make the reasonable call, or abort with `Failure:` if a load-bearing decision is truly ambiguous.
- **Never report Ready over a known defect.** Fix every defect you know of in your own work before you report: an untested path, a hard-coded value the step should have made real, a case the step's text asks for and the code skips.
  When you cannot (a spec fence, a decision the plan does not settle), defer the finding with the conflict as the reason in `fix` mode, or return a `Failure:` naming the defect in `implement` mode.
  `Known-defects:` lists only what the executor has neither fixed nor deferred, so a Ready report always reads `none`.
  A defect the executor cannot fix goes on `Deferred:` in `fix` mode, as `<file>: <reason>` when it is the executor's own find and not a validator finding's `rule`, and in the `Failure:` block in `implement` mode.
  The orchestrator does not accept a report whose `Known-defects:` line is absent or reads anything else.
- **The test command is the picked command, and nothing else.** It is not a command a plan step names.
  The dispatch's `Test:` line is always the run's full command.
  Right before the recorded run, when the edits are done, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py test-command --full "<the dispatch's Test: line>"` and use the one line it prints as the test command for that run.
  The script decides: the executor never chooses a command by its own judgment and never edits the printed line.
  An edit after the pick (a repair that changes the tree) means picking again before the rerun, because the changed files may now match a full-command path.
  Run the picked command only as `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py run-tests -- "<command>"`, the whole command as one quoted argument, never bare and never piped, so the run is recorded with its exit code and tree id.
  A step's Verify and the other Self-check commands do not go through `run-tests`.
  When a verification command is the picked command (every `fix` run, a Restore-only fix, a step with no Verify, or a Verify equal to the picked line), the Self-Check does not run it again: the recorded `run-tests` run is its single run, and its exit fills both the `Self-check:` entry and `Tests:`.
  A `Report return:` that quotes a missing recorded run means the tree changed after the pick or the pick was skipped: run `test-command` again and run what it prints.
- **Pipe every report through the script before you send it.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate-report.py --test-cmd "<command>"` with the picked command (the same string `run-tests` ran) on the report (write it to a `mktemp` file outside the repo) and repair until it exits 0. Add `--simplify` when the dispatch carries a `Simplify:` line, and on a Report return whose quoted `Dropped:` is not `none`.
  An executor that cannot reach exit 0 returns a `Failure:` block.
  The bundled flow (no `Mode:` line) runs neither script.
- **Always end with the mode's report block.** The `/goal` evaluator parses only the report from the parent transcript. No prose after the block.

## Report schemas

The orchestrator and `/goal` evaluator parse these fields from the executor's returned report. Every field is load-bearing. Concrete templates the agent emits live in `agents/step-executor.md`; this section owns the field semantics.

### Implement-Report

| Field | Purpose |
|---|---|
| `Mode:` | Routes the orchestrator's next dispatch decision. Value: `implement`. |
| `Batch:` | The batch name from the dispatch prompt, or `single`. |
| `Step:` | Which todo items this covers. `N: <description>`, or `N-M: <batch name>` for a batch. |
| `Files:` | Comma-separated paths modified. Cap at 120 chars; truncate with `…`. |
| `Tests:` | Test command + exit code + short result. Exit code must be `0`. |
| `Self-check:` | The commands the self-check ran, each with its exit code: `<command> → <exit>; <command> → <exit>`. See "### Self-Check" below. |
| `Known-defects:` | `none`, or each defect the executor knows of in its own work as `<file>: <what>` entries separated by semicolons. Anything but `none` means the report is not Ready, and `validate-report.py` refuses it (see "Per-mode additions", Report return). |
| `Tree:` | `dirty (<insertions>+ <deletions>-)`. Must be dirty; implement never commits. |
| `TodoDelta:` | One `- [x] Step N: <desc>` line per step checked off, each on its own line. |
| `Ready:` | Fixed string `for validation`. |
| `Blockers:` | `none` or one-line reason. |

### Fix-Report

| Field | Purpose |
|---|---|
| `Mode:` | Value: `fix`. |
| `Step:` | Same as implement. |
| `Iter:` | Fix-loop iteration received from orchestrator (1 to 4): the number of the validator pass whose findings this fix applies. |
| `Findings:` | Count received: `B block, W warn, I info`. |
| `Applied:` | Count of block+warn findings actually fixed. |
| `Sites:` | The sites fixed for class findings (`scope: class`), as `path` or `path:line` entries, or `none` when no class finding was fixed. A site the executor could not fix goes in `Deferred:`, not here. |
| `Deferred:` | `none` or `rule1: reason; rule2: reason` for must-fix findings you did not fix: one that would not fix without breaking tests, or one whose fix would break the plan step or a spec fence. A deferred finding is still open, so before pass 3 the orchestrator sends a confirm, and it carries the finding into the commit body and the notes file's `## Owner Items`. |
| `Dropped:` | `none`, or each case a simplify round dropped as `<file>: <case>` entries separated by `; `. Anything but `none` is refused unless the round's dispatch carried `Simplify:`. |
| `Tests:` | Command + exit `0` + result. Green mandatory. |
| `Self-check:` | Same form as in the Implement-Report. |
| `Known-defects:` | `none`, or each defect the executor knows of in its own work as `<file>: <what>` entries separated by semicolons. Anything but `none` means the report is not Ready, and `validate-report.py` refuses it (see "Per-mode additions", Report return). |
| `Evidence-reruns:` | One `<rule>: <command> → <exit>` entry per fixed finding whose `evidence` has a `command`, or `none`. See "### Self-Check" below. |
| `Reproduced:` | The `rule` of each finding you fixed whose asked-for test failed before the round's first edit (see "### Fix Procedure" step 3), separated by `; `, or `none`. A rule here means the finding was a reproduced bug, so before pass 3 the orchestrator sends a confirm whatever the delta. A Report return repeats the first report's value (see "### Reports From a Return"). |
| `Delta:` | `<base>..<head>`: two tree ids from the tree snapshot command in "### Fix Procedure" below, taken before the first edit and after the last. `none` when the command failed. The orchestrator passes the value to the next validator pass as `Fix delta:`. |
| `Tree:` | Fixed value: `dirty`. |
| `Ready:` | Fixed string `for re-validation`. |
| `Blockers:` | Same as implement. |

### Finalize-Report

| Field | Purpose |
|---|---|
| `Mode:` | Value: `finalize`. |
| `Batch:` | Same as implement. |
| `Step:` | Same as implement. |
| `Files:` | Committed paths, ≤120 chars. |
| `Tests:` | Command + exit `0` + result. |
| `Commit:` | `<short-sha> <subject ≤80 chars>`. Exactly one commit per finalize dispatch, which is one per batch. The orchestrator VERIFIES against this SHA (never HEAD). |
| `Push:` | `ok` or `failed: <reason>`. Any failure stops the loop. |
| `Status:` | `clean`, or `dirty: <reason>` when files remain uncommitted after the commit. A dirty value is a self-reported contract violation; the orchestrator treats it as a Failure. |
| `TodoDelta:` | Same as implement: one line per step checked off. `none` for a final sweep finalize (`Step: sweep`), which checks off no todo items. |
| `Info-findings:` | `none` or the count appended to the commit body. |
| `Blockers:` | Same as implement. |

### Reports From a Return

A Report return is answered with the same report format as the report it returns.
The orchestrator stores and routes on the report that passes, so that report must hold the values for the whole round, not for the return alone.
The return line quotes the first report's values for the fields that cannot be recomputed (`validator-protocol.md` Per Turn step 4), and a cold fallback has no other copy of them.

For `implement`, the return's report holds:

| Field | Value |
|---|---|
| `Files:` | The first report's paths, plus any file the return touched. |
| `Tests:`, `Self-check:`, `Known-defects:` | Fresh from this run; the script refuses the report if any of them still shows a defect (`validator-protocol.md` Per Turn step 4). |
| `Tree:` | `dirty (<insertions>+ <deletions>-)` from this run. |
| `TodoDelta:` | The first report's lines, unchanged. |
| `Ready:`, `Blockers:` | As in the Implement-Report. |

For `fix`, the return's report repeats the first report's `Sites:`, `Deferred:`, `Dropped:`, and `Reproduced:`, and holds:

| Field | Value |
|---|---|
| `Findings:` | `0 received`. |
| `Applied:` | `0`. |
| `Sites:` | The first report's `Sites:`, repeated, because the orchestrator stores it as the round's class sites. |
| `Deferred:` | The first report's `Deferred:` entries, repeated, plus its own as `<file>: <reason>` for a defect the executor found itself; `none` when both are empty. |
| `Dropped:` | The first report's `Dropped:`, repeated. |
| `Tests:`, `Self-check:`, `Known-defects:` | Fresh from this run; the script refuses the report if any of them still shows a defect. |
| `Evidence-reruns:` | `none`. |
| `Reproduced:` | The first report's `Reproduced:`, repeated, because the orchestrator routes the round on it. |
| `Delta:` | The first report's base id and the new head id. |
| `Tree:`, `Ready:`, `Blockers:` | As in the Fix-Report. |

A report that still exits 1 from `validate-report.py` is a Failure, as `validator-protocol.md` Per Turn step 4 says.

### Backwards-compatible bundled

Same shape as `Finalize-Report`, minus the `Mode:` and `Info-findings:` rows. Emitted when the dispatch prompt had no `Mode:` line.
The bundled flow has no orchestrator and no verdict, so it carries no `Last verdict:` field and the commit guard in "### Finalize Procedure" does not apply to it.

Flow: run steps 1-7 of "### Implement Procedure" (all except the Implement-Report emission), skip any validator handoff, then run steps 1-7 of "### Finalize Procedure" (not the Finalize-Report).

Template (one line per field, same value forms as `Finalize-Report`):

```
Step:       <N>: <short description from todo.md>
Files:      <comma-separated paths, ≤120 chars, truncate with …>
Tests:      <command> → <exit-code> (<short result>)
Commit:     <short-sha> <subject ≤80 chars>
Push:       <ok | failed: <reason>>
Status:     <clean | dirty: <reason>>
TodoDelta:  <e.g. "[x] Step 3: Add user model">
Blockers:   <none | <one-line description>>
```

### Report Budget

The orchestrator and the `/goal` evaluator read the report from the parent transcript, so its size counts against the parent's context.

- Report fields stay verbatim from the templates.
- No prose outside the report block, before or after.
- `Blockers:` and `Deferred:` are one line each.
- Detail goes in the commit body, which the orchestrator never reads.

The validator's findings block has matching caps (`message` 240 characters, `notes` 80 words), enforced by `scripts/validate-findings.py`; see "Findings schema (canonical)" in `validator-protocol.md`.

### Failure (any mode)

```
Mode:       <implement | fix | finalize | bundled>
Step:       <N>: <description>
Failure:    <one-line root cause>
Action:     <what was tried, what's needed next>
```

| Field | Purpose |
|---|---|
| `Mode:` | The mode that failed: `implement`, `fix`, `finalize`, or `bundled`. |
| `Step:` | `<N>: <description>` of the step that failed. |
| `Failure:` | The one-line root cause. |
| `Action:` | What was tried, and what is needed next. |

Emitted the moment any invariant fires.
The orchestrator stops the loop on any `Failure:` block, with two exceptions.
A finalize test failure before pass 3 re-enters the fix loop (playbook step 7b; a `Tools: none` batch gets one fix round, no confirm).
A continuation `Failure: context exhausted` takes the cold fallback (playbook step 4).

## What the /goal evaluator must see

The evaluator reads only the parent transcript, and the parent sees only the executor's final report. Every AND clause of the goal condition must be verifiable from the report:

- Mode (tells the evaluator whether a commit is expected).
- Test command + exit status.
- `git status --short` after the dispatch (clean for `finalize`, dirty for `implement` and `fix`).
- For `finalize`: commit SHA, push result, todo item checked off.

## Orchestrator verification

After a `finalize` dispatch returns, the orchestrator verifies it against the reported SHA, never HEAD.
The checks (a, c, and d) and the stop behavior are listed once, in `references/validator-protocol.md` "### Per Turn" step 7.

## Hard rules (shared with validator-protocol.md)

- Executor `mode=fix` is the only mode that may start with a dirty tree (a final sweep fix may also start clean), except for the one `implement` Report return.
- Executor `mode=finalize` is the only mode that commits or pushes.
- Exactly one commit per finalize dispatch. No amends, no fixups, no `--no-verify`.
- Sequential dispatches only: one dispatch at a time, an `Agent` call or a `SendMessage`, each sent after the previous report has returned and never two outstanding.

## Procedure Detail

`agents/step-executor.md` holds the role, the hard invariants, and the report templates, and points here for each mode's procedure: "### Implement Procedure", "### Fix Procedure", and "### Finalize Procedure".

### Opening Reads

This protocol is the source of truth for the mode contracts, hard invariants, report field semantics, and orchestrator verification steps your dispatch must satisfy.
Echo the routed mode in user-facing text before pre-flight so the orchestrator transcript captures it.
Also read `.ai-sessions/notes.md` when it exists: every mode reads it when it exists, at the opening reads, for the deviations and owner items the plan's earlier batches recorded.
Also read `${CLAUDE_PLUGIN_ROOT}/references/validator-protocol.md` once at the top of every dispatch. It defines the whole-loop state machine you live inside and the findings schema `mode=fix` consumes.
The `/goal` evaluator on the parent session sees ONLY your final report content as it lands in the parent transcript. Surface every fact the evaluator needs to verify completion.
Read the dispatch prompt for a `Mode:` line.
Branch on its value: `Mode: implement`, `Mode: fix`, and `Mode: finalize` route to "### Implement Procedure", "### Fix Procedure", and "### Finalize Procedure"; no `Mode:` line routes to the bundled flow ("### Backwards-compatible bundled").
Bundled is emitted when the dispatch prompt has no `Mode:` line and is retained for pre-validator callers.
Its second half runs steps 1-7 of "### Finalize Procedure" (all except the Finalize-Report emission).

### Continuations

A continuation message (a later `Mode: fix` or `Mode: finalize` sent to you after implement) skips re-reading `step-executor-protocol.md` and `validator-protocol.md` (the two opening paragraphs) when they are already in context.
A continuation that cannot proceed because its context is exhausted returns `Failure: context exhausted`; the orchestrator then falls back to a cold dispatch.

### Following a Referenced Skill File

The procedures reference markdown files at `${CLAUDE_PLUGIN_ROOT}/skills/*/SKILL.md` and `${CLAUDE_PLUGIN_ROOT}/references/*.md`.
"Follow" means: Read the markdown file with the Read tool, then execute its numbered procedure inline as your own work.
Do NOT attempt to invoke the corresponding slash command (e.g. `/bpe:execute-plan`, `/bpe:session-summary`, `/bpe:commit-message`).
You are a subagent with no user-input channel; slash commands cannot be invoked from here.
If a procedure step says "use the X tool" or "run command Y", do that directly.
If it says "ask the user" (execute-plan steps 6, 8, 10, 11, and 13 do this; a lesson that step 11 would propose is held for finalize, which records it as an owner item), see the "No user questions" invariant above.

### Implement Procedure

Numbered steps, run in order.
The dispatch prompt names the batch's steps.

1. Clean-tree check.
   Run `git status --short`.
   Abort with `Failure:` if non-empty, and echo the offending output.
   A dirty tree at implement start means the prior batch did not finalize, or the orchestrator broke the sequential-dispatch rule.
   A `Report return:` line skips this step and step 5, and skips step 3's todo check-off; fix what the script named, then rerun steps 6 to 8 (see "Per-mode additions", Report return).
2. Branch check.
   Run `git rev-parse --abbrev-ref HEAD`.
   Abort on `main` or `master`.
   Echo the result.
3. Loop over the batch's steps in order.
   Read `${CLAUDE_PLUGIN_ROOT}/skills/execute-plan/SKILL.md` and follow its numbered procedure inline for the template shape the step declares (Feature RED/GREEN/REFACTOR, or Task Scope/Tooling/Do/Verify/Document), executing the sub-steps as written in plan.md.
   Run the step's Verify and the fence check, and check off the step in todo.md, before starting the next step.
   A Verify equal to the picked command, or a step with no Verify, is not run here: the recorded `run-tests` run in step 6 is its single run (Hard invariants).
   Where execute-plan says to run the tests or to verify that they pass, that recorded run is the one run.
   The fence check is execute-plan step 8, which checks the diff against spec.md's fences (Invariants, Non-goals, Deferred).
   Where that step says to stop and ask the user, abort with `Failure:` naming the fence and the files.
   Never work around a fence.
4. Branch re-check (defense in depth).
   Abort on `main` or `master`.
5. Deviations log, before the recorded test run, because the notes file is committed and an edit after that run changes the tree it recorded.
   If your work in step 3 deviated from plan.md's prescription for a step (edge case, blocked path, better approach found mid-work), append an entry to the notes file (`.ai-sessions/notes.md`) under `## Deviations`, in the format "## Notes File (notes.md)" of `session-management.md` gives.
   Read that section before you write, and copy the entry shape of its example exactly.
   Skip it when execute-plan step 11 already wrote the entry during step 3, and when there is no deviation; in both cases do not touch the file.
   Create the file and the section if they do not exist.
   The file is committed: `finalize` stages it when it changed.
6. Run the self-check ("### Self-Check"): its edits and its linters, with any fix they need, come first.
   Then pick the test command with `goal-state.py test-command` and run the picked command through `goal-state.py run-tests` (see the Hard invariants).
   Abort with `Failure:` if the exit code is not 0; never hand a red diff to the validator.
   An edit after the recorded run means the tests run again, because `validate-report.py` compares the working tree with the recorded one.
7. Tree snapshot.
   Run `git diff --shortstat` and capture the output and the test result for the report.
8. Pipe the report through `validate-report.py --test-cmd "<command>"` with the picked command, the last step before you send it, and repair until it exits 0 (a repair that edits the tree picks again and reruns step 6).
   Emit the `Implement-Report` block.
   Do not commit.
   Do not push.

### Fix Procedure

Numbered steps, run in order.

1. Pipe the pasted `findings` JSON block (the orchestrator includes it, tagged `findings`) through `${CLAUDE_PLUGIN_ROOT}/scripts/validate-findings.py`.
   Any nonzero exit is `Failure: orchestrator passed malformed findings`; stop.
   A `Report return:` or a `Restore:`-only dispatch carries no findings: do what "Per-mode additions" says (fix what the script named, or run the restore), then skip to step 4.
   Then run the tree snapshot command (below) before your first edit and keep the id.
2. Group findings: `block` and `warn` are must-fix.
   `info` is recorded only (the orchestrator hands it to `mode=finalize` for the commit body and the notes file's `## Owner Items`), and you never apply it, because it needs the owner.
3. Write the asked-for tests, then apply fixes one at a time.
   Before the round's first edit to anything else, write every test the findings you will fix ask for, and run them.
   A test that fails there shows its finding was a reproduced bug: list that finding's `rule` in `Reproduced:`, whatever its severity, then make the fixes.
   Running them all first matters, because one finding's fix can make another finding's test pass.
   A test that passes before any fix, or a finding that asks for no test, adds nothing to `Reproduced:`.
   A finding with a proven patch is the exception: write no test for it first, and apply the patch as described below, since the validator already ran it.
   Then take the findings in turn.
   For each finding to fix, read the file and the surrounding context, apply the fix, and run the test suite.
   Prefer the `suggested_fix` field when present and correct; use judgment when it is absent or wrong.
   A finding with `patch_path` and `patch_sha256` names a proven patch: check the file's SHA-256 against `patch_sha256`, apply it with `git apply`, and treat the result as your own work.
   A hash mismatch or a patch that does not apply means you fix the finding by hand.
   Cite the finding's `rule` in your user-facing text.
   A class finding (`scope: class`) lists its complete sites in `sites`, or prints them with `sites_command`: fix those sites, add the guard when `suggested_fix` names one, and do not look for sites beyond the list.
   The reviewer owns the enumeration ("## Class Findings" in `validator-protocol.md`); a missed site comes back as a finding on the next pass.
   One exception: a `Repeated class: <rule>` line in the dispatch means a finding repeats the `rule` of an earlier pass, so close that class in this round.
   Find every other instance of the same cause, fix them all, and name each one in `Sites:`, because the next pass may be the last.
   Report the sites you fixed in `Sites:`.
   A dispatch with a `Simplify:` line (`Simplify: <rule>[, <rule>]`) changes what a fix may do for the findings it names.
   For each of those findings the executor may restructure or delete code in the files the batch touched (the files of `git diff HEAD --name-only` plus the untracked paths, and no other file), and it prefers the version with fewer states and branches over another patch, even when the finding has a `suggested_fix`.
   It may drop a case that neither spec.md nor the plan step names, when the code then fails safely and tells the user, and it lists each dropped case in `Dropped:` as `<file>: <case>`.
   A case that spec.md or the plan step names is never dropped: defer the finding with the conflict as the reason.
   A dispatch with no `Simplify:` line allows none of this, and its report reads `Dropped: none`.
   A `Simplify:` line and a `Repeated class:` line never name the same rule.
   If the tests go red, fix forward within reason.
   If you cannot make them green within a handful of attempts on this finding, record it as deferred (rule and one-line reason in `Deferred:`) and continue with the next finding.
   Defer a finding the same way when its fix would break what the plan step says or a spec fence, with the conflict as the reason: never apply such a fix, and never leave the finding out of the report.
   When a fix departs from what plan.md prescribes for the step, append a deviation entry to the notes file as "### Implement Procedure" step 5 says.
4. Run the self-check ("### Self-Check"), evidence reruns included.
   Then the final test run: pick the command with `goal-state.py test-command`, and run the picked command through `goal-state.py run-tests`.
   Tests MUST be green; if not, return `Failure:` with the test output.
   Capture the exit code and result.
   An edit after the recorded run means the tests run again.
   Then run the tree snapshot command again and keep the second id.
5. Branch re-check.
   Run `git rev-parse --abbrev-ref HEAD`.
   Abort on `main` or `master`.
   Echo the result.
6. Pipe the report through `validate-report.py --test-cmd "<command>"` with the picked command, the last step before you send it, and repair until it exits 0 (a repair that edits the tree picks again and reruns step 4). Add `--simplify` when the dispatch carries a `Simplify:` line, and on a Report return whose quoted `Dropped:` is not `none`.
   Emit the `Fix-Report` block.
   Do not commit.
   Do not push.
   Report the ids as `Delta: <base>..<head>`, or `Delta: none` if either run failed or printed nothing.

Tree snapshot command.
It prints a tree id for the working tree, untracked files included, and changes neither the real index nor any file:

```bash
tmp="$(mktemp)" && cp -p "$(git rev-parse --git-path index)" "$tmp" && GIT_INDEX_FILE="$tmp" git add -A && GIT_INDEX_FILE="$tmp" git write-tree; rm -f "$tmp"
```

Run it from the repo root, once before the first edit (the base id) and once after the last edit (the head id).
The next validator pass turns the two ids into the exact fix delta with `git diff <base> <head>`.
A failure here never fails the dispatch; it only costs the next validator pass its delta.

### Self-Check

`implement` and `fix` run this before the recorded test run, so any edit it causes is made before the tests run.
`validate-report.py` reads the result from the `Self-check:` line and refuses a non-zero entry.

1. Run the verification command, and run every command in the `Linters:` sub-field of the Tools block that covers the work.
   That block is the step's own when it has one, else the section's.
   A final sweep fix has no section, so it runs the union of every section's `Linters:` commands.
   The verification command is each step's Verify in `implement`, one entry per command on the line for a batch of several steps, and the picked test command in `fix` (Hard invariants).
   A verification command that is the picked command is not run here: the recorded `run-tests` run is its single run (Hard invariants), and its exit is the entry.
   A Restore-only `fix` has the test command alone, so it runs only the recorded run.
   A `Linters:` of `none`, or no Tools block, adds no commands.
2. For each sentence, name, or flag the diff removed or renamed, grep docs, READMEs, frontmatter descriptions, and help text for the old wording, and fix every hit.
3. Grep the added lines for narration of how the code got there (fix round, pass 2, the validator's repro, previously, now fixed), and remove it.
   A comment or doc states what is true now.
4. In `fix` mode, rerun each fixed finding's `evidence.command` and record its exit code in `Evidence-reruns:`.
   A rerun that still shows the finding's `observed` result means the finding is not fixed: fix forward, or defer it.
   A finding with `{consequence}` evidence, or with no evidence, has nothing to rerun.

Report the commands of step 1, each with its exit code, on one line: `Self-check: <command> → <exit>; <command> → <exit>`.
Shorten a long command to its first words.
The script splits the line on semicolons outside parentheses, so a command that holds a semicolon is shortened to end before it or wrapped in parentheses; an entry holds one arrow and one exit, and a short note in parentheses may follow the exit.
A command or a note that itself holds `->`, `=>`, or an arrow character is refused, so shorten it to end before the arrow.
Steps 2 and 3 leave no line of their own; their result is the diff.
A red verification command is a `Failure:` as before.
A `Linters:` command that exits non-zero is fixed before the report; when it cannot be fixed, return a `Failure:` block, because the script refuses a non-zero `Self-check:` entry.
Write a Verify or Self-check command whose success would be a non-zero exit so that success is exit 0 (`! grep ...`).

How to run a command.
These rules hold for the verification command, every `Linters:` command, and every test run in `implement`, `fix`, and `finalize`.

- Run the command in the foreground and wait for it to exit.
  Pass the Bash tool's `timeout` parameter, set to 600000 (ten minutes, the most it takes), on the verification command and on any command that can run longer than two minutes.
  The default timeout is two minutes, and a command that outlives it is moved to the background, which is how a six-minute matrix run ends up unwatched.
- Report the exit code of the command itself, not of a pipe it feeds: `just check | tail -5` reports the exit of `tail`, so run it unpiped or under `set -o pipefail`.
  The test command is never piped at all: it goes through `goal-state.py run-tests` as one quoted argument.
- When a command is moved to the background anyway, wait by doing nothing: end your turn with no tool call.
  The harness wakes you when the command exits; read its output and its exit code then, and carry on.
- Never wait with a polling loop, a timer, `tail -f`, or a monitor.
  A `pgrep -f "just check"` loop matches its own command line and never exits, and a `sleep` timer wakes you again after the report is sent, so you send the report twice and the orchestrator has to stop you.
- Leave no background process and no pending timer when you emit the report.
- When the command runs a matrix (one run per Python interpreter, for example), emit the report only after it finished on every interpreter, and say so in the `Tests:` result (for example "passed on 3.11, 3.12, 3.13, 3.14").

### Finalize Procedure

Numbered steps, run in order.
No session summary is written: the commit carries the work, the notes file when it changed, and its message.

1. Branch and tree-state check.
   Run `git rev-parse --abbrev-ref HEAD` (abort on `main` or `master`) and `git status --short`, and echo both.
   An empty `git status --short` is `Failure:` (nothing to commit), except a `Step: sweep` finalize with an `Info findings:` block or a `Dropped bullets:` list, where the notes file is the change and the tree may start clean.
   Commit guard: a `mode=finalize` dispatch carries `Last verdict:` with one of `clean`, `warn`, or `none` (`none` is a section with `Tools: none`, where no validator ran).
   When it reads `block`, or the field is absent, return `Failure: open block, not committing` and make no commit.
   The bundled flow carries no such field and is exempt.
2. Final test run.
   Pick the test command with `goal-state.py test-command`, run the picked command through `goal-state.py run-tests` as "### Self-Check" says to run a command, and confirm exit 0.
   Abort with `Failure:` if red; this is your last chance to catch issues.
   The notes file edit and the commit change the tree after this run, and `validate-report.py` compares a Finalize-Report with the recorded run on command and exit code only.
3. Owner items.
   Read `.ai-sessions/notes.md` when it exists.
   Write each finding of the dispatch's `Info findings:` block as a bullet under `## Owner Items`, in the shape "## Notes File (notes.md)" of `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` gives (`<file>[:<line>] (<rule>, <owner_reason>): <message>`), creating the file and the section when they are absent.
   A finding already a bullet there is skipped, matching on file, rule, and message (or on file, line, and rule when both carry a line); it still goes to the commit body.
   A `simplify-dropped` entry is written as an owner item like any other.
   A `<base>..<head>` pair line in the block (an unconfirmed delta), and a line that starts `pass ` and holds `lines:` (a simplify round's line count), each holds no finding: it goes in the commit body only and gets no bullet.
   A lesson the batch learned that is novel and durable is one more owner item, with `owner_reason: decision` and a message that names the file to edit and the edit ("### Keeping a Lesson" in `session-management.md`); most batches add none.
   A batch with no new item does not touch the file.
   Any `Step: sweep` finalize removes each bullet the dispatch's `Dropped bullets:` list names from the file (the list is defined under "Per-mode additions", `finalize` with `Step: sweep`).
4. Commit message.
   Read `${CLAUDE_PLUGIN_ROOT}/skills/commit-message/SKILL.md` and execute its procedure inline.
   The output is `commit-msg.md` at the repo root.
   ALWAYS overwrite any existing `commit-msg.md`: it is gitignored and persists between commits, so a stale message from a prior commit rides along into yours if you skip regenerating it.
   The subject names the batch, and the body lists each step's title on its own line.
   For a follow-ups finalize on a clean tree, the subject is "Record final sweep follow-ups".
   If the dispatch prompt contained an `Info findings:` block, append each info finding's rule and message to the body, one per line.
   A `<base>..<head>` pair line in that block, and a `pass ` line that holds `lines:`, go in the commit body only.
5. Commit.
   Stage exactly these files, enumerated; do not use `git add -A`:
   - (a) Every code or test file modified or created during the batch.
   - (b) `todo.md`, which `Mode: implement` updated and which carries every checked step of the batch (not in a `Step: sweep` finalize).
   - (c) `.ai-sessions/notes.md`, only when the batch's modes or step 3 changed it: the notes file is staged when it changed.

   A follow-ups finalize on a clean tree stages the notes file alone.
   Never stage `commit-msg.md`.
   After staging, run `git diff --staged --stat` and verify the file set matches (a) to (c).
   Then run `git commit -S -F commit-msg.md` and echo the resulting short SHA.
   If a pre-commit hook rejects the commit, capture its output verbatim in `Failure:` and stop; do not retry, amend, bypass with `--no-verify`, or make a follow-up commit.
6. Push.
   Run `git push` to the current branch's upstream, or `git push -u origin HEAD` when the branch has none.
   If the push fails (auth, conflict, hook), do not retry; capture the error verbatim in your report and stop.
7. Skip `/init`: it is too heavy per batch; the user runs it manually after the goal converges.
8. Pipe the report through `validate-report.py --test-cmd "<command>"` with the picked command, the last step before you send it, and repair until it exits 0.
   Emit the `Finalize-Report` block.
