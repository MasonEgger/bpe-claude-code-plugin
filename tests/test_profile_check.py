# ABOUTME: Tests for bpe/hooks/profile-check.py, run as a subprocess with the hook JSON on stdin.
# ABOUTME: Pins the repo-root lookup (subdirectory, worktree .git file, outside a repo) and the fail-open exit.
"""Tests for the profile-check UserPromptSubmit hook.

Git is never invoked: the hook walks up the directory tree looking for `.git`, so the tests build
repos out of plain directories and files under tmp_path. That covers a subdirectory of a repo, a
worktree or submodule (a `.git` file), and a directory outside any repo. A missing git binary
cannot matter to the hook.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "bpe" / "hooks" / "profile-check.py"


def run_hook(stdin_text: str, home: Path) -> subprocess.CompletedProcess[str]:
    """Run the hook with a fake HOME so no real user-global profile is read.

    Args:
        stdin_text: The text to feed on stdin.
        home: The directory to use as HOME.

    Returns:
        The completed process.
    """
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH)], input=stdin_text, capture_output=True, text=True, env=env, check=False
    )


def invoke(prompt: str, cwd: Path, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    """Run the hook for one prompt and cwd, with an empty fake HOME under tmp_path."""
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return run_hook(json.dumps({"prompt": prompt, "cwd": str(cwd)}), home)


def make_profile(directory: Path) -> None:
    """Write an empty `.claude/bpe.local.md` under directory."""
    (directory / ".claude").mkdir(parents=True, exist_ok=True)
    (directory / ".claude" / "bpe.local.md").write_text("---\nactive_profile: x\n---\n")


def make_repo(tmp_path: Path) -> Path:
    """Create `<tmp_path>/repo` with a `.git` directory and a per-project profile."""
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    make_profile(repo)
    return repo


class TestRepoRootLookup:
    def test_subdirectory_of_the_repo_finds_the_repo_root_profile(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path)
        sub = repo / "sub" / "dir"
        sub.mkdir(parents=True)

        result = invoke("/bpe:plan", sub, tmp_path)

        assert result.returncode == 0
        output = json.loads(result.stdout)["hookSpecificOutput"]
        assert output["hookEventName"] == "UserPromptSubmit"
        assert "bpe skill 'plan'" in output["additionalContext"]

    def test_the_repo_root_itself_still_finds_the_profile(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path)

        result = invoke("/bpe:plan", repo, tmp_path)

        assert result.returncode == 0
        assert "bpe skill 'plan'" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_no_profile_file_anywhere_prints_nothing(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        (repo / ".git").mkdir(parents=True)

        result = invoke("/bpe:plan", repo, tmp_path)

        assert result.returncode == 0
        assert result.stdout == ""

    def test_a_profile_above_the_repo_root_is_not_read(self, tmp_path: Path) -> None:
        make_profile(tmp_path / "outer")
        repo = tmp_path / "outer" / "repo"
        (repo / ".git").mkdir(parents=True)

        result = invoke("/bpe:plan", repo, tmp_path)

        assert result.returncode == 0
        assert result.stdout == ""

    def test_outside_a_repo_the_cwd_profile_is_found(self, tmp_path: Path) -> None:
        plain = tmp_path / "plain"
        make_profile(plain)

        result = invoke("/bpe:plan", plain, tmp_path)

        assert result.returncode == 0
        assert "bpe skill 'plan'" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_a_git_file_marks_the_root_like_a_git_directory(self, tmp_path: Path) -> None:
        worktree = tmp_path / "worktree"
        make_profile(worktree)
        (worktree / ".git").write_text("gitdir: /elsewhere/.git/worktrees/worktree\n")
        sub = worktree / "deep"
        sub.mkdir()

        result = invoke("/bpe:plan", sub, tmp_path)

        assert result.returncode == 0
        assert "bpe skill 'plan'" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_user_global_profile_still_counts_from_a_subdirectory(self, tmp_path: Path) -> None:
        home = tmp_path / "home"
        make_profile(home)
        sub = tmp_path / "anywhere"
        sub.mkdir()

        result = run_hook(json.dumps({"prompt": "/bpe:plan", "cwd": str(sub)}), home)

        assert result.returncode == 0
        assert "bpe skill 'plan'" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]


class TestSilentInputs:
    def test_a_prompt_that_is_not_a_bpe_invocation_prints_nothing(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path)

        result = invoke("explain what /bpe:plan does", repo, tmp_path)

        assert result.returncode == 0
        assert result.stdout == ""

    def test_non_json_stdin_prints_nothing_and_exits_zero(self, tmp_path: Path) -> None:
        home = tmp_path / "home"
        home.mkdir()

        result = run_hook("not json", home)

        assert result.returncode == 0
        assert result.stdout == ""


class TestInjectedText:
    def test_the_injected_text_says_the_profile_is_at_the_repo_root(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path)

        result = invoke("/bpe:plan", repo, tmp_path)

        context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        assert re.search(r"\.claude/bpe\.local\.md at the repo root", context)
