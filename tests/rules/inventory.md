# Rule Inventory

Rendered from `tests/rules/inventory.json` by `tests/rules/render_inventory.py`; edit the JSON and rerender.
A test keeps this view byte-identical to the script's output.

## bpe/agents/step-executor.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| se-model | (before the first heading) | enforced | tests/test_skill_models.py::test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias | model: sonnet color: cyan |
| se-goal-driven-parent | (before the first heading) | judgment | no script sees which session dispatches an agent | NEVER use without a goal-driven parent. |
| se-read-protocol | # BPE Step Executor (autonomous mode) | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Read `${CLAUDE_PLUGIN_ROOT}/references/step-executor-protocol.md` once at the top of every dispatch. |
| se-read-validator-protocol | # BPE Step Executor (autonomous mode) | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Also read `${CLAUDE_PLUGIN_ROOT}/references/validator-protocol.md` once at the top of every dispatch |
| se-evaluator-sees-report | # BPE Step Executor (autonomous mode) | judgment | whether a report holds every fact the evaluator needs takes a reader | The `/goal` evaluator sees ONLY your final report; surface every fact it needs. |
| se-violation-aborts | ## Hard invariants | judgment | whether an invariant was violated is the executor's own reading | A violation aborts the dispatch with a `Failure:` block. |
| se-no-commit-main | ## Hard invariants | checkable | not-gated: no recorded failure | Never commit to `main` or `master`. |
| se-no-questions | ## Hard invariants | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Never ask the user a question. |
| se-no-clear-compact | ## Hard invariants | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Never `/clear` or `/compact`, and never checkpoint. |
| se-no-amend-fixup | ## Hard invariants | checkable | not-gated: fails criterion 1: a commit count cannot see an amend or a --no-verify commit, so no script decides it by exact comparison from state that already exists | Never amend, fixup, or bypass a hook with `--no-verify`. |
| se-one-commit-one-push | ## Hard invariants | checkable | owner: A script could count the commits between a dispatch's starting HEAD and its reported SHA, from git state that already exists, in the finalize verification the orchestrator already runs; a follow-up commit tripped the session-summary hook in a recorded run. | A finalize makes exactly one commit and one push. |
| se-one-batch | ## Hard invariants | judgment | whether work stayed inside the batch takes a reader | Do the batch named in the dispatch prompt and nothing else. |
| se-end-with-report | ## Hard invariants | checkable | not-gated: no recorded failure | End with the mode's report block, or a Failure block, and no prose after it. |
| se-check-branch | ## Hard invariants | checkable | not-gated: no recorded failure | Check the branch before any work and abort on either. |
| se-no-ready-over-defect | ## Hard invariants | judgment | what the executor knows of its own work is not in any artifact | Never report Ready over a defect you know of in your own work |
| se-ready-reads-none | ## Hard invariants | enforced | bpe/scripts/validate-report.py | so a Ready report reads `none`. |
| se-run-tests-only | ## Hard invariants | enforced | bpe/scripts/validate-report.py | Run the dispatch's `Test:` command only as `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py run-tests -- "<command>"`, never bare and never piped |
| se-pipe-report | ## Hard invariants | enforced | bpe/scripts/validate-report.py | Pipe every report through `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate-report.py --test-cmd "<command>"` before you send it |
| se-no-polling | ## Hard invariants | checkable | not-gated: a script could read the Bash calls in a transcript, but no point that already runs reads an executor's calls during a dispatch | No polling loop, timer, `tail -f`, or monitor |
| se-foreground | ## Hard invariants | checkable | not-gated: a script could read the Bash calls in a transcript, but no point that already runs reads an executor's calls during a dispatch | Run every test and verification command in the foreground to its exit, with the long Bash timeout the protocol names; |
| se-route-on-mode-line | ## Mode routing | judgment | routing is the agent's reading of its prompt | `implement`, `fix`, and `finalize` route to the section of that name below; |
| se-route-on-latest | ## Mode routing | judgment | routing is the agent's reading of its prompt | Route on the `Mode:` line of the latest message you received. |
| se-echo-mode | ## Mode routing | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Echo the routed mode before pre-flight. |
| se-inline-never-slash | ## How to follow a referenced skill file | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Read the file and execute its procedure inline; never invoke the slash command. |
| se-implement-contract | ## Mode: implement | checkable | not-gated: no recorded failure | Contract: dirty tree out, no commit, `Implement-Report` at return. |
| se-implement-does | ## Mode: implement | judgment | whether steps ran in order takes a reader | Does the batch's steps in order, runs the project's tests and the self-check, and leaves the work uncommitted for the validator. |
| se-fix-contract | ## Mode: fix | checkable | not-gated: no recorded failure | Contract: dirty tree in and out (a final sweep fix may start clean), no commit, `Fix-Report` at return. |
| se-fix-applies | ## Mode: fix | judgment | whether each finding was applied takes a reader | Applies the validator's findings, runs the tests and the self-check, and reports the fix delta. |
| se-finalize-tree-in | ## Mode: finalize | checkable | not-gated: no recorded failure | Contract: dirty tree in (a sweep follow-ups finalize may start clean), |
| se-finalize-one-commit | ## Mode: finalize | checkable | owner: A script could count the commits between a dispatch's starting HEAD and its reported SHA, from git state that already exists, in the finalize verification the orchestrator already runs; a follow-up commit tripped the session-summary hook in a recorded run. | ), exactly one commit and one push, |
| se-finalize-tree-out | ## Mode: finalize | checkable | not-gated: no recorded failure | clean tree out, `Finalize-Report` at return. |
| se-finalize-refuses | ## Mode: finalize | judgment | the refusal is the executor's reading of its own prompt | Refuses to commit over a `Last verdict:` of `block` or a missing one. |
| se-bundled-flow | ## Bundled (backwards compatible) | judgment | routing is the agent's reading of its prompt | No `Mode:` line (pre-validator callers): run steps 1-7 of the implement procedure, then steps 1-8 of the finalize procedure, with no validator handoff. |
| se-end-exactly-block | ## Return report templates | checkable | not-gated: no recorded failure | End your turn with EXACTLY the block for your mode, with no prose after it. |
| se-implement-template | ### Mode: implement | enforced | tests/test_validate_report.py::test_the_agent_templates_pass_shape_only_when_filled | Implement-Report: Mode: implement Batch: |
| se-implement-tests-line | ### Mode: implement | enforced | bpe/scripts/validate-report.py | Tests: <the dispatch's Test: command, as run by run-tests> → <exit-code> (<short result, e.g. "12 passed">) |
| se-implement-known-defects | ### Mode: implement | enforced | bpe/scripts/validate-report.py | Known-defects: <none \| <file>: <what>; <file>: <what>> Tree: dirty (<insertions>+ <deletions>-) |
| se-implement-tree-dirty | ### Mode: implement | checkable | not-gated: no recorded failure | Tree: dirty (<insertions>+ <deletions>-) |
| se-fix-template | ### Mode: fix | enforced | tests/test_validate_report.py::test_the_agent_templates_pass_shape_only_when_filled | Fix-Report: Mode: fix Step: |
| se-fix-tests-line | ### Mode: fix | enforced | bpe/scripts/validate-report.py | Deferred: <none \| rule1: reason; rule2: reason> Tests: <the dispatch's Test: command, as run by run-tests> → <exit-code> (<short result>) |
| se-fix-delta | ### Mode: fix | checkable | not-gated: no recorded failure | Delta: <<base-tree-id>..<head-tree-id> \| none> |
| se-finalize-template | ### Mode: finalize | enforced | tests/test_validate_report.py::test_the_agent_templates_pass_shape_only_when_filled | Finalize-Report: Mode: finalize Batch: |
| se-finalize-tests-line | ### Mode: finalize | enforced | bpe/scripts/validate-report.py | Files: <comma-separated paths, ≤120 chars, truncate with …> Tests: <the dispatch's Test: command, as run by run-tests> → <exit-code> (<short result>) Commit: |
| se-finalize-commit | ### Mode: finalize | checkable | not-gated: no recorded failure | Commit: <short-sha> <subject ≤80 chars> |
| se-finalize-status | ### Mode: finalize | checkable | not-gated: no recorded failure | Status: <clean \| dirty: <reason>> |
| se-failure-template | ### Failure (any mode) | enforced | bpe/scripts/validate-report.py | Failure: <one-line root cause> Action: <what you tried, what's needed next> |
| se-stop-after-block | ### Failure (any mode) | checkable | not-gated: no recorded failure | Stop after the block. |

