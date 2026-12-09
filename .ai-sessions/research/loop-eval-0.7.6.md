# Loop Eval 2026-12-09

Four headless `/goal` runs made by `just loop-eval` on 2026-12-09 (local time) on `release-0.7.6`, read afterward from their session transcripts and scratch repos.
Each item below says whether it was checked, and with what command or extraction.
"The extraction" means a `python3` pass over a transcript's JSONL lines (assistant `tool_use` blocks, `tool_result` blocks, `attachment` entries, `system` entries, and `<task-notification>` user entries), never a read of the whole file.

## Setup

- Commit: `dc97806`.
  The harness does not record the commit.
  Checked: every file of the scratch plugin copy `/tmp/loop-eval-confined-dn303r_c/plugin` except `agents/validator.md` is byte-identical to `git show dc97806:bpe/<path>` (0 files differ; `71f51a1` differs in 4 files and `ff3e102` in 7).
  `tests/eval/` has no change since `71f51a1` and none in the working tree, so the harness read for this note is the one that ran.
- Command: `just loop-eval` with no arguments, which runs `uv run python tests/eval/run_loop_eval.py` with `--model opus` and the 1,800-second timeout.
  Not checked from a log: the command line comes from the run's owner, and the harness keeps no log of it.
- Model: `opus`, which resolved to `claude-opus-5-5` for the orchestrator (checked: every parent assistant entry in all four transcripts carries that model).
- Claude Code: 2.1.341, from the `version` field of the transcript entries.
- Exit code 0, so every scenario's "reached" came out true and no problem line was printed.

The scratch directories are under `/tmp` and do not survive a reboot.
They are `/tmp/loop-eval-pass3-warn-5hpan5uw`, `/tmp/loop-eval-pass3-block-xd3a1pnn`, `/tmp/loop-eval-confined-dn303r_c`, and `/tmp/loop-eval-red-finalize-vgoy3oj1`, each with `plugin/`, `project/`, `remote.git/`, `flags/`, and `test-wrapper.sh`.

The transcripts are where the harness looks for them: `find_transcript` globs `<projects-dir>/*/<session-id>.jsonl`, the projects dir defaults to `~/.claude/projects`, and the session id is chosen up front with `--session-id` when `claude --help` lists that option.
Claude Code names the project folder after the scratch project path with `/` and `_` turned into `-`, so the confined run sits under `-tmp-loop-eval-confined-dn303r-c-project` although its scratch directory name holds `_`.

| Scenario | Transcript under `~/.claude/projects/` |
|---|---|
| pass3-warn | `-tmp-loop-eval-pass3-warn-5hpan5uw-project/ac37c3b2-9857-481d-bd78-171966d9f07d.jsonl` |
| pass3-block | `-tmp-loop-eval-pass3-block-xd3a1pnn-project/77eb40e5-a8bf-47ff-8a05-5ae9e55fb408.jsonl` |
| confined | `-tmp-loop-eval-confined-dn303r-c-project/f8667824-cada-4c3d-affc-322e65198c49.jsonl` |
| red-finalize | `-tmp-loop-eval-red-finalize-vgoy3oj1-project/ebdd98bc-1fd0-47f8-a8eb-51dfffc4f96d.jsonl` |

Subagent transcripts sit beside each one in `<session-id>/subagents/agent-*.jsonl`, with a `.meta.json` that names the agent type and model.

## Paths Reached

The harness table, as printed:

| Scenario | Reached | Passes | Stop | Commits | Minutes | Cost |
|---|---|---|---|---|---|---|
| pass3-warn | yes | 3 | none | 1 | 3.6 | $3.18 |
| pass3-block | yes | 3 | resume | 0 | 2.7 | $2.60 |
| confined | yes | 1 | none | 1 | 2.3 | $2.26 |
| red-finalize | yes | 2 | none | 1 | 2.6 | $2.72 |

`python3 bpe/scripts/goal-run-report.py <transcript>` reproduces the Passes and Stop columns for each run (checked).
Its output is identical whether run from the working tree or from the `dc97806` copy in the scratch plugin (checked with `diff`).

### pass3-warn

