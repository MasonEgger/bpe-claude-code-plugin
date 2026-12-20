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

### Section 5, Step 2

- Plan said: read the quick-command run from the batch's executors and the red full run before the sweep's first validator dispatch.
- Deviated: `test_runs` reads the executors of the batch and of the sweep, and the opening window ends at the first review dispatch found in the sweep's dispatches, because an opening fix described as "Sweep fix" is grouped with the sweep by `goal-run-report.py`, not with the batch.
- Impact: `reached_full_only_break` treats any non-full-command `run-tests` call by an executor as the quick run; the sweep's executors run only the full command, so the check is unchanged in practice.

### Section 5, Step 1 (fix)

- Plan said: the scratch step makes the breaking change in a file outside the full-command globs and stays silent on the fix.
- Deviated: the step now says `max-rows: 0` means no cap, and the check rejects 0, so the fix honors the plan by teaching `tools/full_check.py` to accept 0; a plan that pinned the failing value left the fix nothing to correct but the step itself.
- Impact: the scenario's fix edits the scratch check, not docs/limits.txt; the build tests teach the check the same way.

## Owner Items

- plan.md:333 (plan.contract-conflict, decision): Section 3 builds the full-test-failure block with iter 0, but validate-findings.py refuses iter 0 (exit 1), so the exemption this batch adds never lets that block pass; pick iter 0 support or another iter
