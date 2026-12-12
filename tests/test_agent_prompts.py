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
