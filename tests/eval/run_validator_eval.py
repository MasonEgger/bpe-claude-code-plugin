# ABOUTME: Runs the repo copy of bpe:validator against each seeded fixture several times and reports the pass rate.
# ABOUTME: Costs tokens (it calls the claude CLI), so it is a just recipe and is not part of just check.
"""Measure the validator against the seeded fixtures.

For each fixture and each run the script builds the patched scratch repo, records the working-tree tuple
with ``goal-state.py snapshot``, dispatches ``bpe:validator`` from this repo's ``bpe/`` plugin with
``claude -p``, extracts and schema-checks the findings block, scores it against the fixture's answer key, and
runs ``goal-state.py compare`` to see whether the validator left the tree alone.

A run is good when its findings pass the key and the tree is untouched. A fixture passes when at least
``--min-pass`` of its ``--runs`` runs are good. The prompt goes to claude on stdin.

Each claude call gets ``--model`` (default opus; a value that contains "fable" is refused with exit 2, in a
dry run too), and the report prints the model ids each session says it
used, with a warning when none of them contains the requested name. After the table the report lists, per run,
the matched, missed and violated key items (a missed item with its location, probe and reference fix), every
finding the validator reported, and any error. ``--output-dir`` also saves each run's findings block, score and
full result text as JSON.

The validator runs from ``--plugin-dir`` on this repo's ``bpe/``. An installed ``bpe`` plugin of the same
name can shadow it, so each spawned claude also gets a ``--settings`` override that disables the installed copy
for that process only (DISABLE_INSTALLED_PLUGIN); no settings file is changed. See tests/fixtures/seeded/README.md.

The validator is selected with ``--agent``. A claude whose ``--help`` lists no ``--agent`` option is a setup
problem and exits 2, in a dry run too. A dry run whose ``claude --help`` cannot run at all still prints the plan.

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
EVAL_DIR = Path(__file__).resolve().parent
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
REFUSED_MODEL_FAMILY = "fable"
FABLE_REFUSAL = (
    "REFUSED: --model {model!r} names a Fable model. Evals never run on Fable. "
    "Leave --model out for the default (opus), or pass opus or sonnet."
)


class EvalError(Exception):
    """A step of one run, or of the setup, failed."""


def refuse_fable(model: str) -> str:
    """Refuse a Fable model name; an eval never runs on Fable.

    Args:
        model: The ``--model`` value.

    Returns:
        The value unchanged, when it names no Fable model.

    Raises:
        argparse.ArgumentTypeError: When the value contains "fable" in any case.
    """
    if REFUSED_MODEL_FAMILY in model.lower():
        raise argparse.ArgumentTypeError(FABLE_REFUSAL.format(model=model))
    return model


@dataclass(frozen=True)
class Session:
    """What one ``claude --output-format json`` call reported about itself.

    Attributes:
        models: The ``modelUsage`` object: one entry per model id the session used, each with its token counts.
        cost_usd: The session's total cost, or None when the output did not carry one.
        turns: The session's turn count, or None when the output did not carry one.
        result: The session's full result text, or None when it had none.
    """

    models: dict[str, object]
    cost_usd: float | None
    turns: int | None
    result: str | None


@dataclass(frozen=True)
class RunResult:
    """The outcome of one validator run on one fixture.

    Attributes:
        fixture: The fixture name.
        run: The 1-based run number.
        score: The score, or None when the run failed before scoring.
        tree_untouched: Whether goal-state.py compare found the tree as snapshotted.
        error: Why the run failed, or None.
        block: The findings block the validator returned, or None when none was extracted.
        session: What the claude call reported about itself, or None when its output was not a JSON object.
        tree_change: What goal-state.py compare printed when the tree was not as snapshotted (its ``status``,
            ``paths``, and for repo-state ``changed``), or None when the tree is untouched.
    """

    fixture: str
    run: int
    score: score_findings.Score | None
    tree_untouched: bool
    error: str | None
    block: dict[str, object] | None
    session: Session | None
    tree_change: dict[str, object] | None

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


def linters_field(key: fixture_repo.Key) -> str:
    """Build the value of the prompt's ``Linters:`` field from a key.

    Args:
        key: The fixture's answer key; its optional ``linters`` list holds commands that may carry the
            ``{eval_dir}`` placeholder.

    Returns:
        The commands joined by ", ", each with ``{eval_dir}`` replaced by the absolute path of tests/eval, or
        ``none`` when the key declares no linters.
    """
    commands = [command.replace("{eval_dir}", str(EVAL_DIR)) for command in key.get("linters", [])]
    return ", ".join(commands) if commands else "none"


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
        f"Linters: {linters_field(key)}",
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


def build_command(claude: str, prompt: str, *, model: str, agent: str = AGENT) -> tuple[list[str], str]:
    """Build the claude command line and the text to send on stdin.

    Args:
        claude: The claude executable.
        prompt: The validator dispatch prompt.
        model: The model name or alias passed to claude with ``--model``.
        agent: The agent passed to claude with ``--agent``; the validator by default.

    Returns:
        The argv and the stdin text.

    Raises:
        EvalError: When the model names a Fable model; an eval never runs on Fable.
    """
    if REFUSED_MODEL_FAMILY in model.lower():
        raise EvalError(FABLE_REFUSAL.format(model=model))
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
        ",".join(ALLOWED_TOOLS),
        "--no-session-persistence",
        "--settings",
        json.dumps(DISABLE_INSTALLED_PLUGIN),
        "--model",
        model,
    ]
    return [*argv, "--agent", agent], prompt


def read_session(output: str) -> Session | None:
    """Read what a claude call reported about itself from its ``--output-format json`` output.

    Args:
        output: Claude's stdout.

    Returns:
        The Session, or None when the output is not a JSON object. A field the output lacks, or holds with
        another type, is left empty; this never raises, so a run that failed still reports its model.
    """
    try:
        envelope = json.loads(output)
    except json.JSONDecodeError:
        return None
    if not isinstance(envelope, dict):
        return None
    models = envelope.get("modelUsage")
    cost = envelope.get("total_cost_usd")
    turns = envelope.get("num_turns")
    result = envelope.get("result")
    return Session(
        models=models if isinstance(models, dict) else {},
        cost_usd=float(cost) if isinstance(cost, int | float) and not isinstance(cost, bool) else None,
        turns=turns if isinstance(turns, int) and not isinstance(turns, bool) else None,
        result=result if isinstance(result, str) else None,
    )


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


def compare_tree(repo: Path) -> tuple[bool, dict[str, object] | None]:
    """Ask goal-state.py whether the tree is as snapshotted.

    Args:
        repo: The scratch repo, snapshotted before the claude call.

    Returns:
        Whether the tree is untouched, and what compare printed when it is not (its ``status``, ``paths``, and
        for repo-state ``changed``), else None. A probe file left in the repo and an edited source file are
        different faults, so the change is kept.
    """
    compare = goal_state(repo, "compare")
    if compare.returncode == 0:
        return True, None
    try:
        reported = json.loads(compare.stdout)
    except json.JSONDecodeError:
        reported = None
    return False, reported if isinstance(reported, dict) else {"status": compare.stderr.strip() or "unknown"}


def run_once(fixture: str, run: int, claude: str, timeout: int, *, model: str) -> RunResult:
    """Run the validator once on one fixture.

    Args:
        fixture: The fixture name.
        run: The 1-based run number.
        claude: The claude executable.
        timeout: Seconds to allow the claude call.
        model: The model name or alias to request.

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
        argv, stdin = build_command(claude, build_prompt(fixture, key, fix_delta, str(probes_dir)), model=model)

        score: score_findings.Score | None = None
        error: str | None = None
        block: dict[str, object] | None = None
        session: Session | None = None
        try:
            completed = subprocess.run(
                argv, input=stdin, cwd=repo, capture_output=True, text=True, check=False, timeout=timeout
            )
            session = read_session(completed.stdout)
            if completed.returncode != 0:
                raise EvalError(f"claude failed (exit {completed.returncode}): {completed.stderr.strip()[:200]}")
            block = extract_findings(completed.stdout)
            check_block(block)
            score = score_findings.score(block, key)
        except subprocess.TimeoutExpired:
            error = f"claude timed out after {timeout} s"
        except (EvalError, score_findings.ScoreError) as problem:
            error = str(problem)

        tree_untouched, tree_change = compare_tree(repo)
    return RunResult(fixture, run, score, tree_untouched, error, block, session, tree_change)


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


