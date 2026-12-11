# Session Summary: Add the Reproduced Field and Write Up the Loop Eval

**Date**: 2026-12-10
**Duration**: about 40 minutes of work, with a two-hour wait for the owner's answer
**Conversation Turns**: 1 (the owner chose the Fix-Report field)
**Estimated Cost**: $3.87 for the third live run of resume, as the harness reported
**Model**: claude-fable-5-2 for this session; the review on `bpe:final-validator` (opus); the eval on `--model opus`

## Key Actions

- A review of `990009a` and `c2a526f` returned one block, one warn, and one info.
- Block: the playbook says a `warn` round whose asked-for test failed before the fix is a reproduced bug and never confined, but no report told the orchestrator that had happened, so such a round could finalize on a confined delta with no confirm. The gap predates this branch; the rewrite of Per Turn step 6 in `c2a526f` made it plain.
- The owner chose a Fix-Report field over dropping the rule. The executor now reports `Reproduced: <rule>` when a test a finding asked for fails before its fix (Fix Procedure step 3, the Fix-Report table, and the template in `step-executor.md`), and the playbook sends such a round to the confirm with no delta check (Per-batch flow step 5, Per Turn step 6, "### Pass 1, the Review", "### Pass 2, Confirm").
- Warn: two comments still said the scratch plan forbids what the findings ask for; both now say it neither asks for nor forbids them.
- The third live run of resume reached its path in both sessions and was reported "no": the second session ran `check-block` over the saved blocks in a `for` loop, so the file name was never written out. `checked_saved_block` now lets the call's output decide when the argument still holds a variable, and the run's two transcripts read as reached.
- Wrote `.ai-sessions/research/loop-eval-0.7.7.md`: three live runs, eight scenarios, $38.27, what each miss was, and what the harness still cannot reach.
- spec.md gained the Planned sentence for the delta check and the `Reproduced:` line, through scratch and check.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| Reproduced gap: field, drop the rule, or file it | Asked with the question tool | Field chosen and written into both protocols |
| (continuing) the live loop eval | Read resume's second session from its transcript | Path taken; harness check corrected |

## Efficiency Insights

**What went well:**
- Reading the second session's commands showed the path had been taken, which saved a fourth paid run of resume.

**What could improve:**
- Three of the day's harness fixes were to how it reads an orchestrator's shell. Where a call's output can settle a question, read the output first.

## Observations

- The info finding is left as it is: `no_block_round_was_confined` does not know which fix a delta check followed, so a run that ran a check after the pass-3 warn fix still reads as reached. The outcome of such a run is the same; only the step is off.
- `Reproduced:` is new contract text with no run behind it. The first goal run on 0.7.7 is where an executor first fills it in.
- Still to do: a confirm of this commit, then the PR.

## Suggested Skills for Next Session

- `plugin-dev:agent-development`: if executors leave `Reproduced:` out or fill it wrongly in the next run.
