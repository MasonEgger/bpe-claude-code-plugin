## Deviations

### Section 3, Step 3

- Plan said: add no new Stops row for the orchestrator checks.
- Deviated: added a Stops row for `goal-state.py test-command` exit 1, because an unresolved `--rev` is not fixed by repairing the state file the exit 2 row names.
- Impact: "## Stops" lists the new stop with its own owner action.

### Section 3, Step 4

- Plan said: the opening `full-test-failure` block has `iter` 0.
- Deviated: the block's `iter` field is 1 (validate-findings.py requires a positive integer); the file is still `findings-sweep-0.json`, and the state's `iter` stays 0.
- Impact: the playbook says so in "## Final Sweep"; plan.md line 333 still says `iter` 0.

### Section 3, Step 4 (resend)

- Plan said: resend a report-less opening fix from `findings-sweep-0.json` when `compare` says `same`.
- Deviated: no resend; `start-batch sweep` clears the snapshot, so `compare` cannot say `same`. A report-less opening fix takes the sweep case of Per Turn step 2 and the sweep reruns from pass 1.
- Impact: "## Interrupted dispatches" says so, and the test checks the new wording.

## Owner Items

- plan.md:333 (plan.contract-conflict, decision): Section 3 builds the full-test-failure block with iter 0, but validate-findings.py refuses iter 0 (exit 1), so the exemption this batch adds never lets that block pass; pick iter 0 support or another iter
