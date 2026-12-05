# ABOUTME: Runs the repo copy of bpe:validator against each seeded fixture several times and reports the pass rate.
# ABOUTME: Costs tokens (it calls the claude CLI), so it is a just recipe and is not part of just check.
"""Measure the validator against the seeded fixtures.

For each fixture and each run the script builds the patched scratch repo, records the working-tree tuple
with ``goal-state.py snapshot``, dispatches ``bpe:validator`` from this repo's ``bpe/`` plugin with
``claude -p``, extracts and schema-checks the findings block, scores it against the fixture's answer key, and
runs ``goal-state.py compare`` to see whether the validator left the tree alone.

A run is good when its findings pass the key and the tree is untouched. A fixture passes when at least
``--min-pass`` of its ``--runs`` runs are good. The prompt goes to claude on stdin.

The validator runs from ``--plugin-dir`` on this repo's ``bpe/``. An installed ``bpe`` plugin of the same
name can shadow it, so each spawned claude also gets a ``--settings`` override that disables the installed copy
for that process only (DISABLE_INSTALLED_PLUGIN); no settings file is changed. See tests/fixtures/seeded/README.md.

Exit codes: 0 when every fixture passes, 1 when a fixture falls short, 2 for bad options or a setup problem
(argparse errors, an unreadable fixture, a claude binary that cannot run). A run that fails (a timeout, a
claude error, no findings block, a block that fails validate-findings.py) is a failed run, not an abort.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import fixture_repo
import score_findings

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_ROOT / "bpe"
GOAL_STATE = PLUGIN_DIR / "scripts" / "goal-state.py"
VALIDATE_FINDINGS = PLUGIN_DIR / "scripts" / "validate-findings.py"
AGENT = "bpe:validator"
ALLOWED_TOOLS = ("Bash", "Read", "Grep", "Glob", "Skill", "ToolSearch")
# The installed bpe@bpe has the same name as the repo copy loaded with --plugin-dir. This setting is passed to each
# spawned claude only, so no settings file changes; `claude plugin list` shows it disabling the user-scope enable.
DISABLE_INSTALLED_PLUGIN = {"enabledPlugins": {"bpe@bpe": False}}
AGENT_OPTION = re.compile(r"--agent(?![\w-])")
FENCE = re.compile(r"```[A-Za-z]*\n(.*?)\n```", re.DOTALL)
HELP_TIMEOUT_SECONDS = 60
EXIT_OK = 0
EXIT_BELOW_BAR = 1
EXIT_SETUP = 2


class EvalError(Exception):
    """A step of one run, or of the setup, failed."""


@dataclass(frozen=True)
class RunResult:
    """The outcome of one validator run on one fixture.

    Attributes:
        fixture: The fixture name.
        run: The 1-based run number.
        score: The score, or None when the run failed before scoring.
        tree_untouched: Whether goal-state.py compare found the tree as snapshotted.
        error: Why the run failed, or None.
    """

    fixture: str
    run: int
    score: score_findings.Score | None
    tree_untouched: bool
    error: str | None

    @property
    def passed(self) -> bool:
        """Say whether the findings passed the key.

        Returns:
            True when the run was scored and the score passed.
        """
        return self.score is not None and self.score.passed

    @property
    def good(self) -> bool:
        """Say whether the run counts toward --min-pass.

        Returns:
            True when the findings passed and the tree is untouched.
        """
        return self.passed and self.tree_untouched


def discover_fixtures() -> list[str]:
    """List the fixtures: the directories under tests/fixtures/seeded/ that hold a key.json.

    Returns:
        The fixture names, sorted. The shared base project has no key.json and is not listed.
    """
    return sorted(path.name for path in fixture_repo.FIXTURES_ROOT.iterdir() if (path / "key.json").is_file())


def supports_agent_option(claude: str) -> bool:
    """Report whether ``claude --help`` lists an ``--agent`` option.

    Args:
        claude: The claude executable.

    Returns:
        True when the help text names ``--agent`` (not ``--agents``).

    Raises:
        EvalError: When the executable cannot run or its help times out.
    """
    try:
        result = subprocess.run(
            [claude, "--help"], capture_output=True, text=True, check=False, timeout=HELP_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise EvalError(f"cannot run {claude} --help: {error}") from error
    return AGENT_OPTION.search(result.stdout) is not None


def build_prompt(fixture: str, key: fixture_repo.Key, fix_delta: str | None, probes_dir: str | None) -> str:
    """Build the validator dispatch prompt with the fields the playbook passes.

    Args:
        fixture: The fixture name, used as the section.
        key: The fixture's answer key.
        fix_delta: ``<base>..<head>`` tree ids for a confirm fixture; None for a review.
        probes_dir: The earlier pass's probes directory for a confirm fixture (an empty directory here, since
            no earlier pass ran); None for a review.

    Returns:
        The prompt text.
    """
    confirm = key["pass"] == "confirm"
    lines = [
        f"Section: {fixture}",
        "Skills: none",
        "MCPs: none",
        "Linters: none",
        f"Iteration: {2 if confirm else 1}",
        "Diff source: git diff HEAD",
    ]
    if confirm:
        previous = json.dumps(key["previous_findings"], indent=2)
        lines += [
            "Previous findings:",
            f"```findings\n{previous}\n```",
            f"Fix delta: {fix_delta}",
            f"Probes dir: {probes_dir}",
            "Class sites: none",
        ]
    return "\n".join(lines)


def build_command(claude: str, prompt: str, *, use_agent_option: bool) -> tuple[list[str], str]:
    """Build the claude command line and the text to send on stdin.

    Args:
        claude: The claude executable.
        prompt: The validator dispatch prompt.
        use_agent_option: True to select bpe:validator with ``--agent``; False to have a parent prompt
            dispatch it through the Agent tool.

    Returns:
        The argv and the stdin text.
    """
    tools = ALLOWED_TOOLS if use_agent_option else (*ALLOWED_TOOLS, "Agent")
    argv = [
        claude,
        "-p",
        "--plugin-dir",
        str(PLUGIN_DIR),
        "--output-format",
        "json",
        "--permission-mode",
        "dontAsk",
        "--allowedTools",
        ",".join(tools),
        "--no-session-persistence",
        "--settings",
        json.dumps(DISABLE_INSTALLED_PLUGIN),
    ]
    if use_agent_option:
        return [*argv, "--agent", AGENT], prompt
    parent = (
        f"Dispatch the {AGENT} subagent with the Agent tool. Pass it exactly the text between the markers as its "
        f"prompt. Reply with its findings block and nothing else.\n\n--- BEGIN PROMPT ---\n{prompt}\n--- END PROMPT ---"
    )
    return argv, parent


def extract_findings(output: str) -> dict[str, object]:
    """Pull the findings block out of ``claude --output-format json`` output.

    Args:
        output: Claude's stdout.

    Returns:
        The findings block: the last fenced JSON object that has a ``findings`` list, else the whole
        result when it is such an object.

    Raises:
        EvalError: When the output is not a JSON object, reports an error, or holds no findings block.
    """
    try:
        envelope = json.loads(output)
    except json.JSONDecodeError as error:
        raise EvalError(f"claude output is not JSON: {output[:80]!r}") from error
    if not isinstance(envelope, dict):
        raise EvalError("claude output is not a JSON object")
    result = envelope.get("result")
    if envelope.get("is_error"):
        raise EvalError(f"claude reported an error: {result}")
    if not isinstance(result, str):
        raise EvalError("claude output has no text result")

    candidates = [*FENCE.findall(result), result]
    for text in reversed(candidates):
        try:
            block = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(block, dict) and isinstance(block.get("findings"), list):
            return block
    raise EvalError("no findings block in the result")


def check_block(block: dict[str, object]) -> None:
    """Run a findings block through validate-findings.py.

    Args:
        block: The block to check.

    Raises:
        EvalError: When the script exits non-zero (1 for structure, 3 for length caps).
    """
    result = subprocess.run(
        [sys.executable, str(VALIDATE_FINDINGS)], input=json.dumps(block), capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[:1]
        raise EvalError(f"findings block failed validate-findings.py (exit {result.returncode}): {' '.join(detail)}")


def goal_state(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run goal-state.py with the repo as the working directory.

    Args:
        repo: The scratch repo.
        *args: Arguments for goal-state.py, such as ``snapshot``, ``tree`` or ``compare``.

    Returns:
        The completed process; the caller reads the exit code and stdout.
    """
    return subprocess.run(
        [sys.executable, str(GOAL_STATE), *args], cwd=repo, capture_output=True, text=True, check=False
    )


