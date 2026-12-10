# ABOUTME: Tests that every skill write to spec.md goes through scratch, check, diff, and confirm.
# ABOUTME: Reads the skill and reference Markdown, as tests/test_issue_format.py reads the issue template.
"""Pin the scratch, check, diff, and confirm path for spec.md writes in retrofit, plan, and init."""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RETROFIT = REPO_ROOT / "bpe" / "skills" / "retrofit" / "SKILL.md"
PLAN = REPO_ROOT / "bpe" / "skills" / "plan" / "SKILL.md"
INIT = REPO_ROOT / "bpe" / "skills" / "init" / "SKILL.md"
SESSION_MANAGEMENT = REPO_ROOT / "bpe" / "references" / "session-management.md"

MARKERS = (
    "<scratch-dir>/spec.md",
    "check-artifacts.py <scratch-dir>/spec.md",
    "diff -u spec.md <scratch-dir>/spec.md",
    "only after the user confirms",
)


def slice_from(path: Path, start: str, stop: re.Pattern[str]) -> str:
    """Return the text of a Markdown file from a start line up to the next stop match.

    Args:
        path: The Markdown file.
        start: The text that begins the slice; the first occurrence is used.
        stop: A pattern for the first line that ends the slice, searched after the start.

    Returns:
        The slice, from the start text up to but not including the stop match, or to the end of the file.
    """
    text = path.read_text(encoding="utf-8")
    begin = text.index(start)
    rest = text[begin + len(start) :]
    end = stop.search(rest)
    return text[begin : begin + len(start) + (end.start() if end else len(rest))]


def retrofit_step_5() -> str:
    return slice_from(RETROFIT, "5. **Write spec.md at the repo root.**", re.compile(r"\n6\. |\n## "))


def test_retrofit_replace_shows_a_diff_before_it_overwrites() -> None:
    step = retrofit_step_5()

    assert "--replace" in step
    for marker in MARKERS:
        assert marker in step, marker


def test_retrofit_replace_writes_nothing_else_before_the_confirm() -> None:
    step = retrofit_step_5()

    assert "Vendoring writes" in step
    assert step.index("only after the user confirms the diff") > step.index("Vendoring writes")
    assert "on a no, write none of them" in step
    assert "with `--replace` that happens only after the diff is confirmed" in step


def test_resync_archive_moves_wait_for_the_spec_diff_confirm() -> None:
    migration = slice_from(RETROFIT, "2. Classify what maps nowhere.", re.compile(r"\n3\. "))

    assert "written only after the step 5 diff of the spec is confirmed" in migration


def test_plan_caches_tool_candidates_through_a_scratch_spec() -> None:
    section = slice_from(PLAN, "### Caching results to spec.md", re.compile(r"\n##"))

    for marker in MARKERS:
        assert marker in section, marker


def test_the_section_order_names_external_tool_candidates() -> None:
    section = slice_from(SESSION_MANAGEMENT, "## Spec Section Order (spec.md)", re.compile(r"\n## "))

    assert "## External tool candidates" in section
    assert "optional" in section
    assert "directly after `## Available tooling`" in section


def test_retrofit_step_1_no_longer_says_step_5_overwrites_the_file() -> None:
    assert "step 5 overwrites the file" not in RETROFIT.read_text(encoding="utf-8")


def test_init_records_the_verification_command_through_a_scratch_spec() -> None:
    step = slice_from(INIT, "4. Verification command.", re.compile(r"\n\n"))

    for marker in MARKERS:
        assert marker in step, marker
    assert "On a no, leave spec.md as it is" in step


def test_init_may_run_the_tools_its_spec_write_needs() -> None:
    allowed = next(line for line in INIT.read_text(encoding="utf-8").splitlines() if line.startswith("allowed-tools:"))

    for tool in ("Bash(mktemp:*)", "Bash(diff:*)", "Bash(python3:*)", "Bash(mv:*)", "Bash(cp:*)"):
        assert tool in allowed, tool
