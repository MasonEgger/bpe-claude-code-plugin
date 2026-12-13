#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
# ABOUTME: Checks a step-executor report for its required fields and against the test run goal-state.py recorded.
# ABOUTME: Reads the required fields from step-executor-protocol.md at run time, so a new table row is enforced at once.
"""Validate a step-executor report.

Usage:
    validate-report.py [--state PATH] [--repo PATH] --test-cmd COMMAND [FILE]
    validate-report.py --shape-only [FILE]

The report is read from FILE, or from stdin when FILE is absent or "-".
A surrounding code fence and leading whitespace are ignored.
A report is an Implement-Report, a Fix-Report, a Finalize-Report (named by its
first line), or a Failure block (a block with a Failure: field). Anything else,
the bundled flow's report included, is not a report and fails.

The required fields are the first-column entries of the tables under
"### Implement-Report", "### Fix-Report", "### Finalize-Report", and
"### Failure (any mode)" in ../references/step-executor-protocol.md, read at
run time. A field must appear once and hold a value; a value may continue on the
lines under the field line (TodoDelta does).

Shape checks, every report:
    Known-defects must read none on a report with a Ready: line.
    Self-check entries read "<command> -> <exit>", separated by semicolons, and every exit is 0.
    Tests reads "<command> -> <exit> (<result>)", parsed on its last arrow.

Comparison with the recorded run, unless --shape-only (a Failure block is never compared):
    The newest test_runs record in the state file (default <git-dir>/bpe/goal-state.json,
    written by goal-state.py run-tests) whose command equals --test-cmd must exist,
    and the report's Tests command and exit code must equal it. An Implement-Report
    and a Fix-Report must also match its tree id with the working tree now, so an
    edit made after the recorded run fails. A Finalize-Report is compared on
    command and exit code only, since the commit and the session summary change the tree.

Every problem is printed on stderr, one per line.

Exit codes: 0 (the report passes), 1 (the report has problems), 2 (the script was misused or could not run:
no --test-cmd without --shape-only, an unreadable file, or a state file that is not JSON).
"""

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_USAGE = 2
PROTOCOL_PATH = Path(__file__).resolve().parent.parent / "references" / "step-executor-protocol.md"
GOAL_STATE_PATH = Path(__file__).resolve().parent / "goal-state.py"
HEADINGS = {
    "implement": "### Implement-Report",
    "fix": "### Fix-Report",
    "finalize": "### Finalize-Report",
    "failure": "### Failure (any mode)",
}
HEADERS = {"Implement-Report:": "implement", "Fix-Report:": "fix", "Finalize-Report:": "finalize"}
TREE_COMPARED = frozenset({"implement", "fix"})
FIELD_TOKEN = re.compile(r"`([A-Za-z][A-Za-z-]*:)`")
FENCE = re.compile(r"```[A-Za-z]*\n(.*?)\n?```", re.DOTALL)
SELF_CHECK_ENTRY = re.compile(r"\s*(.+?) → (\d+)\s*(?:;|$)", re.DOTALL)
RECORD_HINT = 'run the tests with: python3 goal-state.py run-tests -- "<command>"'


class ReportUsageError(Exception):
    """A failure that is the caller's, reported on stderr with exit code 2."""


def report_fields(kind: str) -> list[str]:
    """Read one report's required fields from the protocol's table.

    Args:
        kind: implement, fix, finalize, or failure.

    Returns:
        The field names with their colons, in table order.

    Raises:
        ReportUsageError: When the protocol or the heading is missing, or the table holds no field.
    """
    try:
        lines = PROTOCOL_PATH.read_text().splitlines()
    except OSError as error:
        raise ReportUsageError(f"cannot read {PROTOCOL_PATH}: {error}") from error
    heading = HEADINGS[kind]
    if heading not in lines:
        raise ReportUsageError(f"{PROTOCOL_PATH} has no {heading!r} heading")
    fields: list[str] = []
    for line in lines[lines.index(heading) + 1 :]:
        if line.startswith("#"):
            break
        if line.startswith("|"):
            first_cell = line.split("|")[1]
            fields.extend(FIELD_TOKEN.findall(first_cell))
    if not fields:
        raise ReportUsageError(f"the table under {heading!r} lists no field")
    return fields


def clean(text: str) -> list[str]:
    """Strip a surrounding code fence and each line's leading whitespace.

    Args:
        text: The raw report.

    Returns:
        The lines, with blank lines at the ends removed.
    """
    fenced = FENCE.search(text)
    body = fenced.group(1) if fenced else text
    return [line.strip() for line in body.strip().splitlines()]


