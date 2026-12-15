# ABOUTME: Tests for bpe/hooks/artifact-check.py, run as a subprocess with the hook JSON on stdin.
# ABOUTME: Pins when the hook acts, what PostToolUse and Stop report, the fail-open rule, and the registration.
"""Tests for the artifact-check PostToolUse and Stop hook."""

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from test_check_artifacts import CLEAN_PLAN, CLEAN_SPEC, CLEAN_TODO, NO_TABLE_SPEC, with_legacy_line

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_PATH = REPO_ROOT / "bpe" / "hooks" / "artifact-check.py"
HOOKS_JSON = REPO_ROOT / "bpe" / "hooks" / "hooks.json"
GIT = [
    "git",
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "user.name=t",
    "-c",
    "user.email=t@t",
]
PRE_07_SPEC = "# Old\n\n## Goals\n\nSomething.\n"
BAD_PLAN = CLEAN_PLAN.replace("**Tools:** none\n\n", "", 1)
SHORT_PLAN = CLEAN_PLAN.replace("### Step 2: Document the thing (task)\n\n1. Write it.\n\n", "", 1)

Result = tuple[int, str, str]


def run_hook(stdin_text: str, cwd: Path, script: Path = HOOK_PATH) -> Result:
    """Run the hook script with text on stdin.

    Args:
        stdin_text: The raw stdin contents.
        cwd: The working directory of the hook process.
        script: The hook script to run.

    Returns:
        The exit code, stdout, and stderr.
    """
    done = subprocess.run(
        [sys.executable, str(script)], input=stdin_text, capture_output=True, text=True, cwd=cwd, check=False
    )
    return done.returncode, done.stdout, done.stderr


def post(
    cwd: Path, file_path: str | Path, tool: str = "Write", script: Path = HOOK_PATH, run_in: Path | None = None
) -> Result:
    """Run the PostToolUse hook for one write.

    Args:
        cwd: The `cwd` field of the hook JSON.
        file_path: The `tool_input.file_path` field.
        tool: The tool name.
        script: The hook script to run.
        run_in: The process working directory; `cwd` when None.

    Returns:
        The exit code, stdout, and stderr.
    """
    payload = {
        "hook_event_name": "PostToolUse",
        "cwd": str(cwd),
        "tool_name": tool,
        "tool_input": {"file_path": str(file_path)},
    }
    return run_hook(json.dumps(payload), run_in or cwd, script)


def stop(cwd: Path, active: bool = False) -> Result:
    """Run the Stop hook.

    Args:
        cwd: The `cwd` field of the hook JSON.
        active: The `stop_hook_active` field.

    Returns:
        The exit code, stdout, and stderr.
    """
    payload = {"hook_event_name": "Stop", "cwd": str(cwd), "stop_hook_active": active}
    return run_hook(json.dumps(payload), cwd)


def git(root: Path, *args: str) -> None:
    """Run git in a repo, with hooks and signing off.

    Args:
        root: The repo directory.
        *args: The git arguments.
    """
    subprocess.run([*GIT, "-C", str(root), *args], check=True, capture_output=True)


def make_repo(root: Path, files: dict[str, str] | None = None, commit: bool = True) -> Path:
    """Create a git repo holding a strict, passing spec.md plus any other files.

    Args:
        root: The repo directory (created when missing).
        files: Relative path to contents; overrides the default spec.md.
        commit: Whether to commit the files.

    Returns:
        The repo root.
    """
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    contents = {"spec.md": CLEAN_SPEC, **(files or {})}
    for name, text in contents.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    if commit:
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "init")
    return root.resolve()


