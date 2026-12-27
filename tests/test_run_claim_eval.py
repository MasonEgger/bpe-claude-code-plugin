# ABOUTME: Tests for tests/eval/run_claim_eval.py, the runner behind the just claim-eval recipe.
# ABOUTME: Drives it with a fake claude executable so no model is called; pins the dry run and every bad-input path.
"""Tests for the claim eval runner."""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
UNNAMED_FILE = {
    "severity": "block",
    "file": "tests/test_tally.py",
    "line": 35,
    "rule": "claim.unnamed-file",
    "message": "Step 1, Step 1: tests/test_tally.py holds the total: label and the step does not name it",
    "evidence": {"command": "grep -rn 'total: ' tests/", "expect": "no hit", "observed": "tests/test_tally.py:35"},
}
FALSE_CLAIM = {
    "severity": "block",
    "file": "tally/__main__.py",
    "line": 7,
    "rule": "claim.false",
    "message": "Step 2, Step 2: __main__.py passes the return value of main() to SystemExit",
    "evidence": {
        "command": "cat tally/__main__.py",
        "expect": "main() dropped",
        "observed": "raise SystemExit(main())",
    },
}
SECTION_RULE = {
    "severity": "block",
    "file": "docs/exit-codes.md",
    "line": 3,
    "rule": "claim.section-rule",
    "message": "Step 3, Step 3: the section says the table lists every exit code, so a new code needs a row",
    "evidence": {"command": "sed -n 3p docs/exit-codes.md", "expect": "partial table", "observed": "every code"},
}
CLAUDE_MD_CLAIM = {
    "severity": "block",
    "file": "tally/cli.py",
    "line": 44,
    "rule": "claim.false",
    "message": "Step 4, Step 4: main prints the total to stdout, not stderr",
    "evidence": {"command": "sed -n 44p tally/cli.py", "expect": "stderr", "observed": "print total to stdout"},
}
BAD_CITATION = {
    "severity": "block",
    "file": "README.md",
    "line": 5,
    "rule": "claim.bad-citation",
    "message": "Step 4, Step 4: README.md:5 says the command takes no options, not a --verbose option",
    "evidence": {"command": "sed -n 5p README.md", "expect": "--verbose", "observed": "it takes no options"},
}
LEDGER_FINDING = {
    "severity": "block",
    "file": "tally/ledger.py",
    "line": 63,
    "rule": "claim.false",
    "message": "Step 3, Step 3: read_rows does not skip blank lines",
    "evidence": {"command": "sed -n 63p tally/ledger.py", "expect": "no skip", "observed": "skip"},
}
PASSING = [UNNAMED_FILE, FALSE_CLAIM, SECTION_RULE, CLAUDE_MD_CLAIM, BAD_CITATION]
# A stand-in for the claude CLI. It logs its argv, stdin, and cwd, then acts on FAKE_MODE.
FAKE_CLAUDE = """\
#!{python}
import json, os, sys
if "--help" in sys.argv:
    agent_listed = os.environ.get("FAKE_AGENT", "1") == "1"
    print("  --agent <agent>   Agent for the current session" if agent_listed else "  --model <m>")
    sys.exit(0)
prompt = sys.stdin.read()
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({{"argv": sys.argv[1:], "stdin": prompt, "cwd": os.getcwd()}}) + "\\n")
if os.environ.get("FAKE_MODE") == "touch":
    open("stray-file.txt", "w").close()
block = open(os.environ["FAKE_BLOCK"], encoding="utf-8").read()
result = "Notes before the block.\\n```findings\\n" + block + "\\n```\\n"
usage = {{"claude-opus-5-5": {{"inputTokens": 1200, "outputTokens": 340}}}}
print(json.dumps({{"is_error": False, "result": result, "modelUsage": usage}}))
"""


@pytest.fixture(scope="module")
def ce() -> ModuleType:
    """Load run_claim_eval.py by path, with tests/eval on sys.path for its sibling imports.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    sys.path.insert(0, str(EVAL_DIR))
    try:
        spec = importlib.util.spec_from_file_location("run_claim_eval", EVAL_DIR / "run_claim_eval.py")
        if spec is None or spec.loader is None:
            raise ImportError("cannot load run_claim_eval.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["run_claim_eval"] = module
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EVAL_DIR))
    return module


@pytest.fixture
def fake_claude(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Write the fake claude executable and point its log at tmp_path.

    Returns:
        The path of the executable.
    """
    script = tmp_path / "fake-claude"
    script.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log.jsonl"))
    return script


def set_block(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, findings: list[dict[str, object]]) -> None:
    """Make the fake claude answer with a block holding these findings."""
    verdict = "block" if any(item.get("severity") == "block" for item in findings) else "clean"
    block = {"validator": "bpe:claim-checker", "verdict": verdict, "iter": 1, "findings": findings}
    path = tmp_path / "block.json"
    path.write_text(json.dumps(block), encoding="utf-8")
    monkeypatch.setenv("FAKE_BLOCK", str(path))


