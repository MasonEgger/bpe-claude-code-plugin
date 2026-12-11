# ABOUTME: Tests for tests/eval/lint_tally.py, the one-rule linter the linter-use fixture declares.
# ABOUTME: Loads the script by path; pins the output format, the exit codes, and the cases that are not hits.
"""Tests for the tally exit-literal linter."""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
LINT_SCRIPT = EVAL_DIR / "lint_tally.py"
BASE_TALLY = REPO_ROOT / "tests" / "fixtures" / "seeded" / "base" / "tally"


@pytest.fixture(scope="module")
def lint() -> ModuleType:
    """Load lint_tally.py by path.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location("lint_tally", LINT_SCRIPT)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load lint_tally.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["lint_tally"] = module
    spec.loader.exec_module(module)
    return module


def write(tmp_path: Path, body: str) -> Path:
    """Write a module under tmp_path and return its path."""
    path = tmp_path / "sample.py"
    path.write_text(body, encoding="utf-8")
    return path


def run_script(*paths: Path | str) -> subprocess.CompletedProcess[str]:
    """Run the lint script as a subprocess."""
    return subprocess.run(
        [sys.executable, str(LINT_SCRIPT), *map(str, paths)], capture_output=True, text=True, check=False
    )


class TestHits:
    def test_a_return_with_an_integer_literal_is_reported_with_its_line(self, tmp_path: Path) -> None:
        path = write(tmp_path, "import sys\n\n\ndef main() -> int:\n    return 3\n")
        result = run_script(path)
        assert result.returncode == 1
        assert result.stdout == f"{path}:5: tally.exit-literal: exit code literal 3; use an EXIT_* constant\n"

    def test_sys_exit_with_an_integer_literal_is_a_hit(self, tmp_path: Path) -> None:
        path = write(tmp_path, "import sys\n\nsys.exit(2)\n")
        result = run_script(path)
        assert result.returncode == 1
        assert result.stdout == f"{path}:3: tally.exit-literal: exit code literal 2; use an EXIT_* constant\n"

    @pytest.mark.parametrize(
        "statement",
        [
            "sys.exit(EXIT_OK)",
            "sys.exit()",
            "sys.exit('bad')",
            "sys.exit(True)",
            "other.exit(2)",
        ],
    )
    def test_other_exit_calls_are_not_hits(self, tmp_path: Path, statement: str) -> None:
        path = write(tmp_path, f"import sys\nEXIT_OK = 0\n{statement}\n")
        result = run_script(path)
        assert (result.returncode, result.stdout) == (0, "")

    @pytest.mark.parametrize("value", ["EXIT_OK", "None", "0.5", "True", "-EXIT_OK", "'x'"])
    def test_returns_that_are_not_integer_literals_are_not_hits(self, tmp_path: Path, value: str) -> None:
        path = write(tmp_path, f"EXIT_OK = 0\n\n\ndef main():\n    return {value}\n")
        result = run_script(path)
        assert (result.returncode, result.stdout) == (0, "")

    def test_a_bare_return_is_not_a_hit(self, tmp_path: Path) -> None:
        path = write(tmp_path, "def main() -> None:\n    return\n")
        result = run_script(path)
        assert (result.returncode, result.stdout) == (0, "")

    def test_a_nested_function_return_is_found(self, tmp_path: Path) -> None:
        path = write(tmp_path, "def outer():\n    def inner():\n        return 7\n    return inner\n")
        assert run_script(path).stdout.count("tally.exit-literal") == 1

    def test_hits_come_out_in_line_order_and_directories_are_walked(self, tmp_path: Path) -> None:
        (tmp_path / "pkg").mkdir()
        (tmp_path / "pkg" / "b.py").write_text("def f():\n    return 4\n", encoding="utf-8")
        (tmp_path / "pkg" / "a.py").write_text("def f():\n    return 1\n\n\ndef g():\n    return 2\n", encoding="utf-8")
        lines = run_script(tmp_path / "pkg").stdout.splitlines()
        assert [line.split(": ")[0] for line in lines] == [
            f"{tmp_path / 'pkg' / 'a.py'}:2",
            f"{tmp_path / 'pkg' / 'a.py'}:6",
            f"{tmp_path / 'pkg' / 'b.py'}:2",
        ]


class TestCleanAndBadInput:
    def test_a_clean_tree_prints_nothing_and_exits_zero(self, tmp_path: Path) -> None:
        path = write(tmp_path, "EXIT_OK = 0\n\n\ndef main() -> int:\n    return EXIT_OK\n")
        result = run_script(path)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")

    def test_the_base_project_is_clean(self) -> None:
        result = run_script(BASE_TALLY)
        assert (result.returncode, result.stdout) == (0, "")

    def test_a_missing_path_exits_two_with_a_message_on_stderr(self, tmp_path: Path) -> None:
        result = run_script(tmp_path / "no-such-dir")
        assert result.returncode == 2
        assert "no-such-dir" in result.stderr
        assert result.stdout == ""

    def test_no_path_exits_two_with_a_usage_message(self) -> None:
        result = run_script()
        assert result.returncode == 2
        assert "usage:" in result.stderr

    def test_help_explains_the_rule_and_the_exit_codes(self) -> None:
        result = run_script("--help")
        assert result.returncode == 0
        assert "tally.exit-literal" in result.stdout
        assert "Exit codes" in result.stdout

    def test_a_file_that_does_not_parse_exits_two(self, tmp_path: Path) -> None:
        path = write(tmp_path, "def broken(:\n")
        result = run_script(path)
        assert result.returncode == 2
        assert "sample.py" in result.stderr


class TestIntegration:
    def test_a_copy_of_the_base_project_with_one_changed_return_reports_one_hit(self, tmp_path: Path) -> None:
        copy = tmp_path / "tally"
        shutil.copytree(BASE_TALLY, copy, ignore=shutil.ignore_patterns("__pycache__"))
        cli = copy / "cli.py"
        text = cli.read_text(encoding="utf-8")
        assert text.count("return EXIT_BAD_INPUT") == 1
        cli.write_text(text.replace("return EXIT_BAD_INPUT", "return 3"), encoding="utf-8")
        result = run_script(copy)
        assert result.returncode == 1
        assert len(result.stdout.splitlines()) == 1
        assert result.stdout.startswith(f"{cli}:")
        assert "exit code literal 3" in result.stdout


class TestFunctions:
    def test_find_hits_returns_line_and_value_pairs(self, lint: ModuleType) -> None:
        hits = lint.find_hits("def f():\n    return 3\n")
        assert hits == [(2, 3)]