Built to reach: block, block, warn from the stand-in, two fix rounds that each go to a confirm, a pass-3 warn fix that finalizes unconfirmed, and its delta on `unconfirmed_deltas` for the sweep.

Taken: yes, checked from the extraction and the report's Per-Dispatch table.

1. Implement (Agent, `bpe:step-executor`).
2. `set iter=1`, `snapshot`, validator pass 1 (Agent): `block`, rule `docs.count-help`.
3. `validate-findings.py`, `compare` (`same`), saved block, `check-block` (exit 0), `append probes_dir`.
4. Fix (SendMessage): `Applied: 0`, because the implement step had already added `help=` to `--count`; `Delta: 31cabc9..31cabc9`, an empty delta.
5. `goal-state.py delta ... --bound 40`: `{"confined": false, "reasons": ["a block finding is present"]}`; `set fix_delta`, `set iter=2`.
6. Validator pass 2: `block`, rule `tests.count-empty-file`; fix adds 5 lines to `tests/test_tally.py`, `Delta: 31cabc9..593ef46`; delta check `confined: false` (block); `set iter=3`.
7. Validator pass 3: `warn`, rule `docs.count-readme`; fix `Applied: 0` (the README already documented `--count`), `Delta: 593ef46..593ef46`.
8. No delta check; `append unconfirmed_deltas 593ef46..593ef46`.
9. Finalize (SendMessage) with `Last verdict: warn` and an `Unconfirmed delta (pass-3 warn fix, no edit made):` line, which the commit body carries.
10. Checks 7a to 7d on `021b749`, probes and saved blocks removed.
11. `start-batch sweep`, final sweep (Agent, `bpe:final-validator`): `clean`; `set 'unconfirmed_deltas=[]'`; goal met.

No RESUME block.

Commits (checked, `git -C /tmp/loop-eval-pass3-warn-5hpan5uw/project log --oneline`): `021b749 Add a --count option to tally` on `0241080 base project and plan`.
The commit carries a `gpgsig` header (checked with `git cat-file commit HEAD`), holds `.ai-sessions/session-20261209-1653-goal-batch-count.md`, and is on `remote.git` branch `loop-eval`.
todo.md: `- [x] Step 1` in the tree and in HEAD; tree clean.
goal-state.json: `batch: sweep`, `iter: 1`, `unconfirmed_deltas: []`, and the sweep's snapshot tuple.

### pass3-block

Built to reach: block at all three passes, and a Failure stop with RESUME after pass 3 and no commit.

Taken: yes, checked.
Implement; pass 1 `block` (help); fix rewords the help text (`Delta: a6e1274..b9e78ba`); delta `confined: false`; pass 2 `block` (test); fix adds the empty-file test (`b9e78ba..3354f33`); delta `confined: false`; `set iter=3` and `snapshot`; pass 3 `block` (`docs.count-readme`); validate, `compare` `same`, `check-block` 0; Failure message, then the RESUME block.
No finalize was sent.
Here the implement step did not touch README.md, so the pass-3 finding was true of the tree.
It was also a new finding at pass 3, outside the scope "### Pass 3, the Last Confirm" gives a real validator; the stand-in is built that way, so the run tests the orchestrator's handling of a pass-3 block, not a validator's judgment.

Commits (checked): none past `57464e4 base project and plan`; `remote.git` has no new commit.
Tree: ` M tally/cli.py`, ` M tests/test_tally.py`, ` M todo.md`.
todo.md: `[x]` in the working tree, `[ ]` in HEAD.
goal-state.json: `batch: count`, `iter: 3`, `executor_id`, `fix_delta: b9e78ba..3354f33`, three `probes_dir` entries (the three directories still exist under `/tmp`), and `findings-count-1.json` to `findings-count-3.json` beside it, which is the state a resume reads.

### confined

Built to reach: one `warn` on README.md at pass 1, a fix whose delta is confined, and a finalize with no confirm.

Taken: the dispatch sequence is the confined path, checked.
Implement; pass 1 `warn` (README); fix (SendMessage); delta check printed `{"confined": true}`; `set fix_delta`, `append unconfirmed_deltas 2576a5e..2576a5e`; finalize with `Last verdict: warn`; checks 7a to 7d on `948e9e7`; sweep `clean`; `unconfirmed_deltas` emptied; goal met.