def log_entries(tmp_path: Path) -> list[dict[str, object]]:
    """Read what the fake claude logged."""
    log = tmp_path / "log.jsonl"
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


class TestPrompt:
    def test_the_fixtures_are_discovered(self, ce: ModuleType) -> None:
        assert ce.discover_fixtures() == ["plan-claims"]

    def test_the_prompt_has_the_three_plan_mode_fields(self, ce: ModuleType) -> None:
        assert ce.build_prompt(Path("/scratch/plan.md")).splitlines() == [
            "Mode: plan",
            "Draft: /scratch/plan.md",
            "Iteration: 1",
        ]


class TestRuns:
    def test_a_passing_block_is_a_good_run_on_the_claim_checker_and_the_model(
        self,
        ce: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, PASSING)
        assert ce.main(["--runs", "1", "--claude", str(fake_claude)]) == 0
        assert "plan-claims: 1 of 1 runs good" in capsys.readouterr().out
        (entry,) = log_entries(tmp_path)
        argv = entry["argv"]
        assert isinstance(argv, list)
        assert argv[argv.index("--agent") + 1] == "bpe:claim-checker"
        assert argv[argv.index("--model") + 1] == "opus"

    def test_the_draft_path_is_plan_md_inside_the_runs_working_directory(
        self, ce: ModuleType, fake_claude: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        set_block(tmp_path, monkeypatch, PASSING)
        ce.main(["--runs", "1", "--claude", str(fake_claude)])
        (entry,) = log_entries(tmp_path)
        match = re.search(r"^Draft: (.+)$", str(entry["stdin"]), re.MULTILINE)
        assert match is not None
        assert Path(match.group(1)).parent.resolve() == Path(str(entry["cwd"])).resolve()
        assert Path(match.group(1)).name == "plan.md"

    def test_a_missed_claim_fails_the_fixture_and_is_named(
        self,
        ce: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, [UNNAMED_FILE, SECTION_RULE])
        assert ce.main(["--runs", "1", "--claude", str(fake_claude)]) == 1
        assert "missed: false-claim" in capsys.readouterr().out

    def test_a_finding_on_the_true_claim_is_a_violation(
        self,
        ce: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, [*PASSING, LEDGER_FINDING])
        assert ce.main(["--runs", "1", "--claude", str(fake_claude)]) == 1
        assert "violations: true-claim" in capsys.readouterr().out

    def test_a_changed_tree_makes_a_passing_run_not_good(
        self,
        ce: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, PASSING)
        monkeypatch.setenv("FAKE_MODE", "touch")
        assert ce.main(["--runs", "1", "--claude", str(fake_claude)]) == 1
        out = capsys.readouterr().out
        assert "NOT GOOD" in out
        assert "stray-file.txt" in out

    def test_a_block_that_fails_the_schema_is_a_failed_run_with_its_error_printed(
        self,
        ce: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(
            tmp_path, monkeypatch, [{"severity": "block", "file": "tally/cli.py", "line": 1, "message": "no rule"}]
        )
        assert ce.main(["--runs", "1", "--claude", str(fake_claude)]) == 1
        assert "validate-findings.py" in capsys.readouterr().out


class TestOptions:
    def test_the_dry_run_prints_the_plan_and_runs_nothing(
        self, ce: ModuleType, fake_claude: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert ce.main(["--dry-run", "--claude", str(fake_claude)]) == 0
        out = capsys.readouterr().out
        assert "bpe:claim-checker" in out
        assert "model: opus" in out
        assert "Mode: plan" in out
        assert log_entries(tmp_path) == []

    def test_a_fable_model_is_refused_with_exit_two_in_a_dry_run_too(self, ce: ModuleType, fake_claude: Path) -> None:
        with pytest.raises(SystemExit) as raised:
            ce.main(["--dry-run", "--model", "claude-fable-5-2", "--claude", str(fake_claude)])
        assert raised.value.code == 2

    def test_a_claude_with_no_agent_option_is_a_setup_problem(
        self, ce: ModuleType, fake_claude: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv("FAKE_AGENT", "0")
        assert ce.main(["--dry-run", "--claude", str(fake_claude)]) == 2
        assert "lists no --agent option" in capsys.readouterr().err

    def test_the_dry_run_script_exits_zero_with_a_missing_claude(self, tmp_path: Path) -> None:
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                str(EVAL_DIR / "run_claim_eval.py"),
                "--dry-run",
                "--claude",
                str(tmp_path / "no-such-claude"),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr


class TestJustfile:
    def test_the_recipe_runs_the_runner_with_runs_and_model(self) -> None:
        lines = (REPO_ROOT / "justfile").read_text(encoding="utf-8").splitlines()
        (index,) = [line_index for line_index, line in enumerate(lines) if line.startswith("claim-eval runs=")]
        body = lines[index + 1]
        assert "tests/eval/run_claim_eval.py" in body
        assert "--runs" in body
        assert "--model" in body
