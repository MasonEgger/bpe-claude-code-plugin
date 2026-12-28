# ABOUTME: Guards the size of the agent prompt files under bpe/agents/ with a loose tripwire.
# ABOUTME: The number notices growth; it is not a wording budget, and procedure belongs in the protocol references.
"""Tripwire for the size of the shipped agent prompts."""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = REPO_ROOT / "bpe" / "agents"
# Not a budget. An agent file holds the role, the hard invariants, which mode does what, and the report formats;
# procedure lives in bpe/references/ and is not restated. A file that passes this has usually started restating it.
AGENT_PROMPT_TRIPWIRE = 15_000
AGENT_FILES = sorted(AGENTS_DIR.glob("*.md"))


def test_the_agents_directory_holds_prompts() -> None:
    assert AGENT_FILES, f"no agent files found under {AGENTS_DIR}"


@pytest.mark.parametrize("agent_file", AGENT_FILES, ids=lambda path: path.name)
def test_agent_prompt_stays_under_the_tripwire(agent_file: Path) -> None:
    size = len(agent_file.read_bytes())

    assert size < AGENT_PROMPT_TRIPWIRE, (
        f"{agent_file.name} is {size:,} bytes (wc -c), past the {AGENT_PROMPT_TRIPWIRE:,} tripwire. "
        "Check whether it restates procedure that lives in bpe/references/ and point at the reference instead. "
        "If the growth is role, invariants, modes, or report formats, raise the tripwire on purpose; "
        "do not shorten wording to fit it."
    )


VALIDATOR_FILES = [AGENTS_DIR / "validator.md", AGENTS_DIR / "final-validator.md"]
PROTOCOL_TEXT = (REPO_ROOT / "bpe" / "references" / "validator-protocol.md").read_text(encoding="utf-8")
OWNER_REASONS = ("pre-existing-large", "decision", "environment")


@pytest.mark.parametrize("agent_file", VALIDATOR_FILES, ids=lambda path: path.name)
def test_validator_agent_states_the_owner_only_rule(agent_file: Path) -> None:
    text = agent_file.read_text(encoding="utf-8")

    assert "owner_reason" in text
    assert "at most" not in text


def test_protocol_names_the_three_owner_reasons() -> None:
    for reason in OWNER_REASONS:
        assert f"`{reason}`" in PROTOCOL_TEXT, reason


def test_protocol_states_both_fix_now_tests() -> None:
    assert "The run introduced it" in PROTOCOL_TEXT
    assert "Its fix is small" in PROTOCOL_TEXT


def test_protocol_applies_no_info_finding_in_a_fix_round() -> None:
    sentences = [line for line in PROTOCOL_TEXT.splitlines() if "`info`" in line and "fix round" in line]

    assert sentences
    for sentence in sentences:
        assert "applied" not in sentence or "never applied" in sentence or "not applied" in sentence, sentence
    assert "one-line" not in " ".join(line for line in PROTOCOL_TEXT.splitlines() if "info" in line)


def test_protocol_applies_the_fix_now_tests_to_every_other_defect() -> None:
    assert "Every other defect is at least a `warn`" in PROTOCOL_TEXT
    assert "passes neither test" not in PROTOCOL_TEXT


@pytest.mark.parametrize("agent_file", VALIDATOR_FILES, ids=lambda path: path.name)
def test_validator_agent_sets_owner_items_apart_before_the_fix_now_tests(agent_file: Path) -> None:
    text = agent_file.read_text(encoding="utf-8")

    assert "Every other defect is at least a `warn`" in text
    assert "A defect the run introduced, or one whose fix is small, is at least a `warn`" not in text


def test_protocol_grades_an_upheld_deferral_info_even_when_small_or_run_introduced() -> None:
    assert "not at its reach" not in PROTOCOL_TEXT
    assert "even when it is small or run-introduced" in PROTOCOL_TEXT


def test_protocol_lists_full_test_failure_among_the_rules_exempt_from_evidence() -> None:
    schema = PROTOCOL_TEXT.split("## Findings schema (canonical)", 1)[1]
    exempt_sentence = next(line for line in schema.splitlines() if line.startswith("These rules are exempt"))

    assert "`full-test-failure`" in exempt_sentence


def test_protocol_keeps_a_linter_that_cannot_run_out_of_environment() -> None:
    assert "`environment`: a declared tool could not run (`rule: mcp-unavailable`)" in PROTOCOL_TEXT
    assert "A linter that cannot run stays in `notes`" in PROTOCOL_TEXT


EXECUTOR_PROTOCOL_TEXT = (REPO_ROOT / "bpe" / "references" / "step-executor-protocol.md").read_text(encoding="utf-8")
EXECUTE_PLAN_TEXT = (REPO_ROOT / "bpe" / "skills" / "execute-plan" / "SKILL.md").read_text(encoding="utf-8")


def test_executor_protocol_report_tables_hold_the_known_defects_line() -> None:
    for heading in ("### Implement-Report", "### Fix-Report"):
        section = EXECUTOR_PROTOCOL_TEXT.split(heading, 1)[1].split("\n### ", 1)[0]
        assert "| `Known-defects:` |" in section, heading


def test_executor_agent_report_formats_hold_the_known_defects_line() -> None:
    text = (AGENTS_DIR / "step-executor.md").read_text(encoding="utf-8")

    assert text.count("Known-defects: <none") == 2
    assert "Never report Ready over a defect you know of" in text


def test_playbook_returns_a_failing_report_once_and_stops_on_a_second() -> None:
    step4 = PROTOCOL_TEXT.split("4. Execute one state-machine step", 1)[1].split("\n5. ", 1)[0]

    assert "`Report return:`" in step4
    assert "quotes the script's stderr" in step4
    stops = PROTOCOL_TEXT.split("## Stops", 1)[1]
    assert "fails validate-report.py" in stops
    assert "one send-back per dispatch" in stops


def test_executor_protocol_holds_no_one_line_info_wording() -> None:
    info_lines = [line for line in EXECUTOR_PROTOCOL_TEXT.splitlines() if "info" in line.lower()]

    assert not [line for line in info_lines if "one-line" in line]
    assert "Report return" in EXECUTOR_PROTOCOL_TEXT


def test_execute_plan_does_not_check_an_item_off_over_a_known_defect() -> None:
    step = EXECUTE_PLAN_TEXT.split("10. **Do not check the item off over a known defect.**", 1)[1].split("\n11. ", 1)[0]

    assert "known defect" in EXECUTE_PLAN_TEXT
    assert "leave the item unchecked" in step
    assert "defect you know of" in step


def _return_naming_lines(text: str) -> list[str]:
    """Lines that name the Report return outside its own definition and outside the Stops table."""
    return [
        line
        for line in text.splitlines()
        if "Report return" in line
        and "quotes the" not in line
        and not line.lstrip().startswith(("- Report return (", "Report return:", "|"))
    ]


@pytest.mark.parametrize("text", [EXECUTOR_PROTOCOL_TEXT, PROTOCOL_TEXT], ids=["executor-protocol", "playbook"])
def test_the_report_return_is_named_only_where_its_definition_and_users_are(text: str) -> None:
    lines = _return_naming_lines(text)

    assert lines
    for line in lines:
        assert "Self-check return" not in line, line
        assert "Known-defects return" not in line, line