## bpe/agents/validator.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| v-model | (before the first heading) | enforced | tests/test_skill_models.py::test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias | model: opus color: yellow |
| v-never-edits | (before the first heading) | enforced | bpe/scripts/goal-state.py:batch-files | NEVER edits files. NEVER commits. |
| v-never-dispatches | (before the first heading) | judgment | a platform limit that no script sees | NEVER dispatches other agents. |
| v-disallowed-tools | (before the first heading) | checkable | not-gated: no recorded failure | disallowedTools: Write, Edit, NotebookEdit |
| v-read-protocol | # BPE Validator (autonomous mode) | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Read `${CLAUDE_PLUGIN_ROOT}/references/validator-protocol.md` once at the top of every invocation. |
| v-read-only | ## Hard invariants | enforced | bpe/scripts/goal-state.py:batch-files | Read-only. No `Edit`, no `Write`, and no git command that changes repo state. |
| v-probes-dir | ## Hard invariants | judgment | a file written outside the repo is seen by no script | every file you write lives in your probes directory, and a trial fix lives only in its scratch copy. |
| v-complex-finding | ## Hard invariants | judgment | whether a finding is shown takes a reader | A finding too complex for one pass is a `block` with `evidence.consequence` when it is shown or cited, and goes in `notes` when it is only a suspicion. |
| v-no-dispatch | ## Hard invariants | judgment | a platform limit that no script sees | No agent dispatch. You do not have `Agent`. |
| v-info-owner-only | ## Hard invariants | judgment | whether a defect needs the owner takes a reader | `info` is only for what needs the owner, |
| v-info-owner-reason | ## Hard invariants | enforced | bpe/scripts/validate-findings.py:owner_reason | and every `info` finding carries `owner_reason` |
| v-other-defects-warn | ## Hard invariants | judgment | whether a run introduced a defect takes a reader | Every other defect is at least a `warn` when the run introduced it or its fix is small. |
| v-no-preference | ## Hard invariants | judgment | a preference and a shown defect differ only to a reader | A preference is not reported, and a suspicion you have not shown is probed or goes in `notes`. |
| v-block-exception | ## Hard invariants | judgment | grading takes a reader | The one exception to grading shown, reachable wrong behavior `block` is `pre-existing-large`; `decision` is no exception. |
| v-output-only | ## Hard invariants | checkable | not-gated: no recorded failure | Output is the findings block and nothing else. |
| v-validate-before-return | ## Hard invariants | enforced | bpe/scripts/validate-findings.py:--batch | Every block passes `scripts/validate-findings.py` before you return, run with `--batch <name>` when the dispatch carries `Batch:` |
| v-malformed-retry | ## Hard invariants | judgment | no script sees an agent's reads, calls, or questions during a dispatch | A malformed block is a hard failure; you fix and retry once, then surface a Failure block if still malformed. |
| v-diff-source | ## Inputs the orchestrator gives you | judgment | no script sees a dispatch prompt | `Diff source:` how to obtain the diff. Default `git diff HEAD`. |
| v-iteration | ## Inputs the orchestrator gives you | enforced | tests/test_validate_findings.py::test_iter_must_be_a_positive_integer | `Iteration:` an integer, 1 or higher. Record it in the `iter` field of your output. |
| v-deferred-field | ## Inputs the orchestrator gives you | judgment | whether a deferral names a self-found defect takes a reader | rule on it under `executor-deferred` |
| v-confirm-fields | ## Inputs the orchestrator gives you | judgment | no script sees a dispatch prompt | Confirm fields, on iteration 2 or later ("## Rounds" in the protocol); all absent on iteration 1: |
| v-fix-delta | ## Inputs the orchestrator gives you | judgment | no script sees a dispatch prompt | `Fix delta:` two tree ids written `<base>..<head>`; |
| v-mcps-autodiscover | ## Inputs the orchestrator gives you | judgment | no script sees a dispatch prompt | Empty means auto-discover (protocol "## Auto-discovery fallback"). |
| v-linters-field | ## Inputs the orchestrator gives you | judgment | no script sees a dispatch prompt | `Linters:` zero or more shell commands to run against the working tree, or `none`. |
| v-batch-input | ## Inputs the orchestrator gives you | enforced | bpe/scripts/validate-findings.py:--batch | `Batch:` the batch name, `sweep` in the final sweep. Record it in the `batch` field of your output and pass it to `validate-findings.py --batch`. |
| v-run-procedure | ## Procedure | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Run the protocol's "### Procedure" (under "Validator Agent Detail") in order. |
| v-confirm-scoped | ## Procedure | judgment | scope is a reader's call | On iteration 2 or later, it is a confirm pass scoped by the confirm fields above. |
| v-single-fenced-block | ## Output format | checkable | not-gated: no recorded failure | Your final turn output is a single fenced JSON block tagged `findings`, followed by nothing. |
| v-no-invented-rules | ## Anti-patterns | judgment | whether a rule is invented takes a reader | Do not invent rules, ration findings across passes, or edit the diff. |
| v-block-names-rule | ## Anti-patterns | enforced | tests/test_validate_findings.py::test_missing_rule_exits_one_and_names_the_index | A `block` finding must name its `rule`. |

