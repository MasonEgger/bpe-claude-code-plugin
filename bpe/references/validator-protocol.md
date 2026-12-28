# Validator protocol

The contract between `bpe:goal` (orchestrator), `bpe:validator` (QA agent), and `bpe:step-executor` modes (`implement`, `fix`, `finalize`). Anyone changing one of those three must read this file first.

Executor-specific detail (mode-by-mode invariants, report field semantics, orchestrator verification steps) lives in the parallel file `references/step-executor-protocol.md`. This file owns the shared state machine and the validator's findings schema; that one owns the executor's dispatch shape.

## Roles

1. `bpe:goal` (orchestrator). Owns the per-batch state machine.
   Reads the per-section Tools block from `plan.md`.
   Dispatches the executor and the validator(s) in the right order.
   Runs the rounds in "## Rounds".
   Never commits, never edits files.
2. `bpe:step-executor` (worker). Three modes: `implement` (TDD, no commit), `fix` (apply validator findings, no commit), `finalize` (owner items to the notes file, commit, push). Owns the commit transaction in `finalize` only.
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
     Pass 1 reviews the batch's whole diff (git diff HEAD) against the section's Tools block.
     The validator also reads spec.md's fences itself; nothing is passed for that.
     Validator returns a findings block per the schema below.
     Orchestrator runs scripts/validate-findings.py --batch <name> on each block.
     A structurally malformed block (exit 1) is a hard failure: stop the loop.
     Exit 3 (length caps only) goes back to the validator to shorten, as the next dispatch; see Per Turn step 5.
     Exit 4 (no `tree`, no `batch`, or another batch's) is an untied block: it is dropped and the validator runs again once; see Per Turn step 5.
     On iter >= 2 the dispatch is a confirm and carries the confirm fields (see "Rounds").

5. Inspect aggregated verdict:
     - verdict == "clean" or only "info" findings => go to step 6.
     - verdict in {"block", "warn"}:
         - pass 4 with a `block`: stop the loop, surface it as Failure (see "Rounds"); a `block` at pass 3 gets a simplify round and then pass 4.
         - else: send mode=fix with the findings to the implement agent (SendMessage); at pass 2 or 3 the dispatch may carry a `Simplify:` line (Per Turn step 6), and a round that carries it is never confined and always means iter += 1 and step 4.
           After a `warn` verdict at pass 1 or 2 whose Fix-Report says `Reproduced: none` and `Deferred: none`, and whose dispatch carried no `Simplify:` line, run the delta check.
           A confined delta, a pass-3 warn whose round carried no `Simplify:` line, or a pass-4 warn (reproduced, deferred, or neither), goes to step 6; a `block` verdict at pass 1 to 3, a round that carried `Simplify:`, a reproduced or deferred `warn` at pass 1 or 2, or any other delta means iter += 1 and step 4.

6. Send mode=finalize to the implement agent (SendMessage)
     => Final test run, owner items to the notes file, commit message, single commit, push.
```

Steps 5 and 6 continue the warm implement agent, which still holds the batch's context.
A continuation falls back to a cold dispatch in the same mode on any of three triggers: a SendMessage error, a missing report block, or a continuation `Failure: context exhausted`.
The tree carries the work, so nothing is lost and the tree is not reset.
A cold dispatch that returns any `Failure:` follows the normal Failure rules.

## Orchestrator Playbook

The orchestrator reads this section before its first dispatch, and again whenever the Per Turn steps are no longer in its context (after `/clear` or a compaction).
It follows the section on every turn.
A read on a turn where the section is already in context adds a duplicate copy and nothing else.
goal.md carries only the condition, the read instruction, and the hard rules, so this section is the procedure.

### Per Turn

1. STATE AND BRANCH: on this context's first turn, and after /clear or a compaction, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py show`; exit 3 means HEAD is on main or master: echo the RESUME block and STOP.
   Exit 1 is a Failure: echo the stderr message, echo RESUME, STOP.
   Other turns work from the context's own memory of the state; the executor checks the branch itself before any work and aborts on main or master.
1b. STATE: treat the `show` output as the source of truth for `batch`, `iter`, `executor_id`, `probes_dir`, `class_sites`, `fix_delta`, `deferred`, `dropped`, `simplify_lines`, `reportless_validator`, and `unconfirmed_deltas`; a context that lost its memory starts from this output.
   Start a batch with `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py start-batch <name>`, which writes `iter` as 0, then `set iter=1` before the first validator dispatch.
   Record the executor's agent id and the class sites as they arrive: `set executor_id=<id>` (used for SendMessage only when this context made that dispatch), and `set class_sites=<json list>` from a Fix-Report's `Sites:`.
   `goal-state.py check-block` records each block's `probes_dir`, so the last entry of `probes_dir` is the `Probes dir:` for the next confirm.
2. INTERRUPTION CHECK: last cold Agent dispatch (including a cold fallback) ended with no report block (limit pause, crash, kill)?
   Exception: if the report-less dispatch was a validator, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py compare` first; on `same`, when the state's `reportless_validator` is not the current iter, run `goal-state.py set reportless_validator=<iter>` and dispatch the validator again alone, with no reset and the same iter.
   When `reportless_validator` already equals iter, this is the second validator on the pass to end with no report, and it is a Failure: echo that the validator ended with no report twice on one pass, echo RESUME, STOP (no reset, so the marker survives).
   Sweep case (full and section modes; step mode has no sweep, so there a dirty tree is a batch case), for this check and for the FRESH-CONTEXT RESET below, when the Exception above did not redispatch a validator: the tree is dirty and HEAD's todo.md (`git show HEAD:todo.md`) has no unchecked item in scope, so every batch is committed and the dirty tree is uncommitted final-sweep work.
   However the orchestrator got there (a sweep fix or finalize dispatch with no report, a final-validator dispatch with no report whose `compare` is not `same`, a CHECKPOINT resume, a crash before or during the sweep commit), the one outcome is the Recovery of "## Interrupted dispatches" with `start-batch sweep`, nothing unchecked and no implement: the final sweep reruns from iteration 1 (step 3).
   Sweep dispatches are always cold (the sweep has no warm agent), so a report-less one is an interruption and never a SendMessage fallback.
   A clean tree with nothing unchecked is the normal sweep start, a rerun after a landed sweep commit included: the sweep runs from iteration 1 and commits only what "## Final Sweep" verdict handling says (fixes, info findings not already bullets, or bullets that no longer hold).
   Second exception: if the report-less dispatch was the mode=fix of step 7b (the saved block is the synthesized `finalize-test-failure` block, and the state's `iter` matches its file name), run `goal-state.py compare`; on `same`, resend the mode=fix from the saved block with no reset and no new snapshot, and a `compare` that is not `same` takes the Recovery below like any other batch dispatch.
   Otherwise (a batch) the tree is untrusted: reset it per the Recovery of "## Interrupted dispatches" (`start-batch <name>`, redo the batch from mode=implement).
   A SendMessage continuation with no report block is not an interruption; it takes the step 4 cold fallback first, with no reset, because the tree carries the work.
   A notice that an agent is waiting on its own background work, a completion notice for a report already read, and an unprompted repeat of a report already handled are not interruptions either; see "## Interrupted dispatches" for all three.
   FRESH-CONTEXT RESET: this context made no implement dispatch for the current batch and no sweep fix dispatch (judge by this context's own memory, whatever `executor_id` the state file holds) and `git status --short` is non-empty at turn start?
   Then the tree belongs to work this context did not run, which is what a CHECKPOINT resume after a non-finalize dispatch leaves.
   The sweep case above applies first; for a batch, read the state first: when its `batch` is the first unchecked batch in HEAD's todo.md (`git show HEAD:todo.md`, because the dirty tree already has the batch checked off) and `goal-state.py compare` reports `same`, the tree is the one a validator reviewed.
   Continue from the recorded `iter` with cold dispatches: re-read a validator's saved block for that `iter` once `goal-state.py check-block <file>` exits 0, and carry on from Per Turn step 6; when no saved block exists, or check-block exits non-zero (a block left by an earlier stopped run describes another tree, or names none), dispatch that pass's validator cold.
   The one saved block that skips `check-block` is the synthesized one, below.
   A saved block whose only finding is `finalize-test-failure` is the synthesized block of step 7b: no validator made it and it names no tree, so it is never sent through `check-block` and is never a leftover.
   Re-read it as it is when the state's `iter` matches its file (`findings-<batch>-<iter>.json`) and `compare` reports `same` (the red finalize ran its tests before writing, so a 7b fix stopped before its first edit leaves the reviewed tree, unless a confined fix ran after the snapshot, when `compare` differs and the batch is redone), and resume at step 6 by resending `mode=fix` with it, with no validator dispatch.
   Its pass number is the recorded `iter`, which 7b set before it saved the file: 2 when the red finalize followed pass 1, 3 when it followed pass 2, and 3 in a `Tools: none` batch, which has no snapshot, so `compare` cannot report `same` there and the batch is redone from `mode=implement`.
   A leftover dropped here is not counted by the second-stale rule of step 5, which counts only blocks returned by validators this context dispatched for the pass.
   Otherwise reset per the Recovery of "## Interrupted dispatches" (uncheck the batch's steps, `start-batch <name>`, redo from mode=implement).
   This never fires mid-batch, because this context's own implement dispatch is what it checks for; a clean tree with no dispatch yet is the normal start of a batch.
3. Read first `- [ ]` in todo.md and resolve its batch per "Batch Line" (the steps sharing its batch name).
   None remain => run the final sweep per "Final Sweep" (full and section modes only), then run `<test-cmd>`, close with the `Needs you` list per "### The Needs-You List", echo `git log origin/<branch>..HEAD`, name `/bpe:plan --archive` as the next step after the list, ask nothing, stop.
   In section mode, "none remain" means no `- [ ]` remains under the named section; later sections may still hold unchecked items.
   This also covers the first turn of a resumed run that starts with nothing unchecked, so the sweep is the first dispatch.
4. Execute one state-machine step from this file against the current batch (turn 1 implement, optional turns 2..K validator + fix, final turn finalize).
   Turn 1 dispatches implement for the whole batch with an Agent call and records the returned agent id in the state file.
   Fix and finalize turns send to that id with SendMessage (load it first with ToolSearch `select:SendMessage`).
   Fall back to a cold Agent dispatch in the same mode on a SendMessage error, a missing report block, or a continuation `Failure: context exhausted`.
   A cold fallback's returned agent id replaces the recorded one (`set executor_id=<id>`).
   A cold dispatch that returns any `Failure:` follows the normal Failure rules.
   Every executor dispatch carries `Test: <command>`, the test command from goal.md's `Test:` line, in every mode, warm or cold: a cold fallback, a return, a sweep fix, a sweep finalize, and a finalize-red fix included.
   That line is the full command, and the executor picks the command it runs (`step-executor-protocol.md`, Hard invariants).
   Report check: first apply the fallback triggers above (a missing report block, a continuation `Failure: context exhausted`), which need no script.
   Then, for every report that returns (an Implement-Report, Fix-Report, Finalize-Report, or a `Failure:` block), write it to a `mktemp` file outside the repo.
   Before the `validate-report.py` call, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py test-command --full "<Test: line>"` and pass the line it prints as `--test-cmd`: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate-report.py --test-cmd "<picked command>" <file>`.
   For a Finalize-Report add `--rev <the reported commit SHA>` to the `test-command` call, because the tree is clean after the commit.
   A `Failure:` block needs no pick: pass the `Test:` line.
   A report that ran the quick command on a tree that needs the full one has no recorded run of the full command at that tree, so `validate-report.py` exits 1 and the one `Report return:` below covers it; there is no new send-back kind.
   `test-command` exit 1 (not a git repository, `--rev` does not resolve, or a state file it cannot read) is the orchestrator's own error, a stop with its own row in "## Stops": echo the message, echo RESUME, STOP.
   Exit 0: the report is accepted and the step goes on; the script has checked the fields, the `Self-check:` and `Known-defects:` lines, and the `Tests:` line against the run `goal-state.py run-tests` recorded.
   Exit 1: the report is not accepted yet.
   Send the same mode once to the same agent (SendMessage, cold fallback per above) with a `Report return:` line that quotes the script's stderr.
   For a Fix-Report, the line also quotes the first report's `Delta:`, `Sites:`, `Deferred:`, `Dropped:`, and `Reproduced:`, and the returned report repeats them (`step-executor-protocol.md`, "### Reports From a Return"); this step stores and routes on the returned report.
   The return is the next dispatch; `iter` and the agent id do not change.
   There is one send-back per dispatch.
   A report that answers a return and exits 1 again is a Failure: echo the script's stderr, echo RESUME, STOP.
   Exit 2: the orchestrator's own error (a missing argument, a report or protocol the script cannot read, or a state file or recorded run it cannot read or that has the wrong shape, or a `--repo` that is not a git repository): echo the stderr message, echo RESUME, STOP, with no send-back.
   A `Failure:` block is handled by its kind, as the Failure rules say, whether the script exits 0 or 1 on it: it gets no Report return, because a send-back cannot repair a failure.
   A Finalize-Report that exits 1 gets no Report return either, since its commit is already made: it is a rule violation (`BPE rule violation: <script's stderr>`, echo RESUME, STOP).
   The Report return is cold in a final sweep fix, since the sweep has no warm agent.
   A SendMessage return with no report block takes the cold fallback above; a cold return with no report block is an interruption (step 2).
   The report that finally passes supplies the `Delta:` for the next `Fix delta:`; every passing Fix-Report's pair is recorded with `goal-state.py set fix_delta=<base>..<head>` (or `fix_delta=none`), a final sweep fix included.
   Track the batch's `iter` in the state file (`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py set iter=<n>`) and the executor's agent id; both reset when a new batch starts.
   The validator's agent id is held only for a length-cap resend (step 5), never across passes.
5. For a validator dispatch: read the current section's `**Tools:**` block in plan.md (or legacy `**Validator consults:**` line).
   If none or absent, skip validator and dispatch executor mode=finalize next turn.
   Otherwise pass the section name and its Skills, MCPs, and Linters verbatim to bpe:validator with Iteration=iter and Diff source=`git diff HEAD`.
   The dispatch also carries `Batch: <name>`, the batch name from the state file (`Batch: sweep` for the final sweep).
   On iter>=2 also pass the confirm fields: `Previous findings:`, `Fix delta:` (from the state's `fix_delta`, left out when it is `none` or absent, so a cold confirm in a fresh context carries it), `Probes dir:`, `Class sites:`, `Deferred:` (the state's `deferred`, left out when it is `none` or absent), and `Dropped:` (the state's `dropped`, left out when it is empty or absent); see "Rounds".
   After a finalize-red fix (step 7b) the batch had reached finalize, so `Previous findings:` is the synthesized finalize-test-failure block.
   Pipe its ```findings``` block through `${CLAUDE_PLUGIN_ROOT}/scripts/validate-findings.py --batch <name>`, with the name the dispatch carried.
   Exit 1 (structure) => Failure (malformed output), stop.
   Exit 3 (length caps only) is not a malformed block, and it does not break the sequential rule: the cap resend is the next dispatch, sent after the block has returned.
   Record the validator's agent id from the dispatch that returned the block, and send the cap errors to it with SendMessage, asking it to shorten the named fields and run the script again until it exits 0.
   The resend belongs to the same pass: `iter` does not change, and no new snapshot is taken.
   Pipe the reply's block through the script as above.
   On a SendMessage error or a reply with no block, redispatch the validator cold with the same `iter` and the same fields, and its new block replaces the long one.
   The cold redispatch takes no new snapshot either: the pass's one snapshot stays, so `compare` covers every validator run of the pass.
   A second exit 3 on the resent block, or on the cold redispatch's block, is a Failure: echo the cap errors, echo RESUME, STOP.
   The recorded validator id is dropped when the pass's block validates (exit 0), and the final sweep follows the same path with its validator.
   Exit 4 (the block has no `tree`, has no `batch`, or names another batch) is an untied block, handled like an untied block from `check-block` below: the block is dropped, and the next turn dispatches that validator again with the same `iter`.
   That rerun takes no new snapshot, as the cap redispatch takes none: the pass's one snapshot stays, so `compare` covers every validator run of the pass.
   A pass has one such rerun: an exit-4 block and a stale or untied block from `check-block` count together, and the second of either kind is a Failure: echo the stderr or the check output, echo RESUME, STOP.
   The finalize-test-failure block the orchestrator builds itself is piped through the script without the flag, since no validator made it and it names no tree.
   Tree check: before the dispatch run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py snapshot`, and after the report that passes the script (exit 0) run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py compare`.
   Only the validator runs between the two, because the loop sends one dispatch at a time and never two outstanding.
   Exit 0: continue.
   Exit 1 (no snapshot recorded, or a git error): Failure, echo the stderr message, echo RESUME, STOP.
   Exit 2: `compare` printed one of the other three statuses, handled as follows.
   `untracked-only`: the findings stand, and the next executor dispatch (fix or finalize) starts with a `Delete:` line listing the paths, which the executor removes before any other work.
   `batch-files`: the pass is void; send mode=fix with a `Restore:` line carrying the paths and the recorded tree id and no findings block, and the executor runs `git restore --source=<recorded tree> --worktree -- <paths>`.
   Then dispatch the validator again once, with the same iter; its block replaces the voided pass's block.
   `repo-state`, or a second violation in the same batch: Failure, echo the listed paths, echo RESUME, STOP.
   Saved block: write the validated canonical block to `.ai-sessions/goal/findings-<batch>-<iter>.json` (`<batch>` is `sweep` in the final sweep), then run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py check-block <that file>`.
   Exit 2 (stale, the block's `tree` is not the snapshot's; or untied, the block has no `tree`) means the block is dropped (a validator's block only; the synthesized `finalize-test-failure` block is saved without this check), and the next turn dispatches that validator again with the same `iter`; the second stale or untied block of the pass is a Failure (exit-4 blocks count too, as above): echo the check output, echo RESUME, STOP.
   The rerun after a dropped block takes no new snapshot either, for the same reason.
   `check-block` records the block's `probes_dir`; later passes read the saved block and the state, not the transcript.
6. Verdict handling, per "## Rounds": clean OR only info => next turn dispatches finalize (carry info findings into the finalize prompt as "Info findings: <list>", per "### Finalize-Red and Info Findings").
   block/warn => next turn sends mode=fix with the validated findings block to the implement agent (SendMessage, cold fallback per step 4), scoped to the findings; an `info` finding starts no fix round and is never applied, because it needs the owner ("## Severity guidance").
   Repeated class: at pass 2, 3, or 4, when a `block` or `warn` finding carries the same `rule` as a finding of an earlier pass of the batch (read the earlier saved blocks) and the rule is not on the `Simplify:` line below, the fix dispatch carries a `Repeated class: <rule>` line for each such rule and asks the executor to close the class: find every other instance of the same cause, fix them in this round, and name them in `Sites:`, because the next pass may be the last.
   Simplify check, before the fix dispatch at pass 2 or 3 (the rules are in "### Simplify Rounds" of "## Rounds"): when the state's `fix_delta` is a pair, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py near-delta <base> <head> --findings <this pass's saved block>`.
   Each line it prints that does not start with `unknown` or `lines:` is `<severity> <rule> <file>:<line>` and names its rule for the dispatch's `Simplify:` line, which holds the rules separated by `, `.
   At pass 3, every `block` finding's rule goes on the line as well, wherever the finding sits.
   With no rule, the dispatch carries no `Simplify:` line and is a plain fix round.
   A synthesized `finalize-test-failure` or `full-test-failure` block never gets the check or the line, and nothing simplifies at pass 1 or at pass 4.
   Exit 1 from `near-delta` is the orchestrator's own error: echo the message, echo RESUME, STOP.
   A fix round whose dispatch carries `Simplify:` is a simplify round: no delta check runs, it is never confined, and the next turn dispatches the next pass (`goal-state.py set iter=<n+1>`), so a simplify round at pass 3 leads to pass 4.
   Its reports go through `validate-report.py` with `--simplify`, on the first report and on a Report return.
   When its Fix-Report passes, append each entry of its `Dropped:` line (none when it reads `none`) with `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py append dropped "<entry>"`, then, only when the report's `Delta:` is a pair, run `goal-state.py near-delta <base> <head>` on it (no `--findings`) and append the `lines:` line it prints with `goal-state.py append simplify_lines "pass <n>: <line>"`, with `<n>` the pass whose findings the round fixed; with `Delta: none` append no `simplify_lines` entry and skip `near-delta`, because it exits 1 on `none`.
   When the Fix-Report passes validate-report.py (after its Report return, when it needed one), the verdict it fixed was a `warn` at pass 1 or 2, the dispatch carried no `Simplify:` line, and the round's first Fix-Report says `Reproduced: none` (or has no such line), with `Deferred: none` on the round's first Fix-Report and on any Report return's Fix-Report, run the delta check of "Rounds" (no dispatch), against the saved block the fix applied.
   A fix for a `block` verdict gets no delta check, because a `block` round is never confined: record its pair and go to the confirm.
   A `warn` round at pass 1 or 2 whose first Fix-Report names a rule in `Reproduced:` is routed like a `block` round, since a test the validator asked for failed before the fix: no delta check, and the next turn dispatches the confirm.
   A `warn` round at pass 1 or 2 whose first Fix-Report defers a must-fix finding, or defers a defect the executor found itself, is routed the same way: the finding is still open, so no delta check runs and the next turn dispatches the confirm, with the report's `Deferred:` line as a confirm field.
   A deferral counts when the `Deferred:` line names the `rule` of a `block` or `warn` finding in the saved block; an `info` finding is never a deferral.
   A `Deferred:` entry for a defect the executor found itself counts as a deferral for this routing, in the first report or in a Report return: no delta check, and the next turn dispatches the confirm with the `Deferred:` line; at the last fix round (pass 3 with no `Simplify:` line, or pass 4) it is carried to finalize as an owner item, in the shape below.
   When the batch finalizes with no pass after its last fix round, carry every finding that round still defers (the state's `deferred`) into the finalize dispatch's `Info findings:` block, so the commit body and the notes file's `## Owner Items` record it.
   Such a deferral is an owner item no pass ruled on, so its entry has the shape of every other entry: `owner_reason: decision`, `rule` the finding's rule (`executor-deferred` for a defect the executor found itself, whose `Deferred:` entry names only a file and a reason), the finding's file, and the executor's reason as the message.
   When a pass followed the round, carry nothing from `deferred`: that pass reported the finding again, as `info` when it upheld the deferral, and its block is what finalize receives.
   At pass 3 and pass 4 `Reproduced:` and `Deferred:` change nothing about the route: a pass-3 `warn` fix with no `Simplify:` line and a pass-4 `warn` fix finalize unconfirmed whatever the lines say, as "### Pass 3, Confirm" and "### Pass 4, the Last Confirm" describe.
   Such a fix gets no delta check either: its pair goes on `unconfirmed_deltas` unchecked (not in step mode, and not in the final sweep; see "### Pass 3, Confirm", "### Pass 4, the Last Confirm", and "## Final Sweep").
   Whatever the verdict, record the passing Fix-Report's pair with `goal-state.py set fix_delta=<base>..<head>` (or `fix_delta=none` for `Delta: none`), and its `Deferred:` line with `goal-state.py set 'deferred=<line>'` (`deferred=none` when it defers nothing), so a confirm or a finalize sent from a fresh context still has it.
   A fix for a synthesized finalize-test-failure block is written to `findings-<batch>-<iter>.json` without `check-block` (it names no tree and no validator made it, so there is none to redispatch) and takes pass `iter`, the value 7b set before saving: when `iter` is 2 (the red finalize followed pass 1) it is a `block` round like any other, with no delta check and a confirm at pass 3; when `iter` is 3 (the red finalize followed pass 2, or the batch is `Tools: none`) it skips the delta check, appends the pair to `unconfirmed_deltas` (not in step mode), and finalizes with `Last verdict: warn`, or `none` in the `Tools: none` batch.
   Confined, a pass-3 warn with no `Simplify:` line, or a pass-4 warn: the next turn dispatches finalize, and the delta pair goes on `unconfirmed_deltas` (not in step mode, and not in the final sweep, where a pass-3 or pass-4 pair rides in the sweep finalize's `Info findings:` block).
   Otherwise `goal-state.py set iter=<n+1>`, and the next turn dispatches the confirm.
   Every finalize dispatch carries `Last verdict:` per "Last Verdict" in "## Rounds", and finalize is never sent after a block verdict, except that last fix round after a red finalize, which carries `warn`, or `none` in a `Tools: none` batch.
   A `block` at pass 3 gets a simplify round, with every `block` rule on the `Simplify:` line, and then pass 4.
   A `block` at pass 4 => Failure ("## Stops"), echo the unresolved findings with their evidence, echo RESUME, STOP.
7. For a finalize dispatch return: run the Finalize-Report through validate-report.py first, as step 4 says (a Finalize-Report is compared with the recorded run on command and exit code only).
   An exit 1 is a rule violation with no send-back, as step 4 says.
   Then parse it.
   VERIFY against the reported SHA (NOT HEAD; HEAD is unreliable if anything raced):
   a. git rev-parse HEAD must equal Commit-sha.
   c. Tests field must indicate exit 0.
   d. Every step of the batch has a `TodoDelta:` line and is checked off in todo.md.
      A `Step: sweep` finalize skips this check (see "Final Sweep").
   Any check fails => echo "BPE rule violation: <details>", echo RESUME, STOP.
   All checks pass => remove the batch's probes directories (every path in `probes_dir`) and its saved findings files (`.ai-sessions/goal/findings-<batch>-*.json`); git ignores both, so this needs no git command.
7b. Finalize Failure with test output before pass 3, that is `iter` 0, 1, or 2 (`iter` 0 is a `Tools: none` batch, where no validator ran; a continuation `Failure: context exhausted` is not this case; it takes the step 4 cold fallback): build a finalize-test-failure block that takes pass number iter+1, or 3 in a `Tools: none` batch (see "Finalize-red recovery"), run `goal-state.py set iter=<n+1>` first, then validate it (without `--batch`), save it without `check-block` (it names no tree and no validator made it) to the file named by that new `iter`, dispatch mode=fix, resume.
   The order is set, save, dispatch, so the state's `iter`, the file name, and the block's pass number agree on any resume.
   A `Tools: none` batch takes one fix round and no confirm: set `iter=3` instead of `<n+1>` (so a second red finalize stops), which is also the pass number the synthesized block takes, then finalize with `Last verdict: none` (step 6).
   A red finalize after pass 3 or pass 4, or a non-test failure => RESUME, STOP.
8. Echo `git log -1 --format="%h %s"` and `git status --short`.
   In step mode there is no sweep, so the verified finalize ends the run: close with the `Needs you` list per "### The Needs-You List" before YOUR TURN ENDS.
9. Checkpoint read: apply "### Checkpoint" to the latest `Context:` reading.
   Under the thresholds, or no reading: YOUR TURN ENDS.
   In a headless run the next turn may begin at once (see "### Hard Rules").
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

Never echo CHECKPOINT while a dispatch is outstanding, that is an `Agent` or `SendMessage` call whose report has not returned; wait for the report, run the playbook steps for it, then read the context.
Then STOP: no dispatch, and no RESUME block, because a checkpoint is a pause and not a failure.
A stop-hook re-prompt after the block is answered as "### RESUME" says: the same block again and nothing else.
Unlike a plain YOUR TURN ENDS, a STOP means the loop does not continue until the user runs the two commands.
A finalize that failed verification is a RESUME stop, not a checkpoint; the 95 percent rule applies only after the playbook steps for that dispatch have passed.
No reading (hook absent, failed open, or no `Context:` line yet) means no checkpoint.
The reading covers the context up to the request that issued the call and excludes that call's report, whether the hook fired when the report came back or at launch (`hooks/context-check.md`, "## When It Fires"); the 5-point gap between the thresholds absorbs that.

Resume is the existing path: `/clear`, then `/goal @goal.md`, which starts at the first `- [ ]`.
`/clear` drops this context's memory and the dispatch count, but the state file keeps the batch, `iter`, and the saved blocks.
The resume reads the state first (Per Turn steps 1, 1b, and 2) and continues cold from the recorded `iter` when the tree matches it, else starts the batch over from `mode=implement`.
A checkpoint at 95 percent after a non-finalize dispatch leaves a dirty tree.
The fresh context made no implement dispatch, so the FRESH-CONTEXT RESET in Per Turn step 2 fires on that observable state (no dispatch of its own for the batch, non-empty `git status --short`), and nothing half-applied survives unless the state file vouches for the tree.
A checkpoint during the final sweep after a sweep fix pass leaves the fixes uncommitted; the sweep case of Per Turn step 2 drops them and the sweep reruns from iteration 1.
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
- The loop's state lives in the state file, `.ai-sessions/goal/goal-state.json` (`goal-state.py path` prints it); `/goal @goal.md` resumes from it.
  A clean tree starts the batch over with `start-batch`, and a dirty tree is read against the state before any reset (Per Turn step 2).
- A stop is ended by the user: `/goal clear`, or an instruction to continue.
  In a headless run (`claude -p`) nobody ends the stop, and Claude Code ends the turn itself after 9 consecutive stop-hook blocks (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` raises the cap).
  That cap is what ends a stopped headless run, as the 2026-12-09 loop eval showed.
  If the stop hook re-prompts after a stop, repeat the same block and do nothing else: no dispatch, no state change, no new command.

### Hard Rules

- SEQUENTIAL dispatches only.
- In a headless run (`claude -p`) the `/goal` evaluator need not end the turn between dispatches: one recorded headless run made all six of its dispatches in a single turn.
  What holds in every run is the sequential rule: one dispatch at a time, each sent only after the previous report has returned and its playbook steps have run, and never two outstanding.
- Never /clear or /compact except on CHECKPOINT (the user runs `/clear` after the block; the orchestrator itself never does).
- On CHECKPOINT, echo the block and STOP.
- Never commit on the subagent's behalf, even on Failure.
- Stop after 50 successful step completions with "dispatch cap reached", then echo the RESUME block.

## Interrupted dispatches (usage limits, crashes)

A cold Agent dispatch (including a cold fallback) that ends without its report block (`Implement-Report`, `Fix-Report`, `Finalize-Report`, or a ```findings``` block) was interrupted: a usage-limit pause, a crash, or a killed subagent.
The tree it leaves behind is untrusted; a half-applied edit is worse than no edit, because the next dispatch builds on it without knowing it is partial.
A SendMessage continuation with no report block is not an interruption; it takes the cold fallback in the same mode first, with no reset.
A dirty tree with no implement dispatch made in the current context is treated as an interrupted dispatch and reset, unless the state file vouches for the tree (Per Turn step 2), because it is what a CHECKPOINT resume leaves behind (see "### Checkpoint").
A dirty tree found when HEAD's todo.md has no unchecked item in scope is uncommitted sweep work: unless the validator rule in the next sentence applies, recover it with `start-batch sweep`, uncheck nothing, and rerun the final sweep from iteration 1 (the sweep case of Per Turn step 2).
A `mode=fix` dispatch for a synthesized `finalize-test-failure` block (step 7b) that ended with no report block takes the same path: the saved block is kept, not dropped, and the fix is resent from it when `compare` reports `same` (the second exception in Per Turn step 2's INTERRUPTION CHECK, or its FRESH-CONTEXT RESET in a fresh context); any other `compare` status takes the Recovery below.
An opening `mode=fix` for the final sweep's `full-test-failure` block that ended with no report block takes the sweep case of Per Turn step 2 like any sweep dispatch, because no snapshot exists for `compare` to read: the sweep reruns from pass 1 under `start-batch sweep`.
A sweep that reruns from pass 1 (a resume, or a dirty tree with nothing unchecked) starts with the opening run of the full command again.
A validator dispatch this context made that ended with no report block, when `goal-state.py compare` reports `same`, is dispatched again alone with the same iter, once per pass; a second one on the same pass is a Failure stop (Per Turn step 2); the batch is not reset, because the validator changes nothing the compare cannot see (Per Turn step 2).

Three notifications are neither a new report nor an interruption.
A notice that an agent is waiting on its own background work means the agent is alive and its report is still to come: make no dispatch, change no state, and wait for the report.
A completion notice from the harness for a report the orchestrator has already read (the task ended, and its result points back at that report) is bookkeeping: do nothing, and keep the agent's id for the next continuation.
A repeat report is the third: a report arriving from an agent while nothing is outstanding to it, that is, after its report was read and its playbook steps ran, and before any new dispatch or SendMessage to that agent.
The text may match the report already handled or differ from it (an agent woken by its own timer may have run its tests again); either way nothing asked for it.
A timer or a monitor the agent left behind woke it.
A reply to something the orchestrator sent is never a repeat, whatever its text: the second report after a Report return and the block after a length-cap resend are answers, and Per Turn steps 4 and 5 say what to do with them.
On a repeat report, stop that agent (`TaskStop` with its agent id, loaded with ToolSearch `select:TaskStop`), act on nothing in the repeat, and send that agent no further mode: when the batch still needs a fix or a finalize, dispatch it cold, as after any failed continuation, because the tree carries the work.
A stopped validator needs nothing more, since each pass dispatches its validator fresh.

Recovery, run by the orchestrator at the start of the next turn, before anything else:

1. `git reset --hard && git clean -fd`.
   This drops all uncommitted work, tracked and untracked, back to the last commit.
   If auto mode denies the reset, run `git stash push -u -m "goal-resume: <batch> <date>"` instead, say so, and continue; no executor or validator ever touches the stash.
   It is safe when the tree started the run clean (`/bpe:goal` pre-flight refuses a dirty tree) and the user committed any manual work before re-running.
   A `/goal @goal.md` re-run skips pre-flight, so the user-facing rule is commit first or discard on purpose; in a fresh context any uncommitted work is taken to belong to the interrupted batch.
   The batch's base commit is HEAD until finalize, so the reset drops the whole batch.
   Uncheck the batch's steps in `todo.md` (a sweep has none to uncheck).
2. Remove every path in `probes_dir` and the saved findings files `.ai-sessions/goal/findings-<name>-*.json` (git ignores both, and the reset above leaves them, so this needs no git command; a saved block from before the reset describes a tree that no longer exists), then reset the per-batch state with `goal-state.py start-batch <name>` (`sweep` for the final sweep), because `start-batch` clears the list: `iter`, the agent ids, `probes_dir`, `class_sites`, `fix_delta`, `deferred`, `dropped`, `simplify_lines`, and `reportless_validator` go, and `unconfirmed_deltas` stays.
3. Redo the current batch from `mode=implement`, regardless of how far the state machine had progressed; the final sweep reruns from iteration 1 instead.
   Every redone executor dispatch carries the `Test:` line, the full command, like any other (Per Turn step 4).
   Validator findings from before the interruption are stale; do not carry them forward.

The commit is the only durable unit. Anything short of a verified finalize commit is disposable and gets rebuilt from the plan.

## Stops

Every path that ends a batch or a run, and who acts next.

| Trigger | Retry | What the Owner Does |
|---|---|---|
| A `block` at pass 4 (see "Rounds") | none | Read the finding and its evidence in the Failure block, fix the code or rule on the finding, then resume with `/goal @goal.md`. |
| A tree-check violation around a validator dispatch (`repo-state`, or a second violation in the batch) | the repair in Per Turn step 5, once | Read the paths `goal-state.py compare` listed, undo what changed them, then resume. |
| `goal-state.py compare` exits 1 (no snapshot, or a git error) | none | Read the stderr message, fix the snapshot or git error, then resume. |
| `goal-state.py near-delta` exits 1 (a base or head that is not a tree id, or an unreadable findings file, Per Turn step 6) | none | Read the stderr message, check the Fix-Report's `Delta:` and the saved block, then resume. |
| `goal-state.py show` exits 1 (a corrupt state file, Per Turn step 1) | none | Read the stderr message, repair or remove the state file (`goal-state.py path` prints it), then resume. |
| A second stale findings block of one pass (`check-block` exit 2 or `validate-findings.py` exit 4, counted together, Per Turn step 5) | one validator redispatch | Read the `check-block` output or the exit-4 stderr, find what changed the tree during the pass or why the block names no tree or batch, then resume. |
| A second validator on the same pass ends with no report block (Per Turn step 2) | one redispatch | Read the validator's transcript for why it ends with no block (a limit, a crash, an unavailable tool), fix that, then resume. |
| A findings block fails `validate-findings.py` with a structural error (exit 1) | none | Read the validator's output, fix the validator prompt or the plan's Tools block, then resume. |
| A findings block still exits 3 (length caps) after the resend or the cold redispatch (Per Turn step 5) | one resend, or one cold redispatch if the resend errors or returns no block | Read the cap errors in the Failure block, fix the validator prompt so it shortens before returning, then resume. |
| The validator returns `Validator-Failure:` | none | Read the reason (often an unavailable tool), correct the plan or the environment, then resume. |
| `validate-report.py` exits 2 (a missing argument, a report it cannot read, or a state file, recorded run, or `--repo` it cannot use, Per Turn step 4) | none | Read the stderr message, repair or remove the state file (`goal-state.py path` prints it), then resume. |
| `goal-state.py test-command` exits 1 (not a git repository, `--rev` does not resolve, or a state file it cannot read, Per Turn step 4) | none | Read the stderr message, check that the reported Commit SHA resolves and the run is in a git repository, repair or remove the state file (`goal-state.py path` prints it), then resume. |
| A second report that fails validate-report.py (Per Turn step 4) | one send-back per dispatch | Read the script's stderr in the Failure block, fix the failing linter, Verify command, or test run, the plan's Linters entry, or the defect it names, clean the tree per "### RESUME", then resume. |
| The executor returns `Failure:` in implement or fix | none | Read the reason, fix the root cause, clean the tree per "### RESUME", then resume. |
| A finalize `Failure:` that is not a test failure (commit hook, push) | none | Fix the hook, auth, or upstream; commit or push the finished work by hand, check off the todo items, then resume. |
| A failed finalize verification (playbook step 7) | none | Read the `BPE rule violation:` details, repair the commit or the todo state, then resume. |
| A finalize test failure after pass 3 or pass 4 (playbook step 7b) | none | Read the failing test output, fix the code or the test, commit by hand if needed, then resume. |
| A `block` at the final sweep's pass 4 | none | Read the finding and its evidence in the Failure block, fix it, then resume. |
| The 50-completion cap | none | Resume with `/goal @goal.md` to start a fresh count. |
| CHECKPOINT (a pause, not a failure) | none | Run `/clear`, then `/goal @goal.md`. |
| A denied reset (not a stop: the run continues) | one stash fallback (`git stash push -u`) | Read the stash entry named `goal-resume: <batch> <date>`, drop or apply it on purpose. |
| The branch is `main` or `master` | none | Switch to a feature branch, then resume. |

Every failure and checkpoint stop ends the message with its CHECKPOINT: or RESUME block, and nothing follows the block.
Normal completion (no `- [ ]` left, sweep clean) is not a stop in this table: it closes with the `Needs you` list ("### The Needs-You List"), echoes `git log origin/<branch>..HEAD`, names `/bpe:plan --archive` as the next step, and ends.

## Rounds

`iter` is the pass number on a batch, starting at 1; a findings block has no separate `round` key.
A batch gets one review, a confirm when a fix was not confined, a second confirm, and, only after a simplify round at pass 3, a fourth pass.
The only stop is a `block` at pass 4.
Four passes are the most a batch gets.
No counter or tally of findings decides whether another pass runs.

### Pass 1, the Review

Pass 1 is the review and the only hunt.
It reports every `block` and `warn` the validator can find; a finding held back costs a full fix round.
Every fix round is scoped to the findings it received: the executor fixes those findings and any class sites they list, and nothing else, except that a repeated class (Per Turn step 6) is closed in full and a simplify round ("### Simplify Rounds") may restructure code.

After a fix for a `warn` verdict the orchestrator runs this against the validated block the fix applied (the saved block, see "Per Turn"); a fix for a `block` verdict skips it and goes to the confirm:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py delta <base> <head> --findings <saved block> --bound 40
```

`<base>..<head>` is the Fix-Report's `Delta:`; a `Delta: none` is never confined.
`{"confined": true}` means the verdict held no `block`, the fix changed at least one file, every changed file is one a finding names (in its `file`, or as the path part of an entry in its `sites`, the text before the first `:` or space) or a test path, and the delta is 40 changed lines or fewer.
A file only a `sites_command` would print is not named, because the check runs no command.
A confined delta finalizes with no further pass, and the orchestrator appends the pair to `unconfirmed_deltas` in the state file (`goal-state.py append unconfirmed_deltas <base>..<head>`) for the final sweep.
Step mode has no sweep, so a delta is never treated as confined there: every delta check ends in a confirm, and no pair is appended to `unconfirmed_deltas` in step mode.
The fix rounds that finalize without one (the pass-3 warn with no `Simplify:` line, the pass-4 warn, and the last fix after a red finalize) finalize unconfirmed in step mode too, and the orchestrator carries the `<base>..<head>` pair into the finalize prompt as an `Info findings:` line so the commit body records it.
When a test the validator asked for fails before the fix, the finding was a reproduced bug, and at pass 1 or 2 the round is never confined: it gets a confirm, as a `block` round does.
The executor reports it in the Fix-Report's `Reproduced:` line (`step-executor-protocol.md`, "### Fix-Report"), and Per Turn step 6 reads that line.
The verdict itself stays a `warn`; at pass 3 and pass 4 the line changes nothing, because it adds no pass.
A fix that changed nothing is never confined either (`delta` says so), and neither is a round whose Fix-Report defers a must-fix finding: in both the finding is still open, and the confirm is where a validator sees that.

### Pass 2, Confirm

Pass 2 runs whenever a fix delta was not confined.
The dispatch is cold and carries these fields beyond the review's:

- `Previous findings:` the validated block from the pass before.
- `Fix delta:` the state's `fix_delta` (the Fix-Report's `Delta:`) as `<base>..<head>`, left out when it says `none`.
  `git diff <base> <head>` shows exactly what the fix changed, untracked files included.
- `Probes dir:` the `probes_dir` of the pass before, so its probes can rerun.
- `Class sites:` the Fix-Report's `Sites:` value, or `none`.
- `Deferred:` the Fix-Report's `Deferred:` line, left out when it says `none`.
  It tells the validator which findings the executor left open and why.
- `Dropped:` the state's `dropped` list, the cases a simplify round dropped, left out when it is empty.
  The validator rules on each one ("### Re-Check").

The validator reruns the probes, checks each class site against the guard (see "## Class Findings"), and reads the fix delta in full.
It raises a finding only on the delta, on what is still open from the pass before, or on a reproduced, reachable bug it meets.
It does not hunt the rest of the diff again, and it does not hold anything back: every finding of those three kinds is reported in this pass.

When a pass-1 `block` is still open at confirm, the validator may leave a proven patch in its probes directory and name it in the finding (`patch_path` and `patch_sha256`).
The executor checks the hash, applies the patch with `git apply`, and owns the result; when the patch does not apply it fixes the finding by hand.

Verdicts at pass 2:

- `clean` or only `info`: finalize.
- `warn`: a fix round, then the delta check as in pass 1 (none when the Fix-Report names a rule in `Reproduced:` or defers a must-fix finding, which sends the round to pass 3).
  A confined delta finalizes; one that is not confined goes to pass 3.
  A round that carries `Simplify:` runs no delta check and goes to pass 3.
- `block`: a fix round, then pass 3.

### Simplify Rounds

A fix round at pass 2 or 3 is a simplify round when its dispatch carries a `Simplify:` line, which Per Turn step 6 builds.
Two triggers put a rule on the line:

- A `block`, or a `warn` that carries `harmless`, of the pass sits inside a hunk of `git diff -U3 <base> <head>` of the last fix's `Fix delta:`, which is the three lines around each line the fix changed.
  `goal-state.py near-delta` prints these findings.
- At pass 3 only, every `block` of the pass, wherever it sits and a deferred `block` included.

A simplify round at pass 2 does not use up the one at pass 3, because each runs its own check.
Every simplify round is followed by a pass: it is never confined and gets no delta check, a round at pass 2 leads to pass 3, and a round at pass 3 leads to pass 4.
Nothing simplifies at pass 1 or at pass 4.
What the line lets the executor do is in `step-executor-protocol.md`, "### Fix Procedure".

### Pass 3, Confirm

Pass 3 is scoped to what was open at pass 2 and to the second fix delta.
Its dispatch carries the same fields, with the pass 2 block as `Previous findings:`.

- `clean` or only `info`: finalize.
- `warn` with no `Simplify:` line on its round: one plain fix round.
  No delta check runs on it, and neither a rule in its Fix-Report's `Reproduced:` line nor a deferred finding adds a pass; a deferred finding is carried to finalize as an `Info findings:` entry.
  Its delta goes on `unconfirmed_deltas` (not in step mode) whether or not it is confined, and the batch finalizes.
- `warn` whose round carries `Simplify:`: a simplify round, then pass 4.
- `block`, whether still open from pass 2 or new on the second delta, a deferred `block` included: a simplify round that carries every `block` rule, then pass 4.

### Pass 4, the Last Confirm

Pass 4 runs only after a simplify round at pass 3.
Its dispatch carries the confirm fields, with the pass 3 block as `Previous findings:`, and it is scoped like pass 3: what was open at pass 3 and the simplify round's delta.

- `clean` or only `info`: finalize.
- `warn`: one plain fix round, which never carries `Simplify:`.
  No delta check runs on it, its delta goes on `unconfirmed_deltas` (not in step mode), a deferred finding is carried to finalize as an `Info findings:` entry, and the batch finalizes with `Last verdict: warn`.
- `block`: stop with a Failure (see "## Stops").
  Nothing retries; the owner reads the finding and its evidence, fixes it or rules on it, and resumes with `/goal @goal.md`.

### Last Verdict

Every `mode=finalize` dispatch carries `Last verdict:` with one of three values:

- `clean`: the last validator pass reported `clean`, or only `info` findings, and the sweep's follow-ups finalize.
- `warn`: the batch finalizes after a fix to a `warn` (a confined delta, the pass-3 fix round with no `Simplify:` line, the pass-4 fix round, or the last fix round after a red finalize in a batch that had a validator).
- `none`: the section's Tools block is `none`, so no validator ran.

The orchestrator never sends finalize after a `block` verdict; the one exception is the last fix round after a red finalize (see "## Finalize-red recovery"), which carries `warn`, or `none` in a `Tools: none` batch.
The executor refuses to commit when the field reads `block` or is absent, and returns `Failure: open block, not committing` (step-executor-protocol.md, "Finalize Procedure").
The bundled flow has no orchestrator and no verdict, so the guard does not apply to it.

### Finalize-Red and Info Findings

After a finalize-red fix, the batch had reached finalize, so `Previous findings:` holds the synthesized `finalize-test-failure` block (see "## Finalize-red recovery").
The validator may rerun the failing test under the probe rules in "## Probes and the Scratch Copy" to confirm the finding is resolved; the executor's finalize run stays the gate.

`info` findings never trigger a fix loop.
They land in two places: the final commit message body, and the `## Owner Items` section of `.ai-sessions/notes.md` (`session-management.md`, "## Notes File (notes.md)").
The orchestrator carries them into the finalize dispatch prompt as an `Info findings:` block (a cold finalize dispatch is a fresh context and cannot read earlier validator output; a warm continuation keeps its context, but the block is still passed so the commit body does not depend on it), and the executor appends them to the commit message and writes them to the notes file.
The block holds the `info` findings of every validator pass of the batch, so one from pass 1 is not lost when pass 2 comes back clean.
When the batch finalizes, each entry of the state's `dropped` rides in the block as an owner item with `owner_reason: decision`, `rule: simplify-dropped`, the entry's file, and the case as the message.
Each `simplify_lines` entry rides in the block as a plain line for the commit body, like a `<base>..<head>` pair line.

An `info` finding needs the owner, so it never starts a fix round and is never applied, even when it rides in a fix dispatch inside the validated findings block.
A must-fix finding the executor deferred (the Fix-Report's `Deferred:` line) joins the same block when the batch finalizes with no pass after its last fix round, as an owner item in the shape Per Turn step 6 gives, so an open finding is never lost between a report and a commit.
The `Info findings:` block carries the owner items of every pass of the batch, each with its `owner_reason`; an owner item bullet that a fix made false is dropped by the sweep's check.
In step mode no sweep runs, so such a bullet stays in the notes file as a record.
The final sweep's `info` findings follow the same rule: no fix round, never applied (see "## Final Sweep").

## Probes and the Scratch Copy

A validator may run the code it reviews: entry points, CLIs, single tests, and scratch scripts against inputs it writes.
The verification command at finalize stays the executor's gate; a probe adds evidence and does not replace it.

The ban, for both validators:

- No `Edit` or `Write`, and no dispatching agents.
- No git command that changes HEAD, a ref, the real index, the stash, or the working tree.
- Allowed git: any command that changes none of HEAD, refs, the real index, the stash, or the working tree, such as `diff`, `status`, `log`, `show`, `blame`, `merge-base`, `rev-parse`, and `ls-files`, plus the temporary-index commands below, plus `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree`, plus `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base`.

The temporary-index commands, with `<probes>` the validator's probes directory:

```bash
cp -p "$(git rev-parse --git-dir)/index" <probes>/index
GIT_INDEX_FILE=<probes>/index git add -A
GIT_INDEX_FILE=<probes>/index git write-tree
GIT_INDEX_FILE=<probes>/index git checkout-index -a --prefix=<probes>/tree/
```

Probe rules:

- Every file the validator writes lives in its probes directory, made with `mktemp -d` outside the repo.
- The working directory is the repo root only when the code needs it.
- Set `PYTHONDONTWRITEBYTECODE=1` and pass `-p no:cacheprovider` to pytest; use the equivalent for other tools.
- Run a long probe with the Bash tool's `timeout` parameter (up to 600000, ten minutes), so it finishes in the foreground.
  When a command is moved to the background anyway, end the turn with no tool call and let the harness wake you; start no `sleep` timer, polling loop, `tail -f`, or monitor, and leave nothing running when you return the block.
- Never install into the project environment.
- No network, except what a tool the section's Tools block names needs (an MCP, a skill's lookup, or a Linters command).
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

The orchestrator first sets `iter` to the block's pass number (step 7b), so the file name, the state, and the pass number agree.
It builds the block, pipes it through `scripts/validate-findings.py` without `--batch` (on exit 3 the orchestrator shortens `message` itself and runs the script again, since no validator exists to resend to), saves it to `findings-<batch>-<iter>.json` without `check-block` (it names no tree and no validator made it, so a stale-tree check has nothing to compare and a redispatch has no validator to go to), sends `step-executor mode=fix` with it and the `Test:` line (the full command) to the implement agent (SendMessage, cold fallback per playbook step 4), and then continues the normal validator -> finalize path.
The synthesized block takes the next pass number, `iter`+1, and a `block` is never confined, so it gets a fix round and then a confirm while that confirm is pass 3 or lower (a `Tools: none` batch excepted, below).
When the finalize followed pass 1, the confirm is pass 3 at most: the validator confirms the fix (Previous findings: the synthesized block), then finalize runs again.
When the batch is `Tools: none` (`iter` 0), no validator can confirm, so the one fix round is the last: the synthesized block takes pass 3, the `iter` set for it (so a second red finalize stops), its delta goes on `unconfirmed_deltas` (not in step mode), and finalize runs again with `Last verdict: none`.
When the finalize followed pass 2, the fix round is the last: its delta goes on `unconfirmed_deltas` (not in step mode), and finalize runs again with `Last verdict: warn`, because the executor's own test run is the gate for a test failure.
Halt the loop with RESUME when the red finalize comes after pass 3 or pass 4, or when the finalize `Failure:` is not a test failure (a commit rejection, a push rejection, or `open block, not committing`); those cases halt immediately.
A continuation `Failure: context exhausted` is neither case; it takes the playbook step 4 cold fallback.

## Final Sweep

The final sweep is one whole-branch review at the end of the run.
It runs after the last todo item finalizes, in full and section modes, and never in step mode.
In full mode the last item is the last `- [ ]` in todo.md; in section mode it is the last `- [ ]` under the named section, even when later sections still hold unchecked items.
Per-batch review sees one batch's diff; the sweep catches what only shows across batches.
Step mode has no sweep, so every fix delta in step mode gets a confirm; the two rounds that have no pass after them finalize unconfirmed, as "### Pass 1, the Review" says.

The sweep is an attack pass, and it follows "## Probes and the Scratch Copy" over the whole branch diff.
At pass 1 `bpe:final-validator` does four things beyond a per-batch review:

1. It tries to break each new or changed entry point with the attack list: overlapping and conflicting inputs, empty inputs that look like a real zero, malformed and hostile strings, values that should add up, and ambiguous matches.
2. It reads the bullets under `## Owner Items` in `.ai-sessions/notes.md` (the file may not exist, and then there are none) and checks each bullet against the branch as it stands.
   A bullet that no longer holds is dropped.
   One that still holds is reported once as `info` with its `owner_reason`: owner reasons come first here as everywhere ("## Severity guidance").
   One whose owner reason no longer applies (the fence or plan step that blocked the fix is gone, or the fix has turned out to need no decision) is a `warn` like any other finding.
   A bullet that records a `warn` a confirm upheld as deferred (the fix would break the plan step or a fence) is reported as `info` with `owner_reason: decision`, even when it is small or run-introduced: no fix round can settle it, and it stays recorded for the owner.
   A lesson bullet (an owner item whose message names a file to edit and the edit; `session-management.md`, "### Keeping a Lesson") that still holds is reported as `info` with `owner_reason: decision`, never graded `warn` and never applied, because the edit needs the owner's yes; it is dropped only when the edit it names has been made.
3. It reads every `unconfirmed_deltas` entry in full with `git diff <base> <head>`, since no validator reviewed those deltas after their fix.
   An entry is skipped, and named in `notes`, when git cannot find its trees or when its delta touches no file of the branch diff (a pair left by an earlier run or another branch).
   The `Unconfirmed deltas:` field is `none` or absent when nothing is unconfirmed.
4. It reads each CLAUDE.md in the repo (the root file and one in any subdirectory, never a file under `.claude/rules/`) and, in each, every paragraph that names a file the branch changed or a directory above one.
   A sentence the code contradicts is a `warn` with rule `doc.claude-md`, with `file` and `line` at the CLAUDE.md sentence and evidence that quotes the `path:line` that contradicts it.
   The fix is to rewrite the sentence to what the code does.
   When the spec has a `paths:` fence and the CLAUDE.md matches no `paths:` glob, the fix would cross the fence, so the finding is an `info` with `owner_reason: decision` in place of the `warn`, and the run does not edit the file.

Passes 2, 3, and 4 are confirms scoped as "## Rounds" says (pass 4 exists only after a simplify round at pass 3), and the four tasks above run at pass 1 only.

Dispatch `bpe:final-validator` cold with these fields:

- `Diff source:` `git diff $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)` (branch base against the working tree, so uncommitted fixes from a sweep `mode=fix` pass are visible), plus `git status --short` for untracked files, with `--name-only` for the fence checks.
- `Iteration:` the sweep's own counter, starting at 1.
- `Batch:` `sweep`.
- `Section:` `all`.
- `Unconfirmed deltas:` at pass 1, the `unconfirmed_deltas` list from `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py show`, or `none`.
  The validator cannot run `goal-state.py show`, and the list is run-scoped, so it survives `start-batch` and a fresh-context resume.

Every sweep `mode=fix` and sweep `mode=finalize` dispatch carries the `Test:` line (Per Turn step 4), and every sweep executor report goes through validate-report.py like any other.

The sweep runs even when every section declared `Tools: none`.
Pipe its findings block through `scripts/validate-findings.py --batch sweep`; exit 1 is a Failure, as for any validator, exit 3 (length caps only) goes back to the same sweep validator to shorten, as in Per Turn step 5, and exit 4 is an untied block, handled as Per Turn step 5 says.

Verdict handling:

- Clean, or only `info`: no fix pass, and an `info` finding is never applied.
  With no info findings and no bullet that no longer holds, there is no sweep commit.
  With info findings, drop each one that is already a bullet under `## Owner Items` in the notes file, matching on file, rule, and message (or on file, line, and rule when both carry a line).
  Name each dropped finding (file, rule, line) in the orchestrator's closing message.
  A bullet the sweep found no longer holding is one with no matching finding in the sweep's pass-1 block, since pass 1 reports each bullet that still holds.
  A bullet the sweep graded `warn` (its owner reason is gone) and a later pass confirmed fixed counts as no longer holding too.
  The orchestrator copies each such bullet verbatim into the `Dropped bullets:` list of the sweep finalize, which "Per-mode additions" in `step-executor-protocol.md` defines.
  The follow-ups commit is made only when one of two things applies: a finding remains that is not yet a bullet, or a bullet no longer holds.
  When either applies, dispatch one cold `mode=finalize` with `Step: sweep`, `Last verdict: clean`, `TodoDelta: none`, the subject "Record final sweep follow-ups", the remaining findings as an `Info findings:` block, and the bullets that no longer hold as a `Dropped bullets:` list.
  The executor changes only the notes file: it adds the new owner items and removes each bullet on the `Dropped bullets:` list.
  The fixes commit below also removes them.
  The orchestrator verifies that commit with playbook checks 7a and 7c, as for "Apply final sweep fixes".
  The orchestrator writes no file of its own for them: `.ai-sessions/notes.md` is written only by an executor dispatch.
- `block` or `warn` at pass 1 or 2: dispatch `step-executor` with `mode=fix` and the validated findings.
  The dispatch is cold, because no warm agent spans the whole branch.
  At pass 2 the Simplify check of Per Turn step 6 applies to this dispatch, with the sweep's saved block and `fix_delta`.
  A sweep fix's Fix-Report follows the Report check and Report return rules of Per Turn step 4, and the return is a cold dispatch too.
  Then dispatch `bpe:final-validator` again with the iteration incremented and the confirm fields (see "Rounds").
- Clean after one or more fix passes that changed the tree (`git status --short` is not empty): dispatch one cold `mode=finalize` with `Step: sweep`.
  The subject is "Apply final sweep fixes" and `TodoDelta` is `none`.
  Carry any `info` findings into that dispatch as an `Info findings:` block, and any bullets that no longer hold as a `Dropped bullets:` list.
  The orchestrator verifies that commit with playbook checks 7a and 7c.
  Check 7d is skipped, because the sweep checks off no todo items.
- Clean after fix passes that changed no file (every finding was deferred, so `git status --short` is empty): there is nothing to commit as a fix, and the sweep ends by the first bullet, with the last pass's `info` findings deduplicated and recorded under "Record final sweep follow-ups".
  When that round was the sweep's last fix round, its still-deferred entries are recorded with them.
  Any `Dropped bullets:` list goes in that follow-ups commit too.
- A `block` at pass 3: a cold `mode=fix` whose dispatch carries `Simplify:` with every `block` rule, then pass 4.
  A `block` at pass 4: Failure with the finding and its evidence, then RESUME.
  A `warn` at pass 3 gets the Simplify check of Per Turn step 6: with a `Simplify:` line it is a simplify round followed by pass 4, and with none it gets one plain fix round.
  A `warn` at pass 4 gets one plain fix round.
  After a plain fix round at pass 3 or 4 the sweep ends by the same split as the two bullets above: the fixes commit when the round changed the tree, the follow-ups path when it changed nothing.
  No pass follows that round, so every finding it still defers (the state's `deferred`) is an owner item no pass ruled on, in the shape of Per Turn step 6.
  Those entries ride in the sweep finalize's `Info findings:` block, in the fixes commit when the round changed the tree and in the follow-ups commit when it did not, and that commit is made for them even when the round changed no file.

The sweep is over once it ends clean with no commit to make, or once its commit (fixes or follow-ups) passes those checks.
The orchestrator first builds the `Needs you` list from the sweep's saved blocks ("### The Needs-You List"), then removes the sweep's probes directories (the paths `check-block` recorded in `probes_dir`) and saved blocks (`findings-sweep-*.json`), as playbook step 7 does for a batch, and empties the list with `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py set 'unconfirmed_deltas=[]'`, so the next run starts from none.
A sweep that stops on a Failure leaves the list in place, and the resumed sweep reads it again.

A rerun after either sweep commit landed starts clean and makes no second commit when it finds nothing new; a fix, an info finding not already a bullet, or a bullet that no longer holds still commits, as the verdict handling above says.
The sweep runs under the batch key `sweep`: the orchestrator first removes any `findings-sweep-*.json` and the probes directories in `probes_dir` that an earlier sweep left (a sweep that stopped on a Failure leaves them, and `start-batch` clears the `probes_dir` list), so the `Needs you` list reads only this sweep's blocks; it then runs `goal-state.py start-batch sweep` before pass 1 (it keeps `unconfirmed_deltas`), and `findings-sweep-<iter>.json` is where each sweep block is saved.

After `start-batch sweep` and before the pass-1 dispatch, the sweep opens with one run of the run's full command, because a quick-command batch never ran the full one.
The orchestrator runs `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py run-tests -- "<Test: line>"` in the foreground (the long Bash timeout of `step-executor-protocol.md`, "### Self-Check", applies).
Exit 0: go on to pass 1.
A non-zero exit: build a one-finding block with verdict `block` and one finding of severity `block` with `rule: full-test-failure`, `file` set to the first failing test file the output names (or `plan.md` when none is named), and a `message` that quotes the first failure line, as "## Finalize-red recovery" builds the `finalize-test-failure` block.
The block's `iter` field is 1, because `validate-findings.py` refuses a smaller number; the opening block takes the file name `findings-sweep-0.json` and no pass of the sweep.
Pipe it through `validate-findings.py` without `--batch` (shortening `message` on exit 3), save it as `findings-sweep-0.json` without `check-block` (it names no tree and no validator made it), and send one cold `mode=fix` with it and the `Test:` line.
The block uses none of the sweep's four passes, so pass 1 still follows with `Iteration: 1`.
The opening fix's Fix-Report goes through the Report check and the one Report return of Per Turn step 4.
An executor that cannot get the full command to exit 0 returns a `Failure:` block, which stops the run under the executor-`Failure:` row of "## Stops"; no new row is added, and a Fix-Report that defers the finding is the same Failure.
Pass 1 then reviews the branch diff with the fix uncommitted in it, and the sweep ends by the "Clean after one or more fix passes that changed the tree" bullet of the verdict handling above: the fix lands in the "Apply final sweep fixes" commit.
Every sweep `mode=fix` and `mode=finalize` runs the full command (`test-command` prints it for the `sweep` batch), and the closing run of the full command after the sweep stays as the goal condition's check.

The sweep follows "## Rounds" with its own `iter`, and its fixes are never confined: every sweep fix gets a confirm whatever its `Reproduced:` line says, a simplify round included, except the last fix round: the pass-3 warn fix with no `Simplify:` line and the pass-4 warn fix commit unconfirmed with their `<base>..<head>` pair in the sweep finalize's `Info findings:` block for the commit body (not on `unconfirmed_deltas`, which no later sweep would read).
The sweep's `dropped` and `simplify_lines` entries ride in that block too, as "### Finalize-Red and Info Findings" says.

The sweep's first `mode=fix` dispatch starts on a clean tree, since every batch is already committed: it is the opening fix when the opening run was red, else the pass-1 fix.
That is the one exception to the dirty-at-start fix contract; the dispatch still ends dirty, unless the executor deferred every finding, in which case the tree stays clean.
A pass-1 `mode=fix` that follows an opening fix starts on that fix's dirty tree.

### The Needs-You List

A finished run ends with one list of what only the owner can settle.
The orchestrator builds it when the run ends, and puts it in the closing message ahead of the `git log origin/<branch>..HEAD` echo.
The orchestrator files nothing and proposes no issue for any item.

The list is built from the run's owner items, each item once.

- Full and section modes: the `info` findings of the final sweep's passes.
  Pass 1 re-reports every recorded owner item that still holds, and a later pass may add one.
  The orchestrator reads them from the saved `findings-sweep-<iter>.json` blocks of the validator's passes (`findings-sweep-0.json`, the opening `full-test-failure` block, holds no `info` finding and is not read) in `.ai-sessions/goal/` before the sweep-over cleanup removes them, so it builds the list first.
  The list also takes every finding the sweep's last fix round still defers when no pass followed it (the state's `deferred`), in the owner-item shape of Per Turn step 6, because no saved block holds it.
  A dropped case is listed through its owner item: each entry of the state's `dropped` is an item with `rule: simplify-dropped`, in the shape of "### Finalize-Red and Info Findings".
  An owner item bullet the sweep dropped as no longer holding is not listed, and neither is one the sweep graded `warn`.
  A fresh context after `/clear` finds no `- [ ]` and reruns the sweep, and its pass 1 reports the items again.
- Step mode has no sweep: the owner items the step's finalize added to `## Owner Items` in `.ai-sessions/notes.md`, a lesson item included (a `<base>..<head>` pair line is not an owner item).
  The list has that one source in a warm and in a fresh context: the bullets that commit added (`git show <sha> -- .ai-sessions/notes.md`, with `<sha>` from the `Commit:` line of the Finalize-Report).
  A finding that was already a bullet from an earlier run was listed when that run closed.

An item the sweep reported again is the same item as its bullet in the notes file (same file, rule, and message, or same file, line, and rule when both carry a line, as in the verdict handling above), so it is listed one time.

A non-empty list opens with the line `Needs you:` and then one numbered item per owner item, as `<owner_reason>  <file>[:<line>]` and then its message on the next line.
When there are no owner items, the list is the one line `Needs you: nothing.`

## Severity guidance

Severity follows three things: the evidence, who can reach the defect, and who consumes the file.

- **Behavior** is run-time output and any file an agent or a program loads and acts on: code, a skill, an agent prompt, a reference a skill reads, a template, a config.
- **Written** is what only a maintainer reads: comments, internal names, maintainer docs, test style.
- In a repo like this one, most of the text is behavior.

The levels:

- `block`: behavior is wrong, the validator can show it, and a user or a producer the spec or the plan names can trigger it. Triggers a fix loop. A harmless bug is the exception below.
  - Showing it means a command and its output in `evidence`, or static evidence: a `grep` or `diff` proving two loaded files state one rule differently, or that a procedure runs a command its own allowed tools do not cover.
  - A broken spec fence takes the severity the "Spec fences" table gives it: `block` for the mechanical checks, contract violations, and non-goals, `warn` for pattern or style rules and deferred items.
  - A cited rule whose violation changes run-time behavior and cannot be staged in scratch (a race, an injection path) is a `block` with `evidence.consequence` stating the consequence.
- `warn`: something written is wrong while behavior is right, or a declared skill, MCP, or linter rule is broken without a behavior change. Triggers a fix loop.
- `info`: only what needs the owner. Does not trigger a fix loop, is never applied, and carries `owner_reason`, one of three values:
  - `pre-existing-large`: the defect was there before the run, and its fix needs a design choice, crosses a spec fence, or reworks code the plan step never touched.
  - `decision`: a question the spec does not settle, or a fix that would break the plan step or a fence. A deferral a confirm upheld lands here.
  - `environment`: a declared tool could not run (`rule: mcp-unavailable`).
    A linter that cannot run stays in `notes` and is not a finding.
    The claim checker's `claim.unverified` finding carries this reason too (`claim-check-protocol.md`, "## Rules and Severity").
  The `message` says why the owner has to act.

A shown bug is a `warn` when it loses, changes, or exposes no data, blocks no action, and corrects itself (for example a counter that is off by one until the next reload).
All three must hold.
The finding carries `harmless` with the reason, a `rule`, and `{command, expect, observed}` evidence.
It is fixed in the pass that finds it, like every `warn`.
Every other shown, reachable wrong behavior stays a `block`.

Every other defect is at least a `warn`, however minor, when either of two tests holds, and either is enough:

- The run introduced it: it sits in lines the diff under review adds or changes (`git diff HEAD` for a batch, the branch diff for the sweep).
- Its fix is small: it stays inside files the batch already touched, or the validator can state it as a concrete `suggested_fix` of a few lines anywhere inside the spec's `paths:` fence.

Severity above `warn` is graded as before.

A preference is not a finding and is not reported.
A suspicion the validator has not shown is probed until it is a `warn` or `block` with evidence, or it goes in `notes` and nowhere else.

The rule is symmetrical for a defect the run can fix: a finding whose evidence shows wrong, reachable behavior is a `block`, with two exceptions.
The harmless bug above is a `warn`.
`pre-existing-large` is `info` whatever its reach: a defect in code the diff does not touch whose fix needs the owner.
`decision` is no exception: a deferred `block` stays a `block` ("### Re-Check").
The project supplies the specifics, and the plugin ships no catalog of defect types.

The verdict at the top of a findings block summarizes the worst severity present: `block` if any finding is block, `warn` if any finding is warn and none are block, `clean` if no findings or only info. `scripts/validate-findings.py` enforces this consistency.

## Class Findings

The reviewer owns the enumeration of a class; the executor does not sweep for it, except for a repeated class (Per Turn step 6).
When one rule applies at more than one site, the validator reports one finding, not one per site, with `scope: class` and the complete site list:

- `sites`: every site, as a list of strings, when the validator can list them all.
- `sites_command`: a command that prints the sites, when a list would be long or the sites move with the fix.
  A class finding carries `sites` or `sites_command`; the schema script enforces it.
- `suggested_fix` names a guard: a test that enumerates the sites, or a linter rule.
  Where nothing mechanical can enumerate them, as with prose and layout, it says "no mechanical guard fits".

The executor fixes the listed sites, adds the guard when the finding names one, and does not look for sites beyond the list (step-executor-protocol.md, "Fix Procedure"), except when the fix dispatch names a repeated class (Per Turn step 6).

The confirm pass (see "Rounds") confirms a class finding with two checks:

1. Rerun `sites_command`, or re-check each of `sites`, and compare the result with the executor's `Sites:`.
   A site that is still wrong, or a new one the rerun prints, is reported under the same `rule`.
2. Read the guard against the sites list.
   A guard that does not cover the listed sites fails confirm, and so does one that asserts a constant or compares a value with itself.
   When the finding said "no mechanical guard fits", skip this check.

A class finding that fails confirm is reported like any other finding at that pass.

## Findings schema (canonical)

The validator emits one JSON object. Top-level keys:

| Key | Type | Required | Notes |
|---|---|---|---|
| `validator` | string | yes | Agent identifier, conventionally `"bpe:validator"`. |
| `verdict` | string | yes | One of `"block"`, `"warn"`, `"clean"`. Consistency-checked against findings. |
| `iter` | integer (>=1) | yes | The fix-loop iteration this report belongs to. Starts at 1. |
| `findings` | list | yes | Zero or more finding objects. |
| `notes` | string | no | Free-form orchestrator-facing context. At most 80 words. |
| `batch` | string | goal run: yes | The batch name from the dispatch prompt (`sweep` in the final sweep). |
| `tree` | string | goal run: yes | A 40 or 64 character lowercase hex tree id: the tree the pass reviewed. |
| `probes_dir` | string | no | Absolute path of the validator's probes directory. |

Each finding object:

| Key | Type | Required | Notes |
|---|---|---|---|
| `severity` | string | yes | One of `"block"`, `"warn"`, `"info"`. |
| `owner_reason` | string | `info`: yes | One of `"pre-existing-large"`, `"decision"`, `"environment"`. Required on an `info` finding and refused on `warn` and `block` ("## Severity guidance"). |
| `file` | string | yes | Repo-relative path the finding applies to. A plan section name instead for `mcp-unavailable` findings, and for `finalize-test-failure` findings when the failing output names no test file. |
| `message` | string | yes | One-line description of the finding. At most 240 characters. |
| `line` | integer (>=1) | no | Specific line number when known. |
| `rule` | string | `block`: yes | Short rule identifier like `"temporal.non-determinism"`. A non-empty string; optional on `warn` and `info`. |
| `suggested_fix` | string | no | Concrete fix the executor can apply. |
| `reference` | string | no | URL or section pointer the user can follow. |
| `evidence` | object | block: yes (see below) | Either `{command, expect, observed}` (all strings, at most 300, 240, and 400 characters) or `{consequence}` (a string, at most 240 characters). |
| `scope` | string | no | `instance` (the default) or `class`. |
| `sites` | list of strings | class only | Every site of a class finding, complete. A class finding needs `sites` or `sites_command`; an instance finding carries neither. |
| `sites_command` | string | class only | A command that prints the sites. |
| `patch_path` | string | no | Absolute path of a trial patch in the probes directory. Comes with `patch_sha256`. |
| `patch_sha256` | string | no | 64 lowercase hex characters: the digest of the patch file. Comes with `patch_path`. |
| `harmless` | string | no | `warn` only: why the shown bug loses, changes, or exposes no data, blocks no action, and corrects itself ("## Severity guidance"). At most 240 characters. Needs a `rule` and `{command, expect, observed}` evidence. |

A `block` finding carries `evidence`: the command that was run, what was expected, and what was observed.
`{consequence}` is the form for a cited rule whose violation cannot be staged.
A linter finding carries evidence like any other: the linter command and the hit.
These rules are exempt: any `rule` starting `spec.` (the fence rules in "Spec fences"), `finalize-test-failure`, `full-test-failure`, and `mcp-unavailable`.
`iter` is the pass number; there is no separate `round` key.
`tree` and `batch` are required in a block a goal run dispatched and optional otherwise, and `rule` is required on a `block` finding.
`validate-findings.py --batch <name>` checks the first two: the block must carry a `tree` and a `batch` equal to `<name>`.

`scripts/validate-findings.py` enforces the caps.
Detail beyond a cap belongs in `suggested_fix` or `reference`, not in `message`, `notes`, or `evidence`.
The script exits 0 for a good block, 1 for a structural problem (a `block` finding with no `rule` included), 3 when only length caps are exceeded, and 4 when `--batch <name>` was given and the block has no `tree`, has no `batch`, or names another batch.
The dispatch check for exit 4 runs after the structure checks and before the caps, so a block over a cap that also has no `tree` exits 4.
On exit 3 or 4 it lists every problem on stderr and prints nothing to stdout.

### Example

```json
{
  "validator": "bpe:validator",
  "verdict": "block",
  "iter": 1,
  "batch": "schema",
  "tree": "4b825dc642cb6eb9a060e54bf8d69288fbee4904",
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
    },
    {
      "severity": "info",
      "owner_reason": "pre-existing-large",
      "file": "workflows/legacy.py",
      "rule": "temporal.non-determinism",
      "message": "Untouched legacy workflow calls datetime.now(); the fix needs a versioning decision"
    }
  ],
  "notes": "Consulted: temporal-docs MCP, temporal:temporal-developer skill"
}
```

The agent returns the block inside a fenced block tagged `findings`, with nothing after it, and `validate-findings.py` accepts the block with or without the fence lines:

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
  "batch": "schema",
  "tree": "4b825dc642cb6eb9a060e54bf8d69288fbee4904",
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
Severity follows "Severity guidance", not the linter's own level: a linter hit is `warn` unless its output shows wrong, reachable behavior, and then it is `block` with the linter command and the hit as `evidence`; it is never `info`.
The parsing and mapping procedure is step 5 of "### Procedure" and the "Linter Output Mapping" subsection of "Validator Agent Detail" below.
Linters are declared per section or per step in plan.md; see the "Tools block" section below for the declaration format.
The orchestrator passes them in the dispatch's `Linters:` field, and the validator reads plan.md only when that field is absent.
A linter that fails to run (not installed, config missing) is recorded in the block's `notes`, not emitted as a finding.

## MCP-unavailable findings

When a declared MCP cannot be loaded, the validator emits an `info` finding with `rule: mcp-unavailable` and `owner_reason: environment` so the orchestrator carries it into the finalize commit body as an `Info findings:` entry rather than leaving it only in free-text `notes`.
The `message` names the MCP that could not load and the reason when known; `file` is the plan section name, or `plan.md` when the section is unknown.
The validator still records the failure in `notes` and continues consulting the rest of the declared tools.
The finding is `info`, so it never causes a fix round the executor cannot satisfy; the fix is usually a `plan.md` Tools-block correction, or confirming the MCP is configured in the session.

## Auto-discovery fallback

The orchestrator always passes explicit MCP and skill lists. If the validator is dispatched without lists (ad-hoc human use), it falls back to:

1. Use `ToolSearch` to list available MCP servers.
2. Read available skills from the session reminder list.
3. Single judgment pass: given the diff and the candidate tools, pick at most three that apply.
4. Consult only those.

Auto-discovery never applies to linters; only the declared linters run (the dispatch's `Linters:` field, or plan.md when that field is absent).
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

A legacy plan declares `**Validator consults:**` instead of `**Tools:**`.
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

A plan with no Batch lines is refused by `/bpe:goal` (`check-artifacts.py` exits 1); add `**Batch:** single` to each section to keep the per-step loop.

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
- Executor `mode=fix` is the only mode that may start with a dirty tree (a final sweep fix may also start clean), except for the one `implement` Report return.
- Executor `mode=finalize` is the only mode that commits or pushes.
- Orchestrator never commits, never edits, never skips a confirm that "## Rounds" requires.
- All findings blocks pass through `scripts/validate-findings.py` before being acted on.

## Validator Agent Detail

### Procedure

`agents/validator.md` names the inputs and the output format and points here for the procedure.
Run these steps in order.
The orchestrator parses your final block and nothing else; anything outside it is noise.

1. Read this file once, at the top of the invocation: it is the source of truth for the findings schema ("Findings schema (canonical)"), "Severity guidance", and the dispatch state machine you live inside.
2. Parse the dispatch prompt fields (the inputs the agent file lists) and echo what you parsed in user-facing text, so the orchestrator transcript captures it.
3. Obtain the diff.
   Run `git diff HEAD` and `git diff HEAD --name-only`, or the source the orchestrator gave in `Diff source:`.
   Read the changed files in full with the Read tool; the diff alone misses surrounding context that often matters for domain rules.
   `git diff HEAD` leaves out untracked files: run `git status --short` and read every untracked file in full as part of the diff.
   Read spec.md's fences (`## Invariants`, `## Non-goals`, and the `**Deferred:**` list under `## Roadmap / phase log`), skipping any that is absent; "## Spec fences" gives the checks, severities, and `rule` identifiers.
   Read `.ai-sessions/notes.md` if it exists.
   An entry under `## Deviations` there is a documented deviation from plan.md: treat it as accepted context, not a finding (format: "## Notes File (notes.md)" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`).
4. Load the consultation tools.
   - For each `MCPs:` entry, use `ToolSearch` with `select:<name>` to load the tool schema.
     A tool that fails to load is recorded in `notes` and emitted as an `mcp-unavailable` finding ("## MCP-unavailable findings"); continue with the rest of the entries.
   - Invoke each `Skills:` entry through the Skill tool, framed as "review this diff for domain rules" and not as running the skill's main workflow.
     Capture the guidance.
   - Read the dispatch prompt's `Linters:` field, which the orchestrator fills from the section's `**Tools:**` block (Per Turn step 5).
     Only when the field is absent, read the current section's `Linters:` list from the `**Tools:**` block in plan.md, locating the section by the `Section:` field.
     Each entry is a shell command.
     A literal `none`, a missing sub-field, or a legacy `**Validator consults:**` block means no linters for this step.
   - When both the `MCPs:` and `Skills:` lists are empty, follow "## Auto-discovery fallback" and record the chosen set in `notes`.
5. Run the declared linters and map their output into findings, per "### Linter Output Mapping" below and "## Linter-sourced findings".
6. Review the diff against the spec fences first, then against the loaded guidance.
   For the fences, apply the two mechanical checks (`deps: frozen` and `paths:`) against the `--name-only` list from step 3 plus the untracked paths from `git status --short`, so a new file is checked like a changed one.
   Then judge the prose Invariants, Non-goals, and Deferred entries against the diff, emitting findings with the severities and `rule` identifiers "## Spec fences" assigns.
   For everything else, draft a finding with severity, file, message, and (when known) line, rule, suggested_fix, reference.
   Stay grounded: every finding must trace back to a specific rule from a consulted skill or MCP, to a specific fence line in spec.md, or to a contract the repo itself states (name its file and section in `reference`).
   Do not invent rules.
   - Report every finding in this pass: review the whole diff before assembling the block, and do not hold a `block` or `warn` back for a later pass ("### Thorough Passes").
   - Walk each new procedure, state machine, contract, or protocol from trigger to every exit, and report each place two files state the same rule differently.
   - When one rule applies at several sites, report one `scope: class` finding with the complete site list ("## Class Findings").
   - Hold the severity bar: a preference is not reported, a suspicion is probed until it is a finding or goes in `notes`, and `info` is only for what needs the owner ("## Severity guidance").
   - When `Previous findings:` is present, this is a confirm pass: follow "### Re-Check" (including the `finalize-test-failure` case) instead of hunting the whole diff again.
   You verify the diff against domain rules and may run the code under the probe rules; the executor's finalize run is the test gate.
7. Assemble the findings block per the schema.
   Set `verdict` to the worst severity present, and grade each finding by "## Severity guidance".
8. Validate the block.
   Pipe it through `${CLAUDE_PLUGIN_ROOT}/scripts/validate-findings.py`, with `--batch <that name>` when the dispatch carries `Batch:` (it always does in a goal run).
   Exit 0: use the canonical form it printed.
   Exit 3: only length caps were exceeded; shorten the fields named on stderr and run the script again until it exits 0.
   Exit 4: the block has no `tree`, has no `batch`, or names another batch; set `tree` to the id you recorded and `batch` to the dispatch's name, and run the script again.
   Exit 1: the structure is wrong; read the stderr message, fix the block, and retry once.
   A second exit 1 is a failure report (the `Validator-Failure:` block in "### Example").
   Keys and caps, including `evidence`, `scope`, `sites`, `sites_command`, `patch_path`, `patch_sha256`, `harmless`, and the top-level `batch`, `tree`, and `probes_dir`, are in "Findings schema (canonical)".
   A `block` needs `evidence` and a `rule`.
9. Return the validated canonical findings block as the last content of your turn, with no prose before it, no follow-up offers, and nothing after it.

### Linter Output Mapping

For each `Linters:` entry, run the command as a subprocess via Bash against the working tree. Capture stdout and stderr. Parse the output into findings per "Findings schema (canonical)" above:

- severity: `warn` unless the hit shows wrong, reachable behavior, then `block` with the linter command and the hit as `evidence` (see "Severity guidance"); never `info`.
- file: the repo-relative path from the linter's output.
- line: the line number, if the linter emits one.
- rule: the linter check ID (e.g., `vale.OverusedPhrases`, `ansible-lint.no-changed-when`).
- message: the one-line description from the linter.
- reference: the linter config path or a documentation URL, if available.

Emit these findings alongside the skill/MCP-sourced findings in the same block. If a linter fails to run (not installed, config missing), record the failure in `notes` and continue with the remaining linters; a linter that cannot run is not a hard failure.

### Re-Check

When `Previous findings:` is present:

This is a confirm pass ("## Rounds").
First rerun the probes in `Probes dir:` and confirm that each earlier `block` and `warn` is resolved, and report any that is not under the same `rule`.
Confirm a class finding by the two checks in "## Class Findings", using `Class sites:`.
When `Deferred:` is present, rule on each finding it names: read the executor's reason against the plan step and the spec's fences.
For a deferred `warn` whose reason holds (the fix would break what the plan step says, or a fence), report the finding once more as `info` with `owner_reason: decision` under the same `rule`, with the conflict in `message`, so it is recorded and no further fix round is spent on it; the owner settles a plan that conflicts with a review.
A deferred `block` is never regraded to `info`, whatever the reason ("## Severity guidance"), so report it again as `block` with the conflict in `message`, and a `block` still open at pass 4 stops the run for the owner.
When the reason does not hold, report the finding again at its severity and say in `message` why the deferral is wrong.
A `Deferred:` entry of the form `<file>: <reason>` names a defect the executor found itself and no earlier finding.
Read the file and the reason against the plan step and the fences, the same way.
When the reason holds, report it as `info` with `owner_reason: decision` and `rule: executor-deferred`, with the conflict in `message`.
When it does not, report it as `warn` (or `block` with evidence) under that rule, and say in `message` why the deferral is wrong.
When `Dropped:` is present, rule on each entry: read spec.md and the plan step.
When either names the case, or the code does not fail safely and tell the user, report a `block` under `rule` `simplify.dropped-case` with evidence; a drop that holds draws no finding.
Then read the fix delta (`git diff <base> <head>`, from `Fix delta:`) in full and review what the fix added or changed with the same care as new work, because a fix can break a rule somewhere else.
Raise findings only on the delta, on what is still open, or on a reproduced, reachable bug you meet; do not hunt the rest of the diff again.
When a finding sits in the last fix's lines (inside `git diff -U3 <base> <head>` of `Fix delta:`), name the cause and say in `suggested_fix` what could be deleted or merged so that it cannot happen; suggest a patch only when nothing can be removed.
A `finalize-test-failure` finding in `Previous findings:` came from the orchestrator after a red finalize test run.
To confirm it resolved, rerun the failing test under the probe rules, then read the fix delta and review the diff as usual.

### Thorough Passes

Report every finding in this pass.
Review the whole diff, every step of the batch, before you assemble the block, and report each `block` and `warn` you find.
Do not stop at the first finding, and do not hold one back for a later pass: each extra pass costs a full fix round, and the batch has four passes at most.

Walk each new flow end to end.
When the diff adds or changes a procedure, a state machine, a contract, or a protocol, trace it from its trigger to every exit against the rules it touches elsewhere in the repo.
Report each place where two files now state the same rule differently.

Hold the severity bar while you do.
A thorough pass is still a grounded one: a preference is not reported, and a suspicion you have not shown is probed or goes in `notes`, per "Severity guidance" above.

### Anti-patterns

- Do not report style nits the consulted skill or MCP does not actually call out. Grounded findings only.
- Do not break the probe rules: every file you write lives in your probes directory, and no git command changes repo state. See "## Probes and the Scratch Copy".
- Do not emit findings without a `rule` for `block` severity. Block-level findings must name the rule they violate so the user can verify the call.
- Do not report `info` for anything but what needs the owner, and never without an `owner_reason`. A preference or an unshown suspicion is not a finding.
- Do not ration findings across passes.
  One thorough pass costs less than three partial ones, and a finding you saw and held back is the most expensive kind.
- Do not edit the diff. You have no write tools; if you find yourself wanting to, you have misread the protocol.

### What the Orchestrator Does with Your Output

The orchestrator validates your block, reads `verdict`, and does one of these:

- dispatches `step-executor mode=fix` with your findings (verdict `block` or `warn`), then confirms the fix with another pass unless its delta was confined,
- stops with Failure (a `block` at pass 4),
- dispatches `step-executor mode=finalize` (verdict `clean`, or only `info` findings present),
- drops your block and dispatches you again with the same `Iteration:` when `validate-findings.py --batch` exits 4 or `check-block` finds it stale or untied (once per pass, Per Turn step 5).

This is documented elsewhere in this file ("Rounds"). If your understanding of any step in the agent drifts from this file, this file wins.
