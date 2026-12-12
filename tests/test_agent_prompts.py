# ABOUTME: Guards the size of the agent prompt files under bpe/agents/ with a loose tripwire.
# ABOUTME: The number notices growth; it is not a wording budget, and procedure belongs in the protocol references.
"""Tripwire for the size of the shipped agent prompts."""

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


def test_playbook_returns_a_known_defects_report_once_and_stops_on_a_second() -> None:
    assert "`Known-defects return:`" in PROTOCOL_TEXT
    stops = PROTOCOL_TEXT.split("## Stops", 1)[1]
    assert "`Known-defects:` line" in stops
    assert "one carrying both lines" in PROTOCOL_TEXT or "one return carrying both lines" in PROTOCOL_TEXT


def test_executor_protocol_holds_no_one_line_info_wording() -> None:
    info_lines = [line for line in EXECUTOR_PROTOCOL_TEXT.splitlines() if "info" in line.lower()]

    assert not [line for line in info_lines if "one-line" in line]
    assert "Known-defects return" in EXECUTOR_PROTOCOL_TEXT


def test_execute_plan_does_not_check_an_item_off_over_a_known_defect() -> None:
    step = EXECUTE_PLAN_TEXT.split("10. **Do not check the item off over a known defect.**", 1)[1].split("\n11. ", 1)[0]

    assert "known defect" in EXECUTE_PLAN_TEXT
    assert "leave the item unchecked" in step
    assert "defect you know of" in step


def _return_naming_lines(text: str) -> list[str]:
    """Lines that name the Self-check return outside its own definition and outside the Stops table."""
    return [
        line
        for line in text.splitlines()
        if "Self-check return" in line
        and "that quotes the" not in line
        and not line.lstrip().startswith(("- Self-check return (", "Self-check return:", "|"))
    ]


@pytest.mark.parametrize("text", [EXECUTOR_PROTOCOL_TEXT, PROTOCOL_TEXT], ids=["executor-protocol", "playbook"])
def test_every_self_check_return_exemption_names_the_known_defects_return(text: str) -> None:
    lines = _return_naming_lines(text)

    assert lines
    for line in lines:
        assert "Known-defects return" in line, line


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


def test_the_known_defects_return_gives_its_fix_report_values() -> None:
    start = EXECUTOR_PROTOCOL_TEXT.index("- Known-defects return (")
    bullet = EXECUTOR_PROTOCOL_TEXT[start : EXECUTOR_PROTOCOL_TEXT.index("\n- ", start + 1)]

    assert "Fix Procedure" in bullet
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

    assert "repeats the first report's `Sites:`, `Deferred:`, and `Reproduced:`" in section
    assert "plus its own" in section
    assert "line also quotes the first report's `Sites:`, `Deferred:`, and `Reproduced:`" in PROTOCOL_TEXT


def test_the_delta_check_trigger_reads_deferred_on_the_first_report_and_any_return() -> None:
    line = next(line for line in PROTOCOL_TEXT.splitlines() if "passes its Self-check return" in line)

    assert "`Deferred: none` on the round's first Fix-Report and on any return's Fix-Report" in line


def test_one_stops_row_covers_a_report_that_answers_a_return_and_still_fails() -> None:
    stops = PROTOCOL_TEXT.split("## Stops", 1)[1]
    rows = [line for line in stops.splitlines() if "answers a return and still fails either check" in line]

    assert len(rows) == 1
    assert "one send-back per dispatch" in rows[0]
    assert "`Self-check:` or `Known-defects:` line" in rows[0]
    assert "second report with a" not in stops


def test_the_playbook_has_one_failure_rule_for_a_report_that_answers_a_return() -> None:
    step4 = PROTOCOL_TEXT.split("4. Execute one state-machine step", 1)[1].split("\n5. ", 1)[0]

    assert "A second report with" not in step4
    assert step4.count("is a Failure: echo the line, echo RESUME, STOP") == 1
