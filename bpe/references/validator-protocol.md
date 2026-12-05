# Validator protocol

The contract between `bpe:goal` (orchestrator), `bpe:validator` (QA agent), and `bpe:step-executor` modes (`implement`, `fix`, `finalize`). Anyone changing one of those three must read this file first.

Executor-specific detail (mode-by-mode invariants, report field semantics, orchestrator verification steps) lives in the parallel file `references/step-executor-protocol.md`. This file owns the shared state machine and the validator's findings schema; that one owns the executor's dispatch shape.

## Roles

1. `bpe:goal` (orchestrator). Owns the per-batch state machine.
   Reads the per-section Tools block from `plan.md`.
   Dispatches the executor and the validator(s) in the right order.
   Enforces the iteration cap.
   Never commits, never edits files.
2. `bpe:step-executor` (worker). Three modes: `implement` (TDD, no commit), `fix` (apply validator findings, no commit), `finalize` (session summary, commit, push). Owns the commit transaction in `finalize` only.
3. `bpe:validator` (QA). Read-only review of the uncommitted diff against MCPs and skills passed in by the orchestrator, and against the spec's fences (see "Spec fences" below). Emits a structured findings block. Never edits, never commits, never dispatches other agents.
4. `bpe:final-validator` (end-of-run QA). Same read-only shape as `bpe:validator`, dispatched once after the last todo item finalizes, over the whole branch diff (see "Final Sweep"). Never edits, never commits, never dispatches other agents.

## Per-batch dispatch flow

For each batch (a batch of one is a step) the orchestrator runs this state machine.
A batch is the consecutive unchecked `todo.md` steps that share one batch name (see "Batch Line").
Sequential dispatches only; never parallel.

```
1. Dispatch step-executor (mode=implement) for the batch's steps
     => TDD; leaves work uncommitted; returns "ready for validation"

2. Read the current section's Tools block (or legacy "Validator consults:") in plan.md.
     If it is "none" => skip to step 6.

3. iter = 1

4. Dispatch validator(s) cold, with the section's MCP and skill lists.
     The validator reviews the batch's whole diff (git diff HEAD) against the section's Tools block.
     The validator also reads spec.md's fences itself; nothing is passed for that.
     Validator returns a findings block per the schema below.
     Orchestrator runs scripts/validate-findings.py on each block.
     A structurally malformed block (exit 1) is a hard failure: stop the loop.
     Exit 3 (length caps only) goes back to the validator to shorten, as the next turn's one dispatch; see Per Turn step 5.
     On iter >= 2 the dispatch also carries Previous findings and Fix delta (see "Validator passes").

5. Inspect aggregated verdict:
     - verdict == "clean" or only "info" findings => go to step 6.
     - verdict in {"block", "warn"}:
         - if the iteration cap stops the batch (see "Iteration cap"): stop the loop, surface unresolved findings as Failure.
         - else: send mode=fix with the findings to the implement agent (SendMessage); iter += 1; go to step 4.

6. Send mode=finalize to the implement agent (SendMessage)
     => Final test run, session summary, commit message, single commit, push.
```

Steps 5 and 6 continue the warm implement agent, which still holds the batch's context.
A continuation falls back to a cold dispatch in the same mode on any of three triggers: a SendMessage error, a missing report block, or a continuation `Failure: context exhausted`.
The tree carries the work, so nothing is lost and the tree is not reset.
A cold dispatch that returns any `Failure:` follows the normal Failure rules.

## Orchestrator Playbook

The orchestrator reads this section at the start of every turn.
goal.md carries only the condition, the read instruction, and the hard rules, so this section is the procedure.

### Per Turn