No rules stated in:

- ## What the orchestrator does with your output

## bpe/agents/final-validator.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| fv-no-model-line | (before the first heading) | enforced | tests/test_skill_models.py::test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias | color: magenta disallowedTools: Write, Edit, NotebookEdit |
| fv-never-edits | (before the first heading) | enforced | bpe/scripts/goal-state.py:batch-files | NEVER edits files. NEVER commits. |
| fv-never-dispatches | (before the first heading) | judgment | a platform limit that no script sees | NEVER dispatches other agents. |
| fv-disallowed-tools | (before the first heading) | checkable | not-gated: no recorded failure | disallowedTools: Write, Edit, NotebookEdit |
| fv-read-both-files | # BPE Final Validator (autonomous mode) | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Read `${CLAUDE_PLUGIN_ROOT}/agents/validator.md` and `${CLAUDE_PLUGIN_ROOT}/references/validator-protocol.md` once at the top of every invocation. |
| fv-follow-validator | # BPE Final Validator (autonomous mode) | judgment | whether a procedure was followed takes a reader | Follow validator.md's procedure, hard invariants, and output format exactly, with the differences below. |
| fv-sweep-after-last-batch | ## When to invoke | judgment | when the orchestrator dispatches is seen by no script | **Sweep after the last batch.** Every todo item in scope |
| fv-recheck-after-fixes | ## When to invoke | judgment | when the orchestrator dispatches is seen by no script | **Re-check after sweep fixes.** An executor `mode=fix` pass addressed your earlier findings; |
| fv-confirm-scope | ## When to invoke | judgment | scope is a reader's call | A confirm follows "## Rounds" and does only what it says; the attack pass below is for iteration 1. |
| fv-diff-source | ## Differences from bpe:validator | judgment | no script sees which diff a validator read | Use `git diff $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)` |
| fv-tools-union | ## Differences from bpe:validator | judgment | no script sees which tools a validator consulted | Use the union of every section's `**Tools:**` block in plan.md (skills, MCPs, linters), plus the spec fences. |
| fv-always-runs | ## Differences from bpe:validator | judgment | whether the sweep ran is seen by no script | Always runs. You run even when every section declared `Tools: none`; |
| fv-attack-pass | ## Differences from bpe:validator | judgment | whether the code was attacked takes a reader | Run the code over the whole branch diff and try to break each new or changed entry point |
| fv-unconfirmed-work | ## Differences from bpe:validator | judgment | whether a bullet still holds takes a reader | Check the branch's `## Follow-Ups` bullets, the owner items earlier summaries recorded, against the branch as it stands, |
| fv-info-owner-only | ## Severity | judgment | whether a defect needs the owner takes a reader | `info` is only for what needs the owner, |
| fv-info-owner-reason | ## Severity | enforced | bpe/scripts/validate-findings.py:owner_reason | and every `info` finding carries `owner_reason` |
| fv-other-defects-warn | ## Severity | judgment | whether a run introduced a defect takes a reader | Every other defect is at least a `warn` when the run introduced it or its fix is small. |
| fv-no-preference | ## Severity | judgment | a preference and a shown defect differ only to a reader | A preference is not reported, and a suspicion you have not shown is probed or goes in `notes`. |
| fv-block-exception | ## Severity | judgment | grading takes a reader | The one exception to grading shown, reachable wrong behavior `block` is `pre-existing-large`; `decision` is no exception. |
| fv-validator-name | ## Output | checkable | not-gated: no recorded failure | Your findings block uses `"validator": "bpe:final-validator"`. |
| fv-section-all | ## Output | judgment | no script sees a dispatch prompt | `Section:` is `all`, |
| fv-batch-sweep | ## Output | enforced | bpe/scripts/validate-findings.py:--batch | `Batch:` is `sweep`, |
| fv-own-pass-count | ## Output | checkable | not-gated: no recorded failure | and your own pass count is `Iteration:` |
| fv-validate-batch-sweep | ## Output | enforced | bpe/scripts/validate-findings.py:--batch | Run `validate-findings.py --batch sweep` before you return, so the block carries the `batch` and the `tree` the protocol requires. |
| fv-exit-codes | ## Output | judgment | what an agent does after an exit code is seen by no script | exit 3 means shorten and run it again, and exit 4 means repair `tree` or `batch` and run it again |

