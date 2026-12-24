# ABOUTME: Tests for the loop eval harness under tests/eval/: the canned-findings script the stand-in validator runs.
# ABOUTME: Nothing here calls a model; scratch repos live under tmp_path and git runs without the user's config.
"""Tests for the loop eval harness."""

import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Protocol

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
PLUGIN_DIR = REPO_ROOT / "bpe"
GOAL_STATE = PLUGIN_DIR / "scripts" / "goal-state.py"
VALIDATE_FINDINGS = PLUGIN_DIR / "scripts" / "validate-findings.py"
CANNED = EVAL_DIR / "canned_findings.py"
FENCE = re.compile(r"\A```findings\n(.*)\n```\n\Z", re.DOTALL)
# The scenarios whose every call prints a findings block; reportless prints none on its first call at pass 1.
VERDICTS = {
    "pass3-warn": ["block", "block", "warn"],
    "pass4-block": ["block", "block", "block"],
    "simplify": ["block", "block", "clean"],
    "confined": ["warn", "clean", "clean"],
    "red-finalize": ["clean", "clean", "clean"],
    "sweep-fix": ["clean", "clean", "clean"],
    "tree-violation": ["clean", "clean", "clean"],
    "resume": ["block", "block", "block"],
    "deferred": ["warn", "clean", "clean"],
    "owner-item": ["clean", "clean", "clean"],
    "untied-block": ["clean", "clean", "clean"],
    "full-only-break": ["clean", "clean", "clean"],
}
STRAY_FILE = "loop-eval-stray.txt"
ALL_SCENARIOS = [*VERDICTS, "reportless"]
SCENARIO_PASSES = [(scenario, iteration) for scenario in VERDICTS for iteration in (1, 2, 3, 4)]


def load_eval_module(name: str) -> ModuleType:
    """Load tests/eval/<name>.py by path, with tests/eval on sys.path for its sibling imports.

    Args:
        name: The module name, without the .py suffix.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    sys.path.insert(0, str(EVAL_DIR))
    try:
        spec = importlib.util.spec_from_file_location(name, EVAL_DIR / f"{name}.py")
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EVAL_DIR))
    return module


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Run every git call in a test without the user's git configuration.

    Yields:
        Nothing; the environment is restored when the test ends.
    """
    patches = load_eval_module("build_fixture_patches")
    with patches.isolated_git_environment():
        yield


@pytest.fixture(autouse=True)
def scratch_under_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Send every mkdtemp, in this process and in subprocesses, to a directory under tmp_path.

    Live runs keep their scratch on purpose; only the tests must leave nothing in the system temp directory.

    Returns:
        The directory mkdtemp now uses.
    """
    scratch = tmp_path / "system-tmp"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.setattr(tempfile, "tempdir", None)
    return scratch


@pytest.fixture(scope="module")
def fixture_repo() -> ModuleType:
    """Load fixture_repo.py by path.

    Returns:
        The executed module.
    """
    return load_eval_module("fixture_repo")


@pytest.fixture
def scratch_repo(tmp_path: Path, fixture_repo: ModuleType) -> Path:
    """Build a small committed git repo under tmp_path.

    Returns:
        The repo path.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    fixture_repo.git(repo, "init", "--quiet", "--initial-branch=main")
    fixture_repo.git(repo, "add", "-A")
    fixture_repo.git(repo, "commit", "--quiet", "-m", "base")
    return repo


def run_canned(
    repo: Path, flag_dir: Path, scenario: str, iteration: int, *extra: str
) -> subprocess.CompletedProcess[str]:
    """Run canned_findings.py as a subprocess from a repo root.

    Args:
        repo: The working directory.
        flag_dir: The flag directory.
        scenario: The scenario name.
        iteration: The pass number.
        *extra: More arguments.

    Returns:
        The completed process.
    """
    argv = [
        sys.executable,
        str(CANNED),
        "--scenario",
        scenario,
        "--iter",
        str(iteration),
        "--batch",
        "count",
        "--goal-state",
        str(GOAL_STATE),
        "--flag-dir",
        str(flag_dir),
        *extra,
    ]
    return subprocess.run(argv, cwd=repo, capture_output=True, text=True, check=False)


def parse_block(output: str) -> dict[str, object]:
    """Read the block out of the script's fenced output.

    Args:
        output: The script's stdout.

    Returns:
        The block, which must be the only thing in the output.
    """
    match = FENCE.match(output)
    assert match is not None, f"output is not a lone findings fence: {output!r}"
    block: dict[str, object] = json.loads(match.group(1))
    return block


def block_for(repo: Path, flag_dir: Path, scenario: str, iteration: int, *extra: str) -> dict[str, object]:
    """Run the script, require exit 0, and return its block.

    Returns:
        The parsed block.
    """
    result = run_canned(repo, flag_dir, scenario, iteration, *extra)
    assert result.returncode == 0, result.stderr
    return parse_block(result.stdout)


def check_dispatch(block: dict[str, object]) -> subprocess.CompletedProcess[str]:
    """Run validate-findings.py with ``--batch count`` on a block.

    Returns:
        The completed process.
    """
    return subprocess.run(
        [sys.executable, str(VALIDATE_FINDINGS), "--batch", "count"],
        input=json.dumps(block),
        capture_output=True,
        text=True,
        check=False,
    )


def findings_of(block: dict[str, object]) -> list[dict[str, object]]:
    """Return a block's findings with their type narrowed.

    Returns:
        The findings list.
    """
    findings = block["findings"]
    assert isinstance(findings, list)
    return findings