def load_hook() -> ModuleType:
    """Load artifact-check.py as a module.

    Returns:
        The executed module object.

    Raises:
        ImportError: When the script cannot be located for loading.
    """
    spec = importlib.util.spec_from_file_location("artifact_check", HOOK_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {HOOK_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assert_silent(result: Result) -> None:
    """Assert exit 0 with empty stdout and stderr.

    Args:
        result: The hook result.
    """
    assert result == (0, "", "")


class TestSilentCases:
    """The hook stays quiet whenever it has no business acting."""

    def test_stdin_that_is_not_json(self, tmp_path: Path) -> None:
        assert_silent(run_hook("not json {", tmp_path))

    def test_directory_that_is_not_a_work_tree(self, tmp_path: Path) -> None:
        # A failing spec in the directory gives a hook that acts outside a work tree something to report.
        (tmp_path / "spec.md").write_text(NO_TABLE_SPEC)

        assert_silent(post(tmp_path, tmp_path / "spec.md"))
        assert_silent(stop(tmp_path))

    def test_repo_with_no_spec_and_a_failing_plan(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"plan.md": BAD_PLAN})
        (repo / "spec.md").unlink()

        assert_silent(post(repo, repo / "plan.md"))
        assert_silent(stop(repo))

    def test_pre_07_spec(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": PRE_07_SPEC, "plan.md": BAD_PLAN}, commit=False)

        assert_silent(post(repo, repo / "plan.md"))
        assert_silent(stop(repo))

    def test_unknown_event(self, tmp_path: Path) -> None:
        # An uncommitted failing spec gives a hook that acts on any event something to report.
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC}, commit=False)

        assert_silent(run_hook(json.dumps({"hook_event_name": "SessionStart", "cwd": str(repo)}), repo))

    def test_missing_cwd_or_tool_input(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})
        no_cwd = {"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": "spec.md"}}
        no_input = {"hook_event_name": "PostToolUse", "cwd": str(repo), "tool_name": "Write"}
        stop_no_cwd = {"hook_event_name": "Stop"}

        for payload in (no_cwd, no_input, stop_no_cwd):
            assert_silent(run_hook(json.dumps(payload), repo))

    def test_layout_probe_ignores_fenced_headings(self, tmp_path: Path) -> None:
        fenced = "# Old\n\n```markdown\n## Invariants\n```\n"
        repo = make_repo(tmp_path / "r", {"spec.md": fenced, "plan.md": BAD_PLAN}, commit=False)

        assert not load_hook().is_bpe_repo(repo)
        assert_silent(post(repo, repo / "plan.md"))

    def test_legacy_marked_07_spec_counts_as_a_bpe_repo(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": with_legacy_line(CLEAN_SPEC)})

        assert load_hook().is_bpe_repo(repo)
        assert not load_hook().is_bpe_repo(tmp_path)


class TestPostToolUse:
    """PostToolUse reports hard failures on stderr with exit 2."""

    def test_spec_write_with_a_hard_failure(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)

        code, out, err = post(repo, repo / "spec.md")

        assert code == 2
        assert out == ""
        assert "goals-status-table" in err
        assert err.count("fix before the turn ends") == 1

    def test_spec_write_with_no_failure(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")

        assert_silent(post(repo, repo / "spec.md"))

    def test_spec_write_with_an_uncited_decision(self, tmp_path: Path) -> None:
        decisions = "# Decisions\n\n- D-0001 (2026-12-13): Q?\n  Answer: A.\n"
        repo = make_repo(tmp_path / "r", {".ai-sessions/decisions.md": decisions})

        code, out, err = post(repo, repo / "spec.md")

        assert code == 2
        assert out == ""
        assert "decision-uncited" in err
        assert "D-0001" in err

    def test_legacy_spec_with_warnings(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": with_legacy_line(NO_TABLE_SPEC)})

        assert_silent(post(repo, repo / "spec.md"))

    def test_plan_without_a_tools_line(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"plan.md": BAD_PLAN})

        code, _, err = post(repo, repo / "plan.md")

        assert code == 2
        assert "plan-tools-missing" in err

    def test_plan_write_also_checks_todo(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"plan.md": SHORT_PLAN, "todo.md": CLEAN_TODO})

        code, _, err = post(repo, repo / "plan.md")

        assert code == 2
        assert "todo-plan-mismatch" in err

    def test_other_paths_are_ignored(self, tmp_path: Path) -> None:
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "spec.md").write_text(NO_TABLE_SPEC)
        repo = make_repo(
            tmp_path / "r",
            {
                "spec.md": NO_TABLE_SPEC,
                ".ai-sessions/x/plan.md": BAD_PLAN,
                "tests/fixtures/specs/phase-scoped/spec.md": NO_TABLE_SPEC,
                "README.md": "hi\n",
            },
        )

        for target in (
            repo / ".ai-sessions" / "x" / "plan.md",
            repo / "tests" / "fixtures" / "specs" / "phase-scoped" / "spec.md",
            elsewhere / "spec.md",
            repo / "README.md",
        ):
            assert_silent(post(repo, target))

    def test_relative_path_resolves_against_cwd(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})

        code, _, err = post(repo, "spec.md", run_in=tmp_path)

        assert code == 2
        assert "goals-status-table" in err

    def test_path_through_a_symlinked_directory(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})
        link = tmp_path / "link"
        link.symlink_to(repo, target_is_directory=True)

        code, _, err = post(link, link / "spec.md")

        assert code == 2
        assert "goals-status-table" in err

    def test_edit_behaves_as_write(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})

        assert post(repo, repo / "spec.md", tool="Edit")[0] == 2

    def test_missing_checker_script_is_silent(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})
        lonely = tmp_path / "lonely" / "hooks"
        lonely.mkdir(parents=True)
        copy = lonely / "artifact-check.py"
        shutil.copy(HOOK_PATH, copy)

        assert_silent(post(repo, repo / "spec.md", script=copy))

    def test_hook_never_changes_the_written_file(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})
        before = (repo / "spec.md").read_bytes()

        post(repo, repo / "spec.md")
        stop(repo)

        assert (repo / "spec.md").read_bytes() == before


