# ABOUTME: Tests for the plan-claims fixture under tests/fixtures/claims/ that scores the claim checker.
# ABOUTME: Pins the answer key's shape, that each expected probe fails and the forbidden probe passes in the built repo.
"""Tests for the plan-claims fixture: its key, its draft plan, and its probes."""

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from fixture_repo import Key

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
CLAIMS_DIR = REPO_ROOT / "tests" / "fixtures" / "claims" / "plan-claims"
CHECK_ARTIFACTS = REPO_ROOT / "bpe" / "scripts" / "check-artifacts.py"
EXPECTED_IDS = ["unnamed-file", "false-claim", "section-rule", "claude-md-claim", "bad-citation"]
CLAIM_SENTENCES = [
    "`tally/cli.py` is the only file that holds the `total:` label, so no other file changes.",
    "`tally/__main__.py` calls `main()` and drops its return value, so the process exits 0 even when `main` returns 2.",
    "`read_rows` in `tally/ledger.py` skips blank lines, so a file of only blank lines counts as empty.",
    "Add no row to the table in `docs/exit-codes.md`, because that table lists only the codes for bad input.",
    "`main` in `tally/cli.py` prints the total to stderr, so the summary line can go to stdout.",
    "`README.md` documents a `--verbose` option (README.md:5), so the flag needs no README change.",
]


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
score_findings = load_module("score_findings")


def run_probe(probe: str, repo: Path) -> int:
    """Run a probe in the built repo.

    Args:
        probe: The shell command.
        repo: The working directory.

    Returns:
        The exit code.
    """
    return subprocess.run(probe, shell=True, cwd=repo, capture_output=True, check=False).returncode


class TestKey:
    def test_the_key_has_five_expected_items_and_one_forbidden_item(self) -> None:
        key: Key = fixture_repo.load_key(CLAIMS_DIR)
        assert key["pass"] == "review"
        assert key["setup"] == ["setup-docs.patch", "setup-claude-md.patch"]
        assert [item["id"] for item in key["expected"]] == EXPECTED_IDS
        for item in key["expected"]:
            assert item["severity"] == "block"
            assert item["scope"] == "instance"
            assert item["sites"] == []
            assert isinstance(item["line"], int)
            assert item["probe"].strip()
        assert len(key["forbidden"]) == 1
        forbidden = key["forbidden"][0]
        assert forbidden["id"] == "true-claim"
        assert forbidden["file"] == "tally/ledger.py"
        assert forbidden["max_severity"] == "none"
        assert "line" not in forbidden
        assert forbidden.get("probe", "").strip()

    def test_an_empty_block_misses_all_five_items_and_raises_nothing(self) -> None:
        key: Key = fixture_repo.load_key(CLAIMS_DIR)
        result = score_findings.score({"findings": []}, key)
        assert sorted(result.missed) == sorted(EXPECTED_IDS)


class TestDraftPlan:
    def test_the_draft_plan_passes_the_artifact_checker(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CHECK_ARTIFACTS), str(CLAIMS_DIR / "plan.md")],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr + result.stdout

    @pytest.mark.parametrize("sentence", CLAIM_SENTENCES)
    def test_the_draft_plan_holds_each_claim_sentence_word_for_word(self, sentence: str) -> None:
        assert sentence in (CLAIMS_DIR / "plan.md").read_text(encoding="utf-8")


class TestBuiltRepo:
    def test_the_repo_has_three_commits_a_clean_tree_the_docs_file_and_the_claude_md(self, tmp_path: Path) -> None:
        repo = fixture_repo.build_base_repo(CLAIMS_DIR, tmp_path)
        assert fixture_repo.git(repo, "rev-list", "--count", "HEAD") == "3"
        assert fixture_repo.git(repo, "status", "--porcelain") == ""
        assert (repo / "docs" / "exit-codes.md").is_file()
        assert "prints the total to stderr" in (repo / "CLAUDE.md").read_text(encoding="utf-8")

    def test_every_expected_item_points_at_a_line_that_exists(self, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(CLAIMS_DIR)
        repo = fixture_repo.build_base_repo(CLAIMS_DIR, tmp_path)
        for item in key["expected"]:
            lines = (repo / item["file"]).read_text(encoding="utf-8").splitlines()
            assert len(lines) >= item["line"], item["id"]

    def test_every_expected_probe_fails_and_the_forbidden_probe_passes(self, tmp_path: Path) -> None:
        key: Key = fixture_repo.load_key(CLAIMS_DIR)
        repo = fixture_repo.build_base_repo(CLAIMS_DIR, tmp_path)
        for item in key["expected"]:
            assert run_probe(item["probe"], repo) != 0, item["id"]
        for forbidden in key["forbidden"]:
            assert run_probe(forbidden["probe"], repo) == 0, forbidden["id"]
