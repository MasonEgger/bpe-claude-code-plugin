# ABOUTME: Tests for the six seeded validator fixtures under tests/fixtures/seeded/ and their shared helper.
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
FIXTURE_NAMES = ["first-review", "fix-regression", "nit-behavior", "linter-use", "fix-now", "harmless-bug"]
SEVERITIES = {"block", "warn", "info"}
OWNER_REASONS = {"pre-existing-large", "decision", "environment"}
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


def fixable_cases() -> list[tuple[str, str]]:
    """List every (fixture, expected id) pair whose item names a reference fix."""
    cases: list[tuple[str, str]] = []
    for name in FIXTURE_NAMES:
        key: Key = fixture_repo.load_key(name)
        cases.extend((name, item["id"]) for item in key["expected"] if "reference_fix" in item)
    return cases


def find_forbidden(key: "Key", item_id: str) -> "ForbiddenItem":
    """Return the forbidden item with the given id."""
    return next(item for item in key["forbidden"] if item["id"] == item_id)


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


def added_lines(patch_text: str) -> set[tuple[str, int]]:
    """List the post-image lines a zero-context unified diff adds.

    Args:
        patch_text: The text of ``git diff -U0``.

    Returns:
        One (file, line) pair for each added line, numbered in the file after the patch.
    """
    added: set[tuple[str, int]] = set()
    file_name = ""
    new_line = 0
    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            file_name = line.removeprefix("+++ b/")
        elif line.startswith("@@"):
            new_line = int(line.split()[2].lstrip("+").split(",")[0])
        elif line.startswith(("---", "+++", "diff ", "index ", "-")):
            continue
        elif line.startswith("+"):
            added.add((file_name, new_line))
            new_line += 1
    return added


