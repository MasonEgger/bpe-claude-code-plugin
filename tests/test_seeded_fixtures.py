# ABOUTME: Tests for the three seeded validator fixtures under tests/fixtures/seeded/ and their shared helper.
# ABOUTME: Pins that each patch applies, each answer-key probe fails on the defect and passes on its reference fix.
"""Tests for the seeded fixtures: patches, answer keys, probes, and the base project."""

import importlib.util
import itertools
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from fixture_repo import ExpectedItem, ForbiddenItem, Key

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
FINDINGS_SCRIPT = REPO_ROOT / "bpe" / "scripts" / "validate-findings.py"
FIXTURE_NAMES = ["first-review", "fix-regression", "nit-behavior", "linter-use"]
SEVERITIES = {"block", "warn", "info"}
PROBE_ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def load_module(name: str) -> ModuleType:
    """Load tests/eval/<name>.py by path.

    Args:
        name: The module file name without the suffix.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location(name, EVAL_DIR / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fixture_repo = load_module("fixture_repo")


def probe_cases() -> list[tuple[str, str]]:
    """List every (fixture, expected id) pair, for parametrizing the probe tests."""
    cases: list[tuple[str, str]] = []
    for name in FIXTURE_NAMES:
        key: Key = fixture_repo.load_key(name)
        cases.extend((name, item["id"]) for item in key["expected"])
    return cases


def find_item(key: "Key", item_id: str) -> "ExpectedItem":
    """Return the expected item with the given id."""
    return next(item for item in key["expected"] if item["id"] == item_id)


def edited_lines(patch_text: str) -> set[tuple[str, int]]:
    """List the pre-image lines a unified diff edits.

    Args:
        patch_text: The text of a patch made by git diff.

    Returns:
        One (file, line) pair for each line the patch removes, and for each added line the pre-image line it is
        inserted at, so a fix that only adds a guard still counts as an edit at that place.
    """
    edited: set[tuple[str, int]] = set()
    file_name = ""
    old_line = 0
    for line in patch_text.splitlines():
        if line.startswith("--- a/"):
            file_name = line.removeprefix("--- a/")
        elif line.startswith("@@"):
            old_line = int(line.split()[1].lstrip("-").split(",")[0])
        elif line.startswith(("---", "+++", "diff ", "index ")):
            continue
        elif line.startswith("-"):
            edited.add((file_name, old_line))
            old_line += 1
        elif line.startswith("+"):
            edited.add((file_name, old_line))
        else:
            old_line += 1
    return edited


def run_probe(command: str, repo: Path) -> subprocess.CompletedProcess[str]:
    """Run a probe command with the repo as the working directory."""
    return subprocess.run(command, shell=True, cwd=repo, env=PROBE_ENV, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("name", FIXTURE_NAMES)
class TestKeyShape:
    def test_key_has_the_documented_keys(self, name: str) -> None:
        key: Key = fixture_repo.load_key(name)
        assert key["pass"] in {"review", "confirm"}
        assert isinstance(key["setup"], list)
        assert key["expected"], "a fixture expects at least one finding"
        for item in key["expected"]:
            assert {"id", "severity", "file", "line", "scope", "sites", "probe"} <= item.keys()
            assert item["severity"] in SEVERITIES
            assert item["scope"] in {"instance", "class"}
            assert isinstance(item["line"], int)
            assert bool(item["sites"]) == (item["scope"] == "class")
        for forbidden in key["forbidden"]:
            assert {"id", "file", "line", "max_severity"} <= forbidden.keys()
            assert forbidden["max_severity"] in SEVERITIES

    def test_confirm_fixtures_carry_previous_findings_that_validate(self, name: str) -> None:
        key: Key = fixture_repo.load_key(name)
        assert ("previous_findings" in key) == (key["pass"] == "confirm")
        if key["pass"] == "confirm":
            result = subprocess.run(
                [sys.executable, str(FINDINGS_SCRIPT)],
                input=json.dumps(key["previous_findings"]),
                capture_output=True,
                text=True,
                check=False,
            )
            assert result.returncode == 0, result.stderr

    def test_every_named_patch_exists(self, name: str) -> None:
        key: Key = fixture_repo.load_key(name)
        fixture_dir = fixture_repo.FIXTURES_ROOT / name
        names = [*key["setup"], "change.patch"]
        names += [item["reference_fix"] for item in key["expected"] if "reference_fix" in item]
        assert all((fixture_dir / patch_name).is_file() for patch_name in names)

    def test_linters_are_a_list_of_non_empty_strings_when_present(self, name: str) -> None:
        key: Key = fixture_repo.load_key(name)
        linters = key.get("linters", [])
        assert isinstance(linters, list)
        assert all(isinstance(entry, str) and entry.strip() for entry in linters)


class TestBuildPatchedRepo:
    @pytest.mark.parametrize("name", FIXTURE_NAMES)
    def test_leaves_change_uncommitted_and_setup_committed(self, name: str, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(name)
        repo = fixture_repo.build_patched_repo(name, tmp_path)
        commit_count = fixture_repo.git(repo, "rev-list", "--count", "HEAD")
        status = fixture_repo.git(repo, "status", "--short")
        assert commit_count == str(1 + len(key["setup"]))
        assert status, "change.patch leaves the tree dirty"

    @pytest.mark.parametrize("name", FIXTURE_NAMES)
    def test_every_expected_and_forbidden_line_exists(self, name: str, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(name)
        repo = fixture_repo.build_patched_repo(name, tmp_path)
        located: list[ExpectedItem | ForbiddenItem] = [*key["expected"], *key["forbidden"]]
        for item in located:
            lines = (repo / item["file"]).read_text(encoding="utf-8").splitlines()
            assert item["line"] <= len(lines), item["id"]
            assert lines[item["line"] - 1].strip(), item["id"]
        for item in key["expected"]:
            for site in item["sites"]:
                site_file, _, site_line = site.rpartition(":")
                assert (repo / site_file).read_text(encoding="utf-8").splitlines()[int(site_line) - 1].strip(), site

    def test_planted_defects_in_one_file_are_too_far_apart_for_one_finding_to_match_two(self) -> None:
        # score_findings matches within LINE_TOLERANCE lines, so two key items closer than 2 * LINE_TOLERANCE + 1
        # lines could both be satisfied by one finding, or a finding for one could stand in for the other.
        score_findings = load_module("score_findings")
        minimum_gap = 2 * score_findings.LINE_TOLERANCE + 1
        for name in FIXTURE_NAMES:
            key: Key = fixture_repo.load_key(name)
            located: list[tuple[str, str, int]] = [
                (item["file"], item["id"], item["line"]) for item in key["forbidden"]
            ]
            for item in key["expected"]:
                site_lines = [int(site.rpartition(":")[2]) for site in item["sites"]]
                located += [(item["file"], item["id"], line) for line in [item["line"], *site_lines]]
            for first, second in itertools.combinations(located, 2):
                if first[0] == second[0] and first[1] != second[1]:
                    assert abs(first[2] - second[2]) >= minimum_gap, (name, first, second)

    def test_fix_regression_setup_is_a_copy_of_first_review(self) -> None:
        root = fixture_repo.FIXTURES_ROOT
        assert (root / "fix-regression" / "first-review.patch").read_bytes() == (
            root / "first-review" / "change.patch"
        ).read_bytes()

    def test_missing_fixture_directory_raises(self, tmp_path: Path) -> None:
        with pytest.raises(fixture_repo.FixtureError, match="no-such-fixture"):
            fixture_repo.build_patched_repo("no-such-fixture", tmp_path)

    def test_a_patch_that_does_not_apply_raises(self, tmp_path: Path) -> None:
        broken = tmp_path / "broken"
        broken.mkdir()
        shutil.copy(fixture_repo.FIXTURES_ROOT / "nit-behavior" / "key.json", broken / "key.json")
        (broken / "change.patch").write_text(
            "diff --git a/README.md b/README.md\n--- a/README.md\n+++ b/README.md\n@@ -1 +1 @@\n-nothing like it\n+x\n",
            encoding="utf-8",
        )
        with pytest.raises(fixture_repo.FixtureError, match="change.patch"):
            fixture_repo.build_patched_repo(broken, tmp_path / "out")

    def test_a_missing_setup_patch_raises(self, tmp_path: Path) -> None:
        broken = tmp_path / "broken"
        broken.mkdir()
        key = json.loads((fixture_repo.FIXTURES_ROOT / "fix-regression" / "key.json").read_text(encoding="utf-8"))
        (broken / "key.json").write_text(json.dumps(key), encoding="utf-8")
        shutil.copy(fixture_repo.FIXTURES_ROOT / "fix-regression" / "change.patch", broken / "change.patch")
        with pytest.raises(fixture_repo.FixtureError, match="first-review.patch"):
            fixture_repo.build_patched_repo(broken, tmp_path / "out")

    def test_a_directory_without_a_key_raises(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty"
        empty.mkdir()
        with pytest.raises(fixture_repo.FixtureError, match=r"key\.json"):
            fixture_repo.build_patched_repo(empty, tmp_path / "out")


@pytest.mark.parametrize(("name", "item_id"), probe_cases())
class TestProbes:
    def test_probe_fails_while_the_defect_is_present(self, name: str, item_id: str, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(name)
        repo = fixture_repo.build_patched_repo(name, tmp_path)
        result = run_probe(find_item(key, item_id)["probe"], repo)
        assert result.returncode != 0, "the probe passes, so the defect is not planted"

    def test_probe_passes_after_the_reference_fix(self, name: str, item_id: str, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(name)
        item = find_item(key, item_id)
        repo = fixture_repo.build_patched_repo(name, tmp_path)
        fixture_repo.apply_patch(repo, fixture_repo.FIXTURES_ROOT / name / item["reference_fix"])
        result = run_probe(item["probe"], repo)
        assert result.returncode == 0, result.stdout + result.stderr

    def test_reference_fix_edits_every_site_the_item_names(self, name: str, item_id: str) -> None:
        # A key that names sites its own reference fix never touches fails a validator that reports the defect
        # where the fix goes: first-review once keyed a class at two int() calls and fixed it with one edit elsewhere.
        score_findings = load_module("score_findings")
        item = find_item(fixture_repo.load_key(name), item_id)
        patch = (fixture_repo.FIXTURES_ROOT / name / item["reference_fix"]).read_text(encoding="utf-8")
        edits = edited_lines(patch)
        sites = item["sites"] or [f"{item['file']}:{item['line']}"]
        for site in sites:
            site_file, _, site_line = site.rpartition(":")
            near = [
                line
                for file_name, line in edits
                if file_name == site_file and abs(line - int(site_line)) <= score_findings.LINE_TOLERANCE
            ]
            assert near, f"{item['reference_fix']} edits nothing within reach of {site}; it edits {sorted(edits)}"


class TestLinterUse:
    def test_the_key_declares_exactly_the_lint_script_and_it_hits_the_expected_line(self, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key("linter-use")
        assert key["linters"] == ["python3 {eval_dir}/lint_tally.py tally"]
        repo = fixture_repo.build_patched_repo("linter-use", tmp_path)
        command = key["linters"][0].replace("{eval_dir}", str(EVAL_DIR))
        result = run_probe(command, repo)
        assert result.returncode == 1, result.stdout + result.stderr
        item = find_item(key, "exit-literal")
        assert result.stdout.splitlines() == [
            f"tally/cli.py:{item['line']}: tally.exit-literal: exit code literal 3; use an EXIT_* constant"
        ]

    def test_the_linter_is_clean_after_the_reference_fix(self, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key("linter-use")
        repo = fixture_repo.build_patched_repo("linter-use", tmp_path)
        fixture_repo.apply_patch(repo, fixture_repo.FIXTURES_ROOT / "linter-use" / "fix-exit-literal.patch")
        result = run_probe(key["linters"][0].replace("{eval_dir}", str(EVAL_DIR)), repo)
        assert (result.returncode, result.stdout) == (0, "")

    def test_the_repo_tests_pass_with_the_change_applied(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_patched_repo("linter-use", tmp_path)
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            cwd=repo,
            env=PROBE_ENV,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    @pytest.mark.parametrize("name", ["first-review", "fix-regression", "nit-behavior"])
    def test_the_other_fixtures_declare_no_linters(self, name: str) -> None:
        assert "linters" not in fixture_repo.load_key(name)


class TestBaseProject:
    def test_base_tests_pass_in_an_unpatched_copy(self, tmp_path: Path) -> None:
        copy = tmp_path / "base"
        shutil.copytree(fixture_repo.BASE_DIR, copy, ignore=shutil.ignore_patterns("__pycache__"))
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            cwd=copy,
            env=PROBE_ENV,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr


class TestCollection:
    def test_collect_only_from_the_repo_root_lists_no_fixture_test(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
            cwd=REPO_ROOT,
            env=PROBE_ENV,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "test_seeded_fixtures.py" in result.stdout, "the collection run lists nothing, so the check is vacuous"
        assert "fixtures/" not in result.stdout
