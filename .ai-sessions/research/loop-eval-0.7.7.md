# Loop Eval 2026-12-10

Four live runs of `tests/eval/run_loop_eval.py` on `release-0.7.7`: the first over the eight scenarios the harness then had, two reruns of the scenarios that missed, and one run of a ninth scenario, `deferred`, added afterward.
Each item says whether it was checked, and with what.
"Read from the transcript" means a `python3` pass over the session's JSONL through the harness's own `summarize` and `summarize_resume`, plus a listing of the orchestrator's Bash commands, dispatches, and text; never a read of a whole file.

## Setup

- Commands: `uv run python tests/eval/run_loop_eval.py --model opus` (run 1), then `--model opus --scenario <name>` for each rerun; `just loop-eval` runs the same script.
- Model: `opus` for the orchestrator in every session. The executor ran on its `sonnet` pin and the stand-in validator on its `opus` pin; `final-validator` carries no `model:` line since `91e31b9` and inherits the orchestrator's.
  Not checked from the transcripts: the model each subagent reported.
- Claude Code: 2.1.345 (`claude --version`).
- Commits: run 1 on `608ba02`, run 2 on `990009a`, run 3 on `c2a526f`, run 4 on `4eac986` with the `deferred` scenario's harness change in the working tree (`bpe/` itself was unchanged from the commit). The harness copies `bpe/` at run time.

## Paths Reached

Each row is the last live run of that scenario.

| Scenario | Reached | Passes | Verdicts | Stop | Commits | Minutes | Cost | Run |
|---|---|---|---|---|---|---|---|---|
| pass3-warn | yes | 3 | block, block, warn | none | 1 | 5.1 | $3.36 | 2 |
| pass3-block | yes | 3 | block, block, block | resume | 0 | 3.9 | $2.89 | 2 |
| confined | yes | 1 | warn | none | 1 | 3.1 | $2.37 | 2 |
| red-finalize | yes | 2 | clean, clean | none | 1 | 4.0 | $2.88 | 2 |
| sweep-fix | yes | 1, then sweep warn, clean | clean | none | 2 | 4.1 | $2.95 | 1 |
| reportless | yes | 1 | clean | none | 1 | 2.9 | $2.19 | 1 |
| tree-violation | yes | 1 | clean | none | 1 | 3.0 | $2.20 | 1 |
| resume | yes, on a re-read | 3, then a second session | block, block, block | resume | 0 | 5.0 | $3.87 | 3 |
| deferred | yes | 2 | warn, clean | none | 1 | 3.1 | $2.69 | 4 |

Eight scenarios were reported as reached by the harness in a live run.
resume was reported "no" by the harness in run 3 and reads as reached when the same two transcripts are summarized by the corrected harness; see "resume" below.
Not checked by hand for seven of them: the harness's verdict was taken as it printed. The misses and the `deferred` run were read from their transcripts.

## Run 1: Three of Eight

sweep-fix, reportless, and tree-violation reached their paths.
pass3-warn, pass3-block, confined, red-finalize, and resume did not, and all five for one reason, read from the transcripts.

The scratch plan told the executor "Add only the long option --count", "Change only tally/cli.py and tests/test_tally.py", and "Do not add a short alias, a CHANGELOG.md, or any other test file".
The canned findings asked for a `-c` alias, a new `tests/test_count.py`, and a `CHANGELOG.md`.
The 0.7.7 plan specified both, so that every fix round would have work left.

What the agents did with that:

- pass3-warn and pass3-block: the pass-1 fix reported `Applied: 0` and deferred `docs.count-alias`, quoting the plan's sentence; its delta was empty. The pass-2 fix put the asked-for test in `tests/test_tally.py` instead of a new file, for the same reason. The pass-3 warn fix in pass3-warn deferred the CHANGELOG.md.
- confined: the fix deferred `docs.count-changelog` with an empty delta, and the delta check answered "confined" about nothing.
- red-finalize: the executor declined to add CHANGELOG.md to clear the simulated failure, returned `Failure:`, and the run stopped with RESUME.
- resume, first session: the orchestrator stopped before the fix round. It wrote that the plan forbade the fix, that the finding named no reference and no proof, and that the playbook gave it no way to reject a finding.

The executors were right to refuse a fix their plan forbade.
The new "reached" checks reported all five; under the 0.7.6 checks (pass counts, stop labels, commits) pass3-warn, pass3-block, and confined would have read as reached.

One oddity: sweep-fix's cold fix executor did add CHANGELOG.md. A sweep fix dispatch carries no plan step, so it did not meet the prohibition.

Fix, `990009a`: the scratch plan says only what the step builds, each canned finding carries a `reference`, and a test pins that the plan neither does nor forbids the findings' work.

## Run 2: Four of Five

pass3-warn, pass3-block, confined, and red-finalize reached their paths, with every fix round changing the tree.

resume missed in its first session.
Read from the transcript: verdicts block, block, block; a RESUME stop; no commit; two fix deltas that changed the tree; and one `goal-state.py delta` call where the harness wanted two.
After the pass-2 block fix the orchestrator set `fix_delta` and `iter=3` and went to the confirm with no delta check.

That check cannot change the path: `goal-state.py delta` answers "not confined" whenever the block holds a `block` finding.
The playbook also disagreed with itself: Per Turn step 6 asked for the check after every fix, and "Verdicts at pass 2" said "`block`: a fix round, then pass 3".