1. `git rev-parse --abbrev-ref HEAD`; abort if main/master: echo the RESUME block and STOP.
2. INTERRUPTION CHECK: last cold Agent dispatch (including a cold fallback) ended with no report block (limit pause, crash, kill)?
   Exception: if the report-less dispatch was a validator, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py compare` first; on `same`, dispatch the validator again alone, with no reset and the same iter.
   Otherwise the tree is untrusted: `git reset --hard && git clean -fd`; reset iter; redo the batch from mode=implement.
   When the reset is denied, run `git stash push -u -m "goal-resume: <batch> <date>"`, say so, and continue; no executor or validator ever touches the stash.
   A SendMessage continuation with no report block is not an interruption; it takes the step 4 cold fallback first, with no reset, because the tree carries the work.
   FRESH-CONTEXT RESET: this context holds no recorded agent id (no implement dispatch for the current batch, and no sweep fix dispatch) and `git status --short` is non-empty at turn start?
   Then the tree belongs to a batch this context did not run, which is what a CHECKPOINT resume after a non-finalize dispatch leaves.
   Reset as above (`git reset --hard && git clean -fd`, uncheck the batch's steps, redo from mode=implement).
   If the reset is denied, run `git stash push -u -m "goal-resume: <batch> <date>"`, say so, and continue; no executor or validator ever touches the stash.
   This never fires mid-batch, because the implement dispatch records its agent id in this context; a clean tree with no agent id is the normal start of a batch.
3. Read first `- [ ]` in todo.md and resolve its batch per "Batch Line" (the steps sharing its batch name).
   None remain => run the final sweep per "Final Sweep" (full and section modes only), then run `<test-cmd>`, echo `git log origin/<branch>..HEAD`, stop.
   In section mode, "none remain" means no `- [ ]` remains under the named section; later sections may still hold unchecked items.
   This also covers the first turn of a resumed run that starts with nothing unchecked, so the sweep is the first dispatch.
4. Execute one state-machine step from this file against the current batch (turn 1 implement, optional turns 2..K validator + fix, final turn finalize).
   Turn 1 dispatches implement for the whole batch with an Agent call and records the returned agent id.
   Fix and finalize turns send to that id with SendMessage (load it first with ToolSearch `select:SendMessage`).
   Fall back to a cold Agent dispatch in the same mode on a SendMessage error, a missing report block, or a continuation `Failure: context exhausted`.
   A cold fallback's returned agent id replaces the recorded one.
   A cold dispatch that returns any `Failure:` follows the normal Failure rules.
   Self-check return: an Implement-Report or Fix-Report whose `Self-check:` line shows a non-zero exit is not accepted yet.
   Before any validator, finalize, or sweep dispatch, send the same mode once to the same agent (SendMessage, cold fallback per above) with a `Self-check return:` line that quotes the `Self-check:` line.
   For a Fix-Report, add the report's `Delta:` to that line.
   The return is that turn's one dispatch; `iter`, the per-pass counts, and the agent id do not change.
   A second report with a non-zero `Self-check:` exit is a Failure: echo the line, echo RESUME, STOP.
   A SendMessage return with no report block takes the cold fallback above; a cold return with no report block is an interruption (step 2).
   The report that finally passes supplies the `Delta:` for the next `Fix delta:`.
   Track per-batch iter, each validator pass's block+warn count, and the executor's agent id; reset all three when a new batch starts.
   The validator's agent id is held only for a cap resend (step 5), never across passes.
5. For a validator dispatch: read the current section's `**Tools:**` block in plan.md (or legacy `**Validator consults:**` line).
   If none or absent, skip validator and dispatch executor mode=finalize next turn.
   Otherwise pass the section name and its Skills, MCPs, and Linters verbatim to bpe:validator with Iteration=iter and Diff source=`git diff HEAD`.
   On iter>=2 also pass `Previous findings:` (the previous pass's validated block) and `Fix delta:` (the `Delta:` value from the latest Fix-Report, unless it is `none`); see "Validator passes".
   After a finalize-red fix (step 7b) the pass before was clean, so `Previous findings:` is the synthesized finalize-test-failure block.
   Pipe its ```findings``` block through `${CLAUDE_PLUGIN_ROOT}/scripts/validate-findings.py`.
   Exit 1 (structure) => Failure (malformed output), stop.
   Exit 3 (length caps only) is not a malformed block, and it does not break the one-dispatch-per-turn rule: the cap resend is the next turn's one dispatch.
   Record the validator's agent id from the dispatch that returned the block, and send the cap errors to it with SendMessage, asking it to shorten the named fields and run the script again until it exits 0.
   The resend belongs to the same pass: `iter` does not change, and no new snapshot is taken.
   Pipe the reply's block through the script as above.
   On a SendMessage error or a reply with no block, redispatch the validator cold with the same `iter` and the same fields, and its new block replaces the long one.
   The cold redispatch takes no new snapshot either: the pass's one snapshot stays, so `compare` covers every validator run of the pass.
   A second exit 3 on the resent block, or on the cold redispatch's block, is a Failure: echo the cap errors, echo RESUME, STOP.
   The recorded validator id is dropped when the pass's block validates (exit 0), and the final sweep follows the same path with its validator.
   Tree check: before the dispatch run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py snapshot`, and after the report that passes the script (exit 0) run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py compare`.
   Only the validator runs between the two, because the loop makes one dispatch per turn.
   Exit 0: continue.
   Exit 1 (no snapshot recorded, or a git error): Failure, echo the stderr message, echo RESUME, STOP.
   `untracked-only`: the findings stand, and the next executor dispatch (fix or finalize) starts with a `Delete:` line listing the paths, which the executor removes before any other work.
   `batch-files`: the pass is void; send mode=fix with a `Restore:` line carrying the paths and the recorded tree id and no findings block, and the executor runs `git restore --source=<recorded tree> --worktree -- <paths>`.
   Then dispatch the validator again once, with the same iter; its block+warn count replaces the voided pass's count.
   `repo-state`, or a second violation in the same batch: Failure, echo the listed paths, echo RESUME, STOP.
6. Verdict handling: clean OR only info => record a count of 0 for this pass; next turn dispatches finalize (carry info findings into the finalize prompt as "Info findings: <list>").
   block/warn => record this pass's block+warn count, then apply "Iteration cap".
   Under the cap (iter<3; or iter is 3 or 4 and the count is strictly lower than the previous pass's) => next turn sends mode=fix with the validated findings block to the implement agent (SendMessage, cold fallback per step 4); iter+=1.
   At the cap (iter is 3 or 4 with no drop in the count; or iter==5) => Failure, echo unresolved findings, echo RESUME, STOP.
7. For a finalize dispatch return: parse the Finalize-Report.
   VERIFY against the reported SHA (NOT HEAD; HEAD is unreliable if anything raced):
   a. git rev-parse HEAD must equal Commit-sha.
   b. `git show --stat --name-only <sha> | grep -E '^\.ai-sessions/session-.*\.md$'` must be non-empty.
   c. Tests field must indicate exit 0.
   d. Every step of the batch has a `TodoDelta:` line and is checked off in todo.md.
      A `Step: sweep` finalize skips this check (see "Final Sweep").
   Any check fails => echo "BPE rule violation: <details>", echo RESUME, STOP.
7b. Finalize Failure with test output and iter<3 (a continuation `Failure: context exhausted` is not this case; it takes the step 4 cold fallback): build a finalize-test-failure block (see "Finalize-red recovery"), validate, dispatch mode=fix (iter+=1), resume.
   iter>=3 or non-test failure => RESUME, STOP.
8. Echo `git log -1 --format="%h %s"` and `git status --short`.
9. Checkpoint read: apply "### Checkpoint" to the latest `Context:` reading.
   Under the thresholds, or no reading: YOUR TURN ENDS.
   At a threshold: echo the CHECKPOINT block and STOP, without dispatching.

### Checkpoint

The `context-check` hook (`hooks/context-check.md`) injects a `Context: NN% of <window>` line after every `Agent` or `SendMessage` call, so warm fix and finalize continuations produce a reading too.
After each dispatch, read the latest such line.
Checkpoint when either holds:

- NN >= 90 after a verified finalize (playbook step 7 passed).
- NN >= 95 after any dispatch (implement, fix, validator, finalize, or sweep).

To checkpoint, echo a block that starts `CHECKPOINT:` and holds the reading, the last commit (`git log -1 --format="%h %s"`), and the two commands to run next:

```text
CHECKPOINT: Context: NN% of <window>. Last commit: <sha> <subject>.
Run /clear, then /goal @goal.md.
```

Then STOP: no dispatch, and no RESUME block, because a checkpoint is a pause and not a failure.
Unlike a plain YOUR TURN ENDS, a STOP means the loop does not continue until the user runs the two commands.
A finalize that failed verification is a RESUME stop, not a checkpoint; the 95 percent rule applies only after the playbook steps for that dispatch have passed.
No reading (hook absent, failed open, or no `Context:` line yet) means no checkpoint.
The reading covers the context up to the request that issued the call and excludes the returned report, and it can lag a further dispatch when Agent calls return asynchronously; the 5-point gap between the thresholds absorbs that.

Resume is the existing path: `/clear`, then `/goal @goal.md`, which starts at the first `- [ ]`.
`/clear` drops the recorded agent id, the per-batch iter, and the dispatch count, so the resume starts the current batch cold from `mode=implement`.
A checkpoint at 95 percent after a non-finalize dispatch leaves a dirty tree.
The fresh context holds no agent id, so the FRESH-CONTEXT RESET in Per Turn step 2 fires on that observable state (no agent id, non-empty `git status --short`), and nothing half-applied survives.
A checkpoint during the final sweep after a sweep fix pass leaves the fixes uncommitted; the same reset drops them and the sweep reruns from iteration 1.
A checkpoint after a verified finalize leaves a clean tree and loses nothing.
After the last todo item, a checkpoint resumes into the final sweep, because no `- [ ]` remains (Per Turn step 3).
The 50-completion cap counts completions in the current context; a resume restarts the count.
CHECKPOINT is the one stop that is not a Failure, so the "any stop echoes RESUME" habit does not apply to it.

On long arcs or tight credits, a checkpoint at a commit boundary loses nothing, so prefer resuming fresh over pushing past 90.

### RESUME

- Read the Failure or rule-violation reason above.
- Fix root cause (code, hook, plan.md).
- Clean tree: `git commit -S -F commit-msg.md` if commit failed; `git reset --hard && git clean -fd` if partial.
- Mark todo.md `[x]` for any step you completed manually.
- Commit manual work and any plan.md or plugin-file edits first, or discard them on purpose: a fresh `/goal @goal.md` treats any dirty tree as an interrupted batch and resets it.
- Re-run: `/goal @goal.md` (picks up from first `- [ ]`).
- The stop is meant to be accepted by the clause that goal.md appends to the condition (untested as of 0.7.5): the goal is also met when the last message ends with a CHECKPOINT: or RESUME block, and `/goal @goal.md` resumes.
  If the stop hook re-prompts after such a stop, re-echo the same block and stop again with no dispatch.

### Hard Rules

- SEQUENTIAL dispatches only.
- Never /clear or /compact except on CHECKPOINT (the user runs `/clear` after the block; the orchestrator itself never does).
- On CHECKPOINT, echo the block and STOP.
- Never commit on the subagent's behalf, even on Failure.
- Stop after 50 successful step completions with "dispatch cap reached", then echo the RESUME block.

## Interrupted dispatches (usage limits, crashes)

A cold Agent dispatch (including a cold fallback) that ends without its report block (`Implement-Report`, `Fix-Report`, `Finalize-Report`, or a ```findings``` block) was interrupted: a usage-limit pause, a crash, or a killed subagent.
The tree it leaves behind is untrusted; a half-applied edit is worse than no edit, because the next dispatch builds on it without knowing it is partial.
A SendMessage continuation with no report block is not an interruption; it takes the cold fallback in the same mode first, with no reset.
A dirty tree with no agent id recorded in the current context is treated as an interrupted dispatch and reset, because it is what a CHECKPOINT resume leaves behind (see "### Checkpoint").
A validator dispatch with no report block, when `goal-state.py compare` reports `same`, is dispatched again alone with the same iter; the batch is not reset, because the validator changes nothing the compare cannot see (Per Turn step 2).

Recovery, run by the orchestrator at the start of the next turn, before anything else:

1. `git reset --hard && git clean -fd`.
   This drops all uncommitted work, tracked and untracked, back to the last commit.
   If auto mode denies the reset, run `git stash push -u -m "goal-resume: <batch> <date>"` instead, say so, and continue; no executor or validator ever touches the stash.
   It is safe when the tree started the run clean (`/bpe:goal` pre-flight refuses a dirty tree) and the user committed any manual work before re-running.
   A `/goal @goal.md` re-run skips pre-flight, so the user-facing rule is commit first or discard on purpose; in a fresh context any uncommitted work is taken to belong to the interrupted batch.
   The batch's base commit is HEAD until finalize, so the reset drops the whole batch.
   Uncheck the batch's steps in `todo.md`.
2. Reset the per-batch `iter` counter and the per-pass finding counts, and drop the recorded agent id.
3. Redo the current batch from `mode=implement`, regardless of how far the state machine had progressed.
   Validator findings from before the interruption are stale; do not carry them forward.

The commit is the only durable unit. Anything short of a verified finalize commit is disposable and gets rebuilt from the plan.

## Stops

Every path that ends a batch or a run, and who acts next.

| Trigger | Retry | What the Owner Does |
|---|---|---|
| The iteration cap stops a batch (see "Iteration cap") | none | Read the unresolved findings in the Failure block, fix the code or the plan's Tools block, then resume with `/goal @goal.md`. |
| A tree-check violation around a validator dispatch (`repo-state`, or a second violation in the batch) | the repair in Per Turn step 5, once | Read the paths `goal-state.py compare` listed, undo what changed them, then resume. |
| `goal-state.py compare` exits 1 (no snapshot, or a git error) | none | Read the stderr message, fix the snapshot or git error, then resume. |
| A findings block fails `validate-findings.py` with a structural error (exit 1) | none | Read the validator's output, fix the validator prompt or the plan's Tools block, then resume. |
| A findings block still exits 3 (length caps) after the resend or the cold redispatch (Per Turn step 5) | one resend, or one cold redispatch if the resend errors or returns no block | Read the cap errors in the Failure block, fix the validator prompt so it shortens before returning, then resume. |
| The validator returns `Failure:` | none | Read the reason (often an unavailable tool), correct the plan or the environment, then resume. |
| A second report with a non-zero `Self-check:` exit (Per Turn step 4) | one Self-check return | Read the quoted `Self-check:` line, fix the failing linter or Verify command or the plan's Linters entry, clean the tree per "### RESUME", then resume. |
| The executor returns `Failure:` in implement or fix | none | Read the reason, fix the root cause, clean the tree per "### RESUME", then resume. |
| A finalize `Failure:` that is not a test failure (commit hook, push, missing summary) | none | Fix the hook, auth, or upstream; commit or push the finished work by hand, check off the todo items, then resume. |
| A failed finalize verification (playbook step 7) | none | Read the `BPE rule violation:` details, repair the commit or the todo state, then resume. |
| A finalize test failure at `iter` 3 or more (playbook step 7b) | none | Read the failing test output, fix the code or the test, commit by hand if needed, then resume. |
| The final sweep's iteration cap | none | Read the unresolved findings in the Failure block, fix them, then resume. |
| The 50-completion cap | none | Resume with `/goal @goal.md` to start a fresh count. |
| CHECKPOINT (a pause, not a failure) | none | Run `/clear`, then `/goal @goal.md`. |
| A denied reset (not a stop: the run continues) | one stash fallback (`git stash push -u`) | Read the stash entry named `goal-resume: <batch> <date>`, drop or apply it on purpose. |
| The branch is `main` or `master` | none | Switch to a feature branch, then resume. |

Every failure and checkpoint stop ends the message with its CHECKPOINT: or RESUME block, and nothing follows the block.
Normal completion (no `- [ ]` left, sweep clean) is not a stop in this table: it echoes `git log origin/<branch>..HEAD` and ends.

## Iteration cap

`iter` counts validator passes on a batch, starting at 1.
A fix round follows each pass that reports `block` or `warn`, until the cap stops the batch.
The cap exists to stop a loop that is making no progress, so it weighs whether the findings are shrinking as well as how many passes have run.

- Base cap: 3 passes.
  A pass with `iter` under 3 that reports `block` or `warn` always gets a fix round.
- Convergence extension: a pass with `iter` of 3 or 4 that reports `block` or `warn` gets one more fix round only when its count of `block` and `warn` findings is strictly lower than the previous pass's count.
- Ceiling: 5 passes.
  A `block` or `warn` at pass 5 stops the batch whatever the counts.

The orchestrator records each pass's count of `block` plus `warn` findings beside `iter` to apply the rule; `info` findings are never counted.
A clean or info-only pass records 0.
A synthesized finalize-test-failure block is not a validator pass and records no count.
So a pass with `iter` of 3 or 4 that follows a finalize-red fix compares against the 0 of the clean pass before it, and any `block` or `warn` there stops the batch.
Counts of 7, 2, 1 extend to a fourth pass.
Counts of 1, 1, 2 stop at the third.

When the cap stops the batch, the orchestrator surfaces the unresolved findings as a `Failure:` block to the `/goal` evaluator and echoes RESUME.
The user resolves manually.

`info` findings never trigger a fix loop.
They land in the final commit message body: the orchestrator carries them into the finalize dispatch prompt as an `Info findings:` block (a cold finalize dispatch is a fresh context and cannot read earlier validator output; a warm continuation keeps its context, but the block is still passed so the commit body does not depend on it), and the executor appends them to the commit message.

## Validator passes

Every pass reports every `block` and `warn` finding the validator can find.
A finding held back for a later pass costs a full fix round and one of the batch's few passes.

A pass with `iter` of 2 or more is a re-check, and its dispatch carries two extra fields:

- `Previous findings:` the validated findings block from the pass before.
- `Fix delta:` the `Delta:` value from the latest Fix-Report, written `<base>..<head>`.
  The two values are tree ids, and `git diff <base> <head>` shows exactly what that fix pass changed, untracked files included.
  The field is left out when the report says `Delta: none`.

After a finalize-red fix, the validator pass before it was clean, so `Previous findings:` holds the synthesized `finalize-test-failure` block.
The validator may rerun the failing test under the probe rules in "## Probes and the Scratch Copy" to confirm the finding is resolved; the executor's finalize run stays the gate.

The validator is still cold and still reviews the whole diff.
The two fields order its work: confirm that each earlier `block` and `warn` is resolved, read the fix delta for side effects of the fix, then review the rest.
A fix adds new text and new rules, and a rule added by a fix can contradict a contract elsewhere; the delta puts those lines in front of the reviewer.

## Probes and the Scratch Copy

A validator may run the code it reviews: entry points, CLIs, single tests, and scratch scripts against inputs it writes.
The verification command at finalize stays the executor's gate; a probe adds evidence and does not replace it.

The ban, for both validators:

- No `Edit` or `Write`, and no dispatching agents.
- No git command that changes HEAD, a ref, the real index, the stash, or the working tree.
- Allowed git: any command that changes none of HEAD, refs, the real index, the stash, or the working tree, such as `diff`, `status`, `log`, `show`, `blame`, `merge-base`, `rev-parse`, and `ls-files`, plus the temporary-index commands below, plus `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree`.

The temporary-index commands, with `<probes>` the validator's probes directory:

```bash
cp "$(git rev-parse --git-dir)/index" <probes>/index
GIT_INDEX_FILE=<probes>/index git add -A
GIT_INDEX_FILE=<probes>/index git write-tree
GIT_INDEX_FILE=<probes>/index git checkout-index -a --prefix=<probes>/tree/
```

Probe rules:

- Every file the validator writes lives in its probes directory, made with `mktemp -d` outside the repo.
- The working directory is the repo root only when the code needs it.
- Set `PYTHONDONTWRITEBYTECODE=1` and pass `-p no:cacheprovider` to pytest; use the equivalent for other tools.
- Never install into the project environment.
- No network unless the section's Tools block allows it.
- A trial fix is made only in `<probes>/tree/`, exported as above. There is no `git worktree`.
- At its start the validator records `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree` and reports that id as the top-level `tree` and its probes directory as `probes_dir`.

## Finalize-red recovery

A `mode=finalize` dispatch runs the test suite one final time before it commits.
When that run goes red, the executor returns a `Failure:` block carrying the failing test output instead of a `Finalize-Report`.
The orchestrator, not the validator, recovers from it, because the finalize run is the executor's gate and the validator's probes do not replace it.

The orchestrator synthesizes a findings block holding a single finding:

- `severity: block`
- `rule: finalize-test-failure`
- `message`: the failing test output trimmed to the failing assertion and the test name.
- `file`: the failing test file when the output names one, else the plan section name.

The orchestrator builds the block, pipes it through `scripts/validate-findings.py` (on exit 3 the orchestrator shortens `message` itself and runs the script again, since no validator exists to resend to), sends `step-executor mode=fix` with it to the implement agent (SendMessage, cold fallback per playbook step 4), and then continues the normal validator -> finalize path.
The finalize red consumes one fix-loop iteration.
It gets a fix round only under the base cap; the convergence extension does not apply, because the validator pass before a finalize was clean.
Halt the loop with RESUME when `iter` is 3 or more, or when the finalize `Failure:` is not a test failure (a commit rejection, a push rejection, or a missing session summary); those cases halt immediately.
A continuation `Failure: context exhausted` is neither case; it takes the playbook step 4 cold fallback.

## Final Sweep

The final sweep is one whole-branch review at the end of the run.
It runs after the last todo item finalizes, in full and section modes, and never in step mode.
In full mode the last item is the last `- [ ]` in todo.md; in section mode it is the last `- [ ]` under the named section, even when later sections still hold unchecked items.
Per-batch review sees one batch's diff; the sweep catches what only shows across batches.

Dispatch `bpe:final-validator` cold with these fields:

- `Diff source:` `git diff $(git merge-base main HEAD)` (branch base against the working tree, so uncommitted fixes from a sweep `mode=fix` pass are visible), plus `git status --short` for untracked files, with `--name-only` for the fence checks.
- `Iteration:` the sweep's own counter, starting at 1.
- `Section:` `all`.

The sweep runs even when every section declared `Tools: none`.
Pipe its findings block through `scripts/validate-findings.py`; exit 1 is a Failure, as for any validator, and exit 3 (length caps only) goes back to the same sweep validator to shorten, as in Per Turn step 5.

Verdict handling:

- Clean, or only `info`: no fix pass.
  With no fixes made, there is no sweep commit.
- `block` or `warn` under the cap: dispatch `step-executor` with `mode=fix` and the validated findings.
  The dispatch is cold, because no warm agent spans the whole branch.
  A sweep fix's Fix-Report follows the Self-check return rule of Per Turn step 4, and the return is a cold dispatch too.
  Then dispatch `bpe:final-validator` again with the iteration incremented and the re-check fields (`Previous findings:` and `Fix delta:`; see "Validator passes").
- Clean after one or more fix passes: dispatch one `mode=finalize` with `Step: sweep`.
  The subject is "Apply final sweep fixes" and `TodoDelta` is `none`.
  Carry any `info` findings into that dispatch as an `Info findings:` block.
  The orchestrator verifies that commit with playbook checks 7a to 7c.
  Check 7d is skipped, because the sweep checks off no todo items.
- `block` or `warn` at the cap: Failure with the unresolved findings, then RESUME.

The sweep follows the same rule as a batch (see "Iteration cap"), with its own `iter` and its own per-pass counts.

The first sweep `mode=fix` dispatch starts on a clean tree, because every batch is already committed.
That is the one exception to the dirty-at-start fix contract; the dispatch still ends dirty.

## Severity guidance

Severity follows three things: the evidence, who can reach the defect, and who consumes the file.

- **Behavior** is run-time output and any file an agent or a program loads and acts on: code, a skill, an agent prompt, a reference a skill reads, a template, a config.
- **Written** is what only a maintainer reads: comments, internal names, maintainer docs, test style.
- In a repo like this one, most of the text is behavior.

The levels:

- `block`: behavior is wrong, the validator can show it, and a user or a producer the spec or the plan names can trigger it. Triggers a fix loop.
  - Showing it means a command and its output in `evidence`, or static evidence: a `grep` or `diff` proving two loaded files state one rule differently, or that a procedure runs a command its own allowed tools do not cover.
  - A broken spec fence takes the severity the "Spec fences" table gives it: `block` for the mechanical checks, contract violations, and non-goals, `warn` for pattern or style rules and deferred items.
  - A cited rule whose violation changes run-time behavior and cannot be staged in scratch (a race, an injection path) is a `block` with `evidence.consequence` stating the consequence.
- `warn`: something written is wrong while behavior is right, or a declared skill, MCP, or linter rule is broken without a behavior change. Triggers a fix loop.
- `info`: shown but not reachable by anyone the spec or plan names; outside what the step promised; a suspicion the validator could not show; or a preference. Does not trigger a fix loop.
  A suspicion may ask for a test of the named case as a follow-up.
  Use `info` sparingly; the commit-message log is not a notebook.

The rule is symmetrical: a finding whose evidence shows wrong, reachable behavior is never graded below `block`.
The project supplies the specifics, and the plugin ships no catalog of defect types.

The verdict at the top of a findings block summarizes the worst severity present: `block` if any finding is block, `warn` if any finding is warn and none are block, `clean` if no findings or only info. `scripts/validate-findings.py` enforces this consistency.

## Class Findings

The reviewer owns the enumeration of a class; the executor does not sweep for it.
When one rule applies at more than one site, the validator reports one finding, not one per site, with `scope: class` and the complete site list:

- `sites`: every site, as a list of strings, when the validator can list them all.
- `sites_command`: a command that prints the sites, when a list would be long or the sites move with the fix.
  A class finding carries `sites` or `sites_command`; the schema script enforces it.
- `suggested_fix` names a guard: a test that enumerates the sites, or a linter rule.
  Where nothing mechanical can enumerate them, as with prose and layout, it says "no mechanical guard fits".

The executor fixes the listed sites, adds the guard when the finding names one, and does not look for sites beyond the list (step-executor-protocol.md, "Fix Detail").

The next pass (a re-check, see "Validator passes") confirms a class finding with two checks:

1. Rerun `sites_command`, or re-check each of `sites`, and compare the result with the executor's `Sites:`.
   A site that is still wrong, or a new one the rerun prints, is reported under the same `rule`.
2. Read the guard against the sites list.
   A guard that does not cover the listed sites fails confirm, and so does one that asserts a constant or compares a value with itself.
   When the finding said "no mechanical guard fits", skip this check.

A class finding that fails confirm counts in the pass's block and warn count like any other finding.

## Findings schema (canonical)

The validator emits one JSON object. Top-level keys:

| Key | Type | Required | Notes |
|---|---|---|---|
| `validator` | string | yes | Agent identifier, conventionally `"bpe:validator"`. |
| `verdict` | string | yes | One of `"block"`, `"warn"`, `"clean"`. Consistency-checked against findings. |
| `iter` | integer (>=1) | yes | The fix-loop iteration this report belongs to. Starts at 1. |
| `findings` | list | yes | Zero or more finding objects. |
| `notes` | string | no | Free-form orchestrator-facing context. At most 80 words. |
| `batch` | string | no | The batch name from the dispatch prompt. |
| `tree` | string | no | A 40 or 64 character lowercase hex tree id: the tree the pass reviewed. |
| `probes_dir` | string | no | Absolute path of the validator's probes directory. |

Each finding object:

| Key | Type | Required | Notes |
|---|---|---|---|
| `severity` | string | yes | One of `"block"`, `"warn"`, `"info"`. |
| `file` | string | yes | Repo-relative path the finding applies to. A plan section name instead for `mcp-unavailable` findings, and for `finalize-test-failure` findings when the failing output names no test file. |
| `message` | string | yes | One-line description of the finding. At most 240 characters. |
| `line` | integer (>=1) | no | Specific line number when known. |
| `rule` | string | no | Short rule identifier like `"temporal.non-determinism"`. |
| `suggested_fix` | string | no | Concrete fix the executor can apply. |
| `reference` | string | no | URL or section pointer the user can follow. |
| `evidence` | object | block: yes (see below) | Either `{command, expect, observed}` (all strings, at most 300, 240, and 400 characters) or `{consequence}` (a string, at most 240 characters). |
| `scope` | string | no | `instance` (the default) or `class`. |
| `sites` | list of strings | class only | Every site of a class finding, complete. A class finding needs `sites` or `sites_command`; an instance finding carries neither. |
| `sites_command` | string | class only | A command that prints the sites. |
| `patch_path` | string | no | Absolute path of a trial patch in the probes directory. Comes with `patch_sha256`. |
| `patch_sha256` | string | no | 64 lowercase hex characters: the digest of the patch file. Comes with `patch_path`. |

A `block` finding carries `evidence`: the command that was run, what was expected, and what was observed.
`{consequence}` is the form for a cited rule whose violation cannot be staged.
A linter finding carries evidence like any other: the linter command and the hit.
These rules are exempt: any `rule` starting `spec.` (the fence rules in "Spec fences"), `finalize-test-failure`, and `mcp-unavailable`.
`iter` is the pass number; there is no separate `round` key.

`scripts/validate-findings.py` enforces the caps.
Detail beyond a cap belongs in `suggested_fix` or `reference`, not in `message`, `notes`, or `evidence`.
The script exits 0 for a good block, 1 for a structural problem, and 3 when only length caps are exceeded.
On exit 3 it lists every cap violation on stderr and prints nothing to stdout.

### Example

```json
{
  "validator": "bpe:validator",
  "verdict": "block",
  "iter": 1,
  "batch": "schema",
  "findings": [
    {
      "severity": "block",
      "file": "workflows/order.py",
      "line": 42,
      "rule": "temporal.non-determinism",
      "message": "Direct datetime.now() call inside a workflow",
      "evidence": {
        "command": "uv run pytest tests/test_order.py -k replay",
        "expect": "replay passes",
        "observed": "NondeterminismError on replay of the first timer"
      },
      "suggested_fix": "Replace datetime.now() with workflow.now()",
      "reference": "https://docs.temporal.io/workflows#determinism"
    },
    {
      "severity": "warn",
      "file": "workflows/order.py",
      "rule": "python.absolute-imports",
      "message": "Relative import in a module under review",
      "scope": "class",
      "sites_command": "grep -rn '^from \\.' workflows/",
      "suggested_fix": "Use absolute imports; add a ruff rule that bans relative imports"
    }
  ],
  "notes": "Consulted: temporal-docs MCP, temporal:temporal-developer skill"
}
```

The agent returns the block inside a fenced block tagged `findings`, with nothing after it:

````
```findings
{ ...the block above... }
```
````

A clean diff returns an empty findings list and `"verdict": "clean"`:

```json
{
  "validator": "bpe:validator",
  "verdict": "clean",
  "iter": 1,
  "findings": [],
  "notes": "Consulted: temporal-docs MCP, temporal:temporal-developer skill"
}
```

If the validator itself failed (could not obtain the diff, schema check failed twice, MCP and skill loading all failed), it returns this block instead:

```
Validator-Failure: <one-line root cause>
Action:            <what was tried, what is needed next>
```

## Linter-sourced findings

Findings the validator produces by running a declared linter use the same JSON schema as skill- and MCP-sourced findings; there is no linter-specific shape, and all sources land in the same findings block.
The `rule` field carries the linter check ID (e.g., `vale.OverusedPhrases`, `ansible-lint.no-changed-when`).
Severity follows "Severity guidance", not the linter's own level: a linter hit is `warn` unless its output shows wrong, reachable behavior, and then it is `block` with the linter command and the hit as `evidence`.
The parsing and mapping procedure is step 5 of `agents/validator.md` (Run declared linters) and the "Linter Output Mapping" subsection of "Validator Agent Detail (Moved from the Agent)" below.
Linters are declared per section or per step in plan.md; see the "Tools block" section below for the declaration format.
A linter that fails to run (not installed, config missing) is recorded in the block's `notes`, not emitted as a finding.

## MCP-unavailable findings

When a declared MCP cannot be loaded, the validator emits an `info` finding with `rule: mcp-unavailable` so the orchestrator carries it into the finalize commit body as an `Info findings:` entry rather than leaving it only in free-text `notes`.
The `message` names the MCP that could not load and the reason when known; `file` is the plan section name, or `plan.md` when the section is unknown.
The validator still records the failure in `notes` and continues consulting the rest of the declared tools.
The finding is `info`, so it never causes a fix round the executor cannot satisfy; the fix is usually a `plan.md` Tools-block correction, or confirming the MCP is configured in the session.

## Auto-discovery fallback

The orchestrator always passes explicit MCP and skill lists. If the validator is dispatched without lists (ad-hoc human use), it falls back to:

1. Use `ToolSearch` to list available MCP servers.
2. Read available skills from the session reminder list.
3. Single judgment pass: given the diff and the candidate tools, pick at most three that apply.
4. Consult only those.

The fallback path is for human debugging, not the automated loop. The validator's `notes` field should record which tools were consulted, regardless of how they were chosen.

## Tools block

Plan sections declare their tooling in a `**Tools:**` block immediately under the section heading:

```markdown
**Tools:**
- Skills: temporal:temporal-developer
- MCPs: mcp__temporal-docs__search_temporal_knowledge_sources
- Linters: ruff check --output-format=json
```

Three sub-fields, each comma-separated:

- `Skills`: skill identifiers. The executor invokes them while working; the validator consults them when reviewing the diff.
- `MCPs`: MCP tool or server names. Same dual use as Skills.
- `Linters`: shell commands. The executor runs them in its self-check before each `implement` and `fix` report, and the validator runs them verbatim against the working tree in review.

A `**Tools:**` block per section shadows the project-wide default (the `## Available tooling` list in spec.md).
A `**Tools:**` block per step, placed immediately under the step's `### Step X:` heading, shadows the section default further: that step resolves against its own block alone.
A literal `**Tools:** none` disables validator dispatch for every step in that section.