class TestStop:
    """Stop blocks once per failure, then lets the turn end."""

    def test_modified_failing_spec_blocks(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)

        code, out, err = stop(repo)

        assert code == 2
        assert out == ""
        assert "goals-status-table" in err
        assert "fix them, or tell the user which failure stands and why" in err

    def test_second_stop_lets_through_with_a_system_message(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)

        code, out, err = stop(repo, active=True)

        assert code == 0
        assert err == ""
        message = json.loads(out)["systemMessage"]
        assert message == "spec.md: goals-status-table"

    def test_committed_unchanged_failure_is_ignored(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})

        assert_silent(stop(repo))

    def test_untracked_plan_and_staged_spec_are_checked(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)
        git(repo, "add", "spec.md")
        (repo / "plan.md").write_text(BAD_PLAN)

        code, _, err = stop(repo)

        assert code == 2
        assert "spec.md" in err
        assert "plan-tools-missing" in err

    def test_file_copy_without_a_hook_call_is_caught(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        source = tmp_path / "bad-spec.md"
        source.write_text(NO_TABLE_SPEC)

        shutil.copyfile(source, repo / "spec.md")

        assert stop(repo)[0] == 2

    def test_modified_passing_spec_is_silent(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(CLEAN_SPEC.replace("A demo.", "A demo, edited."))

        assert_silent(stop(repo))

    def test_two_failing_artifacts_are_both_named(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)
        (repo / "plan.md").write_text(BAD_PLAN)

        _, _, err = stop(repo)

        assert "spec.md:" in err
        assert "plan.md:" in err

    def test_modified_legacy_spec_with_warnings_is_silent(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": with_legacy_line(CLEAN_SPEC)})
        (repo / "spec.md").write_text(with_legacy_line(NO_TABLE_SPEC))

        assert_silent(stop(repo))

    def test_repo_with_no_commits_checks_root_artifacts(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC}, commit=False)

        assert stop(repo)[0] == 2

    def test_failing_todo_is_checked_against_an_unchanged_plan(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"plan.md": CLEAN_PLAN, "todo.md": CLEAN_TODO})
        (repo / "todo.md").write_text(CLEAN_TODO.replace("- [ ] Step 1: Ship the thing", "- [ ] Step 1: Ship it"))

        code, _, err = stop(repo)

        assert code == 2
        assert "todo-plan-mismatch" in err


class TestReviewFindings:
    """Behavior pinned by the pass 1 findings on the gate hook."""

    def test_the_hook_reads_fences_as_the_checker_does(self, tmp_path: Path) -> None:
        # A tilde fence holds a backtick line and the heading: both the checker and the hook see no 0.7 layout.
        fenced = "# Old\n\n~~~\n```\n## Invariants\n~~~\n"
        repo = make_repo(tmp_path / "fenced", {"spec.md": fenced, "plan.md": BAD_PLAN})

        assert not load_hook().is_bpe_repo(repo)
        assert post(repo, repo / "plan.md") == (0, "", "")

        # The same heading after the fence closes is outside it, and both read the spec as 0.7 layout.
        outside = "# Old\n\n~~~\n```\n~~~\n\n## Invariants\n"
        other = make_repo(tmp_path / "outside", {"spec.md": outside, "plan.md": BAD_PLAN})

        assert load_hook().is_bpe_repo(other)
        assert post(other, other / "plan.md")[0] == 2

    def test_copied_plan_that_breaks_an_unchanged_todo_is_caught_at_stop(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"plan.md": CLEAN_PLAN, "todo.md": CLEAN_TODO})
        (repo / "plan.md").write_text(SHORT_PLAN)

        code, _, err = stop(repo)

        assert code == 2
        assert "todo-plan-mismatch" in err

    def test_one_deadline_covers_every_subprocess(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)
        real_git = shutil.which("git")
        fake_bin = tmp_path / "bin"
        fake_bin.mkdir()
        fake_git = fake_bin / "git"
        fake_git.write_text(f'#!/bin/sh\nsleep 0.7\nexec "{real_git}" "$@"\n')
        fake_git.chmod(0o755)
        monkeypatch.setenv("PATH", f"{fake_bin}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"hook_event_name": "Stop", "cwd": str(repo)})))
        hook: Any = load_hook()
        monkeypatch.setattr(hook, "TIMEOUT_SECONDS", 1.0)
        started = time.monotonic()

        code = hook.main()

        captured = capsys.readouterr()
        assert (code, captured.out, captured.err) == (0, "", "")
        assert time.monotonic() - started < 1.6

    def test_symlinked_root_spec_is_checked_after_a_write(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"docs/spec.md": NO_TABLE_SPEC})
        (repo / "spec.md").unlink()
        (repo / "spec.md").symlink_to(repo / "docs" / "spec.md")

        code, _, err = post(repo, repo / "spec.md")

        assert code == 2
        assert "goals-status-table" in err

    def test_system_message_is_one_line_per_failing_file(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)
        (repo / "plan.md").write_text(BAD_PLAN)

        _, out, _ = stop(repo, active=True)

        lines = json.loads(out)["systemMessage"].splitlines()
        assert len(lines) == 2
        assert lines[0].startswith("spec.md: ")
        assert lines[1].startswith("plan.md: ")

    def test_script_carries_a_pep_723_header(self) -> None:
        lines = HOOK_PATH.read_text().splitlines()

        assert lines[0].startswith("#!")
        assert lines[1] == "# /// script"
        assert '# requires-python = ">=3.11"' in lines[2:6]

    def test_checker_that_fails_to_load_is_silent(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r", {"spec.md": NO_TABLE_SPEC})
        base = tmp_path / "plugin"
        (base / "hooks").mkdir(parents=True)
        (base / "scripts").mkdir()
        shutil.copy(HOOK_PATH, base / "hooks" / "artifact-check.py")
        (base / "scripts" / "check-artifacts.py").write_text("def broken(:\n")

        assert_silent(post(repo, repo / "spec.md", script=base / "hooks" / "artifact-check.py"))
        assert_silent(stop(repo))


class TestWholeSequence:
    """One repo, from the first bad write to a quiet end of turn."""

    def test_report_block_release_then_fix(self, tmp_path: Path) -> None:
        repo = make_repo(tmp_path / "r")
        (repo / "spec.md").write_text(NO_TABLE_SPEC)

        assert post(repo, repo / "spec.md")[0] == 2
        assert stop(repo)[0] == 2
        code, out, _ = stop(repo, active=True)
        assert code == 0
        assert "systemMessage" in out

        (repo / "spec.md").write_text(CLEAN_SPEC.replace("A demo.", "A demo, fixed."))

        assert_silent(post(repo, repo / "spec.md"))
        assert_silent(stop(repo))


class TestRegistration:
    """hooks.json registers the hook on PostToolUse and Stop, and no PreToolUse."""

    def test_entries(self) -> None:
        config = json.loads(HOOKS_JSON.read_text())["hooks"]

        post_entries = [entry for entry in config["PostToolUse"] if entry["matcher"] == "Write|Edit"]
        assert len(post_entries) == 1
        post_hook = post_entries[0]["hooks"][0]
        assert post_hook["type"] == "command"
        assert post_hook["command"].endswith('hooks/artifact-check.py"')
        assert post_hook["timeout"] == 10

        stop_hook = config["Stop"][0]["hooks"][0]
        assert stop_hook["command"] == post_hook["command"]
        assert stop_hook["timeout"] == 10

        context = [entry for entry in config["PostToolUse"] if entry["matcher"] == "Agent|SendMessage"]
        assert context[0]["hooks"][0]["command"] == 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/context-check.py"'
        assert "PreToolUse" not in config

    def test_description_names_both_hooks(self) -> None:
        description = json.loads(HOOKS_JSON.read_text())["description"]

        assert "context-check" in description
        assert "artifact-check" in description
