# ABOUTME: Tests for bpe/scripts/validate-report.py: report shape and its match with the recorded test run.
# ABOUTME: Loads both scripts by path because their hyphenated filenames cannot be imported by name.
"""Tests for validate-report.py against throwaway git repositories."""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "bpe" / "scripts"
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
TEST_CMD = "echo ok"
EXIT_OK = 0
EXIT_PROBLEM = 1
EXIT_USAGE = 2


def load(name: str, filename: str) -> ModuleType:
    """Load a script as a module by path.

    Args:
        name: The module name to register.
        filename: The script's file name under bpe/scripts.

    Returns:
        The executed module.

    Raises:
        ImportError: When the script cannot be located for loading.
    """
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


VR = load("validate_report", "validate-report.py")
GS = load("goal_state_for_report", "goal-state.py")
KINDS = ("implement", "fix", "finalize")
FIELDS = {kind: VR.report_fields(kind) for kind in (*KINDS, "failure")}

SAMPLES = {
    "Tests": f"{TEST_CMD} → 0 (1 passed)",
    "Self-check": "ruff check . → 0; mypy → 0",
    "Known-defects": "none",
    "Dropped": "none",
    "TodoDelta": "[x] Step 1: Add the thing",
    "Mode": "implement",
}
HEADERS = {"implement": "Implement-Report:", "fix": "Fix-Report:", "finalize": "Finalize-Report:"}
HEADERS_SET = frozenset(HEADERS.values())


def make_report(kind: str, **overrides: str | None) -> str:
    """Build a complete report of one kind, with fields replaced or dropped.

    Args:
        kind: implement, fix, finalize, or failure.
        **overrides: A field name with dashes written as underscores, mapped to its new value; None drops the field.

    Returns:
        The report text.
    """
    lines = [HEADERS[kind]] if kind in HEADERS else []
    replaced = {key.replace("_", "-"): value for key, value in overrides.items()}
    for field in FIELDS[kind]:
        name = field.removesuffix(":")
        value = replaced[name] if name in replaced else SAMPLES.get(name, "sample")
        if name == "Mode" and name not in replaced:
            value = kind
        if value is not None:
            lines.append(f"{field:<12}{value}")
    return "\n".join(lines) + "\n"