def test_a_deferred_defect_is_not_left_on_the_known_defects_line() -> None:
    agent = (AGENTS_DIR / "step-executor.md").read_text(encoding="utf-8")

    assert "put it on the `Known-defects:` line" not in agent
    assert "Known-defects:` lists only what you have neither fixed nor deferred" in agent
    assert "lists only what the executor has neither fixed nor deferred" in EXECUTOR_PROTOCOL_TEXT
    assert "`<file>: <reason>`" in EXECUTOR_PROTOCOL_TEXT


def test_the_restore_only_fix_report_names_known_defects_none() -> None:
    line = next(line for line in EXECUTOR_PROTOCOL_TEXT.splitlines() if line.lstrip().startswith("A Restore-only"))

    assert "`Known-defects: none`" in line


def _reports_from_a_return() -> str:
    heading = "\n### Reports From a Return\n"
    assert heading in EXECUTOR_PROTOCOL_TEXT
    return EXECUTOR_PROTOCOL_TEXT.split(heading, 1)[1].split("\n### ", 1)[0]


def test_the_report_return_gives_its_fix_report_values() -> None:
    start = EXECUTOR_PROTOCOL_TEXT.index("- Report return (")
    bullet = EXECUTOR_PROTOCOL_TEXT[start : EXECUTOR_PROTOCOL_TEXT.index("\n- ", start + 1)]

    assert "`Delta:`, `Sites:`, `Deferred:`, `Dropped:`, and `Reproduced:`" in bullet
    assert "Reports From a Return" in bullet
    section = _reports_from_a_return()
    for value in ("`0 received`", "`Evidence-reruns:` | `none`"):
        assert value in section, value
    assert "`<file>: <reason>`" in section


def test_the_playbook_allows_one_send_back_per_dispatch_and_counts_a_self_found_deferral() -> None:
    assert "one send-back per dispatch" in PROTOCOL_TEXT
    assert "A `Deferred:` entry for a defect the executor found itself counts as a deferral" in PROTOCOL_TEXT
    stops = PROTOCOL_TEXT.split("## Stops", 1)[1]
    assert stops.count("one send-back") >= 1


FIX_REPORT_FIELDS = (
    "Findings",
    "Applied",
    "Sites",
    "Deferred",
    "Dropped",
    "Tests",
    "Self-check",
    "Known-defects",
    "Evidence-reruns",
    "Reproduced",
    "Delta",
    "Tree",
    "Ready",
    "Blockers",
)
IMPLEMENT_REPORT_FIELDS = ("Files", "Tests", "Self-check", "Known-defects", "Tree", "TodoDelta", "Ready", "Blockers")


def test_reports_from_a_return_give_every_fix_report_field_a_value() -> None:
    section = _reports_from_a_return()

    for field in FIX_REPORT_FIELDS:
        assert f"`{field}:`" in section, field


def test_reports_from_a_return_give_every_implement_report_field_a_value() -> None:
    section = _reports_from_a_return()

    for field in IMPLEMENT_REPORT_FIELDS:
        assert f"`{field}:`" in section, field


def test_a_return_repeats_the_first_reports_values_the_orchestrator_stores() -> None:
    section = _reports_from_a_return()

    assert "repeats the first report's `Sites:`, `Deferred:`, `Dropped:`, and `Reproduced:`" in section
    assert "plus its own" in section
    assert (
        "also quotes the first report's `Delta:`, `Sites:`, `Deferred:`, `Dropped:`, and `Reproduced:`" in PROTOCOL_TEXT
    )


def test_the_delta_check_trigger_reads_deferred_on_the_first_report_and_any_return() -> None:
    line = next(line for line in PROTOCOL_TEXT.splitlines() if "passes validate-report.py" in line)

    assert "`Deferred: none` on the round's first Fix-Report and on any Report return's Fix-Report" in line


def test_one_stops_row_covers_a_report_that_answers_a_return_and_still_fails() -> None:
    stops = PROTOCOL_TEXT.split("## Stops", 1)[1]
    rows = [line for line in stops.splitlines() if "fails validate-report.py" in line]

    assert len(rows) == 1
    assert "one send-back per dispatch" in rows[0]
    assert "script's stderr" in rows[0]
    assert "second report with a" not in stops


def test_the_playbook_has_one_failure_rule_for_a_report_that_answers_a_return() -> None:
    step4 = PROTOCOL_TEXT.split("4. Execute one state-machine step", 1)[1].split("\n5. ", 1)[0]

    assert "A second report with" not in step4
    assert step4.count("exits 1 again is a Failure: echo the script's stderr, echo RESUME, STOP") == 1


SESSION_MANAGEMENT_TEXT = (REPO_ROOT / "bpe" / "references" / "session-management.md").read_text(encoding="utf-8")
FOLLOW_UP_BULLET = "(<rule>, <owner_reason>)"


def test_playbook_ends_a_run_with_the_needs_you_list() -> None:
    assert "Needs you" in PROTOCOL_TEXT
    assert "Needs you: nothing." in PROTOCOL_TEXT
    assert "### The Needs-You List" in PROTOCOL_TEXT


def test_the_needs_you_list_is_built_from_the_sweeps_info_findings() -> None:
    section = PROTOCOL_TEXT.split("\n### The Needs-You List\n", 1)[1].split("\n## ", 1)[0]

    assert "findings-sweep-<iter>.json" in section
    assert "is not listed" in section
    assert "Step mode" in section
    assert "once" in section


@pytest.mark.parametrize("text", [EXECUTOR_PROTOCOL_TEXT, SESSION_MANAGEMENT_TEXT], ids=["executor", "session"])
def test_owner_item_bullet_shape_holds_the_owner_reason(text: str) -> None:
    assert FOLLOW_UP_BULLET in text


def reference_section(heading: str) -> str:
    """Return the body of a level-2 section, skipping headings inside code fences."""
    lines = SESSION_MANAGEMENT_TEXT.split(f"\n{heading}\n", 1)[1].splitlines()
    body: list[str] = []
    in_fence = False
    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
        elif line.startswith("## ") and not in_fence:
            break
        body.append(line)
    return "\n".join(body)


def notes_section() -> str:
    return reference_section("## Notes File (notes.md)")


def retro_section() -> str:
    return reference_section("## Retro Files")


def test_the_reference_defines_the_notes_file() -> None:
    section = notes_section()

    assert "`.ai-sessions/notes.md`" in section
    for needle in ("## Deviations", "## Owner Items", "- Plan said:", "- Deviated:", "- Impact:"):
        assert needle in section


def test_the_notes_file_owner_item_bullet_has_one_shape_and_a_pair_line_is_not_an_item() -> None:
    section = notes_section()

    assert "- <file>[:<line>] (<rule>, <owner_reason>): <message>" in section
    assert "`<base>..<head>` pair line" in section
    assert "is not an owner item" in section


def test_the_notes_file_is_untouched_by_an_empty_batch_and_deleted_at_archive() -> None:
    section = notes_section()

    assert "does not touch the file" in section
    assert "deletes it after the fold-in" in section


def test_the_notes_file_points_at_the_needs_you_list() -> None:
    assert "### The Needs-You List" in notes_section()


def test_the_reference_defines_the_retro_directory_as_gitignored() -> None:
    section = retro_section()

    assert "`.ai-sessions/retro/`" in section
    assert "gitignored" in section


@pytest.mark.parametrize(
    "heading",
    ["## Session Summary Files", "### Suggested Skills Populating Rule", "## implementation-notes.md Format"],
)
def test_the_reference_no_longer_has_the_retired_headings(heading: str) -> None:
    assert f"\n{heading}\n" not in SESSION_MANAGEMENT_TEXT


