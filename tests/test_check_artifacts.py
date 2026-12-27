# ABOUTME: Tests for bpe/scripts/check-artifacts.py, the deterministic checker for plan.md, todo.md, and spec.md.
# ABOUTME: Loads the script by path because its hyphenated filename cannot be imported by name.
"""Tests for the rules check-artifacts.py applies to plan.md, todo.md, and spec.md."""

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SESSION_MANAGEMENT_PATH = REPO_ROOT / "bpe" / "references" / "session-management.md"
CHECKER_PATH = REPO_ROOT / "bpe" / "scripts" / "check-artifacts.py"
THIS_REPOS_SPEC = REPO_ROOT / "spec.md"

CLEAN_PLAN = """# Plan: Demo

## How This Plan Runs

Not a section, because it has no step headings.

## Section 1: First

**Tools:** none

**Batch:** one

### Step 1: Build the thing

1. Do it.

### Step 2: Document the thing (task)

1. Write it.

## Section 2: Second

**Tools:**
- Skills: python:python

**Batch:** two

### Step 1: Ship the thing
"""

CLEAN_TODO = """# Todo: Demo

Mirrors plan.md.

## Section 1: First

- [x] Step 1: Build the thing
- [ ] Step 2: Document the thing

## Section 2: Second

- [ ] Step 1: Ship the thing
"""