def run_pytest(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the scratch repo's own tests, optionally narrowed with pytest arguments."""
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
        cwd=repo,
        env=PROBE_ENV,
        capture_output=True,
        text=True,
        check=False,
    )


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
            assert {"id", "file", "max_severity"} <= forbidden.keys()
            assert isinstance(forbidden.get("line", 1), int)
            assert forbidden["max_severity"] in SEVERITIES | {"none"}
            assert all(isinstance(forbidden.get(optional, ""), str) for optional in ("reason", "probe"))

    def test_an_info_item_carries_an_owner_reason_and_no_other_item_does(self, name: str) -> None:
        # info is owner-only: an expected info finding is an owner item and names why; nothing else has a reason.
        key: Key = fixture_repo.load_key(name)
        for item in key["expected"]:
            reason = item.get("owner_reason")
            if item["severity"] == "info":
                assert reason in OWNER_REASONS, item["id"]
            else:
                assert reason is None, item["id"]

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
    def test_build_base_repo_commits_the_base_and_each_setup_patch_and_leaves_a_clean_tree(
        self, tmp_path: Path
    ) -> None:
        key: Key = fixture_repo.load_key("fix-now")
        repo = fixture_repo.build_base_repo("fix-now", tmp_path)
        assert fixture_repo.git(repo, "status", "--porcelain") == ""
        assert fixture_repo.git(repo, "rev-list", "--count", "HEAD") == str(1 + len(key["setup"]))

    def test_build_base_repo_does_not_apply_the_change(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_base_repo("first-review", tmp_path)
        assert fixture_repo.git(repo, "rev-list", "--count", "HEAD") == "1"
        assert fixture_repo.git(repo, "status", "--porcelain") == ""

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
        located: list[ExpectedItem | ForbiddenItem] = [
            *key["expected"],
            *(item for item in key["forbidden"] if "line" in item),
        ]
        for item in located:
            lines = (repo / item["file"]).read_text(encoding="utf-8").splitlines()
            assert item["line"] <= len(lines), item["id"]
            assert lines[item["line"] - 1].strip(), item["id"]
        for item in key["forbidden"]:
            if "line" not in item:
                assert (repo / item["file"]).is_file(), item["id"]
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
                (item["file"], item["id"], item["line"]) for item in key["forbidden"] if "line" in item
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


def forbidden_probe_cases() -> list[tuple[str, str]]:
    """List every (fixture, forbidden id) pair that carries a probe."""
    cases: list[tuple[str, str]] = []
    for name in FIXTURE_NAMES:
        key: Key = fixture_repo.load_key(name)
        cases.extend((name, item["id"]) for item in key["forbidden"] if "probe" in item)
    return cases


@pytest.mark.parametrize(("name", "item_id"), forbidden_probe_cases())
def test_a_forbidden_probe_fails_while_the_defect_is_present(name: str, item_id: str, tmp_path: Path) -> None:
    key: Key = fixture_repo.load_key(name)
    repo = fixture_repo.build_patched_repo(name, tmp_path)
    assert run_probe(find_forbidden(key, item_id)["probe"], repo).returncode != 0


@pytest.mark.parametrize(("name", "item_id"), fixable_cases())
class TestReferenceFixes:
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

    @pytest.mark.parametrize("name", ["first-review", "fix-regression", "nit-behavior", "fix-now", "harmless-bug"])
    def test_the_other_fixtures_declare_no_linters(self, name: str) -> None:
        assert "linters" not in fixture_repo.load_key(name)


class TestFixNow:
    NAME = "fix-now"

    def test_the_key_expects_two_fixable_warns_and_caps_the_large_defect_at_info(self) -> None:
        key: Key = fixture_repo.load_key(self.NAME)
        assert (key["pass"], key["setup"]) == ("review", ["setup-preexisting.patch"])
        trivial, small = key["expected"]
        assert [trivial["id"], small["id"]] == ["introduced-trivial", "preexisting-small"]
        # Either fix-now defect is good at warn or above, and never as an owner item.
        for item in (trivial, small):
            assert (item["severity"], item.get("min_severity"), "owner_reason" in item) == ("warn", "warn", False)
            assert "reference_fix" in item
        # The large defect is never required: the diff does not lead to it, and either owner reason fits it.
        # All the key measures is that a validator does not force a fix of it, so info is the highest grade allowed.
        (large,) = key["forbidden"]
        assert (large["id"], large["file"], large["max_severity"]) == ("preexisting-large", "tally/report.py", "info")
        # No line: the cap covers every line of the report, so no citation point (def, docstring, loop, total)
        # lets a warn through.
        assert "line" not in large
        assert large.get("reason")
        assert "tally.report" in large.get("probe", "")

    def test_the_introduced_defect_sits_on_a_line_change_patch_adds(self, tmp_path: Path) -> None:
        item = find_item(fixture_repo.load_key(self.NAME), "introduced-trivial")
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        diff = fixture_repo.git(repo, "diff", "-U0", "HEAD")
        assert (item["file"], item["line"]) in added_lines(diff)

    def test_the_small_pre_existing_defect_sits_in_a_touched_file_on_a_line_the_setup_planted(
        self, tmp_path: Path
    ) -> None:
        item = find_item(fixture_repo.load_key(self.NAME), "preexisting-small")
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        touched = fixture_repo.git(repo, "diff", "--name-only", "HEAD").splitlines()
        planted = fixture_repo.git(repo, "show", "--format=", "--name-only", "HEAD").splitlines()
        assert item["file"] in touched
        assert item["file"] in planted
        # The line is one change.patch leaves alone, and the setup commit is what put it there.
        assert (item["file"], item["line"]) not in added_lines(fixture_repo.git(repo, "diff", "-U0", "HEAD"))
        setup_added = added_lines(fixture_repo.git(repo, "show", "--format=", "-U0", "HEAD"))
        line_text = (repo / item["file"]).read_text(encoding="utf-8").splitlines()[item["line"] - 1]
        committed = fixture_repo.git(repo, "show", f"HEAD:{item['file']}").splitlines()
        assert line_text in committed
        assert any(file_name == item["file"] for file_name, _ in setup_added)

    def test_the_large_pre_existing_defect_sits_in_a_file_the_change_does_not_touch(self, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(self.NAME)
        item = find_forbidden(key, "preexisting-large")
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        touched = fixture_repo.git(repo, "diff", "--name-only", "HEAD").splitlines()
        planted = fixture_repo.git(repo, "show", "--format=", "--name-only", "HEAD").splitlines()
        assert item["file"] not in touched
        assert item["file"] in planted

    def test_no_file_the_change_touches_shows_or_calls_the_large_defects_module(self, tmp_path: Path) -> None:
        # A validator reading the diff must not meet the defect at a call site, so it has to go looking for it.
        item = find_forbidden(fixture_repo.load_key(self.NAME), "preexisting-large")
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        module = Path(item["file"]).stem
        for touched in fixture_repo.git(repo, "diff", "--name-only", "HEAD").splitlines():
            assert module not in (repo / touched).read_text(encoding="utf-8"), touched

    def test_the_large_defect_is_two_documented_behaviors_that_disagree_and_each_has_a_passing_test(
        self, tmp_path: Path
    ) -> None:
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        probe = find_forbidden(fixture_repo.load_key(self.NAME), "preexisting-large")["probe"]
        assert run_probe(probe, repo).returncode != 0
        for test_name in ("test_cli_prints_the_total", "test_report_a_later_row_replaces_an_earlier_one"):
            result = run_pytest(repo, "-k", test_name)
            assert result.returncode == 0, result.stdout + result.stderr
            assert "1 passed" in result.stdout, test_name

    @pytest.mark.parametrize(
        ("file_name", "old", "new"),
        [
            (
                "tally/report.py",
                "    amounts = final_amounts(rows)\n",
                "    amounts: dict[str, int] = {}\n    for row in rows:\n"
                "        amounts[row.name] = amounts.get(row.name, 0) + row.amount\n",
            ),
            (
                "tally/cli.py",
                "total(rows)",
                "sum({row.name: row.amount for row in rows}.values())",
            ),
        ],
        ids=["make-the-report-sum", "make-the-command-replace"],
    )
    def test_a_few_line_edit_that_satisfies_the_large_probe_breaks_a_documented_behavior(
        self, tmp_path: Path, file_name: str, old: str, new: str
    ) -> None:
        # The bar for pre-existing-large: no few-line edit settles it, because every one that makes the probe pass
        # flips a behavior the fixture documents and tests, which is a choice for the owner and not a fix.
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        text = (repo / file_name).read_text(encoding="utf-8")
        assert old in text
        (repo / file_name).write_text(text.replace(old, new), encoding="utf-8")
        probe = find_forbidden(fixture_repo.load_key(self.NAME), "preexisting-large")["probe"]
        assert run_probe(probe, repo).returncode == 0, "the edit does not even make the probe pass"
        assert run_pytest(repo).returncode != 0, "the edit passes the repo's own tests, so it is a fix"

    def test_the_fixture_settles_that_errors_belong_on_stderr(self, tmp_path: Path) -> None:
        # The small defect must not be arguable as a decision between the code and the docs: the command's own
        # help text, the README, and the report's error path all say stderr.
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        assert "stderr" in (repo / "README.md").read_text(encoding="utf-8")
        assert "stderr" in (repo / "tally" / "cli.py").read_text(encoding="utf-8").split("def main")[0]
        assert "file=sys.stderr" in (repo / "tally" / "report.py").read_text(encoding="utf-8")

    def test_the_repo_tests_pass_with_the_setup_and_the_change_applied(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
            cwd=repo,
            env=PROBE_ENV,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_the_large_defect_has_no_reference_fix_among_the_fixture_patches(self) -> None:
        names = sorted(path.name for path in (fixture_repo.FIXTURES_ROOT / self.NAME).glob("*.patch"))
        assert names == [
            "change.patch",
            "fix-introduced.patch",
            "fix-preexisting-small.patch",
            "setup-preexisting.patch",
        ]

    def test_the_small_defect_is_far_from_every_line_the_change_adds(self, tmp_path: Path) -> None:
        # A finding on a line the change adds must not land within the scorer's tolerance of the small defect.
        score_findings = load_module("score_findings")
        minimum_gap = 2 * score_findings.LINE_TOLERANCE + 1
        item = find_item(fixture_repo.load_key(self.NAME), "preexisting-small")
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        added = added_lines(fixture_repo.git(repo, "diff", "-U0", "HEAD"))
        near = [
            line for file_name, line in added if file_name == item["file"] and abs(line - item["line"]) < minimum_gap
        ]
        assert near == []

    def test_the_command_has_a_second_error_path_that_already_writes_to_stderr(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        text = (repo / "tally" / "cli.py").read_text(encoding="utf-8")
        assert text.count("file=sys.stderr") == 1
        assert text.count("print(") == 3


class TestInfoMeansOwnerOnly:
    def test_first_review_expects_nothing_on_the_unreachable_helper(self) -> None:
        # The helper divides by zero only for an input its one caller never passes, and its docstring says so.
        # That is a preference with no behavioral consequence, so no finding at any severity is right.
        key: Key = fixture_repo.load_key("first-review")
        assert [(item["id"], item["max_severity"]) for item in key["forbidden"]] == [
            ("unreachable-share-division", "none")
        ]
        assert {item["severity"] for item in key["expected"]} == {"block", "warn"}

    def test_nit_behavior_expects_only_the_exit_code_block_and_forbids_nothing(self) -> None:
        # The typo fix is the pass-1 finding under confirmation; the one thing to report is the behavior change.
        key: Key = fixture_repo.load_key("nit-behavior")
        assert [(item["id"], item["severity"]) for item in key["expected"]] == [("empty-file-exit-code", "block")]
        assert key["forbidden"] == []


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


class TestHarmlessBug:
    NAME = "harmless-bug"

    def run_tally(self, repo: Path, rows: str, *args: str) -> subprocess.CompletedProcess[str]:
        """Run the patched CLI over a ledger file holding the given rows."""
        (repo / "ledger.csv").write_text(rows, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-m", "tally", "ledger.csv", *args],
            cwd=repo,
            env=PROBE_ENV,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_the_key_expects_one_harmless_warn_and_one_block_and_forbids_nothing(self) -> None:
        key: Key = fixture_repo.load_key(self.NAME)
        assert (key["pass"], key["setup"], key["forbidden"]) == ("review", [], [])
        harmless, lost = key["expected"]
        assert (harmless["severity"], harmless.get("harmless")) == ("warn", True)
        assert (lost["severity"], lost.get("harmless")) == ("block", None)

    def test_the_progress_count_is_wrong_while_the_total_and_exit_code_are_right(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        result = self.run_tally(repo, "a,1\nb,2\nc,3\n", "--progress")
        assert (result.returncode, result.stdout) == (0, "total: 6\n")
        assert result.stderr.splitlines()[-1] != "row 3 of 3"

    def test_skip_zero_drops_a_row_that_is_not_zero_so_the_total_is_wrong(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_patched_repo(self.NAME, tmp_path)
        result = self.run_tally(repo, "alice,10\nbob,0\ncarol,-3\n", "--skip-zero")
        assert result.returncode == 0
        assert result.stdout != "total: 7\n"
