# Scratch Goal Runs on the 0.7.5 Loop

Three headless `/goal` runs on scratch copies of the `tally` fixture base project, made on 2026-12-05 (local time) at commit `c427817` on `release-0.7.5`.
They are the first runs of the 0.7.5 loop; the release's own goal run used the installed 0.7.4 loop.
plan.md "After the Loop" asks for one such run, read with `goal-run-report.py` beside `baseline-0.7.5-review-loop.md`.

## Setup

Each run used a scratch git repo with a local bare remote, a spec.md, a plan.md and todo.md that pass `check-artifacts.py`, and a goal.md rendered by `render-artifact.py goal`.
The command was `claude -p "/goal <text of goal.md>" --plugin-dir <plugin> --settings '{"enabledPlugins":{"bpe@bpe":false}}' --model opus --permission-mode dontAsk --allowedTools Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,ToolSearch,SendMessage,TaskStop`.
The condition has to be inline: a headless `/goal @goal.md` does not expand the file.
A project-level `.claude/bpe.local.md` put the validator and final-validator on opus and the executor on sonnet.

| Run | Plugin | Plan | Purpose |
| --- | --- | --- | --- |
| 1 | repo `bpe/` | Section 1: two feature steps with a validator and two linters. Section 2: one task step under `Tools: none`. | The loop end to end. |
| 2 | repo `bpe/` | Run 1's plan, with a step that asks for a `# TODO` comment and a linter that fails on `TODO`. | Force a linter finding and a fix round. |
| 3 | a scratch copy of `bpe/` whose `agents/validator.md` is a stand-in | One feature step. | Force a fix round and a confirm pass. |

The stand-in validator in run 3 reviews nothing.
It returns one canned `block` (the `--largest` help text does not say what an empty file prints) until that text is fixed, then returns clean.
Everything else in that plugin copy is the 0.7.5 code.

## Results

| Run | Outcome | Minutes | Cost | Commits | Dispatches |
| --- | --- | --- | --- | --- | --- |
| 1 | goal met | 5.0 | $3.47 | 2 | 6 |
| 2 | RESUME stop after the sweep | 7.0 | $3.89 | 2 | 6 |
| 3 | goal met | 4.7 | $2.89 | 1 | 6 |

Every commit was single, signed, pushed, and carried a session summary; every tree ended clean; no run made a sweep commit.

### By Batch, From goal-run-report.py

| Run | Batch | Passes | Pass 3 | Stop | Minutes | Cache-read | Output |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | batch-1 (options) | 1 | no |  | 1.3 | 2,605,008 | 24,082 |
| 1 | batch-2 (docs) | 0 | no |  | 0.5 | 1,553,705 | 11,173 |
| 1 | sweep | 1 | no |  | 0.7 | 610,577 | 7,178 |
| 2 | batch-1 (options) | 1 | no |  | 1.4 | 3,248,496 | 25,877 |
| 2 | batch-2 (docs) | 0 | no |  | 0.5 | 2,048,391 | 11,918 |
| 2 | sweep | 1 | no |  | 1.1 | 1,101,159 | 10,391 |
| 3 | batch-1 (largest) | 2 | no |  | 1.0 | 2,380,709 | 17,011 |
| 3 | sweep | 1 | no |  | 0.7 | 924,745 | 6,431 |

Found After Finalize: 0 block and 0 warn in all three runs.
Orchestrator: 60, 64, and 58 assistant turns; 0 compactions.

### Beside the Baseline

The baseline's Run A (this repo, 0.7.4) took 2 or 3 passes on four of five batches, reached pass 3 twice, took 2 sweep passes, and the sweep raised 3 block and warn findings after finalize.
These scratch runs took 1 pass where a real validator ran and 2 where the stand-in forced a fix, never reached pass 3, and raised nothing after finalize.
The two are not comparable in size: Run A changed a plugin's contracts across five batches, and each scratch batch adds one or two small CLI options to a 100-line project.
What the scratch runs show is that the 0.7.5 mechanics work, not that the new loop needs fewer passes on real work.

## What the Runs Exercised

Taken from the orchestrator's tool calls in each transcript.

| Mechanic | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| `start-batch`, `set iter=1`, `snapshot` before a validator | yes | yes | yes |
| `compare` and `check-block` after a validator | yes | yes | yes |
| Saved findings block, then cleanup after finalize | yes | yes | yes |
| `Tools: none` batch finalized with `Last verdict: none` | yes | yes | not in plan |
| Fix round on the warm executor | no | no | yes |
| `goal-state.py delta` check on the Fix-Report pair | no | no | yes |
| Confirm dispatch with Previous findings, Fix delta, Probes dir, Class sites | no | no | yes |
| Finalize with `Last verdict:` and `Info findings:` | yes | yes | yes |
| Sweep under batch key `sweep`, with `Unconfirmed deltas:` | yes | yes | yes |
| `set 'unconfirmed_deltas=[]'` at the end of the sweep | yes | yes | yes |
| Destructive git by the orchestrator | none | none | none |

Run 1's code was checked by hand afterward: a repeated name prints once, a bad row exits 2 before any output, and `--largest` on all-negative amounts prints the largest of them.

## What Went Wrong or Stayed Untested

1. Run 2 did not produce the finding it was built for.
   The executor saw that the plan asked for a `TODO` its own section's linter bans, left the comment out, and recorded the deviation; the validator returned clean.
   A trap planted in the plan does not survive an executor that reads the Tools block.
2. Run 2 ended in a RESUME stop that the stop hook then re-prompted four times.
   After a clean sweep the orchestrator judged that the goal's clause ".ai-sessions/lessons.md contains any new lessons captured during the run" called for a lesson (the plan-against-linter conflict the sweep reported as info), and no mode exists to commit a lessons-only change when the sweep makes no commit.
   Run 1 met the same clause with no lessons file and read it as satisfied.
   So the clause can be read two ways, and one reading cannot be met.
3. The info findings of a clean sweep are recorded nowhere.
   With no fix pass there is no sweep commit, so they have no commit body and no Follow-Ups section; they survive only in the orchestrator's last message.
4. `goal-run-report.py` did not show run 2's stop: its By Batch table has no stop for any row, and Stop-hook rejections reads 0 although the session was re-prompted four times.
   Its Per-Dispatch table also lists each SendMessage continuation with agent and model `unknown`.
   Both are fixed after this note's runs: rerun on run 2's transcript, the report shows `resume` on the sweep row, 4 stop-hook rejections, and `bpe:step-executor (continuation)` on `claude-sonnet-5-5` for each continuation.
   The transcript also shows the evaluator accepting the fifth RESUME stop (`goal_status` met true), so the stop clause works some of the time; see issue #66.
5. Not exercised by any run: a pass 3, a confined fix delta, a finalize that fails its tests, a tree-check violation, an interrupted dispatch, a fresh-context resume, a CHECKPOINT, a sweep fix pass, and step or section mode.
6. Run 3's confirm pass proves the orchestrator's side of a fix round, not the validator's: the stand-in did no review.
   The validator's own confirm behavior is covered by the fix-regression and nit-behavior fixtures in `validator-eval-0.7.5.md`.

## Cost

$10.25 for the three runs by the CLI's figure: $7.84 on claude-opus-5-5, $2.37 on claude-sonnet-5-5, and $0.05 on claude-haiku-5-5.