def test_the_directory_structure_lists_the_current_records_and_no_summary() -> None:
    block = reference_section("## Directory Structure")

    for needle in ("notes.md", "retro/", "decisions.md", "research/", "handoffs/"):
        assert needle in block
    top_level = [line for line in block.splitlines() if line.startswith("- `.ai-sessions/session-")]
    assert top_level == []


def test_the_archive_routine_keeps_the_notes_file_when_the_fold_in_is_skipped() -> None:
    section = reference_section("## Plan Archives")

    assert "**A spec with no Feature Status table.**" in section
    assert "skips the fold-in" in section
    assert "lists every notes entry for the user" in section
    assert "deletes `.ai-sessions/notes.md` only on an explicit yes" in section


def test_the_reference_has_no_accomplishment_template() -> None:
    assert "accomplishment.md Template" not in SESSION_MANAGEMENT_TEXT
    assert "Archive Layout" not in SESSION_MANAGEMENT_TEXT


def test_the_reference_keeps_a_lesson_as_an_edit_and_reads_no_summary_at_startup() -> None:
    assert "\n### Keeping a Lesson\n" in SESSION_MANAGEMENT_TEXT
    assert "## Lessons Learned" not in SESSION_MANAGEMENT_TEXT
    assert "Lessons.md Template" not in SESSION_MANAGEMENT_TEXT
    assert SESSION_MANAGEMENT_TEXT.index("## Integration with BPE Workflow") < SESSION_MANAGEMENT_TEXT.index(
        "### Keeping a Lesson"
    )
    assert "Capturing Lessons" not in SESSION_MANAGEMENT_TEXT
    assert "Find the Most Recent Summary" not in SESSION_MANAGEMENT_TEXT
    startup = SESSION_MANAGEMENT_TEXT.split("### `/bpe:execute-plan` Startup", 1)[1].split("\n### ", 1)[0]
    assert "notes file" in startup
    assert "git log -5" in startup


def needs_you_section() -> str:
    return PROTOCOL_TEXT.split("\n### The Needs-You List\n", 1)[1].split("\n## ", 1)[0]


def per_turn_step(number: str, following: str) -> str:
    per_turn = PROTOCOL_TEXT.split("\n### Per Turn\n", 1)[1]
    return per_turn.split(f"\n{number}. ", 1)[1].split(f"\n{following}. ", 1)[0]


def test_the_needs_you_list_survives_a_clear_in_both_modes() -> None:
    section = needs_you_section()

    assert "`.ai-sessions/notes.md`" in section
    assert "`## Owner Items`" in section
    assert "summary" not in section
    assert "`.ai-sessions/goal/`" in section


def test_a_non_empty_needs_you_list_opens_with_its_name() -> None:
    assert "opens with the line `Needs you:`" in needs_you_section()


def test_a_step_mode_run_closes_with_the_needs_you_list_after_its_verified_finalize() -> None:
    step8 = per_turn_step("8", "9")

    assert "step mode" in step8.lower()
    assert "### The Needs-You List" in step8


def test_an_unruled_deferral_is_carried_as_a_decision_owner_item_stated_once() -> None:
    step6 = per_turn_step("6", "7")

    assert "`owner_reason: decision`" in step6
    assert "`executor-deferred`" in step6
    assert PROTOCOL_TEXT.count("`executor-deferred`") == 1
    info_section = PROTOCOL_TEXT.split("\n### Finalize-Red and Info Findings\n", 1)[1].split("\n## ", 1)[0]
    assert "Per Turn step 6" in info_section
    assert "with the executor's reason, so" not in PROTOCOL_TEXT


def test_no_owner_item_is_written_for_a_block_that_holds_only_a_pair_line() -> None:
    assert "pair line" in notes_section()
    finalize = EXECUTOR_PROTOCOL_TEXT.split("### Finalize Procedure", 1)[1]
    assert "holds no finding" in finalize


def test_a_sweep_start_removes_the_earlier_sweeps_saved_blocks_before_start_batch() -> None:
    prefix = "The sweep runs under the batch key `sweep`"
    line = next(text for text in PROTOCOL_TEXT.splitlines() if text.startswith(prefix))

    assert "findings-sweep-*.json" in line
    assert "probes_dir" in line
    assert line.index("findings-sweep-*.json") < line.index("goal-state.py start-batch sweep")


def test_the_notes_file_does_not_name_its_bullets_as_the_needs_you_source() -> None:
    assert "builds its `Needs you` list from these bullets" not in notes_section()


def recheck_section() -> str:
    return PROTOCOL_TEXT.split("\n### Re-Check\n", 1)[1].split("\n### ", 1)[0]


def test_a_confirm_rules_on_a_deferral_the_executor_found_itself() -> None:
    recheck = recheck_section()

    assert "`<file>: <reason>`" in recheck
    assert "`rule: executor-deferred`" in recheck
    assert "`owner_reason: decision`" in recheck
    assert "report it as `warn` (or `block` with evidence) under that rule" in recheck
    assert "Read the file and the reason against the plan step and the fences, the same way." in recheck
    assert "`<file>: <reason>`" in (AGENTS_DIR / "validator.md").read_text(encoding="utf-8")


def test_the_needs_you_list_and_the_sweep_carry_the_last_fix_rounds_deferrals() -> None:
    sweep = PROTOCOL_TEXT.split("\n## Final Sweep\n", 1)[1].split("\n### The Needs-You List\n", 1)[0]

    assert "the state's `deferred`" in needs_you_section()
    assert "the state's `deferred`" in sweep
    assert "even when the round changed no file" in sweep
    assert "When that round was the sweep's last fix round, its still-deferred entries are recorded with them." in sweep


@pytest.mark.parametrize("agent_file", AGENT_FILES, ids=lambda path: path.name)
def test_one_exception_to_the_block_grade_in_every_severity_statement(agent_file: Path) -> None:
    severity = PROTOCOL_TEXT.split("\n## Severity guidance\n", 1)[1].split("\n## ", 1)[0]

    assert "The rule is symmetrical for a defect the run can fix:" in severity
    assert "with two exceptions" in severity
    assert "`pre-existing-large` is `info` whatever its reach" in severity
    assert "`decision` is no exception" in severity
    assert "`decision` is no exception" in recheck_section() or "never regraded" in recheck_section()
    if agent_file.name in ("validator.md", "final-validator.md"):
        assert "`decision` is no exception" in agent_file.read_text(encoding="utf-8")


def test_the_sweep_keeps_a_recorded_owner_item_as_info_while_its_reason_holds() -> None:
    """Owner reasons come first at the sweep too: a recorded item is a warn only when its reason no longer applies."""
    final_validator = (REPO_ROOT / "bpe" / "agents" / "final-validator.md").read_text()

    assert "owner reasons come first here as everywhere" in PROTOCOL_TEXT
    assert "One whose owner reason no longer applies" in PROTOCOL_TEXT
    assert "unless it is small or the run introduced it" not in PROTOCOL_TEXT
    assert "a `warn` only when its owner reason no longer applies" in final_validator
    assert "a `warn` when it is small or run-introduced" not in final_validator


