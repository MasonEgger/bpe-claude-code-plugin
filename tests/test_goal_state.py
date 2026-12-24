# ABOUTME: Tests for bpe/scripts/goal-state.py: the working-tree tuple, the state file, and the confined-delta check.
# ABOUTME: Loads the script by path because its hyphenated filename cannot be imported by name.
"""Tests for goal-state.py against throwaway git repositories."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "bpe" / "scripts" / "goal-state.py"
GIT_QUIET = (
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "user.name=t",
    "-c",
    "user.email=t@t",
)
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_MISMATCH = 2
EXIT_ON_DEFAULT = 3


@pytest.fixture(scope="module")
def gs() -> ModuleType:
    """Load goal-state.py as a module.

    Returns:
        The executed module object.

    Raises:
        ImportError: When the script cannot be located for loading.
    """
    spec = importlib.util.spec_from_file_location("goal_state", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {SCRIPT_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["goal_state"] = module
    spec.loader.exec_module(module)
    return module


def git(repo: Path, *args: str) -> str:
    """Run git in repo with hooks and signing off.

    Args:
        repo: Working directory for the command.
        *args: Git arguments.

    Returns:
        Stripped stdout.
    """
    result = subprocess.run(["git", *GIT_QUIET, *args], cwd=repo, capture_output=True, text=True, check=True)
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Create a git repo with one commit, one tracked file, and a .gitignore.

    Args:
        tmp_path: Pytest's per-test directory.

    Returns:
        The repo root.
    """
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "work")
    (root / "a.txt").write_text("one\n")
    (root / ".gitignore").write_text("*.log\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def run_main(gs: ModuleType, repo: Path, *argv: str) -> int:
    """Run goal-state main in repo with the state file kept beside the repo.

    Args:
        gs: The loaded module.
        repo: Directory to treat as the working directory.
        *argv: Command-line arguments after the state option.

    Returns:
        The exit code.
    """
    code: int = gs.main(["--state", str(repo.parent / "state.json"), *argv], cwd=repo)
    return code


def state_of(repo: Path) -> dict[str, object]:
    """Read the state file the tests point the script at.

    Args:
        repo: The repo whose sibling state file to read.

    Returns:
        The parsed state.
    """
    parsed: dict[str, object] = json.loads((repo.parent / "state.json").read_text())
    return parsed


class TestTree:
    def test_same_id_twice_for_an_unchanged_tree(self, gs: ModuleType, repo: Path) -> None:
        assert gs.tree_id(repo) == gs.tree_id(repo)

    def test_new_id_after_editing_a_tracked_file(self, gs: ModuleType, repo: Path) -> None:
        before = gs.tree_id(repo)
        (repo / "a.txt").write_text("two\n")
        assert gs.tree_id(repo) != before

    def test_new_id_after_adding_an_untracked_file(self, gs: ModuleType, repo: Path) -> None:
        before = gs.tree_id(repo)
        (repo / "new.txt").write_text("x\n")
        assert gs.tree_id(repo) != before

    def test_same_id_after_adding_an_ignored_file(self, gs: ModuleType, repo: Path) -> None:
        before = gs.tree_id(repo)
        (repo / "noise.log").write_text("x\n")
        assert gs.tree_id(repo) == before

    def test_real_index_is_left_byte_for_byte_unchanged(self, gs: ModuleType, repo: Path) -> None:
        (repo / "new.txt").write_text("x\n")
        index = repo / ".git" / "index"
        before = index.read_bytes()
        gs.tree_id(repo)
        gs.snapshot_tuple(repo)
        assert index.read_bytes() == before

    def test_same_size_edit_in_the_index_timestamp_is_still_seen(self, gs: ModuleType, repo: Path) -> None:
        # Force git's racy-clean case: the entry mtime equals the index file mtime and the edit keeps
        # the size and the mtime. Only a copy that keeps the index mtime lets git hash the file.
        git(repo, "config", "core.trustctime", "false")
        git(repo, "config", "core.checkStat", "minimal")
        stamp_ns = 1_700_000_000_000_000_000
        tracked = repo / "a.txt"
        os.utime(tracked, ns=(stamp_ns, stamp_ns))
        git(repo, "update-index", "--refresh")
        os.utime(repo / ".git" / "index", ns=(stamp_ns, stamp_ns))
        before = gs.tree_id(repo)
        tracked.write_text("two\n")
        os.utime(tracked, ns=(stamp_ns, stamp_ns))
        assert gs.tree_id(repo) != before

    def test_tree_subcommand_prints_the_id(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "tree") == EXIT_OK
        assert capsys.readouterr().out.strip() == gs.tree_id(repo)


class TestBase:
    @staticmethod
    def fork_with_commit_on_work(repo: Path) -> str:
        """Commit once more on work and return the fork commit (the init commit).

        Args:
            repo: The test repo, on branch work.

        Returns:
            The fork commit id.
        """
        fork = git(repo, "rev-parse", "HEAD")
        (repo / "b.txt").write_text("b\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "work")
        return fork

    def test_origin_head_names_the_default_branch(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fork = self.fork_with_commit_on_work(repo)
        git(repo, "update-ref", "refs/remotes/origin/trunk", fork)
        git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_origin_head_wins_over_a_local_main(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fork = self.fork_with_commit_on_work(repo)
        git(repo, "update-ref", "refs/remotes/origin/trunk", fork)
        git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        git(repo, "branch", "main", "HEAD")
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_a_dangling_origin_head_falls_through_to_a_local_main(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fork = self.fork_with_commit_on_work(repo)
        git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/master")
        git(repo, "branch", "main", fork)
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_a_newer_origin_main_wins_over_a_stale_local_main_when_origin_head_is_unset(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        stale = self.fork_with_commit_on_work(repo)
        git(repo, "branch", "main", stale)
        fork = git(repo, "rev-parse", "HEAD")
        git(repo, "update-ref", "refs/remotes/origin/main", fork)
        (repo / "c.txt").write_text("c\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "more work")
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_origin_master_wins_over_a_local_main(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fork = self.fork_with_commit_on_work(repo)
        git(repo, "update-ref", "refs/remotes/origin/master", fork)
        git(repo, "branch", "main", "HEAD")
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_local_master_is_used_when_it_is_the_only_one(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fork = self.fork_with_commit_on_work(repo)
        git(repo, "branch", "master", fork)
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_main_wins_over_master(self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        fork = self.fork_with_commit_on_work(repo)
        git(repo, "branch", "main", fork)
        git(repo, "branch", "master", "HEAD")
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_it_prints_the_merge_base_not_the_branch_tip(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        fork = git(repo, "rev-parse", "HEAD")
        git(repo, "branch", "main", fork)
        git(repo, "checkout", "-q", "main")
        (repo / "m.txt").write_text("m\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "main moves")
        git(repo, "checkout", "-q", "work")
        (repo / "w.txt").write_text("w\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "work moves")
        assert run_main(gs, repo, "base") == EXIT_OK
        assert capsys.readouterr().out.strip() == fork

    def test_no_default_branch_is_an_error_naming_what_was_tried(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "base") == EXIT_ERROR
        err = capsys.readouterr().err
        assert "origin/HEAD" in err
        assert "origin/main" in err
        assert "origin/master" in err
        assert "main" in err
        assert "master" in err

    def test_it_changes_nothing(self, gs: ModuleType, repo: Path) -> None:
        git(repo, "branch", "main", "HEAD")
        (repo / "untracked.txt").write_text("u\n")
        index = repo / ".git" / "index"
        before = (index.read_bytes(), git(repo, "status", "--porcelain"))
        assert run_main(gs, repo, "base") == EXIT_OK
        assert (index.read_bytes(), git(repo, "status", "--porcelain")) == before


def recorded_tree(repo: Path) -> str:
    """Read the tree id of the recorded tuple.

    Args:
        repo: The repo whose state file to read.

    Returns:
        The recorded tree id.
    """
    recorded = state_of(repo)["tuple"]
    assert isinstance(recorded, dict)
    return str(recorded["tree"])


def reasons_of(result: dict[str, object]) -> list[str]:
    """Pull the reasons list out of a delta result.

    Args:
        result: The parsed delta output.

    Returns:
        The reasons as strings.
    """
    reasons = result["reasons"]
    assert isinstance(reasons, list)
    return [str(reason) for reason in reasons]


class TestSnapshotAndCompare:
    def test_snapshot_writes_the_tuple_and_prints_it(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "snapshot") == EXIT_OK
        printed = json.loads(capsys.readouterr().out)
        assert set(printed) == {"tree", "head", "index_tree", "stash_count", "worktree_count"}
        assert printed["head"] == git(repo, "rev-parse", "HEAD")
        assert printed["stash_count"] == 0
        assert printed["worktree_count"] == 1
        assert state_of(repo)["tuple"] == printed

    def test_same_when_nothing_changed(self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run_main(gs, repo, "snapshot")
        capsys.readouterr()
        assert run_main(gs, repo, "compare") == EXIT_OK
        assert json.loads(capsys.readouterr().out)["status"] == "same"

    def test_untracked_only_when_new_files_appear(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "snapshot")
        capsys.readouterr()
        (repo / "probe.txt").write_text("x\n")
        assert run_main(gs, repo, "compare") == EXIT_MISMATCH
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == "untracked-only"
        assert result["paths"] == ["probe.txt"]

    @pytest.mark.parametrize("change", ["edit", "delete"])
    def test_batch_files_when_a_snapshot_file_changes_or_vanishes(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], change: str
    ) -> None:
        run_main(gs, repo, "snapshot")
        capsys.readouterr()
        if change == "edit":
            (repo / "a.txt").write_text("two\n")
        else:
            (repo / "a.txt").unlink()
        assert run_main(gs, repo, "compare") == EXIT_MISMATCH
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == "batch-files"
        assert result["paths"] == ["a.txt"]

    @pytest.mark.parametrize("change", ["commit", "add", "stash", "worktree"])
    def test_repo_state_when_head_index_stash_or_worktrees_move(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], change: str
    ) -> None:
        (repo / "a.txt").write_text("two\n")
        run_main(gs, repo, "snapshot")
        capsys.readouterr()
        if change == "commit":
            git(repo, "commit", "-q", "-am", "move head")
        elif change == "add":
            git(repo, "add", "a.txt")
        elif change == "stash":
            git(repo, "stash", "push", "-q")
            (repo / "a.txt").write_text("two\n")
        else:
            git(repo, "worktree", "add", "-q", str(repo.parent / "wt"), "-b", "other")
        assert run_main(gs, repo, "compare") == EXIT_MISMATCH
        assert json.loads(capsys.readouterr().out)["status"] == "repo-state"

    def test_repo_state_wins_over_batch_files(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "snapshot")
        capsys.readouterr()
        (repo / "a.txt").write_text("two\n")
        git(repo, "commit", "-q", "-am", "move head")
        assert run_main(gs, repo, "compare") == EXIT_MISMATCH
        assert json.loads(capsys.readouterr().out)["status"] == "repo-state"

    def test_error_when_no_snapshot_is_recorded(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "compare") == EXIT_ERROR
        captured = capsys.readouterr()
        assert "no snapshot" in captured.err
        assert captured.out == ""


def run_script(cwd: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    """Run goal-state.py as a subprocess without writing bytecode.

    Args:
        cwd: Working directory for the process.
        *argv: Command-line arguments.

    Returns:
        The completed process with text output.
    """
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT_PATH), *argv], cwd=cwd, capture_output=True, text=True, check=False
    )


class TestSubprocess:
    def test_snapshot_edit_compare_round_trip(self, repo: Path) -> None:
        snap = run_script(repo, "snapshot")
        assert snap.returncode == EXIT_OK
        assert (repo / ".ai-sessions" / "goal" / "goal-state.json").exists()
        (repo / "a.txt").write_text("two\n")
        result = run_script(repo, "compare")
        assert result.returncode == EXIT_MISMATCH
        assert json.loads(result.stdout) == {"status": "batch-files", "paths": ["a.txt"]}

    def test_base_prints_the_fork_commit_from_a_feature_branch(self, repo: Path) -> None:
        fork = git(repo, "rev-parse", "HEAD")
        git(repo, "branch", "main", fork)
        (repo / "b.txt").write_text("b\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "work")
        result = run_script(repo, "base")
        assert result.returncode == EXIT_OK
        assert result.stdout.strip() == fork

    def test_base_without_a_default_branch_exits_1_with_a_message(self, repo: Path) -> None:
        result = run_script(repo, "base")
        assert result.returncode == EXIT_ERROR
        assert "goal-state.py:" in result.stderr
        assert result.stdout == ""

    def test_outside_a_git_repo_exits_1_with_a_message(self, tmp_path: Path) -> None:
        result = run_script(tmp_path, "tree")
        assert result.returncode == EXIT_ERROR
        assert "goal-state.py:" in result.stderr
        assert result.stdout == ""


class TestShow:
    def test_prints_the_state_and_the_live_branch(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        git(repo, "checkout", "-q", "-b", "feature")
        run_main(gs, repo, "set", "iter=2")
        capsys.readouterr()
        assert run_main(gs, repo, "show") == EXIT_OK
        assert json.loads(capsys.readouterr().out) == {"iter": 2, "branch": "feature"}

    @pytest.mark.parametrize("name", ["main", "master"])
    def test_exits_3_on_a_protected_branch_and_still_prints_the_state(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], name: str
    ) -> None:
        git(repo, "checkout", "-q", "-b", name)
        run_main(gs, repo, "set", "iter=2")
        capsys.readouterr()
        assert run_main(gs, repo, "show") == EXIT_ON_DEFAULT
        assert json.loads(capsys.readouterr().out) == {"iter": 2, "branch": name}

    def test_prints_only_the_branch_without_a_state_file(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "show") == EXIT_OK
        assert json.loads(capsys.readouterr().out) == {"branch": "work"}

    def test_does_not_write_the_branch_into_the_state_file(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "set", "iter=2")
        run_main(gs, repo, "show")
        assert state_of(repo) == {"iter": 2}

    def test_branch_is_null_outside_a_git_repo(
        self, gs: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        outside = tmp_path / "plain"
        outside.mkdir()
        assert run_main(gs, outside, "show") == EXIT_OK
        assert json.loads(capsys.readouterr().out) == {"branch": None}

    def test_a_stored_branch_key_loses_to_the_live_branch(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "set", "branch=stale")
        capsys.readouterr()
        assert run_main(gs, repo, "show") == EXIT_OK
        assert json.loads(capsys.readouterr().out) == {"branch": "work"}

    def test_exit_codes_by_script_path(self, repo: Path) -> None:
        assert run_script(repo, "show").returncode == EXIT_OK
        git(repo, "checkout", "-q", "-b", "main")
        result = run_script(repo, "show")
        assert result.returncode == EXIT_ON_DEFAULT
        assert json.loads(result.stdout)["branch"] == "main"


class TestStateCommands:
    def test_path_prints_the_state_file_under_ai_sessions_from_any_directory(self, repo: Path) -> None:
        (repo / "sub").mkdir()
        for cwd in (repo, repo / "sub"):
            result = run_script(cwd, "path")
            assert result.returncode == EXIT_OK
            assert Path(result.stdout.strip()) == (repo / ".ai-sessions" / "goal" / "goal-state.json").resolve()

    def test_the_loops_files_never_show_in_git(self, repo: Path) -> None:
        tree = run_script(repo, "tree").stdout
        status = git(repo, "status", "--porcelain")
        assert run_script(repo, "set", "iter=1").returncode == EXIT_OK
        (repo / ".ai-sessions" / "goal" / "findings-count-1.json").write_text("{}\n")
        assert git(repo, "status", "--porcelain") == status
        assert run_script(repo, "tree").stdout == tree
        assert not (repo / ".git" / "bpe").exists()

    @pytest.mark.parametrize("recovery", [("clean", "-fd"), ("stash", "push", "-u")])
    def test_the_loops_files_survive_the_recovery_of_an_interrupted_batch(
        self, repo: Path, recovery: tuple[str, ...]
    ) -> None:
        assert run_script(repo, "set", "iter=2").returncode == EXIT_OK
        (repo / "untracked.txt").write_text("half done\n")
        git(repo, *recovery)
        assert not (repo / "untracked.txt").exists()
        assert json.loads((repo / ".ai-sessions" / "goal" / "goal-state.json").read_text())["iter"] == 2

    def test_a_state_override_writes_no_ignore_file_beside_it(self, repo: Path, tmp_path: Path) -> None:
        state = tmp_path / "elsewhere" / "state.json"
        assert run_script(repo, "--state", str(state), "set", "iter=1").returncode == EXIT_OK
        assert [path.name for path in state.parent.iterdir()] == ["state.json"]

    def test_set_stores_json_values_when_they_parse_and_strings_otherwise(self, gs: ModuleType, repo: Path) -> None:
        assert run_main(gs, repo, "set", "iter=2", "probes_dir=null", 'class_sites=["a"]', "batch=run-a") == EXIT_OK
        assert state_of(repo) == {"iter": 2, "probes_dir": None, "class_sites": ["a"], "batch": "run-a"}

    def test_append_adds_to_a_list_and_creates_it_when_absent(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "append", "unconfirmed_deltas", "abc..def")
        run_main(gs, repo, "append", "unconfirmed_deltas", "123..456")
        assert state_of(repo)["unconfirmed_deltas"] == ["abc..def", "123..456"]

    def test_append_to_a_non_list_is_an_error(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "set", "iter=2")
        assert run_main(gs, repo, "append", "iter", "x") == EXIT_ERROR
        assert "not a list" in capsys.readouterr().err

    def test_start_batch_resets_batch_keys_and_keeps_run_keys(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "snapshot")
        run_main(
            gs,
            repo,
            "set",
            "batch=old",
            "iter=3",
            "executor_id=e1",
            'validator_ids=["v1"]',
            "probes_dir=/tmp/p",
            'class_sites=["x"]',
        )
        run_main(gs, repo, "append", "unconfirmed_deltas", "abc..def")
        assert run_main(gs, repo, "start-batch", "run-b") == EXIT_OK
        state = state_of(repo)
        assert state == {"batch": "run-b", "iter": 0, "unconfirmed_deltas": ["abc..def"]}

    def test_start_batch_clears_the_fix_delta_and_the_report_less_marker(self, gs: ModuleType, repo: Path) -> None:
        pair = f"{'a' * 40}..{'b' * 40}"
        run_main(gs, repo, "set", f"fix_delta={pair}", "reportless_validator=2")
        run_main(gs, repo, "append", "unconfirmed_deltas", "abc..def")
        assert run_main(gs, repo, "start-batch", "next") == EXIT_OK
        assert state_of(repo) == {"batch": "next", "iter": 0, "unconfirmed_deltas": ["abc..def"]}

    def test_start_batch_clears_dropped_and_simplify_lines(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "append", "dropped", "a.py: a case")
        run_main(gs, repo, "append", "simplify_lines", "lines: +1 -1")
        assert run_main(gs, repo, "start-batch", "next") == EXIT_OK
        assert state_of(repo) == {"batch": "next", "iter": 0}

    def test_dropped_entries_append_and_show_prints_them(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "append", "dropped", "a.py: first case")
        run_main(gs, repo, "append", "dropped", "b.py: second case")
        capsys.readouterr()
        run_main(gs, repo, "show")
        assert json.loads(capsys.readouterr().out)["dropped"] == ["a.py: first case", "b.py: second case"]

    def test_set_stores_a_delta_pair_as_a_string(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        pair = f"{'a' * 40}..{'b' * 40}"
        run_main(gs, repo, "set", f"fix_delta={pair}")
        capsys.readouterr()
        run_main(gs, repo, "show")
        assert json.loads(capsys.readouterr().out)["fix_delta"] == pair


def write_block(directory: Path, block: dict[str, object], name: str = "block.json") -> Path:
    """Write a findings block to a file.

    Args:
        directory: Where to write.
        block: The block.
        name: File name.

    Returns:
        The file path.
    """
    path = directory / name
    path.write_text(json.dumps(block))
    return path


class TestCheckBlock:
    def test_fresh_when_the_block_tree_matches_the_recorded_tree(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "snapshot")
        tree = recorded_tree(repo)
        block = write_block(repo.parent, {"verdict": "clean", "tree": tree})
        capsys.readouterr()
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_OK
        assert json.loads(capsys.readouterr().out)["status"] == "fresh"

    def test_stale_when_the_tree_differs(self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"verdict": "clean", "tree": "0" * 40})
        capsys.readouterr()
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_MISMATCH
        assert json.loads(capsys.readouterr().out)["status"] == "stale"

    def test_untied_block_exits_2(self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"verdict": "clean"})
        capsys.readouterr()
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_MISMATCH
        assert json.loads(capsys.readouterr().out)["status"] == "untied"

    def test_a_block_whose_tree_is_null_is_untied(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"verdict": "clean", "tree": None})
        capsys.readouterr()
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_MISMATCH
        assert json.loads(capsys.readouterr().out)["status"] == "untied"

    def test_fenced_block_is_read(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "snapshot")
        tree = recorded_tree(repo)
        fenced = repo.parent / "fenced.md"
        fenced.write_text('```findings\n{"verdict": "clean", "tree": "' + tree + '"}\n```\n')
        assert run_main(gs, repo, "check-block", str(fenced)) == EXIT_OK

    def test_error_without_a_recorded_tuple(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        block = write_block(repo.parent, {"verdict": "clean"})
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_ERROR
        assert "no snapshot" in capsys.readouterr().err

    def test_a_fresh_block_records_its_probes_dir(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"tree": recorded_tree(repo), "probes_dir": "/tmp/probes-a"})
        capsys.readouterr()
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_OK
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "fresh"
        assert out["probes_dir_recorded"] == "/tmp/probes-a"
        assert state_of(repo)["probes_dir"] == ["/tmp/probes-a"]

    def test_checking_the_same_block_twice_records_the_path_once(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"tree": recorded_tree(repo), "probes_dir": "/tmp/probes-a"})
        run_main(gs, repo, "check-block", str(block))
        run_main(gs, repo, "check-block", str(block))
        assert state_of(repo)["probes_dir"] == ["/tmp/probes-a"]

    def test_stale_and_untied_blocks_record_nothing(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "snapshot")
        stale = write_block(repo.parent, {"tree": "0" * 40, "probes_dir": "/tmp/p1"}, "stale.json")
        untied = write_block(repo.parent, {"probes_dir": "/tmp/p2"}, "untied.json")
        assert run_main(gs, repo, "check-block", str(stale)) == EXIT_MISMATCH
        assert run_main(gs, repo, "check-block", str(untied)) == EXIT_MISMATCH
        assert "probes_dir" not in state_of(repo)

    @pytest.mark.parametrize("extra", [{}, {"probes_dir": "relative/dir"}])
    def test_a_missing_or_relative_probes_dir_records_nothing(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], extra: dict[str, object]
    ) -> None:
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"tree": recorded_tree(repo), **extra})
        capsys.readouterr()
        assert run_main(gs, repo, "check-block", str(block)) == EXIT_OK
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "fresh"
        assert out["probes_dir_recorded"] is None
        assert "probes_dir" not in state_of(repo)

    def test_a_sweep_block_is_recorded_under_the_sweep_batch(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "start-batch", "sweep")
        run_main(gs, repo, "snapshot")
        block = write_block(repo.parent, {"tree": recorded_tree(repo), "probes_dir": "/tmp/sweep-probes"})
        run_main(gs, repo, "check-block", str(block))
        state = state_of(repo)
        assert state["batch"] == "sweep"
        assert state["probes_dir"] == ["/tmp/sweep-probes"]

    def test_stale_then_fresh_block_after_a_redispatch_records_only_the_fresh_one(
        self, gs: ModuleType, repo: Path
    ) -> None:
        run_main(gs, repo, "snapshot")
        stale = write_block(repo.parent, {"tree": "0" * 40, "probes_dir": "/tmp/old"}, "stale.json")
        fresh = write_block(repo.parent, {"tree": recorded_tree(repo), "probes_dir": "/tmp/new"}, "fresh.json")
        run_main(gs, repo, "check-block", str(stale))
        run_main(gs, repo, "check-block", str(fresh))
        assert state_of(repo)["probes_dir"] == ["/tmp/new"]


def commit_change(repo: Path, files: dict[str, str]) -> tuple[str, str]:
    """Edit files in the working tree and return the tree ids before and after.

    Args:
        repo: The repo root.
        files: Relative path to new content.

    Returns:
        The tree id before and after the edit.
    """
    from_tree = git(repo, "rev-parse", "HEAD^{tree}")
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    git(repo, "add", "-A")
    return from_tree, git(repo, "write-tree")


def finding(file: str, severity: str = "warn") -> dict[str, object]:
    """Build a minimal finding.

    Args:
        file: The finding's file.
        severity: The finding's severity.

    Returns:
        The finding dict.
    """
    return {"severity": severity, "file": file, "rule": "r", "message": "m"}


class TestDelta:
    def run_delta(
        self, gs: ModuleType, repo: Path, base: str, head: str, findings: list[dict[str, object]], verdict: str = "warn"
    ) -> dict[str, object]:
        """Run delta and parse its JSON output.

        Args:
            gs: The loaded module.
            repo: The repo root.
            base: Base tree id.
            head: Head tree id.
            findings: Findings for the block.
            verdict: The block's verdict.

        Returns:
            The parsed result.
        """
        block = write_block(repo.parent, {"verdict": verdict, "findings": findings})
        out = subprocess.run(
            [sys.executable, "-B", str(SCRIPT_PATH), "delta", base, head, "--findings", str(block), "--bound", "40"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
        )
        parsed: dict[str, object] = json.loads(out.stdout)
        return parsed

    def test_a_fix_that_changed_nothing_is_not_confined(self, gs: ModuleType, repo: Path) -> None:
        # An executor that declines a warn reports the same tree twice; "confined" there would finalize the
        # batch with the finding unfixed and no confirm (seen in the 2026-12-10 loop eval).
        base, _ = commit_change(repo, {"a.txt": "two\n"})
        result = self.run_delta(gs, repo, base, base, [finding("a.txt")])
        assert result == {"confined": False, "reasons": ["the fix changed nothing"]}

    def test_an_empty_delta_with_a_block_finding_gives_both_reasons(self, gs: ModuleType, repo: Path) -> None:
        base, _ = commit_change(repo, {"a.txt": "two\n"})
        result = self.run_delta(gs, repo, base, base, [{**finding("a.txt"), "severity": "block"}], verdict="block")
        assert result["confined"] is False
        assert result["reasons"] == ["a block finding is present", "the fix changed nothing"]

    def test_confined_when_a_named_file_and_a_test_change_within_the_bound(self, gs: ModuleType, repo: Path) -> None:
        base, head = commit_change(repo, {"a.txt": "two\n", "tests/test_a.py": "x = 1\n"})
        assert self.run_delta(gs, repo, base, head, [finding("a.txt")]) == {"confined": True}

    def test_confined_when_the_changed_files_are_named_only_in_a_class_findings_sites(
        self, gs: ModuleType, repo: Path
    ) -> None:
        base, head = commit_change(repo, {"docs/guide.md": "two\n", "src/tool.py": "x = 2\n"})
        class_finding = {
            **finding("a.txt"),
            "scope": "class",
            "sites": [
                "docs/guide.md:203 (RESUME bullet, 2 sentences)",
                "src/tool.py:639 via TestMain (5 dirs per run)",
            ],
        }
        assert self.run_delta(gs, repo, base, head, [class_finding]) == {"confined": True}

    def test_a_bare_path_in_sites_names_the_file(self, gs: ModuleType, repo: Path) -> None:
        base, head = commit_change(repo, {"src/tool.py": "x = 2\n"})
        class_finding = {**finding("a.txt"), "scope": "class", "sites": ["src/tool.py"]}
        assert self.run_delta(gs, repo, base, head, [class_finding]) == {"confined": True}

    def test_a_file_named_neither_in_file_nor_in_sites_is_still_not_confined(self, gs: ModuleType, repo: Path) -> None:
        base, head = commit_change(repo, {"docs/guide.md": "two\n", "other.py": "x = 1\n"})
        class_finding = {**finding("a.txt"), "scope": "class", "sites": ["docs/guide.md:203 (RESUME bullet)"]}
        result = self.run_delta(gs, repo, base, head, [class_finding])
        assert result["confined"] is False
        assert reasons_of(result) == ["other.py changed but no finding names it and it is not a test path"]

    def test_not_confined_with_a_block_finding(self, gs: ModuleType, repo: Path) -> None:
        base, head = commit_change(repo, {"a.txt": "two\n"})
        result = self.run_delta(gs, repo, base, head, [finding("a.txt", "block")], verdict="block")
        assert result["confined"] is False
        assert any("block" in reason for reason in reasons_of(result))

    def test_not_confined_when_an_unnamed_file_changes(self, gs: ModuleType, repo: Path) -> None:
        base, head = commit_change(repo, {"a.txt": "two\n", "other.py": "x = 1\n"})
        result = self.run_delta(gs, repo, base, head, [finding("a.txt")])
        assert result["confined"] is False
        assert any("other.py" in reason for reason in reasons_of(result))

    def test_not_confined_over_the_line_bound(self, gs: ModuleType, repo: Path) -> None:
        base, head = commit_change(repo, {"a.txt": "line\n" * 41})
        result = self.run_delta(gs, repo, base, head, [finding("a.txt")])
        assert result["confined"] is False
        assert any("42" in reason for reason in reasons_of(result))

    def test_added_plus_deleted_lines_count_toward_the_bound(self, gs: ModuleType, repo: Path) -> None:
        (repo / "a.txt").write_text("old\n" * 21)
        git(repo, "commit", "-q", "-am", "grow")
        base, head = commit_change(repo, {"a.txt": "new\n" * 21})
        result = self.run_delta(gs, repo, base, head, [finding("a.txt")])
        assert result["confined"] is False

    @pytest.mark.parametrize(
        ("path", "is_test"),
        [
            ("tests/x.py", True),
            ("test/x.py", True),
            ("test_x.py", True),
            ("x_test.go", True),
            ("x.test.ts", True),
            ("x.spec.js", True),
            ("latest.py", False),
            ("src/contest.py", False),
        ],
    )
    def test_test_path_rule(self, gs: ModuleType, path: str, is_test: bool) -> None:
        assert gs.is_test_path(path) is is_test


class TestNearDelta:
    @pytest.fixture
    def trees(self, repo: Path) -> tuple[str, str]:
        """Commit a 30-line file, change line 12 in the working tree, and return the two tree ids.

        Args:
            repo: The repo root.

        Returns:
            The base and head tree ids.
        """
        (repo / "big.txt").write_text("".join(f"line {number}\n" for number in range(1, 31)))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "big")
        body = [f"line {number}\n" for number in range(1, 31)]
        body[11] = "changed\n"
        return commit_change(repo, {"big.txt": "".join(body)})

    def near_delta(
        self,
        gs: ModuleType,
        repo: Path,
        capsys: pytest.CaptureFixture[str],
        trees: tuple[str, str],
        findings: list[dict[str, object]] | None,
    ) -> list[str]:
        """Run near-delta through main() and return the printed lines.

        Args:
            gs: The loaded module.
            repo: The repo root.
            capsys: Pytest's capture fixture.
            trees: The base and head tree ids.
            findings: Findings for the block, or None to pass no --findings.

        Returns:
            The output lines.
        """
        argv = ["near-delta", *trees]
        if findings is not None:
            argv += ["--findings", str(write_block(repo.parent, {"verdict": "warn", "findings": findings}))]
        capsys.readouterr()
        assert run_main(gs, repo, *argv) == EXIT_OK
        return capsys.readouterr().out.splitlines()

    def test_without_findings_prints_only_the_line_count(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        assert self.near_delta(gs, repo, capsys, trees, None) == ["lines: +1 -1"]

    def test_a_block_on_the_changed_line_is_printed(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        found = [{**finding("big.txt", "block"), "line": 12}]
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1", "block r big.txt:12"]

    def test_a_block_one_line_below_the_change_is_printed(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        found = [{**finding("big.txt", "block"), "line": 13}]
        assert "block r big.txt:13" in self.near_delta(gs, repo, capsys, trees, found)

    def test_a_block_ten_lines_away_is_not_printed(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        found = [{**finding("big.txt", "block"), "line": 22}]
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1"]

    def test_a_block_with_no_line_is_unknown(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        found = [finding("big.txt", "block")]
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1", "unknown block r big.txt"]

    def test_a_warn_is_printed_only_with_a_harmless_key(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        plain = {**finding("big.txt", "warn"), "line": 12}
        assert self.near_delta(gs, repo, capsys, trees, [plain]) == ["lines: +1 -1"]
        harmless = {**plain, "harmless": "cosmetic"}
        assert self.near_delta(gs, repo, capsys, trees, [harmless]) == ["lines: +1 -1", "warn r big.txt:12"]

    def test_an_info_on_the_changed_line_is_not_printed(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        found = [{**finding("big.txt", "info"), "line": 12}]
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1"]

    def test_a_finding_in_a_file_the_delta_did_not_touch_is_not_printed(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        found = [{**finding("a.txt", "block"), "line": 12}]
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1"]

    def test_any_line_of_a_file_the_delta_adds_is_printed(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        added = commit_change(repo, {"new.txt": "".join(f"row {number}\n" for number in range(1, 21))})
        found = [{**finding("./new.txt", "block"), "line": 18}]
        assert self.near_delta(gs, repo, capsys, added, found) == ["lines: +20 -0", "block r new.txt:18"]

    def test_an_added_line_that_looks_like_a_file_header_does_not_retarget_later_hunks(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        body = [f"line {number}\n" for number in range(1, 31)]
        (repo / "a.txt").write_text("".join(body))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "thirty")
        edited = [*body[:5], "++ plus\n", *body[5:]]
        edited[26] = "changed\n"
        trees = commit_change(repo, {"a.txt": "".join(edited)})
        found = [{**finding("a.txt", "block"), "line": 27}]
        assert "block r a.txt:27" in self.near_delta(gs, repo, capsys, trees, found)

    def test_a_non_ascii_file_name_matches_its_finding(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        body = [f"line {number}\n" for number in range(1, 31)]
        (repo / "caf\u00e9.txt").write_text("".join(body))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "cafe")
        body[11] = "changed\n"
        trees = commit_change(repo, {"caf\u00e9.txt": "".join(body)})
        found = [{**finding("caf\u00e9.txt", "block"), "line": 12}]
        assert "block r caf\u00e9.txt:12" in self.near_delta(gs, repo, capsys, trees, found)

    @pytest.mark.parametrize("name", ['q"uote.txt', "tab\tx.txt", "back\\slash.txt", "caf\u00e9.txt"])
    def test_a_name_git_quotes_matches_its_finding(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], name: str
    ) -> None:
        body = [f"line {number}\n" for number in range(1, 31)]
        (repo / name).write_text("".join(body))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "quoted")
        body[11] = "changed\n"
        trees = commit_change(repo, {name: "".join(body)})
        found = [{**finding(name, "block"), "line": 12}]
        assert f"block r {name}:12" in self.near_delta(gs, repo, capsys, trees, found)

    @pytest.mark.parametrize(
        ("key", "value"),
        [("color.ui", "always"), ("diff.noprefix", "true"), ("diff.external", "/bin/true")],
    )
    def test_the_users_git_diff_config_changes_nothing(
        self,
        gs: ModuleType,
        repo: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
        key: str,
        value: str,
    ) -> None:
        body = [f"line {number}\n" for number in range(1, 31)]
        (repo / "b").mkdir()
        (repo / "b" / "mod.txt").write_text("".join(body))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "under b")
        body[11] = "changed\n"
        trees = commit_change(repo, {"b/mod.txt": "".join(body)})
        found = [{**finding("b/mod.txt", "block"), "line": 12}]
        monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
        monkeypatch.setenv("GIT_CONFIG_KEY_0", key)
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", value)
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1", "block r b/mod.txt:12"]

    @pytest.mark.parametrize(
        ("key", "value"),
        [
            ("diff.interHunkContext", "50"),
            ("diff.context", "0"),
            ("diff.relative", "true"),
            ("diff.algorithm", "patience"),
        ],
    )
    def test_hunk_shaping_config_and_env_change_nothing(
        self,
        gs: ModuleType,
        repo: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
        key: str,
        value: str,
    ) -> None:
        body = [f"line {number}\n" for number in range(1, 61)]
        (repo / "b").mkdir()
        (repo / "b" / "mod.txt").write_text("".join(body))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "under b")
        body[9] = "changed\n"
        body[49] = "changed\n"
        trees = commit_change(repo, {"b/mod.txt": "".join(body)})
        found = [
            {**finding("b/mod.txt", "block"), "line": 30},
            {**finding("b/mod.txt", "block"), "line": 12},
        ]
        monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
        monkeypatch.setenv("GIT_CONFIG_KEY_0", key)
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", value)
        monkeypatch.setenv("GIT_DIFF_OPTS", "-u0")
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +2 -2", "block r b/mod.txt:12"]

    def test_a_latin_1_file_in_the_delta_does_not_crash(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        lines = [f"line {number}\n".encode() for number in range(1, 31)]
        (repo / "latin.txt").write_bytes(b"".join(lines))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "latin")
        lines[2] = b"caf\xe9\n"
        base = git(repo, "rev-parse", "HEAD^{tree}")
        (repo / "latin.txt").write_bytes(b"".join(lines))
        git(repo, "add", "-A")
        trees = (base, git(repo, "write-tree"))
        found = [{**finding("latin.txt", "block"), "line": 3}]
        assert self.near_delta(gs, repo, capsys, trees, found) == ["lines: +1 -1", "block r latin.txt:3"]

    def test_a_base_that_is_not_a_tree_id_exits_one_with_nothing_on_stdout(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        capsys.readouterr()
        assert run_main(gs, repo, "near-delta", "nope", trees[1]) == EXIT_ERROR
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "BASE" in captured.err

    def test_a_findings_path_that_does_not_exist_exits_one(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], trees: tuple[str, str]
    ) -> None:
        capsys.readouterr()
        assert run_main(gs, repo, "near-delta", *trees, "--findings", str(repo.parent / "missing.json")) == EXIT_ERROR
        assert capsys.readouterr().out == ""


class TestQuotedPaths:
    NAME = 'q"uote\ttab\u00e9.txt'

    def test_decode_git_path_undoes_the_c_quoting(self, gs: ModuleType) -> None:
        assert gs.decode_git_path('"b/q\\"uote\\ttab\\303\\251.txt"') == 'b/q"uote\ttab\u00e9.txt'
        assert gs.decode_git_path("plain/path.txt") == "plain/path.txt"

    def test_delta_names_a_quoted_file_by_its_real_name(self, gs: ModuleType, repo: Path) -> None:
        before, after = commit_change(repo, {self.NAME: "one\n"})
        block = write_block(repo.parent, {"verdict": "warn", "findings": [finding(self.NAME)]})
        assert gs.delta(repo, before, after, gs.read_block(block), 40) == {"confined": True}

    def test_compare_lists_a_quoted_new_file_by_its_real_name(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "snapshot")
        (repo / self.NAME).write_text("x\n")
        capsys.readouterr()
        assert run_main(gs, repo, "compare") == EXIT_MISMATCH
        assert json.loads(capsys.readouterr().out)["paths"] == [self.NAME]


class TestStateIntegration:
    def test_start_batch_set_append_show_in_sequence(self, repo: Path) -> None:
        assert run_script(repo, "start-batch", "run-a").returncode == EXIT_OK
        assert run_script(repo, "set", "iter=1", "executor_id=e9").returncode == EXIT_OK
        assert run_script(repo, "append", "unconfirmed_deltas", "abc..def").returncode == EXIT_OK
        shown = run_script(repo, "show")
        assert json.loads(shown.stdout) == {
            "batch": "run-a",
            "iter": 1,
            "executor_id": "e9",
            "unconfirmed_deltas": ["abc..def"],
            "branch": "work",
        }

    def test_start_batch_drops_the_fix_delta_and_the_report_less_marker(self, repo: Path) -> None:
        pair = f"{'a' * 40}..{'b' * 40}"
        run_script(repo, "start-batch", "a")
        run_script(repo, "set", f"fix_delta={pair}", "reportless_validator=1", "deferred=docs.x: the plan forbids it")
        assert json.loads(run_script(repo, "show").stdout)["deferred"] == "docs.x: the plan forbids it"
        run_script(repo, "start-batch", "b")
        shown = json.loads(run_script(repo, "show").stdout)
        assert "fix_delta" not in shown
        assert "reportless_validator" not in shown
        assert "deferred" not in shown

    def test_untied_block_exits_2_by_script_path(self, repo: Path) -> None:
        run_script(repo, "snapshot")
        block = write_block(repo.parent, {"verdict": "clean", "findings": []})
        result = run_script(repo, "check-block", str(block))
        assert result.returncode == EXIT_MISMATCH
        assert "untied" in result.stdout

    def test_snapshot_check_block_show_lists_the_recorded_probes_dir(self, repo: Path) -> None:
        run_script(repo, "snapshot")
        tree = json.loads(run_script(repo, "show").stdout)["tuple"]["tree"]
        block = write_block(repo.parent, {"tree": tree, "probes_dir": "/tmp/probes-z"})
        assert run_script(repo, "check-block", str(block)).returncode == EXIT_OK
        assert json.loads(run_script(repo, "show").stdout)["probes_dir"] == ["/tmp/probes-z"]

    def test_delta_with_a_base_that_is_not_a_tree_id_exits_1(self, repo: Path) -> None:
        block = write_block(repo.parent, {"verdict": "warn", "findings": []})
        head = git(repo, "rev-parse", "HEAD^{tree}")
        result = run_script(repo, "delta", "not-a-tree", head, "--findings", str(block), "--bound", "40")
        assert result.returncode == EXIT_ERROR
        assert "tree id" in result.stderr


def recorded_runs(repo: Path) -> list[dict[str, object]]:
    """Read the recorded test runs from the state file.

    Args:
        repo: The repo whose sibling state file to read.

    Returns:
        The `test_runs` list.
    """
    runs = state_of(repo)["test_runs"]
    assert isinstance(runs, list)
    return runs


class TestRunTests:
    def test_a_passing_command_returns_0_and_records_one_run(self, gs: ModuleType, repo: Path) -> None:
        assert run_main(gs, repo, "run-tests", "--", "exit 0") == EXIT_OK
        runs = recorded_runs(repo)
        assert len(runs) == 1
        assert set(runs[0]) == {"command", "exit", "tree", "time"}
        assert runs[0]["exit"] == 0

    def test_a_failing_command_returns_its_own_code_and_records_it(self, gs: ModuleType, repo: Path) -> None:
        assert run_main(gs, repo, "run-tests", "--", "exit 7") == 7
        assert recorded_runs(repo)[0]["exit"] == 7

    def test_the_command_is_recorded_unchanged_and_quoting_survives(self, gs: ModuleType, repo: Path) -> None:
        command = 'python3 -c "print(1)"'
        assert run_main(gs, repo, "run-tests", "--", command) == EXIT_OK
        assert recorded_runs(repo)[0]["command"] == command

    def test_the_command_runs_under_bash(self, gs: ModuleType, repo: Path) -> None:
        command = "set -o pipefail; false | cat"
        assert run_main(gs, repo, "run-tests", "--", command) == 1

    def test_several_arguments_after_the_separator_are_refused(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "run-tests", "--", "touch", "ran.txt") == EXIT_ERROR
        assert "quote the whole command" in capsys.readouterr().err
        assert not (repo / "ran.txt").exists()
        assert "test_runs" not in (state_of(repo) if (repo.parent / "state.json").exists() else {})

    def test_no_command_is_refused_and_records_nothing(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run_main(gs, repo, "run-tests", "--") == EXIT_ERROR
        assert capsys.readouterr().err != ""
        assert "test_runs" not in (state_of(repo) if (repo.parent / "state.json").exists() else {})

    def test_the_recorded_tree_is_the_tree_after_the_command_ended(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "run-tests", "--", "echo two > a.txt")
        capsys.readouterr()
        run_main(gs, repo, "tree")
        assert recorded_runs(repo)[0]["tree"] == capsys.readouterr().out.strip()

    def test_a_second_run_appends_and_keeps_the_first(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "run-tests", "--", "exit 0")
        run_main(gs, repo, "run-tests", "--", "exit 3")
        assert [run["exit"] for run in recorded_runs(repo)] == [0, 3]

    def test_start_batch_clears_the_runs(self, gs: ModuleType, repo: Path) -> None:
        run_main(gs, repo, "run-tests", "--", "exit 0")
        run_main(gs, repo, "start-batch", "next")
        assert "test_runs" not in state_of(repo)

    def test_the_command_output_reaches_the_callers_descriptors(
        self, gs: ModuleType, repo: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, repo, "run-tests", "--", "echo to-out; echo to-err >&2")
        captured = capfd.readouterr()
        assert "to-out" in captured.out
        assert "to-err" in captured.err

    def test_show_prints_the_recorded_run(self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run_main(gs, repo, "run-tests", "--", "exit 0")
        capsys.readouterr()
        assert run_main(gs, repo, "show") == EXIT_OK
        assert json.loads(capsys.readouterr().out)["test_runs"][0]["command"] == "exit 0"

    def test_a_signal_death_records_128_plus_the_signal(self, gs: ModuleType, repo: Path) -> None:
        assert run_main(gs, repo, "run-tests", "--", "kill -TERM $$") == 128 + 15
        assert recorded_runs(repo)[0]["exit"] == 128 + 15


QUICK = "uv run pytest"
FULL = "just check"
TOOLING_SPEC = (
    "# Spec\n\n## Available tooling\n\nIntro.\n\n**Quick command:** uv run pytest\n"
    "**Full command paths:** src/**, tests/**, justfile\n\n## Goals\n"
)
TRACKED_FILES = ("docs/guide.md", "docs/justfile", "src/core.py", "src/app/core.py", "tests/test_a.py", "justfile")


def write_spec(repo: Path, text: str) -> None:
    """Write spec.md at the repo root and commit it.

    Args:
        repo: The repo root.
        text: The spec contents.
    """
    (repo / "spec.md").write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "spec")


def commit_files(repo: Path, files: dict[str, str]) -> str:
    """Write files, commit them, and return the commit id.

    Args:
        repo: The repo root.
        files: Relative path to new content.

    Returns:
        The new commit's id.
    """
    for name, text in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change")
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def picker_repo(gs: ModuleType, repo: Path) -> Path:
    """A repo with tracked files on both sides of the globs, a tooling spec, and mode=full recorded.

    Args:
        gs: The loaded module.
        repo: The base repo.

    Returns:
        The repo root.
    """
    for name in TRACKED_FILES:
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("v1\n")
    write_spec(repo, TOOLING_SPEC)
    run_main(gs, repo, "set", "mode=full")
    return repo


def pick(gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> str:
    """Run test-command and return its stdout, requiring exit 0.

    Args:
        gs: The loaded module.
        repo: The repo root.
        capsys: Pytest's capture fixture.
        *extra: Options after --full.

    Returns:
        Stdout without its trailing newline.
    """
    capsys.readouterr()
    assert run_main(gs, repo, "test-command", "--full", FULL, *extra) == EXIT_OK
    return capsys.readouterr().out.rstrip("\n")


class TestTestCommand:
    def test_change_outside_the_globs_prints_exactly_the_quick_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        capsys.readouterr()
        run_main(gs, picker_repo, "test-command", "--full", FULL)
        assert capsys.readouterr().out == f"{QUICK}\n"

    @pytest.mark.parametrize("name", ["src/app/core.py", "tests/test_new.py", "justfile"])
    def test_change_under_a_glob_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str], name: str
    ) -> None:
        target = picker_repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_deleted_file_under_a_glob_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (picker_repo / "src" / "core.py").unlink()
        assert pick(gs, picker_repo, capsys) == FULL

    def test_move_out_of_a_glob_counts_both_names(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        git(picker_repo, "mv", "src/core.py", "docs/old.py")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_a_glob_without_a_wildcard_matches_the_root_file_only(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (picker_repo / "docs" / "justfile").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == QUICK

    def test_star_does_not_cross_a_directory(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write_spec(picker_repo, TOOLING_SPEC.replace("src/**, tests/**, justfile", "src/*.py"))
        (picker_repo / "src" / "app" / "core.py").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == QUICK
        (picker_repo / "src" / "core.py").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_double_star_crosses_directories(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        commit_files(picker_repo, {"src/a/b/c.py": "v1\n"})
        (picker_repo / "src" / "a" / "b" / "c.py").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_no_changed_file_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert pick(gs, picker_repo, capsys) == FULL

    @pytest.mark.parametrize("keep", [0, 1])
    def test_a_spec_with_only_one_line_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str], keep: int
    ) -> None:
        lines = TOOLING_SPEC.splitlines(keepends=True)
        quick_and_paths = [index for index, line in enumerate(lines) if line.startswith("**")]
        del lines[quick_and_paths[1 - keep]]
        write_spec(picker_repo, "".join(lines))
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_a_missing_spec_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (picker_repo / "spec.md").unlink()
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_a_spec_that_is_not_utf8_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (picker_repo / "spec.md").write_bytes(b"\xff\xfe\x00bad")
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_lines_in_a_fence_or_under_another_heading_are_not_read(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        pair = "**Quick command:** uv run pytest\n**Full command paths:** src/**\n"
        fenced = f"## Available tooling\n\n```text\n{pair}```\n"
        elsewhere = f"## Available tooling\n\nIntro.\n\n## Notes\n\n{pair}"
        for text in (fenced, elsewhere):
            write_spec(picker_repo, f"# Spec\n\n{text}")
            (picker_repo / "docs" / "guide.md").write_text("v2\n")
            assert pick(gs, picker_repo, capsys) == FULL

    @pytest.mark.parametrize("setting", [None, "mode=step"])
    def test_no_mode_or_step_mode_prints_the_full_command(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], setting: str | None
    ) -> None:
        (repo / "docs").mkdir()
        (repo / "docs" / "guide.md").write_text("v1\n")
        write_spec(repo, TOOLING_SPEC)
        if setting:
            run_main(gs, repo, "set", setting)
        (repo / "docs" / "guide.md").write_text("v2\n")
        assert pick(gs, repo, capsys) == FULL

    def test_section_mode_picks_like_full_mode(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, picker_repo, "set", "mode=section")
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == QUICK

    def test_the_sweep_batch_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, picker_repo, "start-batch", "sweep")
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_start_batch_keeps_the_mode_and_show_prints_it(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(gs, picker_repo, "start-batch", "picker")
        assert state_of(picker_repo)["mode"] == "full"
        capsys.readouterr()
        run_main(gs, picker_repo, "show")
        assert json.loads(capsys.readouterr().out)["mode"] == "full"

    def test_it_writes_nothing(self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        state_file = picker_repo.parent / "state.json"
        state_before = state_file.read_bytes()
        status_before = git(picker_repo, "status", "--porcelain")
        pick(gs, picker_repo, capsys)
        assert state_file.read_bytes() == state_before
        assert git(picker_repo, "status", "--porcelain") == status_before

    def test_rev_reads_a_commit_on_a_clean_tree(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        docs_only = commit_files(picker_repo, {"docs/guide.md": "v2\n"})
        assert pick(gs, picker_repo, capsys, "--rev", docs_only) == QUICK
        code = commit_files(picker_repo, {"src/app/core.py": "v2\n"})
        assert pick(gs, picker_repo, capsys, "--rev", code) == FULL
        both = commit_files(picker_repo, {"docs/guide.md": "v3\n", "tests/test_a.py": "v3\n"})
        assert pick(gs, picker_repo, capsys, "--rev", both) == FULL

    def test_rev_ignores_the_working_tree(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        docs_only = commit_files(picker_repo, {"docs/guide.md": "v2\n"})
        (picker_repo / "src" / "core.py").write_text("dirty\n")
        assert pick(gs, picker_repo, capsys, "--rev", docs_only) == QUICK

    def test_rev_reads_against_the_first_parent_only(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        commit_files(picker_repo, {"src/app/core.py": "v2\n"})
        second = commit_files(picker_repo, {"docs/guide.md": "v2\n"})
        assert pick(gs, picker_repo, capsys, "--rev", second) == QUICK

    def test_rev_counts_a_move_out_of_a_glob(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        git(picker_repo, "mv", "src/core.py", "docs/old.py")
        git(picker_repo, "commit", "-q", "-m", "move")
        assert pick(gs, picker_repo, capsys, "--rev", git(picker_repo, "rev-parse", "HEAD")) == FULL

    def test_rev_that_git_cannot_resolve_exits_1_naming_it(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        capsys.readouterr()
        assert run_main(gs, picker_repo, "test-command", "--full", FULL, "--rev", "no-such-rev") == EXIT_ERROR
        captured = capsys.readouterr()
        assert "no-such-rev" in captured.err
        assert captured.out == ""

    @pytest.mark.parametrize("setting", [None, "mode=step", "batch=sweep"])
    def test_rev_still_gives_the_full_command_when_the_run_rules_the_quick_one_out(
        self, gs: ModuleType, repo: Path, capsys: pytest.CaptureFixture[str], setting: str | None
    ) -> None:
        (repo / "docs").mkdir()
        (repo / "docs" / "guide.md").write_text("v1\n")
        write_spec(repo, TOOLING_SPEC)
        run_main(gs, repo, "set", "mode=full")
        if setting == "mode=step":
            run_main(gs, repo, "set", setting)
        elif setting == "batch=sweep":
            run_main(gs, repo, "start-batch", "sweep")
        else:
            run_main(gs, repo, "set", "mode=null")
        docs_only = commit_files(repo, {"docs/guide.md": "v2\n"})
        assert pick(gs, repo, capsys, "--rev", docs_only) == FULL

    def test_rev_on_a_root_commit_compares_it_with_the_empty_tree(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        root = git(picker_repo, "rev-list", "--max-parents=0", "HEAD")
        assert pick(gs, picker_repo, capsys, "--rev", root) == QUICK

    def test_a_non_ascii_path_under_a_glob_prints_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tracked = commit_files(picker_repo, {"src/\u00e9.py": "v1\n"})
        (picker_repo / "src" / "\u00e9.py").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL
        git(picker_repo, "checkout", "--", "src")
        (picker_repo / "src" / "\u00f1ew.py").write_text("v1\n")
        assert pick(gs, picker_repo, capsys) == FULL
        assert pick(gs, picker_repo, capsys, "--rev", tracked) == FULL

    def test_it_reads_the_spec_and_untracked_files_from_the_repo_root_when_run_in_a_subdirectory(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (picker_repo / "src" / "app" / "fresh.py").write_text("v1\n")
        capsys.readouterr()
        code = gs.main(
            ["--state", str(picker_repo.parent / "state.json"), "test-command", "--full", FULL],
            cwd=picker_repo / "docs",
        )
        assert code == EXIT_OK
        assert capsys.readouterr().out == f"{FULL}\n"
        (picker_repo / "src" / "app" / "fresh.py").unlink()
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        code = gs.main(
            ["--state", str(picker_repo.parent / "state.json"), "test-command", "--full", FULL],
            cwd=picker_repo / "docs",
        )
        assert capsys.readouterr().out == f"{QUICK}\n"


CHECKER_PATH = SCRIPT_PATH.parent / "check-artifacts.py"
CHECKED_SPEC = """# Demo

## Starting context

Familiar.

## Project overview

A demo.

## Invariants

- deps: frozen

## Available tooling

**MCPs:** none

{tooling}

## Roadmap / phase log

**Upcoming:** none

## Goals

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---|---|---|---|---|
| Login | shipped | none | yes | yes |

### Login

Users sign in.

## Non-goals

- Never SSO.

## Component boundaries

One module.

## Success criteria

Tests pass.
"""


def checker_exit(spec: Path) -> int:
    """Run check-artifacts.py on a spec and return its exit code.

    Args:
        spec: The spec.md path.

    Returns:
        The checker's exit code.
    """
    return subprocess.run([sys.executable, str(CHECKER_PATH), str(spec)], capture_output=True, check=False).returncode


class TestCheckerAgreement:
    def test_a_pair_the_checker_passes_gives_the_quick_command_for_a_docs_only_change(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tooling = "**Quick command:** uv run pytest\n\n**Full command paths:** src/**, tests/**, justfile"
        write_spec(picker_repo, CHECKED_SPEC.format(tooling=tooling))
        (picker_repo / "docs" / "guide.md").write_text("v2\n")

        assert checker_exit(picker_repo / "spec.md") == EXIT_OK
        assert pick(gs, picker_repo, capsys) == QUICK

    def test_backticked_globs_still_give_the_full_command_for_a_change_under_one(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tooling = "**Quick command:** uv run pytest\n\n**Full command paths:** `tests/**`, `src/*.py`"
        write_spec(picker_repo, CHECKED_SPEC.format(tooling=tooling))
        (picker_repo / "tests" / "new.py").write_text("v2\n")

        assert checker_exit(picker_repo / "spec.md") == EXIT_OK
        assert pick(gs, picker_repo, capsys) == FULL

    def test_a_backticked_quick_command_prints_without_its_backticks(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tooling = "**Quick command:** `uv run pytest`\n\n**Full command paths:** `src/**`"
        write_spec(picker_repo, CHECKED_SPEC.format(tooling=tooling))
        (picker_repo / "docs" / "guide.md").write_text("v2\n")

        assert checker_exit(picker_repo / "spec.md") == EXIT_OK
        assert pick(gs, picker_repo, capsys) == QUICK

    @pytest.mark.parametrize(
        "paths",
        [
            "`tests/**, src/*.py`",
            "``tests/**``, ``src/*.py``",
            "``tests/**, src/*.py``",
            '"tests/**", "src/*.py"',
            "'tests/**', 'src/*.py'",
            "tests/**, `src/*.py",
            "tests/ **, src/*.py",
            "./tests/**, ./src/*.py",
            "/tests/**, /src/*.py",
            "{tests/**,src/*.py}",
            "[t]ests/**, [s]rc/*.py",
            "tests\\**, src\\*.py",
            "``, tests/**, src/*.py",
            "tests/, src/",
            "tests/**/, src/",
            "tests//**, src//*.py",
            "tests/../tests/**, src/../src/*.py",
            "\u201ctests/**\u201d, \u201csrc/*.py\u201d",
            "<tests/**>, <src/*.py>",
            "(tests/**), (src/*.py)",
            "tests/**; src/*.py",
            "tests/**\u3001src/*.py",
            "~/tests/**, $HOME/src/*.py",
            "tests/**!, src/*.py!",
            "tests/**, src/*.py,",
            "`tests/**, src/*.py,`",
            "tests/**,\nsrc/*.py",
            "src/*.py,\n  tests/**",
            "tests/**\n**Full command paths:** src/*.py",
            "src/*.py\n**Full command paths:** tests/**",
            "tests/**\u2028, src/*.py",
            "src/*.py\u2028, tests/**",
        ],
    )
    @pytest.mark.parametrize("edited", ["tests/c.py", "src/b.py"])
    def test_a_paths_value_the_checker_passes_but_no_glob_can_match_gives_the_full_command(
        self,
        gs: ModuleType,
        picker_repo: Path,
        capsys: pytest.CaptureFixture[str],
        paths: str,
        edited: str,
    ) -> None:
        tooling = f"**Quick command:** uv run pytest\n\n**Full command paths:** {paths}"
        write_spec(picker_repo, CHECKED_SPEC.format(tooling=tooling))
        target = picker_repo / edited
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("v2\n")

        assert checker_exit(picker_repo / "spec.md") == EXIT_OK
        assert pick(gs, picker_repo, capsys) == FULL

    def test_stray_spacing_and_empty_items_still_match_their_globs(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tooling = "**Quick command:** uv run pytest\n\n**Full command paths:**   tests/** ,, `src/*.py`   "
        write_spec(picker_repo, CHECKED_SPEC.format(tooling=tooling))
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        assert checker_exit(picker_repo / "spec.md") == EXIT_OK
        assert pick(gs, picker_repo, capsys) == QUICK

        (picker_repo / "tests" / "new.py").write_text("v2\n")
        assert pick(gs, picker_repo, capsys) == FULL

    def test_a_fenced_quick_line_passes_the_checker_and_gives_the_full_command(
        self, gs: ModuleType, picker_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write_spec(picker_repo, CHECKED_SPEC.format(tooling="```\n**Quick command:** uv run pytest\n```"))
        (picker_repo / "docs" / "guide.md").write_text("v2\n")

        assert checker_exit(picker_repo / "spec.md") == EXIT_OK
        assert pick(gs, picker_repo, capsys) == FULL


class TestTestCommandSubprocess:
    def test_test_command_prints_the_pick_on_stdout_and_nothing_on_stderr(self, picker_repo: Path) -> None:
        (picker_repo / "docs" / "guide.md").write_text("v2\n")
        result = run_script(
            picker_repo, "--state", str(picker_repo.parent / "state.json"), "test-command", "--full", FULL
        )
        assert result.returncode == EXIT_OK
        assert result.stdout == f"{QUICK}\n"
        assert result.stderr == ""

    def test_test_command_outside_a_git_repo_exits_1_with_a_message(self, tmp_path: Path) -> None:
        result = run_script(tmp_path, "test-command", "--full", FULL)
        assert result.returncode == EXIT_ERROR
        assert "goal-state.py:" in result.stderr
        assert result.stdout == ""