### Transitional read of legacy plans

Plans written before 0.6.0 declare `**Validator consults:**` instead of `**Tools:**`.
`/bpe:goal` refuses such a plan (`check-artifacts.py` exits 1), so the loop never runs one.
Outside `/bpe:goal`, the validator honors the legacy block name: treat it as a Tools block declaring Skills and MCPs with an empty Linters list.
New plans emit `**Tools:**` only.

## Batch Line

A plan section declares its batch in a `**Batch:** <name>` line, placed after the section's Tools block.
`<name>` is kebab-case and unique in the plan.
The literal `**Batch:** single` keeps the per-step loop for that section.
A batch's steps are the consecutive todo.md steps that share one batch name.

To split a section into several batches, name them `<name>-a`, `<name>-b`, and so on.
Put each name on a per-step `**Batch:**` line placed under the `### Step` heading.
A per-step line shadows the section line.

A plan with no Batch lines (written before 0.7.3) is refused by `/bpe:goal` (`check-artifacts.py` exits 1); add `**Batch:** single` to each section to keep the per-step loop.

## Tool-list propagation

`bpe:brainstorm` enumerates available MCPs and skills, asks the user which apply to the project, and writes them to `spec.md` under `## Available tooling`. `bpe:plan` propagates that list per-section under `**Tools:**` (legacy plans: `**Validator consults:**`, per the transitional read above). `bpe:goal` reads the per-section block when dispatching the validator for a step in that section.