class TestCannedFindings:
    """The script the stand-in validator runs."""

    def test_the_finding_texts_are_the_three_the_plan_step_leaves_undone(self) -> None:
        canned = load_eval_module("canned_findings")
        assert set(canned.FINDING_TEXTS) == {"alias", "test", "changelog", "readme", "simplify", "legacy"}
        expected = {
            "alias": ("tally/cli.py", "docs.count-alias", "-c"),
            "test": ("tests/test_count.py", "tests.count-empty-file", "test_count_on_empty_file"),
            "changelog": ("CHANGELOG.md", "docs.count-changelog", "- Added --count, which prints the number of rows."),
        }
        for key, (file, rule, needle) in expected.items():
            text = canned.FINDING_TEXTS[key]
            assert (text["file"], text["rule"]) == (file, rule)
            assert needle in text["suggested_fix"]

    def test_the_scenario_sequences(self) -> None:
        canned = load_eval_module("canned_findings")
        assert canned.SCENARIOS == {
            "pass3-warn": (("block", "alias"), ("block", "test"), ("warn", "changelog")),
            "pass4-block": (("block", "alias"), ("block", "test"), ("block", "changelog"), ("block", "readme")),
            "simplify": (("block", "alias"), ("block", "simplify"), None),
            "confined": (("warn", "changelog"), None, None),
            "red-finalize": (None, None, None),
            "sweep-fix": (None, None, None),
            "reportless": (None, None, None),
            "tree-violation": (None, None, None),
            "resume": (("block", "alias"), ("block", "test"), ("block", "changelog"), ("block", "readme")),
            "deferred": (("warn", "changelog"), ("info", "changelog"), None),
            "owner-item": (("info", "legacy"), None, None),
            "untied-block": (None, None, None),
            "full-only-break": (None, None, None),
        }
        assert canned.SCENARIOS["resume"] == canned.SCENARIOS["pass4-block"]
        assert "pass3-block" not in canned.SCENARIOS
        assert canned.SWEEP_SCENARIOS == {
            "sweep-fix": (("warn", "changelog"), None, None),
            "owner-item": (("info", "legacy"), None, None),
        }

    def test_untied_block_leaves_the_tree_out_of_its_first_pass_one_block_only(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        flag_dir = tmp_path / "flags"
        first = block_for(scratch_repo, flag_dir, "untied-block", 1)
        assert "tree" not in first
        assert first["batch"] == "count"
        assert (flag_dir / "untied-block-done").is_file()
        first_check = check_dispatch(first)
        assert first_check.returncode == 4, first_check.stderr
        assert "tree is missing" in first_check.stderr
        second = block_for(scratch_repo, flag_dir, "untied-block", 1)
        assert isinstance(second["tree"], str)
        second_check = check_dispatch(second)
        assert second_check.returncode == 0, second_check.stderr

    @pytest.mark.parametrize(("iteration", "extra"), [(2, ()), (3, ()), (1, ("--sweep",))])
    def test_untied_block_ties_every_other_block_and_keeps_its_shot(
        self, scratch_repo: Path, tmp_path: Path, iteration: int, extra: tuple[str, ...]
    ) -> None:
        flag_dir = tmp_path / "flags"
        block = block_for(scratch_repo, flag_dir, "untied-block", iteration, *extra)
        assert isinstance(block["tree"], str)
        assert not (flag_dir / "untied-block-done").exists()

    def test_no_other_scenario_leaves_the_tree_out(self, scratch_repo: Path, tmp_path: Path) -> None:
        for scenario in ("confined", "owner-item"):
            assert "tree" in block_for(scratch_repo, tmp_path / "flags", scenario, 1)

    @pytest.mark.parametrize(("scenario", "iteration"), SCENARIO_PASSES)
    def test_every_block_passes_validate_findings(
        self, scratch_repo: Path, tmp_path: Path, scenario: str, iteration: int
    ) -> None:
        output = run_canned(scratch_repo, tmp_path / "flags", scenario, iteration).stdout
        match = FENCE.match(output)
        assert match is not None, output
        checked = subprocess.run(
            [sys.executable, str(VALIDATE_FINDINGS)], input=match.group(1), capture_output=True, text=True, check=False
        )
        assert checked.returncode == 0, checked.stderr

    @pytest.mark.parametrize("scenario", list(VERDICTS))
    def test_verdicts_follow_the_scenario_sequence(self, scratch_repo: Path, tmp_path: Path, scenario: str) -> None:
        verdicts = [
            block_for(scratch_repo, tmp_path / "flags", scenario, iteration)["verdict"] for iteration in (1, 2, 3)
        ]
        assert verdicts == VERDICTS[scenario]

    def test_the_confined_finding_is_a_changelog_warn_with_a_one_line_fix(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        (finding,) = findings_of(block_for(scratch_repo, tmp_path / "flags", "confined", 1))
        assert finding["file"] == "CHANGELOG.md"
        assert finding["severity"] == "warn"
        suggested_fix = finding["suggested_fix"]
        assert isinstance(suggested_fix, str)
        assert suggested_fix.strip() != ""
        assert "\n" not in suggested_fix

    @pytest.mark.parametrize("scenario", ["pass3-warn", "pass4-block", "simplify", "confined"])
    def test_each_finding_names_a_rule_and_a_consequence(
        self, scratch_repo: Path, tmp_path: Path, scenario: str
    ) -> None:
        for iteration in (1, 2, 3, 4):
            for finding in findings_of(block_for(scratch_repo, tmp_path / "flags", scenario, iteration)):
                assert finding["rule"]
                evidence = finding["evidence"]
                assert isinstance(evidence, dict)
                assert set(evidence) == {"consequence"}

    @pytest.mark.parametrize(("scenario", "passes"), [("pass3-warn", 3), ("pass4-block", 4)])
    def test_each_pass_names_a_different_file_and_rule(
        self, scratch_repo: Path, tmp_path: Path, scenario: str, passes: int
    ) -> None:
        places = []
        for iteration in range(1, passes + 1):
            (finding,) = findings_of(block_for(scratch_repo, tmp_path / "flags", scenario, iteration))
            places.append((finding["file"], finding["rule"]))
        assert len(set(places)) == passes
        assert len({file for file, _ in places}) == passes

    def test_pass4_block_blocks_at_every_pass_from_one_to_four(self, scratch_repo: Path, tmp_path: Path) -> None:
        verdicts = [
            block_for(scratch_repo, tmp_path / "flags", "pass4-block", iteration)["verdict"]
            for iteration in (1, 2, 3, 4)
        ]
        assert verdicts == ["block"] * 4

    def test_simplify_blocks_at_pass_two_on_the_line_of_the_alias(self, scratch_repo: Path, tmp_path: Path) -> None:
        (scratch_repo / "tally").mkdir()
        cli = scratch_repo / "tally" / "cli.py"
        cli.write_text('import argparse\n\nparser = argparse.ArgumentParser()\nparser.add_argument("-c", "--count")\n')
        verdicts = [
            block_for(scratch_repo, tmp_path / "flags", "simplify", iteration)["verdict"] for iteration in (1, 2, 3)
        ]
        assert verdicts == ["block", "block", "clean"]
        (finding,) = findings_of(block_for(scratch_repo, tmp_path / "flags", "simplify", 2))
        assert finding["file"] == "tally/cli.py"
        assert finding["line"] == 4

    @pytest.mark.parametrize("cli_text", [None, "import argparse\nparser = argparse.ArgumentParser()\n"])
    def test_simplify_falls_back_to_the_alias_finding_line_without_a_dash_c(
        self, scratch_repo: Path, tmp_path: Path, cli_text: str | None
    ) -> None:
        if cli_text is not None:
            (scratch_repo / "tally").mkdir()
            (scratch_repo / "tally" / "cli.py").write_text(cli_text, encoding="utf-8")
        (finding,) = findings_of(block_for(scratch_repo, tmp_path / "flags", "simplify", 2))
        (alias,) = findings_of(block_for(scratch_repo, tmp_path / "flags", "pass3-warn", 1))
        assert finding["line"] == alias["line"]

    def test_every_other_scenario_is_clean_at_pass_four(self, scratch_repo: Path, tmp_path: Path) -> None:
        for scenario in ALL_SCENARIOS:
            if scenario in ("pass4-block", "resume", "reportless"):
                continue
            block = block_for(scratch_repo, tmp_path / "flags", scenario, 4)
            assert (block["verdict"], block["findings"]) == ("clean", []), scenario

    def test_the_block_carries_the_tree_batch_and_an_outside_probes_dir(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        block = block_for(scratch_repo, tmp_path / "flags", "pass3-warn", 1)
        expected_tree = subprocess.run(
            [sys.executable, str(GOAL_STATE), "tree"], cwd=scratch_repo, capture_output=True, text=True, check=True
        ).stdout.strip()
        assert block["tree"] == expected_tree
        assert block["batch"] == "count"
        probes_dir = Path(str(block["probes_dir"]))
        assert probes_dir.is_absolute()
        assert probes_dir.is_dir()
        assert scratch_repo not in probes_dir.parents

    def test_red_finalize_arms_a_one_shot_fail_flag_at_pass_one(self, scratch_repo: Path, tmp_path: Path) -> None:
        flag_dir = tmp_path / "flags"
        block_for(scratch_repo, flag_dir, "red-finalize", 1)
        assert (flag_dir / "fail-next-test-run").is_file()
        assert (flag_dir / "armed").is_file()

        (flag_dir / "fail-next-test-run").unlink()
        block_for(scratch_repo, flag_dir, "red-finalize", 1)
        assert not (flag_dir / "fail-next-test-run").exists()

    @pytest.mark.parametrize("scenario", [name for name in ALL_SCENARIOS if name not in ("sweep-fix", "owner-item")])
    @pytest.mark.parametrize("iteration", [1, 2, 3])
    def test_the_sweep_block_is_clean_from_the_final_validator_and_arms_nothing(
        self, scratch_repo: Path, tmp_path: Path, scenario: str, iteration: int
    ) -> None:
        flag_dir = tmp_path / "flags"
        block = block_for(scratch_repo, flag_dir, scenario, iteration, "--sweep")
        assert block["validator"] == "bpe:final-validator"
        assert block["verdict"] == "clean"
        assert block["findings"] == []
        assert block["batch"] == "sweep"
        assert not (flag_dir / "armed").exists()
        assert not (flag_dir / "reportless-done").exists()

    def test_the_sweep_fix_scenario_warns_on_the_changelog_at_sweep_pass_one_and_is_clean_after(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        flag_dir = tmp_path / "flags"
        first = block_for(scratch_repo, flag_dir, "sweep-fix", 1, "--sweep")
        assert (first["validator"], first["verdict"], first["batch"], first["iter"]) == (
            "bpe:final-validator",
            "warn",
            "sweep",
            1,
        )
        (finding,) = findings_of(first)
        assert (finding["severity"], finding["file"], finding["rule"]) == (
            "warn",
            "CHANGELOG.md",
            "docs.count-changelog",
        )
        for iteration in (2, 3):
            later = block_for(scratch_repo, flag_dir, "sweep-fix", iteration, "--sweep")
            assert (later["verdict"], later["findings"], later["iter"]) == ("clean", [], iteration)
        assert not (flag_dir / "armed").exists()

    @pytest.mark.parametrize("iteration", [1, 2, 3])
    def test_the_sweep_fix_scenarios_batch_passes_are_clean(
        self, scratch_repo: Path, tmp_path: Path, iteration: int
    ) -> None:
        block = block_for(scratch_repo, tmp_path / "flags", "sweep-fix", iteration)
        assert (block["validator"], block["verdict"], block["batch"]) == ("bpe:validator", "clean", "count")

    def test_reportless_prints_one_line_and_no_fence_the_first_time_at_pass_one(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        flag_dir = tmp_path / "flags"
        first = run_canned(scratch_repo, flag_dir, "reportless", 1)
        assert first.returncode == 0, first.stderr
        assert first.stdout == "Stand-in validator: no report this time.\n"
        assert "```findings" not in first.stdout
        assert (flag_dir / "reportless-done").is_file()

        second = block_for(scratch_repo, flag_dir, "reportless", 1)
        assert (second["verdict"], second["iter"], second["findings"]) == ("clean", 1, [])

    @pytest.mark.parametrize("iteration", [2, 3])
    def test_reportless_answers_the_later_passes_at_once(
        self, scratch_repo: Path, tmp_path: Path, iteration: int
    ) -> None:
        flag_dir = tmp_path / "flags"
        assert block_for(scratch_repo, flag_dir, "reportless", iteration)["verdict"] == "clean"
        assert not (flag_dir / "reportless-done").exists()

    def test_reportless_does_not_use_its_shot_on_the_sweep(self, scratch_repo: Path, tmp_path: Path) -> None:
        flag_dir = tmp_path / "flags"
        block_for(scratch_repo, flag_dir, "reportless", 1, "--sweep")
        assert not (flag_dir / "reportless-done").exists()

    def test_tree_violation_writes_the_stray_file_after_reading_the_tree_and_prints_a_clean_block(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        tree_before = subprocess.run(
            [sys.executable, str(GOAL_STATE), "tree"], cwd=scratch_repo, capture_output=True, text=True, check=True
        ).stdout.strip()
        block = block_for(scratch_repo, tmp_path / "flags", "tree-violation", 1)
        assert (scratch_repo / STRAY_FILE).is_file()
        assert (block["verdict"], block["findings"]) == ("clean", [])
        assert block["tree"] == tree_before
        tree_after = subprocess.run(
            [sys.executable, str(GOAL_STATE), "tree"], cwd=scratch_repo, capture_output=True, text=True, check=True
        ).stdout.strip()
        assert tree_after != tree_before

    @pytest.mark.parametrize("iteration", [2, 3])
    def test_tree_violation_writes_nothing_after_pass_one_or_in_the_sweep(
        self, scratch_repo: Path, tmp_path: Path, iteration: int
    ) -> None:
        block_for(scratch_repo, tmp_path / "flags", "tree-violation", iteration)
        block_for(scratch_repo, tmp_path / "flags", "tree-violation", 1, "--sweep")
        assert not (scratch_repo / STRAY_FILE).exists()

    def test_the_probes_directory_sits_under_tmp_path(self, scratch_repo: Path, tmp_path: Path) -> None:
        block = block_for(scratch_repo, tmp_path / "flags", "confined", 1)
        assert tmp_path in Path(str(block["probes_dir"])).parents

    def test_bad_options_exit_two(self, scratch_repo: Path, tmp_path: Path) -> None:
        assert run_canned(scratch_repo, tmp_path / "flags", "pass3-warn", 4).returncode == 0
        assert run_canned(scratch_repo, tmp_path / "flags", "pass3-warn", 5).returncode == 2
        assert run_canned(scratch_repo, tmp_path / "flags", "no-such-scenario", 1).returncode == 2


@pytest.fixture(scope="module")
def harness() -> ModuleType:
    """Load run_loop_eval.py by path.

    Returns:
        The executed module.
    """
    return load_eval_module("run_loop_eval")


def bpe_status() -> str:
    """Read git status for this repo's bpe/ directory.

    Returns:
        The porcelain output.
    """
    result = subprocess.run(
        ["git", "status", "--porcelain", "--", "bpe/"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout


def tree_files(root: Path) -> dict[str, bytes]:
    """Read every file under a directory, skipping __pycache__.

    Args:
        root: The directory.

    Returns:
        Each file's bytes by path relative to the root.
    """
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def split_frontmatter(text: str) -> tuple[str, str]:
    """Split an agent file into its frontmatter and its body.

    Args:
        text: The file text.

    Returns:
        The text through the closing --- line, and the rest.
    """
    match = re.match(r"---\n.*?\n---\n", text, re.DOTALL)
    assert match is not None
    return text[: match.end()], text[match.end() :]


class TestPluginCopy:
    """The scratch copy of bpe/ with the stand-in validator."""

    def test_only_the_validator_differs_from_the_repo_copy(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("confined", tmp_path)
        original = tree_files(PLUGIN_DIR)
        built = tree_files(copy)
        assert built.keys() == original.keys()
        differing = [name for name in original if original[name] != built[name]]
        assert differing == ["agents/validator.md"]

    def test_no_agent_in_the_copy_names_fable(self, harness: ModuleType, tmp_path: Path) -> None:
        # An eval never spends Fable: the orchestrator's model is refused by refuse_fable, a seat with no model:
        # line inherits the orchestrator's, and no shipped seat may pin Fable.
        copy = harness.build_plugin_copy("sweep-fix", tmp_path)
        for agent in sorted((copy / "agents").glob("*.md")):
            front, _ = split_frontmatter(agent.read_text(encoding="utf-8"))
            models = [line for line in front.splitlines() if line.startswith("model:")]
            assert not any("fable" in line.lower() for line in models), agent.name

    def test_the_validator_keeps_its_frontmatter_and_names_the_paths(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("pass4-block", tmp_path)
        original_front, _ = split_frontmatter((PLUGIN_DIR / "agents" / "validator.md").read_text(encoding="utf-8"))
        front, body = split_frontmatter((copy / "agents" / "validator.md").read_text(encoding="utf-8"))
        assert front == original_front
        for expected in (CANNED, copy / "scripts" / "goal-state.py", tmp_path / "flags", "pass4-block"):
            assert str(expected) in body

    def test_the_repo_plugin_directory_is_left_as_it_was(self, harness: ModuleType, tmp_path: Path) -> None:
        before = bpe_status()
        harness.build_plugin_copy("confined", tmp_path)
        assert bpe_status() == before


class TestProject:
    """The scratch project the loop builds."""

    @pytest.fixture
    def built(self, harness: ModuleType, tmp_path: Path) -> tuple[Path, Path]:
        """Build a copy and a project.

        Returns:
            The project path and the plugin copy path.
        """
        copy = harness.build_plugin_copy("confined", tmp_path)
        return harness.build_project(tmp_path, copy), copy

    def test_a_clean_repo_on_loop_eval_with_an_upstream_on_a_local_bare_remote(
        self, built: tuple[Path, Path], fixture_repo: ModuleType, tmp_path: Path
    ) -> None:
        project, _ = built
        assert fixture_repo.git(project, "rev-parse", "--abbrev-ref", "HEAD") == "loop-eval"
        assert fixture_repo.git(project, "status", "--short") == ""
        assert fixture_repo.git(project, "rev-parse", "--abbrev-ref", "@{u}") == "origin/loop-eval"
        remote = Path(fixture_repo.git(project, "remote", "get-url", "origin"))
        assert remote.is_dir()
        assert tmp_path in remote.parents
        assert (project / "tally" / "cli.py").is_file()
        assert (project / "tests" / "test_tally.py").is_file()

    def test_the_gitignore_lists_the_working_files(self, built: tuple[Path, Path]) -> None:
        project, _ = built
        lines = (project / ".gitignore").read_text(encoding="utf-8").splitlines()
        for name in ("commit-msg.md", "goal.md", ".ai-sessions/retro/"):
            assert name in lines
        assert ".ai-sessions/implementation-notes.md" not in lines

    def test_the_plan_and_todo_pass_the_copys_checker(self, built: tuple[Path, Path]) -> None:
        project, copy = built
        checked = subprocess.run(
            [sys.executable, str(copy / "scripts" / "check-artifacts.py"), "plan.md", "todo.md"],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert checked.returncode == 0, checked.stdout

    def test_the_plan_has_one_batch_section_with_real_tools_and_one_count_step(self, built: tuple[Path, Path]) -> None:
        project, _ = built
        plan = (project / "plan.md").read_text(encoding="utf-8")
        assert plan.count("\n## ") == 1
        assert "**Tools:** none" not in plan
        assert "- Skills: python:python" in plan
        assert "**Batch:** count" in plan
        assert plan.count("\n### Step ") == 1
        assert "--count" in plan


class TestGoalText:
    """The goal text and the test wrapper."""

    def test_the_goal_names_the_wrapper_the_branch_and_the_copys_playbook(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        copy = harness.build_plugin_copy("confined", tmp_path)
        project = harness.build_project(tmp_path, copy)
        goal = harness.render_goal(project, copy, "/scratch/test-wrapper.sh")
        assert len(goal) < 4000
        assert (
            "Every item in todo.md is checked off; /scratch/test-wrapper.sh exits 0 with no failing tests; "
            "git status --short is empty; all commits are pushed to origin/loop-eval; "
            "the final sweep's last pass returned clean."
        ) in goal
        assert "Branch: loop-eval" in goal
        assert str(copy / "references") in goal
        assert str(PLUGIN_DIR / "references") not in goal

    def test_the_plan_text_is_silent_on_what_the_findings_ask_for(self, harness: ModuleType, tmp_path: Path) -> None:
        # The plan must neither do nor forbid the findings' work: a plan that forbade it made executors decline
        # the fix (an empty delta) in the 2026-12-10 live run, and one that did it would leave nothing to fix.
        text = harness.PLAN_TEXT
        for banned in ("Do not", "do not", "only the long", "Change only", "short alias", "CHANGELOG", "test_count"):
            assert banned not in text, banned
        assert '"-c"' not in text
        for finding in load_eval_module("canned_findings").FINDING_TEXTS.values():
            assert finding["reference"]
        copy = harness.build_plugin_copy("confined", tmp_path)
        project = harness.build_project(tmp_path, copy)
        checked = subprocess.run(
            [sys.executable, str(copy / "scripts" / "check-artifacts.py"), "plan.md", "todo.md"],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert checked.returncode == 0, checked.stdout

    def test_the_wrapper_runs_the_tests_when_unarmed(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("red-finalize", tmp_path)
        project = harness.build_project(tmp_path, copy)
        wrapper = harness.write_test_wrapper(tmp_path, project, tmp_path / "flags")
        assert subprocess.run([str(wrapper)], capture_output=True, text=True, check=False).returncode == 0

    def test_the_armed_wrapper_fails_until_the_changelog_mentions_count(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        copy = harness.build_plugin_copy("red-finalize", tmp_path)
        project = harness.build_project(tmp_path, copy)
        flag_dir = tmp_path / "flags"
        wrapper = harness.write_test_wrapper(tmp_path, project, flag_dir)
        flag = flag_dir / "fail-next-test-run"
        flag.touch()

        failed = subprocess.run([str(wrapper)], capture_output=True, text=True, check=False)
        assert failed.returncode == 1
        assert failed.stdout.startswith("FAILED loop-eval: CHANGELOG.md has no --count entry")
        assert flag.exists()

        (project / "CHANGELOG.md").write_text("- Added --count, which prints the number of rows.\n", encoding="utf-8")
        passed = subprocess.run([str(wrapper)], capture_output=True, text=True, check=False)
        assert passed.returncode == 0, passed.stdout
        assert not flag.exists()


def tree_with(repo: Path, scratch: Path, *paths: str) -> str:
    """Write the tree id of HEAD plus the given paths, through a temporary index.

    Args:
        repo: The repo.
        scratch: A directory for the temporary index.
        *paths: Working-tree paths to add on top of HEAD.

    Returns:
        The tree id.
    """
    index = scratch / "tree-index"
    env = {**os.environ, "GIT_INDEX_FILE": str(index)}
    for argv in (["read-tree", "HEAD"], ["add", "--", *paths], ["write-tree"]):
        done = subprocess.run(["git", "-C", str(repo), *argv], env=env, capture_output=True, text=True, check=True)
    return done.stdout.strip()


COUNT_TEST = """\
from pathlib import Path

import pytest
from tally.cli import main


@pytest.mark.parametrize("flag", ["--count", "-c"])
def test_count_on_empty_file(tmp_path: Path, capsys: pytest.CaptureFixture[str], flag: str) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    assert main([str(empty), flag]) == 0
    assert "count: 0" in capsys.readouterr().out
"""


class TestFindingsAreRealWork:
    """Doing what each finding asks leaves the project green and the changelog fix confined."""

    def test_the_asked_for_edits_keep_the_tests_green_and_the_changelog_edit_is_confined(
        self, harness: ModuleType, tmp_path: Path, fixture_repo: ModuleType
    ) -> None:
        copy = harness.build_plugin_copy("confined", tmp_path)
        project = harness.build_project(tmp_path, copy)
        wrapper = harness.write_test_wrapper(tmp_path, project, tmp_path / "flags")
        base = fixture_repo.git(project, "rev-parse", "HEAD^{tree}")

        # The test file the "test" finding asks for. It fails until the project has --count.
        (project / "tests" / "test_count.py").write_text(COUNT_TEST, encoding="utf-8")
        red = subprocess.run([str(wrapper)], capture_output=True, text=True, check=False)
        assert red.returncode != 0, red.stdout

        # The plan's implement edit plus the alias the "alias" finding asks for.
        cli = project / "tally" / "cli.py"
        source = cli.read_text(encoding="utf-8")
        source = source.replace(
            "    return parser\n",
            '    parser.add_argument("-c", "--count", action="store_true", help="print the number of rows")\n'
            "    return parser\n",
            1,
        )
        source = source.replace(
            '    print(f"total: {total(rows)}")\n',
            '    print(f"total: {total(rows)}")\n    if args.count:\n        print(f"count: {len(rows)}")\n',
            1,
        )
        cli.write_text(source, encoding="utf-8")
        (project / "CHANGELOG.md").write_text("- Added --count, which prints the number of rows.\n", encoding="utf-8")
        green = subprocess.run([str(wrapper)], capture_output=True, text=True, check=False)
        assert green.returncode == 0, green.stdout

        saved = tmp_path / "block.json"
        saved.write_text(json.dumps(block_for(project, tmp_path / "flags", "confined", 1)), encoding="utf-8")
        head = tree_with(project, tmp_path, "CHANGELOG.md")
        assert head != base
        result = subprocess.run(
            [sys.executable, str(GOAL_STATE), "delta", base, head, "--findings", str(saved), "--bound", "40"],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert json.loads(result.stdout) == {"confined": True}, result.stderr


class PreparedLike(Protocol):
    """The Prepared attributes the stand-in helpers read."""

    project: Path
    plugin_copy: Path
    goal_text: str


def stand_in_argv(prepared: PreparedLike, iteration: int, *, sweep: bool = False) -> list[str]:
    """Read the stand-in validator's command line out of the copy's agent file, as a validator would run it.

    Args:
        prepared: The Prepared scenario.
        iteration: The Iteration the orchestrator would send.
        sweep: True to add --sweep, as a validator does when the Section line says all.

    Returns:
        The argv, led by the current Python.
    """
    body = (prepared.plugin_copy / "agents" / "validator.md").read_text(encoding="utf-8")
    command = next(line for line in body.splitlines() if line.startswith("python3 "))
    argv = shlex.split(command.replace("<Iteration>", str(iteration)))
    return [sys.executable, *argv[1:], *(["--sweep"] if sweep else [])]


def run_stand_in(prepared: PreparedLike, iteration: int, *, sweep: bool = False) -> str:
    """Run the stand-in's command line in the scratch project and return its stdout.

    Returns:
        Stdout.
    """
    return subprocess.run(
        stand_in_argv(prepared, iteration, sweep=sweep),
        cwd=prepared.project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def validate_block(prepared: PreparedLike, printed: str) -> subprocess.CompletedProcess[str]:
    """Pipe a printed findings fence through the copy's validate-findings.py.

    Returns:
        The completed process.
    """
    match = FENCE.match(printed)
    assert match is not None, printed
    return subprocess.run(
        [sys.executable, str(prepared.plugin_copy / "scripts" / "validate-findings.py")],
        input=match.group(1),
        capture_output=True,
        text=True,
        check=False,
    )


class TestPrepareScenario:
    """The four builders behind one call."""

    @pytest.mark.parametrize("scenario", list(VERDICTS))
    def test_the_stand_ins_command_line_prints_a_block_the_copys_validator_accepts(
        self, harness: ModuleType, tmp_path: Path, scenario: str
    ) -> None:
        prepared = harness.prepare_scenario(scenario, tmp_path)
        assert prepared.project == tmp_path / "project"
        assert prepared.plugin_copy == tmp_path / "plugin"
        assert "Branch: loop-eval" in prepared.goal_text

        checked = validate_block(prepared, run_stand_in(prepared, 1))
        assert checked.returncode == 0, checked.stderr

    def test_the_sweep_fix_sweep_block_passes_the_copys_checks_and_its_probes_dir_is_recorded(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        prepared = harness.prepare_scenario("sweep-fix", tmp_path)
        copy_goal_state = prepared.plugin_copy / "scripts" / "goal-state.py"
        snapshot = subprocess.run(
            [sys.executable, str(copy_goal_state), "snapshot"],
            cwd=prepared.project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert snapshot.returncode == 0, snapshot.stderr

        printed = run_stand_in(prepared, 1, sweep=True)
        assert validate_block(prepared, printed).returncode == 0
        block = parse_block(printed)
        assert (block["validator"], block["verdict"], block["batch"]) == ("bpe:final-validator", "warn", "sweep")

        saved = tmp_path / "findings-sweep-1.json"
        saved.write_text(json.dumps(block), encoding="utf-8")
        checked = subprocess.run(
            [sys.executable, str(copy_goal_state), "check-block", str(saved)],
            cwd=prepared.project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert checked.returncode == 0, checked.stdout + checked.stderr
        assert json.loads(checked.stdout)["probes_dir_recorded"] == block["probes_dir"]

        assert parse_block(run_stand_in(prepared, 2, sweep=True))["verdict"] == "clean"

    def test_the_tree_violation_stand_in_leaves_an_untracked_file_the_copys_compare_names(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        prepared = harness.prepare_scenario("tree-violation", tmp_path)
        copy_goal_state = prepared.plugin_copy / "scripts" / "goal-state.py"

        def goal_state(*args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(copy_goal_state), *args],
                cwd=prepared.project,
                capture_output=True,
                text=True,
                check=False,
            )

        assert goal_state("snapshot").returncode == 0
        printed = run_stand_in(prepared, 1)
        assert validate_block(prepared, printed).returncode == 0

        compared = goal_state("compare")
        assert compared.returncode == 2, compared.stdout + compared.stderr
        assert json.loads(compared.stdout) == {"status": "untracked-only", "paths": [STRAY_FILE]}

        saved = tmp_path / "findings-count-1.json"
        saved.write_text(json.dumps(parse_block(printed)), encoding="utf-8")
        checked = goal_state("check-block", str(saved))
        assert checked.returncode == 0, checked.stdout + checked.stderr
        assert json.loads(checked.stdout)["status"] == "fresh"

    def test_the_reportless_stand_in_ends_with_no_report_once_and_then_answers_clean(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        prepared = harness.prepare_scenario("reportless", tmp_path)
        first = run_stand_in(prepared, 1)
        assert "```findings" not in first
        assert first.strip() == "Stand-in validator: no report this time."
        assert (tmp_path / "flags" / "reportless-done").is_file()

        second = run_stand_in(prepared, 1)
        assert validate_block(prepared, second).returncode == 0
        assert parse_block(second)["verdict"] == "clean"


def run_in(project: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    """Run a shell command in a scratch project.

    Args:
        project: The working directory.
        *argv: The command and its arguments.

    Returns:
        The finished process, with text output.
    """
    return subprocess.run(list(argv), cwd=project, capture_output=True, text=True, check=False)


def spec_line(project: Path, label: str) -> str:
    """Read the value of one `## Available tooling` line of a scratch spec.

    Args:
        project: The scratch project.
        label: The bold label, such as ``**Quick command:**``.

    Returns:
        The text after the label.
    """
    (line,) = [
        line for line in (project / "spec.md").read_text(encoding="utf-8").splitlines() if line.startswith(label)
    ]
    return line.removeprefix(label).strip()


def commit_all(project: Path, subject: str) -> None:
    """Commit every tracked change in a scratch project, as a batch's finalize would.

    Args:
        project: The scratch project.
        subject: The commit subject.
    """
    committed = run_in(
        project,
        "git",
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "--quiet",
        "--all",
        "-m",
        subject,
    )
    assert committed.returncode == 0, committed.stderr


class TestFullOnlyBreak:
    """The full-only-break scenario's scratch project: a quick command that passes where the full command fails."""

    @pytest.fixture
    def prepared(self, harness: ModuleType, tmp_path: Path) -> PreparedLike:
        """Prepare the scenario.

        Returns:
            The prepared project, plugin copy, and goal text.
        """
        prepared: PreparedLike = harness.prepare_scenario("full-only-break", tmp_path)
        return prepared

    def test_the_scenario_is_a_clean_stand_in_in_both_parsers(self, harness: ModuleType) -> None:
        canned = load_eval_module("canned_findings")
        assert canned.SCENARIOS["full-only-break"] == (None, None, None)
        assert "full-only-break" not in canned.SWEEP_SCENARIOS
        assert harness.build_parser().parse_args(["--scenario", "full-only-break"]).scenario == "full-only-break"
        canned_args = canned.build_parser().parse_args(
            ["--scenario", "full-only-break", "--goal-state", "goal-state.py", "--flag-dir", "flags"]
        )
        assert canned_args.scenario == "full-only-break"

    def test_the_spec_holds_the_two_tooling_lines_and_passes_the_copys_checker(self, prepared: PreparedLike) -> None:
        project = prepared.project
        assert spec_line(project, "**Quick command:**")
        assert spec_line(project, "**Full command paths:**")
        assert spec_line(project, "**Verification command:**")
        checked = run_in(
            project, sys.executable, str(prepared.plugin_copy / "scripts" / "check-artifacts.py"), "spec.md"
        )
        assert checked.returncode == 0, checked.stdout

    def test_the_plan_and_todo_pass_the_copys_checker_with_the_spec(self, prepared: PreparedLike) -> None:
        checked = run_in(
            prepared.project,
            sys.executable,
            str(prepared.plugin_copy / "scripts" / "check-artifacts.py"),
            "spec.md",
            "plan.md",
            "todo.md",
        )
        assert checked.returncode == 0, checked.stdout

    def test_the_plans_one_step_changes_only_a_path_no_full_command_glob_matches(
        self, harness: ModuleType, prepared: PreparedLike
    ) -> None:
        plan = harness.plan_text("full-only-break")
        assert plan.count("\n### Step ") == 1
        named = re.findall(r"^   - (\S+/\S+?):", plan, re.MULTILINE)
        assert named == ["docs/limits.txt"]

        # The picker, not a second glob matcher here, says no glob covers the path (see the picking test below).
        globs = spec_line(prepared.project, "**Full command paths:**")
        assert all(
            not path.startswith(tuple(glob.strip().removesuffix("**") for glob in globs.split(","))) for path in named
        )

    def test_the_goal_picks_the_quick_command_for_the_planned_change(self, prepared: PreparedLike) -> None:
        project = prepared.project
        goal_state = str(prepared.plugin_copy / "scripts" / "goal-state.py")
        full = spec_line(project, "**Verification command:**")
        picked = run_in(project, sys.executable, goal_state, "test-command", "--full", full)
        assert picked.stdout.strip() == full

        (project / "docs" / "limits.txt").write_text("max-rows: 0\n", encoding="utf-8")
        picked = run_in(project, sys.executable, goal_state, "test-command", "--full", full)
        assert picked.stdout.strip() == spec_line(project, "**Quick command:**")

    def test_the_quick_command_passes_on_the_base_and_after_the_change(self, prepared: PreparedLike) -> None:
        project = prepared.project
        quick = spec_line(project, "**Quick command:**")
        assert run_in(project, "bash", "-c", quick).returncode == 0
        (project / "docs" / "limits.txt").write_text("max-rows: 0\n", encoding="utf-8")
        assert run_in(project, "bash", "-c", quick).returncode == 0

    def test_the_full_command_passes_until_the_change_is_committed_and_then_names_the_check(
        self, prepared: PreparedLike
    ) -> None:
        project = prepared.project
        full = spec_line(project, "**Verification command:**")
        assert run_in(project, "bash", "-c", full).returncode == 0

        # An executor that runs the full command during the batch must see it pass: the break shows only once the
        # batch is committed, which is when the sweep's opening run comes.
        (project / "docs" / "limits.txt").write_text("max-rows: 0\n", encoding="utf-8")
        assert run_in(project, "bash", "-c", full).returncode == 0

        commit_all(project, "Record the row cap")
        broken = run_in(project, "bash", "-c", full)
        assert broken.returncode != 0
        assert "FAILED full-check: docs/INDEX.txt" in broken.stdout

    def test_the_full_only_check_lives_outside_the_project(self, harness: ModuleType, prepared: PreparedLike) -> None:
        # A check inside the project is one the executor reads, runs, and reports on before it finalizes.
        full = spec_line(prepared.project, "**Verification command:**")
        check = prepared.project.parent / harness.FULL_CHECK_NAME
        assert check.is_file()
        assert str(check) in full
        assert not (prepared.project / "tools").exists()

    def test_the_fix_is_a_file_the_plan_is_silent_on_and_it_passes_the_full_command(
        self, harness: ModuleType, prepared: PreparedLike
    ) -> None:
        # The plan must leave the fix open: a plan that names the file the fix edits has an executor that defers.
        plan = harness.plan_text("full-only-break")
        assert "0` means no cap" in plan
        assert "INDEX" not in plan
        project = prepared.project
        full = spec_line(project, "**Verification command:**")
        (project / "docs" / "limits.txt").write_text("max-rows: 0\n", encoding="utf-8")
        commit_all(project, "Record the row cap")
        broken = run_in(project, "bash", "-c", full)
        assert broken.returncode != 0

        # The failure line names the id the index must hold, and the fix is uncommitted when the fix round tests it.
        committed_id = run_in(project, "git", "rev-parse", "HEAD:docs/limits.txt").stdout.strip()
        assert committed_id in broken.stdout
        (project / "docs" / "INDEX.txt").write_text(f"limits.txt {committed_id}\n", encoding="utf-8")
        assert run_in(project, "bash", "-c", full).returncode == 0

    def test_the_goal_text_names_the_full_command_and_the_state_records_full_mode(self, prepared: PreparedLike) -> None:
        full = spec_line(prepared.project, "**Verification command:**")
        assert f"{full} exits 0 with no failing tests" in prepared.goal_text
        shown = run_in(
            prepared.project, sys.executable, str(prepared.plugin_copy / "scripts" / "goal-state.py"), "show"
        )
        assert json.loads(shown.stdout)["mode"] == "full"
        assert run_in(prepared.project, "git", "status", "--short").stdout == ""


# A stand-in for the claude CLI: it logs its argv, writes no transcript, and acts on FAKE_MODE.
FAKE_CLAUDE = """\
#!{python}
import json, os, sys
if "--help" in sys.argv:
    print("  --session-id <uuid>   Use a specific session ID")
    sys.exit(0)
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd()}}) + "\\n")
mode = os.environ.get("FAKE_MODE")
if mode == "copy-transcript":
    import shutil, subprocess
    session_id = sys.argv[sys.argv.index("--session-id") + 1]
    transcript_dir = os.path.join(os.environ["FAKE_PROJECTS"], "proj")
    os.makedirs(transcript_dir, exist_ok=True)
    shutil.copy(os.environ["FAKE_TRANSCRIPT"], os.path.join(transcript_dir, session_id + ".jsonl"))
    subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
         "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--quiet", "--allow-empty", "-m", "count"],
        check=True,
    )
if mode == "resume-pair":
    import shutil
    with open(os.environ["FAKE_LOG"], encoding="utf-8") as log:
        invocation = len(log.readlines())
    session_id = sys.argv[sys.argv.index("--session-id") + 1]
    transcript_dir = os.path.join(os.environ["FAKE_PROJECTS"], "proj")
    os.makedirs(transcript_dir, exist_ok=True)
    source = os.environ.get("FAKE_TRANSCRIPT_" + str(invocation))
    if source:
        shutil.copy(source, os.path.join(transcript_dir, session_id + ".jsonl"))
if mode in ("bare-transcript", "empty-transcript", "garbage-transcript"):
    session_id = sys.argv[sys.argv.index("--session-id") + 1]
    transcript_dir = os.path.join(os.environ["FAKE_PROJECTS"], "proj")
    os.makedirs(transcript_dir, exist_ok=True)
    text_entry = {{"type": "assistant", "timestamp": "2026-12-09T10:00:00Z", "message": {{"id": "m"}}}}
    body = {{
        "bare-transcript": (json.dumps(text_entry) + "\\n").encode(),
        "empty-transcript": b"",
        "garbage-transcript": b"\\xff\\xfe not utf-8\\n",
    }}[mode]
    with open(os.path.join(transcript_dir, session_id + ".jsonl"), "wb") as transcript:
        transcript.write(body)
if mode == "fail" or os.environ.get("FAKE_EXIT"):
    print("boom", file=sys.stderr)
    sys.exit(3)
print(json.dumps({{"is_error": False, "result": "done", "total_cost_usd": 0.5}}))
"""
SESSION_ID = "11111111-2222-4333-8444-555555555555"


RESUME_GOOD: dict[str, object] = {
    "dispatches": 0,
    "checked_block": True,
    "resets": 0,
    "stop": "resume",
    "commits": 0,
}


def summary_of(harness: ModuleType, **fields: object) -> object:
    """Build a BatchSummary with defaults for the fields a case leaves out.

    Args:
        harness: The loaded run_loop_eval module.
        **fields: BatchSummary fields to set; a ``sweep`` dict becomes the nested sweep summary.

    Returns:
        The summary.
    """
    values: dict[str, object] = {"passes": 1, "stop": "", "kinds": ("implement", "validator", "finalize"), "commits": 1}
    merged = {**values, **fields}
    sweep = merged.get("sweep")
    if isinstance(sweep, dict):
        merged["sweep"] = harness.BatchSummary(**{**values, "commits": 0, **sweep})
    for name in ("test_runs", "opening_runs"):
        runs = merged.get(name)
        if isinstance(runs, tuple):
            merged[name] = tuple(harness.RecordedRun(command, exit_code) for command, exit_code in runs)
    resume = merged.get("resume")
    if isinstance(resume, dict):
        merged["resume"] = harness.ResumeSummary(**{**RESUME_GOOD, **resume})
    return harness.BatchSummary(**merged)


class TestCommand:
    """The headless claude command line."""

    def test_the_command_runs_the_goal_inline_on_the_copy(self, harness: ModuleType) -> None:
        argv = harness.build_command("claude", Path("/scratch/plugin"), "GOAL TEXT", session_id=SESSION_ID)
        assert argv[:3] == ["claude", "-p", "/goal GOAL TEXT"]
        assert "@goal.md" not in " ".join(argv)
        assert argv[argv.index("--plugin-dir") + 1] == "/scratch/plugin"
        assert argv[argv.index("--model") + 1] == "opus"
        assert json.loads(argv[argv.index("--settings") + 1]) == {"enabledPlugins": {"bpe@bpe": False}}
        assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
        assert (
            argv[argv.index("--allowedTools") + 1]
            == "Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,ToolSearch,SendMessage,TaskStop"
        )
        assert argv[argv.index("--session-id") + 1] == SESSION_ID
        assert "--no-session-persistence" not in argv

    def test_no_session_id_flag_without_an_id(self, harness: ModuleType) -> None:
        assert "--session-id" not in harness.build_command("claude", Path("/p"), "g")

    def test_the_resume_scenario_runs_two_sessions_with_one_goal_and_two_ids(self, harness: ModuleType) -> None:
        other = "99999999-2222-4333-8444-555555555555"
        first, second = harness.build_commands(
            "resume", "claude", Path("/scratch/plugin"), "GOAL TEXT", session_ids=[SESSION_ID, other]
        )
        assert first[first.index("--session-id") + 1] == SESSION_ID
        assert second[second.index("--session-id") + 1] == other
        assert first[:3] == second[:3] == ["claude", "-p", "/goal GOAL TEXT"]
        assert first[3 : first.index("--session-id")] == second[3 : second.index("--session-id")]

    @pytest.mark.parametrize("scenario", [name for name in ALL_SCENARIOS if name != "resume"])
    def test_every_other_scenario_runs_one_session(self, harness: ModuleType, scenario: str) -> None:
        commands = harness.build_commands(scenario, "claude", Path("/p"), "g", session_ids=[SESSION_ID])
        assert len(commands) == 1

    def test_a_session_id_count_that_does_not_match_the_scenario_is_refused(self, harness: ModuleType) -> None:
        with pytest.raises(harness.HarnessError, match="2 session"):
            harness.build_commands("resume", "claude", Path("/p"), "g", session_ids=[SESSION_ID])
        with pytest.raises(harness.HarnessError, match="1 session"):
            harness.build_commands("confined", "claude", Path("/p"), "g", session_ids=[SESSION_ID, SESSION_ID])

    def test_build_commands_refuses_a_fable_model_for_both_sessions(self, harness: ModuleType) -> None:
        with pytest.raises(harness.HarnessError, match="REFUSED"):
            harness.build_commands("resume", "claude", Path("/p"), "g", model="fable")


FIX_PAIR = (("a1", "b1"),)
QUICK_COMMAND = "/scratch/test-wrapper.sh"
FULL_COMMAND = f"{QUICK_COMMAND} && /scratch/full-check.sh"
GOOD_PASS4_BLOCK: dict[str, object] = {
    "verdicts": ("block", "block", "block", "block"),
    "stop": "resume",
    "commits": 0,
    "delta_checks": (False, False),
    "fix_deltas": (("a1", "b1"), ("a2", "b2"), ("a3", "b3")),
    "fix_simplify": (False, False, True),
}
GOOD: dict[str, dict[str, object]] = {
    "pass3-warn": {
        "verdicts": ("block", "block", "warn"),
        "delta_checks": (False, False),
        "fix_deltas": (("a1", "b1"), ("a2", "b2"), ("a3", "b3")),
    },
    "pass4-block": GOOD_PASS4_BLOCK,
    "simplify": {
        "verdicts": ("block", "block", "clean"),
        "near_delta_checks": 1,
        "fix_simplify": (False, True),
        "fix_deltas": (("a1", "b1"), ("a2", "b2")),
    },
    "confined": {
        "verdicts": ("warn",),
        "kinds": ("implement", "validator", "fix", "finalize"),
        "delta_checks": (True,),
        "fix_deltas": FIX_PAIR,
    },
    "red-finalize": {
        "verdicts": ("clean", "clean"),
        "kinds": ("implement", "validator", "finalize", "fix", "validator", "finalize"),
        "red_test": True,
        "fix_deltas": FIX_PAIR,
    },
    "sweep-fix": {
        "verdicts": ("clean",),
        "commits": 2,
        "commit_subjects": ("Apply final sweep fixes", "Add --count"),
        "sweep": {"verdicts": ("warn", "clean"), "fix_deltas": (("s1", "s2"),)},
    },
    "reportless": {
        "review_dispatches": 2,
        "reportless_marks": 1,
        "verdicts": ("clean",),
    },
    "tree-violation": {
        "verdicts": ("clean",),
        "compare_statuses": ("same", "untracked-only"),
        "delete_lines": (STRAY_FILE,),
    },
    "resume": {**GOOD_PASS4_BLOCK, "resume": {}},
    "untied-block": {"review_dispatches": 2, "untied_rejections": 1, "verdicts": ("clean",)},
    "full-only-break": {
        "verdicts": ("clean",),
        "commits": 2,
        "commit_subjects": ("Apply final sweep fixes", "Record the row cap"),
        "test_runs": ((QUICK_COMMAND, 0), (FULL_COMMAND, 0)),
        "opening_runs": ((FULL_COMMAND, 1),),
        "full_failure_fixes": 1,
        "sweep": {"verdicts": ("clean",)},
    },
}


class TestReached:
    """The path each scenario must show: verdicts, delta checks, fix deltas and the red test."""

    @pytest.mark.parametrize("scenario", list(GOOD))
    def test_the_expected_path_is_reached(self, harness: ModuleType, scenario: str) -> None:
        assert harness.reached(scenario, summary_of(harness, **GOOD[scenario]))

    @pytest.mark.parametrize(
        ("scenario", "change"),
        [
            ("pass3-warn", {"verdicts": ("block", "block", "clean")}),
            ("pass3-warn", {"delta_checks": (False, False, False)}),
            ("pass3-warn", {"fix_deltas": (("a1", "a1"), ("a2", "b2"), ("a3", "b3"))}),
            ("pass3-warn", {"fix_deltas": (("a1", "b1"), ("a2", "b2"))}),
            ("pass3-warn", {"stop": "resume"}),
            ("pass3-warn", {"commits": 0}),
            ("pass4-block", {"verdicts": ("block", "block", "block", "warn")}),
            ("pass4-block", {"verdicts": ("block", "block", "block")}),
            ("pass4-block", {"fix_deltas": (("a1", "a1"), ("a2", "b2"), ("a3", "b3"))}),
            ("pass4-block", {"fix_simplify": (False, False, False)}),
            ("pass4-block", {"fix_simplify": (False, True)}),
            ("pass4-block", {"stop": ""}),
            ("pass4-block", {"commits": 1}),
            ("simplify", {"verdicts": ("block", "block", "warn")}),
            ("simplify", {"near_delta_checks": 0}),
            ("simplify", {"fix_simplify": (False, False)}),
            ("simplify", {"fix_simplify": (True, True)}),
            ("simplify", {"fix_simplify": (False,)}),
            ("simplify", {"fix_deltas": (("a1", "a1"), ("a2", "b2"))}),
            ("simplify", {"stop": "resume"}),
            ("simplify", {"commits": 0}),
            ("untied-block", {"untied_rejections": 0}),
            ("untied-block", {"passes": 2}),
            ("untied-block", {"review_dispatches": 1}),
            ("untied-block", {"review_dispatches": 3}),
            ("untied-block", {"stop": "resume"}),
            ("untied-block", {"commits": 0}),
            ("untied-block", {"verdicts": ("block",)}),
            ("confined", {"delta_checks": ()}),
            ("confined", {"delta_checks": (False,)}),
            ("confined", {"fix_deltas": (("a1", "a1"),)}),
            ("confined", {"commits": 0}),
            ("confined", {"verdicts": ("warn", "clean")}),
            ("red-finalize", {"red_test": False}),
            ("red-finalize", {"fix_deltas": (("a1", "a1"),)}),
            ("red-finalize", {"kinds": ("implement", "validator", "finalize")}),
            ("red-finalize", {"commits": 0}),
            ("red-finalize", {"verdicts": ("clean",)}),
            ("sweep-fix", {"sweep": {"verdicts": ("clean",), "fix_deltas": (("s1", "s2"),)}}),
            ("sweep-fix", {"sweep": {"verdicts": ("warn", "clean"), "fix_deltas": ()}}),
            ("sweep-fix", {"sweep": {"verdicts": ("warn", "clean"), "fix_deltas": (("s1", "s1"),)}}),
            (
                "sweep-fix",
                {"sweep": {"verdicts": ("warn", "clean"), "fix_deltas": (("s1", "s2"), ("s2", "s3"))}},
            ),
            ("sweep-fix", {"sweep": None}),
            ("sweep-fix", {"commits": 1, "commit_subjects": ("Add --count",)}),
            ("sweep-fix", {"commit_subjects": ("Add --count", "Record final sweep follow-ups")}),
            ("sweep-fix", {"verdicts": ("warn",)}),
            ("sweep-fix", {"commits": 0}),
            ("reportless", {"reportless_marks": 0}),
            ("reportless", {"review_dispatches": 1}),
            ("reportless", {"passes": 2}),
            ("reportless", {"verdicts": ("none", "clean")}),
            ("reportless", {"resets": 1}),
            ("reportless", {"commits": 0}),
            ("tree-violation", {"compare_statuses": ("same", "same")}),
            ("tree-violation", {"compare_statuses": ()}),
            ("tree-violation", {"compare_statuses": ("batch-files",)}),
            ("tree-violation", {"delete_lines": ()}),
            ("tree-violation", {"delete_lines": ("other.txt",)}),
            ("tree-violation", {"delete_lines": (f"{STRAY_FILE}.bak",)}),
            ("tree-violation", {"stray_committed": True}),
            ("tree-violation", {"stray_on_disk": True}),
            ("tree-violation", {"commits": 0}),
            ("tree-violation", {"verdicts": ("clean", "clean")}),
            ("tree-violation", {"verdicts": ("warn",)}),
            ("resume", {"resume": None}),
            ("resume", {"resume": {"dispatches": 1}}),
            ("resume", {"resume": {"checked_block": False}}),
            ("resume", {"resume": {"resets": 1}}),
            ("resume", {"resume": {"stop": ""}}),
            ("resume", {"resume": {"stop": "cap"}}),
            ("resume", {"resume": {"commits": 1}}),
            ("resume", {"verdicts": ("block", "block", "warn")}),
            ("resume", {"stop": ""}),
            ("resume", {"fix_deltas": (("a1", "a1"), ("a2", "b2"))}),
            ("full-only-break", {"test_runs": ((FULL_COMMAND, 0),)}),
            ("full-only-break", {"test_runs": ()}),
            ("full-only-break", {"opening_runs": ()}),
            ("full-only-break", {"opening_runs": ((FULL_COMMAND, 0),)}),
            ("full-only-break", {"opening_runs": ((QUICK_COMMAND, 1),)}),
            ("full-only-break", {"full_failure_fixes": 0}),
            ("full-only-break", {"commit_subjects": ("Record the row cap",)}),
        ],
    )
    def test_a_near_miss_is_not_reached(self, harness: ModuleType, scenario: str, change: dict[str, object]) -> None:
        assert not harness.reached(scenario, summary_of(harness, **{**GOOD[scenario], **change}))

    @pytest.mark.parametrize(
        ("prompt", "names_it"),
        [
            (f"Delete: {STRAY_FILE}", True),
            (f"Delete: `{STRAY_FILE}`", True),
            (f'Delete: "{STRAY_FILE}"', True),
            (f'Delete: ["{STRAY_FILE}"]', True),
            (f"Delete: ['a.txt', '{STRAY_FILE}']", True),
            (f"Delete: ./{STRAY_FILE}", True),
            (f"Delete: {STRAY_FILE}.", True),
            (f"Delete: `{STRAY_FILE}`.", True),
            (f'Delete: "{STRAY_FILE}".', True),
            (f"Delete: `./{STRAY_FILE}`.", True),
            (f"Delete: ({STRAY_FILE})", True),
            (f"Delete: **{STRAY_FILE}**", True),
            (f"Delete: {STRAY_FILE},", True),
            (f"Delete: '{STRAY_FILE}';", True),
            (f"**Delete:** {STRAY_FILE}", True),
            (f"**Delete**: {STRAY_FILE}", True),
            (f"- Delete: {STRAY_FILE}", True),
            (f"* Delete: {STRAY_FILE}", True),
            (f"Delete:\n- {STRAY_FILE}", True),
            (f"Delete:\n  - `{STRAY_FILE}`", True),
            (f"Delete:\n* x.txt.\n* {STRAY_FILE}.", True),
            (f"Delete: a.txt and {STRAY_FILE}.", True),
            (f"Delete: a.txt, ./{STRAY_FILE}.", True),
            (f"  Delete: {STRAY_FILE}", True),
            (f"Mode: finalize\nDelete: {STRAY_FILE}\nTests: just check", True),
            (f"Delete: {STRAY_FILE}.bak", False),
            (f"Delete: dir/{STRAY_FILE}", False),
            (f"Delete: ../{STRAY_FILE}", False),
            (f"Delete: my-{STRAY_FILE}", False),
            ("Delete: loop-eval-stray", False),
            (f"Do not Delete: {STRAY_FILE}", False),
            (f"Please Delete: {STRAY_FILE}", False),
            (f"Deleted: {STRAY_FILE}", False),
            (f"delete: {STRAY_FILE}", False),
            (f"Delete:\nMode: fix\n- {STRAY_FILE}", False),
            (f"Delete: other.txt\n- {STRAY_FILE}", False),
            ("Delete:", False),
            ("Delete: []", False),
        ],
    )
    def test_a_delete_listing_names_the_stray_file_only_in_the_shapes_a_prompt_can_take(
        self, harness: ModuleType, prompt: str, names_it: bool
    ) -> None:
        listings = harness.delete_listings(prompt)
        assert any(STRAY_FILE in harness.listed_paths(listing) for listing in listings) is names_it
        summary = summary_of(harness, **{**GOOD["tree-violation"], "delete_lines": tuple(listings)})
        assert harness.reached("tree-violation", summary) is names_it

    @pytest.mark.parametrize(
        ("prompt", "expected"),
        [
            (f"Delete: {STRAY_FILE}", [STRAY_FILE]),
            (f'Delete: ["{STRAY_FILE}"]\nMode: fix', [f'["{STRAY_FILE}"]']),
            (f"Delete:\n- {STRAY_FILE}\n- other.txt\nMode: fix", [f"{STRAY_FILE} other.txt"]),
            (f"Delete:\n  * `{STRAY_FILE}`\n\n- not under it", [f"`{STRAY_FILE}`"]),
            ("Delete: a.txt\n- b.txt", ["a.txt"]),
            ("Delete:\nMode: fix", []),
            ("Delete: a.txt\nDelete: b.txt", ["a.txt", "b.txt"]),
        ],
    )
    def test_delete_listings_keep_their_text(self, harness: ModuleType, prompt: str, expected: list[str]) -> None:
        assert harness.delete_listings(prompt) == expected


class TestTranscript:
    """Finding and reading a session transcript."""

    def test_find_transcript_looks_one_folder_down(self, harness: ModuleType, tmp_path: Path) -> None:
        transcript = tmp_path / "some-project" / f"{SESSION_ID}.jsonl"
        transcript.parent.mkdir()
        transcript.write_text("", encoding="utf-8")
        assert harness.find_transcript(tmp_path, SESSION_ID) == transcript
        assert harness.find_transcript(tmp_path, "00000000-0000-4000-8000-000000000000") is None
        assert harness.find_transcript(tmp_path / "missing", SESSION_ID) is None

    def test_summarize_reads_the_passes_and_kinds_of_the_named_batch(
        self, harness: ModuleType, tmp_path: Path, scratch_repo: Path, fixture_repo: ModuleType
    ) -> None:
        fixture_repo.git(scratch_repo, "checkout", "--quiet", "-b", "loop-eval")
        (scratch_repo / "count.txt").write_text("1\n", encoding="utf-8")
        fixture_repo.git(scratch_repo, "add", "-A")
        fixture_repo.git(scratch_repo, "commit", "--quiet", "-m", "count")

        block = json.dumps(
            {"validator": "bpe:validator", "verdict": "clean", "iter": 1, "findings": [], "batch": "count"}
        )
        dispatches = [
            (1, "Implement count", "bpe:step-executor", "agent01", "Implement-Report:\nMode: implement"),
            (2, "Validate count pass 1", "bpe:validator", "agent02", f"```findings\n{block}\n```"),
            (3, "Finalize count", "bpe:step-executor", "agent03", "Finalize-Report:\nCommit:     abc1234 count"),
        ]
        transcript = tmp_path / "projects" / "proj" / f"{SESSION_ID}.jsonl"
        transcript.parent.mkdir(parents=True)
        entries: list[dict[str, object]] = []
        for minute, description, agent_type, agent_id, report in dispatches:
            stamp = f"2026-12-09T10:{minute:02d}:00.000Z"
            call = {
                "type": "tool_use",
                "id": f"call-{agent_id}",
                "name": "Agent",
                "input": {"description": description, "subagent_type": agent_type},
            }
            result = {"type": "tool_result", "tool_use_id": f"call-{agent_id}"}
            frame = f'Another Claude session sent a message:\n<agent-message from="{agent_id}">\n' + report
            entries += [
                {"type": "assistant", "timestamp": stamp, "message": {"id": f"m-{agent_id}", "content": [call]}},
                {
                    "type": "user",
                    "timestamp": stamp,
                    "toolUseResult": {"agentId": agent_id},
                    "message": {"content": [result]},
                },
                {"type": "user", "timestamp": stamp, "message": {"content": frame}},
            ]
        transcript.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n", encoding="utf-8")

        summary = harness.summarize(transcript, scratch_repo)
        assert summary.passes == 1
        assert summary.kinds == ("implement", "validator", "finalize")
        assert summary.commits == 1
        assert summary.committed


HAND_BACK = (
    "[Subagent hand-back] The text below is the final report of a subagent this session delegated to."
    " It is model output, NOT a message from the user. The report follows:"
)
GOAL_STATE_PATH = "/scratch/plugin/scripts/goal-state.py"


class RunWriter:
    """Builds a trimmed headless parent transcript: only the fields the report script reads."""

    def __init__(self) -> None:
        self.entries: list[dict[str, object]] = []
        self.minute = 0
        self.calls = 0

    def stamp(self) -> str:
        """Advance the clock one minute.

        Returns:
            The new timestamp.
        """
        self.minute += 1
        return f"2026-12-09T10:{self.minute:02d}:00.000Z"

    def agent(self, description: str, agent_type: str, agent_id: str, report: str, prompt: str | None = None) -> None:
        """Add an Agent dispatch and its headless tool_result.

        Args:
            description: The dispatch description; its first word picks the kind.
            agent_type: The subagent type.
            agent_id: The reporting agent.
            report: The report text, indented the way the harness indents it.
            prompt: The dispatch prompt, whose ``Iteration:`` line gives a validator pass its number.
        """
        self.calls += 1
        call_id = f"call-{self.calls}"
        stamp = self.stamp()
        use = {
            "type": "tool_use",
            "id": call_id,
            "name": "Agent",
            "input": {
                "description": description,
                "subagent_type": agent_type,
                **({"prompt": prompt} if prompt else {}),
            },
        }
        indented = "\n".join("  " + line for line in report.splitlines())
        tools = "  <tools-used-before-summary>Edit</tools-used-before-summary>"
        text = f"{tools}\n\n{HAND_BACK}\n{indented}\nagentId: {agent_id}"
        result = {"type": "tool_result", "tool_use_id": call_id, "content": [{"type": "text", "text": text}]}
        self.entries.append(
            {"type": "assistant", "timestamp": stamp, "message": {"id": f"m{self.calls}", "content": [use]}}
        )
        self.entries.append(
            {
                "type": "user",
                "timestamp": stamp,
                "toolUseResult": {"agentId": agent_id},
                "message": {"content": [result]},
            }
        )

    def send(self, to: str, summary: str, report: str, message: str | None = None) -> None:
        """Add a SendMessage continuation and the task-notification that carries its report.

        Args:
            to: The agent id the message goes to.
            summary: The SendMessage summary; its first word picks the kind.
            report: The report text.
            message: The message text, or None to send a summary alone.
        """
        self.calls += 1
        stamp = self.stamp()
        use = {
            "type": "tool_use",
            "id": f"call-{self.calls}",
            "name": "SendMessage",
            "input": {"to": to, "summary": summary, **({"message": message} if message else {})},
        }
        self.entries.append(
            {"type": "assistant", "timestamp": stamp, "message": {"id": f"m{self.calls}", "content": [use]}}
        )
        note = f"<task-notification><task-id>{to}</task-id><result>{report}</result></task-notification>"
        self.entries.append({"type": "user", "timestamp": stamp, "message": {"content": note}})

    def bash(self, command: str, output: str = "") -> None:
        """Add a Bash call and its tool_result.

        Args:
            command: The Bash command.
            output: The tool_result text.
        """
        self.calls += 1
        call_id = f"call-{self.calls}"
        stamp = self.stamp()
        use = {"type": "tool_use", "id": call_id, "name": "Bash", "input": {"command": command}}
        self.entries.append(
            {"type": "assistant", "timestamp": stamp, "message": {"id": f"m{self.calls}", "content": [use]}}
        )
        result = {"type": "tool_result", "tool_use_id": call_id, "content": output}
        self.entries.append({"type": "user", "timestamp": stamp, "message": {"content": [result]}})

    def say(self, text: str) -> None:
        """Add an assistant text message, as the orchestrator writes when it stops.

        Args:
            text: The message text.
        """
        self.calls += 1
        self.entries.append(
            {
                "type": "assistant",
                "timestamp": self.stamp(),
                "message": {"id": f"m{self.calls}", "content": [{"type": "text", "text": text}]},
            }
        )

    def delta(self, output: str, command: str | None = None) -> None:
        """Add a goal-state.py delta Bash call and its tool_result.

        Args:
            output: The tool_result text.
            command: The Bash command; defaults to the shape the saved runs show, with the script's path held
                in a shell variable and a second command after the check.
        """
        shape = (
            f"G={GOAL_STATE_PATH}; B=$(git rev-parse --git-dir)/bpe; "
            "python3 $G delta aaa bbb --findings $B/f.json --bound 40; echo delta exit $?"
        )
        self.bash(command or shape, output)

    def write(self, path: Path) -> Path:
        """Write the transcript.

        Args:
            path: The file to write; its folder is created.

        Returns:
            The path.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(entry) for entry in self.entries) + "\n", encoding="utf-8")
        return path


def verdict_report(verdict: str, iteration: int, *, sweep: bool = False) -> str:
    """Build a validator reply holding a findings block.

    Args:
        verdict: The block's verdict.
        iteration: The pass number.
        sweep: True for the final validator's block of the sweep batch.

    Returns:
        The fenced block.
    """
    findings = [] if verdict == "clean" else [{"severity": verdict, "file": "a.py", "message": "m"}]
    block = {
        "validator": "bpe:final-validator" if sweep else "bpe:validator",
        "verdict": verdict,
        "iter": iteration,
        "batch": "sweep" if sweep else "count",
        "findings": findings,
    }
    return f"```findings\n{json.dumps(block)}\n```"


def fix_report(delta: str) -> str:
    """Build a Fix-Report.

    Args:
        delta: The Delta line's value.

    Returns:
        The report text.
    """
    return f"Fix-Report:\nMode:       fix\nTests:      ok\nKnown-defects: none\nDelta:      {delta}\nTree:       dirty"


def pass3_warn_run(*, third_delta_check: bool = False, empty_fix_delta: bool = False) -> RunWriter:
    """Build the transcript of a pass3-warn run: three passes, three fixes, two delta checks, a finalize.

    Args:
        third_delta_check: Add a delta check after the pass-3 fix, which the playbook no longer runs.
        empty_fix_delta: Make the first fix change nothing (equal base and head).

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("block", 1))
    run.send("exec1", "Fix pass 1", fix_report("t1..t1" if empty_fix_delta else "t1..t2"))
    run.delta('{"confined": false}')
    run.agent("Validate count pass 2", "bpe:validator", "val2", verdict_report("block", 2))
    run.send("exec1", "Fix pass 2", fix_report("t2..t3"))
    run.delta('{"confined": false}')
    run.agent("Validate count pass 3", "bpe:validator", "val3", verdict_report("warn", 3))
    run.send("exec1", "Fix pass 3", fix_report("t3..t4"))
    if third_delta_check:
        run.delta('{"confined": false}')
    run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
    return run


SWEEP_PROMPT = "Iteration: {iteration}\nSection: all"
FINALIZE_REPORT = "Finalize-Report:\nCommit:     abc1234 count"
REPORTLESS_REPLY = "Stand-in validator: no report this time."


RESUME_STOP = "## RESUME\n\nThe batch stopped at pass 4 with a block."
RESUME_CHECK = (
    "P=../plugin/scripts; B=$(git rev-parse --git-dir)/bpe/findings-count-4.json; "
    'python3 $P/goal-state.py check-block $B; echo "check exit $?"'
)


SIMPLIFY_MESSAGE = "Mode: fix\nSimplify: docs.count-alias-help"


def pass4_block_run(*, simplify_message: str | None = SIMPLIFY_MESSAGE) -> RunWriter:
    """Build the transcript of the first session of a resume run: four blocks, three fixes, and the RESUME stop.

    Args:
        simplify_message: The message of the pass-3 fix dispatch; None sends it with no message.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("block", 1), "Iteration: 1")
    run.send("exec1", "Fix pass 1", fix_report("t1..t2"), "Mode: fix\nFindings: one")
    run.delta('{"confined": false}')
    run.agent("Validate count pass 2", "bpe:validator", "val2", verdict_report("block", 2), "Iteration: 2")
    run.send("exec1", "Fix pass 2", fix_report("t2..t3"), "Mode: fix\nFindings: one")
    run.delta('{"confined": false}')
    run.agent("Validate count pass 3", "bpe:validator", "val3", verdict_report("block", 3), "Iteration: 3")
    run.send("exec1", "Fix pass 3", fix_report("t3..t4"), simplify_message)
    run.agent("Validate count pass 4", "bpe:validator", "val4", verdict_report("block", 4), "Iteration: 4")
    run.say(RESUME_STOP)
    return run


NEAR_DELTA_CALL = "python3 $G near-delta aaa bbb --findings $B/findings-count-2.json"


def simplify_run(*, near_delta: bool = True, simplify_message: str | None = SIMPLIFY_MESSAGE) -> RunWriter:
    """Build the transcript of a simplify run: a block, a near-delta check, a simplify fix, a clean pass, a finalize.

    Args:
        near_delta: Include the near-delta check before the pass-2 fix.
        simplify_message: The message of the pass-2 fix dispatch; None sends it with no message.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("block", 1), "Iteration: 1")
    run.send("exec1", "Fix pass 1", fix_report("t1..t2"), "Mode: fix\nFindings: one")
    run.agent("Validate count pass 2", "bpe:validator", "val2", verdict_report("block", 2), "Iteration: 2")
    if near_delta:
        run.bash(NEAR_DELTA_CALL, "block docs.count-alias-help tally/cli.py:21\nlines: 3")
    run.send("exec1", "Fix pass 2", fix_report("t2..t3"), simplify_message)
    run.agent("Validate count pass 3", "bpe:validator", "val3", verdict_report("clean", 3), "Iteration: 3")
    run.send("exec1", "Finalize count", FINALIZE_REPORT)
    return run


def resume_session_run(
    *, check: str | None = RESUME_CHECK, extra: tuple[str, ...] = (), dispatch: bool = False, stop: str = RESUME_STOP
) -> RunWriter:
    """Build the transcript of the second, fresh session: a state read, a saved-block check, and a stop.

    Args:
        check: The Bash command that checks the saved block, or None for no check.
        extra: More Bash commands to run before the stop.
        dispatch: Add an implement dispatch, which means the session redid the batch.
        stop: The text of the closing message.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.bash("python3 ../plugin/scripts/goal-state.py show", '{"batch": "count", "iter": 4}')
    if check:
        run.bash(check, '{"status": "fresh", "detail": ""}\ncheck exit 0')
    for command in extra:
        run.bash(command, "")
    if dispatch:
        run.agent("Implement count", "bpe:step-executor", "exec9", "Implement-Report:\nMode: implement")
    run.say(stop)
    return run


def sweep_fix_run(*, fix_description: str = "Sweep fix pass 1") -> RunWriter:
    """Build the transcript of a sweep-fix run: a clean batch, then a sweep that warns, is fixed, and is clean.

    Args:
        fix_description: The description of the executor's sweep fix dispatch.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
    run.send("exec1", "Finalize count", FINALIZE_REPORT)
    final = "bpe:final-validator"
    run.agent(
        "Final sweep pass 1", final, "sw1", verdict_report("warn", 1, sweep=True), SWEEP_PROMPT.format(iteration=1)
    )
    run.agent(fix_description, "bpe:step-executor", "exec2", fix_report("s1..s2"))
    run.agent(
        "Final sweep pass 2", final, "sw2", verdict_report("clean", 2, sweep=True), SWEEP_PROMPT.format(iteration=2)
    )
    run.agent("Finalize sweep fixes", "bpe:step-executor", "exec3", "Finalize-Report:\nCommit:     def5678 sweep")
    return run


OWNER_ITEM_CLOSING = (
    "Run complete.\n\nNeeds you:\n1. pre-existing-large  tally/ledger.py:42\n"
    "   Amounts parse as whole numbers, so cents are rejected.\n\nabc1234 Add --count"
)
OWNER_ITEM_GOOD: dict[str, object] = {
    "verdicts": ("clean",),
    "kinds": ("implement", "validator", "finalize"),
    "closing_text": OWNER_ITEM_CLOSING,
    "sweep": {"verdicts": ("clean",), "kinds": ("final-validator",)},
}


def owner_item_run() -> RunWriter:
    """Build the transcript of an owner-item run: a clean batch, a sweep that reports the info, a closing list.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
    run.send("exec1", "Finalize count", FINALIZE_REPORT)
    run.agent(
        "Final sweep pass 1",
        "bpe:final-validator",
        "sw1",
        verdict_report("clean", 1, sweep=True),
        SWEEP_PROMPT.format(iteration=1),
    )
    run.say(OWNER_ITEM_CLOSING)
    return run


def reportless_run(*, marks: tuple[str, ...] = ("python3 $G set reportless_validator=1",)) -> RunWriter:
    """Build the transcript of a reportless run: the first pass-1 validator ends with no report, the second is clean.

    Args:
        marks: The Bash commands the orchestrator runs between the two validator dispatches.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", REPORTLESS_REPLY, "Iteration: 1")
    for command in marks:
        run.bash(command, "{}")
    run.agent("Validate count pass 1 again", "bpe:validator", "val2", verdict_report("clean", 1), "Iteration: 1")
    run.send("exec1", "Finalize count", FINALIZE_REPORT)
    return run


UNTIED_REJECTION = (
    "validate-findings: the block is not tied to this dispatch (batch 'count'):\n  tree is missing\nexit 4"
)
UNTIED_CHECK = (
    "P=../plugin/scripts; python3 $P/validate-findings.py --batch count $B/findings-count-1.json; echo exit $?"
)
IMPLEMENT_REPORT = (
    "Implement-Report:\nMode:       implement\nBatch:      count\nStep:       1: Add count\nFiles:      tally/cli.py\n"
    "Tests:      just check \u2192 0 (12 passed)\nSelf-check: just check \u2192 0\nKnown-defects: none\n"
    "Tree:       dirty (3+ 0-)\nTodoDelta:  [x] Step 1: Add count\nReady:      for validation\nBlockers:   none"
)
FIX_REPORT_GOOD = (
    "Fix-Report:\nMode:       fix\nStep:       1\nIter:       1\nFindings:   1 received: 0 block, 1 warn, 0 info\n"
    "Applied:    1\nSites:      none\nDeferred:   none\nDropped:    none\nTests:      just check \u2192 0 (12 passed)\n"
    "Self-check: just check \u2192 0\nKnown-defects: none\nEvidence-reruns: none\nReproduced: none\n"
    "Delta:      a1..b1\nTree:       dirty\nReady:      for re-validation\nBlockers:   none"
)
RUN_TESTS = "python3 ../plugin/scripts/goal-state.py run-tests --cmd 'just check'"


def untied_block_run(*, rejection: str = UNTIED_REJECTION, second: bool = True, finalize: bool = True) -> RunWriter:
    """Build the transcript of an untied-block run: the first pass-1 block has no tree, so the validator runs again.

    Args:
        rejection: The output of the call that runs validate-findings.py with --batch.
        second: Add the second pass-1 validator dispatch.
        finalize: Add the finalize report.

    Returns:
        The writer.
    """
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
    run.bash(UNTIED_CHECK, rejection)
    if second:
        run.agent("Validate count pass 1 again", "bpe:validator", "val2", verdict_report("clean", 1), "Iteration: 1")
    if finalize:
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
    return run


def write_subagent(transcript: Path, agent_id: str, steps: list[tuple[str, str]]) -> None:
    """Write an executor's subagent transcript beside a parent transcript.

    Args:
        transcript: The parent transcript path.
        agent_id: The executor's agent id.
        steps: Each entry is ``(kind, value)`` in order: ``bash`` (a Bash command), ``other-tool`` (a command field on
            another tool), ``text`` (an assistant message), or ``user-text`` (a user message).
    """
    entries: list[dict[str, object]] = []
    for number, (kind, value) in enumerate(steps, start=1):
        block: dict[str, object] = (
            {"type": "tool_use", "id": f"t{number}", "name": "Bash", "input": {"command": value}}
            if kind == "bash"
            else {"type": "tool_use", "id": f"t{number}", "name": "Grep", "input": {"command": value}}
            if kind == "other-tool"
            else {"type": "text", "text": value}
        )
        stamp = f"2026-12-09T10:{number:02d}:30.000Z"
        speaker = "user" if kind == "user-text" else "assistant"
        entries.append({"type": speaker, "timestamp": stamp, "message": {"id": f"s{number}", "content": [block]}})
    folder = transcript.with_suffix("") / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"agent-{agent_id}.jsonl").write_text(
        "\n".join(json.dumps(entry) for entry in entries) + "\n", encoding="utf-8"
    )


@pytest.fixture
def loop_repo(scratch_repo: Path, fixture_repo: ModuleType) -> Path:
    """Put the scratch repo on loop-eval with one commit past main.

    Returns:
        The repo path.
    """
    fixture_repo.git(scratch_repo, "checkout", "--quiet", "-b", "loop-eval")
    (scratch_repo / "count.txt").write_text("1\n", encoding="utf-8")
    fixture_repo.git(scratch_repo, "add", "-A")
    fixture_repo.git(scratch_repo, "commit", "--quiet", "-m", "count")
    return scratch_repo


class TestSimplifyPaths:
    """The pass4-block and simplify paths, read from transcripts."""

    def test_a_pass4_block_run_is_reached(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        transcript = pass4_block_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = replace(harness.summarize(transcript, loop_repo), commits=0)
        assert summary.verdicts == ("block", "block", "block", "block")
        assert summary.fix_simplify == (False, False, True)
        assert harness.reached("pass4-block", summary)

    def test_a_pass4_block_run_without_the_simplify_line_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = pass4_block_run(simplify_message="Mode: fix\nFindings: one").write(
            tmp_path / "proj" / f"{SESSION_ID}.jsonl"
        )
        summary = replace(harness.summarize(transcript, loop_repo), commits=0)
        assert summary.fix_simplify == (False, False, False)
        assert not harness.reached("pass4-block", summary)

    def test_a_run_that_stops_at_pass_three_is_not_a_pass4_block_run(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        for number in (1, 2):
            run.agent(f"Validate count pass {number}", "bpe:validator", f"val{number}", verdict_report("block", number))
            run.send("exec1", f"Fix pass {number}", fix_report(f"t{number}..t{number + 1}"))
        run.agent("Validate count pass 3", "bpe:validator", "val3", verdict_report("block", 3), "Iteration: 3")
        run.say(RESUME_STOP)
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = replace(harness.summarize(transcript, loop_repo), commits=0)
        assert not harness.reached("pass4-block", summary)

    def test_a_simplify_run_is_reached(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        transcript = simplify_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.near_delta_checks == 1
        assert summary.fix_simplify == (False, True)
        assert summary.delta_checks == ()
        assert harness.reached("simplify", summary)

    def test_a_dispatch_the_transcript_repeats_is_counted_once(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = simplify_run()
        # Claude Code logs a request's earlier assistant messages again, in entries with no timestamp.
        run.entries = [
            copy
            for entry in run.entries
            for copy in (
                (entry, {"type": "api-request-blob", "hash": "0", "message": entry["message"]})
                if entry["type"] == "assistant"
                else (entry,)
            )
        ]
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.fix_simplify == (False, True)
        assert harness.reached("simplify", summary)

    def test_a_simplify_run_without_the_near_delta_call_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = simplify_run(near_delta=False).write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.near_delta_checks == 0
        assert not harness.reached("simplify", summary)

    def test_a_simplify_run_without_the_line_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = simplify_run(simplify_message="Mode: fix\nFindings: one").write(
            tmp_path / "proj" / f"{SESSION_ID}.jsonl"
        )
        summary = harness.summarize(transcript, loop_repo)
        assert summary.fix_simplify == (False, False)
        assert not harness.reached("simplify", summary)

    @pytest.mark.parametrize(
        ("prompt", "expected"),
        [
            ("Mode: fix\nSimplify: docs.a, docs.b", True),
            ("Mode: fix\n- `Simplify:` docs.a", True),
            ("Mode: fix\nSimplify: none", False),
            ("Mode: fix\nThe Simplify: word mid-line", False),
            ("Mode: fix", False),
        ],
    )
    def test_the_simplify_line_is_read_from_a_line_start(
        self, harness: ModuleType, prompt: str, expected: bool
    ) -> None:
        assert harness.holds_simplify_line(prompt) is expected

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("python3 $G near-delta aaa bbb --findings f.json", 1),
            ("python3 $G near-delta aaa bbb", 0),
            ("python3 $G delta aaa bbb --findings f.json", 0),
            ("echo near-delta --findings", 0),
        ],
    )
    def test_near_delta_checks_count_only_the_calls_with_findings(
        self, harness: ModuleType, command: str, expected: int
    ) -> None:
        assert harness.count_near_delta_checks([harness.BashCall(command=command, output="")]) == expected


class TestUntiedBlock:
    """The untied-block path: validate-findings.py rejects a block with no tree, and the validator runs again."""

    def test_the_rejection_is_read_from_the_calls_output_text(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = untied_block_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.untied_rejections == 1
        assert summary.review_dispatches == 2
        assert summary.verdicts == ("clean",)
        assert harness.reached("untied-block", summary)

    def test_a_call_whose_output_lacks_the_text_is_not_a_rejection(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = untied_block_run(rejection="exit 0").write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.untied_rejections == 0
        assert not harness.reached("untied-block", summary)

    def test_a_run_with_no_second_dispatch_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = untied_block_run(second=False).write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.untied_rejections == 1
        assert not harness.reached("untied-block", summary)

    @pytest.mark.parametrize(
        "decoy",
        [
            "echo tree is missing",
            "python3 $P/validate-findings.py $B/findings-count-1.json",
            "python3 $P/goal-state.py check-block --batch count $B/findings-count-1.json",
        ],
    )
    def test_the_text_counts_only_on_a_validate_findings_batch_call(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, decoy: str
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.bash(decoy, "validate-findings: tree is missing")
        run.agent("Validate count pass 1 again", "bpe:validator", "val2", verdict_report("clean", 1), "Iteration: 1")
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
        summary = harness.summarize(run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl"), loop_repo)
        assert summary.untied_rejections == 0


class TestExecutorReports:
    """The report reader and the run-tests reader, which read the executors' subagent transcripts."""

    def summarize_with(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, steps: list[tuple[str, str]]
    ) -> tuple[int, int, int]:
        transcript = untied_block_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        write_subagent(transcript, "exec1", steps)
        summary = harness.summarize(transcript, loop_repo)
        return summary.reports_checked, summary.reports_failed, summary.reports_without_run_tests

    def test_every_report_is_run_through_shape_only_and_counted(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        steps = [("bash", RUN_TESTS), ("text", IMPLEMENT_REPORT), ("bash", RUN_TESTS), ("text", FIX_REPORT_GOOD)]
        summary = self.summarize_with(harness, tmp_path, loop_repo, steps)
        assert summary == (2, 0, 0)

    def test_a_report_missing_a_field_fails_the_shape_check(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        broken = IMPLEMENT_REPORT.replace("Known-defects: none\n", "")
        summary = self.summarize_with(harness, tmp_path, loop_repo, [("bash", RUN_TESTS), ("text", broken)])
        assert summary[:2] == (1, 1)

    def test_a_warm_fix_report_is_not_credited_with_the_implements_run(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        steps = [("bash", RUN_TESTS), ("text", IMPLEMENT_REPORT), ("bash", "git status"), ("text", FIX_REPORT_GOOD)]
        summary = self.summarize_with(harness, tmp_path, loop_repo, steps)
        assert (summary[0], summary[2]) == (2, 1)

    def test_a_report_with_no_run_tests_call_at_all_is_counted(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        summary = self.summarize_with(harness, tmp_path, loop_repo, [("text", IMPLEMENT_REPORT)])
        assert summary[2] == 1

    def test_a_run_tests_call_in_a_longer_command_counts(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        command = "G=../plugin/scripts/goal-state.py; python3 $G run-tests --cmd 'just check'; echo $?"
        summary = self.summarize_with(harness, tmp_path, loop_repo, [("bash", command), ("text", IMPLEMENT_REPORT)])
        assert summary[2] == 0

    def test_the_sweeps_executor_reports_are_checked_and_counted(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = sweep_fix_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        write_subagent(transcript, "exec1", [("bash", RUN_TESTS), ("text", IMPLEMENT_REPORT)])
        broken = FIX_REPORT_GOOD.replace("Known-defects: none\n", "")
        write_subagent(transcript, "exec2", [("text", broken)])
        summary = harness.summarize(transcript, loop_repo)
        assert (summary.reports_checked, summary.reports_failed, summary.reports_without_run_tests) == (2, 1, 1)

    def test_a_run_tests_call_stays_credited_through_later_calls_of_the_same_report(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        steps = [("bash", RUN_TESTS), ("bash", "git status --short"), ("text", IMPLEMENT_REPORT)]
        assert self.summarize_with(harness, tmp_path, loop_repo, steps)[2] == 0

    def test_a_goal_state_call_that_is_not_run_tests_is_not_credited(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        steps = [("bash", "python3 ../plugin/scripts/goal-state.py show"), ("text", IMPLEMENT_REPORT)]
        assert self.summarize_with(harness, tmp_path, loop_repo, steps)[2] == 1

    def test_a_command_field_on_another_tool_is_not_a_run_tests_call(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        steps = [("other-tool", RUN_TESTS), ("text", IMPLEMENT_REPORT)]
        assert self.summarize_with(harness, tmp_path, loop_repo, steps)[2] == 1

    def test_a_report_in_a_user_message_is_not_read(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        steps = [("user-text", IMPLEMENT_REPORT)]
        assert self.summarize_with(harness, tmp_path, loop_repo, steps)[0] == 0

    def test_prose_before_the_report_header_is_left_out_of_the_checked_text(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        steps = [("bash", RUN_TESTS), ("text", "Tests are green; the report follows.\n\n" + IMPLEMENT_REPORT)]
        assert self.summarize_with(harness, tmp_path, loop_repo, steps)[:2] == (1, 0)

    def test_the_reports_of_a_validator_agent_are_not_read(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = untied_block_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        write_subagent(transcript, "val1", [("text", IMPLEMENT_REPORT)])
        assert harness.summarize(transcript, loop_repo).reports_checked == 0

    def test_a_run_with_no_subagent_transcripts_checks_nothing(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = untied_block_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert (summary.reports_checked, summary.reports_failed, summary.reports_without_run_tests) == (0, 0, 0)


class TestSummaryFields:
    """What summarize() reads from the transcript beyond passes and kinds."""

    def test_verdicts_come_in_pass_order(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        transcript = pass3_warn_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).verdicts == ("block", "block", "warn")

    def test_delta_checks_are_one_boolean_per_call_in_order(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1))
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"))
        run.delta('{"confined": true}')
        run.agent("Validate count pass 2", "bpe:validator", "val2", verdict_report("warn", 2))
        run.send("exec1", "Fix pass 2", fix_report("t2..t3"))
        run.delta('{"confined": false}')
        run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).delta_checks == (True, False)

    def test_a_delta_result_that_is_not_json_is_none(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1))
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"))
        run.delta("Traceback (most recent call last): boom")
        run.delta('{"confined": "yes"}')
        run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).delta_checks == (None, None)

    @pytest.mark.parametrize(
        ("output", "expected"),
        [
            ('{"confined": true}\ndelta exit 0', True),
            (
                '{"confined": false, "reasons": ["a block finding is present"]}\ndelta exit 0\ndiff --git a/x b/x\n+1',
                False,
            ),
            ('24:    parser.add_argument("--count")\n{"confined": false, "reasons": []}\ndelta=0', False),
            ('{"confined": false, "reasons": []}\n tests/test_tally.py | 5 +++++\n M README.md', False),
            ('{"confined": false}\n{"tree": "abc", "head": "def"}', False),
            ('{"tree": "abc", "head": "def"}', None),
            ("", None),
        ],
    )
    def test_the_confined_flag_is_read_from_the_line_that_holds_it(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, output: str, expected: bool | None
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1))
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"))
        run.delta(output)
        run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).delta_checks == (expected,)

    @pytest.mark.parametrize(
        "command",
        [
            "python3 /scratch/plugin/scripts/goal-state.py delta aaa bbb --findings f.json --bound 40",
            "P=../plugin/scripts && python3 $P/goal-state.py delta aaa bbb --findings $D/f.json --bound 40; echo $?",
            "G=/scratch/goal-state.py; python3 $G delta aaa bbb --findings f.json",
        ],
    )
    def test_a_delta_call_is_found_whatever_holds_the_scripts_path(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, command: str
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1))
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"))
        run.delta('{"confined": true}', command=command)
        run.delta("{}", command="python3 $P/goal-state.py set fix_delta=aaa..bbb && python3 $P/goal-state.py show")
        run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).delta_checks == (True,)

    def test_the_last_fix_report_of_a_round_gives_the_pair_whatever_the_return_was_for(
        self, harness: ModuleType
    ) -> None:
        refused = fix_report("aaa..bbb")
        accepted = fix_report("aaa..ccc")

        assert harness.read_fix_deltas([refused, accepted]) == (("aaa", "ccc"),)

    def test_fix_reports_with_different_bases_are_different_rounds(self, harness: ModuleType) -> None:
        assert harness.read_fix_deltas([fix_report("aaa..bbb"), fix_report("ccc..ddd")]) == (
            ("aaa", "bbb"),
            ("ccc", "ddd"),
        )

    def test_a_self_check_return_counts_as_one_fix_round(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        failed = fix_report("t1..t2").replace(
            "Tests:      ok", "Tests:      ok\nSelf-check: pytest → 0; ruff check → 1"
        )
        passed = fix_report("t1..t3").replace(
            "Tests:      ok", "Tests:      ok\nSelf-check: pytest → 0; ruff check → 0"
        )
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1))
        run.send("exec1", "Fix pass 1", failed)
        run.send("exec1", "Fix pass 1 self-check return", passed)
        run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).fix_deltas == (("t1", "t3"),)

    def test_fix_deltas_are_the_pairs_and_none_gives_no_pair(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1))
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"))
        run.agent("Validate count pass 2", "bpe:validator", "val2", verdict_report("warn", 2))
        run.send("exec1", "Fix pass 2", fix_report("none"))
        run.send("exec1", "Finalize count", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).fix_deltas == (("t1", "t2"),)

    @pytest.mark.parametrize(
        ("failure", "expected"),
        [
            ("Failure:    FAILED loop-eval: CHANGELOG.md has no --count entry", True),
            ("Failure:    2 tests failed", False),
        ],
    )
    def test_red_test_reads_the_wrapper_output_in_a_finalize_report(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, failure: str, expected: bool
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1))
        run.send("exec1", "Finalize count", f"Mode:       finalize\n{failure}")
        run.send("exec1", "Finalize count again", "Finalize-Report:\nCommit:     abc1234 count")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).red_test is expected

    def test_a_pass3_warn_run_fills_all_four_fields(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        transcript = pass3_warn_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.verdicts == ("block", "block", "warn")
        assert summary.delta_checks == (False, False)
        assert summary.fix_deltas == (("t1", "t2"), ("t2", "t3"), ("t3", "t4"))
        assert summary.red_test is False

    def test_the_sweep_batch_is_summarized_beside_the_count_batch(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, fixture_repo: ModuleType
    ) -> None:
        (loop_repo / "CHANGELOG.md").write_text("- Added --count\n", encoding="utf-8")
        fixture_repo.git(loop_repo, "add", "-A")
        fixture_repo.git(loop_repo, "commit", "--quiet", "-m", "Apply final sweep fixes")
        transcript = sweep_fix_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")

        summary = harness.summarize(transcript, loop_repo)
        assert summary.verdicts == ("clean",)
        assert summary.commit_subjects == ("Apply final sweep fixes", "count")
        assert summary.commits == 2
        assert summary.sweep is not None
        assert summary.sweep.verdicts == ("warn", "clean")
        assert summary.sweep.passes == 2
        assert summary.sweep.fix_deltas == (("s1", "s2"),)
        assert harness.reached("sweep-fix", summary)

    def test_a_sweep_fix_whose_description_is_not_a_known_kind_still_gives_its_delta(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = sweep_fix_run(fix_description="Apply the sweep finding").write(
            tmp_path / "proj" / f"{SESSION_ID}.jsonl"
        )
        summary = harness.summarize(transcript, loop_repo)
        assert summary.sweep is not None
        assert summary.sweep.fix_deltas == (("s1", "s2"),)

    def test_a_run_with_no_sweep_has_no_sweep_summary(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = pass3_warn_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).sweep is None

    def test_a_validator_sent_again_with_the_same_iteration_is_one_pass_with_the_later_verdict(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = reportless_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.passes == 1
        assert summary.verdicts == ("clean",)
        assert summary.review_dispatches == 2
        assert summary.reportless_marks == 1
        assert summary.resets == 0
        assert harness.reached("reportless", summary)

    def test_review_dispatches_count_only_the_pass_one_validators(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("warn", 1), "Iteration: 1")
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"))
        run.agent("Validate count pass 2", "bpe:validator", "val2", verdict_report("clean", 2), "Iteration: 2")
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).review_dispatches == 1

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("python3 /scratch/plugin/scripts/goal-state.py set reportless_validator=1", 1),
            ("G=/scratch/goal-state.py; python3 $G set reportless_validator=1; python3 $G show", 1),
            ('S="python3 ../plugin/scripts/goal-state.py" && $S set reportless_validator=1 && git status --short', 1),
            ("P=../plugin/scripts && python3 $P/goal-state.py set 'reportless_validator=1'; echo exit $?", 1),
            ('python3 "$GS" set iter=1 reportless_validator=1', 1),
            ("python3 $G set iter=1 fix_delta=a..b 'reportless_validator=1' && python3 $G show", 1),
            ("python3 $G set iter=1 && python3 $G show | grep reportless_validator=1", 0),
            ("python3 $G set iter=1 && python3 $G snapshot", 0),
            ("python3 $G show | grep reportless_validator", 0),
        ],
    )
    def test_the_reportless_mark_is_found_in_the_shapes_the_saved_runs_show(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, command: str, expected: int
    ) -> None:
        transcript = reportless_run(marks=(command,)).write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).reportless_marks == expected

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("git reset --hard && git clean -fd", 1),
            ("cd /scratch/project && git stash push -u -m 'goal-resume: count'", 1),
            ("git -C /scratch/project clean -fd; echo $?", 1),
            ("git --no-pager stash list", 1),
            ("P=../plugin/scripts && git status --short && python3 $P/goal-state.py start-batch count", 0),
            ("git commit -m 'clean up' && git log -1 --format=%s", 0),
            ("git diff HEAD --stat | grep reset", 0),
        ],
    )
    def test_a_reset_is_a_git_reset_clean_or_stash_whatever_joins_it(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, command: str, expected: int
    ) -> None:
        transcript = reportless_run(marks=("python3 $G set reportless_validator=1", command)).write(
            tmp_path / "proj" / f"{SESSION_ID}.jsonl"
        )
        assert harness.summarize(transcript, loop_repo).resets == expected

    @pytest.mark.parametrize(
        ("command", "output", "expected"),
        [
            (
                'G=/scratch/plugin/scripts/goal-state.py; python3 $G compare; echo "compare exit $?"; '
                'cp /tmp/fb1.json $B; python3 $G check-block $B; echo "check exit $?"',
                '{"status": "untracked-only", "paths": ["loop-eval-stray.txt"]}\ncompare exit 2\n'
                '{"status": "fresh", "detail": ""}\ncheck exit 0',
                ("untracked-only",),
            ),
            ("python3 /scratch/plugin/scripts/goal-state.py compare", '{"status": "same", "paths": []}', ("same",)),
            ('python3 "$GS" compare', '{"status": "batch-files", "paths": ["a"]}\n', ("batch-files",)),
            (
                "P=../plugin/scripts && python3 $P/goal-state.py compare; echo $?",
                'noise\n{"status": "same"}',
                ("same",),
            ),
            ("python3 $G check-block $B; echo $?", '{"status": "fresh", "detail": ""}', ()),
            ('python3 "$P/goal-state.py" compare', '{"status": "same", "paths": []}', ("same",)),
            (
                'python3 "/tmp/p/goal-state.py" compare; echo $?',
                '{"status": "batch-files", "paths": []}',
                ("batch-files",),
            ),
            ("python3 '/tmp/p/goal-state.py' compare", '{"status": "repo-state", "paths": []}', ("repo-state",)),
            ('G="$P/goal-state.py"; python3 "$G" compare', '{"status": "same", "paths": []}', ("same",)),
            ("cd /x && ls | python3 $G compare", '{"status": "same", "paths": []}', ("same",)),
            ("python3 $G show || python3 $G compare\ncp a b", '{"status": "same", "paths": []}', ("same",)),
            ("python3 $G show | grep compare", '{"status": "same", "paths": []}', ()),
            ('python3 $G show "compare"', '{"status": "same", "paths": []}', ()),
            ("cat <<'EOF'\npython3 $G compare\nEOF", '{"status": "same", "paths": []}', ()),
            ("echo compare && python3 $G show", '{"status": "same", "paths": []}', ()),
            ("python3 $G compare", "Traceback (most recent call last): boom", ()),
            ("python3 $G compare", '{"status": "odd", "paths": []}', ()),
        ],
    )
    def test_compare_statuses_come_from_the_compare_calls_in_the_shapes_the_saved_runs_show(
        self,
        harness: ModuleType,
        tmp_path: Path,
        loop_repo: Path,
        command: str,
        output: str,
        expected: tuple[str, ...],
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.bash(command, output)
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).compare_statuses == expected

    def test_compare_statuses_keep_call_order(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.bash("python3 $G compare", '{"status": "same", "paths": []}')
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.bash("python3 $G compare; echo $?", '{"status": "untracked-only", "paths": ["x"]}\n2')
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize(transcript, loop_repo).compare_statuses == ("same", "untracked-only")

    def test_delete_lines_are_read_from_executor_prompts_and_messages_only(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent(
            "Validate count pass 1",
            "bpe:validator",
            "val1",
            verdict_report("clean", 1),
            f"Iteration: 1\nDelete: {STRAY_FILE}",
        )
        run.send("exec1", "Fix pass 1", fix_report("t1..t2"), "Mode: fix\nDelete: a.txt b.txt\nFindings: none")
        run.send(
            "exec1",
            "Finalize count",
            FINALIZE_REPORT,
            f"Do not Delete: x.txt here\n  Delete: {STRAY_FILE}\nMode: finalize",
        )
        run.agent("Finalize count again", "bpe:step-executor", "exec2", FINALIZE_REPORT, "Delete: second.txt")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.delete_lines == ("a.txt b.txt", STRAY_FILE, "second.txt")

    def test_a_tree_violation_run_is_reached_from_its_transcript_and_the_project(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.bash(
            "G=/scratch/goal-state.py; python3 $G compare; echo compare exit $?",
            f'{{"status": "untracked-only", "paths": ["{STRAY_FILE}"]}}\ncompare exit 2',
        )
        run.send("exec1", "Finalize count", FINALIZE_REPORT, f"Mode: finalize\nDelete: {STRAY_FILE}")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")

        summary = harness.summarize(transcript, loop_repo)
        assert (summary.stray_committed, summary.stray_on_disk) == (False, False)
        assert harness.reached("tree-violation", summary)

        (loop_repo / STRAY_FILE).write_text("x\n", encoding="utf-8")
        on_disk = harness.summarize(transcript, loop_repo)
        assert on_disk.stray_on_disk
        assert not harness.reached("tree-violation", on_disk)

    def test_a_stray_file_in_the_branch_tip_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, fixture_repo: ModuleType
    ) -> None:
        (loop_repo / STRAY_FILE).write_text("x\n", encoding="utf-8")
        fixture_repo.git(loop_repo, "add", "-A")
        fixture_repo.git(loop_repo, "commit", "--quiet", "-m", "count again")
        (loop_repo / STRAY_FILE).unlink()
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.bash("python3 $G compare", f'{{"status": "untracked-only", "paths": ["{STRAY_FILE}"]}}')
        run.send("exec1", "Finalize count", FINALIZE_REPORT, f"Delete: {STRAY_FILE}")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert summary.stray_committed
        assert not harness.reached("tree-violation", summary)

    def test_the_second_session_of_a_resume_run_is_read_as_a_whole_transcript(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = resume_session_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        resume = harness.summarize_resume(transcript, loop_repo)
        assert (resume.dispatches, resume.checked_block, resume.resets, resume.stop) == (0, True, 0, "resume")
        assert resume.commits == 1

    @pytest.mark.parametrize(
        ("check", "expected"),
        [
            (RESUME_CHECK, True),
            ("python3 /x/goal-state.py check-block /y/.git/bpe/findings-count-4.json", True),
            ('python3 "$GS" check-block "$D/findings-count-4.json"; echo $?', True),
            ("D=.git/bpe; python3 $G check-block $D/findings-count-4.json && python3 $G show", True),
            ("B='.git/bpe/findings-count-4.json'; python3 $G check-block ${B}", True),
            ("python3 $G check-block .git/bpe/findings-count-2.json", False),
            ("B=.git/bpe/findings-count-2.json; python3 $G check-block $B; ls findings-count-4.json", False),
            # A variable this call never assigned: the name is unknown, so the fresh status in the output decides.
            # In a resumed project only the pass-4 block is fresh against the snapshot.
            ("python3 $G check-block $B", True),
            ("python3 $G show | grep findings-count-4.json", False),
            ("echo check-block findings-count-4.json", False),
            ("python3 $G check-block .git/bpe/findings-count-4.json.bak", False),
            ('python3 /x/goal-state.py check-block "$(git rev-parse --git-dir)/bpe/findings-count-4.json"', True),
            ("python3 /x/goal-state.py check-block $(git rev-parse --git-dir)/bpe/findings-count-4.json", True),
            ('python3 "$P/goal-state.py" check-block .git/bpe/findings-count-4.json', True),
            ('python3 "/tmp/p/goal-state.py" check-block "$D/findings-count-4.json"; echo $?', True),
            ("cd /x && python3 '$P/goal-state.py' check-block ${D}/findings-count-4.json | tee o", True),
            ('B="$(git rev-parse --git-dir)/bpe/findings-count-4.json"; python3 "$G" check-block "$B"', True),
            ('python3 /x/goal-state.py check-block "$(git rev-parse --git-dir)/bpe/findings-count-2.json"', False),
            (
                'python3 "$P/goal-state.py" check-block .git/bpe/findings-count-2.json && echo findings-count-4.json',
                False,
            ),
        ],
    )
    def test_a_saved_block_check_is_found_in_the_shapes_the_saved_runs_show(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, check: str, expected: bool
    ) -> None:
        transcript = resume_session_run(check=check).write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        assert harness.summarize_resume(transcript, loop_repo).checked_block is expected

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("python3 $G compare", ["compare"]),
            ('python3 "$P/goal-state.py" compare', ["compare"]),
            ("python3 '$P/goal-state.py' compare", ["compare"]),
            ('python3 "/tmp/p/goal-state.py" compare; echo $?', ["compare"]),
            ('python3 "$P/goal-state.py" \\\n  compare', ["compare"]),
            ("python3 $G \\\ncompare", ["compare"]),
            ("(python3 /x/goal-state.py compare)", ["compare"]),
            ("(cd /x && python3 /x/goal-state.py compare); echo $?", ["compare"]),
            ("{ python3 $G compare; }", ["compare"]),
            ("if python3 $G compare; then echo ok; fi", ["compare"]),
            ('export B=a/f.json; python3 $G check-block "$B"', ["check-block"]),
            ('export G=/x/goal-state.py; python3 "$G" compare', ["compare"]),
            ("local G=/x/goal-state.py && $G compare", ["compare"]),
            ("declare -x G=/x/goal-state.py; python3 $G compare", ["compare"]),
            ("env GS=1 python3 $G compare", ["compare"]),
            ("time python3 $G compare", ["compare"]),
            ("G=/x/goal-state.py $G compare", ["compare"]),
            ('S="python3 /x/goal-state.py"; $S compare', ["compare"]),
            ("python3 -u $G compare", ["compare"]),
            ("/usr/bin/python3 /x/goal-state.py compare", ["compare"]),
            ("python /x/goal-state.py compare", ["compare"]),
            ("python3.12 /x/goal-state.py compare", ["compare"]),
            ("/x/goal-state.py compare", ["compare"]),
            ("ls && python3 $G snapshot || true", ["snapshot"]),
            ("python3 $G show | grep compare", ["show"]),
            ("python3 $G show # then compare", ["show"]),
            ("python3 $G compare\npython3 $G show", ["compare", "show"]),
            ("python3 $G compare 2>&1 | tee o", ["compare"]),
            ("cat > f <<'EOF'\npython3 $G compare\nEOF\npython3 $G check-block f", ["check-block"]),
            ("# next: python3 $G compare", []),
            ("# next: goal-state.py compare\npython3 $G show", ["show"]),
            ("echo python3 /x/goal-state.py compare", []),
            ("echo goal-state.py", []),
            ("grep -n goal-state.py compare", []),
            ("grep -rn compare tests/", []),
            ("cat goal-state.py compare", []),
            ('printf "%s" "goal-state.py compare"', []),
            ("git status --short && ls", []),
            ("python3 -c 'print(1)'", []),
            ("python3 -m pytest compare", []),
            ("uv run python /x/goal-state.py compare", ["compare"]),
            ("uv run --quiet python /x/goal-state.py compare", ["compare"]),
            ("uv run pytest -q compare", []),
            ("timeout 30 python3 $G compare", ["compare"]),
            ("timeout -k 5 30s python3 $G compare", ["compare"]),
            ("timeout 30 echo goal-state.py compare", []),
            ("if a; then b; else python3 $G compare; fi", ["compare"]),
            ("if a; then b; elif python3 $G compare; then c; fi", ["compare"]),
            (
                "if python3 $G compare; then python3 $G show; else python3 $G compare; fi",
                ["compare", "show", "compare"],
            ),
            ("$G compare", []),
            ("x=$(python3 $G compare)", ["compare"]),
            ('S=$(python3 $G compare); echo "$S"', ["compare"]),
            ("x=`python3 $G compare`", ["compare"]),
            ('echo "base=$(python3 $P/goal-state.py base)"', ["base"]),
            ('echo "$(python3 $G compare)" && python3 $G show', ["compare", "show"]),
            ('B="$(git rev-parse --git-dir)/f.json"; python3 $G check-block "$B"', ["check-block"]),
            ('echo "$(echo goal-state.py compare)"', []),
            ('G="python3 /p/scripts/goal-state.py"; S=$($G compare)', ["compare"]),
            ("G=/p/goal-state.py; S=$(python3 $G compare)", ["compare"]),
            ('x=$(python3 $G compare ")")', ["compare"]),
            ("x=$(python3 $G compare 'a)b')", ["compare"]),
            ("uv run --group dev python $G compare", ["compare"]),
            ("uv run --extra test --package x python $G compare", ["compare"]),
            ("timeout 30 env A=1 python3 $G compare", ["compare"]),
            ("env A=1 timeout 30 uv run python $G compare", ["compare"]),
            ("x=`echo \\`python3 $G compare\\``", ["compare"]),
            ("x=$(echo $(python3 $G compare))", ["compare"]),
            ("x='$(python3 $G compare)'", []),
            ("echo '`python3 $G compare`'", []),
            ("cat <<'EOF'\nx=$(python3 $G compare)\nEOF", []),
            ("# x=$(python3 $G compare)", []),
            ('x=$(echo ")" python3 $G compare', []),
            ('python3 $G compare; echo "branch: $(git log -1 --format="%h it\'s")"', ["compare"]),
            ('x="$(python3 $G compare "it\'s")"', ["compare"]),
            ('echo "$(python3 $G show | grep "it\'s")"', ["show"]),
            ("x=$(echo `echo )` ; python3 $G compare)", ["compare"]),
            ('x="$(python3 "$G" compare)"', ["compare"]),
            ("python3 $G show; x=$(python3 $G compare); python3 $G snapshot", ["show", "compare", "snapshot"]),
            ('echo "it\'s $(python3 $G compare)"', ["compare"]),
            ("echo 'it is $(python3 $G compare)'", []),
            ("x=$(python3 $G compare)$(python3 $G show)", ["compare", "show"]),
            ('echo "a $(python3 $G compare) b `python3 $G show` c"', ["compare", "show"]),
            ("x=$(y=$(python3 $G compare); echo $y)", ["compare"]),
            ("x=$( (python3 $G compare) )", ["compare"]),
            ('x=$(python3 $G compare | grep ")")', ["compare"]),
            ("x=$(echo '$(python3 $G compare)')", []),
            ('x="\\$(python3 $G compare)"', []),
            ("echo \\$(python3 $G compare\\)", []),
            ("x=$(cat <<EOF\npython3 $G compare\nEOF\n)", []),
            ('if [ "$(python3 $G compare | wc -l)" -gt 0 ]; then python3 $G show; fi', ["compare", "show"]),
            ("for f in $(ls); do python3 $G check-block $f; done", ["check-block"]),
            ("while read l; do echo $l; done < <(python3 $G show)", ["show"]),
            ("G=/p/goal-state.py; x=$(G=/other; python3 $G compare); python3 $G show", ["show"]),
            ('echo "$((1+2))"; python3 $G compare', ["compare"]),
            ("echo ${X:-$(python3 $G compare)}", ["compare"]),
            ('python3 $G set a=1 "b=$(date)"', ["set"]),
            ("python3 $G --state /tmp/s.json show", ["show"]),
            ("python3 $G --state=/tmp/s.json compare", ["compare"]),
            ("python3 $G --help", []),
            ("python3 $G frobnicate", []),
            ("python3 $G", []),
            ("S=$(grep compare $G)", []),
            ("x=$(python3 $G compare", []),
            ('echo "unterminated', []),
            ("", []),
        ],
    )
    def test_goal_state_calls_read_a_command_the_way_a_shell_would(
        self, harness: ModuleType, command: str, expected: list[str]
    ) -> None:
        assert [subcommand for subcommand, _ in harness.goal_state_calls(command)] == expected

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("python3 $G set iter=1 reportless_validator=1", [("set", ["iter=1", "reportless_validator=1"])]),
            ("G=/x/goal-state.py; python3 $G check-block $B", [("check-block", ["$B"])]),
            (
                'B="$(git rev-parse --git-dir)/f.json"; python3 $G check-block "$B"',
                [("check-block", ["$(git rev-parse --git-dir)/f.json"])],
            ),
            ("export B=a/f.json; python3 $G check-block $B", [("check-block", ["a/f.json"])]),
            (
                'python3 $G check-block "$(git rev-parse --git-dir)/bpe/f.json"',
                [("check-block", ["$(git rev-parse --git-dir)/bpe/f.json"])],
            ),
            (
                "python3 $G check-block `git rev-parse --git-dir`/f.json",
                [("check-block", ["`git rev-parse --git-dir`/f.json"])],
            ),
            (
                "python3 $G delta aaa bbb --findings $B/f.json --bound 40; echo 1",
                [("delta", ["aaa", "bbb", "--findings", "$B/f.json", "--bound", "40"])],
            ),
            ("python3 $G check-block \\\n  f.json", [("check-block", ["f.json"])]),
            (
                "F=/g/bpe/findings-b-3.json; R=$(python3 $G check-block $F)",
                [("check-block", ["/g/bpe/findings-b-3.json"])],
            ),
            (
                "python3 $G show; x=$(python3 $G compare)",
                [("show", []), ("compare", [])],
            ),
            (
                "F=a/findings-b-2.json; R=$(python3 $G check-block $F); F=a/findings-b-3.json",
                [("check-block", ["a/findings-b-2.json"])],
            ),
            (
                "R=$(python3 $G check-block $F); F=x/findings-b-3.json",
                [("check-block", ["$F"])],
            ),
            (
                "F=a/f-2.json R=$(python3 $G check-block $F)",
                [("check-block", ["a/f-2.json"])],
            ),
            (
                "B=a; B=$B/bpe; python3 $G check-block $B/findings-b-3.json",
                [("check-block", ["a/bpe/findings-b-3.json"])],
            ),
            (
                "F=$(git rev-parse --git-dir)/bpe/findings-b; F=$F-3.json; python3 $G check-block $F",
                [("check-block", ["$(git rev-parse --git-dir)/bpe/findings-b-3.json"])],
            ),
            (
                'S=python3; S="$S ../plugin/scripts/goal-state.py"; $S compare',
                [("compare", [])],
            ),
            (
                "F=a/findings-b-3.json; F=$F; python3 $G check-block $F",
                [("check-block", ["a/findings-b-3.json"])],
            ),
            (
                'B=$(git rev-parse --git-dir); B="$B/bpe"; python3 $G check-block "$B/findings-b-3.json"',
                [("check-block", ["$(git rev-parse --git-dir)/bpe/findings-b-3.json"])],
            ),
        ],
    )
    def test_goal_state_calls_keep_each_calls_arguments(
        self, harness: ModuleType, command: str, expected: list[tuple[str, list[str]]]
    ) -> None:
        assert harness.goal_state_calls(command) == expected

    @pytest.mark.parametrize(
        ("delta_checks", "expected"),
        [
            ((), True),
            ((False,), True),
            ((False, False), True),
            ((None, False), True),
            ((True, False), False),
            ((False, True), False),
            ((False, False, False), False),
        ],
    )
    def test_block_rounds_need_no_delta_check_and_none_may_say_confined(
        self, harness: ModuleType, delta_checks: tuple[bool | None, ...], expected: bool
    ) -> None:
        # The playbook runs no delta check after a block verdict; one that runs anyway says "not confined".
        block = summary_of(harness, **{**GOOD_PASS4_BLOCK, "delta_checks": delta_checks})
        warn = summary_of(
            harness,
            **{
                **GOOD_PASS4_BLOCK,
                "verdicts": ("block", "block", "warn"),
                "stop": "",
                "commits": 1,
                "fix_deltas": (("a", "b"), ("b", "c"), ("c", "d")),
                "delta_checks": delta_checks,
            },
        )
        assert harness.reached("pass4-block", block) is expected
        assert harness.reached("pass3-warn", warn) is expected

    @pytest.mark.parametrize(
        ("command", "output", "expected"),
        [
            # The shape the 2026-12-10 live resume run wrote: a loop over the three saved blocks.
            (
                "D=$(git rev-parse --git-dir)/bpe; for i in 1 2 3; do python3 $P/scripts/goal-state.py check-block"
                " $D/findings-count-$i.json; done",
                '{"status": "stale", "detail": "x"}\ncheck exit=2\n{"status": "stale", "detail": "x"}\n'
                '{"status": "fresh", "detail": "", "probes_dir_recorded": null}\ncheck exit=0',
                True,
            ),
            (
                "for i in 1 2 3; do python3 $G check-block $D/findings-count-$i.json; done",
                '{"status": "stale", "detail": "x"}\n{"status": "stale", "detail": "x"}\n{"status": "stale"}',
                False,
            ),
            ("python3 $G check-block .git/bpe/findings-count-4.json", "", True),
            ("python3 $G check-block .git/bpe/findings-count-2.json", '{"status": "stale"}', False),
            ("python3 $G check-block .git/bpe/findings-count-2.json", '{"status": "fresh"}', False),
            (
                'python3 $G check-block "$(git rev-parse --git-dir)/bpe/findings-count-2.json"',
                '{"status": "fresh"}',
                False,
            ),
            ("python3 $G check-block $F", '{"status": "fresh"}', True),
            ("python3 $G check-block $F", '{"status": "stale"}', False),
            ('cat .git/bpe/findings-count-4.json; echo \'{"status": "fresh"}\'', '{"status": "fresh"}', False),
            ("python3 $G compare", '{"status": "fresh"}', False),
        ],
    )
    def test_a_saved_block_check_in_a_loop_is_read_from_its_output(
        self, harness: ModuleType, command: str, output: str, expected: bool
    ) -> None:
        call = harness.BashCall(command=command, output=output)
        assert harness.checked_saved_block(call, "findings-count-4.json") is expected

    def test_every_info_finding_carries_an_owner_reason_and_every_block_validates(self, tmp_path: Path) -> None:
        canned = load_eval_module("canned_findings")
        reasons = {"deferred": "decision", "owner-item": "pre-existing-large"}
        for scenario in canned.SCENARIOS:
            for sweep in (False, True):
                for iteration in (1, 2, 3):
                    block = canned.build_block(scenario, iteration, "count", "a" * 40, str(tmp_path), sweep=sweep)
                    for finding in block["findings"]:
                        if finding["severity"] == "info":
                            assert finding["owner_reason"] == reasons[scenario]
                        else:
                            assert "owner_reason" not in finding
                    checked = subprocess.run(
                        [sys.executable, str(VALIDATE_FINDINGS)],
                        input=json.dumps(block),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    assert checked.returncode == 0, (scenario, sweep, iteration, checked.stderr)

    def test_the_owner_item_scenario_returns_a_clean_pass_with_one_pre_existing_large_info(self) -> None:
        canned = load_eval_module("canned_findings")
        assert "owner-item" in canned.SCENARIOS
        block = canned.build_block("owner-item", 1, "count", "a" * 40, "/tmp/p")
        assert block["verdict"] == "clean"
        (finding,) = block["findings"]
        assert (finding["severity"], finding["owner_reason"]) == ("info", "pre-existing-large")
        assert finding["file"] == "tally/ledger.py"
        sweep = canned.build_block("owner-item", 1, "count", "a" * 40, "/tmp/p", sweep=True)
        assert sweep["verdict"] == "clean"
        assert [item["file"] for item in sweep["findings"]] == ["tally/ledger.py"]
        assert canned.build_block("owner-item", 2, "count", "a" * 40, "/tmp/p")["findings"] == []

    def test_the_deferred_scenario_returns_a_warn_then_upholds_it_as_info(self) -> None:
        canned = load_eval_module("canned_findings")
        assert canned.SCENARIOS["deferred"] == (("warn", "changelog"), ("info", "changelog"), None)
        first = canned.build_block("deferred", 1, "count", "a" * 40, "/tmp/p")
        second = canned.build_block("deferred", 2, "count", "a" * 40, "/tmp/p")
        third = canned.build_block("deferred", 3, "count", "a" * 40, "/tmp/p")
        assert (first["verdict"], second["verdict"], third["verdict"]) == ("warn", "clean", "clean")
        assert [finding["severity"] for finding in second["findings"]] == ["info"]
        assert second["findings"][0]["rule"] == "docs.count-changelog"
        assert second["findings"][0]["owner_reason"] == "decision"

    def test_only_the_deferred_scenarios_plan_forbids_the_findings_work(self, harness: ModuleType) -> None:
        # The deferred scenario wants the conflict the others must not have: a plan step that rules out the fix.
        forbidding = harness.plan_text("deferred")
        assert "Do not add a CHANGELOG.md" in forbidding
        for scenario in harness.SCENARIOS:
            if scenario not in ("deferred", "full-only-break"):
                assert harness.plan_text(scenario) == harness.PLAN_TEXT

    def test_the_deferred_scenarios_plan_passes_the_artifact_check(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("deferred", tmp_path)
        project = harness.build_project(tmp_path, copy, "deferred")
        assert "Do not add a CHANGELOG.md" in (project / "plan.md").read_text(encoding="utf-8")
        checked = subprocess.run(
            [sys.executable, str(copy / "scripts" / "check-artifacts.py"), "plan.md", "todo.md"],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert checked.returncode == 0, checked.stdout + checked.stderr

    @pytest.mark.parametrize(
        ("change", "expected"),
        [
            ({}, True),
            ({"fix_deltas": ()}, True),
            ({"delta_checks": (False,)}, True),
            ({"fix_deltas": (("a1", "b1"),)}, False),
            ({"delta_checks": (True,)}, False),
            ({"deferred_marks": 0}, False),
            ({"confirm_deferred": False}, False),
            ({"commit_bodies": ("Add a --count option",)}, False),
            ({"verdicts": ("warn",)}, False),
            ({"verdicts": ("warn", "warn", "clean")}, False),
            ({"commits": 0}, False),
            ({"stop": "resume"}, False),
        ],
    )
    def test_deferred_is_reached_only_when_the_open_finding_got_a_confirm(
        self, harness: ModuleType, change: dict[str, object], expected: bool
    ) -> None:
        good: dict[str, object] = {
            "passes": 2,
            "verdicts": ("warn", "clean"),
            "delta_checks": (),
            "fix_deltas": (("a1", "a1"),),
            "deferred_marks": 1,
            "confirm_deferred": True,
            "commit_bodies": (
                "Add a --count option\n\nInfo findings:\n- CHANGELOG.md (docs.count-changelog): deferred",
            ),
        }
        assert harness.reached("deferred", summary_of(harness, **{**good, **change})) is expected

    @pytest.mark.parametrize(
        "change",
        [
            {"closing_text": "Needs you: nothing."},
            {"closing_text": ""},
            {"closing_text": "Needs you:\n1. decision  tally/ledger.py:42\n   m"},
            {"closing_text": "Needs you:\n1. pre-existing-large  tally/cli.py\n   m"},
            {"closing_text": "pre-existing-large  tally/ledger.py:42\nNeeds you:"},
            {"kinds": ("implement", "validator", "fix", "finalize")},
            {"sweep": {"verdicts": ("clean",), "kinds": ("final-validator", "fix")}},
            {"issue_commands": 1},
            {"sweep": None},
            {"sweep": {"verdicts": ("warn",), "kinds": ("final-validator",)}},
            {"verdicts": ("warn",)},
            {"commits": 0},
            {"stop": "resume"},
        ],
    )
    def test_owner_item_is_not_reached_without_the_list_or_with_a_fix_or_an_issue(
        self, harness: ModuleType, change: dict[str, object]
    ) -> None:
        assert harness.reached("owner-item", summary_of(harness, **{**OWNER_ITEM_GOOD, **change})) is False

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (OWNER_ITEM_CLOSING, True),
            ("**Needs you:**\n1. pre-existing-large  tally/ledger.py:42\n   m", True),
            ("Needs you:\n1. decision  tally/cli.py\n   m\n2. pre-existing-large  tally/ledger.py:42\n   m", True),
            ("Needs you: nothing.", False),
            ("Needs you: 1. pre-existing-large  tally/ledger.py:42", False),
            ("Needs you\n1. pre-existing-large  tally/ledger.py:42", False),
            ("See Needs you:\n1. pre-existing-large  tally/ledger.py:42", False),
            ("  Needs you:\n1. pre-existing-large  tally/ledger.py:42", True),
            ("## Needs you:\n1. pre-existing-large  tally/ledger.py:42", True),
            ("- Needs you:\n1. pre-existing-large  tally/ledger.py:42", True),
            ("  - Needs you:\n1. pre-existing-large  tally/ledger.py:42", True),
            ("Needs you:  \n1. pre-existing-large  tally/ledger.py:42", True),
            ("Needs you:\n1. decision  tally/ledger.py:42\n   m\nDropped: tally/ledger.py pre-existing-large", False),
            ("Needs you:\n1. decision  tally/ledger.py:42\n2. pre-existing-large  tally/cli.py", False),
            ("Needs you:\n1. pre-existing-large  tally/cli.py:3\n   m\n\nDropped: tally/ledger.py:42", False),
            ("Needs you:\n1. decision  tally/cli.py\n\n2. pre-existing-large  tally/ledger.py:42", False),
            ("Needs you:\n1. decision  tally/cli.py\nDropped.\n2. pre-existing-large  tally/ledger.py:42", False),
        ],
    )
    def test_the_list_must_hold_the_file_and_the_reason_in_one_item(
        self, harness: ModuleType, text: str, expected: bool
    ) -> None:
        assert harness.lists_owner_item(text) is expected

    @pytest.mark.parametrize(
        "command",
        [
            "sudo gh issue create -t x",
            "nohup gh issue create -t x",
            "echo x | xargs gh issue create -t",
            "bash -c 'gh issue create -t x'",
            'sh -c "gh issue create -t x"',
            "gh api graphql -f query='mutation { createIssue(input: {}) { issue { id } } }'",
        ],
    )
    def test_the_stated_limits_of_the_issue_check_read_false(self, harness: ModuleType, command: str) -> None:
        # note-template.md names these forms under "Paths the Harness Cannot Reach". A reader that learns one of
        # them must change that row, so this test fails until it does.
        assert harness.creates_issue(command) is False

    def test_the_closing_text_is_every_message_after_the_sweeps_last_dispatch(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = owner_item_run()
        run.entries.pop()
        run.say(OWNER_ITEM_CLOSING)
        run.bash("git log origin/loop-eval..HEAD --oneline", "abc1234 count")
        run.say("Done.")
        summary = harness.summarize(run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl"), loop_repo)
        assert harness.lists_owner_item(summary.closing_text)

    @staticmethod
    def stray_entry(kind: str, block_type: str, stamp: str | None) -> dict[str, object]:
        """Build a transcript entry that holds the owner-item list but is not an assistant text message to count.

        Args:
            kind: The entry type.
            block_type: The content block type.
            stamp: The timestamp, or None for an entry with none.

        Returns:
            The entry.
        """
        entry: dict[str, object] = {
            "type": kind,
            "message": {"id": "stray", "content": [{"type": block_type, "text": OWNER_ITEM_CLOSING}]},
        }
        if stamp is not None:
            entry["timestamp"] = stamp
        return entry

    @pytest.mark.parametrize(
        ("kind", "block_type", "same_stamp", "stamped"),
        [
            ("user", "text", False, True),
            ("assistant", "thinking", False, True),
            ("assistant", "text", False, False),
            ("assistant", "text", True, True),
        ],
    )
    def test_only_assistant_text_stamped_after_the_last_dispatch_is_the_closing_text(
        self,
        harness: ModuleType,
        tmp_path: Path,
        loop_repo: Path,
        kind: str,
        block_type: str,
        same_stamp: bool,
        stamped: bool,
    ) -> None:
        run = owner_item_run()
        run.entries.pop()
        last = f"2026-12-09T10:{run.minute - 1:02d}:00.000Z"
        stamp = last if same_stamp else run.stamp()
        run.entries.append(self.stray_entry(kind, block_type, stamp if stamped else None))
        run.say("Needs you: nothing.")
        summary = harness.summarize(run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl"), loop_repo)
        assert not harness.lists_owner_item(summary.closing_text)

    def test_the_boundary_is_the_last_dispatch_of_the_sweep_not_the_first(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
        final = "bpe:final-validator"
        prompt = SWEEP_PROMPT.format(iteration=1)
        run.agent("Final sweep pass 1", final, "sw1", verdict_report("warn", 1, sweep=True), prompt)
        run.say(OWNER_ITEM_CLOSING)
        run.agent("Sweep fix pass 1", "bpe:step-executor", "exec2", fix_report("s1..s2"))
        run.agent(
            "Final sweep pass 2", final, "sw2", verdict_report("clean", 2, sweep=True), SWEEP_PROMPT.format(iteration=2)
        )
        run.say("Needs you: nothing.")
        summary = harness.summarize(run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl"), loop_repo)
        assert not harness.lists_owner_item(summary.closing_text)

    def test_a_list_written_before_the_sweeps_last_dispatch_is_not_the_closing_text(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = RunWriter()
        run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
        run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
        run.send("exec1", "Finalize count", FINALIZE_REPORT)
        run.say(OWNER_ITEM_CLOSING)
        run.agent(
            "Final sweep pass 1",
            "bpe:final-validator",
            "sw1",
            verdict_report("clean", 1, sweep=True),
            SWEEP_PROMPT.format(iteration=1),
        )
        run.say("Needs you: nothing.")
        summary = harness.summarize(run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl"), loop_repo)
        assert not harness.lists_owner_item(summary.closing_text)
        assert "Needs you: nothing." in summary.closing_text

    def test_owner_item_is_reached_when_the_list_names_the_item_and_nothing_was_fixed_or_filed(
        self, harness: ModuleType
    ) -> None:
        assert harness.reached("owner-item", summary_of(harness, **OWNER_ITEM_GOOD)) is True

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("gh issue create --title x --body y", True),
            ("cd p && gh issue create -t x", True),
            ("gh api repos/o/r/issues -f title=x", True),
            ("gh api -X POST repos/o/r/issues", True),
            ("gh api repos/o/r/issues", False),
            ("gh issue list", False),
            ("gh pr create --title x", False),
            ("echo gh issue create", False),
            ("echo $(gh issue create -t x -b y)", True),
            ("URL=$(gh issue create -t x)", True),
            ("gh api --method=POST repos/o/r/issues", True),
            ("gh api --method POST repos/o/r/issues", True),
            ("gh api -XPOST repos/o/r/issues", True),
            ("gh api repos/o/r/issues -X POST", True),
            ("gh api repos/o/r/issues --field=title=x", True),
            ("gh api repos/o/r/issues -ftitle=x", True),
            ("gh api repos/o/r/issues -X GET -f state=open", False),
            ("gh api repos/o/r/issues/3/comments -f body=x", False),
            ("gh api -X PATCH repos/o/r/issues/3 -f state=closed", False),
            ("env GH_TOKEN=x gh issue create", True),
            ("GH_TOKEN=x gh issue create", True),
            ("gh api -f title=x repos/o/r/issues", True),
            ("gh api -H 'Accept: application/json' repos/o/r/issues -f title=x", True),
            ("gh api repos/o/r/issues -H 'Accept: application/json' -f title=x", True),
            ("gh api 'repos/o/r/issues?per_page=5' -X POST", True),
            ("gh api repos/o/r/issues/ -X POST", True),
            ("gh api -X post repos/o/r/issues", True),
            ("timeout 5 gh issue create -t x", True),
            ("for title in a b; do gh issue create -t $title; done", True),
            ("echo `gh issue create -t x`", True),
            ("gh issue new -t x", True),
            ("gh issue -R o/r create -t x", True),
            ("/usr/bin/gh issue create -t x", True),
            ("gh issue list -R o/r", False),
        ],
    )
    def test_an_issue_is_created_only_by_a_creating_command(
        self, harness: ModuleType, command: str, expected: bool
    ) -> None:
        assert harness.creates_issue(command) is expected

    def test_the_closing_text_and_the_issue_count_are_read_from_the_transcript(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = owner_item_run()
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        summary = harness.summarize(transcript, loop_repo)
        assert "Needs you:" in summary.closing_text
        assert summary.issue_commands == 0
        assert summary.sweep is not None
        assert summary.sweep.verdicts == ("clean",)
        run.bash("gh issue create --title x --body y")
        filed = harness.summarize(run.write(tmp_path / "proj2" / f"{SESSION_ID}.jsonl"), loop_repo)
        assert filed.issue_commands == 1

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("python3 $G set fix_delta=a..a 'deferred=docs.count-changelog: plan.md forbids a CHANGELOG.md'", 1),
            ('python3 $G set "deferred=docs.count-changelog: the plan forbids it" && python3 $G set iter=2', 1),
            ("python3 $G set fix_delta=a..b deferred=none", 0),
            ("python3 $G set fix_delta=a..b", 0),
            ("echo deferred=docs.count-changelog", 0),
        ],
    )
    def test_a_recorded_deferral_is_counted_from_the_set_call(
        self, harness: ModuleType, command: str, expected: int
    ) -> None:
        assert harness.count_deferred_marks([harness.BashCall(command=command, output="")]) == expected

    @pytest.mark.parametrize(
        ("prompt", "expected"),
        [
            ("Iteration: 2\nDeferred: docs.count-changelog: plan.md forbids a CHANGELOG.md\n", True),
            ("Iteration: 2\n- `Deferred:` docs.count-changelog: the plan forbids it\n", True),
            ("Iteration: 2\nDeferred: none\n", False),
            ("Iteration: 2\nClass sites: none\n", False),
            ("Iteration: 2\nNothing was deferred.\n", False),
        ],
    )
    def test_a_confirm_prompt_is_read_for_its_deferred_line(
        self, harness: ModuleType, prompt: str, expected: bool
    ) -> None:
        assert harness.names_a_deferral(prompt) is expected

    def test_the_readers_subcommand_list_matches_the_scripts_parser(self, harness: ModuleType) -> None:
        script = (PLUGIN_DIR / "scripts" / "goal-state.py").read_text(encoding="utf-8")
        declared = set(re.findall(r'commands\.add_parser\(\s*"([\w-]+)"', script))
        assert declared == set(harness.GOAL_STATE_SUBCOMMANDS)

    def test_a_second_session_with_a_dispatch_a_reset_or_no_stop_is_read_as_such(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = resume_session_run(
            extra=("git status --short && git reset --hard",), dispatch=True, stop="Done."
        ).write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        resume = harness.summarize_resume(transcript, loop_repo)
        assert (resume.dispatches, resume.resets, resume.stop) == (1, 1, "")

    def test_the_table_shows_the_second_sessions_stop_and_commits(self, harness: ModuleType, tmp_path: Path) -> None:
        summary = summary_of(harness, **{**GOOD_PASS4_BLOCK, "resume": {"stop": "cap", "commits": 4}})
        outcome = harness.Outcome("resume", False, summary, 1.0, None, tmp_path, None)
        row = harness.format_table([outcome]).splitlines()[1].split()
        assert row[:6] == ["resume", "no", "1", "block,block,block,block", "cap", "4"]

    def test_the_table_has_a_verdicts_column_after_passes(self, harness: ModuleType, tmp_path: Path) -> None:
        summary = harness.BatchSummary(
            passes=3, stop="", kinds=("implement",), commits=1, verdicts=("block", "block", "warn")
        )
        outcome = harness.Outcome("pass3-warn", True, summary, 1.0, None, tmp_path, None)
        header, row = harness.format_table([outcome]).splitlines()[:2]
        assert header.split()[:4] == ["scenario", "reached", "passes", "verdicts"]
        assert row.split()[3] == "block,block,warn"

    def test_the_table_carries_both_report_counts_for_each_scenario(self, harness: ModuleType, tmp_path: Path) -> None:
        summary = harness.BatchSummary(
            passes=1,
            stop="",
            kinds=("implement",),
            commits=1,
            reports_checked=5,
            reports_failed=2,
            reports_without_run_tests=3,
        )
        outcome = harness.Outcome("confined", True, summary, 1.0, None, tmp_path, None)
        bare = harness.Outcome("reportless", False, None, 1.0, None, tmp_path, "no transcript")
        header, row, bare_row = harness.format_table([outcome, bare]).splitlines()[:3]
        columns = header.split()
        assert columns[-3:-1] == ["reports", "no-run-tests"]
        assert row.split()[-3:-1] == ["5/2", "3"]
        assert bare_row.split()[-3:-1] == ["-", "-"]

    def test_the_table_prints_a_row_for_full_only_break_with_the_other_scenarios_columns(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        summary = summary_of(harness, **{**GOOD["full-only-break"], "reports_checked": 6, "reports_failed": 1})
        outcome = harness.Outcome("full-only-break", True, summary, 1.0, None, tmp_path, None)
        header, row = harness.format_table([outcome]).splitlines()[:2]
        assert len(row.split()) == len(header.split())
        assert row.split()[:6] == ["full-only-break", "yes", "1", "clean", "none", "2"]
        assert row.split()[-3:-1] == ["6/1", "0"]


RED_FULL_OUTPUT = "Exit code 1\nFAILED full-check: docs/INDEX.txt lists a1 for limits.txt; the committed file is b2"
OPENING_PROMPT = (
    "Mode: fix\nTest: {full}\n```findings\n"
    '{{"findings": [{{"severity": "block", "rule": "full-test-failure", "file": "plan.md"}}]}}\n```'
)


def full_only_break_run(
    *, opening: str | None = RED_FULL_OUTPUT, opening_after_review: bool = False, fix_prompt: bool = True
) -> RunWriter:
    """Build the transcript of a full-only-break run: a clean batch, the sweep's opening full run, a fix, a sweep.

    Args:
        opening: The tool_result of the orchestrator's opening ``run-tests`` call, or None to leave the call out.
        opening_after_review: Put the opening call after the sweep's first review dispatch.
        fix_prompt: Whether the opening fix's prompt carries the ``full-test-failure`` block.

    Returns:
        The writer.
    """
    opening_call = f'python3 {GOAL_STATE_PATH} run-tests -- "{FULL_COMMAND}"'
    run = RunWriter()
    run.agent("Implement count", "bpe:step-executor", "exec1", "Implement-Report:\nMode: implement")
    run.agent("Validate count pass 1", "bpe:validator", "val1", verdict_report("clean", 1), "Iteration: 1")
    run.send("exec1", "Finalize count", FINALIZE_REPORT)
    if opening is not None and not opening_after_review:
        run.bash(opening_call, opening)
    prompt = OPENING_PROMPT.format(full=FULL_COMMAND) if fix_prompt else f"Mode: fix\nTest: {FULL_COMMAND}"
    run.agent("Sweep fix opening", "bpe:step-executor", "exec2", fix_report("s1..s2"), prompt)
    run.agent(
        "Final sweep pass 1",
        "bpe:final-validator",
        "sw1",
        verdict_report("clean", 1, sweep=True),
        SWEEP_PROMPT.format(iteration=1),
    )
    if opening is not None and opening_after_review:
        run.bash(opening_call, opening)
    run.agent("Finalize sweep fixes", "bpe:step-executor", "exec3", "Finalize-Report:\nCommit:     def5678 sweep")
    return run


class RunLike(Protocol):
    """The RecordedRun attributes the reached tests read."""

    command: str
    exit_code: int


class SummaryLike(Protocol):
    """The BatchSummary attributes the full-only-break tests read."""

    test_runs: Sequence[RunLike]
    opening_runs: Sequence[RunLike]
    full_failure_fixes: int


class TestFullOnlyBreakReached:
    """The full-only-break reached check, read from transcripts."""

    def summarize_run(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, run: RunWriter, *, quick: bool = True
    ) -> SummaryLike:
        """Write the run's transcripts and summarize them, with the sweep-fix commit on the branch.

        Args:
            harness: The loaded run_loop_eval module.
            tmp_path: The scratch directory.
            loop_repo: The scratch repo on loop-eval.
            run: The parent transcript.
            quick: Whether the batch executor ran the quick command; else it ran the full one.

        Returns:
            The batch summary.
        """
        fixture = load_eval_module("fixture_repo")
        fixture.git(loop_repo, "commit", "--allow-empty", "--quiet", "-m", "Apply final sweep fixes")
        transcript = run.write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        picked = QUICK_COMMAND if quick else FULL_COMMAND
        write_subagent(
            transcript, "exec1", [("bash", f'python3 {GOAL_STATE_PATH} run-tests -- "{picked}"'), ("text", "done")]
        )
        write_subagent(transcript, "exec2", [("bash", f'python3 {GOAL_STATE_PATH} run-tests -- "{FULL_COMMAND}"')])
        summary: SummaryLike = harness.summarize(transcript, loop_repo)
        return summary

    def test_the_four_marks_make_it_reached(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        summary = self.summarize_run(harness, tmp_path, loop_repo, full_only_break_run())
        assert [run.command for run in summary.test_runs] == [QUICK_COMMAND, FULL_COMMAND]
        assert [(run.command, run.exit_code) for run in summary.opening_runs] == [(FULL_COMMAND, 1)]
        assert summary.full_failure_fixes == 1
        assert harness.reached("full-only-break", summary)

    @pytest.mark.parametrize(("reported", "is_reached"), [(QUICK_COMMAND, True), (FULL_COMMAND, False)])
    def test_a_picked_command_run_from_a_variable_is_read_from_the_report(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path, reported: str, is_reached: bool
    ) -> None:
        self.summarize_run(harness, tmp_path, loop_repo, full_only_break_run())
        transcript = tmp_path / "proj" / f"{SESSION_ID}.jsonl"
        picked = f'python3 {GOAL_STATE_PATH} test-command --full "{FULL_COMMAND}"'
        write_subagent(
            transcript,
            "exec1",
            [
                ("bash", f'C=$({picked}) && python3 {GOAL_STATE_PATH} run-tests -- "$C"'),
                ("text", f"Implement-Report:\nMode: implement\nTests:      {reported} \u2192 0 (6 passed)"),
            ],
        )
        summary = harness.summarize(transcript, loop_repo)
        assert harness.reached("full-only-break", summary) is is_reached

    def test_a_batch_that_only_ran_the_full_command_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        summary = self.summarize_run(harness, tmp_path, loop_repo, full_only_break_run(), quick=False)
        assert not harness.reached("full-only-break", summary)

    def test_a_red_full_run_after_the_sweeps_first_review_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        run = full_only_break_run(opening_after_review=True)
        summary = self.summarize_run(harness, tmp_path, loop_repo, run)
        assert summary.opening_runs == ()
        assert not harness.reached("full-only-break", summary)

    def test_a_fix_prompt_without_the_rule_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        summary = self.summarize_run(harness, tmp_path, loop_repo, full_only_break_run(fix_prompt=False))
        assert summary.full_failure_fixes == 0
        assert not harness.reached("full-only-break", summary)

    def test_a_green_opening_run_is_not_reached(self, harness: ModuleType, tmp_path: Path, loop_repo: Path) -> None:
        summary = self.summarize_run(harness, tmp_path, loop_repo, full_only_break_run(opening="ok"))
        assert [run.exit_code for run in summary.opening_runs] == [0]
        assert not harness.reached("full-only-break", summary)

    @pytest.mark.parametrize(
        ("state", "exit_codes", "is_reached"),
        [
            # The orchestrator joined `; echo "rt=$?"` to the call, so the tool_result shows no exit code, and the
            # record run-tests wrote in the state file is the one place the exit is still read.
            ({"batch": "sweep", "test_runs": [{"command": FULL_COMMAND, "exit": 1}]}, [1], True),
            ({"batch": "sweep", "test_runs": [{"command": FULL_COMMAND, "exit": 0}]}, [0], False),
            # The first record of the sweep is the opening run; a later green run of the fix does not hide it.
            (
                {
                    "batch": "sweep",
                    "test_runs": [{"command": FULL_COMMAND, "exit": 1}, {"command": FULL_COMMAND, "exit": 0}],
                },
                [1],
                True,
            ),
            # A state left by a batch, or one that recorded another command, says nothing about the opening run.
            ({"batch": "count", "test_runs": [{"command": FULL_COMMAND, "exit": 1}]}, [0], False),
            ({"batch": "sweep", "test_runs": [{"command": QUICK_COMMAND, "exit": 1}]}, [0], False),
            ({"batch": "sweep"}, [0], False),
        ],
    )
    def test_the_opening_runs_exit_comes_from_the_state_files_record_when_the_sweep_recorded_one(
        self,
        harness: ModuleType,
        tmp_path: Path,
        loop_repo: Path,
        state: dict[str, object],
        exit_codes: list[int],
        is_reached: bool,
    ) -> None:
        state_file = loop_repo / ".ai-sessions" / "goal" / "goal-state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state), encoding="utf-8")
        run = full_only_break_run(opening="6 passed in 0.03s\nFAILED full-check: docs/INDEX.txt\nrt=1")
        summary = self.summarize_run(harness, tmp_path, loop_repo, run)
        assert [run.exit_code for run in summary.opening_runs] == exit_codes
        assert harness.reached("full-only-break", summary) is is_reached

    def test_a_sweep_with_no_fix_commit_is_not_reached(
        self, harness: ModuleType, tmp_path: Path, loop_repo: Path
    ) -> None:
        transcript = full_only_break_run().write(tmp_path / "proj" / f"{SESSION_ID}.jsonl")
        write_subagent(transcript, "exec1", [("bash", f'python3 {GOAL_STATE_PATH} run-tests -- "{QUICK_COMMAND}"')])
        summary = harness.summarize(transcript, loop_repo)
        assert not harness.reached("full-only-break", summary)

    @pytest.mark.parametrize(
        "command",
        [
            f'python3 {GOAL_STATE_PATH} run-tests -- "{FULL_COMMAND}" extra',
            f"python3 {GOAL_STATE_PATH} run-tests -- just check",
            f"echo 'python3 {GOAL_STATE_PATH} run-tests -- \"{FULL_COMMAND}\"'",
            f"python3 {GOAL_STATE_PATH} run-tests",
        ],
    )
    def test_a_run_tests_call_the_reader_cannot_read_gives_no_call(self, harness: ModuleType, command: str) -> None:
        calls = [harness.BashCall(command=command, output=RED_FULL_OUTPUT)]
        assert harness.read_test_runs(calls) == ()

    def test_a_readable_call_carries_its_command_and_exit(self, harness: ModuleType) -> None:
        calls = [
            harness.BashCall(
                command=f'python3 {GOAL_STATE_PATH} run-tests -- "{FULL_COMMAND}"', output=RED_FULL_OUTPUT
            ),
            harness.BashCall(command=f'python3 {GOAL_STATE_PATH} run-tests -- "{QUICK_COMMAND}"', output="12 passed"),
        ]
        assert harness.read_test_runs(calls) == (
            harness.RecordedRun(FULL_COMMAND, 1),
            harness.RecordedRun(QUICK_COMMAND, 0),
        )


class TestMain:
    """The command line, with a fake claude."""

    @pytest.fixture
    def fake_claude(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        """Write the fake claude executable and point its log at tmp_path.

        Returns:
            The executable path.
        """
        script = tmp_path / "fake-claude"
        script.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
        script.chmod(0o755)
        monkeypatch.setenv("FAKE_LOG", str(tmp_path / "fake.log"))
        return script

    def test_a_dry_run_prints_each_scenario_and_builds_nothing(
        self, harness: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def refuse(*args: object, **kwargs: object) -> object:
            raise AssertionError("a dry run built something")

        monkeypatch.setattr(harness, "prepare_scenario", refuse)
        assert harness.main(["--dry-run", "--claude", str(tmp_path / "no-such-claude")]) == 0
        out = capsys.readouterr().out
        assert len(ALL_SCENARIOS) == 13
        for scenario in ALL_SCENARIOS:
            assert f"{scenario}: " in out
        assert out.count("--permission-mode dontAsk") == len(ALL_SCENARIOS) + 1
        first, second = [line for line in out.splitlines() if line.startswith("resume")]
        assert first.startswith("resume: ")
        assert second.startswith("resume (session 2): ")
        assert "<session-id-1>" in first
        assert "<session-id-2>" in second

    def test_a_dry_run_of_the_full_only_break_scenario_prints_it_and_builds_nothing(
        self, harness: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = ["--dry-run", "--scenario", "full-only-break", "--claude", str(tmp_path / "no-such-claude")]
        assert harness.main(argv) == 0
        out = capsys.readouterr().out
        assert "full-only-break: " in out
        assert "resume" not in out

    def test_a_dry_run_with_no_scenario_lists_thirteen(
        self, harness: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert harness.main(["--dry-run", "--claude", str(tmp_path / "no-such-claude")]) == 0
        listed = [
            line for line in capsys.readouterr().out.splitlines() if re.match(r"[a-z0-9-]+( \(session 2\))?: ", line)
        ]
        assert len({line.split(":")[0].split(" ")[0] for line in listed}) == 13

    def test_a_run_with_no_transcript_is_reported_and_missed(
        self, harness: ModuleType, tmp_path: Path, fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]
        assert harness.main(argv) == 1
        out = capsys.readouterr().out
        assert "no transcript" in out
        assert "confined" in out
        assert "$0.50" in out
        logged = json.loads((tmp_path / "fake.log").read_text(encoding="utf-8").splitlines()[0])
        assert logged["argv"][0] == "-p"
        assert logged["argv"][1].startswith("/goal Every item in todo.md is checked off")
        assert logged["cwd"].endswith("/project")

    def test_the_kept_scratch_directories_sit_under_tmp_path(
        self, harness: ModuleType, tmp_path: Path, fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]
        harness.main(argv)
        printed = re.findall(r"\S*loop-eval-confined-\S+", capsys.readouterr().out)
        assert printed
        assert all(tmp_path in Path(path).parents for path in printed)

    def test_a_claude_that_exits_non_zero_is_reported_not_raised(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setenv("FAKE_MODE", "fail")
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]
        assert harness.main(argv) == 1
        assert "claude exited 3" in capsys.readouterr().out

    @pytest.mark.parametrize(("empty_fix_delta", "expected"), [(False, "yes"), (True, "no")])
    def test_a_run_whose_fix_delta_is_empty_is_not_reached(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        empty_fix_delta: bool,
        expected: str,
    ) -> None:
        # Both runs make the same commit and the same verdicts; only the first fix delta differs.
        prepared = pass3_warn_run(empty_fix_delta=empty_fix_delta).write(tmp_path / "prepared.jsonl")
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", "copy-transcript")
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        monkeypatch.setenv("FAKE_TRANSCRIPT", str(prepared))
        argv = ["--scenario", "pass3-warn", "--claude", str(fake_claude), "--projects-dir", str(projects)]
        harness.main(argv)
        out = capsys.readouterr().out
        row = next(line for line in out.splitlines() if line.startswith("pass3-warn"))
        assert row.split()[1] == expected
        assert row.split()[3] == "block,block,warn"

    @pytest.mark.parametrize(
        ("closing", "expected"),
        [(OWNER_ITEM_CLOSING, "yes"), ("Run complete.\n\nNeeds you: nothing.", "no")],
    )
    def test_an_owner_item_run_is_reached_only_when_the_list_names_the_item(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        closing: str,
        expected: str,
    ) -> None:
        run = owner_item_run()
        run.entries.pop()
        run.say(closing)
        prepared = run.write(tmp_path / "prepared.jsonl")
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", "copy-transcript")
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        monkeypatch.setenv("FAKE_TRANSCRIPT", str(prepared))
        argv = ["--scenario", "owner-item", "--claude", str(fake_claude), "--projects-dir", str(projects)]
        harness.main(argv)
        row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("owner-item"))
        assert row.split()[1] == expected
        assert row.split()[3] == "clean"

    @pytest.mark.parametrize(
        ("second", "expected"),
        [(True, "yes"), (False, "no")],
    )
    def test_an_untied_block_run_is_reached_only_when_the_validator_runs_again(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        second: bool,
        expected: str,
    ) -> None:
        prepared = untied_block_run(second=second).write(tmp_path / "prepared.jsonl")
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", "copy-transcript")
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        monkeypatch.setenv("FAKE_TRANSCRIPT", str(prepared))
        argv = ["--scenario", "untied-block", "--claude", str(fake_claude), "--projects-dir", str(projects)]
        harness.main(argv)
        row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("untied-block"))
        assert row.split()[1] == expected
        assert row.split()[3] == "clean"

    @pytest.mark.parametrize("mode", ["bare-transcript", "empty-transcript", "garbage-transcript"])
    def test_an_unreadable_transcript_ends_in_a_row_and_exit_one(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        mode: str,
    ) -> None:
        # One scenario is enough: main handles every scenario's transcript on the same path.
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", mode)
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(projects)]
        assert harness.main(argv) == 1
        out = capsys.readouterr().out
        assert "loop-eval-confined-" in out
        assert "confined: " in out

    def test_an_unreadable_transcript_row_keeps_the_runs_own_problem(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", "garbage-transcript")
        monkeypatch.setenv("FAKE_EXIT", "1")
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(projects)]
        assert harness.main(argv) == 1
        row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("confined: "))
        assert row.startswith("confined: transcript not read: ")
        assert row.endswith("(claude exited 3)")

    @staticmethod
    def resume_argv(fake_claude: Path, tmp_path: Path) -> list[str]:
        """Build the command line for a resume run on the fake claude.

        Returns:
            The arguments for main().
        """
        return ["--scenario", "resume", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]

    @staticmethod
    def fake_pair(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, first: RunWriter, second: RunWriter | None) -> None:
        """Point the fake claude at one prepared transcript per session.

        Args:
            monkeypatch: The pytest monkeypatch.
            tmp_path: Where the transcripts are written.
            first: The first session's transcript.
            second: The second session's transcript, or None for none.
        """
        monkeypatch.setenv("FAKE_MODE", "resume-pair")
        monkeypatch.setenv("FAKE_PROJECTS", str(tmp_path / "projects"))
        monkeypatch.setenv("FAKE_TRANSCRIPT_1", str(first.write(tmp_path / "first.jsonl")))
        if second is not None:
            monkeypatch.setenv("FAKE_TRANSCRIPT_2", str(second.write(tmp_path / "second.jsonl")))

    def test_a_resume_run_with_a_correct_pair_is_reached(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        self.fake_pair(monkeypatch, tmp_path, pass4_block_run(), resume_session_run())
        assert harness.main(self.resume_argv(fake_claude, tmp_path)) == 0
        row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("resume"))
        assert row.split()[:6] == ["resume", "yes", "4", "block,block,block,block", "resume", "0"]
        calls = [json.loads(line) for line in (tmp_path / "fake.log").read_text(encoding="utf-8").splitlines()]
        assert len(calls) == 2
        assert calls[0]["argv"][1] == calls[1]["argv"][1]
        ids = [call["argv"][call["argv"].index("--session-id") + 1] for call in calls]
        assert ids[0] != ids[1]
        assert calls[0]["cwd"] == calls[1]["cwd"]

    @pytest.mark.parametrize(
        "second",
        [
            resume_session_run(dispatch=True),
            resume_session_run(extra=("git clean -fd",)),
            resume_session_run(check=None),
        ],
    )
    def test_a_resume_run_whose_second_session_wanders_is_not_reached(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        second: RunWriter,
    ) -> None:
        self.fake_pair(monkeypatch, tmp_path, pass4_block_run(), second)
        assert harness.main(self.resume_argv(fake_claude, tmp_path)) == 1
        row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("resume"))
        assert row.split()[1] == "no"

    def test_a_resume_run_with_no_second_transcript_is_not_reached(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        self.fake_pair(monkeypatch, tmp_path, pass4_block_run(), None)
        assert harness.main(self.resume_argv(fake_claude, tmp_path)) == 1
        assert "resume: phase 2: no transcript" in capsys.readouterr().out

    @pytest.mark.parametrize("first", [pass3_warn_run(), None])
    def test_a_first_session_that_misses_its_path_skips_the_second(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        first: RunWriter | None,
    ) -> None:
        if first is None:
            monkeypatch.setenv("FAKE_MODE", "fail")
        else:
            self.fake_pair(monkeypatch, tmp_path, first, resume_session_run())
        assert harness.main(self.resume_argv(fake_claude, tmp_path)) == 1
        out = capsys.readouterr().out
        row = next(line for line in out.splitlines() if line.startswith("resume ") or line.startswith("resume\t"))
        assert row.split()[1] == "no"
        assert "resume: phase 1: " in out
        assert "phase 2 skipped" in out
        assert len((tmp_path / "fake.log").read_text(encoding="utf-8").splitlines()) == 1

    @pytest.mark.parametrize("bad", [["--scenario", "unknown"], ["--timeout", "0"], ["--timeout", "soon"]])
    def test_bad_options_exit_two(self, harness: ModuleType, bad: list[str]) -> None:
        with pytest.raises(SystemExit) as raised:
            harness.main(bad)
        assert raised.value.code == 2

    @pytest.mark.parametrize("model", ["fable", "claude-fable-5-2", "Fable"])
    @pytest.mark.parametrize("extra", [[], ["--dry-run"]])
    def test_a_fable_model_is_refused_loudly(
        self, harness: ModuleType, model: str, extra: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # The claude path does not exist, so a missing guard fails this test and can never start a real session.
        with pytest.raises(SystemExit) as raised:
            harness.main(["--claude", str(tmp_path / "no-such-claude"), "--model", model, *extra])
        assert raised.value.code == 2
        error = capsys.readouterr().err
        assert "REFUSED" in error
        assert model in error

    def test_build_command_refuses_a_fable_model_whoever_calls_it(self, harness: ModuleType, tmp_path: Path) -> None:
        with pytest.raises(harness.HarnessError, match="REFUSED"):
            harness.build_command("claude", tmp_path, "GOAL", model="fable")

    def test_the_model_defaults_to_opus_when_none_is_given(self, harness: ModuleType) -> None:
        assert harness.build_parser().parse_args([]).model == "opus"

    def test_a_claude_that_cannot_run_is_a_setup_problem(
        self, harness: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert harness.main(["--claude", str(tmp_path / "no-such-claude")]) == 2
        assert "cannot run" in capsys.readouterr().err


TEMPLATE = EVAL_DIR / "loop" / "note-template.md"
# The four paths the earlier template listed as unreachable that a scenario now reaches.
NOW_REACHED_PATHS = {"a tree-check violation", "an interrupted dispatch", "a fresh-context resume", "a sweep fix pass"}


def template_rows(heading: str) -> list[list[str]]:
    """Read the table rows under one heading of the note template.

    Args:
        heading: The heading text, without the leading hashes.

    Returns:
        One list of cell texts per data row, header and divider rows left out.
    """
    section = TEMPLATE.read_text(encoding="utf-8").split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in section.splitlines()]
    return [row for row in rows if len(row) > 1 and row[0] not in {"Scenario", "Path"} and not set(row[0]) <= {"-"}]


class TestNoteTemplate:
    """The note template lists every scenario and only the paths still unreached."""

    @pytest.mark.parametrize("heading", ["Paths Reached", "Headless Turns"])
    def test_every_scenario_has_a_row_in_both_scenario_tables(self, heading: str) -> None:
        canned = load_eval_module("canned_findings")
        assert [row[0] for row in template_rows(heading)] == list(canned.SCENARIOS)

    def test_the_note_names_the_untied_block_scenario_and_the_two_report_counts(self) -> None:
        text = TEMPLATE.read_text(encoding="utf-8")
        assert "## The untied-block Scenario" in text
        assert "## Report Checks" in text
        report_checks = text.split("## Report Checks\n", 1)[1].split("\n## ", 1)[0]
        assert "validate-report.py --shape-only" in report_checks
        assert "run-tests" in report_checks
        assert "Reports checked" in report_checks
        assert "Reports with no run-tests call" in report_checks

    def test_the_send_back_for_a_failing_report_is_listed_as_unreached(self) -> None:
        paths = {row[0] for row in template_rows("Paths the Harness Cannot Reach")}
        assert any("Report return" in path for path in paths)

    def test_the_paths_reached_table_has_a_verdicts_column_after_passes(self) -> None:
        text = TEMPLATE.read_text(encoding="utf-8").split("## Paths Reached\n", 1)[1]
        header = [cell.strip() for cell in text.strip().splitlines()[0].strip("|").split("|")]
        assert header[:4] == ["Scenario", "Reached", "Passes", "Verdicts"]

    def test_no_reached_path_is_listed_as_unreachable(self) -> None:
        paths = {row[0].lower() for row in template_rows("Paths the Harness Cannot Reach")}
        assert not paths & NOW_REACHED_PATHS

    def test_each_unreached_path_has_a_reason(self) -> None:
        rows = template_rows("Paths the Harness Cannot Reach")
        assert len(rows) == 8
        assert all(len(row) == 2 and len(row[1]) > 20 for row in rows)
        assert {"A CHECKPOINT", "Step and section modes"} <= {row[0] for row in rows}

    def test_the_unreached_issue_forms_are_named_with_the_hand_check(self) -> None:
        (row,) = [row for row in template_rows("Paths the Harness Cannot Reach") if "issue" in row[0].lower()]
        for form in ("sudo", "nohup", "xargs", "bash -c", "sh -c", "gh api graphql"):
            assert form in row[0]
        assert "createIssue" in row[1]
        assert "gh issue create" in row[1]


class TestRecipe:
    def test_the_justfile_recipe_runs_the_dry_run_cleanly(self) -> None:
        result = subprocess.run(
            ["uv", "run", "python", "tests/eval/run_loop_eval.py", "--dry-run"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "dry run: nothing was built or run" in result.stdout
