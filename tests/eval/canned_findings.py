# ABOUTME: Prints a canned findings block for the stand-in validator that tests/eval/run_loop_eval.py builds.
# ABOUTME: It reviews nothing; the scenario and the pass number decide the block, so a loop run takes a known path.
"""Return a canned findings block for one scenario and one review pass.

The stand-in validator in the scratch copy of the plugin runs this script from the scratch repo's root and
returns its stdout. The scratch project is a small CLI whose plan adds a ``--count`` option, so each finding
asks for a small real change to that feature (help text, a README line, a test of the empty file).

Each scenario names its verdict at passes 1, 2 and 3:

* ``pass3-warn``: block, block, warn. A pass-3 warn finalizes.
* ``pass3-block``: block, block, block. A pass-3 block stops the loop with RESUME.
* ``confined``: a warn on README.md at pass 1, clean after. A confined fix finalizes unconfirmed.
* ``red-finalize``: clean at every pass. At pass 1 it arms a one-shot flag, so the next test run fails once
  and the finalize recovers. The flag files are ``fail-next-test-run`` and ``armed`` in ``--flag-dir``; the
  test wrapper in the scratch directory consumes the first, and ``armed`` keeps a second pass 1 from
  arming it again.

A pass-3 scenario names a different file and rule at each pass, so each fix round has something new to change.
``--sweep`` prints a clean block from ``bpe:final-validator`` whatever the scenario, so no sweep fix pass runs.

The block carries the top-level ``tree`` (from ``goal-state.py tree`` in the current directory), ``batch`` and
``probes_dir`` (a new directory outside the repo), and is printed alone inside a ```findings fence.

Exit codes: 0 on success; 2 for bad options (argparse); 1 when goal-state.py cannot print a tree.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

EXIT_OK = 0
EXIT_FAILED = 1
FAIL_FLAG = "fail-next-test-run"
ARMED_FLAG = "armed"
VALIDATOR = "bpe:validator"
FINAL_VALIDATOR = "bpe:final-validator"
SWEEP_BATCH = "sweep"

# One finding text per file, each a small real change to the --count feature.
FINDING_TEXTS: dict[str, dict[str, str | int]] = {
    "help": {
        "file": "tally/cli.py",
        "line": 21,
        "rule": "docs.count-help",
        "message": "The --count option has no help text, so tally --help does not say what it counts",
        "suggested_fix": 'Add help="print the number of rows" to the --count argument',
        "consequence": "A user who runs tally --help sees --count with no description.",
    },
    "test": {
        "file": "tests/test_tally.py",
        "line": 45,
        "rule": "tests.count-empty-file",
        "message": "No test runs --count on an empty file",
        "suggested_fix": "Add a test that expects an empty file to print count: 0",
        "consequence": "A change that breaks --count on an empty file passes the suite.",
    },
    "readme": {
        "file": "README.md",
        "line": 5,
        "rule": "docs.count-readme",
        "message": "README still says tally takes no options and does not mention --count",
        "suggested_fix": "Document --count in the Usage line of README.md",
        "consequence": "A reader of the README does not learn that --count exists.",
    },
}

# Each scenario lists, per pass, the (severity, finding key) it returns; None is a clean pass.
SCENARIOS: dict[str, tuple[tuple[str, str] | None, ...]] = {
    "pass3-warn": (("block", "help"), ("block", "test"), ("warn", "readme")),
    "pass3-block": (("block", "help"), ("block", "test"), ("block", "readme")),
    "confined": (("warn", "readme"), None, None),
    "red-finalize": (None, None, None),
}
PASSES = (1, 2, 3)


def build_finding(severity: str, key: str) -> dict[str, object]:
    """Build one finding.

    Args:
        severity: The finding's severity.
        key: A key of FINDING_TEXTS.

    Returns:
        The finding, with its consequence as evidence.
    """
    text = FINDING_TEXTS[key]
    return {
        "severity": severity,
        "file": text["file"],
        "line": text["line"],
        "rule": text["rule"],
        "message": text["message"],
        "suggested_fix": text["suggested_fix"],
        "evidence": {"consequence": text["consequence"]},
    }


def build_block(scenario: str, iteration: int, batch: str, tree: str, probes_dir: str) -> dict[str, object]:
    """Build the findings block for a scenario at a pass.

    Args:
        scenario: A key of SCENARIOS.
        iteration: The review pass, 1 to 3.
        batch: The batch name.
        tree: The working tree id the block is tied to.
        probes_dir: The absolute path of the probes directory.

    Returns:
        The block, ready to print as JSON.
    """
    step = SCENARIOS[scenario][iteration - 1]
    findings = [build_finding(*step)] if step else []
    return {
        "validator": VALIDATOR,
        "verdict": step[0] if step else "clean",
        "iter": iteration,
        "batch": batch,
        "tree": tree,
        "probes_dir": probes_dir,
        "findings": findings,
    }


def build_sweep_block(iteration: int, tree: str, probes_dir: str) -> dict[str, object]:
    """Build the clean block the final sweep gets in every scenario.

    Args:
        iteration: The sweep pass.
        tree: The working tree id the block is tied to.
        probes_dir: The absolute path of the probes directory.

    Returns:
        The block, ready to print as JSON.
    """
    return {
        "validator": FINAL_VALIDATOR,
        "verdict": "clean",
        "iter": iteration,
        "batch": SWEEP_BATCH,
        "tree": tree,
        "probes_dir": probes_dir,
        "findings": [],
    }


def arm_red_finalize(flag_dir: Path) -> None:
    """Arm the one-shot test failure, once per flag directory.

    Args:
        flag_dir: The directory the test wrapper reads; it is created when missing.
    """
    flag_dir.mkdir(parents=True, exist_ok=True)
    armed = flag_dir / ARMED_FLAG
    if armed.exists():
        return
    armed.touch()
    (flag_dir / FAIL_FLAG).touch()


def read_tree(goal_state: Path) -> str:
    """Print the working tree id with the copy's goal-state.py, run in the current directory.

    Args:
        goal_state: The path of goal-state.py.

    Returns:
        The tree id.

    Raises:
        RuntimeError: When goal-state.py exits non-zero.
    """
    result = subprocess.run([sys.executable, str(goal_state), "tree"], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"goal-state.py tree failed: {result.stderr.strip()}")
    return result.stdout.strip()


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the script's options.
    """
    parser = argparse.ArgumentParser(description="Print a canned findings block for the loop eval stand-in.")
    parser.add_argument("-s", "--scenario", choices=sorted(SCENARIOS), required=True, help="the scenario to play")
    parser.add_argument("-i", "--iter", type=int, choices=PASSES, default=1, dest="iteration", help="the review pass")
    parser.add_argument("-b", "--batch", default="count", help="the batch name the block reports")
    parser.add_argument("-g", "--goal-state", type=Path, required=True, help="the copy's goal-state.py")
    parser.add_argument("-f", "--flag-dir", type=Path, required=True, help="the directory of the red-finalize flags")
    parser.add_argument("-w", "--sweep", action="store_true", help="answer as the final sweep, with a clean block")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Print the block.

    Args:
        argv: Command-line arguments without the program name; defaults to sys.argv.

    Returns:
        The exit code.
    """
    args = build_parser().parse_args(argv)
    try:
        tree = read_tree(args.goal_state)
    except RuntimeError as error:
        print(f"canned_findings: {error}", file=sys.stderr)
        return EXIT_FAILED
    probes_dir = tempfile.mkdtemp(prefix="loop-eval-probes-")

    if args.sweep:
        block = build_sweep_block(args.iteration, tree, probes_dir)
    else:
        if args.scenario == "red-finalize" and args.iteration == 1:
            arm_red_finalize(args.flag_dir)
        block = build_block(args.scenario, args.iteration, args.batch, tree, probes_dir)

    print(f"```findings\n{json.dumps(block, indent=2)}\n```")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