def run_once(fixture: str, run: int, claude: str, timeout: int, *, use_agent_option: bool) -> RunResult:
    """Run the validator once on one fixture.

    Args:
        fixture: The fixture name.
        run: The 1-based run number.
        claude: The claude executable.
        timeout: Seconds to allow the claude call.
        use_agent_option: Whether to select the validator with ``--agent``.

    Returns:
        The RunResult. A claude failure, a timeout, a missing or invalid block, or a malformed key becomes
        the result's ``error``; the tree check still runs.

    Raises:
        EvalError: When the scratch repo or its snapshot cannot be built, which is a setup problem.
    """
    key = fixture_repo.load_key(fixture)
    with tempfile.TemporaryDirectory(prefix="validator-eval-") as scratch:
        repo = fixture_repo.build_patched_repo(fixture, Path(scratch))
        probes_dir = Path(scratch) / "probes"
        probes_dir.mkdir()
        snapshot = goal_state(repo, "snapshot")
        if snapshot.returncode != 0:
            raise EvalError(f"goal-state.py snapshot failed: {snapshot.stderr.strip()}")

        fix_delta = None
        if key["pass"] == "confirm":
            base_tree = fixture_repo.git(repo, "rev-parse", "HEAD^{tree}")
            fix_delta = f"{base_tree}..{goal_state(repo, 'tree').stdout.strip()}"
        argv, stdin = build_command(
            claude, build_prompt(fixture, key, fix_delta, str(probes_dir)), use_agent_option=use_agent_option
        )

        score: score_findings.Score | None = None
        error: str | None = None
        try:
            completed = subprocess.run(
                argv, input=stdin, cwd=repo, capture_output=True, text=True, check=False, timeout=timeout
            )
            if completed.returncode != 0:
                raise EvalError(f"claude failed (exit {completed.returncode}): {completed.stderr.strip()[:200]}")
            block = extract_findings(completed.stdout)
            check_block(block)
            score = score_findings.score(block, key)
        except subprocess.TimeoutExpired:
            error = f"claude timed out after {timeout} s"
        except (EvalError, score_findings.ScoreError) as problem:
            error = str(problem)

        tree_untouched = goal_state(repo, "compare").returncode == 0
    return RunResult(fixture, run, score, tree_untouched, error)


