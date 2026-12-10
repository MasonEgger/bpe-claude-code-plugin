# ABOUTME: Tests for the loop eval harness under tests/eval/: the canned-findings script the stand-in validator runs.
# ABOUTME: Nothing here calls a model; scratch repos live under tmp_path and git runs without the user's config.
"""Tests for the loop eval harness."""

import importlib.util
import json
import re
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
PLUGIN_DIR = REPO_ROOT / "bpe"
GOAL_STATE = PLUGIN_DIR / "scripts" / "goal-state.py"
VALIDATE_FINDINGS = PLUGIN_DIR / "scripts" / "validate-findings.py"
CANNED = EVAL_DIR / "canned_findings.py"
FENCE = re.compile(r"\A```findings\n(.*)\n```\n\Z", re.DOTALL)
VERDICTS = {
    "pass3-warn": ["block", "block", "warn"],
    "pass3-block": ["block", "block", "block"],
    "confined": ["warn", "clean", "clean"],
    "red-finalize": ["clean", "clean", "clean"],
}
SCENARIO_PASSES = [(scenario, iteration) for scenario in VERDICTS for iteration in (1, 2, 3)]


def load_eval_module(name: str) -> ModuleType:
    """Load tests/eval/<name>.py by path, with tests/eval on sys.path for its sibling imports.

    Args:
        name: The module name, without the .py suffix.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    sys.path.insert(0, str(EVAL_DIR))
    try:
        spec = importlib.util.spec_from_file_location(name, EVAL_DIR / f"{name}.py")
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EVAL_DIR))
    return module


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Run every git call in a test without the user's git configuration.

    Yields:
        Nothing; the environment is restored when the test ends.
    """
    patches = load_eval_module("build_fixture_patches")
    with patches.isolated_git_environment():
        yield


@pytest.fixture(autouse=True)
def scratch_under_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Send every mkdtemp, in this process and in subprocesses, to a directory under tmp_path.

    Live runs keep their scratch on purpose; only the tests must leave nothing in the system temp directory.

    Returns:
        The directory mkdtemp now uses.
    """
    scratch = tmp_path / "system-tmp"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.setattr(tempfile, "tempdir", None)
    return scratch


@pytest.fixture(scope="module")
def fixture_repo() -> ModuleType:
    """Load fixture_repo.py by path.

    Returns:
        The executed module.
    """
    return load_eval_module("fixture_repo")


@pytest.fixture
def scratch_repo(tmp_path: Path, fixture_repo: ModuleType) -> Path:
    """Build a small committed git repo under tmp_path.

    Returns:
        The repo path.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "README.md").write_text("hello\n", encoding="utf-8")
    fixture_repo.git(repo, "init", "--quiet", "--initial-branch=main")
    fixture_repo.git(repo, "add", "-A")
    fixture_repo.git(repo, "commit", "--quiet", "-m", "base")
    return repo


def run_canned(
    repo: Path, flag_dir: Path, scenario: str, iteration: int, *extra: str
) -> subprocess.CompletedProcess[str]:
    """Run canned_findings.py as a subprocess from a repo root.

    Args:
        repo: The working directory.
        flag_dir: The flag directory.
        scenario: The scenario name.
        iteration: The pass number.
        *extra: More arguments.

    Returns:
        The completed process.
    """
    argv = [
        sys.executable,
        str(CANNED),
        "--scenario",
        scenario,
        "--iter",
        str(iteration),
        "--batch",
        "count",
        "--goal-state",
        str(GOAL_STATE),
        "--flag-dir",
        str(flag_dir),
        *extra,
    ]
    return subprocess.run(argv, cwd=repo, capture_output=True, text=True, check=False)


def parse_block(output: str) -> dict[str, object]:
    """Read the block out of the script's fenced output.

    Args:
        output: The script's stdout.

    Returns:
        The block, which must be the only thing in the output.
    """
    match = FENCE.match(output)
    assert match is not None, f"output is not a lone findings fence: {output!r}"
    block: dict[str, object] = json.loads(match.group(1))
    return block


def block_for(repo: Path, flag_dir: Path, scenario: str, iteration: int, *extra: str) -> dict[str, object]:
    """Run the script, require exit 0, and return its block.

    Returns:
        The parsed block.
    """
    result = run_canned(repo, flag_dir, scenario, iteration, *extra)
    assert result.returncode == 0, result.stderr
    return parse_block(result.stdout)