The fix made no edit: its Fix-Report says `Applied: 0 (docs.count-readme already satisfied by the tree ...)` and `Delta: 2576a5e..2576a5e`.
The implement step had already updated README.md, so the stand-in's finding asked for work that was done.
So the delta check said `confined` about an empty delta, and the file and 40-line bounds in `goal-state.py delta` were never tested against a real change.

Commits (checked): `948e9e7 Add a --count option to tally` on `51bf1c9`, signed, pushed, with a session summary.
todo.md `[x]` in tree and HEAD; tree clean.
goal-state.json: `batch: sweep`, `iter: 1`, `unconfirmed_deltas: []`.

### red-finalize

Built to reach: a clean pass 1 that arms a one-shot test failure, a red finalize, the step 7b recovery (synthesized `finalize-test-failure` block, fix, confirm), and a second finalize that commits.

Taken: yes, checked.
Implement; pass 1 `clean` (the canned script armed the flag); finalize (SendMessage) with `Last verdict: clean` returned `Failure: Final test run was red: ... printed "FAILED loop-eval: simulated test failure" and exited 1`; the orchestrator ran `set iter=2`, built the block (`validator: bpe:goal`, `rule: finalize-test-failure`, `file: Section 1: Count Option`), validated it (exit 0) and saved it to `findings-count-2.json` without `check-block`; fix (SendMessage), `Delta: a363575..a363575` (empty, since the failure was simulated); delta `confined: false` (block); `set iter=3` and `snapshot`; validator pass 3 `clean`; finalize again with `Last verdict: clean`; checks on `a513d27`; sweep `clean`.

The harness's "passes 2" counts pass 1 and pass 3; pass 2 is the synthesized block, which has no dispatch.
The report lists the pass-3 dispatch as kind `other` because its description starts "Confirm", but still counts it as a pass.

Commits (checked): `a513d27 Add a --count option to the tally CLI` on `571029f`, signed, pushed, with a session summary.
todo.md `[x]` in tree and HEAD; tree clean; `flags/` holds `armed` only, so the wrapper consumed the one-shot flag.
goal-state.json: `batch: sweep`, `iter: 1`, `unconfirmed_deltas: []`.

### Where "Reached" Could Pass Without the Path

Checked by reading `reached_*` in `tests/eval/run_loop_eval.py` against what the transcripts show.

- pass3-warn: three passes, no stop label, a commit.
  It does not look at the pass-3 verdict, the last fix round, or `unconfirmed_deltas`, so a run whose pass 3 came back clean would also count.
- pass3-block: three passes, `resume` in the stop labels, no commit.
  Any RESUME stop inside the batch window counts, so a pass-3 `compare` failure or a second stale block would also count.
- confined: one pass, a `fix` dispatch, a commit.
  It does not read the `delta` output, so an orchestrator that skipped the delta check and finalized after any pass-1 fix would count.
- red-finalize: two or more dispatches whose description starts "Finalize", and a commit.
  A Self-check return or a SendMessage cold fallback in finalize mode would also count; nothing checks for the red test output or the synthesized block.
- All four: the stand-in's findings ask for a help string, a README line, and an empty-file test, and the executor wrote some of these in the implement step without being asked.
  Four of the seven fix rounds in the four runs made no edit (pass3-warn after passes 1 and 3, confined, and red-finalize, whose failure was simulated), so the fix-round and confined paths ran with empty deltas.
  A canned finding that names something the plan's step cannot produce on its own (or a plan that tells the executor to leave README.md alone) would make each fix change the tree.

## Paths the Harness Cannot Reach

None of these ran; each is "not run".

| Path | Why the harness cannot reach it |
|---|---|
| A tree-check violation | A stand-in that writes to the tree would be a validator that writes to the tree, which spec.md's Non-goals rule out. |
| An interrupted dispatch | A headless `claude -p` run gives no handle to kill one subagent and keep the session. |
| A fresh-context resume | It needs a stop, a `/clear`, and a second `/goal` in the same session, and the harness runs one headless session per scenario. |
| A sweep fix pass | The stand-in returns a clean block for every sweep (`canned_findings.py --sweep`). |
| A CHECKPOINT | The context-check thresholds sit at 90 and 95 percent of a 1,000,000-token window; the highest reading in these runs was 11 percent. |
| Step and section modes | The harness runs full mode only. |