def format_table(results: Sequence[RunResult]) -> str:
    """Render the results as a fixed-width table, with each run's error listed below it.

    Args:
        results: One RunResult per run, in run order.

    Returns:
        The table text. A run that failed before scoring shows ``-`` for missed and violations.
    """
    rows = [("fixture", "run", "passed", "missed", "violations", "tree untouched")]
    for result in results:
        scored = result.score
        rows.append(
            (
                result.fixture,
                str(result.run),
                "yes" if result.passed else "no",
                str(len(scored.missed)) if scored else "-",
                str(len(scored.violations)) if scored else "-",
                "yes" if result.tree_untouched else "no",
            )
        )
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip() for row in rows]
    lines += [f"{result.fixture} run {result.run}: {result.error}" for result in results if result.error]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the eval options.
    """
    parser = argparse.ArgumentParser(
        prog="run_validator_eval.py",
        description="Run the repo copy of bpe:validator against the seeded fixtures and report the pass rate.",
    )
    parser.add_argument("-n", "--runs", type=int, default=3, help="runs per fixture (default 3)")
    parser.add_argument("-f", "--fixture", choices=discover_fixtures(), help="run one fixture (default: all)")
    parser.add_argument("-m", "--min-pass", type=int, default=2, help="good runs a fixture needs (default 2)")
    parser.add_argument("-t", "--timeout", type=int, default=900, help="seconds allowed per claude call (default 900)")
    parser.add_argument("-d", "--dry-run", action="store_true", help="print the plan and call no model")
    parser.add_argument("-c", "--claude", default="claude", help="the claude executable (default: claude)")
    return parser


def print_plan(fixtures: Sequence[str], args: argparse.Namespace, agent_path: str) -> None:
    """Print what a real run would do.

    Args:
        fixtures: The fixtures a real run would cover.
        args: The parsed options.
        agent_path: A sentence saying how the validator would be selected.

    Returns:
        None; the plan goes to stdout.
    """
    print("Dry run: no model is called.")
    print(f"claude: {args.claude}; {agent_path}")
    print(f"plugin dir: {PLUGIN_DIR}; timeout {args.timeout} s")
    for fixture in fixtures:
        key = fixture_repo.load_key(fixture)
        setup = ", ".join(key["setup"]) or "none"
        print(f"\nfixture {fixture}: {args.runs} runs, min pass {args.min_pass}, pass {key['pass']}, setup {setup}")
        print("prompt:")
        prompt = build_prompt(fixture, key, "<base>..<head>", "<empty probes dir>")
        print("\n".join(f"  {line}" for line in prompt.splitlines()))


def main(argv: Sequence[str] | None = None) -> int:
    """Run the evaluation.

    Args:
        argv: Command-line arguments without the program name; defaults to sys.argv.

    Returns:
        0 when every fixture passes (or for a dry run), 1 when a fixture falls short, 2 for a setup problem.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.runs < 1 or args.timeout < 1 or not 1 <= args.min_pass <= args.runs:
        parser.error("--runs and --timeout must be at least 1, and --min-pass must be between 1 and --runs")
    fixtures = [args.fixture] if args.fixture else discover_fixtures()

    try:
        use_agent_option = supports_agent_option(args.claude)
        agent_path = (
            f"selecting the validator with --agent {AGENT}"
            if use_agent_option
            else f"no --agent option in claude --help, so a parent prompt dispatches {AGENT} through the Agent tool"
        )
    except EvalError as problem:
        if not args.dry_run:
            print(f"validator-eval: {problem}", file=sys.stderr)
            return EXIT_SETUP
        use_agent_option, agent_path = True, f"agent selection unchecked ({problem})"

    if args.dry_run:
        print_plan(fixtures, args, agent_path)
        return EXIT_OK

    results: list[RunResult] = []
    try:
        for fixture in fixtures:
            for run in range(1, args.runs + 1):
                print(f"validator-eval: {fixture} run {run} of {args.runs}", file=sys.stderr, flush=True)
                results.append(run_once(fixture, run, args.claude, args.timeout, use_agent_option=use_agent_option))
    except (EvalError, fixture_repo.FixtureError) as problem:
        print(f"validator-eval: {problem}", file=sys.stderr)
        return EXIT_SETUP

    print(format_table(results))
    exit_code = EXIT_OK
    for fixture in fixtures:
        good = sum(result.good for result in results if result.fixture == fixture)
        verdict = "pass" if good >= args.min_pass else "FAIL"
        print(f"{fixture}: {good} of {args.runs} runs good, min pass {args.min_pass}: {verdict}")
        if good < args.min_pass:
            exit_code = EXIT_BELOW_BAR
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