def load_checker() -> ModuleType:
    """Load check-artifacts.py as a module.

    Returns:
        The executed module object.

    Raises:
        ImportError: When the script cannot be located for loading.
    """
    spec = importlib.util.spec_from_file_location("check_artifacts", CHECKER_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {CHECKER_PATH}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so register before executing.
    sys.modules["check_artifacts"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def checker() -> ModuleType:
    """Provide the loaded check-artifacts module.

    Returns:
        The executed module object.
    """
    return load_checker()


def run_checker(
    checker: ModuleType,
    capsys: pytest.CaptureFixture[str],
    paths: list[Path],
) -> tuple[int, list[str]]:
    """Run main() on the given paths and capture its output.

    Args:
        checker: The loaded check-artifacts module.
        capsys: The pytest stdout capture fixture.
        paths: Artifact paths to hand to the checker.

    Returns:
        The exit code and the printed problem lines.
    """
    exit_code = checker.main([str(path) for path in paths])
    printed = capsys.readouterr().out.splitlines()
    return exit_code, printed


def rules_of(lines: list[str]) -> list[str]:
    """Pull the rule name out of each `path:line: rule: message` line.

    Args:
        lines: Printed problem lines.

    Returns:
        The rule names, in print order.
    """
    return [line.split(": ", 2)[1] for line in lines]


@pytest.fixture
def workdir(tmp_path: Path) -> Path:
    """Write a clean plan.md and todo.md pair into a temp directory.

    Args:
        tmp_path: The pytest temp directory.

    Returns:
        The directory holding the pair.
    """
    (tmp_path / "plan.md").write_text(CLEAN_PLAN)
    (tmp_path / "todo.md").write_text(CLEAN_TODO)
    return tmp_path


class TestPlanRules:
    """Rules that apply to plan.md alone."""

    def test_clean_pair_passes(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path) -> None:
        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md", workdir / "todo.md"])

        assert exit_code == 0
        assert printed == []

    @pytest.mark.parametrize(
        "bad_heading",
        ["### Step 2 - Document the thing", "### Step: Document the thing", "### Step 2: ", "### Step X: Title"],
    )
    def test_malformed_step_heading_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path, bad_heading: str
    ) -> None:
        plan = CLEAN_PLAN.replace("### Step 2: Document the thing (task)", bad_heading)
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-step-heading"]

    def test_step_headings_inside_code_fences_are_ignored(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("1. Do it.", "```text\n### Step X: [Title]\n```")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 0
        assert printed == []

    def test_gap_in_step_numbers_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("### Step 2: Document", "### Step 4: Document")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-step-order"]

    def test_numbering_restarts_in_each_section(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 0
        assert printed == []

    def test_continuing_numbers_into_the_next_section_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("### Step 1: Ship the thing", "### Step 3: Ship the thing")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-step-order"]

    def test_missing_tools_line_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("**Tools:** none\n\n", "")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-tools-missing"]

    def test_tools_none_passes(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path) -> None:
        exit_code, _ = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 0

    def test_missing_batch_line_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("**Batch:** one\n\n", "")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-batch-missing"]

    def test_per_step_batch_lines_replace_the_section_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = (
            CLEAN_PLAN.replace("**Batch:** one\n\n", "")
            .replace("### Step 1: Build the thing\n", "### Step 1: Build the thing\n\n**Batch:** one-a\n")
            .replace(
                "### Step 2: Document the thing (task)\n", "### Step 2: Document the thing (task)\n\n**Batch:** one-b\n"
            )
        )
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 0
        assert printed == []

    def test_batch_line_on_only_some_steps_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("**Batch:** one\n\n", "").replace(
            "### Step 1: Build the thing\n", "### Step 1: Build the thing\n\n**Batch:** one-a\n"
        )
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-batch-missing"]

    def test_two_steps_with_the_same_title_in_one_section_fail_naming_both(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        # The task marker is not part of the title, so "Build the thing (task)" repeats Step 1.
        plan = CLEAN_PLAN.replace("### Step 2: Document the thing (task)", "### Step 2: Build the thing (task)")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["plan-step-duplicate-title"]
        assert "Step 1" in printed[0]
        assert "Step 2" in printed[0]

    def test_the_same_title_in_two_sections_passes(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        plan = CLEAN_PLAN.replace("### Step 1: Ship the thing", "### Step 1: Build the thing")
        (workdir / "plan.md").write_text(plan)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md"])

        assert exit_code == 0
        assert printed == []


class TestTodoRules:
    """Rules that apply to todo.md, alone or against plan.md."""

    def test_bad_checkbox_fails(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path) -> None:
        todo = CLEAN_TODO.replace("- [ ] Step 2: Document the thing", "- Step 2: Document the thing")
        (workdir / "todo.md").write_text(todo)

        exit_code, printed = run_checker(checker, capsys, [workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-checkbox"]

    def test_uppercase_x_checkbox_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        todo = CLEAN_TODO.replace("- [x] Step 1", "- [X] Step 1")
        (workdir / "todo.md").write_text(todo)

        exit_code, printed = run_checker(checker, capsys, [workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-checkbox"]

    def test_todo_beside_a_plan_is_compared_without_naming_the_plan(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        todo = CLEAN_TODO.replace("- [ ] Step 1: Ship the thing\n", "")
        (workdir / "todo.md").write_text(todo)

        exit_code, printed = run_checker(checker, capsys, [workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-plan-mismatch"]

    @pytest.mark.parametrize(
        ("old", "new", "expected_text"),
        [
            ("- [ ] Step 1: Ship the thing\n", "", "Step 1: Ship the thing"),
            ("- [ ] Step 1: Ship the thing\n", "- [ ] Step 1: Ship the thing\n- [ ] Step 2: Extra\n", "Step 2: Extra"),
            ("Step 2: Document the thing", "Step 2: Document the other thing", "Step 2: Document the other thing"),
        ],
        ids=["missing", "extra", "retitled"],
    )
    def test_drift_from_the_plan_fails_and_names_the_first_difference(
        self,
        checker: ModuleType,
        capsys: pytest.CaptureFixture[str],
        workdir: Path,
        old: str,
        new: str,
        expected_text: str,
    ) -> None:
        (workdir / "todo.md").write_text(CLEAN_TODO.replace(old, new))

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md", workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-plan-mismatch"]
        assert expected_text in printed[0]

    def test_renamed_section_heading_is_named_in_the_message(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        (workdir / "todo.md").write_text(CLEAN_TODO.replace("## Section 2: Second", "## Section 2: Renamed"))

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md", workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-plan-mismatch"]
        assert "## Section 2: Second" in printed[0]
        assert "## Section 2: Renamed" in printed[0]

    def test_reordered_items_fail(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path) -> None:
        todo = CLEAN_TODO.replace(
            "- [x] Step 1: Build the thing\n- [ ] Step 2: Document the thing\n",
            "- [ ] Step 2: Document the thing\n- [x] Step 1: Build the thing\n",
        )
        (workdir / "todo.md").write_text(todo)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md", workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-plan-mismatch"]
        assert "Step 1: Build the thing" in printed[0]

    def test_task_suffix_is_dropped_from_the_expected_title(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        todo = CLEAN_TODO.replace("Step 2: Document the thing", "Step 2: Document the thing (task)")
        (workdir / "todo.md").write_text(todo)

        exit_code, printed = run_checker(checker, capsys, [workdir / "plan.md", workdir / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["todo-plan-mismatch"]


class TestOutputAndExit:
    """The output line format, exit codes, and artifact detection."""

    def test_output_line_format(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path) -> None:
        plan = CLEAN_PLAN.replace("**Tools:** none\n\n", "")
        (workdir / "plan.md").write_text(plan)
        plan_path = workdir / "plan.md"

        _, printed = run_checker(checker, capsys, [plan_path])

        heading_line = plan.splitlines().index("## Section 1: First") + 1
        assert printed == [f"{plan_path}:{heading_line}: plan-tools-missing: {printed[0].split(': ', 2)[2]}"]
        assert printed[0].split(": ", 2)[2] != ""

    def test_exit_one_on_hard_failure_and_zero_on_nothing(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], workdir: Path
    ) -> None:
        clean_code, _ = run_checker(checker, capsys, [workdir / "plan.md"])
        (workdir / "plan.md").write_text(CLEAN_PLAN.replace("**Batch:** two\n\n", ""))
        broken_code, _ = run_checker(checker, capsys, [workdir / "plan.md"])

        assert clean_code == 0
        assert broken_code == 1

    def test_unrecognized_filename_is_an_error(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        stray = tmp_path / "notes.md"
        stray.write_text("# Notes\n")

        exit_code, printed = run_checker(checker, capsys, [stray])

        assert exit_code == 1
        assert rules_of(printed) == ["artifact-type"]

    def test_missing_file_is_an_error(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [tmp_path / "plan.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["artifact-missing"]

    @pytest.mark.parametrize("name", ["plan.md", "todo.md", "spec.md"])
    def test_a_file_that_is_not_utf8_is_one_problem_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, name: str
    ) -> None:
        (tmp_path / name).write_bytes(b"# Title\n\xff\n")

        exit_code, printed = run_checker(checker, capsys, [tmp_path / name])

        assert exit_code == 1
        assert rules_of(printed) == ["artifact-unreadable"]

    def test_a_sibling_plan_that_is_not_utf8_is_reported_once(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        (tmp_path / "plan.md").write_bytes(b"\xff\n")
        (tmp_path / "todo.md").write_text("# Todo\n")

        exit_code, printed = run_checker(checker, capsys, [tmp_path / "plan.md", tmp_path / "todo.md"])

        assert exit_code == 1
        assert rules_of(printed).count("artifact-unreadable") == 1

    def test_a_sibling_plan_that_was_not_given_and_is_not_utf8_is_reported(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        (tmp_path / "plan.md").write_bytes(b"\xff\n")
        (tmp_path / "todo.md").write_text("# Todo\n")

        exit_code, printed = run_checker(checker, capsys, [tmp_path / "todo.md"])

        assert exit_code == 1
        assert "artifact-unreadable" in rules_of(printed)
        assert any("plan.md" in line for line in printed)


def repo_plan_dirs() -> list[Path]:
    """Directories holding a real plan.md and todo.md pair written for this repo.

    The 0.7.4 pair is kept as a fixture under tests/fixtures/plans/ and is always present; the root pair
    exists only while a plan is in flight.
    """
    dirs = [REPO_ROOT / "tests" / "fixtures" / "plans" / "setup-0.7.4"]
    if (REPO_ROOT / "plan.md").is_file():
        dirs.append(REPO_ROOT)
    return dirs


class TestThisRepo:
    """The checker accepts the plan and todo this repo is developed with."""

    @pytest.mark.parametrize("plan_dir", repo_plan_dirs(), ids=lambda path: path.name)
    def test_own_plan_and_todo_pass(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], plan_dir: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [plan_dir / "plan.md", plan_dir / "todo.md"])

        assert printed == []
        assert exit_code == 0

    def test_slice_of_this_repos_spec_is_under_half_its_size(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str]
    ) -> None:
        spec = REPO_ROOT / "spec.md"
        item = "0.7.16 grounded plans"
        if f"- {item}" not in spec.read_text(encoding="utf-8"):
            pytest.skip("the item is no longer under **Upcoming:**")

        exit_code = checker.main(["--slice", item, str(spec)])

        out = capsys.readouterr().out
        assert exit_code == 0
        assert len(out) < spec.stat().st_size / 2


CLEAN_SPEC = """# Demo

## Starting context

Familiar with the stack.

## Project overview

A demo.

## Invariants

- deps: frozen

## Available tooling

**MCPs:** none

## Roadmap / phase log

**Upcoming:** none

## Goals

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---|---|---|---|---|
| Login | shipped | none | yes | yes |

### Login

Users sign in with a password.

## Non-goals

- Never SSO.

## Component boundaries

Auth is one module.

## Success criteria

Tests pass.
"""


def write_spec(directory: Path, text: str) -> Path:
    """Write text as spec.md in a directory.

    Args:
        directory: Where to write the file.
        text: The spec contents.

    Returns:
        The path of the written file.
    """
    spec_path = directory / "spec.md"
    spec_path.write_text(text)
    return spec_path


LEGACY_LINE = "<!-- bpe-spec: legacy -->"
NO_TABLE_SPEC = CLEAN_SPEC[: CLEAN_SPEC.index("### Feature Status")] + CLEAN_SPEC[CLEAN_SPEC.index("### Login") :]
BAD_COLUMNS_SPEC = CLEAN_SPEC.replace(
    "| Feature | State | Open Work | Docs | Code |", "| Feature | State | Docs | Code |"
)
BAD_MARKER_SPEC = CLEAN_SPEC.replace("Users sign in with a password.", "Planned(x): a thing.")
FAILING_SHAPE_SPECS = {
    "goals-status-table": NO_TABLE_SPEC,
    "goals-status-columns": BAD_COLUMNS_SPEC,
    "goals-marker": BAD_MARKER_SPEC,
}


def with_legacy_line(spec: str) -> str:
    """Put the legacy line directly under the spec's title.

    Args:
        spec: A spec whose first line is its title.

    Returns:
        The spec with the legacy line on its second line.
    """
    title, rest = spec.split("\n", 1)
    return f"{title}\n{LEGACY_LINE}\n{rest}"


def spec_with_upcoming(items: list[str], login_text: str, open_work: str = "none") -> str:
    """Build a clean spec whose Upcoming list and Login entry are replaced.

    Args:
        items: The bullet texts for the `**Upcoming:**` list; an empty list leaves `**Upcoming:** none`.
        login_text: The body text of the Login entry.
        open_work: The Open Work cell of the Login row.

    Returns:
        The spec text.
    """
    spec = CLEAN_SPEC.replace("Users sign in with a password.", login_text)
    spec = spec.replace("| Login | shipped | none |", f"| Login | shipped | {open_work} |")
    if items:
        bullets = "\n".join(f"- {item}" for item in items)
        spec = spec.replace("**Upcoming:** none", f"**Upcoming:**\n{bullets}\n\n**Deferred:**\n- Later.")
    return spec


class TestSpecRules:
    """Rules that apply to spec.md."""

    def test_clean_spec_passes(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, CLEAN_SPEC)])

        assert exit_code == 0
        assert printed == []

    def test_pre_07_layout_warns_once_and_skips_every_section_check(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        old_spec = "# Old\n\n## Goals\n\n### 0.4.0 Material parity\n\n## Starting context\n\nPlanned(x): oops\n"

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, old_spec)])

        assert exit_code == 0
        assert rules_of(printed) == ["spec-pre-0.7"]

    def test_this_repos_spec_passes_with_no_warnings(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # The repo's own spec is in the canonical layout, so it is held to every spec rule, Goals shape included.
        exit_code, printed = run_checker(checker, capsys, [THIS_REPOS_SPEC])

        assert exit_code == 0
        assert rules_of(printed) == []

    def test_sections_out_of_order_fail(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        swapped = (
            CLEAN_SPEC.replace("## Non-goals", "## TMP")
            .replace("## Goals", "## Non-goals")
            .replace("## TMP", "## Goals")
        )

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, swapped)])

        assert exit_code == 1
        assert "spec-section-order" in rules_of(printed)

    def test_external_tool_candidates_after_available_tooling_is_allowed(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace(
            "## Roadmap / phase log", "## External tool candidates\n\nNone.\n\n## Roadmap / phase log"
        )

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert printed == []

    def test_missing_status_table_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, NO_TABLE_SPEC)])

        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-table"]

    def test_wrong_status_columns_fail(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, BAD_COLUMNS_SPEC)])

        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-columns"]

    @pytest.mark.parametrize(
        "heading",
        ["### 0.4.0 Material parity", "### Login (Issue #30)", "### Phase 2 work", "### OAuth 2.0 Login"],
    )
    def test_phase_named_goals_heading_warns(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, heading: str
    ) -> None:
        spec = CLEAN_SPEC.replace("### Login", heading).replace("| Login |", f"| {heading.removeprefix('### ')} |")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert rules_of(printed) == ["goals-phase-heading"]

    @pytest.mark.parametrize(
        "marker",
        ["Planned(x): a thing.", "Planned (): a thing.", "Planned (a (b)): a thing.", "Known gap with no colon."],
    )
    def test_malformed_marker_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, marker: str
    ) -> None:
        spec = CLEAN_SPEC.replace("Users sign in with a password.", marker)

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["goals-marker"]

    @pytest.mark.parametrize(
        ("marker", "items", "open_work"),
        [
            ("Planned (containers fixes): a thing.", ["containers fixes: tidy up"], "containers fixes"),
            ("Known gap: docs lag, see #12.", [], "none"),
        ],
    )
    def test_well_formed_marker_passes(
        self,
        checker: ModuleType,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
        marker: str,
        items: list[str],
        open_work: str,
    ) -> None:
        spec = spec_with_upcoming(items, marker, open_work=open_work)

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert printed == []


class TestLegacyLine:
    """The legacy line turns the Goals shape rules into warnings."""

    @pytest.mark.parametrize("rule", sorted(FAILING_SHAPE_SPECS))
    def test_legacy_line_demotes_shape_rule(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, rule: str
    ) -> None:
        spec = with_legacy_line(FAILING_SHAPE_SPECS[rule])

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert rules_of(printed) == [rule, "spec-legacy"]
        assert printed[-1].split(": ")[0].endswith(":2")

    @pytest.mark.parametrize("rule", sorted(FAILING_SHAPE_SPECS))
    def test_strict_spec_fails_without_legacy_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, rule: str
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, FAILING_SHAPE_SPECS[rule])])

        assert exit_code == 1
        assert rules_of(printed) == [rule]

    def test_phase_heading_stays_a_warning_and_needs_no_legacy_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("### Login", "### 0.4.0 Parity").replace("| Login |", "| 0.4.0 Parity |")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert rules_of(printed) == ["goals-phase-heading"]

    def test_clean_spec_with_legacy_line_prints_one_legacy_warning(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, with_legacy_line(CLEAN_SPEC))])

        assert exit_code == 0
        assert rules_of(printed) == ["spec-legacy"]
        assert ":2: " in printed[0]

    def test_legacy_spec_with_sections_out_of_order_still_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        swapped = (
            CLEAN_SPEC.replace("## Non-goals", "## TMP")
            .replace("## Goals", "## Non-goals")
            .replace("## TMP", "## Goals")
        )

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, with_legacy_line(swapped))])

        assert exit_code == 1
        assert "spec-section-order" in rules_of(printed)

    @pytest.mark.parametrize(
        "placement",
        ["fenced", "after_h2", "extra_text"],
    )
    def test_legacy_line_is_not_honored_out_of_place(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, placement: str
    ) -> None:
        title, rest = NO_TABLE_SPEC.split("\n", 1)
        if placement == "fenced":
            spec = f"{title}\n```\n{LEGACY_LINE}\n```\n{rest}"
        elif placement == "after_h2":
            spec = f"{title}\n{rest}\n{LEGACY_LINE}\n"
        else:
            spec = f"{title}\n{LEGACY_LINE} please\n{rest}"

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-table"]

    def test_pre_07_spec_with_legacy_line_prints_only_pre_07(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        old_spec = f"# Old\n{LEGACY_LINE}\n\n## Goals\n\n### 0.4.0 Material parity\n"

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, old_spec)])

        assert exit_code == 0
        assert rules_of(printed) == ["spec-pre-0.7"]

    def test_strict_and_legacy_specs_both_report_through_main(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        strict_dir = tmp_path / "strict"
        legacy_dir = tmp_path / "legacy"
        strict_dir.mkdir()
        legacy_dir.mkdir()
        strict = write_spec(strict_dir, NO_TABLE_SPEC)
        legacy = write_spec(legacy_dir, with_legacy_line(NO_TABLE_SPEC))

        exit_code, printed = run_checker(checker, capsys, [strict, legacy])

        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-table", "goals-status-table", "spec-legacy"]
        assert printed[0].startswith(str(strict))
        assert printed[1].startswith(str(legacy))


class TestSectionsRequired:
    """Each of the nine canonical sections must be present."""

    def test_two_missing_sections_print_two_lines_in_canonical_order(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("## Non-goals\n\n- Never SSO.\n\n", "").replace(
            "## Success criteria\n\nTests pass.\n", ""
        )

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["spec-section-missing", "spec-section-missing"]
        assert all(":1: " in line for line in printed)
        assert "'## Non-goals'" in printed[0]
        assert "'## Success criteria'" in printed[1]

    @pytest.mark.parametrize("heading", load_checker().SPEC_SECTION_ORDER)
    def test_each_section_removed_alone_is_reported(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, heading: str
    ) -> None:
        # The heading is renamed to a non-canonical one, so the spec keeps its body text and stays 0.7-layout
        # while exactly one canonical section is missing.
        renamed = CLEAN_SPEC.replace(heading, heading.replace("## ", "## X "))

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, renamed)])

        assert exit_code == 1
        assert rules_of(printed) == ["spec-section-missing"]
        assert f"'{heading}'" in printed[0]

    def test_heading_only_inside_a_code_fence_counts_as_missing(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("## Success criteria\n\nTests pass.\n", "```\n## Success criteria\n```\n")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["spec-section-missing"]

    def test_spec_with_no_goals_reports_the_section_and_no_goals_rule(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        start = CLEAN_SPEC.index("## Goals")
        end = CLEAN_SPEC.index("## Non-goals")
        spec = CLEAN_SPEC[:start] + CLEAN_SPEC[end:]

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["spec-section-missing"]
        assert "'## Goals'" in printed[0]

    def test_legacy_line_turns_missing_sections_into_warnings(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = with_legacy_line(CLEAN_SPEC.replace("## Success criteria\n\nTests pass.\n", ""))

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert rules_of(printed) == ["spec-section-missing", "spec-legacy"]


class TestCanonicalOrderDrift:
    """The checker's section order cannot drift from the reference that defines it."""

    def test_constant_matches_session_management_list(self, checker: ModuleType) -> None:
        reference = SESSION_MANAGEMENT_PATH.read_text()
        section = reference.split("## Spec Section Order (spec.md)", 1)[1].split("\n## ", 1)[0]

        documented = re.findall(r"^\d+\. `(## [^`]+)`$", section, flags=re.MULTILINE)

        assert documented
        assert list(checker.SPEC_SECTION_ORDER) == documented


class TestSpecCrossReferences:
    """Planned markers and Upcoming items must name each other."""

    def check(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, spec: str
    ) -> tuple[int, list[str]]:
        return run_checker(checker, capsys, [write_spec(tmp_path, spec)])

    def test_marker_and_matching_upcoming_item_pass(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["alpha: text"], "Planned (alpha): a thing.", open_work="alpha")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_marker_inside_a_double_backtick_span_is_text(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming([], "The marker ``Planned (ITEM):`` is text.")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_a_longer_backtick_run_closes_only_on_an_equal_run(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming([], "The marker ``a ` Planned (ITEM): b`` is text.")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_marker_naming_no_upcoming_item_fails_at_the_marker(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming([], "Planned (beta): a thing.", open_work="beta")
        marker_line = spec.splitlines().index("Planned (beta): a thing.") + 1

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert "planned-unknown-item" in rules_of(printed)
        unknown = next(line for line in printed if "planned-unknown-item" in line)
        assert f":{marker_line}: " in unknown
        assert "beta" in unknown

    def test_upcoming_item_with_no_marker_fails_at_the_item(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["gamma: text"], "Users sign in.", open_work="gamma")
        item_line = spec.splitlines().index("- gamma: text") + 1

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert "upcoming-unplanned" in rules_of(printed)
        unplanned = next(line for line in printed if "upcoming-unplanned" in line)
        assert f":{item_line}: " in unplanned
        assert "gamma" in unplanned
        assert "Deferred" in unplanned

    def test_item_name_is_the_text_before_the_first_colon_or_the_whole_bullet(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(
            ["  alpha one : text: more", "bare name"],
            "Planned (alpha one): a thing.\n\nPlanned (bare name): another.",
            open_work="alpha one, bare name",
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    @pytest.mark.parametrize("upcoming_line", ["**Upcoming:** none", "**Upcoming:**\n- none\n"])
    def test_empty_upcoming_lists_have_no_items(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, upcoming_line: str
    ) -> None:
        spec = CLEAN_SPEC.replace("**Upcoming:** none", upcoming_line)

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_label_with_no_bullets_before_the_next_label_is_empty(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("**Upcoming:** none", "**Upcoming:**\n\n**Deferred:**\n- Later thing.")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_only_top_level_bullets_under_upcoming_are_items(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        upcoming = (
            "**Shipped:**\n- old: done\n\n**Upcoming:**\n- alpha: text\n  - nested: detail\n\n"
            "A paragraph after the list.\n\n**Deferred:**\n- later: someday"
        )
        spec = CLEAN_SPEC.replace("**Upcoming:** none", upcoming)
        spec = spec.replace("Users sign in with a password.", "Planned (alpha): a thing.")
        spec = spec.replace("| Login | shipped | none |", "| Login | shipped | alpha |")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    @pytest.mark.parametrize(
        "text",
        [
            "Talk about `Planned (ITEM):` markers.",
            "```\nPlanned (ITEM):\n```",
        ],
    )
    def test_marker_in_code_span_or_fence_is_not_a_marker(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, text: str
    ) -> None:
        exit_code, printed = self.check(checker, capsys, tmp_path, spec_with_upcoming([], text))

        assert exit_code == 0
        assert printed == []

    def test_code_span_marker_does_not_satisfy_an_upcoming_item(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["alpha: text"], "Write `Planned (alpha):` here.", open_work="alpha")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["upcoming-unplanned"]

    def test_marker_outside_goals_is_not_a_marker(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("Auth is one module.", "Planned (beta): a thing.")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_malformed_marker_in_a_code_span_raises_nothing(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = self.check(
            checker, capsys, tmp_path, spec_with_upcoming([], "The form `Planned(x):` is wrong, and `Known gap` too.")
        )

        assert exit_code == 0
        assert printed == []

    def test_two_markers_on_a_line_count_once_when_one_is_in_backticks(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["alpha: text"], "Planned (alpha): see `Planned (zeta):`.", open_work="alpha")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_text_after_an_unpaired_backtick_is_outside_a_span(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming([], "One `span` and a lone ` then Planned (zeta): a thing.", open_work="zeta")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert "planned-unknown-item" in rules_of(printed)

    def test_names_compare_exactly(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["spec gates: text"], "Planned (Spec Gates): a thing.", open_work="spec gates")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert {"planned-unknown-item", "upcoming-unplanned"} <= set(rules_of(printed))

    def test_legacy_line_turns_both_rules_into_warnings(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["gamma: text"], "Planned (beta): a thing.", open_work="gamma, beta")

        exit_code, printed = self.check(checker, capsys, tmp_path, with_legacy_line(spec))

        assert exit_code == 0
        assert {"planned-unknown-item", "upcoming-unplanned", "spec-legacy"} <= set(rules_of(printed))


def spec_with_rows(rows: list[str], entries: list[str] | None = None, upcoming: list[str] | None = None) -> str:
    """Build a clean spec with its status rows, entries, and Upcoming items replaced.

    Args:
        rows: The full table rows, one string per row.
        entries: The text of each entry after the table, headings included; None keeps the Login entry.
        upcoming: Bullet texts for the Upcoming list; None keeps `**Upcoming:** none`.

    Returns:
        The spec text.
    """
    spec = CLEAN_SPEC.replace("| Login | shipped | none | yes | yes |", "\n".join(rows))
    if entries is not None:
        start = spec.index("### Login")
        end = spec.index("## Non-goals")
        spec = spec[:start] + "\n\n".join(entries) + "\n\n" + spec[end:]
    if upcoming is not None:
        bullets = "\n".join(f"- {item}" for item in upcoming)
        spec = spec.replace("**Upcoming:** none", f"**Upcoming:**\n{bullets}")
    return spec


class TestStatusTableAgainstEntries:
    """Each status row and each entry must have its pair, and Open Work must be honest."""

    def check(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, spec: str
    ) -> tuple[int, list[str]]:
        return run_checker(checker, capsys, [write_spec(tmp_path, spec)])

    def test_row_with_no_entry_fails_at_the_row(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(["| Login | shipped | none | yes | yes |", "| Ghost | shipped | none | yes | yes |"])
        row_line = spec.splitlines().index("| Ghost | shipped | none | yes | yes |") + 1

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["status-row-no-entry"]
        assert f":{row_line}: " in printed[0]

    def test_entry_with_no_row_fails_at_the_heading(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | none | yes | yes |"], entries=["### Login\n\nSign in.", "### Orphan\n\nNo row."]
        )
        heading_line = spec.splitlines().index("### Orphan") + 1

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["entry-no-status-row"]
        assert f":{heading_line}: " in printed[0]

    def test_status_and_rules_headings_need_no_row(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("### Login", "### Rules Every Feature Follows\n\nBe nice.\n\n### Login")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    @pytest.mark.parametrize("open_work", ["none", "alpha", "#65", "alpha, #65"])
    def test_valid_open_work_cells_pass(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, open_work: str
    ) -> None:
        spec = spec_with_rows(
            [f"| Login | shipped | {open_work} | yes | yes |"],
            entries=["### Login\n\nPlanned (alpha): a thing."] if "alpha" in open_work else None,
            upcoming=["alpha: text"] if "alpha" in open_work or open_work == "none" else None,
        )
        if open_work == "none":
            spec = spec.replace("- alpha: text", "- none")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    @pytest.mark.parametrize("open_work", ["none, alpha", "alpha, none", "none, none"])
    def test_none_inside_a_list_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, open_work: str
    ) -> None:
        row = f"| Login | shipped | {open_work} | yes | yes |"
        if "alpha" in open_work:
            spec = spec_with_rows([row], entries=["### Login\n\nPlanned (alpha): a thing."], upcoming=["alpha: text"])
        else:
            spec = spec_with_rows([row])

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert "status-open-work" in rules_of(printed)

    def test_cell_naming_something_unknown_fails_at_the_row(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(["| Login | shipped | whatever | yes | yes |"])
        row_line = spec.splitlines().index("| Login | shipped | whatever | yes | yes |") + 1

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["status-open-work"]
        assert f":{row_line}: " in printed[0]
        assert "whatever" in printed[0]

    def test_entry_with_a_marker_and_a_none_cell_fails_naming_the_item(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | none | yes | yes |"],
            entries=["### Login\n\nPlanned (alpha): a thing."],
            upcoming=["alpha: text"],
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["status-open-work"]
        assert "alpha" in printed[0]

    def test_empty_open_work_cell_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = self.check(
            checker, capsys, tmp_path, spec_with_rows(["| Login | shipped |  | yes | yes |"])
        )

        assert exit_code == 1
        assert rules_of(printed) == ["status-open-work"]

    def test_wrong_columns_print_only_the_columns_rule(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = BAD_COLUMNS_SPEC.replace("| Login | shipped | none | yes | yes |", "| Ghost | shipped | nothing | yes |")

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-columns"]

    def test_short_row_fails_without_raising(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = self.check(checker, capsys, tmp_path, spec_with_rows(["| Login | shipped |"]))

        assert exit_code == 1
        assert rules_of(printed) == ["status-open-work"]

    @pytest.mark.parametrize("name", ["Feature Status Page", "Rules Every Feature Follows Extra"])
    def test_entry_named_with_a_reserved_heading_as_prefix_is_an_entry(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, name: str
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | none | yes | yes |", f"| {name} | shipped | none | yes | yes |"],
            entries=["### Login\n\nSign in.", f"### {name}\n\nA page."],
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 0
        assert printed == []

    def test_entry_named_with_a_reserved_heading_as_prefix_needs_a_row(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | none | yes | yes |"],
            entries=["### Login\n\nSign in.", "### Feature Status Page\n\nPlanned (alpha): a thing."],
            upcoming=["alpha: text"],
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert "entry-no-status-row" in rules_of(printed)

    def test_marker_in_the_first_of_two_same_titled_entries_must_be_listed(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | none | yes | yes |"],
            entries=["### Login\n\nPlanned (alpha): a thing.", "### Login\n\nSign in."],
            upcoming=["alpha: text"],
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert rules_of(printed) == ["status-open-work"]
        assert "alpha" in printed[0]

    def test_none_inside_a_list_failure_line_reads_without_contradiction(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | none, alpha | yes | yes |"],
            entries=["### Login\n\nPlanned (alpha): a thing."],
            upcoming=["alpha: text"],
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, spec)

        assert exit_code == 1
        assert "which is not `none` alone, an Upcoming item, or an issue number" in printed[0]

    def test_legacy_line_turns_the_three_rules_into_warnings(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_rows(
            ["| Login | shipped | whatever | yes | yes |", "| Ghost | shipped | none | yes | yes |"],
            entries=["### Login\n\nSign in.", "### Orphan\n\nNo row."],
        )

        exit_code, printed = self.check(checker, capsys, tmp_path, with_legacy_line(spec))

        assert exit_code == 0
        assert set(rules_of(printed)) == {
            "status-row-no-entry",
            "entry-no-status-row",
            "status-open-work",
            "spec-legacy",
        }


PHASE_SCOPED_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "specs" / "phase-scoped" / "spec.md"


class TestPhaseScopedSpecFixture:
    """The spec shape that once passed the checker now fails, and the legacy line lets it through."""

    def test_fixture_fails_on_the_goals_shape(self, checker: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
        exit_code, printed = run_checker(checker, capsys, [PHASE_SCOPED_FIXTURE])

        assert exit_code == 1
        rules = rules_of(printed)
        assert rules.count("goals-status-table") == 1
        assert rules.count("upcoming-unplanned") == 6
        assert set(rules) == {"goals-status-table", "upcoming-unplanned"}

    def test_fixture_with_the_legacy_line_exits_zero_with_warnings(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = with_legacy_line(PHASE_SCOPED_FIXTURE.read_text())

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert rules_of(printed).count("spec-legacy") == 1

    def test_fixture_has_all_nine_canonical_sections(self, checker: ModuleType) -> None:
        headings = {line for line in PHASE_SCOPED_FIXTURE.read_text().splitlines() if line.startswith("## ")}

        assert set(checker.SPEC_SECTION_ORDER) <= headings


QUICK_LINE = "**Quick command:** uv run pytest"
PATHS_LINE = "**Full command paths:** src/**, tests/**"


def spec_with_tooling(*tooling_lines: str, section: str = "## Available tooling") -> str:
    """Build a clean spec whose tooling section holds the given lines.

    Args:
        *tooling_lines: Lines to put under the heading, after the MCPs line.
        section: The heading to put the lines under.

    Returns:
        The spec text.
    """
    body = "\n\n".join(["**MCPs:** none", *tooling_lines])
    return CLEAN_SPEC.replace("## Available tooling\n\n**MCPs:** none", f"{section}\n\n{body}")


class TestToolingQuickPair:
    def test_both_lines_pass(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
        spec = write_spec(tmp_path, spec_with_tooling(QUICK_LINE, PATHS_LINE))

        assert run_checker(checker, capsys, [spec]) == (0, [])

    def test_neither_line_passes(self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
        spec = write_spec(tmp_path, spec_with_tooling())

        assert run_checker(checker, capsys, [spec]) == (0, [])

    def test_a_lone_quick_line_names_the_missing_paths_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        text = spec_with_tooling(QUICK_LINE)
        quick_line_number = text.splitlines().index(QUICK_LINE) + 1
        spec = write_spec(tmp_path, text)

        exit_code, printed = run_checker(checker, capsys, [spec])

        assert exit_code == 1
        assert rules_of(printed) == ["tooling-quick-pair"]
        assert f"spec.md:{quick_line_number}:" in printed[0]
        assert "**Full command paths:**" in printed[0]

    def test_a_lone_paths_line_names_the_missing_quick_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, spec_with_tooling(PATHS_LINE))

        exit_code, printed = run_checker(checker, capsys, [spec])

        assert exit_code == 1
        assert rules_of(printed) == ["tooling-quick-pair"]
        assert "**Quick command:**" in printed[0]

    @pytest.mark.parametrize(
        ("quick", "paths"),
        [
            ("**Quick command:**", PATHS_LINE),
            (QUICK_LINE, "**Full command paths:**"),
            (QUICK_LINE, "**Full command paths:** , ,"),
        ],
    )
    def test_an_empty_value_fires(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, quick: str, paths: str
    ) -> None:
        spec = write_spec(tmp_path, spec_with_tooling(quick, paths))

        exit_code, printed = run_checker(checker, capsys, [spec])

        assert exit_code == 1
        assert rules_of(printed) == ["tooling-quick-pair"]

    def test_fenced_lines_are_not_read(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, spec_with_tooling(f"```\n{QUICK_LINE}\n```"))

        assert run_checker(checker, capsys, [spec]) == (0, [])

    def test_lines_under_another_section_are_not_read(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, CLEAN_SPEC.replace("Auth is one module.", f"Auth is one module.\n\n{QUICK_LINE}"))

        assert run_checker(checker, capsys, [spec]) == (0, [])

    def test_a_legacy_spec_prints_a_warning_and_exits_zero(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, with_legacy_line(spec_with_tooling(QUICK_LINE)))

        exit_code, printed = run_checker(checker, capsys, [spec])

        assert exit_code == 0
        assert rules_of(printed) == ["tooling-quick-pair", "spec-legacy"]

    def test_hard_only_prints_the_rule_on_a_strict_spec_and_not_on_a_legacy_one(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        strict = write_spec(tmp_path, spec_with_tooling(QUICK_LINE))
        assert checker.main(["--hard-only", str(strict)]) == 1
        assert rules_of(capsys.readouterr().out.splitlines()) == ["tooling-quick-pair"]

        legacy = write_spec(tmp_path, with_legacy_line(spec_with_tooling(QUICK_LINE)))
        assert checker.main(["--hard-only", str(legacy)]) == 0
        assert capsys.readouterr().out == ""


class TestHardOnlyFlag:
    """--hard-only prints the hard lines and leaves the exit code alone."""

    def test_legacy_spec_prints_nothing_and_exits_zero(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, with_legacy_line(NO_TABLE_SPEC))

        exit_code = checker.main(["--hard-only", str(spec)])

        assert exit_code == 0
        assert capsys.readouterr().out == ""
        assert checker.main([str(spec)]) == 0
        assert "spec-legacy" in capsys.readouterr().out

    def test_strict_failing_spec_prints_only_hard_lines_and_exits_one(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, NO_TABLE_SPEC)

        exit_code = checker.main(["--hard-only", str(spec)])

        printed = capsys.readouterr().out.splitlines()
        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-table"]


def slice_spec() -> str:
    """Build a spec with an Upcoming item, a rules heading, and one entry that carries the item.

    Returns:
        The spec text.
    """
    spec = spec_with_upcoming(["billing"], "Planned (billing): users pay by card.", open_work="billing")
    return spec.replace("### Login", "### Rules Every Feature Follows\n\n- Scripts print to stdout.\n\n### Login")


class TestSlice:
    """--slice prints the parts of spec.md a plan reads and nothing else."""

    def test_prints_the_fences_the_status_table_the_rules_and_the_entry(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, slice_spec())

        exit_code = checker.main(["--slice", "billing", str(spec)])

        out = capsys.readouterr().out
        assert exit_code == 0
        for expected in (
            "## Invariants",
            "## Available tooling",
            "**Deferred:**",
            "## Non-goals",
            "### Feature Status",
            "### Rules Every Feature Follows",
            "### Login",
            "Planned (billing): users pay by card.",
        ):
            assert expected in out

    def test_leaves_out_the_other_sections(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, slice_spec())

        checker.main(["--slice", "billing", str(spec)])

        out = capsys.readouterr().out
        for left_out in (
            "## Starting context",
            "## Project overview",
            "## Component boundaries",
            "## Success criteria",
            "**Shipped:**",
            "**Upcoming:**",
        ):
            assert left_out not in out

    def test_leaves_out_an_entry_with_no_sentence_for_the_item(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        text = slice_spec().replace(
            "| Login | shipped | billing | yes | yes |",
            "| Login | shipped | billing | yes | yes |\n| Search | shipped | none | yes | yes |",
        )
        text = text.replace("## Non-goals", "### Search\n\nUsers search by name.\n\n## Non-goals")
        spec = write_spec(tmp_path, text)

        exit_code = checker.main(["--slice", "billing", str(spec)])

        out = capsys.readouterr().out
        assert exit_code == 0
        assert "### Login" in out
        assert "### Search" not in out

    def test_keeps_the_order_of_the_spec(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, slice_spec())

        checker.main(["--slice", "billing", str(spec)])

        out = capsys.readouterr().out
        assert out.index("## Invariants") < out.index("### Feature Status") < out.index("## Non-goals")

    def test_an_empty_item_prints_the_fences_and_no_entry(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, slice_spec())

        exit_code = checker.main(["--slice", "", str(spec)])

        out = capsys.readouterr().out
        assert exit_code == 0
        assert "## Invariants" in out
        assert "### Login" not in out

    def test_an_item_no_entry_carries_exits_one_and_names_it(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, CLEAN_SPEC)

        exit_code = checker.main(["--slice", "billing", str(spec)])

        captured = capsys.readouterr()
        assert exit_code == 1
        assert captured.out == ""
        assert "billing" in captured.err

    def test_a_spec_that_fails_a_hard_rule_prints_its_failures_and_no_slice(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = write_spec(tmp_path, NO_TABLE_SPEC)

        exit_code = checker.main(["--slice", "billing", str(spec)])

        printed = capsys.readouterr().out.splitlines()
        assert exit_code == 1
        assert rules_of(printed) == ["goals-status-table"]

    def test_two_paths_or_another_filename_is_a_usage_error(self, checker: ModuleType, tmp_path: Path) -> None:
        spec = write_spec(tmp_path, slice_spec())
        other = tmp_path / "plan.md"
        other.write_text("")

        with pytest.raises(SystemExit) as two_paths:
            checker.main(["--slice", "billing", str(spec), str(spec)])
        with pytest.raises(SystemExit) as wrong_name:
            checker.main(["--slice", "billing", str(other)])

        assert two_paths.value.code == 2
        assert wrong_name.value.code == 2

    def test_a_heading_line_inside_a_code_fence_does_not_end_the_entry(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        fenced = "Planned (billing): users pay by card.\n\n```text\n### Not A Heading\nafter\n```\n\nLast words."
        spec = write_spec(tmp_path, spec_with_upcoming(["billing"], fenced, open_work="billing"))

        exit_code = checker.main(["--slice", "billing", str(spec)])

        out = capsys.readouterr().out
        assert exit_code == 0
        assert "### Not A Heading" in out
        assert "Last words." in out


class TestUpcomingItemName:
    """An Upcoming item name holds no backtick, parenthesis, or comma, because the markers could not name it."""

    @pytest.mark.parametrize("name", ["`foo` x", "alpha (beta)", "alpha, beta"])
    def test_a_name_with_a_reserved_character_fails_at_the_item_alone(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, name: str
    ) -> None:
        spec = spec_with_upcoming([f"{name}: text"], "Users sign in.")
        item_line = spec.splitlines().index(f"- {name}: text") + 1

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["upcoming-item-name"]
        assert f":{item_line}: " in printed[0]
        assert "no backticks, parentheses, or commas" in printed[0]

    def test_a_plain_item_still_passes(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_with_upcoming(["alpha beta: text"], "Planned (alpha beta): a thing.", open_work="alpha beta")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert printed == []

    def test_the_legacy_line_turns_it_into_a_warning(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = with_legacy_line(spec_with_upcoming(["`foo` x: text"], "Users sign in."))

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert rules_of(printed) == ["upcoming-item-name", "spec-legacy"]


def reference_shape_block() -> str:
    """Pull the Goals reference shape out of session-management.md.

    Returns:
        The text of the fenced block under the Reference shape bullet.
    """
    text = SESSION_MANAGEMENT_PATH.read_text(encoding="utf-8")
    after = text[text.index("- **Reference shape**:") :]
    return after.split("```markdown\n", 1)[1].split("\n```", 1)[0]


class TestReferenceShape:
    """The Goals example in the reference passes the checker it describes."""

    def test_the_reference_shape_exits_zero(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        goals = reference_shape_block().replace("### <Feature>", "### tabs")
        head = CLEAN_SPEC[: CLEAN_SPEC.index("## Goals")]
        tail = CLEAN_SPEC[CLEAN_SPEC.index("## Non-goals") :]
        spec = f"{head}{goals}\n\n{tail}"
        spec = spec.replace("**Upcoming:** none", "**Upcoming:**\n- containers fixes: text")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert printed == []
        assert exit_code == 0


class TestFenceReading:
    """A fence closes only on a run of its own character at least as long, and a span is not a fence."""

    def test_a_line_that_starts_with_a_triple_backtick_span_is_not_a_fence(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("Users sign in with a password.", "```Planned (ITEM):``` is text about markers.")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert printed == []

    def test_a_span_line_above_the_layout_headings_does_not_hide_them(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace("A demo.", "```code``` opens this paragraph.").replace(
            "### Feature Status", "### Status"
        )

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert "spec-pre-0.7" not in rules_of(printed)
        assert "goals-status-table" in rules_of(printed)

    @pytest.mark.parametrize(
        "block",
        [
            "````\n```\n## Goals\n````",
            "```text\n~~~\n## Goals\n```",
            "~~~\n```\n## Goals\n~~~",
            "```\n## Goals\n``````",
        ],
        ids=["four-holds-three", "tilde-inside-backtick", "backtick-inside-tilde", "longer-run-closes"],
    )
    def test_a_fence_closes_only_on_its_own_character_and_length(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, block: str
    ) -> None:
        spec = CLEAN_SPEC.replace("A demo.", f"A demo.\n\n{block}")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert printed == []

    def test_a_closing_run_with_text_after_it_does_not_close(self, checker: ModuleType) -> None:
        text = "a\n```\nb\n``` not a close\nc\n```\nd\n"

        assert [line for _, line in checker.outside_fences(text)] == ["a", "d"]

    def test_an_ordinary_fence_with_an_info_string_still_hides_its_body(self, checker: ModuleType) -> None:
        text = "a\n```python\n## Goals\n```\nb\n"

        assert [line for _, line in checker.outside_fences(text)] == ["a", "b"]


class TestUpcomingLabelAndBullets:
    """A strict spec's Roadmap names its Upcoming list exactly, and every bullet form under it is an item."""

    @pytest.mark.parametrize("label", ["**Upcoming**:", "**upcoming:**", "### Upcoming"])
    def test_a_roadmap_with_no_exact_label_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, label: str
    ) -> None:
        spec = CLEAN_SPEC.replace("**Upcoming:** none", f"{label}\n- beta: a later thing")
        roadmap_line = spec.splitlines().index("## Roadmap / phase log") + 1

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["roadmap-upcoming-missing"]
        assert f":{roadmap_line}: " in printed[0]
        assert "**Upcoming:**" in printed[0]

    def test_the_legacy_line_turns_it_into_a_warning(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = with_legacy_line(CLEAN_SPEC.replace("**Upcoming:** none", "**Upcoming**:\n- beta: a later thing"))

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 0
        assert "roadmap-upcoming-missing" in rules_of(printed)

    @pytest.mark.parametrize("bullet", ["*", "+"])
    def test_a_star_or_plus_bullet_under_the_label_is_an_item(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, bullet: str
    ) -> None:
        spec = CLEAN_SPEC.replace("**Upcoming:** none", f"**Upcoming:**\n{bullet} beta: a later thing")

        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec)])

        assert exit_code == 1
        assert rules_of(printed) == ["upcoming-unplanned"]
        assert "'beta'" in printed[0]

    def test_a_lone_none_bullet_of_any_form_is_an_empty_list(self, checker: ModuleType) -> None:
        lines = list(checker.outside_fences("**Upcoming:**\n* none\n"))

        assert checker.upcoming_items(lines) == []


DECISIONS_HEADER = "# Decisions\n\nAnswers the owner gave.\nProse before the first entry is free text.\n\n"


def decision_entry(number: int, answer: str = "An answer.", extra: str = "") -> str:
    """Build one decisions-file entry.

    Args:
        number: The id's number; the id reads `D-` and four digits.
        answer: The text of the `Answer:` line.
        extra: Further indented lines, each already ending in a newline.

    Returns:
        The entry text, ending in a newline.
    """
    return f"- D-{number:04d} (2026-12-13): Question {number}?\n  Answer: {answer}\n{extra}"


def decisions_file(directory: Path, text: str) -> Path:
    """Write text as .ai-sessions/decisions.md under a directory.

    Args:
        directory: The directory that holds spec.md.
        text: The decisions file contents.

    Returns:
        The path of the written file.
    """
    path = directory / ".ai-sessions" / "decisions.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def spec_citing(*tags: str) -> str:
    """Build a clean spec whose Login entry carries the given tags.

    Args:
        *tags: Ids such as `D-0001`, each written as a square-bracket tag on the Login sentence.

    Returns:
        The spec text.
    """
    suffix = "".join(f" [{tag}]" for tag in tags)
    return CLEAN_SPEC.replace("Users sign in with a password.", f"Users sign in with a password.{suffix}")


class TestDecisionRules:
    """The decision-uncited, decision-unknown, and decisions-format rules."""

    def run_pair(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, spec: str, decisions: str
    ) -> tuple[int, list[str]]:
        write_spec(tmp_path, spec)
        decisions_file(tmp_path, decisions)
        return run_checker(checker, capsys, [tmp_path / "spec.md"])

    def test_a_spec_citing_every_id_passes(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1) + decision_entry(2)

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001", "D-0002"), decisions)

        assert exit_code == 0
        assert printed == []

    def test_a_decisions_file_that_is_not_utf8_is_one_format_problem(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        write_spec(tmp_path, spec_citing())
        path = decisions_file(tmp_path, "")
        path.write_bytes(b"- D-0001 (2026-12-13): q?\n  Answer: \xff\n")

        exit_code, printed = run_checker(checker, capsys, [tmp_path / "spec.md"])

        assert exit_code == 1
        assert rules_of(printed) == ["decisions-format"]
        assert printed[0].startswith(f"{path}:1:")

    def test_an_uncited_id_fires_once_at_line_one_naming_the_id(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1) + decision_entry(2)

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001"), decisions)

        assert exit_code == 1
        assert rules_of(printed) == ["decision-uncited"]
        assert printed[0].startswith(f"{tmp_path / 'spec.md'}:1: ")
        assert "D-0002" in printed[0]

    def test_a_superseded_id_needs_no_citation_and_a_list_covers_both(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = (
            DECISIONS_HEADER
            + decision_entry(1)
            + decision_entry(2)
            + decision_entry(3, extra="  Supersedes: D-0001, D-0002\n")
        )

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0003"), decisions)

        assert exit_code == 0
        assert printed == []

    def test_a_withdrawn_id_needs_no_citation_and_the_withdrawing_entry_needs_none(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1) + decision_entry(2, extra="  Withdraws: D-0001\n")

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, CLEAN_SPEC, decisions)

        assert exit_code == 0
        assert printed == []

    def test_a_superseding_entry_needs_its_own_citation(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1) + decision_entry(2, extra="  Supersedes: D-0001\n")

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, CLEAN_SPEC, decisions)

        assert exit_code == 1
        assert rules_of(printed) == ["decision-uncited"]
        assert "D-0002" in printed[0]

    def test_a_multi_line_answer_is_one_entry_and_prose_before_the_first_entry_is_ignored(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        answer = "First line.\n    Second line.\n    Third line.\n    Fourth line.\n"
        text = f"{DECISIONS_HEADER}- D-0001 (2026-12-13): Q?\n  Answer: {answer}"

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001"), text)

        assert exit_code == 0
        assert printed == []

    def test_the_pending_file_is_never_read(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1)
        (tmp_path / ".ai-sessions" / "decisions-pending.md").parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ".ai-sessions" / "decisions-pending.md").write_text(decision_entry(2))

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001"), decisions)

        assert exit_code == 0
        assert printed == []

    def test_a_tag_in_a_code_fence_or_an_inline_span_does_not_count(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = CLEAN_SPEC.replace(
            "Users sign in with a password.",
            "Users sign in with a password `[D-0001]`.\n\n```text\n[D-0002]\n```",
        )
        decisions = DECISIONS_HEADER + decision_entry(1) + decision_entry(2)

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec, decisions)

        assert exit_code == 1
        assert rules_of(printed) == ["decision-uncited", "decision-uncited"]
        assert "D-0001" in printed[0]
        assert "D-0002" in printed[1]

    def test_one_sentence_with_two_tags_cites_both(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1) + decision_entry(2)

        exit_code, _ = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001", "D-0002"), decisions)

        assert exit_code == 0

    def test_a_tag_naming_an_id_not_in_the_file_fires_at_the_tags_line(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec = spec_citing("D-0001", "D-0009")
        login_line = spec.splitlines().index("Users sign in with a password. [D-0001] [D-0009]") + 1
        decisions = DECISIONS_HEADER + decision_entry(1)

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec, decisions)

        assert exit_code == 1
        assert rules_of(printed) == ["decision-unknown"]
        assert f":{login_line}: " in printed[0]
        assert "D-0009" in printed[0]

    @pytest.mark.parametrize(
        ("text", "line_of_entry"),
        [
            ("- D-12 (2026-12-13): Q?\n  Answer: A.\n", 1),
            ("- D-0001 (2026-12-13): Q?\n  Answer: A.\n- D-0001 (2026-12-13): Q?\n  Answer: A.\n", 3),
            ("- D-0001 (2026-12-13): Q?\n  Answer: A.\n- D-0003 (2026-12-13): Q?\n  Answer: A.\n", 3),
            ("- D-0001 (2026-12-13): Q?\n", 1),
            (
                "- D-0001 (2026-12-13): Q?\n  Answer: A.\n"
                "- D-0002 (2026-12-13): Q?\n  Answer: A.\n  Supersedes: D-0001\n  Withdraws: D-0001\n",
                3,
            ),
            ("- D-0001 (2026-12-13): Q?\n  Answer: A.\n  Supersedes: D-0007\n", 1),
            ("- D-0001 (2026-12-13): Q?\n  Answer: A.\n  Withdraws: D-0001\n", 1),
            (
                "- D-0001 (2026-12-13): Q?\n  Answer: A.\n  Supersedes: D-0002\n"
                "- D-0002 (2026-12-13): Q?\n  Answer: A.\n",
                1,
            ),
        ],
        ids=[
            "bad-id",
            "repeated-id",
            "skipped-number",
            "no-answer",
            "both-lines",
            "absent-target",
            "self-target",
            "later-target",
        ],
    )
    def test_decisions_format_fires_at_the_entry_line_of_the_decisions_file(
        self,
        checker: ModuleType,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
        text: str,
        line_of_entry: int,
    ) -> None:
        spec = spec_citing("D-0001", "D-0002", "D-0003", "D-0012")

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec, text)

        format_lines = [line for line in printed if ": decisions-format: " in line]
        assert exit_code == 1
        assert len(format_lines) == 1
        assert format_lines[0].startswith(f"{tmp_path / '.ai-sessions' / 'decisions.md'}:{line_of_entry}: ")

    @pytest.mark.parametrize(
        "appended",
        [
            "- D-0002: Q?\n  Answer: A.\n",
            "- D-0002 (12/13/2026): Q?\n  Answer: A.\n",
            "- D-0002 (2026-13-45): Q?\n  Answer: A.\n",
            "- D-0002 (2026-12-13) Q?\n  Answer: A.\n",
            "* D-0002 (2026-12-13): Q?\n  Answer: A.\n",
            "```text\n- D-0002 (2026-12-13): Q?\n  Answer: A.\n",
        ],
        ids=["no-date", "bad-date", "not-a-calendar-date", "no-colon", "star-bullet", "unclosed-fence"],
    )
    def test_an_appended_entry_that_does_not_parse_is_a_format_error(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path, appended: str
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1)
        appended_line = decisions.count("\n") + 1

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001"), decisions + appended)

        format_lines = [line for line in printed if ": decisions-format: " in line]
        assert exit_code == 1
        assert len(format_lines) == 1
        assert f"decisions.md:{appended_line}: " in format_lines[0]

    def test_a_fenced_example_before_the_first_entry_is_still_free_prose(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        header = "# Decisions\n\n```text\n- D-0099 (2026-12-13): Example\n```\n\n"

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, spec_citing("D-0001"), header + decision_entry(1))

        assert exit_code == 0
        assert printed == []

    def test_no_decisions_file_silences_all_three_rules_tags_included(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        exit_code, printed = run_checker(checker, capsys, [write_spec(tmp_path, spec_citing("D-0001"))])

        assert exit_code == 0
        assert printed == []

    def test_a_legacy_spec_gets_the_rules_as_warnings(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions = DECISIONS_HEADER + decision_entry(1)

        exit_code, printed = self.run_pair(
            checker, capsys, tmp_path, with_legacy_line(spec_citing("D-0005")), decisions
        )

        assert exit_code == 0
        assert {"decision-uncited", "decision-unknown"} <= set(rules_of(printed))

    def test_a_pre_07_spec_gets_none_of_them(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        old_spec = "# Old\n\n## Goals\n\nSomething. [D-0009]\n"

        exit_code, printed = self.run_pair(checker, capsys, tmp_path, old_spec, DECISIONS_HEADER + decision_entry(1))

        assert exit_code == 0
        assert rules_of(printed) == ["spec-pre-0.7"]

    def test_the_decisions_option_reads_that_file_and_a_missing_path_is_the_no_file_case(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        spec_path = write_spec(tmp_path, spec_citing("D-0001"))
        elsewhere = tmp_path / "scratch" / "decisions.md"
        elsewhere.parent.mkdir()
        elsewhere.write_text(DECISIONS_HEADER + decision_entry(1) + decision_entry(2))
        decisions_file(tmp_path, DECISIONS_HEADER + decision_entry(1))

        exit_code = checker.main([str(spec_path), "--decisions", str(elsewhere)])
        printed = capsys.readouterr().out.splitlines()
        assert exit_code == 1
        assert rules_of(printed) == ["decision-uncited"]

        exit_code = checker.main([str(spec_path), "--decisions", str(tmp_path / "nope.md")])
        assert exit_code == 0
        assert capsys.readouterr().out == ""

    def test_hard_only_prints_the_rules_on_a_strict_spec(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        write_spec(tmp_path, CLEAN_SPEC)
        decisions_file(tmp_path, DECISIONS_HEADER + decision_entry(1))

        exit_code = checker.main(["--hard-only", str(tmp_path / "spec.md")])

        assert exit_code == 1
        assert rules_of(capsys.readouterr().out.splitlines()) == ["decision-uncited"]

    def test_this_repos_spec_and_decisions_pass_and_dropping_one_tag_fails(
        self, checker: ModuleType, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
        decisions_path = REPO_ROOT / ".ai-sessions" / "decisions.md"
        exit_code, printed = run_checker(checker, capsys, [THIS_REPOS_SPEC])
        assert exit_code == 0
        assert printed == []

        spec_text = THIS_REPOS_SPEC.read_text()
        assert spec_text.count("[D-0004]") >= 1
        decisions_file(tmp_path, decisions_path.read_text())
        write_spec(tmp_path, spec_text.replace("[D-0004]", "", 1))

        exit_code, printed = run_checker(checker, capsys, [tmp_path / "spec.md"])

        assert exit_code == 1
        assert "decision-uncited" in rules_of(printed)
        assert any("D-0004" in line for line in printed)