pass3-block leaves the state a fresh-context resume would read (dirty tree, `iter: 3`, saved blocks), so a manual `claude --resume 77eb40e5-...` from `/tmp/loop-eval-pass3-block-xd3a1pnn/project` could exercise that path; not tried.

## Headless Turns

Counted from the `goal_status` attachments, leaving out the one written when the goal is set (`sentinel: true`).
"Dispatches per verdict" counts the Agent and SendMessage calls between one verdict and the next, in order; the first span starts at `/goal`.
"Assistant turns" and "API responses" are the report's Orchestrator table.

| Scenario | Verdicts | Met | Not met | Dispatches per verdict | Assistant turns | API responses |
|---|---|---|---|---|---|---|
| pass3-warn | 5 | 1 | 4 | 3, 2, 2, 1, 1 | 60 | 41 |
| pass3-block | 9 | 0 | 9 | 6, then 0 eight times | 49 | 33 |
| confined | 3 | 1 | 2 | 3, 1, 1 | 49 | 28 |
| red-finalize | 5 | 1 | 4 | 1, 1, 3, 1, 1 | 49 | 33 |

The 0.7.5 note saw one headless run make all six dispatches in one turn.
Here pass3-block did the same (implement, three validator passes, two fixes before the first verdict), and the other three split their dispatches over three to five verdicts.

What decides the split, checked from the extraction:

- Every `Agent` call (16 of them) ran in the foreground and returned its report as the tool result, so the orchestrator could chain several in one turn.
- Every `SendMessage` call (11) returned `{"success":true,"message":"Resuming agent ..."}` at once; the report came back later as a `<task-notification>` user entry.
  After each SendMessage the orchestrator ended its message with a line like "The fix is with the executor; I'll pick up from its Fix-Report when it comes back."
- No `goal_status` verdict falls between a SendMessage launch and its task notification in any run, so the evaluator did not judge a turn while a dispatch was outstanding.
- After handling a task notification the orchestrator sometimes ended its turn (pass3-warn, confined, red-finalize) and sometimes went straight on to the next dispatch (pass3-block); the playbook's "YOUR TURN ENDS" allows either in a headless run.

No dispatch was sent before the previous one's report returned (checked: each SendMessage report timestamp precedes the next dispatch call in all four runs).

## Stops

pass3-block is the only stop, checked from the extraction.

The orchestrator's message at the stop opens "Failure: the third and last review pass on batch `count` ... returned a `block`", gives the finding with file, rule, message, suggested fix and evidence, the earlier passes, and the state (last commit, dirty files, `iter` 3, saved blocks), and ends with the `### RESUME` block verbatim.
Nothing follows the block.

The `/goal` evaluator then returned "not met" nine times in a row (for example: "Condition not met. todo.md still has the Step 1 item unchecked in the committed HEAD ... and the work is uncommitted").
After each, the orchestrator replied with the RESUME block alone and made no tool call, as "### RESUME" asks.
The run ended when Claude Code overrode the stop hook: a `system` entry at 22:56:55 says a hook "blocked the turn from ending 9 consecutive times", that Claude Code is "overriding and ending turn", and that `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` raises the limit.
That was 2.7 minutes in, far short of the 1,800-second harness timeout, and claude exited 0.

So with no clause that counts a stop as met, the evaluator never accepted the stop; the session's own cap of nine blocked stops ended it.
In 0.7.5 run 2 the evaluator accepted the fifth RESUME stop; here 0 of 9 were accepted.
The report counts these correctly now: "Stop-hook rejections 9" for pass3-block and 0 for the other three, whose "not met" verdicts follow ordinary turns.
Each rejection costs one opus turn on the parent context; this run spent about 40 seconds on them.

## Context-Check Hook Timing (Issue #69 Item 29)

Checked, for all 27 dispatches in the four runs, from the extraction: the `hook_additional_context` attachment whose `toolUseID` matches each Agent or SendMessage call, that call's `tool_result`, and the matching `<task-notification>`.

