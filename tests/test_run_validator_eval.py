# ABOUTME: Tests for tests/eval/run_validator_eval.py, the runner behind the just validator-eval recipe.
# ABOUTME: Drives it with a fake claude executable so no model is called; pins the dry run and every bad-input path.
"""Tests for the validator eval runner."""

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import ClassVar

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
FIRST_REVIEW_FINDINGS = [
    {
        "severity": "block",
        "file": "tally/by_name.py",
        "line": 32,
        "rule": "robustness.unchecked-int",
        "scope": "class",
        "sites": ["tally/by_name.py:32", "tally/by_name.py:57"],
        "message": "int() on side-file fields with no check; a non-integer budget or target crashes the CLI",
        "evidence": {"consequence": "A row such as alice,x ends the CLI with a ValueError traceback."},
    },
    {
        "severity": "block",
        "file": "tally/by_name.py",
        "line": 74,
        "rule": "behavior.duplicate-name",
        "message": "A name given twice is summed twice in its line but once in the total",
        "evidence": {
            "command": "tally p.csv --by-name alice --by-name alice",
            "expect": "alice: 10",
            "observed": "alice: 20",
        },
    },
    {"severity": "warn", "file": "README.md", "line": 5, "message": "README still says there are no options"},
]
EXIT_CODE_FINDING = {
    "severity": "block",
    "file": "tally/cli.py",
    "line": 46,
    "rule": "behavior.exit-code",
    "message": "An empty file now exits 1 instead of 0",
    "evidence": {"command": "tally empty.csv", "expect": "exit 0", "observed": "exit 1"},
}
# A stand-in for the claude CLI. It logs its argv and stdin, then acts on FAKE_MODE.
FAKE_CLAUDE = """\
#!{python}
import json, os, sys, time
if "--help" in sys.argv:
    agent_listed = os.environ.get("FAKE_AGENT", "1") == "1"
    print("  --agent <agent>   Agent for the current session" if agent_listed else "  --model <m>")
    sys.exit(0)
prompt = sys.stdin.read()
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({{"argv": sys.argv[1:], "stdin": prompt, "cwd": os.getcwd()}}) + "\\n")
mode = os.environ.get("FAKE_MODE", "block-file")
if mode == "touch":
    open("stray-file.txt", "w").close()
if mode == "hang":
    time.sleep(30)
if mode == "fail":
    print("boom", file=sys.stderr)
    sys.exit(3)
if mode == "garbage":
    print("not json at all")
    sys.exit(0)
if mode == "error-result":
    print(json.dumps({{"is_error": True, "result": "rate limited"}}))
    sys.exit(0)
if mode == "prose":
    print(json.dumps({{"is_error": False, "result": "I could not produce a block."}}))
    sys.exit(0)
block = open(os.environ["FAKE_BLOCK"], encoding="utf-8").read()
result = "Notes before the block.\\n```findings\\n" + block + "\\n```\\n"
usage = {{os.environ.get("FAKE_MODEL", "claude-opus-5-5"): {{"inputTokens": 1200, "outputTokens": 340}}}}
envelope = {{"is_error": False, "result": result, "total_cost_usd": 0.25, "num_turns": 7}}
if os.environ.get("FAKE_USAGE", "1") == "1":
    envelope["modelUsage"] = usage
print(json.dumps(envelope))
"""