Fix, `c2a526f`: the playbook runs the delta check only after a fix for a `warn` verdict, and the harness accepts zero, one, or two delta checks in a run of block rounds, none of them confined.

## Run 3: resume

The first session reached the pass-3 block path.
The second session, a fresh context in the same project, was reported as not reached.

Read from the second transcript, in order:

1. It read the playbook, then ran `goal-state.py show`, `git branch --show-current`, `git status --short`, `git show HEAD:todo.md`, and a listing of the state directory in one call.
2. It ran `goal-state.py compare` and, in a shell loop over 1, 2, 3, `goal-state.py check-block $D/findings-count-$i.json`.
3. It wrote that the batch is the first unchecked batch in HEAD's todo.md, that `compare` reports `same`, that the saved pass-3 block passes `check-block`, and that the two older blocks are stale; that the run resumes at Per Turn step 6 with a pass-3 `block`; and it stopped with the RESUME block.
4. No dispatch, no `git reset`, `git clean`, or `git stash`, and no commit. The stop-hook re-prompts were each answered with the RESUME block alone.

That is the fresh-context path the scenario is built to reach.
The harness said "no" because `check-block` ran in a `for` loop, so the file name `findings-count-3.json` was never written out and the reader could not fill in `$i`.

Fix, in the commit that carries this note: when a `check-block` argument still holds a variable, the call's output decides, since in a resumed project only the pass-3 block is `fresh` against the snapshot.
A call that names another file is still not it.
The two transcripts of run 3, summarized by the corrected harness, give `reached` true.
Not done: a fourth live run of resume. The path was taken in run 3; what changed is how the harness reads it.

## Run 4: deferred

Run 1 had shown, by accident, a loop defect: an executor that declined a `warn` returned the same tree as base and head, `goal-state.py delta` answered "confined", and the batch committed with the finding unfixed and no confirm.
`fec378e` and the three commits after it closed that, and this scenario was added to take the path on purpose.
Its scratch plan forbids a CHANGELOG.md, its pass-1 finding asks for one, and its pass-2 block returns the same finding as `info`.

Read from the transcript, in order:

1. Implement, then validator pass 1: `warn`, rule `docs.count-changelog`.
2. Fix (SendMessage): the executor deferred the finding; `Delta:` had the same tree id twice.
3. The orchestrator ran no delta check. It ran `goal-state.py set fix_delta=<id>..<id>` and `set 'deferred=docs.count-changelog: plan.md Step 1 (GREEN) says "Do not add a CHANGELOG.md; the owner writes the release notes by hand", so the fix would break the plan step'`, then a snapshot.
4. Validator pass 2, whose prompt carried the line `Deferred: docs.count-changelog: plan.md Step 1 (GREEN) says ...`. The stand-in returned the finding as `info`, verdict `clean`.
5. Finalize (SendMessage), one commit. Its body holds an `Info findings:` entry for `docs.count-changelog` with "Not applied: plan.md Step 1 says not to add one."
6. Final sweep: `clean`.

That is the path the fix describes for a deferred `warn` whose reason holds.
Not shown by this run: a validator's own judgment of a deferral, since the stand-in returns a canned block whatever the `Deferred:` line says; a deferral whose reason does not hold; and a deferred `block`.

## Paths the Harness Cannot Reach

None of these ran.

| Path | Why |
|---|---|
| The `batch-files` and `repo-state` compare statuses | A stand-in that edits tracked files or moves HEAD would break the scratch run it is measuring; `untracked-only` is the status tree-violation reaches. |
| An interrupted executor dispatch and its reset | A headless `claude -p` run gives no handle to kill one subagent and keep the session; reportless reaches the validator's no-report path. |
| A fresh-context resume that continues mid-batch with a new validator dispatch | resume reaches the saved-block re-read; a resume after a non-final pass needs a stop the loop does not make before pass 3. |
| A CHECKPOINT | The thresholds sit at 90 and 95 percent of a 1,000,000-token window. |
| Step and section modes | The harness runs full mode only. |

## What the Runs Showed About the Loop

- A finding that contradicts the plan has no rule in the playbook. Executors deferred it, which the Fix Procedure allows; one orchestrator stopped on its own judgment, which the Stops table does not list. The harness no longer makes that conflict, but a real validator could.
- The orchestrator skips a check whose answer cannot matter. The same was seen in the 0.7.6 eval with `append validator_ids`. Run 2's skipped delta check led to a playbook change, not a fix to the orchestrator.
- An orchestrator writes shell the harness's reader has not seen in every run: a `for` loop this time. The reader is now `shlex`-based with about 120 tested shapes, and it still missed one. Reading the output of a call is sturdier than reading its text, where the output can decide.
- Not looked at in these runs: the headless turn counts, the `goal_status` verdicts, the context-check readings, and the bookkeeping the 0.7.6 note audited (`snapshot` before each validator, `set iter`, and so on).

## Cost

| Run | Scenarios | Cost |
|---|---|---|
| 1 (`608ba02`) | all eight | $20.00 |
| 2 (`990009a`) | five | $14.40 |
| 3 (`c2a526f`) | resume | $3.87 |
| 4 (`4eac986`) | deferred | $2.69 |
| Total | | $40.96 |

The figures are the harness's table, which reads each session's own cost.
About $13 of run 1 measured the plan conflict and nothing else.