def test_every_executor_dispatch_form_carries_the_test_line() -> None:
    step4 = PROTOCOL_TEXT.split("4. Execute one state-machine step", 1)[1].split("\n5. ", 1)[0]

    assert "Every executor dispatch carries `Test: <command>`" in step4
    for form in ("a cold fallback", "a return", "a sweep fix", "a sweep finalize", "a finalize-red fix"):
        assert form in step4, form
    recovery = PROTOCOL_TEXT.split("\n## Interrupted dispatches", 1)[1].split("\n## Stops", 1)[0]
    assert "carries the `Test:` line" in recovery
    red = PROTOCOL_TEXT.split("\n## Finalize-red recovery", 1)[1].split("\n## Final Sweep", 1)[0]
    assert "`Test:` line" in red
    sweep = PROTOCOL_TEXT.split("\n## Final Sweep", 1)[1].split("\n## Severity guidance", 1)[0]
    assert "carries the `Test:` line" in sweep


def test_playbook_step_4_runs_the_report_script_and_names_its_exit_codes() -> None:
    step4 = PROTOCOL_TEXT.split("4. Execute one state-machine step", 1)[1].split("\n5. ", 1)[0]

    assert "validate-report.py" in step4
    for code in ("Exit 0", "Exit 1", "Exit 2"):
        assert code in step4, code
    step7 = PROTOCOL_TEXT.split("\n7. For a finalize dispatch return:", 1)[1].split("\n7b. ", 1)[0]
    assert "validate-report.py" in step7


def test_the_executor_protocol_runs_every_test_through_run_tests_in_all_three_procedures() -> None:
    for heading, end in (
        ("### Implement Procedure", "### Fix Procedure"),
        ("### Fix Procedure", "### Self-Check"),
        ("### Finalize Procedure", None),
    ):
        body = EXECUTOR_PROTOCOL_TEXT.split("\n" + heading + "\n", 1)[1]
        if end:
            body = body.split("\n" + end + "\n", 1)[0]
        assert "goal-state.py run-tests" in body, heading
        assert "validate-report.py" in body, heading
    assert 'goal-state.py run-tests -- "<command>"' in EXECUTOR_PROTOCOL_TEXT


def test_the_executor_protocol_and_agent_name_the_report_script() -> None:
    agent = (AGENTS_DIR / "step-executor.md").read_text(encoding="utf-8")

    assert "validate-report.py" in EXECUTOR_PROTOCOL_TEXT
    assert "validate-report.py" in agent
    assert "goal-state.py run-tests" in agent


def test_the_test_command_has_one_run_and_a_failing_finalize_report_gets_no_return() -> None:
    assert "the recorded `run-tests` run is its single run" in EXECUTOR_PROTOCOL_TEXT
    assert "is not run here" in EXECUTOR_PROTOCOL_TEXT
    step4 = PROTOCOL_TEXT.split("4. Execute one state-machine step", 1)[1].split("\n5. ", 1)[0]
    assert "for every report that returns" in step4
    assert "fallback triggers above" in step4
    assert "A Finalize-Report that exits 1 gets no Report return" in step4


def test_playbook_step_5_runs_the_findings_script_with_the_batch_and_takes_exit_four_as_untied() -> None:
    step5 = PROTOCOL_TEXT.split("\n5. For a validator dispatch:", 1)[1].split("\n6. Verdict handling", 1)[0]

    assert "`Batch: <name>`" in step5
    assert "Batch: sweep" in step5
    assert "validate-findings.py --batch <name>" in step5
    assert "Exit 4" in step5
    assert "without the flag" in step5
    assert "count together" in step5


def test_the_sweep_dispatch_and_stops_table_name_the_batch_flag_and_exit_four() -> None:
    sweep = PROTOCOL_TEXT.split("\n## Final Sweep", 1)[1].split("\n## Severity guidance", 1)[0]
    stops = PROTOCOL_TEXT.split("\n## Stops", 1)[1].split("\n## Rounds", 1)[0]

    assert "`Batch:` `sweep`" in sweep
    assert "--batch sweep" in sweep
    row = next(line for line in stops.splitlines() if "second stale findings block" in line)
    assert "exit 4" in row


def test_the_schema_section_requires_tree_and_batch_in_a_dispatched_block_and_a_rule_on_a_block_finding() -> None:
    schema = PROTOCOL_TEXT.split("\n## Findings schema (canonical)", 1)[1].split("\n## Linter-sourced findings", 1)[0]

    assert "required in a block a goal run dispatched" in schema
    assert "required on a `block` finding" in schema
    assert "exits 4" in schema.lower() or "4 when" in schema


@pytest.mark.parametrize("agent_file", VALIDATOR_FILES, ids=lambda path: path.name)
def test_both_validators_name_the_batch_input_and_the_batch_flag(agent_file: Path) -> None:
    text = agent_file.read_text(encoding="utf-8")

    assert "`Batch:`" in text
    assert "--batch" in text


def test_the_validator_procedure_runs_the_script_with_the_batch_and_repairs_exit_four() -> None:
    step8 = PROTOCOL_TEXT.split("\n8. Validate the block.", 1)[1].split("\n9. Return", 1)[0]

    assert "--batch <that name>" in step8
    assert "Exit 4" in step8


def test_a_dropped_block_reruns_the_validator_on_the_passes_one_snapshot_and_the_agent_detail_lists_it() -> None:
    step5 = PROTOCOL_TEXT.split("\n5. For a validator dispatch:", 1)[1].split("\n6. Verdict handling", 1)[0]
    assert "That rerun takes no new snapshot" in step5
    assert "The rerun after a dropped block takes no new snapshot either" in step5
    tail = PROTOCOL_TEXT.split("### What the Orchestrator Does with Your Output", 1)[1]
    assert "drops your block and dispatches you again" in tail
    assert "exits 4" in tail


def test_the_orchestrator_output_list_reads_as_one_list_ending_in_the_dropped_block_bullet() -> None:
    tail = PROTOCOL_TEXT.split("### What the Orchestrator Does with Your Output", 1)[1]

    assert "and does one of these:" in tail
    assert "findings present)," in tail
    assert "once per pass, Per Turn step 5)." in tail


def executor_section(heading: str) -> str:
    return EXECUTOR_PROTOCOL_TEXT.split(f"\n{heading}\n", 1)[1].split("\n### ", 1)[0]


def test_the_opening_reads_name_the_notes_file_for_every_mode() -> None:
    section = executor_section("### Opening Reads")

    assert "`.ai-sessions/notes.md`" in section
    assert "every mode reads it when it exists" in section


def test_the_finalize_procedure_writes_owner_items_and_no_summary() -> None:
    section = EXECUTOR_PROTOCOL_TEXT.split("\n### Finalize Procedure\n", 1)[1]

    assert "No session summary is written" in section
    assert "`## Owner Items`" in section
    assert "already a bullet there is skipped" in section
    assert "the notes file is staged when it changed" in section
    assert "holds no finding" in section


def test_the_executor_protocol_never_names_implementation_notes() -> None:
    assert "implementation-notes.md" not in EXECUTOR_PROTOCOL_TEXT


def test_the_agent_file_has_no_lessons_report_line() -> None:
    text = (AGENTS_DIR / "step-executor.md").read_text(encoding="utf-8")

    assert "Lessons:" not in text


def test_per_turn_step_7_checks_the_sha_the_tests_and_the_todo_and_no_session_file() -> None:
    step7 = per_turn_step("7", "7b")

    for letter in ("a", "c", "d"):
        assert f"\n   {letter}. " in step7, letter
    assert "\n   b. " not in step7
    assert "session-" not in step7


