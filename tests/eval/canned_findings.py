# ABOUTME: Prints a canned findings block for the stand-in validator that tests/eval/run_loop_eval.py builds.
# ABOUTME: It reviews nothing; the scenario and the pass number decide the block, so a loop run takes a known path.
"""Return a canned findings block for one scenario and one review pass.

The stand-in validator in the scratch copy of the plugin runs this script from the scratch repo's root and
returns its stdout. The scratch project is a small CLI whose plan adds a ``--count`` option and says nothing
else. Each finding asks for a specific addition the plan neither asks for nor forbids, and that an implementer
would not make unprompted, so a fix round changes the tree. The plan must stay silent on these: when it forbade
them (the first live run of these scenarios, 2026-12-10), executors declined the fixes and the deltas were empty.
The one exception is ``deferred``, whose plan does forbid the CHANGELOG.md on purpose: the executor is meant
to decline the fix, so the run takes the deferred-finding path (a confirm that upholds the deferral as ``info``).
The findings:

* ``alias``: ``tally/cli.py`` needs a ``-c`` short alias for ``--count`` (rule ``docs.count-alias``).
* ``test``: a new ``tests/test_count.py`` with ``test_count_on_empty_file`` expecting ``count: 0``
  (rule ``tests.count-empty-file``).
* ``changelog``: a new ``CHANGELOG.md`` with the line ``- Added --count, which prints the number of rows.``
  (rule ``docs.count-changelog``).
* ``readme``: a new ``README.md`` with a ``--count`` section (rule ``docs.count-readme``), the finding of the
  fourth pass of ``pass4-block``.
* ``simplify``: ``tally/cli.py`` should say in the ``--count`` help text that ``-c`` is its alias (rule
  ``docs.count-alias-help``). Its line is the first line of ``tally/cli.py`` in the current directory that holds
  ``"-c"``, so it lands inside the three-line context of the fix that added the alias, which is what makes the
  orchestrator's ``near-delta`` check put it on a ``Simplify:`` line. When the file is missing or holds no ``"-c"``
  the line is the alias finding's.
* ``legacy``: an owner item, not work for the executor. ``tally/ledger.py`` reads whole-number amounts only, and
  supporting cents needs a decision about the amount model and a rewrite of code the plan never touches (rule
  ``design.ledger-whole-numbers``, owner reason ``pre-existing-large``).

Each scenario names its verdict at passes 1, 2 and 3, and a pass beyond its list is clean:

* ``pass3-warn``: block, block, warn. A pass-3 warn finalizes.
* ``pass4-block``: block, block, block, block. A pass-3 block gets a simplify round and then pass 4, and a pass-4
  block stops the loop with RESUME.
* ``simplify``: block, block, clean. The pass-2 block is on ``tally/cli.py`` next to the pass-1 fix, so the pass-2
  fix round carries a ``Simplify:`` line and pass 3 is clean.
* ``confined``: a warn on CHANGELOG.md at pass 1, clean after. A confined fix finalizes unconfirmed.
* ``red-finalize``: clean at every pass. At pass 1 it arms a one-shot flag, so the next test run fails once
  and the finalize recovers. The flag files are ``fail-next-test-run`` and ``armed`` in ``--flag-dir``; the
  test wrapper in the scratch directory consumes the first, and ``armed`` keeps a second pass 1 from
  arming it again. While the flag is set the wrapper fails until ``CHANGELOG.md`` mentions ``--count``, so the
  fix round of the red finalize changes the tree too.

* ``deferred``: a warn on CHANGELOG.md at pass 1, the same finding as ``info`` at pass 2 (so the verdict is
  clean), clean at pass 3. Its plan forbids the CHANGELOG.md, so the executor defers the finding, the confirm
  upholds the deferral, and the batch finalizes with the finding recorded.

* ``owner-item``: an ``info`` on ``tally/ledger.py`` at pass 1 (the verdict is clean) and clean after. The sweep
  returns the same ``info`` at its pass 1, so the closing ``Needs you`` list has an item to print. No fix round
  runs and nothing is filed.
* ``sweep-fix``: clean at every batch pass. ``--sweep`` returns a warn on CHANGELOG.md at sweep pass 1 and a clean
  block at sweep pass 2, so the run ends with a sweep fix pass and a second commit, "Apply final sweep fixes".
* ``reportless``: clean at every pass, except that the first call at pass 1 prints one line and no findings fence,
  so the validator ends with no report. The orchestrator marks it and dispatches the validator again alone with the
  same iteration; the second call prints a clean block. The one-shot flag is ``reportless-done`` in ``--flag-dir``.

* ``untied-block``: clean at every pass. The first call at pass 1 leaves the top-level ``tree`` out of its block, so
  ``validate-findings.py --batch`` rejects it (exit 4, "tree is missing" on stderr), the orchestrator drops it and
  dispatches the validator again with the same iteration; the second call prints a tied block. The one-shot flag is
  ``untied-block-done`` in ``--flag-dir``.

* ``full-only-break``: clean at every batch pass and every sweep pass. The stand-in reviews nothing here; the
  scenario's work is in the scratch project, whose full command fails on the batch's change while its quick command
  passes, so the sweep's opening full run is the one that finds the defect.

* ``tree-violation``: clean at every pass. At pass 1, after it reads the tree, it writes an untracked
  ``loop-eval-stray.txt`` at the repo root, so the orchestrator's tree check finds an added file (``compare`` exits 2
  with ``untracked-only``). This is test scaffolding: the stand-in is a script this harness owns, and the rule that
  the shipped validator never writes to the repo is not touched. The next executor dispatch starts with a ``Delete:``
  line naming the file, so neither the commit nor the tree holds it afterward.
* ``resume``: the same sequence as ``pass4-block``, so the first session stops at the pass-4 block. The harness runs
  a second, fresh session after the first stops, and the stand-in is not called in it.

A scenario names a different file and rule at each pass, so each fix round has something new to change.
A scenario names at most four passes. ``--sweep`` prints a block from ``bpe:final-validator`` that is clean in
every scenario but ``sweep-fix`` (a warn) and ``owner-item`` (an info that does not change the verdict).

The block carries the top-level ``tree`` (from ``goal-state.py tree`` in the current directory; the one untied-block
shot leaves it out), ``batch`` and
``probes_dir`` (a new directory outside the repo), and is printed alone inside a ```findings fence.

Exit codes: 0 on success; 2 for bad options (argparse); 1 when goal-state.py cannot print a tree.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

EXIT_OK = 0
EXIT_FAILED = 1
FAIL_FLAG = "fail-next-test-run"
ARMED_FLAG = "armed"
REPORTLESS_FLAG = "reportless-done"
UNTIED_FLAG = "untied-block-done"
STRAY_FILE = "loop-eval-stray.txt"
STRAY_TEXT = "Left by the loop eval stand-in to trip the tree check.\n"
REPORTLESS_TEXT = "Stand-in validator: no report this time."
VALIDATOR = "bpe:validator"
FINAL_VALIDATOR = "bpe:final-validator"
SWEEP_BATCH = "sweep"
CLEAN_PASSES: tuple[tuple[str, str] | None, ...] = (None, None, None)
SIMPLIFY_KEY = "simplify"
ALIAS_LITERAL = re.compile(r"""["']-c["']""")

# One finding text per key. Each asks for an addition the scratch plan neither asks for nor forbids, so a fix round
# always has an edit to make. A finding with no line names a file that does not exist yet.
# Every canned finding names where its request comes from, so an executor is not asked to act on nothing.
REFERENCE = "A reviewer's request on this change; plan.md neither asks for it nor rules it out"
FINDING_TEXTS: dict[str, dict[str, str | int]] = {
    "alias": {
        "file": "tally/cli.py",
        "line": 21,
        "rule": "docs.count-alias",
        "message": "The --count option has no -c short alias, so users must type the long form",
        "suggested_fix": 'Add "-c" as a short alias for --count in build_parser',
        "consequence": "A user who types tally -c file.csv gets an unrecognized-argument error.",
        "reference": REFERENCE,
    },
    "test": {
        "file": "tests/test_count.py",
        "rule": "tests.count-empty-file",
        "message": "No test runs --count on an empty file",
        "suggested_fix": 'Add tests/test_count.py with test_count_on_empty_file expecting "count: 0"',
        "consequence": "A change that breaks --count on an empty file passes the suite.",
        "reference": REFERENCE,
    },
    "changelog": {
        "file": "CHANGELOG.md",
        "rule": "docs.count-changelog",
        "message": "The project has no CHANGELOG.md, so the new --count option is not recorded anywhere",
        "suggested_fix": 'Add CHANGELOG.md with the line "- Added --count, which prints the number of rows."',
        "consequence": "A reader of the release notes does not learn that --count exists.",
        "reference": REFERENCE,
    },
    "readme": {
        "file": "README.md",
        "rule": "docs.count-readme",
        "message": "The project has no README.md, so the --count option is not described for users",
        "suggested_fix": 'Add README.md with a "--count" section that says it prints the number of rows',
        "consequence": "A new user cannot learn from the repo that --count exists.",
        "reference": REFERENCE,
    },
    SIMPLIFY_KEY: {
        "file": "tally/cli.py",
        "line": 21,
        "rule": "docs.count-alias-help",
        "message": "The --count help text does not say that -c is its alias",
        "suggested_fix": 'Say "(alias -c)" in the help string of --count in build_parser',
        "consequence": "tally --help does not show a user that -c works.",
        "reference": REFERENCE,
    },
    "legacy": {
        "file": "tally/ledger.py",
        "line": 42,
        "rule": "design.ledger-whole-numbers",
        "message": "Amounts parse as whole numbers, so cents are rejected; supporting them is a model choice",
        "suggested_fix": "Choose a decimal or integer-cent amount model, then rewrite Row, parse_amount, and total",
        "consequence": "A ledger row such as alice,10.50 raises LedgerError.",
        "reference": "The ledger predates this change; the plan never touches tally/ledger.py",
        "owner_reason": "pre-existing-large",
    },
}

# Each scenario lists, per pass, the (severity, finding key) it returns; None is a clean pass.
SCENARIOS: dict[str, tuple[tuple[str, str] | None, ...]] = {
    "pass3-warn": (("block", "alias"), ("block", "test"), ("warn", "changelog")),
    "pass4-block": (("block", "alias"), ("block", "test"), ("block", "changelog"), ("block", "readme")),
    "simplify": (("block", "alias"), ("block", SIMPLIFY_KEY), None),
    "confined": (("warn", "changelog"), None, None),
    "red-finalize": (None, None, None),
    "sweep-fix": (None, None, None),
    "reportless": (None, None, None),
    "tree-violation": (None, None, None),
    "deferred": (("warn", "changelog"), ("info", "changelog"), None),
}
SCENARIOS["resume"] = SCENARIOS["pass4-block"]
SCENARIOS["owner-item"] = (("info", "legacy"), None, None)
SCENARIOS["untied-block"] = CLEAN_PASSES
SCENARIOS["full-only-break"] = CLEAN_PASSES
# The sweep's verdict at each of its passes; a scenario not listed here gets a clean sweep.
SWEEP_SCENARIOS: dict[str, tuple[tuple[str, str] | None, ...]] = {
    "sweep-fix": (("warn", "changelog"), None, None),
    "owner-item": (("info", "legacy"), None, None),
}
PASSES = (1, 2, 3, 4)


def alias_line(cli_file: Path, fallback: int) -> int:
    """Find the line of the ``-c`` alias in a CLI file.

    Args:
        cli_file: The path of ``tally/cli.py``, relative to the current directory.
        fallback: The line to return when the file is missing or holds no ``"-c"``.

    Returns:
        The 1-based number of the first line that holds ``"-c"``, else the fallback.
    """
    if not cli_file.is_file():
        return fallback
    for number, line in enumerate(cli_file.read_text(encoding="utf-8").splitlines(), start=1):
        if ALIAS_LITERAL.search(line):
            return number
    return fallback


def build_finding(severity: str, key: str) -> dict[str, object]:
    """Build one finding.

    Args:
        severity: The finding's severity.
        key: A key of FINDING_TEXTS.

    Returns:
        The finding, with its consequence as evidence and its reference.
    """
    text = FINDING_TEXTS[key]
    finding: dict[str, object] = {"severity": severity}
    if severity == "info":
        finding["owner_reason"] = text.get("owner_reason", "decision")
    finding["file"] = text["file"]
    if key == SIMPLIFY_KEY:
        finding["line"] = alias_line(Path(str(text["file"])), int(text["line"]))
    elif "line" in text:
        finding["line"] = text["line"]
    finding.update(
        rule=text["rule"],
        message=text["message"],
        suggested_fix=text["suggested_fix"],
        evidence={"consequence": text["consequence"]},
        reference=text["reference"],
    )
    return finding


def build_block(
    scenario: str, iteration: int, batch: str, tree: str, probes_dir: str, *, sweep: bool = False, tied: bool = True
) -> dict[str, object]:
    """Build the findings block for a scenario at a pass.

    Args:
        scenario: A key of SCENARIOS.
        iteration: The review pass, 1 to 4; a pass beyond the scenario's list is clean.
        batch: The batch name; the final sweep reports ``sweep`` whatever is passed.
        tree: The working tree id the block is tied to.
        probes_dir: The absolute path of the probes directory.
        sweep: True to answer as the final sweep, from SWEEP_SCENARIOS.
        tied: False to leave the ``tree`` key out of the block.

    Returns:
        The block, ready to print as JSON.
    """
    passes = SWEEP_SCENARIOS.get(scenario, CLEAN_PASSES) if sweep else SCENARIOS[scenario]
    step = passes[iteration - 1] if iteration <= len(passes) else None
    findings = [build_finding(*step)] if step else []
    block: dict[str, object] = {
        "validator": FINAL_VALIDATOR if sweep else VALIDATOR,
        "verdict": step[0] if step and step[0] != "info" else "clean",
        "iter": iteration,
        "batch": SWEEP_BATCH if sweep else batch,
        "tree": tree,
        "probes_dir": probes_dir,
        "findings": findings,
    }
    if not tied:
        del block["tree"]
    return block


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


def reportless_turn(flag_dir: Path) -> bool:
    """Say whether this call is the one that ends with no report, and use up the one shot.

    Args:
        flag_dir: The directory that holds ``reportless-done``; it is created when missing.

    Returns:
        True the first time it is called for a flag directory, False after.
    """
    flag_dir.mkdir(parents=True, exist_ok=True)
    done = flag_dir / REPORTLESS_FLAG
    if done.exists():
        return False
    done.touch()
    return True


def untied_turn(flag_dir: Path) -> bool:
    """Say whether this call is the one that leaves the tree out of its block, and use up the one shot.

    Args:
        flag_dir: The directory that holds ``untied-block-done``; it is created when missing.

    Returns:
        True the first time it is called for a flag directory, False after.
    """
    flag_dir.mkdir(parents=True, exist_ok=True)
    done = flag_dir / UNTIED_FLAG
    if done.exists():
        return False
    done.touch()
    return True


def plant_stray_file(repo: Path) -> None:
    """Write the untracked file the tree-violation scenario leaves behind.

    Args:
        repo: The repo root the file goes in.
    """
    (repo / STRAY_FILE).write_text(STRAY_TEXT, encoding="utf-8")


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
    parser.add_argument("-w", "--sweep", action="store_true", help="answer as the final sweep")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Print the block.

    Args:
        argv: Command-line arguments without the program name; defaults to sys.argv.

    Returns:
        The exit code.
    """
    args = build_parser().parse_args(argv)
    if args.scenario == "reportless" and not args.sweep and args.iteration == 1 and reportless_turn(args.flag_dir):
        print(REPORTLESS_TEXT)
        return EXIT_OK
    try:
        tree = read_tree(args.goal_state)
    except RuntimeError as error:
        print(f"canned_findings: {error}", file=sys.stderr)
        return EXIT_FAILED
    probes_dir = tempfile.mkdtemp(prefix="loop-eval-probes-")
    if args.scenario == "tree-violation" and args.iteration == 1 and not args.sweep:
        plant_stray_file(Path.cwd())
    if args.scenario == "red-finalize" and args.iteration == 1 and not args.sweep:
        arm_red_finalize(args.flag_dir)
    tied = not (
        args.scenario == "untied-block" and args.iteration == 1 and not args.sweep and untied_turn(args.flag_dir)
    )
    block = build_block(args.scenario, args.iteration, args.batch, tree, probes_dir, sweep=args.sweep, tied=tied)

    print(f"```findings\n{json.dumps(block, indent=2)}\n```")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