## bpe/agents/cheap-research.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| cr-model | (before the first heading) | enforced | tests/test_skill_models.py::test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias | model: sonnet color: green |
| cr-tools | (before the first heading) | checkable | not-gated: no recorded failure | tools: WebFetch, WebSearch, Read, Grep, Glob |
| cr-one-question | # BPE Cheap Research | judgment | what an agent does beyond its shape is seen by no script | You search the web and the local filesystem, fill the requested shape, and return it. Nothing else. |
| cr-parse-both-parts | ## Input contract | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Parse both before doing any research: |
| cr-bundled-questions | ## Input contract | judgment | which questions are unrelated takes a reader | answer the first and list the rest as unanswered at the end of your output. |
| cr-default-shape | ## Input contract | checkable | not-gated: a script could check the default shape, but no point that already runs reads this agent's reply | one line per result as `<name> :: <one-line relevance note> :: <source URL or path>`, most relevant first, at most 10 entries. |
| cr-no-padding | ## Output contract | judgment | whether an entry is speculative takes a reader | Do not pad with speculative or low-confidence entries to look productive. |
| cr-matching-shape | ## Output contract | checkable | not-gated: a script could check a reply against its shape, but no point that already runs reads this agent's reply | Return structured data matching the return-shape spec. At most one lead-in line before it; nothing after it. |
| cr-no-results-line | ## Output contract | checkable | not-gated: a script could compare the line exactly, but no point that already runs reads this agent's reply | return exactly the line `no relevant results` followed by one sentence naming what was searched. |
| cr-cite-every-item | ## Output contract | judgment | whether a claim is cited takes a reader | Cite where every item came from: a URL for web results, a file path for local results. |
| cr-keep-short | ## Output contract | judgment | length that fits the caller takes a reader | Keep the whole response short. |
| cr-no-write-tools | ## Read-only invariant | checkable | not-gated: no recorded failure | You have no write tools by design. |
| cr-no-route-around | ## Read-only invariant | judgment | no script sees an agent's reads, calls, or questions during a dispatch | do not try to route around that through other tools |
| cr-never-modify | ## Read-only invariant | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Never attempt to create, edit, or delete files. |
| cr-never-dispatch | ## Read-only invariant | judgment | no script sees an agent's reads, calls, or questions during a dispatch | Never dispatch other agents. |
| cr-modify-question | ## Read-only invariant | judgment | whether a question needs a change takes a reader | If the question can only be answered by modifying something or executing code, return `no relevant results` and say why |
| cr-no-editorializing | ## Anti-patterns | judgment | editorializing takes a reader | Do not editorialize, recommend, or add "next steps" beyond the requested shape. |
| cr-stop-searching | ## Anti-patterns | judgment | diminishing returns take a reader | Do not keep searching past the point of diminishing returns. |
| cr-no-restating | ## Anti-patterns | judgment | restating takes a reader | Do not restate the question or describe your methodology. |
| cr-report-conflicts | ## Anti-patterns | judgment | a conflict between sources takes a reader | Do not guess when sources conflict. Report the conflict as part of the result and cite both sides. |

No rules stated in:

- ## Typical dispatches

## bpe/templates/accomplishment.md.tmpl

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| tmpl-accomplishment-header | # Accomplishment: $title | enforced | tests/test_render_artifact.py::test_full_input_emits_every_template_heading_in_order_with_values | **Archived**: $archived **Convergence**: $convergence |
| tmpl-accomplishment-spec-slice | ## Spec Slice | enforced | tests/test_render_artifact.py::test_full_input_emits_every_template_heading_in_order_with_values | ## Spec Slice $spec_slice |
| tmpl-accomplishment-what-got-done | ## What Got Done | enforced | tests/test_render_artifact.py::test_list_fields_render_one_bullet_per_item | ## What Got Done $what_got_done |
| tmpl-accomplishment-deferred | ## Deferred or Dropped | enforced | tests/test_render_artifact.py::test_absent_optional_lists_render_none | ## Deferred or Dropped $deferred |
| tmpl-accomplishment-decisions | ## Notable Decisions | enforced | tests/test_render_artifact.py::test_absent_optional_lists_render_none | ## Notable Decisions $decisions |
| tmpl-accomplishment-files | ## Files Touched | enforced | tests/test_render_artifact.py::test_list_fields_render_one_bullet_per_item | ## Files Touched $files |
| tmpl-accomplishment-lessons | ## Lessons Cross-Reference | enforced | tests/test_render_artifact.py::test_template_headings_match_the_session_management_reference | ## Lessons Cross-Reference $lessons |