def test_the_closing_message_names_the_archive_command_after_the_needs_you_list() -> None:
    step3 = per_turn_step("3", "4")

    assert "`Needs you` list" in step3
    assert step3.index("`/bpe:plan --archive`") > step3.index("`Needs you` list")


def test_the_goal_skill_says_no_commit_includes_a_session_summary() -> None:
    text = (REPO_ROOT / "bpe" / "skills" / "goal" / "SKILL.md").read_text(encoding="utf-8").lower()

    assert "session summary" not in text
    assert "session-summary" not in text
    assert "lessons.md" not in text


def test_the_validator_procedure_accepts_a_notes_file_deviation_as_context() -> None:
    step3 = PROTOCOL_TEXT.split("3. Obtain the diff.", 1)[1].split("\n4. Load the consultation tools.", 1)[0]

    assert "`.ai-sessions/notes.md`" in step3
    assert "`## Deviations`" in step3
    assert "accepted context, not a finding" in step3
    assert "implementation-notes" not in step3


def test_the_final_sweep_reads_owner_items_in_the_notes_file_and_no_summary() -> None:
    sweep = PROTOCOL_TEXT.split("\n## Final Sweep\n", 1)[1].split("\n### The Needs-You List\n", 1)[0]

    assert "## Owner Items" in sweep
    assert "session-*.md" not in sweep
    assert "Follow-Ups" not in sweep
    assert "`Dropped bullets:`" in sweep


def test_no_validator_file_names_a_session_summary_or_the_old_notes_file() -> None:
    for agent_file in VALIDATOR_FILES:
        text = agent_file.read_text(encoding="utf-8")
        assert "Follow-Ups" not in text
        assert "implementation-notes" not in text
        assert "session-*.md" not in text
    assert "`## Owner Items`" in (AGENTS_DIR / "final-validator.md").read_text(encoding="utf-8")
    assert "`## Deviations`" in (AGENTS_DIR / "validator.md").read_text(encoding="utf-8")


def sweep_section() -> str:
    return PROTOCOL_TEXT.split("\n## Final Sweep\n", 1)[1].split("\n### The Needs-You List\n", 1)[0]


def test_dropped_bullets_are_defined_once_in_the_executor_protocol() -> None:
    assert EXECUTOR_PROTOCOL_TEXT.count("`Dropped bullets:` is") == 1
    definition = next(line for line in EXECUTOR_PROTOCOL_TEXT.splitlines() if "`Dropped bullets:` is" in line)

    assert "verbatim" in definition
    assert "orchestrator" in definition
    assert "`warn`" in definition


def test_every_sweep_finalize_removes_the_dropped_bullets_in_both_protocols() -> None:
    finalize = EXECUTOR_PROTOCOL_TEXT.split("\n### Finalize Procedure\n", 1)[1]
    per_mode = EXECUTOR_PROTOCOL_TEXT.split("- `finalize` with `Step: sweep`", 1)[1].split("\n- `finalize`:", 1)[0]

    assert "Any `Step: sweep` finalize removes each bullet" in finalize
    assert "Any `Step: sweep` finalize removes each bullet" in per_mode
    assert "fixes commit" in sweep_section()
    assert "also removes" in sweep_section()


def test_a_clean_tree_sweep_finalize_may_carry_info_findings_or_dropped_bullets() -> None:
    step1 = EXECUTOR_PROTOCOL_TEXT.split("1. Branch and tree-state check.", 1)[1].split("\n2. Final test run.", 1)[0]
    per_mode = EXECUTOR_PROTOCOL_TEXT.split("- `finalize` with `Step: sweep`", 1)[1].split("\n- `finalize`:", 1)[0]

    for text in (step1, per_mode):
        assert "`Info findings:` block or a `Dropped bullets:` list" in text
    assert "a finding remains that is not yet a bullet, or a bullet no longer holds" in sweep_section()


def test_a_bullet_graded_warn_and_fixed_is_dropped_by_the_fixes_finalize() -> None:
    assert "graded `warn`" in sweep_section()
    assert "confirmed fixed" in sweep_section()
    assert "owner item bullet the sweep dropped as no longer holding is not listed" in needs_you_section()


def test_step_mode_reads_one_source_for_its_owner_items() -> None:
    section = needs_you_section()
    step_mode = section.split("- Step mode has no sweep:", 1)[1].split("\n\nAn item the sweep", 1)[0]

    assert "git show <sha> -- .ai-sessions/notes.md" in step_mode
    assert "same entries" not in step_mode
    assert "lesson" in step_mode


def test_no_sentence_sends_findings_to_a_summary() -> None:
    assert "summary's Follow-Ups" not in EXECUTOR_PROTOCOL_TEXT
    assert "summary's `## Follow-Ups`" not in EXECUTOR_PROTOCOL_TEXT


def test_the_stops_table_names_the_archive_command_in_the_normal_close() -> None:
    stops = PROTOCOL_TEXT.split("\n## Stops\n", 1)[1].split("\n## Rounds\n", 1)[0]

    assert "`/bpe:plan --archive`" in stops


def test_the_needs_you_list_names_one_source_for_step_mode_owner_items() -> None:
    section = needs_you_section()
    step_mode = section.split("- Step mode has no sweep:", 1)[1].split("\n\nAn item the sweep", 1)[0]

    assert step_mode.startswith(" the owner items the step's finalize added to `## Owner Items`")
    assert "a lesson item included" in step_mode
    assert "Info findings:" not in step_mode
    assert "built from the run's owner items" in section
    assert "built from the `info` findings" not in section


SKILLS_DIR = REPO_ROOT / "bpe" / "skills"