def git(repo: Path, *args: str) -> None:
    """Run git in repo with hooks and signing off.

    Args:
        repo: Working directory.
        *args: Git arguments.
    """
    subprocess.run(["git", *GIT_QUIET, *args], cwd=repo, capture_output=True, text=True, check=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Create a git repo with one committed file.

    Args:
        tmp_path: Pytest's per-test directory.

    Returns:
        The repo root.
    """
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "work")
    (root / "a.txt").write_text("one\n")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def record(repo: Path, command: str = TEST_CMD) -> None:
    """Record a test run in the state file beside the repo.

    Args:
        repo: The repo.
        command: The command run-tests runs.
    """
    GS.main(["--state", str(repo.parent / "state.json"), "run-tests", "--", command], cwd=repo)


def validate(repo: Path, text: str, *extra: str, name: str = "report.txt") -> int:
    """Validate report text through main().

    Args:
        repo: The repo.
        text: The report.
        *extra: Extra arguments; the defaults are the state file, the repo, and the test command.
        name: The file name to write the report to.

    Returns:
        The exit code.
    """
    report = repo.parent / name
    report.write_text(text)
    options = list(extra) or ["--state", str(repo.parent / "state.json"), "--repo", str(repo), "--test-cmd", TEST_CMD]
    code: int = VR.main([*options, str(report)])
    return code


class TestComplete:
    @pytest.mark.parametrize("kind", KINDS)
    def test_a_complete_report_with_a_matching_record_passes(
        self, repo: Path, kind: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        record(repo)
        assert validate(repo, make_report(kind)) == EXIT_OK
        assert capsys.readouterr().err == ""

    def test_a_failure_block_passes_with_no_record(self, repo: Path) -> None:
        assert validate(repo, make_report("failure")) == EXIT_OK


class TestFields:
    @pytest.mark.parametrize(
        ("kind", "field"),
        [
            (kind, field.removesuffix(":"))
            for kind in (*KINDS, "failure")
            for field in FIELDS[kind]
            if (kind, field) != ("failure", "Failure:")
        ],
    )
    def test_a_missing_field_is_named(
        self, repo: Path, kind: str, field: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        record(repo)
        report = make_report(kind, **{field.replace("-", "_"): None})
        assert validate(repo, report) == EXIT_PROBLEM
        assert f"{field}:" in capsys.readouterr().err

    def test_a_block_with_no_failure_field_is_no_report(self, repo: Path) -> None:
        assert validate(repo, make_report("failure", Failure=None)) == EXIT_PROBLEM

    def test_an_empty_value_fails(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        assert validate(repo, make_report("implement", Blockers="")) == EXIT_PROBLEM
        assert "Blockers:" in capsys.readouterr().err

    def test_a_repeated_field_fails(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        assert validate(repo, make_report("implement") + "Blockers:   none\n") == EXIT_PROBLEM
        assert "Blockers:" in capsys.readouterr().err

    def test_every_problem_is_listed_one_per_line(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        report = make_report("implement", Files=None, Blockers=None)
        assert validate(repo, report) == EXIT_PROBLEM
        err = capsys.readouterr().err
        assert len([line for line in err.splitlines() if line.strip()]) >= 2
        assert "Files:" in err
        assert "Blockers:" in err

    def test_todo_delta_may_continue_on_following_lines(self, repo: Path) -> None:
        record(repo)
        report = make_report("implement", TodoDelta="\n- [x] Step 1: a\n- [x] Step 2: b")
        assert validate(repo, report) == EXIT_OK

    def test_todo_delta_with_nothing_fails(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        assert validate(repo, make_report("implement", TodoDelta="")) == EXIT_PROBLEM
        assert "TodoDelta:" in capsys.readouterr().err


class TestKnownDefectsAndSelfCheck:
    def test_known_defects_other_than_none_fails_on_a_ready_report(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        record(repo)
        assert validate(repo, make_report("implement", Known_defects="a.py: broken")) == EXIT_PROBLEM
        assert "Known-defects" in capsys.readouterr().err

    @pytest.mark.parametrize("value", ["ruff check .", "ruff check . → 0; mypy", "ruff check . → 1", "x → 0; y → 2"])
    def test_a_self_check_entry_without_a_zero_exit_fails(
        self, repo: Path, value: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        record(repo)
        assert validate(repo, make_report("implement", Self_check=value)) == EXIT_PROBLEM
        assert "Self-check" in capsys.readouterr().err


class TestHiddenSelfCheckExits:
    @pytest.mark.parametrize(
        "value",
        [
            "ruff check . → 1 (3 errors); ruff format --check . → 0",
            "ruff check . → 1, text; ruff format --check . → 0",
            "ruff check .; ruff format --check . → 0",
            "ruff check . → 1 (3 errors), ruff format --check . → 0",
            "ruff check . → 1\nruff format --check . → 0",
            "ruff check . → 1 and ruff format --check . → 0",
            'echo "(" → 1; ruff format --check . → 0',
        ],
        ids=[
            "noted-nonzero",
            "trailing-text",
            "entry-without-exit",
            "comma-joined",
            "one-per-line",
            "and-joined",
            "unbalanced-parenthesis",
        ],
    )
    def test_a_bad_entry_is_not_folded_into_a_later_zero(self, repo: Path, value: str) -> None:
        assert validate(repo, make_report("implement", Self_check=value), "--shape-only") == EXIT_PROBLEM

    @pytest.mark.parametrize(
        "value",
        ["ruff check . → 0 (clean); mypy → 0", "just check → 0", "a → 0; b → 0; c → 0 (3 passed)"],
    )
    def test_the_documented_forms_still_pass(self, repo: Path, value: str) -> None:
        assert validate(repo, make_report("implement", Self_check=value), "--shape-only") == EXIT_OK


class TestSelfCheckClosure:
    @pytest.mark.parametrize(
        "value",
        [
            "ruff check . -> 1, ruff format --check . → 0",
            "ruff check . →\t1, ruff format --check . → 0",
            "ruff check . →\u00a01 | ruff format --check . → 0",
            "ruff check . ⟶ 1, ruff format --check . → 0",
            "ruff check . => 1 then ruff format --check . → 0",
            "ruff check . → 0, ruff format --check . → 1",
            "ruff check . → 0 (see → 1); mypy → 0",
            "ruff check . → 0\nmypy → 2",
            "ruff check . → 0 mypy →1",
            "ruff check . → -1",
            "ruff check . → 01",
            "ruff check . → 0x1",
            "ruff check . → 0; →0",
            "ruff check . → 0; mypy →",
            "ruff check . → 0; mypy",
            "→ 0; ruff check . → 0",
            ";",
            " ; ; ",
        ],
        ids=[
            "ascii-arrow",
            "tab-spacing",
            "nbsp-pipe",
            "lookalike-arrow",
            "fat-arrow-then",
            "nonzero-last",
            "nonzero-in-note",
            "newline-nonzero",
            "tight-arrow",
            "signed",
            "leading-zero",
            "hex",
            "no-command",
            "no-exit-at-end",
            "no-arrow-at-end",
            "no-command-at-start",
            "only-a-separator",
            "only-separators",
        ],
    )
    def test_no_nonzero_or_missing_exit_gets_through(self, repo: Path, value: str) -> None:
        assert validate(repo, make_report("fix", Self_check=value), "--shape-only") == EXIT_PROBLEM

    def test_an_empty_self_check_value_fails(self, repo: Path) -> None:
        assert validate(repo, make_report("fix", Self_check=""), "--shape-only") == EXIT_PROBLEM

    @pytest.mark.parametrize("kind", ["implement", "fix"])
    def test_every_self_check_form_the_protocol_and_agent_show_passes(self, repo: Path, kind: str) -> None:
        shown = [
            "just check → 0",
            "uv run ruff check . → 0; uv run ruff format --check . → 0",
            "cmd → 0; cmd → 0",
            "test -f a → 0 (checked a); (test -f b; test -f c) → 0",
        ]
        for value in shown:
            assert validate(repo, make_report(kind, Self_check=value), "--shape-only") == EXIT_OK, value


class TestRedTests:
    @pytest.mark.parametrize("kind", ["implement", "fix", "finalize"])
    def test_a_report_and_a_record_that_agree_on_a_red_exit_fail(self, repo: Path, kind: str) -> None:
        record(repo, "exit 1")
        report = make_report(kind, Tests="exit 1 → 1 (1 failed)")
        assert (
            validate(
                repo, report, "--state", str(repo.parent / "state.json"), "--repo", str(repo), "--test-cmd", "exit 1"
            )
            == EXIT_PROBLEM
        )

    def test_shape_only_refuses_a_red_exit_too(self, repo: Path) -> None:
        assert validate(repo, make_report("fix", Tests="x → 2 (bad)"), "--shape-only") == EXIT_PROBLEM

    def test_shape_only_refuses_a_red_exit_hidden_by_an_arrow_in_the_note(self, repo: Path) -> None:
        tests = "true && echo ok → 1 (failed → 0 left)"
        assert validate(repo, make_report("implement", Tests=tests), "--shape-only") == EXIT_PROBLEM


class TestUsageErrors:
    def test_a_record_with_no_exit_or_tree_is_a_usage_error(self, repo: Path) -> None:
        state = repo.parent / "state.json"
        state.write_text(json.dumps({"test_runs": [{"command": TEST_CMD}]}))
        assert validate(repo, make_report("implement")) == EXIT_USAGE

    def test_a_state_file_that_cannot_be_read_is_a_usage_error(self, repo: Path) -> None:
        state = repo.parent / "state.json"
        state.mkdir()
        assert validate(repo, make_report("implement")) == EXIT_USAGE

    @pytest.mark.parametrize(
        "state",
        [
            "[]",
            '"text"',
            "null",
            '{"test_runs": "x"}',
            '{"test_runs": {"a": 1}}',
            '{"test_runs": null}',
            '{"test_runs": ["x"]}',
            '{"test_runs": [[]]}',
            '{"test_runs": [{"command": "echo ok", "exit": "0", "tree": "t"}]}',
            '{"test_runs": [{"command": "echo ok", "exit": true, "tree": "t"}]}',
            '{"test_runs": [{"command": "echo ok", "exit": 0, "tree": 5}]}',
            '{"test_runs": [{"command": "echo ok", "exit": 0}]}',
            '{"test_runs": [{"command": "echo ok", "tree": "t"}]}',
        ],
        ids=[
            "list",
            "string",
            "null",
            "runs-string",
            "runs-object",
            "runs-null",
            "record-string",
            "record-list",
            "exit-string",
            "exit-bool",
            "tree-number",
            "no-tree",
            "no-exit",
        ],
    )
    def test_a_state_file_with_the_wrong_shape_is_a_usage_error(self, repo: Path, state: str) -> None:
        (repo.parent / "state.json").write_text(state)
        assert validate(repo, make_report("implement")) == EXIT_USAGE

    def test_a_state_file_that_is_not_utf8_is_a_usage_error(self, repo: Path) -> None:
        (repo.parent / "state.json").write_bytes(b"\xff\xfe{")
        assert validate(repo, make_report("implement")) == EXIT_USAGE

    def test_a_state_file_with_no_test_runs_key_is_a_refused_report(self, repo: Path) -> None:
        (repo.parent / "state.json").write_text("{}")
        assert validate(repo, make_report("implement")) == EXIT_PROBLEM

    def test_a_state_file_that_is_missing_is_a_refused_report(self, repo: Path) -> None:
        assert validate(repo, make_report("implement")) == EXIT_PROBLEM

    def test_a_report_that_is_a_directory_is_a_usage_error(self, repo: Path) -> None:
        assert VR.main(["--shape-only", str(repo)]) == EXIT_USAGE

    def test_a_report_that_is_missing_is_a_usage_error(self, repo: Path) -> None:
        assert VR.main(["--shape-only", str(repo.parent / "nope.txt")]) == EXIT_USAGE

    def test_an_empty_report_is_a_refused_report(self, repo: Path) -> None:
        assert validate(repo, "", "--shape-only") == EXIT_PROBLEM

    def test_a_protocol_that_is_missing_is_a_usage_error(self, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(VR, "PROTOCOL_PATH", repo.parent / "nope.md")
        assert validate(repo, make_report("implement"), "--shape-only") == EXIT_USAGE

    def test_a_protocol_that_is_not_utf8_is_a_usage_error(self, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        bad = repo.parent / "protocol.md"
        bad.write_bytes(b"\xff\xfe\x00")
        monkeypatch.setattr(VR, "PROTOCOL_PATH", bad)
        assert validate(repo, make_report("implement"), "--shape-only") == EXIT_USAGE

    @pytest.mark.parametrize(
        "body", ["", "### Implement-Report\n\nno table here\n", "### Implement-Report\n| a | b |\n"]
    )
    def test_a_protocol_table_that_cannot_be_parsed_is_a_usage_error(
        self, repo: Path, monkeypatch: pytest.MonkeyPatch, body: str
    ) -> None:
        bad = repo.parent / "protocol.md"
        bad.write_text(body)
        monkeypatch.setattr(VR, "PROTOCOL_PATH", bad)
        assert validate(repo, make_report("implement"), "--shape-only") == EXIT_USAGE

    def test_a_repo_that_is_not_a_repo_is_a_usage_error(self, repo: Path) -> None:
        plain = repo.parent / "plain"
        plain.mkdir()
        assert validate(repo, make_report("implement"), "--repo", str(plain), "--test-cmd", TEST_CMD) == EXIT_USAGE

    def test_a_repo_that_is_a_file_is_a_usage_error(self, repo: Path) -> None:
        options = ["--repo", str(repo / "a.txt"), "--test-cmd", TEST_CMD]
        assert validate(repo, make_report("implement"), *options) == EXIT_USAGE

    def test_a_repo_that_is_missing_is_a_usage_error(self, repo: Path) -> None:
        options = ["--repo", str(repo.parent / "gone"), "--test-cmd", TEST_CMD]
        assert validate(repo, make_report("implement"), *options) == EXIT_USAGE

    @pytest.mark.parametrize("target", ["repo/a.txt", "gone", "plain"])
    def test_a_bad_repo_with_a_state_file_is_a_usage_error(self, repo: Path, target: str) -> None:
        record(repo)
        (repo.parent / "plain").mkdir()
        options = ["--state", str(repo.parent / "state.json"), "--repo", str(repo.parent / target)]
        assert validate(repo, make_report("implement"), *options, "--test-cmd", TEST_CMD) == EXIT_USAGE

    def test_a_goal_state_script_that_is_missing_is_a_usage_error(
        self, repo: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        record(repo)
        monkeypatch.setattr(VR, "GOAL_STATE_PATH", repo.parent / "nope.py")
        assert validate(repo, make_report("implement")) == EXIT_USAGE

    def test_a_huge_exit_number_is_a_refused_report(self, repo: Path) -> None:
        report = make_report("implement", Tests=f"{TEST_CMD} → {'9' * 5000} (x)")
        assert validate(repo, report, "--shape-only") == EXIT_PROBLEM

    def test_a_report_that_is_not_utf8_is_a_usage_error(self, repo: Path) -> None:
        report = repo.parent / "bad.txt"
        report.write_bytes(b"\xff\xfe\x00bad")
        assert VR.main(["--shape-only", str(report)]) == EXIT_USAGE


class TestTestsLine:
    def test_a_tests_line_without_an_integer_exit_fails(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        assert validate(repo, make_report("implement", Tests=f"{TEST_CMD} passed")) == EXIT_PROBLEM
        assert "Tests:" in capsys.readouterr().err

    def test_a_piped_command_fails(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        assert validate(repo, make_report("implement", Tests=f"{TEST_CMD} | tail -5 → 0 (ok)")) == EXIT_PROBLEM
        assert "Tests:" in capsys.readouterr().err

    def test_a_different_exit_code_fails(self, repo: Path) -> None:
        record(repo)
        assert validate(repo, make_report("implement", Tests=f"{TEST_CMD} → 1 (ok)")) == EXIT_PROBLEM

    def test_the_record_compared_is_the_newest_of_the_test_command(self, repo: Path) -> None:
        record(repo)
        record(repo, "exit 3")
        assert validate(repo, make_report("implement")) == EXIT_OK

    def test_no_record_of_the_test_command_fails_and_names_run_tests(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        record(repo, "exit 3")
        assert validate(repo, make_report("implement")) == EXIT_PROBLEM
        assert "goal-state.py run-tests" in capsys.readouterr().err

    def test_no_state_file_fails_and_names_run_tests(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert validate(repo, make_report("fix")) == EXIT_PROBLEM
        assert "goal-state.py run-tests" in capsys.readouterr().err


class TestTree:
    @pytest.mark.parametrize("kind", ["implement", "fix"])
    def test_an_edit_after_the_record_fails(self, repo: Path, kind: str, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        (repo / "a.txt").write_text("two\n")
        assert validate(repo, make_report(kind)) == EXIT_PROBLEM
        assert "tree" in capsys.readouterr().err

    def test_a_finalize_report_is_compared_on_command_and_exit_only(self, repo: Path) -> None:
        record(repo)
        (repo / "a.txt").write_text("two\n")
        assert validate(repo, make_report("finalize")) == EXIT_OK


class TestShapeOnly:
    @pytest.mark.parametrize("kind", KINDS)
    def test_it_skips_the_comparison(self, repo: Path, kind: str) -> None:
        assert validate(repo, make_report(kind), "--shape-only") == EXIT_OK

    def test_it_still_fails_a_missing_field(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert validate(repo, make_report("implement", Files=None), "--shape-only") == EXIT_PROBLEM
        assert "Files:" in capsys.readouterr().err


class TestDropped:
    """A case may be dropped only in a simplify round."""

    DROP = "tally/cli.py: the two-tab race"

    def options(self, repo: Path, *extra: str) -> list[str]:
        """Build the usual validate options plus extras.

        Args:
            repo: The repo.
            *extra: Extra flags.

        Returns:
            The argument list.
        """
        return ["--state", str(repo.parent / "state.json"), "--repo", str(repo), "--test-cmd", TEST_CMD, *extra]

    def test_a_fix_report_with_no_dropped_line_fails_and_names_the_field(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        record(repo)
        assert validate(repo, make_report("fix", Dropped=None)) == EXIT_PROBLEM
        assert "Dropped:" in capsys.readouterr().err

    @pytest.mark.parametrize("flags", [(), ("--simplify",)])
    def test_dropped_none_passes_with_and_without_the_flag(self, repo: Path, flags: tuple[str, ...]) -> None:
        record(repo)
        assert validate(repo, make_report("fix"), *self.options(repo, *flags)) == EXIT_OK

    def test_a_dropped_case_without_the_flag_fails(self, repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
        record(repo)
        assert validate(repo, make_report("fix", Dropped=self.DROP)) == EXIT_PROBLEM
        assert "simplify round" in capsys.readouterr().err

    def test_a_dropped_case_with_the_flag_passes(self, repo: Path) -> None:
        record(repo)
        assert validate(repo, make_report("fix", Dropped=self.DROP), *self.options(repo, "--simplify")) == EXIT_OK

    @pytest.mark.parametrize("kind", ["implement", "finalize"])
    def test_other_reports_need_no_dropped_line(self, repo: Path, kind: str) -> None:
        record(repo)
        assert "Dropped:" not in FIELDS[kind]
        assert validate(repo, make_report(kind)) == EXIT_OK

    def test_shape_only_refuses_a_missing_line_and_skips_the_simplify_rule(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert validate(repo, make_report("fix", Dropped=None), "--shape-only") == EXIT_PROBLEM
        assert "Dropped:" in capsys.readouterr().err
        assert validate(repo, make_report("fix", Dropped=self.DROP), "--shape-only") == EXIT_OK


class TestFinalizeHasNoLessons:
    def test_a_finalize_report_with_no_lessons_line_passes_shape_only(self, repo: Path) -> None:
        text = make_report("finalize", Lessons=None)

        assert "Lessons:" not in text
        assert validate(repo, text, "--shape-only") == EXIT_OK

    def test_the_required_fields_do_not_include_lessons(self) -> None:
        assert "Lessons:" not in FIELDS["finalize"]


class TestInput:
    def test_text_that_is_no_report_fails(self, repo: Path) -> None:
        assert validate(repo, "all done, tests pass\n", "--shape-only") == EXIT_PROBLEM

    def test_a_bundled_report_fails(self, repo: Path) -> None:
        bundled = "Step:       1: a\nFiles:      a\nTests:      x → 0 (ok)\nBlockers:   none\n"
        assert validate(repo, bundled, "--shape-only") == EXIT_PROBLEM

    def test_a_fenced_report_validates_like_a_bare_one(self, repo: Path) -> None:
        record(repo)
        assert validate(repo, f"```\n{make_report('fix')}```\n") == EXIT_OK

    def test_a_trailing_fenced_block_does_not_replace_a_failing_report(self, repo: Path) -> None:
        report = make_report("implement", Self_check="ruff check . → 1")
        failure = "```\nMode: implement\nStep: 1: x\nFailure: y\nAction: z\n```\n"
        assert validate(repo, report + "\n" + failure, "--shape-only") == EXIT_PROBLEM

    def test_an_indented_report_validates_like_a_bare_one(self, repo: Path) -> None:
        record(repo)
        indented = "".join(f"    {line}\n" for line in make_report("implement").splitlines())
        assert validate(repo, indented) == EXIT_OK

    def test_a_missing_test_command_without_shape_only_is_a_usage_error(self, repo: Path) -> None:
        assert validate(repo, make_report("implement"), "--state", str(repo.parent / "state.json")) == EXIT_USAGE

    def test_stdin_is_read_when_no_file_is_given(
        self, repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        import io

        monkeypatch.setattr(sys, "stdin", io.StringIO(make_report("finalize")))
        assert VR.main(["--shape-only"]) == EXIT_OK
        assert capsys.readouterr().err == ""


class TestIntegration:
    def test_run_tests_then_validate_then_edit_then_validate(self, repo: Path) -> None:
        state = repo.parent / "state.json"
        assert GS.main(["--state", str(state), "run-tests", "--", TEST_CMD], cwd=repo) == EXIT_OK
        assert validate(repo, make_report("implement")) == EXIT_OK
        (repo / "a.txt").write_text("edited\n")
        assert validate(repo, make_report("implement")) == EXIT_PROBLEM

    @pytest.mark.parametrize("kind", (*KINDS, "failure"))
    def test_the_repos_protocol_tables_parse_to_fields(self, kind: str) -> None:
        assert len(VR.report_fields(kind)) >= 4
        assert "Mode:" in VR.report_fields(kind)

    def test_the_agent_templates_pass_shape_only_when_filled(self, repo: Path) -> None:
        text = (ROOT / "bpe" / "agents" / "step-executor.md").read_text()
        blocks = re.findall(r"```\n(.*?)\n```", text, re.DOTALL)
        templates = [block for block in blocks if block.startswith(tuple(HEADERS.values())) or "Failure:" in block]
        assert len(templates) == 4
        for template in templates:
            filled = []
            for line in template.splitlines():
                name, separator, _ = line.partition(":")
                filled.append(
                    f"{name}: {SAMPLES.get(name, 'sample')}" if separator and line not in HEADERS_SET else line
                )
            assert validate(repo, "\n".join(filled) + "\n", "--shape-only") == EXIT_OK, template


def test_the_default_state_file_is_the_one_goal_state_writes(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    (tmp_path / "sub").mkdir()
    printed = subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / "goal-state.py"), "path"],
        cwd=tmp_path / "sub",
        capture_output=True,
        text=True,
        check=True,
    )
    assert VR.default_state_path(tmp_path / "sub") == Path(printed.stdout.strip())