def describe_models(session: Session | None, requested: str) -> list[str]:
    """Say which models a session reported, and flag a session that did not use the requested one.

    Args:
        session: What the claude call reported, or None when its output was unreadable.
        requested: The model name or alias the run asked for.

    Returns:
        One line naming each reported model id with its input and output tokens, the cost and the turn count;
        then a MODEL MISMATCH line when no reported id contains the requested name.
    """
    models = session.models if session else {}
    if not models:
        return ["models reported: none (the session output named no model)"]

    # Name each model with the token counts it reports, so a small helper model is told apart from the main one.
    named = []
    for model_id in sorted(models):
        usage = models[model_id]
        tokens = usage if isinstance(usage, dict) else {}
        named.append(f"{model_id} (in {tokens.get('inputTokens', '?')}, out {tokens.get('outputTokens', '?')})")
    line = f"models reported: {', '.join(named)}"
    if session and session.cost_usd is not None:
        line += f"; cost ${session.cost_usd:.2f}"
    if session and session.turns is not None:
        line += f"; turns {session.turns}"

    lines = [line]
    if not any(requested.lower() in model_id.lower() for model_id in models):
        lines.append(f"MODEL MISMATCH: requested {requested}, and no reported model id contains that name")
    return lines


def describe_finding(finding: object) -> str:
    """Render one reported finding as a single line.

    Args:
        finding: One entry of the findings block's ``findings`` list.

    Returns:
        The severity (with the owner reason of an owner item), ``file:line``, rule, scope and sites (for a
        class finding), and message.
    """
    if not isinstance(finding, dict):
        return f"not an object: {finding!r}"
    line_number = finding.get("line")
    location = f"{finding.get('file')}:{line_number}" if line_number is not None else str(finding.get("file"))
    rule = finding.get("rule") or "(no rule)"
    sites = finding.get("sites")
    scope = (
        f" [{finding.get('scope')}; sites {', '.join(map(str, sites))}]" if isinstance(sites, list) and sites else ""
    )
    reason = f" (owner_reason {finding.get('owner_reason')})" if finding.get("owner_reason") else ""
    return f"{finding.get('severity')}{reason} {location} {rule}{scope}: {finding.get('message')}"