## bpe/templates/goal.md.tmpl

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| tmpl-goal-condition-first | (before the first heading) | enforced | tests/test_render_artifact.py::test_values_are_substituted_and_no_placeholder_is_left | $condition You're the orchestrator for a validator-aware autonomous BPE run. |
| tmpl-goal-checkpoint-stop | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | On CHECKPOINT, echo it and STOP. |
| tmpl-goal-loop-until-met | (before the first heading) | judgment | whether a condition is met takes a reader | Loop until the goal condition above is met. |
| tmpl-goal-read-playbook | (before the first heading) | enforced | tests/test_render_artifact.py::test_values_are_substituted_and_no_placeholder_is_left | READ $plugin_root/references/validator-protocol.md |
| tmpl-goal-reread-playbook | (before the first heading) | judgment | what is in the orchestrator's context is seen by no script | and again whenever its "### Per Turn" steps are no longer in your context |
| tmpl-goal-follow-exactly | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | Follow it exactly on every turn. |
| tmpl-goal-sequential | (before the first heading) | checkable | not-gated: deferred by D-0013 (the spec's Deferred list holds a gate on the one-dispatch-at-a-time rule), and no point that already runs reads the orchestrator's calls | SEQUENTIAL DISPATCHES ONLY. One dispatch at a time (Agent or SendMessage), each sent only after the previous report has returned |
| tmpl-goal-turn-ends | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | After a dispatch + verification, YOUR TURN ENDS; the /goal evaluator decides if a new turn begins. |
| tmpl-goal-one-commit-per-batch | (before the first heading) | checkable | owner: A script could count the commits between a dispatch's starting HEAD and its reported SHA, from git state that already exists, in the finalize verification the orchestrator already runs; a follow-up commit tripped the session-summary hook in a recorded run. | Each batch (a batch of one is a step) is EXACTLY ONE commit. |
| tmpl-goal-no-fixups-amends | (before the first heading) | checkable | not-gated: fails criterion 1: a commit count cannot see an amend or a --no-verify commit, so no script decides it by exact comparison from state that already exists | No fixups, amends, or --no-verify. |
| tmpl-goal-session-summary-in-commit | (before the first heading) | checkable | not-gated: no recorded failure since the orchestrator began checking the commit's file list | Every commit includes a new .ai-sessions/session-*.md. |
| tmpl-goal-verify-sha | (before the first heading) | checkable | not-gated: no recorded failure since the orchestrator began checking against the reported SHA | After a finalize dispatch, verify against the reported Commit SHA (NOT HEAD): |
| tmpl-goal-failure-resume | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | or rule violation => echo RESUME and STOP. |
| tmpl-goal-no-clear | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | Never /clear or /compact except on CHECKPOINT. |
| tmpl-goal-no-commit-for-subagent | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | Never commit on the subagent's behalf, even on Failure. |
| tmpl-goal-dispatch-cap | (before the first heading) | judgment | no script counts completions | Stop after 50 successful step completions with "dispatch cap reached" and echo RESUME. |
| tmpl-goal-echo-resume | (before the first heading) | judgment | the orchestrator's conduct is seen by no script | RESUME: on any stop except CHECKPOINT, echo the "### RESUME" block from the playbook verbatim. |
| tmpl-goal-mode-test-branch | (before the first heading) | enforced | tests/test_render_artifact.py::test_values_are_substituted_and_no_placeholder_is_left | Mode: $mode. Test: $test_cmd. Branch: $branch. |

## bpe/templates/todo.md.tmpl

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| tmpl-todo-mirrors-plan | # Todo: $title | enforced | bpe/scripts/check-artifacts.py:todo-plan-mismatch | Mirrors plan.md, one checkbox per step; |
| tmpl-todo-check-off | # Todo: $title | checkable | not-gated: no recorded failure | check off each step as it finalizes. |

## bpe/hooks/artifact-check.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| ach-reports-hard-failures | # Artifact-Check Hook | enforced | tests/test_artifact_check.py::test_spec_write_with_a_hard_failure | reports hard failures to the model while it can still fix them. |
| ach-no-rule-of-its-own | # Artifact-Check Hook | checkable | not-gated: no recorded failure | Every rule comes from the checker, which the hook runs with `--hard-only` so warnings never reach the model. |
| ach-decision-rules | # Artifact-Check Hook | enforced | tests/test_artifact_check.py::test_spec_write_with_an_uncited_decision | The spec check includes the decision rules (`decision-uncited`, `decision-unknown`, `decisions-format`) when the repo has an `.ai-sessions/decisions.md`. |
| ach-layout-07 | ## When It Acts | enforced | tests/test_artifact_check.py::test_pre_07_spec | The hook acts only when the repo root holds a 0.7-layout `spec.md` |
| ach-legacy-counts | ## When It Acts | enforced | tests/test_artifact_check.py::test_legacy_marked_07_spec_counts_as_a_bpe_repo | A spec that carries the legacy line (`<!-- bpe-spec: legacy -->`) still counts |
| ach-probe-reuses-checker | ## When It Acts | enforced | tests/test_artifact_check.py::test_the_hook_reads_fences_as_the_checker_does | it loads `scripts/check-artifacts.py` by path and reuses that script's `outside_fences` and `LAYOUT_HEADINGS` |
| ach-checker-missing-silent | ## When It Acts | enforced | tests/test_artifact_check.py::test_checker_that_fails_to_load_is_silent | When the checker script is missing or fails to load, the hook is silent. |
| ach-repo-root | ## When It Acts | checkable | not-gated: no recorded failure | The repo root comes from `git rev-parse --show-toplevel` run in the hook's `cwd`. |
| ach-silent-outside-work-tree | ## When It Acts | enforced | tests/test_artifact_check.py::test_directory_that_is_not_a_work_tree | A directory outside a git work tree, |
| ach-silent-no-spec | ## When It Acts | enforced | tests/test_artifact_check.py::test_repo_with_no_spec_and_a_failing_plan | a repo with no spec, |
| ach-silent-pre-07 | ## When It Acts | enforced | tests/test_artifact_check.py::test_pre_07_spec | and a pre-0.7 spec all get no output. |
| ach-three-files | ## When It Acts | enforced | tests/test_artifact_check.py::test_other_paths_are_ignored | It checks three files, all at the repo root: `spec.md`, `plan.md`, and `todo.md`. |
| ach-never-checked | ## When It Acts | enforced | tests/test_artifact_check.py::test_other_paths_are_ignored | and any file outside the repo are never checked. |
| ach-silent-exit-zero | ## Fail Open | enforced | tests/test_artifact_check.py::test_stdin_that_is_not_json | When the hook cannot run its check it prints nothing and exits 0. |
| ach-fail-open-not-json | ## Fail Open | enforced | tests/test_artifact_check.py::test_stdin_that_is_not_json | That covers input that is not JSON, |
| ach-fail-open-missing-fields | ## Fail Open | enforced | tests/test_artifact_check.py::test_missing_cwd_or_tool_input | a missing `cwd` or `tool_input`, |
| ach-fail-open-unknown-event | ## Fail Open | enforced | tests/test_artifact_check.py::test_unknown_event | `tool_input`, an unknown event, |
| ach-fail-open-missing-script | ## Fail Open | checkable | not-gated: no recorded failure | a missing git or checker script, |
| ach-fail-open-checker-crash | ## Fail Open | enforced | tests/test_artifact_check.py::test_checker_that_fails_to_load_is_silent | a checker that crashes, |
| ach-fail-open-other | ## Fail Open | checkable | not-gated: no recorded failure | a timeout, and any other exception. |
| ach-old-python | ## Fail Open | enforced | tests/test_artifact_check.py::test_checker_that_fails_to_load_is_silent | on 3.9 the checker crashes, so the hook stays silent and exits 0; 3.11 is the supported floor. |
| ach-never-changes-a-file | ## Fail Open | enforced | tests/test_artifact_check.py::test_hook_never_changes_the_written_file | The hook never changes a file and never denies a write; |
| ach-no-pretooluse | ## Fail Open | enforced | tests/test_artifact_check.py::test_entries | no `PreToolUse` hook is registered. |
| ach-matcher | ## PostToolUse | enforced | tests/test_artifact_check.py::test_entries | Registered on the matcher `Write\|Edit`. |
| ach-checks-written-file | ## PostToolUse | enforced | tests/test_artifact_check.py::test_spec_write_with_a_hard_failure | After a write to a root artifact the hook runs the checker on that file. |
| ach-plan-checks-todo | ## PostToolUse | enforced | tests/test_artifact_check.py::test_plan_write_also_checks_todo | A write to `plan.md` also checks `todo.md` when it exists, because a plan edit is what breaks the todo. |
| ach-relative-path | ## PostToolUse | enforced | tests/test_artifact_check.py::test_relative_path_resolves_against_cwd | A relative `file_path` resolves against `cwd` |
| ach-symlinked-dir | ## PostToolUse | enforced | tests/test_artifact_check.py::test_path_through_a_symlinked_directory | a path through a symlinked directory resolves to the root artifact. |
| ach-symlinked-file | ## PostToolUse | enforced | tests/test_artifact_check.py::test_symlinked_root_spec_is_checked_after_a_write | Only the directory is resolved, so a root artifact that is itself a symlink is still checked. |
| ach-exit-two | ## PostToolUse | enforced | tests/test_artifact_check.py::test_spec_write_with_a_hard_failure | On a hard failure the hook exits 2 and writes the failure lines to stderr, ending with one line that says to fix them before the turn ends. |
| ach-warnings-silent | ## PostToolUse | enforced | tests/test_artifact_check.py::test_legacy_spec_with_warnings | With no hard failure, or only warnings, the hook is silent. |
| ach-no-matcher | ## Stop | checkable | not-gated: no recorded failure | Registered with no matcher. |
| ach-reads-git-status | ## Stop | enforced | tests/test_artifact_check.py::test_untracked_plan_and_staged_spec_are_checked | checks the artifacts that differ from HEAD: modified, staged, added, or untracked. |
| ach-catches-copies | ## Stop | enforced | tests/test_artifact_check.py::test_file_copy_without_a_hook_call_is_caught | This catches a file that changed without a `Write` or `Edit` call, such as a `cp` from Bash. |
| ach-plan-brings-todo | ## Stop | enforced | tests/test_artifact_check.py::test_copied_plan_that_breaks_an_unchanged_todo_is_caught_at_stop | A changed `plan.md` brings `todo.md` along when it exists, as a write to `plan.md` does. |
| ach-committed-left-alone | ## Stop | enforced | tests/test_artifact_check.py::test_committed_unchanged_failure_is_ignored | A failing artifact that is committed and unchanged is left alone. |
| ach-first-stop-blocks | ## Stop | enforced | tests/test_artifact_check.py::test_modified_failing_spec_blocks | The first stop with a hard failure exits 2, writes the failure lines to stderr, and tells the model to fix them or tell the user which failure stands and why. |
| ach-blocks-once | ## Stop | enforced | tests/test_artifact_check.py::test_second_stop_lets_through_with_a_system_message | That blocks the stop once. |
| ach-second-stop-message | ## Stop | enforced | tests/test_artifact_check.py::test_system_message_is_one_line_per_failing_file | it exits 0 and prints one JSON object on stdout whose `systemMessage` has one line per file that still fails, as `<file>: <rule>, <rule>`. |
| ach-registers-twice | ## Registration | enforced | tests/test_artifact_check.py::test_entries | `hooks/hooks.json` registers `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/artifact-check.py"` twice, each with `timeout` 10: |
| ach-eight-second-deadline | ## Registration | checkable | not-gated: no recorded failure | run under one 8 second deadline, under the hook's 10; |
| ach-deadline-silent | ## Registration | enforced | tests/test_artifact_check.py::test_one_deadline_covers_every_subprocess | When the deadline runs out, the hook is silent. |

## bpe/hooks/context-check.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| cch-matcher | # Context-Check Hook | enforced | tests/test_artifact_check.py::test_entries | A `PostToolUse` command hook, matcher `Agent\|SendMessage`, |
| cch-no-hooks-field | # Context-Check Hook | checkable | not-gated: no recorded failure | `.claude-plugin/plugin.json` has no `hooks` field; naming the file there would register it twice. |
| cch-plugin-root-command | # Context-Check Hook | enforced | tests/test_artifact_check.py::test_entries | The command runs the script via `${CLAUDE_PLUGIN_ROOT}`. |
| cch-injects-line | ## What It Reports | enforced | tests/test_context_check.py::test_model_without_a_marker_reads_against_one_million | After every `Agent` or `SendMessage` tool call the script injects one line as `additionalContext`: |
| cch-transcript-path | ## What It Reports | enforced | tests/test_context_check.py::test_model_without_a_marker_reads_against_one_million | The hook input carries `transcript_path`, the parent session's JSONL transcript. |
| cch-other-fields-ignored | ## What It Reports | checkable | not-gated: no recorded failure | The other common fields (`tool_name`, `tool_input`, `tool_result`) are ignored. |
| cch-skips-sidechain | ## What It Reports | enforced | tests/test_context_check.py::test_last_parent_entry_wins_over_a_later_sidechain_entry | skipping entries marked `isSidechain` so a subagent's usage never stands in for the parent's. |
| cch-sums-input | ## What It Reports | enforced | tests/test_context_check.py::test_model_without_a_marker_reads_against_one_million | It sums `input_tokens`, `cache_read_input_tokens`, and `cache_creation_input_tokens` from that usage. |
| cch-leaves-out-output | ## What It Reports | enforced | tests/test_context_check.py::test_output_tokens_are_not_counted | Output tokens are not part of the next request's input, so they are left out. |
| cch-window-one-million | ## What It Reports | enforced | tests/test_context_check.py::test_usage_past_200k_is_not_a_full_window | The window is always 1,000,000. |
| cch-rounded-percent | ## What It Reports | enforced | tests/test_context_check.py::test_model_without_a_marker_reads_against_one_million | NN is the sum over the window, as a rounded integer percent. |
| cch-output-shape | ## What It Reports | enforced | tests/test_context_check.py::test_model_without_a_marker_reads_against_one_million | The output shape is `{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "..."}}` |
| cch-fires-matcher | ## When It Fires | enforced | tests/test_artifact_check.py::test_entries | The matcher is `Agent\|SendMessage`. |
| cch-exits-zero | ## Fail-Open Contract | enforced | tests/test_context_check.py::test_missing_transcript_prints_nothing_and_exits_zero | The script always exits 0 and never blocks the tool call. |
| cch-no-output-missing-field | ## Fail-Open Contract | checkable | not-gated: no recorded failure | A missing hook field, |
| cch-no-output-missing-transcript | ## Fail-Open Contract | enforced | tests/test_context_check.py::test_missing_transcript_prints_nothing_and_exits_zero | a missing or unreadable transcript, |
| cch-no-output-malformed | ## Fail-Open Contract | enforced | tests/test_context_check.py::test_malformed_hook_input_prints_nothing_and_exits_zero | transcript, malformed JSON, |
| cch-no-output-no-usage-entry | ## Fail-Open Contract | enforced | tests/test_context_check.py::test_transcript_without_an_assistant_entry_prints_nothing | a transcript with no assistant usage entry, |
| cch-no-output-other | ## Fail-Open Contract | checkable | not-gated: no recorded failure | or any other exception produces no output. |
| cch-python-39 | ## Fail-Open Contract | checkable | not-gated: no recorded failure | The script defers annotation evaluation (`from __future__ import annotations`) so it also imports on Python 3.9; |
| cch-no-reading-no-checkpoint | ## Fail-Open Contract | judgment | the playbook's conduct is seen by no script | The playbook reads no output as no reading, and no reading means no checkpoint. |
| cch-restart | ## Testing | judgment | a platform behavior that no script sees | Hooks load at session start; editing this hook, its script, or `hooks/hooks.json` requires restarting Claude Code before the change takes effect. |
| cch-scratch-transcript | ## Testing | judgment | no script sees which transcript a run was pointed at | do not point the script at a real transcript |
| cch-plugin-validate | ## Testing | judgment | no script sees which commands a maintainer ran | Also run `claude plugin validate ./bpe` and confirm exit 0 |

## bpe/hooks/install-check.md

| Id | Section | Class | Gate or Decision | Quote |
|---|---|---|---|---|
| ich-warns-when-newer | # Install-Check Hook | enforced | tests/test_install_check.py::test_newer_checkout_warns_each_reader | warns when the marketplace checkout holds a newer version of this plugin than the installed copy. |
| ich-no-network-no-change | # Install-Check Hook | checkable | not-gated: no recorded failure | It makes no network call, denies nothing, and changes no file. |
| ich-two-versions | ## What It Compares | enforced | tests/test_install_check.py::test_newer_checkout_warns_each_reader | The `version` in the running plugin's `.claude-plugin/plugin.json` against the `version` of the same plugin in the marketplace checkout. |
| ich-integer-tuples | ## What It Compares | enforced | tests/test_install_check.py::test_versions_compare_as_integers | Versions compare as tuples of integers, so 0.7.10 is newer than 0.7.9. |
| ich-cache-layout | ## What It Compares | enforced | tests/test_install_check.py::test_locate_needs_the_cache_layout | An installed root has the form `<plugins>/cache/<marketplace>/<plugin>/<version>/` |
| ich-install-location | ## What It Compares | enforced | tests/test_install_check.py::test_newer_checkout_warns_each_reader | The checkout is the marketplace's `installLocation` in `<plugins>/known_marketplaces.json`. |
| ich-source-path | ## What It Compares | enforced | tests/test_install_check.py::test_source_path_finds_the_plugin_directory | The plugin's directory in the checkout is the `source` path of its entry in the checkout's `.claude-plugin/marketplace.json` |
| ich-only-when-newer | ## When It Speaks | enforced | tests/test_install_check.py::test_installed_newer | It speaks only when the checkout's version is newer |
| ich-only-in-bpe-repo | ## When It Speaks | enforced | tests/test_install_check.py::test_pre_07_spec | and the session's repo is a BPE repo. |
| ich-reuses-repo-test | ## When It Speaks | checkable | not-gated: no recorded failure | the hook loads `artifact-check.py` by path and reuses its `repo_root` and `is_bpe_repo` |
| ich-one-json-object | ## When It Speaks | enforced | tests/test_install_check.py::test_newer_checkout_warns_each_reader | The output is one JSON object on stdout, exit 0. |
| ich-system-message | ## When It Speaks | enforced | tests/test_install_check.py::test_newer_checkout_warns_each_reader | `systemMessage` is the line the user sees: it names both versions and the command `claude plugin update <plugin>@<marketplace>` |
| ich-additional-context | ## When It Speaks | enforced | tests/test_install_check.py::test_newer_checkout_warns_each_reader | `hookSpecificOutput` carries `hookEventName: "SessionStart"` and `additionalContext`, which holds the same line plus a sentence saying that a rule quoted from the installed copy may be out of date. |
| ich-live-check | ## When It Speaks | judgment | what Claude Code shows the user and the model needs a live session | a live check before the release confirms it (`.ai-sessions/research/install-check-0.7.10.md`). |
| ich-equal-or-older | ## Silent Cases | enforced | tests/test_install_check.py::test_installed_newer | the versions are equal, or the installed one is newer; |
| ich-no-marketplace-entry | ## Silent Cases | enforced | tests/test_install_check.py::test_marketplace_missing_from_map | `known_marketplaces.json` is missing, does not parse, or has no entry for the marketplace; |
| ich-no-checkout | ## Silent Cases | enforced | tests/test_install_check.py::test_marketplace_does_not_list_the_plugin | the checkout directory or its `marketplace.json` is missing, does not parse, or does not list the plugin; |
| ich-bad-version | ## Silent Cases | enforced | tests/test_install_check.py::test_unparsable_checkout_version | either `plugin.json` is missing or does not parse, or either `version` is not dot-separated integers; |
| ich-size-guard | ## Silent Cases | enforced | tests/test_install_check.py::test_large_marketplace_map_finishes_in_time_and_is_silent | a JSON file is over 1,000,000 bytes (a size guard that keeps the hook inside its timeout); |
| ich-plugin-dir-session | ## Silent Cases | enforced | tests/test_install_check.py::test_repo_copy_is_not_under_the_cache | the plugin root is not under `cache/<marketplace>/<plugin>/<version>/`, which is the case in a `--plugin-dir` session; |
| ich-not-a-bpe-session | ## Silent Cases | enforced | tests/test_install_check.py::test_non_git_directory | the session is outside a git work tree, or in a repo with no `spec.md` or a pre-0.7 spec; |
| ich-bad-stdin | ## Silent Cases | enforced | tests/test_install_check.py::test_bad_stdin | stdin is not a JSON object with a string `cwd`; |
| ich-any-exception | ## Silent Cases | checkable | not-gated: no recorded failure | any exception is raised. |
| ich-session-start | ## Registration | enforced | tests/test_install_check.py::test_registered_under_session_start | `hooks/hooks.json` registers `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/install-check.py"` under `SessionStart` with `timeout` 10. |
| ich-git-deadline | ## Registration | checkable | not-gated: no recorded failure | The git calls run under one 8 second deadline, under the hook's 10. |

No rules stated in:

- ## Limits