## Spec fences

spec.md carries three fences that hold across every phase, defined in `references/session-management.md`: `## Invariants` (rules, some of them checkable), `## Non-goals` (never), and the `**Deferred:**` list under `## Roadmap / phase log` (not now).
Three layers enforce them.
The plan writer honors them when drafting (`skills/plan/SKILL.md`, "Honor the Spec's Fences").
The executor self-checks the diff against them before reporting ready (`skills/execute-plan/SKILL.md` step 8 interactively; the same check in `mode=implement`, per `step-executor-protocol.md`).
The validator checks them on every dispatch as an independent second look, reading spec.md itself; the orchestrator passes nothing for this.

Checks and the findings they produce:

| Fence | Check | Severity | `rule` |
|---|---|---|---|
| `- deps: frozen` | The diff touches a dependency manifest or lockfile (pyproject.toml, uv.lock, package.json, package-lock.json, Cargo.toml, Cargo.lock, go.mod, go.sum, or equivalents). Mechanical: `git diff HEAD --name-only` plus the untracked paths from `git status --short`. | block | `spec.deps-frozen` |
| `- paths: <glob>[, <glob>]` | A changed file matches none of the globs. Mechanical: `git diff HEAD --name-only` plus the untracked paths from `git status --short`, against the globs. | block | `spec.paths` |
| Any other Invariants bullet | The diff violates the rule as written. Judged, grounded in the bullet's text. | block for a contract violation, warn for a pattern or style rule | `spec.invariant` |
| A `## Non-goals` entry | The diff implements something listed there. Judged. | block | `spec.non-goal` |
| A `**Deferred:**` entry | The diff implements something listed there. Judged. A scope leak, not a bonus: the fix is to remove it, or to promote the item into `## Goals` by a spec change. | warn | `spec.deferred` |