def skill_text(name: str) -> str:
    return (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")


def test_session_summary_writes_a_retro_and_prompts_for_nothing_else() -> None:
    text = skill_text("session-summary")

    assert ".ai-sessions/retro/" in text
    assert "archive" not in text.lower()
    assert "lessons.md" not in text


def test_wtf_wid_reads_no_session_summary() -> None:
    assert "session-*.md" not in skill_text("wtf-wid")


def test_execute_plan_reads_the_notes_file_and_no_summary() -> None:
    text = skill_text("execute-plan")

    assert ".ai-sessions/notes.md" in text
    assert "most recent session summary" not in text


def test_plan_skill_has_no_accomplishment_render_and_archive_names_the_notes_file() -> None:
    text = skill_text("plan")

    assert "render-artifact.py accomplishment" not in text
    assert ".ai-sessions/notes.md" in text


def archive_routine_steps() -> tuple[str, str]:
    routine = skill_text("plan").split("### Archive routine", 1)[1].split("\n6. Proceed to generate", 1)[0]
    step_4 = routine.split("\n4. ", 1)[1].split("\n5. ", 1)[0]
    step_5 = routine.split("\n5. ", 1)[1]
    return step_4, step_5


def test_archive_deletes_the_notes_file_only_when_the_fold_in_ran_or_on_an_explicit_yes() -> None:
    step_4, step_5 = archive_routine_steps()

    assert "only when the fold-in ran" in step_4
    assert "delete plan.md and todo.md, and `.ai-sessions/notes.md`" not in step_4
    assert "only on an explicit yes" in step_5
    assert "no entry is lost" in step_5


def test_archive_stops_without_deleting_anything_when_the_fold_in_stops_on_pending_decisions() -> None:
    step_4, _ = archive_routine_steps()

    assert "decisions-pending.md" in step_4
    assert "ends early" in step_4


def test_archive_flag_handling_reports_a_retired_plan_not_an_archive_location() -> None:
    assert "Report where the archive landed" not in skill_text("plan")


def test_archive_early_exits_end_the_skill_even_with_regen_and_delete_nothing() -> None:
    text = skill_text("plan")
    early = text.split("**Ending early.**", 1)[1].split("\n\nDraft a detailed", 1)[0]

    for exit_name in ("declined slug", "`decisions-pending.md`", "declined diff"):
        assert exit_name in early
    assert "even with `--regen`" in early
    assert "skip steps 5 and 6" in early
    assert "do not report the plan as retired" in early
    assert "Each deletes nothing" in early


def test_archive_steps_point_each_stop_and_decline_at_the_early_exit() -> None:
    step_4, step_5 = archive_routine_steps()

    assert step_4.count('"Ending early"') == 2
    assert step_5.startswith("After the spec write")
    assert "tell the user the notes file was kept" in step_5


def test_regen_flag_items_defer_to_the_early_exit() -> None:
    flags = skill_text("plan").split("### Archive routine", 1)[0]

    assert "unless the routine ended early" in flags


def old_records_section() -> str:
    text = skill_text("retrofit")
    assert "## Old Records (resync only)" in text
    return text.split("## Old Records (resync only)", 1)[1]


def test_retrofit_has_an_old_records_section_with_both_counting_patterns() -> None:
    section = old_records_section()

    assert "git ls-files ':(glob).ai-sessions/session-*.md'" in section
    assert (
        "git ls-files ':(glob).ai-sessions/*/plan.md' ':(glob).ai-sessions/*/todo.md'"
        " ':(exclude).ai-sessions/research/*' ':(exclude).ai-sessions/handoffs/*'"
        " ':(exclude).ai-sessions/retro/*'"
    ) in section


def test_old_records_cleanup_commits_nothing_and_leaves_the_kept_files_alone() -> None:
    section = old_records_section()

    assert "commits nothing" in section
    assert "accomplishment.md" in section
    assert "git rm" in section


def test_old_records_removes_three_groups_and_leaves_an_untracked_lesson_file_alone() -> None:
    section = old_records_section()
    never_touched = section.split("4. Never touched:", 1)[1]
    removal_step = section.split("3. Otherwise", 1)[1].split("4. Never touched:", 1)[0]

    assert "three groups" in section
    assert "run `git rm` on the three groups" in removal_step
    assert "git does not track it" in section
    assert "an untracked `lessons.md` or `lessons-pruned.md`" in never_touched
    assert "`lessons.md`, every" not in never_touched


def init_scratch_repo(root: Path, file_names: list[str], *, track: bool) -> None:
    import subprocess

    for file_name in file_names:
        path = root / file_name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    if track:
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)


def list_tracked_files(root: Path, command: str) -> set[str]:
    import shlex
    import subprocess

    completed = subprocess.run(shlex.split(command), cwd=root, check=True, capture_output=True, text=True)
    return set(completed.stdout.split())


def test_old_records_pathspecs_match_only_top_level_records_and_archive_copies(tmp_path: Path) -> None:
    import re

    commands = re.findall(r"`(git ls-files [^`]+)`", old_records_section())
    assert len(commands) == 3
    file_names = [
        ".ai-sessions/session-1.md",
        ".ai-sessions/session-y/z.md",
        ".ai-sessions/slug/plan.md",
        ".ai-sessions/slug/todo.md",
        ".ai-sessions/slug/sub/todo.md",
        ".ai-sessions/research/deep/plan.md",
        ".ai-sessions/research/plan.md",
        ".ai-sessions/research/todo.md",
        ".ai-sessions/handoffs/plan.md",
        ".ai-sessions/handoffs/todo.md",
        ".ai-sessions/retro/plan.md",
        ".ai-sessions/retro/todo.md",
        ".ai-sessions/research/note.md",
        ".ai-sessions/lessons.md",
        ".ai-sessions/lessons-pruned.md",
        ".ai-sessions/slug/lessons.md",
        ".ai-sessions/research/lessons.md",
    ]
    init_scratch_repo(tmp_path, file_names, track=True)

    assert list_tracked_files(tmp_path, commands[0]) == {".ai-sessions/session-1.md"}
    assert list_tracked_files(tmp_path, commands[1]) == {".ai-sessions/slug/plan.md", ".ai-sessions/slug/todo.md"}
    assert list_tracked_files(tmp_path, commands[2]) == {".ai-sessions/lessons.md", ".ai-sessions/lessons-pruned.md"}


def test_old_records_lists_no_lesson_file_that_git_does_not_track(tmp_path: Path) -> None:
    import re

    commands = re.findall(r"`(git ls-files [^`]+)`", old_records_section())
    init_scratch_repo(tmp_path, [".ai-sessions/lessons.md"], track=False)

    assert list_tracked_files(tmp_path, commands[2]) == set()


def test_the_implement_procedure_logs_deviations_before_the_recorded_test_run() -> None:
    body = EXECUTOR_PROTOCOL_TEXT.split("\n### Implement Procedure\n", 1)[1].split("\n### Fix Procedure\n", 1)[0]
    deviations = body.index("Deviations log")
    recorded_run = body.index("Run the self-check")

    assert deviations < recorded_run


def test_regen_alone_lists_the_notes_entries_and_deletes_the_file_on_one_yes() -> None:
    flags = skill_text("plan").split("### Archive routine", 1)[0]
    item = next(line for line in flags.splitlines() if line.startswith("6. "))

    assert "`.ai-sessions/notes.md`" in item
    assert "list every entry" in item
    assert "On a no, stop and delete nothing" in item


def test_the_notes_lifecycle_names_regen() -> None:
    section = SESSION_MANAGEMENT_TEXT.split("## Notes File (notes.md)", 1)[1].split("\n## Plan Archives\n", 1)[0]
    lifecycle = section.split("**Lifecycle.**", 1)[1]

    assert "`/bpe:plan --regen`" in lifecycle
    assert "The file has no title line" in section


def test_the_implement_deviation_step_copies_the_reference_entry_shape() -> None:
    implement = EXECUTOR_PROTOCOL_TEXT.split("\n### Implement Procedure\n", 1)[1].split("\n### ", 1)[0]
    step = implement.split("Deviations log", 1)[1]

    assert "copy the entry shape of its example exactly" in step


def test_the_sweep_keeps_a_lesson_bullet_for_the_owner() -> None:
    sweep = PROTOCOL_TEXT.split("\n## Final Sweep\n", 1)[1].split("\n## ", 1)[0]
    task = sweep.split("2. It reads the bullets under `## Owner Items`", 1)[1].split("\n3. ", 1)[0]

    assert "A lesson bullet" in task
    assert "never graded `warn` and never applied" in task


def test_the_deviations_heading_is_retired_as_a_heading_only() -> None:
    lines = (REPO_ROOT / "tests" / "retired-phrases.txt").read_text(encoding="utf-8").splitlines()

    assert "## Deviations from Plan" in lines
    assert "Deviations from Plan" not in lines


def test_the_executor_protocol_picks_the_test_command_in_its_hard_invariants() -> None:
    invariants = EXECUTOR_PROTOCOL_TEXT.split("## Hard invariants (all modes)", 1)[1].split("\n## ", 1)[0]

    assert 'goal-state.py test-command --full "<the dispatch\'s Test: line>"' in invariants
    assert "never chooses a command by its own judgment" in invariants
    assert "picking again before the rerun" in invariants