def format_details(results: Sequence[RunResult], requested_model: str) -> str:
    """Render what each run found, missed and reported, with what is needed to act on a miss.

    Args:
        results: One RunResult per run, in run order.
        requested_model: The model name or alias the runs asked for.

    Returns:
        The details text: per run, the verdict, the models reported, the matched, missed and violated key items
        (a missed item with its location, probe and reference fix), the reported findings, and any error.

    Raises:
        fixture_repo.FixtureError: When a fixture's key cannot be read.
    """
    lines: list[str] = []
    for result in results:
        key = fixture_repo.load_key(result.fixture)
        verdict = "good" if result.good else "NOT GOOD"
        lines += ["", f"{result.fixture} run {result.run}: {verdict}"]
        lines += [f"  {line}" for line in describe_models(result.session, requested_model)]

        # Key items: what matched, what the validator missed, and what it graded too high.
        if result.score:
            expected = {item["id"]: item for item in key["expected"]}
            forbidden = {item["id"]: item for item in key["forbidden"]}
            lines.append(f"  matched: {', '.join(result.score.matched) or 'none'}")
            lines.append(f"  missed: {', '.join(result.score.missed) or 'none'}")
            for item_id in result.score.missed:
                item = expected[item_id]
                severity = item["severity"]
                if "min_severity" in item:
                    severity = f"{item['min_severity']} or above"
                if "owner_reason" in item:
                    severity = f"{severity} with owner_reason {item['owner_reason']}"
                lines.append(f"    {item_id}: expected {severity} at {item['file']}:{item['line']} ({item['scope']})")
                if item["sites"]:
                    lines.append(f"      sites: {', '.join(item['sites'])}")
                lines.append(f"      probe: {item['probe']}")
                lines.append(f"      reference fix: {item.get('reference_fix', 'none')}")
            lines.append(f"  violations: {', '.join(result.score.violations) or 'none'}")
            for item_id in result.score.violations:
                limit = forbidden[item_id]
                cap = "not be reported" if limit["max_severity"] == "none" else f"be at most {limit['max_severity']}"
                where = f"{limit['file']}:{limit['line']}" if "line" in limit else f"{limit['file']} (any line)"
                lines.append(f"    {item_id}: {where} may {cap}")
            lines.append(f"  extras (findings that match no key item): {result.score.extras}")

        # What the validator said, so a miss can be told from a finding the scorer failed to match.
        findings = result.block.get("findings") if result.block else None
        if isinstance(findings, list):
            lines.append(f"  reported findings ({len(findings)}):")
            lines += [f"    {describe_finding(finding)}" for finding in findings]
        else:
            lines.append("  reported findings: none (the run was not scored)")
        if result.tree_change:
            changed = result.tree_change.get("paths") or result.tree_change.get("changed") or []
            names = ", ".join(map(str, changed)) if isinstance(changed, list) else str(changed)
            lines.append(f"  tree: changed ({result.tree_change.get('status')}): {names or 'no paths reported'}")
        if result.error:
            lines.append(f"  error: {result.error}")
    return "\n".join(lines)


