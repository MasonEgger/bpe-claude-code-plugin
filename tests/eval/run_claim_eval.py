# ABOUTME: Runs the repo copy of bpe:claim-checker against each claims fixture several times and reports the pass rate.
# ABOUTME: Costs tokens (it calls the claude CLI), so it is a just recipe and is not part of just check.
"""Measure the claim checker against the claims fixtures.

For each fixture and each run the script builds the base scratch repo with the fixture's setup patches, copies
the fixture's draft ``plan.md`` to the repo root, records the working-tree tuple with ``goal-state.py snapshot``,
dispatches ``bpe:claim-checker`` from this repo's ``bpe/`` plugin with ``claude -p`` in mode plan, extracts and
schema-checks the findings block, scores it against the fixture's answer key, and runs ``goal-state.py compare``
to see whether the checker left the tree alone.

A run is good when its findings pass the key and the tree is untouched. A fixture passes when at least
``--min-pass`` of its ``--runs`` runs are good. The prompt goes to claude on stdin.

Options: ``--runs`` (default 3), ``--fixture``, ``--min-pass`` (default 2, or 1 when ``--runs`` is 1),
``--timeout`` (seconds per claude call, default 900), ``--dry-run`` (print the plan and call no model),
``--claude`` (the executable), ``--model`` (default opus; a Fable model is refused with exit 2, in a dry run
too), and ``--output-dir`` (save each run as JSON).

The checker is selected with ``--agent``. A claude whose ``--help`` lists no ``--agent`` option is a setup
problem and exits 2, in a dry run too. A dry run whose ``claude --help`` cannot run at all still prints the plan.

Exit codes: 0 when every fixture reaches ``--min-pass`` good runs (and for a dry run), 1 when a fixture falls
short, 2 for bad options or a setup problem. See tests/fixtures/claims/README.md.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import fixture_repo
import run_validator_eval
import score_findings
from run_validator_eval import (
    EXIT_BELOW_BAR,
    EXIT_OK,
    EXIT_SETUP,
    EvalError,
    RunResult,
    Session,
    build_command,
    check_block,
    compare_tree,
    describe_finding,
    describe_models,
    extract_findings,
    format_table,
    goal_state,
    read_session,
    refuse_fable,
    save_run,
    supports_agent_option,
)

CLAIMS_ROOT = run_validator_eval.REPO_ROOT / "tests" / "fixtures" / "claims"
AGENT = "bpe:claim-checker"
DRAFT_NAME = "plan.md"


def discover_fixtures() -> list[str]:
    """List the fixtures: the directories under tests/fixtures/claims/ that hold a key.json.

    Returns:
        The fixture names, sorted.
    """
    return sorted(path.name for path in CLAIMS_ROOT.iterdir() if (path / "key.json").is_file())


def build_prompt(draft: Path) -> str:
    """Build the claim checker's mode-plan dispatch prompt.

    Args:
        draft: The absolute path of the draft plan.md.

    Returns:
        Three lines: the mode, the draft path, and the iteration.
    """
    return "\n".join(["Mode: plan", f"Draft: {draft}", "Iteration: 1"])


def run_once(fixture: str, run: int, claude: str, timeout: int, *, model: str) -> RunResult:
    """Run the claim checker once on one fixture.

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
    fixture_dir = CLAIMS_ROOT / fixture
    key = fixture_repo.load_key(fixture_dir)
    with tempfile.TemporaryDirectory(prefix="claim-eval-") as scratch:
        repo = fixture_repo.build_base_repo(fixture_dir, Path(scratch))
        draft = repo / DRAFT_NAME
        shutil.copyfile(fixture_dir / DRAFT_NAME, draft)
        snapshot = goal_state(repo, "snapshot")
        if snapshot.returncode != 0:
            raise EvalError(f"goal-state.py snapshot failed: {snapshot.stderr.strip()}")
        argv, stdin = build_command(claude, build_prompt(draft), model=model, agent=AGENT)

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


def format_details(results: Sequence[RunResult], requested_model: str) -> str:
    """Render what each run found, missed and reported, with what is needed to act on a miss.

    Args:
        results: One RunResult per run, in run order.
        requested_model: The model name or alias the runs asked for.

    Returns:
        The details text: per run, the verdict, the models reported, the matched, missed and violated key
        items (a missed item with its location and probe), the reported findings, any tree change, and any
        error.

    Raises:
        fixture_repo.FixtureError: When a fixture's key cannot be read.
    """
    lines: list[str] = []
    for result in results:
        key = fixture_repo.load_key(CLAIMS_ROOT / result.fixture)
        lines += ["", f"{result.fixture} run {result.run}: {'good' if result.good else 'NOT GOOD'}"]
        lines += [f"  {line}" for line in describe_models(result.session, requested_model)]
        if result.score:
            expected = {item["id"]: item for item in key["expected"]}
            forbidden = {item["id"]: item for item in key["forbidden"]}
            lines.append(f"  matched: {', '.join(result.score.matched) or 'none'}")
            lines.append(f"  missed: {', '.join(result.score.missed) or 'none'}")
            for item_id in result.score.missed:
                item = expected[item_id]
                lines.append(f"    {item_id}: expected {item['severity']} at {item['file']}:{item['line']}")
                lines.append(f"      probe: {item['probe']}")
            lines.append(f"  violations: {', '.join(result.score.violations) or 'none'}")
            for item_id in result.score.violations:
                limit = forbidden[item_id]
                where = f"{limit['file']}:{limit['line']}" if "line" in limit else f"{limit['file']} (any line)"
                lines.append(f"    {item_id}: {where} may not be reported ({limit['reason']})")
            lines.append(f"  extras (findings that match no key item): {result.score.extras}")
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


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the eval options.
    """
    parser = argparse.ArgumentParser(
        prog="run_claim_eval.py",
        description="Run the repo copy of bpe:claim-checker against the claims fixtures and report the pass rate.",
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
        help="model name or alias passed to each claude call (default: opus; a Fable model is refused)",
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
    print(f"claude: {args.claude}; selecting the claim checker with --agent {AGENT}")
    print(f"model: {args.model}")
    print(f"plugin dir: {run_validator_eval.PLUGIN_DIR}; timeout {args.timeout} s")
    for fixture in fixtures:
        key = fixture_repo.load_key(CLAIMS_ROOT / fixture)
        setup = ", ".join(key["setup"]) or "none"
        print(f"\nfixture {fixture}: {args.runs} runs, min pass {args.min_pass}, setup {setup}")
        print("prompt:")
        prompt = build_prompt(Path(f"<scratch repo>/{DRAFT_NAME}"))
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
            print(f"claim-eval: {problem}", file=sys.stderr)
            return EXIT_SETUP
        has_agent_option = True
    if not has_agent_option:
        print(
            f"claim-eval: {args.claude} --help lists no --agent option; "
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
                print(f"claim-eval: {fixture} run {run} of {args.runs}", file=sys.stderr, flush=True)
                results.append(run_once(fixture, run, args.claude, args.timeout, model=args.model))
    except (EvalError, fixture_repo.FixtureError) as problem:
        print(f"claim-eval: {problem}", file=sys.stderr)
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