def test_each_executor_procedure_runs_the_picked_command_through_run_tests() -> None:
    for heading in ("### Implement Procedure", "### Fix Procedure", "### Finalize Procedure"):
        procedure = EXECUTOR_PROTOCOL_TEXT.split(f"\n{heading}\n", 1)[1].split("\n### ", 1)[0]

        assert "picked command" in procedure, heading
        assert "goal-state.py run-tests" in procedure, heading


def test_the_executor_agent_points_at_the_picked_command_rule() -> None:
    text = (AGENTS_DIR / "step-executor.md").read_text(encoding="utf-8")

    assert "goal-state.py test-command --full" in text
    assert "never replaced by a command you chose" in text


def test_the_report_check_asks_test_command_and_names_rev_for_a_finalize_report() -> None:
    step4 = per_turn_step("4", "5")

    assert 'goal-state.py test-command --full "<Test: line>"' in step4
    assert "--rev <the reported commit SHA>" in step4
    assert "pass the line it prints as `--test-cmd`" in step4
    assert "A `Failure:` block needs no pick" in step4


def test_the_playbook_says_the_test_line_is_the_full_command() -> None:
    step4 = per_turn_step("4", "5")

    assert "That line is the full command" in step4
    assert "there is no new send-back kind" in step4


def final_sweep_section() -> str:
    return PROTOCOL_TEXT.split("\n## Final Sweep\n", 1)[1].split("\n## ", 1)[0]


def test_the_final_sweep_does_four_tasks_and_the_fourth_checks_claude_md() -> None:
    sweep = final_sweep_section()
    fourth = sweep.split("\n4. ", 1)[1].split("\n\n", 1)[0]

    assert "does four things beyond a per-batch review" in sweep
    assert "the four tasks above run at pass 1 only" in sweep
    for needle in ("CLAUDE.md", "`doc.claude-md`", "`warn`", "a file the branch changed or a directory above one"):
        assert needle in fourth, needle
    assert "`path:line`" in fourth
    assert ".claude/rules/" in fourth
    assert "never a file under `.claude/rules/`" in fourth


def test_the_fourth_sweep_task_grades_a_claude_md_outside_the_paths_fence_as_an_owner_item() -> None:
    fourth = final_sweep_section().split("\n4. ", 1)[1].split("\n\n", 1)[0]

    assert "matches no `paths:` glob" in fourth
    assert "`info` with `owner_reason: decision`" in fourth
    assert "the run does not edit the file" in fourth


def test_the_final_validator_has_a_sixth_difference_for_claude_md() -> None:
    text = (REPO_ROOT / "bpe" / "agents" / "final-validator.md").read_text(encoding="utf-8")
    sixth = text.split("\n6. ", 1)[1].split("\n\n", 1)[0]

    assert "CLAUDE.md" in sixth
    assert "task 4" in sixth
    assert "three things beyond" not in PROTOCOL_TEXT
    assert "three tasks above" not in PROTOCOL_TEXT


def test_the_final_sweep_opens_with_the_full_command_before_pass_1() -> None:
    sweep = final_sweep_section()
    opening = sweep.split("before the pass-1 dispatch", 1)[1]

    assert 'goal-state.py run-tests -- "<Test: line>"' in opening
    assert opening.index("run-tests") < opening.index("pass 1 still follows")


def test_the_opening_full_run_comes_after_start_batch_sweep() -> None:
    assert "After `start-batch sweep` and before the pass-1 dispatch" in final_sweep_section()


def test_the_opening_sweep_block_is_full_test_failure_saved_as_sweep_0_and_uses_no_pass() -> None:
    opening = final_sweep_section().split("before the pass-1 dispatch", 1)[1]

    assert "`rule: full-test-failure`" in opening
    assert "`findings-sweep-0.json`" in opening
    assert "uses none of the sweep's four passes" in opening
    assert "executor-`Failure:` row" in opening


def test_the_interrupted_dispatches_section_reruns_the_sweep_for_the_opening_fix() -> None:
    heading = "\n## Interrupted dispatches (usage limits, crashes)\n"
    interrupted = PROTOCOL_TEXT.split(heading, 1)[1].split("\n## ", 1)[0]

    assert "opening `mode=fix` for the final sweep's `full-test-failure` block" in interrupted
    assert "takes the sweep case of Per Turn step 2" in interrupted
    assert "resent from `findings-sweep-0.json`" not in interrupted
    assert "starts with the opening run of the full command again" in interrupted


def test_the_needs_you_list_reads_no_opening_block() -> None:
    holds_no_info = "`findings-sweep-0.json`, the opening `full-test-failure` block, holds no `info` finding"
    assert holds_no_info in needs_you_section()


def test_stops_has_a_row_for_test_command_exit_1() -> None:
    stops = PROTOCOL_TEXT.split("\n## Stops\n", 1)[1].split("\n## ", 1)[0]

    assert "`goal-state.py test-command` exits 1" in stops
    assert "`test-command` exit 1" in per_turn_step("4", "5")


def test_the_fix_report_template_and_table_hold_a_dropped_line() -> None:
    agent_text = (REPO_ROOT / "bpe" / "agents" / "step-executor.md").read_text()
    template = agent_text.split("Fix-Report:\n", 1)[1].split("```", 1)[0]
    table = EXECUTOR_PROTOCOL_TEXT.split("### Fix-Report", 1)[1].split("### Finalize-Report", 1)[0]

    assert "\nDropped:" in template
    assert "| `Dropped:` |" in table


def severity_section() -> str:
    return PROTOCOL_TEXT.split("\n## Severity guidance\n", 1)[1].split("\n## ", 1)[0]


def test_severity_guidance_grades_a_harmless_shown_bug_as_a_warn() -> None:
    severity = severity_section()

    assert "loses, changes, or exposes no data" in severity
    assert "blocks no action" in severity
    assert "corrects itself" in severity
    assert "`harmless`" in severity


def test_the_findings_schema_table_has_a_harmless_row() -> None:
    schema = PROTOCOL_TEXT.split("\n## Findings schema (canonical)\n", 1)[1].split("\n### Example\n", 1)[0]

    assert any(line.startswith("| `harmless` |") for line in schema.splitlines())
    assert "`harmless`" in PROTOCOL_TEXT.split("\n8. Validate the block.", 1)[1].split("\n9. ", 1)[0]


@pytest.mark.parametrize("agent_file", [*VALIDATOR_FILES, REPO_ROOT / "bpe" / "references" / "validator-protocol.md"])
def test_no_file_says_shown_wrong_behavior_is_never_graded_below_block(agent_file: Path) -> None:
    assert "never graded below" not in agent_file.read_text(encoding="utf-8")


@pytest.mark.parametrize("agent_file", VALIDATOR_FILES, ids=lambda path: path.name)
def test_validator_agents_name_both_block_exceptions(agent_file: Path) -> None:
    text = agent_file.read_text(encoding="utf-8")

    assert "`harmless`" in text
    assert "`pre-existing-large`" in text
    assert 'protocol "## Severity guidance"' in text


def rounds_section() -> str:
    return PROTOCOL_TEXT.split("\n## Rounds\n", 1)[1].split("\n## ", 1)[0]


