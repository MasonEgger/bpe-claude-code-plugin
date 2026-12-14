# Rule Audit for 0.7.10

A one-time record of what the 0.7.10 rule audit found.
It is not tested, not kept current, and not read by any skill or agent.
A later audit is a new dated note.

## What Was Audited

On 2026-12-13 the audit read 30 source files in five groups: the skills (`bpe/skills/*/SKILL.md`), the references (`bpe/references/*.md`), the agent files (`bpe/agents/*.md`), the templates (`bpe/templates/*`), and the hook docs (`bpe/hooks/*.md`).
Each rule the files state became one row with a quoted sentence, a class, and where it applies.
The 2,836 rows are not in the tree.
They stay in the branch's history at commit `81e0bd0`, in `tests/rules/inventory.json` (D-0018).

## Counts

| Class | Rows |
|---|---|
| enforced (a named test or script fails when the rule is broken) | 529 |
| checkable, not gated (a script could decide it, no gate earns its place) | 1,194 |
| checkable, owner (a script could decide it, a recorded run broke it) | 21 |
| judgment (no trace, or one only a reader can judge) | 1,092 |

That is 2,836 rows.
Ten sections of the 30 files state no rule and are listed apart.
The 21 owner rows are six rules, because one rule quoted in several files gets one row per quote.

## The Test for a Gate

The owner's rule (D-0017, `.ai-sessions/decisions.md`):

> We should only be adding gates to the most critical areas where a gap could lead us to improperly implement something. Every single rule in prose cannot possibly be a gate, that's a fully deterministic engine that hinders an LLM. It's about putting in just enough guardrails that we can build without overly limiting things or making them impossible to understand. Also if an agent has to read that massive file context is fucked in the future.

Among the rules that pass that, spec.md's `### Rule Audit` entry adds three tests.
A script can decide the rule by exact comparison from an artifact, a report, or state that already exists.
A point already runs where the check fits (a script a skill or the orchestrator calls, the `artifact-check` hook, or a test), without denying a tool call.
A recorded run broke the rule.

## Candidates That Pass the Test

One commit per finalize.
Stated in `bpe/agents/step-executor.md`, `bpe/templates/goal.md.tmpl`, `bpe/references/validator-protocol.md`, and `bpe/references/step-executor-protocol.md` (Mode contracts, Finalize Procedure).
A second commit lands work no validator reviewed.
Evidence: `.ai-sessions/session-20260530-0043-no-followup-commits.md`, where a follow-up commit tripped the session-summary hook.
A gate would count the commits between a dispatch's starting HEAD and the reported SHA, in the finalize verification the orchestrator already runs.

Save the validated findings block before running `check-block`.
Stated in `bpe/references/validator-protocol.md` (Per Turn, saved block).
An unvalidated block can drive a fix round.
Evidence: `.ai-sessions/research/loop-eval-0.7.6.md`, deviation 6, where a run saved the block before `validate-findings.py` had run.
A gate would have `check-block` compare the saved file with what `validate-findings.py` accepts.

Tree snapshot before a fix's first edit.
Stated in `bpe/references/step-executor-protocol.md` (Fix Procedure step 1, the Delta row, the snapshot command).
It passes in part: without the base id the confirm pass cannot see what the fix changed, but a missing id only costs the next validator pass its delta (the protocol says so).
Evidence: `.ai-sessions/session-20261213-1240-goal-batch-findings-gate.md`, Observations, where a Fix-Report carried `Delta: none`.
A gate would compare the `Delta:` base id with the tree the loop's own snapshot took before the fix.

## Candidates That Do Not

Implement checks the step off in `todo.md`.
Stated in `bpe/references/step-executor-protocol.md` and `bpe/skills/execute-plan/SKILL.md`.
Finalize verification already catches an unchecked step, so a gap here is caught one stage later.
Evidence of a miss: `.ai-sessions/session-20261213-1621-goal-batch-inventory-b.md`, where the fix round checked it off.

The summary filename timestamp.
Stated in `bpe/references/session-management.md` and `bpe/skills/session-summary/SKILL.md`.
A wrong stamp leaves an untidy record and not wrong work.
Evidence: `.ai-sessions/research/summary-timestamps-0.7.10.md`.
I would sort it as borderline, because a future stamp hides every later summary from the newest-summary lookup, but I keep the plan's sorting.

The summary slug length.
`bpe/references/session-management.md` says 2 to 3 words, and `bpe/references/step-executor-protocol.md` says `goal-batch-<name>` (Finalize Procedure step 3).
Committed summaries carry slugs of four words or more.
A long slug leaves an untidy record and not wrong work.
The two files state different rules, and they should be made to agree.
Evidence: `.ai-sessions/session-20261213-0954-rule-gates-spec-plan.md`.

## Untested or Unchecked Paths

None of these is a gate proposal.
Each is a place a test could be added when that code is next touched.

- `bpe/scripts/validate-report.py` checks that a field is present, non-empty, and not repeated, and does not read the value (`Mode: banana` exits 0).
- `bpe/scripts/validate-report.py` does not require a Tests exit of 0, only the recorded run's exit.
- `bpe/scripts/goal-state.py` `compare` does not see a ref-only change (a branch or a tag).
- `bpe/scripts/validate-findings.py` accepts a multi-line `message`, which the protocol says is one line.
- `bpe/scripts/validate-findings.py` has no test for a wrong type on `validator`, `findings`, `message`, `line`, `rule`, or `notes`.
- `bpe/scripts/validate-findings.py` has no test for an uppercase tree id or patch digest, for `sites_command` on an instance finding, or for the required `file` key.
- `bpe/scripts/validate-findings.py` does not require a patch digest's path to lie in `probes_dir`.
- Nothing tests `bpe/scripts/review-server.py` request handling or the review page's script.
- No test compares the tier map in `bpe/references/model-tiers.md` with the shipped `model:` lines.
- `bpe/scripts/check-artifacts.py` flags a bad or repeated decision id, but the tests pass with either check removed because the count-up check flags the same line.
- Both link lines of a decision, and more than one link line, hide behind each other for the only input a test feeds.
- `bpe/scripts/render-artifact.py issue` is fed only a missing `Acceptance Criteria`, so the required status of `What Is Wanted` and `What We Already Know` is held by a wording test only.
- The Goals phase-heading rule is a warning, and its heuristic misses `### Active phase`.
- Nothing compares the append-only decisions file with its git history.
- Nothing shows whether an executor or the orchestrator ran `validate-report.py`.
- The hook `artifact-check` fail-open test holds only against a hook that defaults the missing fields.

## One Question Left Open

Does the orchestrator's rerun of `validate-report.py` make the executor's pipe-the-report rule enforced?
The audit classed those seven rows not gated: a valid report passes the rerun whether or not the executor piped it, and only the transcript shows the pipe.
A validator wanted them enforced.
Nothing depends on the answer now.

## The Method

A rule's class comes from where its trace is.
No trace, or one only a reader can judge: judgment.
The session transcript only: checkable, not gated, because no script at a point that already runs reads the transcript.
A file on disk, a commit, or a report a script already reads: checkable, and an owner row when a recorded run broke that exact rule.
A rule is enforced only after it was broken in a scratch copy outside the repo and the named gate failed, one mutation per clause.
A mutation that crashes the script is not evidence; guard the crash and run it again.

## What the Standing Version Cost

At commit `81e0bd0`, the six inventory files held 28,627 added lines, of the 33,328 lines the branch added over its merge base with `origin/main`.
Four of its five batches took three review passes, and the first took two.
Every later contract edit had to update the quoted rows, and an agent that read the file would spend its context on it.
That cost is why the audit is this note.