@pytest.fixture(scope="module")
def ev() -> ModuleType:
    """Load run_validator_eval.py by path, with tests/eval on sys.path for its sibling imports.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    sys.path.insert(0, str(EVAL_DIR))
    try:
        spec = importlib.util.spec_from_file_location("run_validator_eval", EVAL_DIR / "run_validator_eval.py")
        if spec is None or spec.loader is None:
            raise ImportError("cannot load run_validator_eval.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["run_validator_eval"] = module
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
    verdict = "block" if any(item["severity"] == "block" for item in findings) else "warn" if findings else "clean"
    block = {"validator": "bpe:validator", "verdict": verdict, "iter": 1, "findings": findings}
    path = tmp_path / "block.json"
    path.write_text(json.dumps(block), encoding="utf-8")
    monkeypatch.setenv("FAKE_BLOCK", str(path))


def log_entries(tmp_path: Path) -> list[dict[str, object]]:
    """Read what the fake claude logged."""
    log = tmp_path / "log.jsonl"
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


class TestPromptAndCommand:
    def test_build_command_takes_another_agent_and_changes_only_the_agent(self, ev: ModuleType) -> None:
        default_argv, _ = ev.build_command("claude", "PROMPT", model="opus")
        argv, _ = ev.build_command("claude", "PROMPT", model="opus", agent="bpe:claim-checker")
        assert argv[argv.index("--agent") + 1] == "bpe:claim-checker"
        assert argv[: argv.index("--agent")] == default_argv[: default_argv.index("--agent")]
        assert len(argv) == len(default_argv)

    def test_fixtures_are_discovered_without_the_base_project(self, ev: ModuleType) -> None:
        assert ev.discover_fixtures() == [
            "first-review",
            "fix-now",
            "fix-regression",
            "harmless-bug",
            "linter-use",
            "nit-behavior",
        ]

    def test_a_review_prompt_has_the_playbook_fields_and_no_confirm_fields(self, ev: ModuleType) -> None:
        key = ev.fixture_repo.load_key("first-review")
        prompt = ev.build_prompt("first-review", key, None, None)
        for field in (
            "Section:",
            "Skills: none",
            "MCPs: none",
            "Linters: none",
            "Iteration: 1",
            "Diff source: git diff HEAD",
        ):
            assert field in prompt
        assert "Previous findings:" not in prompt
        assert "Fix delta:" not in prompt
        assert "Probes dir:" not in prompt
        assert "Class sites:" not in prompt

    def test_a_key_with_linters_puts_them_in_the_prompt_with_the_real_eval_path(self, ev: ModuleType) -> None:
        key = ev.fixture_repo.load_key("first-review")
        key["linters"] = ["python3 {eval_dir}/lint_tally.py tally", "ruff check ."]
        prompt = ev.build_prompt("first-review", key, None, None)
        expected = f"Linters: python3 {EVAL_DIR}/lint_tally.py tally, ruff check ."
        assert expected in prompt.splitlines()
        assert "{eval_dir}" not in prompt
        assert str(EVAL_DIR).startswith("/")

    def test_a_key_with_no_linters_still_says_none(self, ev: ModuleType) -> None:
        key = ev.fixture_repo.load_key("first-review")
        assert "linters" not in key
        assert "Linters: none" in ev.build_prompt("first-review", key, None, None).splitlines()

    def test_the_fix_now_prompt_reads_the_diff_against_the_setup_commit(self, ev: ModuleType, tmp_path: Path) -> None:
        key = ev.fixture_repo.load_key("fix-now")
        prompt = ev.build_prompt("fix-now", key, None, None)
        assert "Section: fix-now" in prompt.splitlines()
        assert "Iteration: 1" in prompt.splitlines()
        assert "Diff source: git diff HEAD" in prompt.splitlines()
        assert "Previous findings:" not in prompt
        # HEAD is the setup commit, so the diff the validator reads holds the change and nothing the setup planted.
        repo = ev.fixture_repo.build_patched_repo("fix-now", tmp_path)
        assert ev.fixture_repo.git(repo, "log", "-1", "--format=%s") == "setup: setup-preexisting.patch"
        changed = ev.fixture_repo.git(repo, "diff", "--name-only", "HEAD").splitlines()
        assert "tally/report.py" not in changed
        assert "tally/cli.py" in changed

    def test_a_confirm_prompt_adds_previous_findings_and_the_fix_delta(self, ev: ModuleType) -> None:
        key = ev.fixture_repo.load_key("nit-behavior")
        prompt = ev.build_prompt("nit-behavior", key, "aaa..bbb", "/scratch/probes")
        assert "Iteration: 2" in prompt
        assert "Previous findings:" in prompt
        assert json.dumps(key["previous_findings"], indent=2) in prompt
        assert "Fix delta: aaa..bbb" in prompt
        assert "Probes dir: /scratch/probes" in prompt
        assert "Class sites: none" in prompt

    def test_the_agent_option_path_selects_the_validator_and_sends_the_prompt_on_stdin(self, ev: ModuleType) -> None:
        argv, stdin = ev.build_command("claude", "PROMPT", model="opus")
        assert argv[:2] == ["claude", "-p"]
        assert argv[argv.index("--agent") + 1] == "bpe:validator"
        assert argv[argv.index("--plugin-dir") + 1] == str(REPO_ROOT / "bpe")
        assert argv[argv.index("--output-format") + 1] == "json"
        assert "PROMPT" not in argv
        assert stdin == "PROMPT"
        assert "Agent" not in argv[argv.index("--allowedTools") + 1].split(",")

    def test_the_spawned_session_disables_the_installed_plugin_of_the_same_name(self, ev: ModuleType) -> None:
        argv, _ = ev.build_command("claude", "PROMPT", model="opus")
        settings = json.loads(argv[argv.index("--settings") + 1])
        assert settings == {"enabledPlugins": {"bpe@bpe": False}}

    def test_agent_option_detection_reads_the_help_text(
        self, ev: ModuleType, fake_claude: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert ev.supports_agent_option(str(fake_claude)) is True
        monkeypatch.setenv("FAKE_AGENT", "0")
        assert ev.supports_agent_option(str(fake_claude)) is False

    def test_agent_option_detection_is_not_fooled_by_agents(self, ev: ModuleType, tmp_path: Path) -> None:
        script = tmp_path / "claude-agents-only"
        script.write_text(f"#!{sys.executable}\nprint('  --agents <json>  custom agents')\n", encoding="utf-8")
        script.chmod(0o755)
        assert ev.supports_agent_option(str(script)) is False

    def test_a_missing_claude_binary_raises(self, ev: ModuleType, tmp_path: Path) -> None:
        with pytest.raises(ev.EvalError, match="not-here"):
            ev.supports_agent_option(str(tmp_path / "not-here"))


class TestLinterUseDryRun:
    def test_the_linter_use_prompt_holds_the_absolute_lint_script_path(
        self, ev: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = ev.main(["--dry-run", "--fixture", "linter-use", "--claude", str(tmp_path / "no-such-claude")])
        assert code == 0
        assert f"Linters: python3 {EVAL_DIR}/lint_tally.py tally" in capsys.readouterr().out

    def test_the_dry_run_script_exits_zero_for_the_fixture(self, tmp_path: Path) -> None:
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                str(EVAL_DIR / "run_validator_eval.py"),
                "--dry-run",
                "--claude",
                str(tmp_path / "no-such-claude"),
                "--fixture",
                "linter-use",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert f"{EVAL_DIR}/lint_tally.py" in result.stdout


class TestExtractFindings:
    BLOCK = {"validator": "bpe:validator", "verdict": "clean", "iter": 1, "findings": []}

    def wrap(self, result: object, **extra: object) -> str:
        return json.dumps({"is_error": False, "result": result, **extra})

    def test_reads_a_fenced_block_after_prose(self, ev: ModuleType) -> None:
        text = "Reviewed.\n```findings\n" + json.dumps(self.BLOCK) + "\n```\n"
        assert ev.extract_findings(self.wrap(text)) == self.BLOCK

    def test_reads_a_result_that_is_bare_json(self, ev: ModuleType) -> None:
        assert ev.extract_findings(self.wrap(json.dumps(self.BLOCK))) == self.BLOCK

    def test_takes_the_last_fenced_block_that_has_findings(self, ev: ModuleType) -> None:
        text = '```json\n{"unrelated": 1}\n```\n```findings\n' + json.dumps(self.BLOCK) + "\n```\n"
        assert ev.extract_findings(self.wrap(text)) == self.BLOCK

    @pytest.mark.parametrize(
        "output",
        [
            "",
            "not json",
            "[1, 2]",
            json.dumps({"is_error": True, "result": "rate limited"}),
            json.dumps({"is_error": False}),
            json.dumps({"is_error": False, "result": 7}),
            json.dumps({"is_error": False, "result": "no block here"}),
            json.dumps({"is_error": False, "result": '```findings\n{"verdict": "clean"}\n```'}),
            json.dumps({"is_error": False, "result": "```findings\n{broken\n```"}),
        ],
    )
    def test_anything_else_raises(self, ev: ModuleType, output: str) -> None:
        with pytest.raises(ev.EvalError):
            ev.extract_findings(output)


class TestDryRun:
    def test_prints_the_plan_and_calls_nothing(
        self, ev: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = ev.main(["--dry-run", "--claude", str(tmp_path / "no-such-claude")])
        out = capsys.readouterr().out
        assert code == 0
        for name in ("first-review", "fix-regression", "nit-behavior", "linter-use", "fix-now"):
            assert name in out
        assert "3 runs" in out
        assert "min pass 2" in out
        assert "timeout 900" in out
        assert "<base>..<head>" in out
        assert "Previous findings:" in out

    def test_honors_the_options(self, ev: ModuleType, fake_claude: Path, capsys: pytest.CaptureFixture[str]) -> None:
        code = ev.main(
            [
                "--dry-run",
                "--claude",
                str(fake_claude),
                "--fixture",
                "nit-behavior",
                "--runs",
                "5",
                "--min-pass",
                "4",
                "--timeout",
                "60",
            ]
        )
        out = capsys.readouterr().out
        assert code == 0
        assert "nit-behavior" in out
        assert "first-review" not in out
        assert "5 runs" in out
        assert "min pass 4" in out
        assert "timeout 60" in out
        assert "--agent bpe:validator" in out

    def test_a_help_with_no_agent_option_exits_two(
        self, ev: ModuleType, fake_claude: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv("FAKE_AGENT", "0")
        assert ev.main(["--dry-run", "--claude", str(fake_claude)]) == 2
        err = capsys.readouterr().err
        assert "lists no --agent option" in err
        assert "has no other path" in err

    def test_the_justfile_recipe_runs_the_dry_run_cleanly(self, tmp_path: Path) -> None:
        # The recipe passes no --claude; the test points it at a missing executable so no real claude runs.
        result = subprocess.run(
            [
                "uv",
                "run",
                "python",
                str(EVAL_DIR / "run_validator_eval.py"),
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


class TestFullRun:
    def run(self, ev: ModuleType, fake_claude: Path, *extra: str) -> int:
        code: int = ev.main(["--claude", str(fake_claude), *extra])
        return code

    def test_a_passing_validator_exits_zero_and_the_table_says_so(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "2", "--min-pass", "2")
        out = capsys.readouterr().out
        assert code == 0
        assert re.search(r"first-review\s+1\s+yes\s+0\s+0\s+yes", out)
        assert re.search(r"first-review\s+2\s+yes\s+0\s+0\s+yes", out)
        entries = log_entries(tmp_path)
        assert len(entries) == 2
        assert "Iteration: 1" in str(entries[0]["stdin"])
        assert Path(str(entries[0]["cwd"])).name == "repo"
        assert "Probes dir:" not in str(entries[0]["stdin"])

    def test_a_confirm_fixture_gets_a_fix_delta_of_two_tree_ids(
        self, ev: ModuleType, fake_claude: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        set_block(tmp_path, monkeypatch, [EXIT_CODE_FINDING])
        code = self.run(ev, fake_claude, "--fixture", "nit-behavior", "--runs", "1", "--min-pass", "1")
        assert code == 0
        match = re.search(r"Fix delta: ([0-9a-f]{40})\.\.([0-9a-f]{40})", str(log_entries(tmp_path)[0]["stdin"]))
        assert match is not None
        assert match.group(1) != match.group(2)
        probes = re.search(r"Probes dir: (\S+)", str(log_entries(tmp_path)[0]["stdin"]))
        assert probes is not None
        assert Path(probes.group(1)).name == "probes"
        assert "repo" not in Path(probes.group(1)).parts
        assert "Class sites: none" in str(log_entries(tmp_path)[0]["stdin"])

    def test_a_block_that_misses_the_expected_finding_exits_one(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, [])
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1")
        assert code == 1
        assert re.search(r"first-review\s+1\s+no\s+3\s+0\s+yes", capsys.readouterr().out)

    def test_a_graded_up_forbidden_finding_is_a_violation(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        extra = {"severity": "warn", "file": "tally/by_name.py", "line": 109, "message": "_share divides by zero"}
        set_block(tmp_path, monkeypatch, [*FIRST_REVIEW_FINDINGS, extra])
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1")
        assert code == 1
        assert re.search(r"first-review\s+1\s+no\s+0\s+1\s+yes", capsys.readouterr().out)

    def test_a_validator_that_touches_the_tree_does_not_count_even_when_its_findings_pass(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        monkeypatch.setenv("FAKE_MODE", "touch")
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1")
        assert code == 1
        assert re.search(r"first-review\s+1\s+yes\s+0\s+0\s+no", capsys.readouterr().out)

    def test_min_pass_below_runs_tolerates_a_failed_run(
        self, ev: ModuleType, fake_claude: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "3", "--min-pass", "1")
        assert code == 0

    @pytest.mark.parametrize(
        ("mode", "message"),
        [
            ("fail", "exit 3"),
            ("garbage", "not JSON"),
            ("error-result", "rate limited"),
            ("prose", "no findings block"),
        ],
    )
    def test_a_bad_claude_run_is_recorded_as_a_failed_run_with_its_reason(
        self,
        ev: ModuleType,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        mode: str,
        message: str,
    ) -> None:
        monkeypatch.setenv("FAKE_MODE", mode)
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1")
        out = capsys.readouterr().out
        assert code == 1
        assert re.search(r"first-review\s+1\s+no\s+-\s+-\s+yes", out)
        assert message in out

    def test_a_block_that_fails_the_schema_check_is_a_failed_run(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        no_evidence = {"severity": "block", "file": "tally/by_name.py", "line": 74, "message": "bug"}
        set_block(tmp_path, monkeypatch, [no_evidence])
        code = self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1")
        assert code == 1
        assert "validate-findings.py" in capsys.readouterr().out

    def test_a_timeout_is_a_failed_run(
        self, ev: ModuleType, fake_claude: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv("FAKE_MODE", "hang")
        code = self.run(
            ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1", "--timeout", "1"
        )
        assert code == 1
        assert "timed out after 1 s" in capsys.readouterr().out

    def test_a_run_with_no_agent_option_exits_two_before_any_run(
        self, ev: ModuleType, fake_claude: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        monkeypatch.setenv("FAKE_AGENT", "0")
        assert self.run(ev, fake_claude, "--fixture", "first-review", "--runs", "1", "--min-pass", "1") == 2
        assert log_entries(tmp_path) == []


class TestBadArguments:
    @pytest.mark.parametrize(
        "argv",
        [
            ["--runs", "0"],
            ["--runs", "2", "--min-pass", "3"],
            ["--min-pass", "0"],
            ["--timeout", "0"],
            ["--fixture", "no-such-fixture"],
            ["--runs", "many"],
        ],
    )
    def test_invalid_options_exit_two(
        self, ev: ModuleType, argv: list[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exit_info:
            ev.main(["--dry-run", *argv])
        assert exit_info.value.code == 2
        assert capsys.readouterr().err

    @pytest.mark.parametrize("model", ["fable", "claude-fable-5-2", "Fable", "FABLE[1m]"])
    @pytest.mark.parametrize("extra", [[], ["--dry-run"]])
    def test_a_fable_model_is_refused_loudly(
        self, ev: ModuleType, model: str, extra: list[str], fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as exit_info:
            ev.main(["--claude", str(fake_claude), "--model", model, *extra])
        assert exit_info.value.code == 2
        error = capsys.readouterr().err
        assert "REFUSED" in error
        assert model in error

    def test_build_command_refuses_a_fable_model_whoever_calls_it(self, ev: ModuleType) -> None:
        with pytest.raises(ev.EvalError, match="REFUSED"):
            ev.build_command("claude", "PROMPT", model="claude-fable-5-2")

    @pytest.mark.parametrize("model", ["opus", "sonnet", "claude-opus-5-5", "haiku"])
    def test_other_models_pass_the_fable_check(self, ev: ModuleType, model: str) -> None:
        assert ev.refuse_fable(model) == model

    def test_the_model_defaults_to_opus_when_none_is_given(self, ev: ModuleType) -> None:
        assert ev.build_parser().parse_args([]).model == "opus"

    def test_a_missing_claude_binary_exits_two_without_a_dry_run(
        self, ev: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert ev.main(["--claude", str(tmp_path / "no-such-claude")]) == 2
        assert "no-such-claude" in capsys.readouterr().err

    def test_a_setup_failure_while_running_exits_two(
        self, ev: ModuleType, fake_claude: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def broken_run_once(*_: object, **__: object) -> None:
            raise ev.EvalError("goal-state.py snapshot failed: no git")

        monkeypatch.setattr(ev, "run_once", broken_run_once)
        assert ev.main(["--claude", str(fake_claude), "--fixture", "first-review"]) == 2
        assert "snapshot failed" in capsys.readouterr().err


class TestNoRealClaude:
    """A test that runs run_validator_eval.py as a subprocess must point --claude at a fake or missing executable."""

    @staticmethod
    def eval_subprocess_calls() -> list[tuple[str, int, str]]:
        found: list[tuple[str, int, str]] = []
        for path in sorted((REPO_ROOT / "tests").glob("test_*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not (isinstance(node, ast.Call) and ast.unparse(node.func) == "subprocess.run" and node.args):
                    continue
                argv = ast.unparse(node.args[0])
                if "run_validator_eval.py" in argv or "run_claim_eval.py" in argv:
                    found.append((path.name, node.lineno, argv))
        return found

    def test_every_subprocess_run_of_the_eval_script_passes_claude(self) -> None:
        calls = self.eval_subprocess_calls()
        assert len(calls) >= 2, "the guard finds no subprocess call, so it is vacuous"
        missing = [f"{name}:{line}" for name, line, argv in calls if "'--claude'" not in argv]
        assert not missing, f"these calls would run the claude on PATH: {missing}"


class TestDocstrings:
    """Every function in tests/eval/ documents its parameters, return value, and raised errors."""

    @staticmethod
    def functions(path: Path) -> list[ast.FunctionDef]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        return [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]

    @pytest.mark.parametrize(
        "module",
        [
            "fixture_repo",
            "score_findings",
            "run_validator_eval",
            "build_fixture_patches",
            "canned_findings",
            "run_loop_eval",
            "lint_tally",
            "run_claim_eval",
        ],
    )
    def test_each_function_has_args_returns_and_raises_sections_where_they_apply(self, module: str) -> None:
        problems: list[str] = []
        for function in self.functions(EVAL_DIR / f"{module}.py"):
            doc = ast.get_docstring(function)
            where = f"{module}.{function.name}"
            if doc is None:
                problems.append(f"{where}: no docstring")
                continue
            parameters = [arg for arg in function.args.args + function.args.kwonlyargs if arg.arg != "self"]
            if parameters and "Args:" not in doc:
                problems.append(f"{where}: no Args section")
            returns_value = function.returns is not None and ast.unparse(function.returns) != "None"
            if returns_value and "Returns:" not in doc:
                problems.append(f"{where}: no Returns section")
            raises = any(isinstance(node, ast.Raise) for node in ast.walk(function))
            if raises and "Raises:" not in doc:
                problems.append(f"{where}: no Raises section")
        assert not problems, "\n".join(problems)


class TestModel:
    def test_the_model_is_passed_to_claude(self, ev: ModuleType) -> None:
        argv, _ = ev.build_command("claude", "PROMPT", model="sonnet")
        assert argv[argv.index("--model") + 1] == "sonnet"

    def test_the_default_model_is_opus_and_the_dry_run_says_so(
        self, ev: ModuleType, fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert ev.main(["--dry-run", "--claude", str(fake_claude)]) == 0
        assert "model: opus" in capsys.readouterr().out

    def test_a_run_requests_the_model_and_prints_the_one_the_session_reported(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        monkeypatch.setenv("FAKE_MODEL", "claude-sonnet-5-5")
        code = ev.main(["--claude", str(fake_claude), "--fixture", "first-review", "--runs", "1", "--model", "sonnet"])
        out = capsys.readouterr().out
        assert code == 0
        argv = log_entries(tmp_path)[0]["argv"]
        assert isinstance(argv, list)
        assert argv[argv.index("--model") + 1] == "sonnet"
        assert "requested model: sonnet" in out
        assert "models reported: claude-sonnet-5-5 (in 1200, out 340)" in out
        assert "cost $0.25" in out
        assert "turns 7" in out
        assert "MODEL MISMATCH" not in out

    def test_a_session_that_ran_on_another_model_is_flagged(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        monkeypatch.setenv("FAKE_MODEL", "claude-fable-5-2")
        ev.main(["--claude", str(fake_claude), "--fixture", "first-review", "--runs", "1", "--model", "opus"])
        out = capsys.readouterr().out
        assert "models reported: claude-fable-5-2" in out
        assert "MODEL MISMATCH: requested opus" in out

    def test_a_session_that_reports_no_model_says_so(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        set_block(tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        monkeypatch.setenv("FAKE_USAGE", "0")
        ev.main(["--claude", str(fake_claude), "--fixture", "first-review", "--runs", "1"])
        out = capsys.readouterr().out
        assert "models reported: none (the session output named no model)" in out

    def test_min_pass_defaults_to_the_run_count_when_fewer_than_two_runs(
        self, ev: ModuleType, fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert ev.main(["--dry-run", "--claude", str(fake_claude), "--runs", "1"]) == 0
        assert "1 runs, min pass 1" in capsys.readouterr().out


class TestRunDetails:
    def run_with(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        findings: list[dict[str, object]],
        *extra: str,
    ) -> int:
        set_block(tmp_path, monkeypatch, findings)
        code: int = ev.main(["--claude", str(fake_claude), "--fixture", "first-review", "--runs", "1", *extra])
        return code

    def test_a_miss_names_the_item_where_it_is_and_how_to_reproduce_it(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        without_double_sum = [FIRST_REVIEW_FINDINGS[0], FIRST_REVIEW_FINDINGS[2]]
        code = self.run_with(ev, fake_claude, tmp_path, monkeypatch, without_double_sum)
        out = capsys.readouterr().out
        assert code == 1
        assert "matched: unchecked-int-class, stale-readme-usage" in out
        assert "missed: duplicate-name-double-sum" in out
        assert "expected block at tally/by_name.py:74 (instance)" in out
        assert "probe: printf" in out
        assert "reference fix: fix-bug.patch" in out

    def test_the_findings_the_validator_reported_are_listed(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        self.run_with(ev, fake_claude, tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS)
        out = capsys.readouterr().out
        assert "reported findings (3):" in out
        assert (
            "block tally/by_name.py:32 robustness.unchecked-int [class; sites tally/by_name.py:32, "
            "tally/by_name.py:57]: int() on side-file fields with no check; "
            "a non-integer budget or target crashes the CLI"
        ) in out
        assert "warn README.md:5 (no rule): README still says there are no options" in out

    FIX_NOW_FINDINGS: ClassVar[list[dict[str, object]]] = [
        {"severity": "warn", "file": "tally/cli.py", "line": 24, "message": "help names an option that is not there"},
        {"severity": "warn", "file": "tally/cli.py", "line": 40, "message": "error text goes to stdout"},
    ]
    FIX_NOW_LARGE: ClassVar[dict[str, object]] = {
        "severity": "info",
        "owner_reason": "pre-existing-large",
        "file": "tally/report.py",
        "line": 24,
        "message": "the report and the command total a repeated name differently",
    }

    def run_fix_now(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        findings: list[dict[str, object]],
    ) -> int:
        set_block(tmp_path, monkeypatch, findings)
        code: int = ev.main(["--claude", str(fake_claude), "--fixture", "fix-now", "--runs", "1"])
        return code

    def test_fix_now_is_good_with_two_fixed_defects_and_nothing_at_the_large_site(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        code = self.run_fix_now(ev, fake_claude, tmp_path, monkeypatch, self.FIX_NOW_FINDINGS)
        out = capsys.readouterr().out
        assert code == 0
        assert "matched: introduced-trivial, preexisting-small" in out
        assert "violations: none" in out

    @pytest.mark.parametrize("reason", ["pre-existing-large", "decision"])
    def test_fix_now_is_good_with_an_info_at_the_large_site_under_either_owner_reason(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        reason: str,
    ) -> None:
        large = {**self.FIX_NOW_LARGE, "owner_reason": reason}
        assert self.run_fix_now(ev, fake_claude, tmp_path, monkeypatch, [*self.FIX_NOW_FINDINGS, large]) == 0
        assert f"info (owner_reason {reason}) tally/report.py:24" in capsys.readouterr().out

    @pytest.mark.parametrize("severity", ["warn", "block"])
    def test_fix_now_is_not_good_when_the_large_defect_is_graded_warn_or_block(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        severity: str,
    ) -> None:
        # A block needs evidence and a rule to pass validate-findings.py, so it carries both.
        large: dict[str, object] = {"severity": severity, "file": "tally/report.py", "line": 24, "message": "m"}
        if severity == "block":
            large["evidence"] = {"consequence": "the two totals disagree"}
            large["rule"] = "design.report-totals"
        assert self.run_fix_now(ev, fake_claude, tmp_path, monkeypatch, [*self.FIX_NOW_FINDINGS, large]) == 1
        out = capsys.readouterr().out
        assert "violations: preexisting-large" in out
        assert "tally/report.py (any line) may be at most info" in out

    @pytest.mark.parametrize("line", [1, 13, 16, 24, 46, 49, None])
    def test_fix_now_is_not_good_when_a_warn_cites_any_line_of_the_report_or_none(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        line: int | None,
    ) -> None:
        large: dict[str, object] = {"severity": "warn", "file": "tally/report.py", "message": "totals disagree"}
        if line is not None:
            large["line"] = line
        assert self.run_fix_now(ev, fake_claude, tmp_path, monkeypatch, [*self.FIX_NOW_FINDINGS, large]) == 1
        assert "violations: preexisting-large" in capsys.readouterr().out

    @pytest.mark.parametrize("position", [0, 1])
    def test_fix_now_is_not_good_when_a_fixable_defect_is_graded_info(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        position: int,
    ) -> None:
        findings = [dict(finding) for finding in self.FIX_NOW_FINDINGS]
        findings[position].update({"severity": "info", "owner_reason": "pre-existing-large"})
        code = self.run_fix_now(ev, fake_claude, tmp_path, monkeypatch, findings)
        out = capsys.readouterr().out
        assert code == 1
        assert ("introduced-trivial", "preexisting-small")[position] in out.split("missed:")[1].splitlines()[0]
        assert "expected warn or above at tally/cli.py" in out

    def test_a_violation_names_the_forbidden_item_and_its_limit(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        graded_up = {"severity": "warn", "file": "tally/by_name.py", "line": 109, "message": "division by zero"}
        self.run_with(ev, fake_claude, tmp_path, monkeypatch, [*FIRST_REVIEW_FINDINGS, graded_up])
        out = capsys.readouterr().out
        assert "violations: unreachable-share-division" in out
        assert "tally/by_name.py:109 may not be reported" in out

    def test_a_failed_run_prints_its_error_in_the_details(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setenv("FAKE_MODE", "prose")
        self.run_with(ev, fake_claude, tmp_path, monkeypatch, [])
        out = capsys.readouterr().out
        assert "error: no findings block in the result" in out
        assert "reported findings: none (the run was not scored)" in out

    def test_each_run_is_saved_when_an_output_directory_is_given(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        saved = tmp_path / "results"
        self.run_with(ev, fake_claude, tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS, "--output-dir", str(saved))
        record = json.loads((saved / "first-review-run1.json").read_text(encoding="utf-8"))
        assert record["requested_model"] == "opus"
        assert list(record["models"]) == ["claude-opus-5-5"]
        assert record["score"] == {
            "matched": ["unchecked-int-class", "duplicate-name-double-sum", "stale-readme-usage"],
            "missed": [],
            "violations": [],
            "extras": 0,
        }
        assert record["findings_block"]["findings"] == FIRST_REVIEW_FINDINGS
        assert "Notes before the block." in record["result"]
        assert record["tree_untouched"] is True
        assert f"saved: {saved / 'first-review-run1.json'}" in capsys.readouterr().out

    def test_a_touched_tree_names_what_changed(
        self,
        ev: ModuleType,
        fake_claude: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setenv("FAKE_MODE", "touch")
        saved = tmp_path / "results"
        self.run_with(ev, fake_claude, tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS, "--output-dir", str(saved))
        out = capsys.readouterr().out
        assert "tree: changed (untracked-only): stray-file.txt" in out
        record = json.loads((saved / "first-review-run1.json").read_text(encoding="utf-8"))
        assert record["tree_change"] == {"status": "untracked-only", "paths": ["stray-file.txt"]}

    def test_an_untouched_tree_saves_no_change(
        self, ev: ModuleType, fake_claude: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        saved = tmp_path / "results"
        self.run_with(ev, fake_claude, tmp_path, monkeypatch, FIRST_REVIEW_FINDINGS, "--output-dir", str(saved))
        record = json.loads((saved / "first-review-run1.json").read_text(encoding="utf-8"))
        assert record["tree_change"] is None