def find_kind(lines: Sequence[str]) -> str | None:
    """Name the kind of report from its first line, or a Failure: field.

    Args:
        lines: The cleaned report lines.

    Returns:
        implement, fix, finalize, failure, or None when the text is no report.
    """
    if lines and lines[0] in HEADERS:
        return HEADERS[lines[0]]
    if any(line.startswith("Failure:") for line in lines):
        return "failure"
    return None


def read_values(kind: str, lines: Sequence[str]) -> tuple[dict[str, str], list[str]]:
    """Collect each field's value, continuation lines included.

    Args:
        kind: The report kind.
        lines: The cleaned report lines.

    Returns:
        The values by field name (colon included), and the problems found: a field that repeats or is missing or empty.
    """
    required = report_fields(kind)
    values: dict[str, list[str]] = {}
    problems: list[str] = []
    current: str | None = None
    body = lines[1:] if kind != "failure" else lines
    for line in body:
        name, separator, rest = line.partition(":")
        field = f"{name}:"
        if separator and field in required and line == line.lstrip() and not name.startswith(" "):
            if field in values:
                problems.append(f"{field} appears more than once")
            values[field] = [rest.strip()]
            current = field
        elif current is not None:
            values[current].append(line)
    joined = {field: "\n".join(part for part in parts if part).strip() for field, parts in values.items()}
    for field in required:
        if field not in joined:
            problems.append(f"{field} is missing")
        elif not joined[field]:
            problems.append(f"{field} is empty")
    return joined, problems


def check_known_defects(values: dict[str, str]) -> list[str]:
    """Require Known-defects to read none on a report that says it is ready.

    Args:
        values: The field values.

    Returns:
        The problems found.
    """
    if "Ready:" in values and values.get("Known-defects:", "none") != "none":
        return [f"Known-defects: reads {values['Known-defects:']!r}; fix or defer each defect so it reads none"]
    return []


def check_self_check(values: dict[str, str]) -> list[str]:
    """Require every Self-check entry to carry an arrow and a zero exit.

    Args:
        values: The field values.

    Returns:
        The problems found.
    """
    text = values.get("Self-check:")
    if not text:
        return []
    problems: list[str] = []
    position = 0
    while position < len(text):
        match = SELF_CHECK_ENTRY.match(text, position)
        if match is None:
            problems.append(f"Self-check: entry {text[position:].strip()!r} has no ' → <exit>' part")
            break
        if match.group(2) != "0":
            problems.append(f"Self-check: {match.group(1)!r} exited {match.group(2)}")
        position = match.end()
    return problems


def parse_tests(values: dict[str, str]) -> tuple[tuple[str, int] | None, list[str]]:
    """Split the Tests line on its last arrow.

    Args:
        values: The field values.

    Returns:
        The (command, exit code), or None, and the problems found.
    """
    text = values.get("Tests:")
    if not text:
        return None, []
    command, arrow, rest = text.rpartition(" → ")
    match = re.match(r"(\d+)(?:\s|$)", rest)
    if not arrow or match is None:
        return None, [f"Tests: {text!r} does not read '<command> → <exit-code> (<result>)'"]
    return (command, int(match.group(1))), []