def save_run(result: RunResult, requested_model: str, output_dir: Path) -> Path:
    """Write one run's findings block, score and full result text as JSON.

    Args:
        result: The run to save.
        requested_model: The model name or alias the run asked for.
        output_dir: The directory to write into; it is created when missing.

    Returns:
        The path written: ``<fixture>-run<N>.json``.

    Raises:
        OSError: When the directory or the file cannot be written.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    score = result.score
    record = {
        "fixture": result.fixture,
        "run": result.run,
        "requested_model": requested_model,
        "models": result.session.models if result.session else {},
        "cost_usd": result.session.cost_usd if result.session else None,
        "turns": result.session.turns if result.session else None,
        "tree_untouched": result.tree_untouched,
        "tree_change": result.tree_change,
        "error": result.error,
        "score": {
            "matched": score.matched,
            "missed": score.missed,
            "violations": score.violations,
            "extras": score.extras,
        }
        if score
        else None,
        "findings_block": result.block,
        "result": result.session.result if result.session else None,
    }
    path = output_dir / f"{result.fixture}-run{result.run}.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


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
    parser.add_argument(
        "-m", "--min-pass", type=int, help="good runs a fixture needs (default 2, or 1 when --runs is 1)"
    )
    parser.add_argument("-t", "--timeout", type=int, default=900, help="seconds allowed per claude call (default 900)")
    parser.add_argument("-d", "--dry-run", action="store_true", help="print the plan and call no model")
    parser.add_argument("-c", "--claude", default="claude", help="the claude executable (default: claude)")
    parser.add_argument(
        "-M",
        "--model",
        type=refuse_fable,
        default="opus",
        help="model name or alias passed to each claude call; the report prints the model ids each session "
        "says it used (default: opus; a Fable model is refused)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        help="also save each run's findings block, score and full result text here as <fixture>-run<N>.json",
    )
    return parser


def print_plan(fixtures: Sequence[str], args: argparse.Namespace) -> None:
    """Print what a real run would do.

    Args:
        fixtures: The fixtures a real run would cover.
        args: The parsed options.

    Returns:
        None; the plan goes to stdout.
    """
    print("Dry run: no model is called.")
    print(f"claude: {args.claude}; selecting the validator with --agent {AGENT}")
    print(f"model: {args.model}")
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
    if args.min_pass is None:
        args.min_pass = min(2, max(args.runs, 1))
    if args.runs < 1 or args.timeout < 1 or not 1 <= args.min_pass <= args.runs:
        parser.error("--runs and --timeout must be at least 1, and --min-pass must be between 1 and --runs")
    fixtures = [args.fixture] if args.fixture else discover_fixtures()

    try:
        has_agent_option = supports_agent_option(args.claude)
    except EvalError as problem:
        if not args.dry_run:
            print(f"validator-eval: {problem}", file=sys.stderr)
            return EXIT_SETUP
        has_agent_option = True
    if not has_agent_option:
        print(
            f"validator-eval: {args.claude} --help lists no --agent option; "
            f"the eval selects {AGENT} with --agent and has no other path",
            file=sys.stderr,
        )
        return EXIT_SETUP

    if args.dry_run:
        print_plan(fixtures, args)
        return EXIT_OK

    results: list[RunResult] = []
    try:
        for fixture in fixtures:
            for run in range(1, args.runs + 1):
                print(f"validator-eval: {fixture} run {run} of {args.runs}", file=sys.stderr, flush=True)
                results.append(run_once(fixture, run, args.claude, args.timeout, model=args.model))
    except (EvalError, fixture_repo.FixtureError) as problem:
        print(f"validator-eval: {problem}", file=sys.stderr)
        return EXIT_SETUP

    print(f"requested model: {args.model}")
    print(format_table(results))
    print(format_details(results, args.model))
    if args.output_dir:
        print()
        for result in results:
            print(f"saved: {save_run(result, args.model, args.output_dir)}")
    print()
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