def stops_section() -> str:
    return PROTOCOL_TEXT.split("\n## Stops\n", 1)[1].split("\n## ", 1)[0]


def per_turn_step_6() -> str:
    return PROTOCOL_TEXT.split("\n6. Verdict handling", 1)[1].split("\n7. ", 1)[0]


def test_rounds_has_four_passes_and_a_simplify_section() -> None:
    rounds = rounds_section()

    assert "\n### Pass 4, the Last Confirm\n" in rounds
    assert "\n### Pass 3, Confirm\n" in rounds
    assert "\n### Pass 3, the Last Confirm\n" not in rounds
    assert "\n### Simplify Rounds\n" in rounds
    assert (
        rounds.index("\n### Pass 2, Confirm\n")
        < rounds.index("\n### Simplify Rounds\n")
        < rounds.index("\n### Pass 3, Confirm\n")
    )


def test_per_turn_step_6_runs_the_simplify_check() -> None:
    step = per_turn_step_6()

    assert "goal-state.py near-delta" in step
    assert "`Simplify:`" in step
    assert "validate-report.py" in step
    assert "--simplify" in step
    assert "goal-state.py append dropped" in step
    assert "goal-state.py append simplify_lines" in step


def test_stops_table_stops_on_a_block_at_pass_4_only() -> None:
    rows = [line for line in stops_section().splitlines() if line.startswith("|")]

    assert any(row.startswith("| A `block` at pass 4") for row in rows)
    assert not any(row.startswith("| A `block` at pass 3") for row in rows)
    assert any("near-delta" in row for row in rows)


def test_the_protocol_no_longer_calls_three_passes_the_whole_loop() -> None:
    assert "Three passes are the whole loop" not in PROTOCOL_TEXT
    assert "no pass 4" not in PROTOCOL_TEXT
    assert "the batch has three passes at most" not in PROTOCOL_TEXT
    assert "`block` at pass 3 => Failure" not in PROTOCOL_TEXT


def test_the_confirm_fields_and_state_keys_name_dropped_and_simplify_lines() -> None:
    assert "`Dropped:` (the state's `dropped`" in PROTOCOL_TEXT
    assert "`dropped`" in PROTOCOL_TEXT.split("1b. STATE:", 1)[1].split("\n2. ", 1)[0]
    assert "`simplify_lines`" in PROTOCOL_TEXT.split("1b. STATE:", 1)[1].split("\n2. ", 1)[0]
    assert "`rule: simplify-dropped`" in PROTOCOL_TEXT


def test_a_simplify_round_with_no_delta_skips_near_delta() -> None:
    step = per_turn_step_6()

    assert "only when the report's `Delta:` is a pair" in step
    assert "with `Delta: none` append no `simplify_lines` entry" in step
    assert "each entry of its `Dropped:` line (none when it reads `none`)" in step


def fix_procedure() -> str:
    return EXECUTOR_PROTOCOL_TEXT.split("\n### Fix Procedure\n", 1)[1].split("\n### Self-Check\n", 1)[0]


def re_check_section() -> str:
    return PROTOCOL_TEXT.split("\n### Re-Check\n", 1)[1].split("\n### ", 1)[0]


def test_fix_procedure_states_what_a_simplify_line_allows() -> None:
    fix = fix_procedure()

    assert "`Simplify:`" in fix
    assert "fewer states and branches" in fix
    assert "files the batch touched" in fix
    assert "spec.md or the plan step names is never dropped" in fix
    assert "never name the same rule" in fix


def test_the_iter_row_runs_one_to_four() -> None:
    table = EXECUTOR_PROTOCOL_TEXT.split("### Fix-Report", 1)[1].split("### Finalize-Report", 1)[0]
    iter_row = next(line for line in table.splitlines() if line.startswith("| `Iter:` |"))

    assert "(1 to 4)" in iter_row


def test_re_check_rules_on_a_dropped_case_and_a_finding_in_the_last_fix_lines() -> None:
    re_check = re_check_section()

    assert "`Dropped:`" in re_check
    assert "`simplify.dropped-case`" in re_check
    assert "git diff -U3 <base> <head>" in re_check


def test_the_validator_agents_list_dropped_among_the_confirm_fields() -> None:
    validator = (REPO_ROOT / "bpe" / "agents" / "validator.md").read_text(encoding="utf-8")
    final = (REPO_ROOT / "bpe" / "agents" / "final-validator.md").read_text(encoding="utf-8")

    assert "`Dropped:`" in validator.split("## Inputs the orchestrator gives you", 1)[1].split("\n## ", 1)[0]
    assert "`Dropped:`" in final.split("Re-check after sweep fixes", 1)[1].split("\n\n", 1)[0]


def test_finalize_procedure_names_simplify_dropped_and_the_lines_line() -> None:
    finalize = EXECUTOR_PROTOCOL_TEXT.split("\n### Finalize Procedure\n", 1)[1]

    assert "`simplify-dropped`" in finalize
    assert "`lines:`" in finalize


def test_the_executor_agent_points_at_the_simplify_rule() -> None:
    agent = (REPO_ROOT / "bpe" / "agents" / "step-executor.md").read_text(encoding="utf-8")
    fix_mode = agent.split("## Mode: fix", 1)[1].split("\n## ", 1)[0]

    assert "`Simplify:`" in fix_mode


def test_the_docs_name_pass_4_as_the_last_pass() -> None:
    readme = (REPO_ROOT / "bpe" / "README.md").read_text(encoding="utf-8")
    mermaid = readme.split("```mermaid", 1)[1].split("```", 1)[0]
    goal_skill = (REPO_ROOT / "bpe" / "skills" / "goal" / "SKILL.md").read_text(encoding="utf-8")

    assert "block at pass 4" in mermaid
    for name in ("bpe/README.md", "README.md", "CLAUDE.md"):
        assert "A third pass is the last" not in (REPO_ROOT / name).read_text(encoding="utf-8")
    assert any(line.lstrip(" -").startswith("A `block` at pass 4") for line in goal_skill.splitlines())


def test_review_shows_only_the_changed_spec_units_unless_all_is_given() -> None:
    text = skill_text("review")
    head = text.split("\n---\n", 2)[1]

    assert "--all" in head
    assert "--all" in text
    assert "git diff HEAD -- spec.md" in text
    assert "goal-state.py base" in text
    assert "git status --porcelain -- spec.md" in text
    assert "plan.md and todo.md are always shown whole" in text
    assert "how many units are hidden" in text
    assert "/bpe:apply-review" in text


def test_the_loop_keeps_its_files_under_ai_sessions_and_not_in_the_git_directory() -> None:
    plugin = REPO_ROOT / "bpe"
    files = [path for path in plugin.rglob("*") if path.suffix in (".md", ".py", ".tmpl")]
    old_home = re.compile(r"git-dir\)?>?/bpe|\.git/bpe|absolute-git-dir")
    assert [str(path) for path in files if old_home.search(path.read_text(encoding="utf-8"))] == []
    assert "`.ai-sessions/goal/findings-<batch>-<iter>.json`" in PROTOCOL_TEXT
    assert "`.ai-sessions/goal/`: " in SESSION_MANAGEMENT_TEXT


def test_retrofit_does_not_read_the_loops_directory_as_a_plan_archive() -> None:
    retrofit = (SKILLS_DIR / "retrofit" / "SKILL.md").read_text(encoding="utf-8")
    assert "(not `goal/`, `handoffs/`, `research/`, or `retro/`)" in retrofit