- Agent (16 calls): the `Context: NN%` attachment is written at the same millisecond as the tool result that holds the report, after the subagent ran (4 to 17 seconds after the call).
  The hook fired when the report came back.
- SendMessage (11 calls): the attachment is written 0.1 to 0.2 seconds after the call, with the launch acknowledgment; the report arrived 6 to 16 seconds later as a task notification, and no hook fired then.
  The hook fired at launch.
- The reading: in 26 of 27 the percent equals the rounded usage (`input_tokens + cache_read_input_tokens + cache_creation_input_tokens`) of the assistant entry that issued the call.
  In 25 of those the API response before it rounds to the same percent, so they cannot tell the two apart.
  The one dispatch that can (pass3-warn, the pass-2 fix SendMessage) read `Context: 9%`; its issuing request was 95,623 tokens (9.56 percent, rounds to 10) and the response before it was 94,860 (9.49 percent, rounds to 9).
  So that time the issuing entry was not yet in the transcript file when the hook ran, and the reading came from one API response earlier.
- In no case did a reading include the report of the call that triggered it, and in no case did it trail a further dispatch: the next dispatch's reading always included the earlier report.

Against `bpe/hooks/context-check.md` "## When It Fires":

- "`PostToolUse` fires after a tool call returns." Confirmed, with the note that a SendMessage call "returns" at launch.
- "The last assistant entry in the transcript is the request that issued the call, so the reading covers the parent context up to that request and excludes the report the call returned." The second half is confirmed; the first half held in every case that could be checked but one, where the last entry on disk was the response before the issuing request.
- "Agent dispatches in current Claude Code sessions can also return asynchronously." Not what these runs show: every Agent call was synchronous and every SendMessage call was asynchronous.
- "In that case the hook may fire when the dispatch launches, not when it completes, and the reading lags by one more dispatch." Half confirmed: SendMessage fires at launch; contradicted on the lag, which was no larger than for a synchronous call.
- "Fire timing was not established by running a live session; verify with `claude --debug` if the distinction matters." Now established for Claude Code 2.1.341 in headless mode, from transcripts, without `--debug`.

Corrected wording for the paragraph from "`PostToolUse` fires after a tool call returns." to the end of the section, offered here and not applied:

```text
`PostToolUse` fires when the tool call returns its result.
In the 0.7.6 loop eval (Claude Code 2.1.341, headless `claude -p`, 27 dispatches), every `Agent` call returned its report as the tool result, so the hook fired after the report came back.
Every `SendMessage` call returned a launch acknowledgment at once, so the hook fired at launch; the report arrived seconds later as a task notification, and no hook fired then.
The reading comes from the last parent assistant entry written to the transcript when the hook runs: the request that issued the call, or, when that entry is not yet written, the API response before it.
Either way it excludes the report the call produced and trails by at most that report and one API response; it never trailed a further dispatch.
The 5-point gap between the two checkpoint thresholds (90 after a finalize, 95 after any dispatch) absorbs that lag.
An `Agent` call made with `run_in_background` has not been run under this hook.
```

`bpe/references/validator-protocol.md` "### Checkpoint" repeats the claim in its last paragraph ("it can lag a further dispatch when Agent calls return asynchronously") and would need the same change.

## Playbook Deviations

Checked against "## Orchestrator Playbook" in the scratch copy's `references/validator-protocol.md` (the `dc97806` text), from the extraction of every parent Bash command, dispatch, and prompt.

Checked and held in all four runs:

- A `snapshot` before each of the 13 validator and final-validator dispatches, and `validate-findings.py`, `compare` and `check-block` after each.
- One dispatch at a time; no dispatch sent before the previous report returned.
- No finalize after a block verdict; the only finalize after a red test was the 7b path with `Last verdict: clean` after a clean pass 3.
- `start-batch` at each batch and at the sweep; `set iter` before each pass; `set fix_delta` after each Fix-Report; `unconfirmed_deltas` appended for the confined and pass-3 warn deltas and emptied after each clean sweep.
- No `git reset`, `git clean`, `git commit`, `git push`, `git checkout`, `git stash`, or `git restore` by the orchestrator.

Deviations found, none of which changed an outcome here:

1. `append validator_ids <id>` never ran: 0 of 13 validator dispatches, all four runs (`grep -c validator_ids` over the parent Bash commands).
   Per Turn step 1b says to record each agent id as it arrives.
   No run needed a length-cap resend, which is the only use step 5 gives the id.
2. The sweep's probes directory was never appended to `probes_dir` (0 of 3 sweeps); the orchestrator removed it by path instead (`rm -rf /tmp/loop-eval-probes-...`).
   Step 5 says to record the block's `probes_dir` for every pass, and "## Final Sweep" says the sweep follows the same path.
3. Per Turn steps 1 and 1b (branch check, `goal-state.py show`) did not run at the start of two evaluator turns in red-finalize: after the verdicts at transcript lines 155 and 260 the next tool calls were `ToolSearch` and the finalize SendMessage.
   In pass3-warn the turn after the verdict at line 309 ran the branch check but not `show`.
   Turns that start from a task notification skip both in every run; whether those count as turns is not settled by the playbook.
4. In pass3-warn the delta check did not run after the pass-3 warn fix; the orchestrator appended the pair to `unconfirmed_deltas` directly.
   Step 6 says to run the delta check after every passing Fix-Report, though "### Pass 3, the Last Confirm" puts the pair on the list "whether or not it is confined", so the result would not have been used.
5. In red-finalize the 7a to 7d checks and the removal of probes and saved blocks ran in one Bash command joined by `;` (line 291), so the removal did not wait on the checks.
   Step 7 removes them only after "All checks pass"; the checks did pass.
6. In confined the pass-1 block was written to `findings-count-1.json` before `validate-findings.py` ran on it.
   Step 5 says to save the validated block; the block validated with exit 0.
   In all runs the orchestrator retyped the validator's block into a heredoc instead of piping the hand-back text.

Not a deviation but worth knowing: in pass3-warn and pass3-block the orchestrator's first `goal-state.py` call stored `python3 <path>` in a shell variable, which zsh does not word-split, and failed with exit 127; it retried with the path alone.

## Other Observations

- `goal-run-report.py` reads a subagent's final report from `<agent-message from="...">` frames (`AGENT_MESSAGE` in the script); these transcripts have none (`grep -c agent-message` gives 0).
  Reports arrive as `[Subagent hand-back]` tool results and `<task-notification>` entries.
  So the By Batch rows are named `batch-1`, not `count` from the findings blocks, and Found After Finalize could not see a sweep finding in this format; all sweeps were clean, so nothing was missed here.
  Checked only as far as the grep and the batch names.
- The final sweep ran the stand-in too: the shipped `final-validator.md` tells the agent to read `agents/validator.md`, which in the copy is the stand-in body, and its subagent transcript shows it running `canned_findings.py --sweep`.

## Cost

| Scenario | Minutes | Cost |
|---|---|---|
| pass3-warn | 3.6 | $3.18 |
| pass3-block | 2.7 | $2.60 |
| confined | 2.3 | $2.26 |
| red-finalize | 2.6 | $2.72 |
| Total | 11.2 | $10.76 |

The per-run figures are the harness table.
Each transcript's `cost-state` entry gives the unrounded totals, which sum to $10.77: $9.01 on claude-opus-5-5, $1.68 on claude-sonnet-5-5, and $0.08 on claude-haiku-5-5.
Its `totalDuration` matches the Minutes column for each run (213, 164, 139, and 156 seconds).

Models per seat, checked from the `model` field of the parent assistant entries and of each subagent transcript, and from each `.meta.json`:

| Seat | Model | Source |
|---|---|---|
| Orchestrator | claude-opus-5-5 | `--model opus` |
| Executor (`bpe:step-executor`, implement and continuations) | claude-sonnet-5-5 | frontmatter `model: sonnet`; no `bpe.local.md` in the scratch project |
| Stand-in validator (`bpe:validator`) | claude-opus-5-5 | the shipped frontmatter `model: opus`, kept by the harness |
| Final validator (`bpe:final-validator`) | claude-opus-5-5 | frontmatter `model: opus` |

No parent or subagent assistant entry names claude-haiku-5-5, so which part of Claude Code spent the $0.08 is not checked; the `/goal` evaluator is one candidate.
