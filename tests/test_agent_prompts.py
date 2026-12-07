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
    size = len(agent_file.read_text(encoding="utf-8"))

    assert size < AGENT_PROMPT_TRIPWIRE, (
        f"{agent_file.name} is {size:,} characters, past the {AGENT_PROMPT_TRIPWIRE:,} tripwire. "
        "Check whether it restates procedure that lives in bpe/references/ and point at the reference instead. "
        "If the growth is role, invariants, modes, or report formats, raise the tripwire on purpose; "
        "do not shorten wording to fit it."
    )