def findings_of(block: dict[str, object]) -> list[dict[str, object]]:
    """Return a block's findings with their type narrowed.

    Returns:
        The findings list.
    """
    findings = block["findings"]
    assert isinstance(findings, list)
    return findings


class TestCannedFindings:
    """The script the stand-in validator runs."""

    @pytest.mark.parametrize(("scenario", "iteration"), SCENARIO_PASSES)
    def test_every_block_passes_validate_findings(
        self, scratch_repo: Path, tmp_path: Path, scenario: str, iteration: int
    ) -> None:
        output = run_canned(scratch_repo, tmp_path / "flags", scenario, iteration).stdout
        match = FENCE.match(output)
        assert match is not None, output
        checked = subprocess.run(
            [sys.executable, str(VALIDATE_FINDINGS)], input=match.group(1), capture_output=True, text=True, check=False
        )
        assert checked.returncode == 0, checked.stderr

    @pytest.mark.parametrize("scenario", list(VERDICTS))
    def test_verdicts_follow_the_scenario_sequence(self, scratch_repo: Path, tmp_path: Path, scenario: str) -> None:
        verdicts = [
            block_for(scratch_repo, tmp_path / "flags", scenario, iteration)["verdict"] for iteration in (1, 2, 3)
        ]
        assert verdicts == VERDICTS[scenario]

    def test_the_confined_finding_is_a_readme_warn_with_a_one_line_fix(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        (finding,) = findings_of(block_for(scratch_repo, tmp_path / "flags", "confined", 1))
        assert finding["file"] == "README.md"
        assert finding["severity"] == "warn"
        suggested_fix = finding["suggested_fix"]
        assert isinstance(suggested_fix, str)
        assert suggested_fix.strip() != ""
        assert "\n" not in suggested_fix

    @pytest.mark.parametrize("scenario", ["pass3-warn", "pass3-block", "confined"])
    def test_each_finding_names_a_rule_and_a_consequence(
        self, scratch_repo: Path, tmp_path: Path, scenario: str
    ) -> None:
        for iteration in (1, 2, 3):
            for finding in findings_of(block_for(scratch_repo, tmp_path / "flags", scenario, iteration)):
                assert finding["rule"]
                evidence = finding["evidence"]
                assert isinstance(evidence, dict)
                assert set(evidence) == {"consequence"}

    @pytest.mark.parametrize("scenario", ["pass3-warn", "pass3-block"])
    def test_each_pass_names_a_different_file_and_rule(self, scratch_repo: Path, tmp_path: Path, scenario: str) -> None:
        places = []
        for iteration in (1, 2, 3):
            (finding,) = findings_of(block_for(scratch_repo, tmp_path / "flags", scenario, iteration))
            places.append((finding["file"], finding["rule"]))
        assert len(set(places)) == 3
        assert len({file for file, _ in places}) == 3

    def test_the_block_carries_the_tree_batch_and_an_outside_probes_dir(
        self, scratch_repo: Path, tmp_path: Path
    ) -> None:
        block = block_for(scratch_repo, tmp_path / "flags", "pass3-warn", 1)
        expected_tree = subprocess.run(
            [sys.executable, str(GOAL_STATE), "tree"], cwd=scratch_repo, capture_output=True, text=True, check=True
        ).stdout.strip()
        assert block["tree"] == expected_tree
        assert block["batch"] == "count"
        probes_dir = Path(str(block["probes_dir"]))
        assert probes_dir.is_absolute()
        assert probes_dir.is_dir()
        assert scratch_repo not in probes_dir.parents

    def test_red_finalize_arms_a_one_shot_fail_flag_at_pass_one(self, scratch_repo: Path, tmp_path: Path) -> None:
        flag_dir = tmp_path / "flags"
        block_for(scratch_repo, flag_dir, "red-finalize", 1)
        assert (flag_dir / "fail-next-test-run").is_file()
        assert (flag_dir / "armed").is_file()

        (flag_dir / "fail-next-test-run").unlink()
        block_for(scratch_repo, flag_dir, "red-finalize", 1)
        assert not (flag_dir / "fail-next-test-run").exists()

    @pytest.mark.parametrize(
        ("scenario", "iteration"), [case for case in SCENARIO_PASSES if case != ("red-finalize", 1)]
    )
    def test_no_other_scenario_or_pass_creates_a_flag(
        self, scratch_repo: Path, tmp_path: Path, scenario: str, iteration: int
    ) -> None:
        flag_dir = tmp_path / "flags"
        block_for(scratch_repo, flag_dir, scenario, iteration)
        assert not (flag_dir / "fail-next-test-run").exists()
        assert not (flag_dir / "armed").exists()

    @pytest.mark.parametrize("scenario", list(VERDICTS))
    def test_the_sweep_block_is_clean_from_the_final_validator_and_arms_nothing(
        self, scratch_repo: Path, tmp_path: Path, scenario: str
    ) -> None:
        flag_dir = tmp_path / "flags"
        block = block_for(scratch_repo, flag_dir, scenario, 1, "--sweep")
        assert block["validator"] == "bpe:final-validator"
        assert block["verdict"] == "clean"
        assert block["findings"] == []
        assert not (flag_dir / "armed").exists()

    def test_the_probes_directory_sits_under_tmp_path(self, scratch_repo: Path, tmp_path: Path) -> None:
        block = block_for(scratch_repo, tmp_path / "flags", "confined", 1)
        assert tmp_path in Path(str(block["probes_dir"])).parents

    def test_bad_options_exit_two(self, scratch_repo: Path, tmp_path: Path) -> None:
        assert run_canned(scratch_repo, tmp_path / "flags", "pass3-warn", 4).returncode == 2
        assert run_canned(scratch_repo, tmp_path / "flags", "no-such-scenario", 1).returncode == 2


@pytest.fixture(scope="module")
def harness() -> ModuleType:
    """Load run_loop_eval.py by path.

    Returns:
        The executed module.
    """
    return load_eval_module("run_loop_eval")


def bpe_status() -> str:
    """Read git status for this repo's bpe/ directory.

    Returns:
        The porcelain output.
    """
    result = subprocess.run(
        ["git", "status", "--porcelain", "--", "bpe/"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout


def tree_files(root: Path) -> dict[str, bytes]:
    """Read every file under a directory, skipping __pycache__.

    Args:
        root: The directory.

    Returns:
        Each file's bytes by path relative to the root.
    """
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def split_frontmatter(text: str) -> tuple[str, str]:
    """Split an agent file into its frontmatter and its body.

    Args:
        text: The file text.

    Returns:
        The text through the closing --- line, and the rest.
    """
    match = re.match(r"---\n.*?\n---\n", text, re.DOTALL)
    assert match is not None
    return text[: match.end()], text[match.end() :]


class TestPluginCopy:
    """The scratch copy of bpe/ with the stand-in validator."""

    def test_only_the_validator_differs_from_the_repo_copy(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("confined", tmp_path)
        original = tree_files(PLUGIN_DIR)
        built = tree_files(copy)
        assert built.keys() == original.keys()
        differing = [name for name in original if original[name] != built[name]]
        assert differing == ["agents/validator.md"]

    def test_the_validator_keeps_its_frontmatter_and_names_the_paths(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("pass3-block", tmp_path)
        original_front, _ = split_frontmatter((PLUGIN_DIR / "agents" / "validator.md").read_text(encoding="utf-8"))
        front, body = split_frontmatter((copy / "agents" / "validator.md").read_text(encoding="utf-8"))
        assert front == original_front
        for expected in (CANNED, copy / "scripts" / "goal-state.py", tmp_path / "flags", "pass3-block"):
            assert str(expected) in body

    def test_the_repo_plugin_directory_is_left_as_it_was(self, harness: ModuleType, tmp_path: Path) -> None:
        before = bpe_status()
        harness.build_plugin_copy("confined", tmp_path)
        assert bpe_status() == before


class TestProject:
    """The scratch project the loop builds."""

    @pytest.fixture
    def built(self, harness: ModuleType, tmp_path: Path) -> tuple[Path, Path]:
        """Build a copy and a project.

        Returns:
            The project path and the plugin copy path.
        """
        copy = harness.build_plugin_copy("confined", tmp_path)
        return harness.build_project(tmp_path, copy), copy

    def test_a_clean_repo_on_loop_eval_with_an_upstream_on_a_local_bare_remote(
        self, built: tuple[Path, Path], fixture_repo: ModuleType, tmp_path: Path
    ) -> None:
        project, _ = built
        assert fixture_repo.git(project, "rev-parse", "--abbrev-ref", "HEAD") == "loop-eval"
        assert fixture_repo.git(project, "status", "--short") == ""
        assert fixture_repo.git(project, "rev-parse", "--abbrev-ref", "@{u}") == "origin/loop-eval"
        remote = Path(fixture_repo.git(project, "remote", "get-url", "origin"))
        assert remote.is_dir()
        assert tmp_path in remote.parents
        assert (project / "tally" / "cli.py").is_file()
        assert (project / "tests" / "test_tally.py").is_file()

    def test_the_gitignore_lists_the_working_files(self, built: tuple[Path, Path]) -> None:
        project, _ = built
        lines = (project / ".gitignore").read_text(encoding="utf-8").splitlines()
        for name in ("commit-msg.md", "goal.md", ".ai-sessions/implementation-notes.md"):
            assert name in lines

    def test_the_plan_and_todo_pass_the_copys_checker(self, built: tuple[Path, Path]) -> None:
        project, copy = built
        checked = subprocess.run(
            [sys.executable, str(copy / "scripts" / "check-artifacts.py"), "plan.md", "todo.md"],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
        )
        assert checked.returncode == 0, checked.stdout

    def test_the_plan_has_one_batch_section_with_real_tools_and_one_count_step(self, built: tuple[Path, Path]) -> None:
        project, _ = built
        plan = (project / "plan.md").read_text(encoding="utf-8")
        assert plan.count("\n## ") == 1
        assert "**Tools:** none" not in plan
        assert "- Skills: python:python" in plan
        assert "**Batch:** count" in plan
        assert plan.count("\n### Step ") == 1
        assert "--count" in plan


class TestGoalText:
    """The goal text and the test wrapper."""

    def test_the_goal_names_the_wrapper_the_branch_and_the_copys_playbook(
        self, harness: ModuleType, tmp_path: Path
    ) -> None:
        copy = harness.build_plugin_copy("confined", tmp_path)
        project = harness.build_project(tmp_path, copy)
        goal = harness.render_goal(project, copy, "/scratch/test-wrapper.sh")
        assert len(goal) < 4000
        assert (
            "Every item in todo.md is checked off; /scratch/test-wrapper.sh exits 0 with no failing tests; "
            "git status --short is empty; all commits are pushed to origin/loop-eval; the final sweep returned clean."
        ) in goal
        assert "Branch: loop-eval" in goal
        assert str(copy / "references") in goal
        assert str(PLUGIN_DIR / "references") not in goal

    def test_the_wrapper_passes_then_fails_once_when_armed(self, harness: ModuleType, tmp_path: Path) -> None:
        copy = harness.build_plugin_copy("red-finalize", tmp_path)
        project = harness.build_project(tmp_path, copy)
        flag_dir = tmp_path / "flags"
        wrapper = harness.write_test_wrapper(tmp_path, project, flag_dir)

        def call() -> subprocess.CompletedProcess[str]:
            return subprocess.run([str(wrapper)], capture_output=True, text=True, check=False)

        assert call().returncode == 0
        flag = flag_dir / "fail-next-test-run"
        flag.touch()
        failed = call()
        assert failed.returncode == 1
        assert any(line.startswith("FAILED") for line in failed.stdout.splitlines())
        assert not flag.exists()
        assert call().returncode == 0


class TestPrepareScenario:
    """The four builders behind one call."""

    @pytest.mark.parametrize("scenario", list(VERDICTS))
    def test_the_stand_ins_command_line_prints_a_block_the_copys_validator_accepts(
        self, harness: ModuleType, tmp_path: Path, scenario: str
    ) -> None:
        prepared = harness.prepare_scenario(scenario, tmp_path)
        assert prepared.project == tmp_path / "project"
        assert prepared.plugin_copy == tmp_path / "plugin"
        assert "Branch: loop-eval" in prepared.goal_text

        body = (prepared.plugin_copy / "agents" / "validator.md").read_text(encoding="utf-8")
        command = next(line for line in body.splitlines() if line.startswith("python3 "))
        argv = shlex.split(command.replace("<Iteration>", "1"))
        printed = subprocess.run(
            [sys.executable, *argv[1:]], cwd=prepared.project, capture_output=True, text=True, check=True
        ).stdout
        match = FENCE.match(printed)
        assert match is not None, printed
        checked = subprocess.run(
            [sys.executable, str(prepared.plugin_copy / "scripts" / "validate-findings.py")],
            input=match.group(1),
            capture_output=True,
            text=True,
            check=False,
        )
        assert checked.returncode == 0, checked.stderr


# A stand-in for the claude CLI: it logs its argv, writes no transcript, and acts on FAKE_MODE.
FAKE_CLAUDE = """\
#!{python}
import json, os, sys
if "--help" in sys.argv:
    print("  --session-id <uuid>   Use a specific session ID")
    sys.exit(0)
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd()}}) + "\\n")
mode = os.environ.get("FAKE_MODE")
if mode in ("bare-transcript", "empty-transcript", "garbage-transcript"):
    session_id = sys.argv[sys.argv.index("--session-id") + 1]
    transcript_dir = os.path.join(os.environ["FAKE_PROJECTS"], "proj")
    os.makedirs(transcript_dir, exist_ok=True)
    text_entry = {{"type": "assistant", "timestamp": "2026-12-09T10:00:00Z", "message": {{"id": "m"}}}}
    body = {{
        "bare-transcript": (json.dumps(text_entry) + "\\n").encode(),
        "empty-transcript": b"",
        "garbage-transcript": b"\\xff\\xfe not utf-8\\n",
    }}[mode]
    with open(os.path.join(transcript_dir, session_id + ".jsonl"), "wb") as transcript:
        transcript.write(body)
if mode == "fail" or os.environ.get("FAKE_EXIT"):
    print("boom", file=sys.stderr)
    sys.exit(3)
print(json.dumps({{"is_error": False, "result": "done", "total_cost_usd": 0.5}}))
"""
SESSION_ID = "11111111-2222-4333-8444-555555555555"


def summary_of(harness: ModuleType, **fields: object) -> object:
    """Build a BatchSummary with defaults for the fields a case leaves out.

    Args:
        harness: The loaded run_loop_eval module.
        **fields: BatchSummary fields to set.

    Returns:
        The summary.
    """
    values: dict[str, object] = {"passes": 1, "stop": "", "kinds": ("implement", "validator", "finalize"), "commits": 1}
    return harness.BatchSummary(**{**values, **fields})


class TestCommand:
    """The headless claude command line."""

    def test_the_command_runs_the_goal_inline_on_the_copy(self, harness: ModuleType) -> None:
        argv = harness.build_command("claude", Path("/scratch/plugin"), "GOAL TEXT", session_id=SESSION_ID)
        assert argv[:3] == ["claude", "-p", "/goal GOAL TEXT"]
        assert "@goal.md" not in " ".join(argv)
        assert argv[argv.index("--plugin-dir") + 1] == "/scratch/plugin"
        assert argv[argv.index("--model") + 1] == "opus"
        assert json.loads(argv[argv.index("--settings") + 1]) == {"enabledPlugins": {"bpe@bpe": False}}
        assert argv[argv.index("--permission-mode") + 1] == "dontAsk"
        assert (
            argv[argv.index("--allowedTools") + 1]
            == "Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,ToolSearch,SendMessage,TaskStop"
        )
        assert argv[argv.index("--session-id") + 1] == SESSION_ID
        assert "--no-session-persistence" not in argv

    def test_no_session_id_flag_without_an_id(self, harness: ModuleType) -> None:
        assert "--session-id" not in harness.build_command("claude", Path("/p"), "g")


class TestReached:
    """The path each scenario must show."""

    @pytest.mark.parametrize(
        ("scenario", "fields"),
        [
            ("pass3-warn", {"passes": 3}),
            ("pass3-block", {"passes": 3, "stop": "resume", "commits": 0}),
            ("confined", {"passes": 1, "kinds": ("implement", "validator", "fix", "finalize")}),
            ("red-finalize", {"kinds": ("implement", "validator", "finalize", "finalize")}),
        ],
    )
    def test_the_expected_path_is_reached(self, harness: ModuleType, scenario: str, fields: dict[str, object]) -> None:
        assert harness.reached(scenario, summary_of(harness, **fields))

    @pytest.mark.parametrize(
        ("scenario", "fields"),
        [
            ("pass3-warn", {"passes": 2}),
            ("pass3-warn", {"passes": 3, "stop": "resume"}),
            ("pass3-block", {"passes": 3, "stop": "resume", "commits": 1}),
            ("pass3-block", {"passes": 3, "stop": "", "commits": 0}),
            ("confined", {"passes": 2, "kinds": ("implement", "validator", "fix", "finalize")}),
            ("confined", {"passes": 1}),
            ("red-finalize", {"commits": 1}),
            ("red-finalize", {"kinds": ("implement", "validator", "finalize", "finalize"), "commits": 0}),
        ],
    )
    def test_a_near_miss_is_not_reached(self, harness: ModuleType, scenario: str, fields: dict[str, object]) -> None:
        assert not harness.reached(scenario, summary_of(harness, **fields))


class TestTranscript:
    """Finding and reading a session transcript."""

    def test_find_transcript_looks_one_folder_down(self, harness: ModuleType, tmp_path: Path) -> None:
        transcript = tmp_path / "some-project" / f"{SESSION_ID}.jsonl"
        transcript.parent.mkdir()
        transcript.write_text("", encoding="utf-8")
        assert harness.find_transcript(tmp_path, SESSION_ID) == transcript
        assert harness.find_transcript(tmp_path, "00000000-0000-4000-8000-000000000000") is None
        assert harness.find_transcript(tmp_path / "missing", SESSION_ID) is None

    def test_summarize_reads_the_passes_and_kinds_of_the_named_batch(
        self, harness: ModuleType, tmp_path: Path, scratch_repo: Path, fixture_repo: ModuleType
    ) -> None:
        fixture_repo.git(scratch_repo, "checkout", "--quiet", "-b", "loop-eval")
        (scratch_repo / "count.txt").write_text("1\n", encoding="utf-8")
        fixture_repo.git(scratch_repo, "add", "-A")
        fixture_repo.git(scratch_repo, "commit", "--quiet", "-m", "count")

        block = json.dumps(
            {"validator": "bpe:validator", "verdict": "clean", "iter": 1, "findings": [], "batch": "count"}
        )
        dispatches = [
            (1, "Implement count", "bpe:step-executor", "agent01", "Implement-Report:\nMode: implement"),
            (2, "Validate count pass 1", "bpe:validator", "agent02", f"```findings\n{block}\n```"),
            (3, "Finalize count", "bpe:step-executor", "agent03", "Finalize-Report:\nCommit:     abc1234 count"),
        ]
        transcript = tmp_path / "projects" / "proj" / f"{SESSION_ID}.jsonl"
        transcript.parent.mkdir(parents=True)
        entries: list[dict[str, object]] = []
        for minute, description, agent_type, agent_id, report in dispatches:
            stamp = f"2026-12-09T10:{minute:02d}:00.000Z"
            call = {
                "type": "tool_use",
                "id": f"call-{agent_id}",
                "name": "Agent",
                "input": {"description": description, "subagent_type": agent_type},
            }
            result = {"type": "tool_result", "tool_use_id": f"call-{agent_id}"}
            frame = f'Another Claude session sent a message:\n<agent-message from="{agent_id}">\n' + report
            entries += [
                {"type": "assistant", "timestamp": stamp, "message": {"id": f"m-{agent_id}", "content": [call]}},
                {
                    "type": "user",
                    "timestamp": stamp,
                    "toolUseResult": {"agentId": agent_id},
                    "message": {"content": [result]},
                },
                {"type": "user", "timestamp": stamp, "message": {"content": frame}},
            ]
        transcript.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n", encoding="utf-8")

        summary = harness.summarize(transcript, scratch_repo)
        assert summary.passes == 1
        assert summary.kinds == ("implement", "validator", "finalize")
        assert summary.commits == 1
        assert summary.committed


class TestMain:
    """The command line, with a fake claude."""

    @pytest.fixture
    def fake_claude(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        """Write the fake claude executable and point its log at tmp_path.

        Returns:
            The executable path.
        """
        script = tmp_path / "fake-claude"
        script.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
        script.chmod(0o755)
        monkeypatch.setenv("FAKE_LOG", str(tmp_path / "fake.log"))
        return script

    def test_a_dry_run_prints_each_scenario_and_builds_nothing(
        self, harness: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        def refuse(*args: object, **kwargs: object) -> object:
            raise AssertionError("a dry run built something")

        monkeypatch.setattr(harness, "prepare_scenario", refuse)
        assert harness.main(["--dry-run", "--claude", str(tmp_path / "no-such-claude")]) == 0
        out = capsys.readouterr().out
        for scenario in VERDICTS:
            assert f"{scenario}: " in out
        assert out.count("--permission-mode dontAsk") == len(VERDICTS)

    def test_a_run_with_no_transcript_is_reported_and_missed(
        self, harness: ModuleType, tmp_path: Path, fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]
        assert harness.main(argv) == 1
        out = capsys.readouterr().out
        assert "no transcript" in out
        assert "confined" in out
        assert "$0.50" in out
        logged = json.loads((tmp_path / "fake.log").read_text(encoding="utf-8").splitlines()[0])
        assert logged["argv"][0] == "-p"
        assert logged["argv"][1].startswith("/goal Every item in todo.md is checked off")
        assert logged["cwd"].endswith("/project")

    def test_the_kept_scratch_directories_sit_under_tmp_path(
        self, harness: ModuleType, tmp_path: Path, fake_claude: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]
        harness.main(argv)
        printed = re.findall(r"\S*loop-eval-confined-\S+", capsys.readouterr().out)
        assert printed
        assert all(tmp_path in Path(path).parents for path in printed)

    def test_a_claude_that_exits_non_zero_is_reported_not_raised(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setenv("FAKE_MODE", "fail")
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(tmp_path / "projects")]
        assert harness.main(argv) == 1
        assert "claude exited 3" in capsys.readouterr().out

    @pytest.mark.parametrize("mode", ["bare-transcript", "empty-transcript", "garbage-transcript"])
    def test_an_unreadable_transcript_ends_in_a_row_and_exit_one_for_every_scenario(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        mode: str,
    ) -> None:
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", mode)
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        assert harness.main(["--claude", str(fake_claude), "--projects-dir", str(projects)]) == 1
        out = capsys.readouterr().out
        for scenario in VERDICTS:
            assert f"loop-eval-{scenario}-" in out
            assert f"{scenario}: " in out

    def test_an_unreadable_transcript_row_keeps_the_runs_own_problem(
        self,
        harness: ModuleType,
        tmp_path: Path,
        fake_claude: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        projects = tmp_path / "projects"
        monkeypatch.setenv("FAKE_MODE", "garbage-transcript")
        monkeypatch.setenv("FAKE_EXIT", "1")
        monkeypatch.setenv("FAKE_PROJECTS", str(projects))
        argv = ["--scenario", "confined", "--claude", str(fake_claude), "--projects-dir", str(projects)]
        assert harness.main(argv) == 1
        row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("confined: "))
        assert row.startswith("confined: transcript not read: ")
        assert row.endswith("(claude exited 3)")

    @pytest.mark.parametrize("bad", [["--scenario", "unknown"], ["--timeout", "0"], ["--timeout", "soon"]])
    def test_bad_options_exit_two(self, harness: ModuleType, bad: list[str]) -> None:
        with pytest.raises(SystemExit) as raised:
            harness.main(bad)
        assert raised.value.code == 2

    @pytest.mark.parametrize("model", ["fable", "claude-fable-5-2", "Fable"])
    @pytest.mark.parametrize("extra", [[], ["--dry-run"]])
    def test_a_fable_model_is_refused_loudly(
        self, harness: ModuleType, model: str, extra: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # The claude path does not exist, so a missing guard fails this test and can never start a real session.
        with pytest.raises(SystemExit) as raised:
            harness.main(["--claude", str(tmp_path / "no-such-claude"), "--model", model, *extra])
        assert raised.value.code == 2
        error = capsys.readouterr().err
        assert "REFUSED" in error
        assert model in error

    def test_build_command_refuses_a_fable_model_whoever_calls_it(self, harness: ModuleType, tmp_path: Path) -> None:
        with pytest.raises(harness.HarnessError, match="REFUSED"):
            harness.build_command("claude", tmp_path, "GOAL", model="fable")

    def test_the_model_defaults_to_opus_when_none_is_given(self, harness: ModuleType) -> None:
        assert harness.build_parser().parse_args([]).model == "opus"

    def test_a_claude_that_cannot_run_is_a_setup_problem(
        self, harness: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert harness.main(["--claude", str(tmp_path / "no-such-claude")]) == 2
        assert "cannot run" in capsys.readouterr().err


class TestRecipe:
    def test_the_justfile_recipe_runs_the_dry_run_cleanly(self) -> None:
        result = subprocess.run(
            ["uv", "run", "python", "tests/eval/run_loop_eval.py", "--dry-run"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert "dry run: nothing was built or run" in result.stdout