Fence findings use the same schema as every other finding, and their rule ids (`spec.*`) are exempt from the evidence rule.
`message` names the fence text and the offending file; `reference` points at the spec section.
A spec that lacks a section has no fence of that kind; do not invent one.
A section whose Tools block is `none` gets no validator dispatch and relies on the executor's self-check: the plan writer chose that cost trade-off, and the plan itself was drafted inside the fences.

## Hard rules

- Validator never edits files, never commits, never dispatches other agents, and never runs a git command that changes repo state; probes follow "## Probes and the Scratch Copy".
- Executor `mode=fix` is the only mode that may start with a dirty tree (a final sweep fix may also start clean), except for the one `implement` Self-check return.
- Executor `mode=finalize` is the only mode that commits or pushes.
- Orchestrator never commits, never edits, never bypasses the iteration cap.
- All findings blocks pass through `scripts/validate-findings.py` before being acted on.

## Validator Agent Detail (Moved from the Agent)

`agents/validator.md` keeps the invariants, inputs, procedure, and output format, and points here for the paragraphs below.

### Intro and Inputs

Read `${CLAUDE_PLUGIN_ROOT}/references/validator-protocol.md` once at the top of every invocation. It is the source of truth for the findings schema, severity semantics, and the dispatch state machine you live inside.
Read-only means no `Edit`, no `Write`, and no git command that changes repo state (the ban in "## Probes and the Scratch Copy"). `disallowedTools` removes `Write`, `Edit`, and `NotebookEdit` so file edits are impossible; the git rule is enforced by this protocol, since `Bash` cannot be narrowed by a specifier.
Running declared linters and probes is in scope under "## Probes and the Scratch Copy".
The orchestrator parses your final block; anything outside it is noise.
Read the changed files in full with the Read tool; the diff alone misses surrounding context that often matters for domain rules.
`.ai-sessions/implementation-notes.md`: any `## Step N` section corresponds to a documented mid-step deviation from plan.md; treat those as accepted context when evaluating the diff, not as findings to flag. File format is documented in the "implementation-notes.md Format" section of `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`.
The executor's `mode=fix` parses your output; the orchestrator gates the fix loop on your verdict.
Parse the dispatch prompt fields at the top of your turn.
Echo what you parsed in user-facing text so the orchestrator transcript captures it.
Verify your understanding of the schema and "Severity guidance".
The executor's finalize run is the test gate; you verify the diff against domain rules, and you may run the code under the probe rules.
Output is the findings block with no prose preamble and no follow-up offers.