def load_goal_state() -> ModuleType:
    """Load goal-state.py by path, so both scripts compute a tree id one way.

    Returns:
        The executed module.

    Raises:
        ReportUsageError: When the script cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location("goal_state", GOAL_STATE_PATH)
    if spec is None or spec.loader is None:
        raise ReportUsageError(f"cannot load {GOAL_STATE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def newest_record(state_path: Path, test_cmd: str) -> dict[str, object] | None:
    """Find the newest recorded run of the test command.

    Args:
        state_path: The state file.
        test_cmd: The command to look for.

    Returns:
        The record, or None when there is none.

    Raises:
        ReportUsageError: When the state file is not JSON.
    """
    if not state_path.exists():
        return None
    try:
        state = json.loads(state_path.read_text())
    except json.JSONDecodeError as error:
        raise ReportUsageError(f"{state_path} is not valid JSON: {error}") from error
    runs = state.get("test_runs") if isinstance(state, dict) else None
    if not isinstance(runs, list):
        return None
    matching = [run for run in runs if isinstance(run, dict) and run.get("command") == test_cmd]
    return matching[-1] if matching else None


def check_against_run(
    kind: str, tests: tuple[str, int], record: dict[str, object] | None, test_cmd: str, repo: Path
) -> list[str]:
    """Compare the Tests line, and the tree for implement and fix, with the recorded run.

    Args:
        kind: The report kind.
        tests: The report's (command, exit code).
        record: The newest record of the test command, if any.
        test_cmd: The dispatch's test command.
        repo: The repository whose working tree is compared.

    Returns:
        The problems found.

    Raises:
        ReportUsageError: When the working tree's id cannot be computed.
    """
    if record is None:
        return [f"no recorded run of {test_cmd!r}; {RECORD_HINT}"]
    problems: list[str] = []
    command, exit_code = tests
    if command != record["command"]:
        problems.append(f"Tests: command {command!r} is not the recorded command {record['command']!r}")
    if exit_code != record["exit"]:
        problems.append(f"Tests: exit {exit_code} differs from the recorded exit {record['exit']}")
    if kind in TREE_COMPARED:
        goal_state = load_goal_state()
        try:
            current = goal_state.tree_id(repo)
        except goal_state.GoalStateError as error:
            raise ReportUsageError(str(error)) from error
        if current != record["tree"]:
            problems.append(
                f"the working tree changed after the recorded run (tree {current} vs {record['tree']}); {RECORD_HINT}"
            )
    return problems


def default_state_path(repo: Path) -> Path:
    """Locate the state file goal-state.py writes.

    Args:
        repo: A directory inside the repository.

    Returns:
        The state file path.

    Raises:
        ReportUsageError: When git cannot name the git dir.
    """
    result = subprocess.run(
        ["git", "rev-parse", "--absolute-git-dir"], cwd=repo, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise ReportUsageError(f"cannot find the git dir in {repo}: {result.stderr.strip()}")
    return Path(result.stdout.strip()) / "bpe" / "goal-state.json"


def validate(text: str, *, shape_only: bool, test_cmd: str | None, state: Path | None, repo: Path) -> list[str]:
    """Check one report.

    Args:
        text: The report.
        shape_only: Skip the comparison with the recorded run.
        test_cmd: The dispatch's test command; required unless shape_only.
        state: The state file, or None for the default.
        repo: The repository to compare the working tree of.

    Returns:
        Every problem found; empty when the report passes.

    Raises:
        ReportUsageError: When the checker cannot run.
    """
    lines = clean(text)
    kind = find_kind(lines)
    if kind is None:
        return ["the text is no Implement-Report, Fix-Report, Finalize-Report, or Failure block"]
    values, problems = read_values(kind, lines)
    if kind == "failure":
        return problems
    problems += check_known_defects(values) + check_self_check(values)
    tests, tests_problems = parse_tests(values)
    problems += tests_problems
    if shape_only or tests is None or test_cmd is None:
        return problems
    path = state if state is not None else default_state_path(repo)
    return problems + check_against_run(kind, tests, newest_record(path, test_cmd), test_cmd, repo)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser.

    Returns:
        The parser.
    """
    parser = argparse.ArgumentParser(prog="validate-report.py", description="Validate a step-executor report.")
    parser.add_argument("file", nargs="?", default="-", help="the report (default: stdin)")
    parser.add_argument("--state", type=Path, default=None, help="state file (default: <git-dir>/bpe/goal-state.json)")
    parser.add_argument(
        "--repo", type=Path, default=None, help="repository to compare (default: the current directory)"
    )
    parser.add_argument("--test-cmd", default=None, help="the dispatch's Test: command")
    parser.add_argument("--shape-only", action="store_true", help="check fields only, not the recorded run")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point.

    Args:
        argv: Arguments after the program name; defaults to sys.argv.

    Returns:
        The exit code.
    """
    args = build_parser().parse_args(argv)
    try:
        if not args.shape_only and args.test_cmd is None:
            raise ReportUsageError("--test-cmd is required unless --shape-only is given")
        try:
            text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text()
        except OSError as error:
            raise ReportUsageError(f"cannot read the report: {error}") from error
        repo = args.repo if args.repo is not None else Path.cwd()
        problems = validate(text, shape_only=args.shape_only, test_cmd=args.test_cmd, state=args.state, repo=repo)
    except ReportUsageError as error:
        print(f"validate-report.py: {error}", file=sys.stderr)
        return EXIT_USAGE
    for problem in problems:
        print(f"validate-report.py: {problem}", file=sys.stderr)
    return EXIT_PROBLEMS if problems else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
