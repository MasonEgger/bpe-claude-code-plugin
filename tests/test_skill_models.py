# ABOUTME: Checks which skills pin a model in their frontmatter and which run on the session's model.
# ABOUTME: Also checks the agents' model aliases and the model-tiers.md advice file.
"""Model tier checks for the shipped skills, agents, and references."""

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "bpe" / "skills"
AGENTS_DIR = REPO_ROOT / "bpe" / "agents"

SESSION_MODEL_SKILLS = ["apply-review", "brainstorm", "plan", "retrofit", "review"]
SONNET_SKILLS = [
    "commit-message",
    "execute-plan",
    "gh-issue",
    "goal",
    "handoff",
    "init",
    "new-issue",
    "session-summary",
    "wtf-wid",
]


def frontmatter_lines(path: Path) -> list[str]:
    """Return the lines between the first two '---' lines of a file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines and lines[0] == "---", f"{path} does not open with ---"
    for index in range(1, len(lines)):
        if lines[index] == "---":
            return lines[1:index]
    raise AssertionError(f"{path} never closes its frontmatter")


def model_lines(path: Path) -> list[str]:
    return [line for line in frontmatter_lines(path) if line.startswith("model:")]


def skill_file(name: str) -> Path:
    return SKILLS_DIR / name / "SKILL.md"


@pytest.mark.parametrize("name", SESSION_MODEL_SKILLS)
def test_session_model_skill_has_no_model_line(name: str) -> None:
    assert model_lines(skill_file(name)) == []


@pytest.mark.parametrize("name", SONNET_SKILLS)
def test_sonnet_skill_pins_sonnet(name: str) -> None:
    assert model_lines(skill_file(name)) == ["model: sonnet"]


def test_the_two_lists_cover_every_skill_directory() -> None:
    on_disk = {path.name for path in SKILLS_DIR.iterdir() if path.is_dir()}

    assert on_disk == set(SESSION_MODEL_SKILLS) | set(SONNET_SKILLS)
    assert not set(SESSION_MODEL_SKILLS) & set(SONNET_SKILLS)


def test_the_final_sweep_inherits_its_model_and_the_other_agents_pin_an_alias() -> None:
    models = {
        agent_file.stem: [line.removeprefix("model:").strip() for line in model_lines(agent_file)]
        for agent_file in AGENTS_DIR.glob("*.md")
    }

    # final-validator carries no model: line, so it runs on the model of the session that dispatches it.
    assert models == {
        "final-validator": [],
        "validator": ["opus"],
        "claim-checker": ["opus"],
        "code-reader": ["opus"],
        "step-executor": ["sonnet"],
        "cheap-research": ["sonnet"],
    }


@pytest.mark.parametrize("name", SESSION_MODEL_SKILLS)
def test_session_model_skill_frontmatter_is_intact(name: str) -> None:
    lines = frontmatter_lines(skill_file(name))

    assert any(line.startswith("name:") for line in lines)
    assert any(line.startswith("description:") for line in lines)


TIERS_PATH = REPO_ROOT / "bpe" / "references" / "model-tiers.md"


def newest_tier_entry() -> list[str]:
    """Return the lines under the newest dated heading of "## Recommended Tier Map"."""
    lines = TIERS_PATH.read_text(encoding="utf-8").splitlines()
    start = lines.index("## Recommended Tier Map")
    dated = [
        (index, line[4:14])
        for index, line in enumerate(lines[start:], start)
        if re.match(r"^### \d{4}-\d{2}-\d{2}\b", line)
    ]
    newest_index, _ = max(dated, key=lambda pair: pair[1])
    end = next(
        (line_index for line_index in range(newest_index + 1, len(lines)) if lines[line_index].startswith("#")),
        len(lines),
    )
    return lines[newest_index + 1 : end]


def test_model_tiers_file_exists() -> None:
    assert TIERS_PATH.is_file()


def test_model_tiers_has_one_tier_map_heading_with_a_dated_entry() -> None:
    lines = TIERS_PATH.read_text(encoding="utf-8").splitlines()

    assert lines.count("## Recommended Tier Map") == 1
    start = lines.index("## Recommended Tier Map")
    assert any(re.match(r"^### \d{4}-\d{2}-\d{2}\b", line) for line in lines[start:])


def test_model_tiers_holds_no_yaml_fence() -> None:
    assert "```yaml" not in TIERS_PATH.read_text(encoding="utf-8")


def test_newest_tier_entry_names_only_shipped_skills_and_agents() -> None:
    shipped = {path.name for path in SKILLS_DIR.iterdir() if path.is_dir()} | {
        path.stem for path in AGENTS_DIR.glob("*.md")
    }
    first_cells = [
        line.split("|")[1] for line in newest_tier_entry() if line.startswith("|") and not line.startswith("|---")
    ][1:]

    names = {name for cell in first_cells for name in re.findall(r"`([^`]+)`", cell)}

    assert names
    assert names <= shipped, f"names that do not ship: {sorted(names - shipped)}"