### Linter Output Mapping

For each `Linters:` entry, run the command as a subprocess via Bash against the working tree. Capture stdout and stderr. Parse the output into findings per "Findings schema (canonical)" above:

- severity: `warn` unless the hit shows wrong, reachable behavior, then `block` with the linter command and the hit as `evidence` (see "Severity guidance").
- file: the repo-relative path from the linter's output.
- line: the line number, if the linter emits one.
- rule: the linter check ID (e.g., `vale.OverusedPhrases`, `ansible-lint.no-changed-when`).
- message: the one-line description from the linter.
- reference: the linter config path or a documentation URL, if available.

Emit these findings alongside the skill/MCP-sourced findings in the same block. If a linter fails to run (not installed, config missing), record the failure in `notes` and continue with the remaining linters; a linter that cannot run is not a hard failure.

### Re-Check

When `Previous findings:` is present:

First confirm that each earlier `block` and `warn` is resolved, and report any that is not under the same `rule`.
Confirm a class finding by the two checks in "## Class Findings".
Then read the fix delta (`git diff <base> <head>`, from `Fix delta:`) and review what the fix added or changed with the same care as new work, because a fix can break a rule somewhere else.
Then review the rest of the diff as on a first pass.
The earlier findings tell you what was already seen; they do not limit what you may report.
A `finalize-test-failure` finding in `Previous findings:` came from the orchestrator after a red finalize test run.
To confirm it resolved, rerun the failing test under the probe rules, then read the fix delta and review the diff as usual.

### Thorough Passes

Report every finding in this pass.
Review the whole diff, every step of the batch, before you assemble the block, and report each `block` and `warn` you find.
Do not stop at the first finding, and do not hold one back for a later pass: each extra pass costs a full fix round, and the batch has a small cap on passes.

Walk each new flow end to end.
When the diff adds or changes a procedure, a state machine, a contract, or a protocol, trace it from its trigger to every exit against the rules it touches elsewhere in the repo.
Report each place where two files now state the same rule differently.

Hold the severity bar while you do.
A thorough pass is still a grounded one: a preference with no behavioral consequence is `info` at most, per "Severity guidance" above.

### Anti-patterns

- Do not report style nits the consulted skill or MCP does not actually call out. Grounded findings only.
- Do not break the probe rules: every file you write lives in your probes directory, and no git command changes repo state. See "## Probes and the Scratch Copy".
- Do not emit findings without a `rule` for `block` severity. Block-level findings must name the rule they violate so the user can verify the call.
- Do not stack many `info` findings to look thorough. Info is for noteworthy context, not commentary.
- Do not ration findings across passes.
  One thorough pass costs less than three partial ones, and a finding you saw and held back is the most expensive kind.
- Do not edit the diff. You have no write tools; if you find yourself wanting to, you have misread the protocol.

### What the Orchestrator Does with Your Output

The orchestrator validates your block, reads `verdict`, and either:

- dispatches `step-executor mode=fix` with your findings (verdict `block` or `warn`, under the iteration cap),
- stops with Failure (verdict `block` or `warn`, at the iteration cap: pass 3 or 4 with no drop in the `block` and `warn` count, or pass 5),
- dispatches `step-executor mode=finalize` (verdict `clean`, or only `info` findings present).

This is documented elsewhere in this file ("Iteration cap"). If your understanding of any step in the agent drifts from this file, this file wins.
