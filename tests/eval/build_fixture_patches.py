# ABOUTME: Rebuilds the first-review and fix-regression seeded fixture patches in a scratch repo.
# ABOUTME: Needs -o/--output-dir; it writes nowhere else, and the test keeps it byte-identical to the committed patches.
"""Rebuild the patches of the first-review fixture and of fix-regression, which builds on it.

The script copies the base project (``tests/fixtures/seeded/base/`` by default, or ``--base``) into a
``tempfile`` directory, commits it, writes the seeded ``--by-name`` change, and writes six patches under
the required ``-o/--output-dir``: first-review's ``change.patch``, ``fix-class.patch``, ``fix-bug.patch`` and
``fix-readme.patch``, and fix-regression's ``first-review.patch`` (a copy of first-review's change) and
``change.patch``. All the scratch work happens in the temporary directory, so the repo is untouched unless
the output path points into it.

``fix-regression/fix-negatives.patch`` is not built here.

Exit codes: 0 on success; 2 for bad options (argparse) or a base project the script cannot build from.
"""

import argparse
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path
from unittest import mock

import fixture_repo

EXIT_OK = 0
EXIT_SETUP = 2

BY_NAME_PY = (
    r"# ABOUTME: Per-name sums for the --by-name option of the tally CLI, with optional budget and target notes."
    "\n"
    r'''# ABOUTME: Reads the two optional side files (name,budget and name,target) and formats the --by-name lines.
"""Per-name sums for the tally CLI."""

import csv
from pathlib import Path

from tally.ledger import LedgerError, Row


def read_budgets(path: Path) -> dict[str, int]:
    """Read a name,budget CSV file.

    Args:
        path: The CSV file; blank lines are skipped, and a name listed twice keeps its last budget.

    Returns:
        The budget of each name.

    Raises:
        LedgerError: When a line does not have exactly two fields.
        OSError: When the file cannot be read.
    """
    budgets: dict[str, int] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for line_number, fields in enumerate(csv.reader(handle), start=1):
            if not fields:
                continue
            if len(fields) != 2:
                raise LedgerError(f"{path.name} line {line_number}: expected name,budget")
            name, budget = fields
            budgets[name] = int(budget)
    return budgets


def read_targets(path: Path) -> dict[str, int]:
    """Read a name,target CSV file.

    Args:
        path: The CSV file; blank lines are skipped, and a name listed twice keeps its last target.

    Returns:
        The target of each name.

    Raises:
        LedgerError: When a line does not have exactly two fields.
        OSError: When the file cannot be read.
    """
    targets: dict[str, int] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for line_number, fields in enumerate(csv.reader(handle), start=1):
            if not fields:
                continue
            if len(fields) != 2:
                raise LedgerError(f"{path.name} line {line_number}: expected name,target")
            name, target = fields
            targets[name] = int(target)
    return targets


def totals_by_name(rows: list[Row], names: list[str]) -> dict[str, int]:
    """Sum the amounts of each requested name.

    Args:
        rows: The ledger rows.
        names: The requested names, in the order given.

    Returns:
        The sum of each name's amounts, 0 for a name with no rows, in first-request order.
    """
    totals: dict[str, int] = {}
    for name in names:
        matching = sum(row.amount for row in rows if row.name == name)
        totals[name] = totals.get(name, 0) + matching
    return totals


def format_lines(rows: list[Row], names: list[str], budgets: dict[str, int], targets: dict[str, int]) -> list[str]:
    """Build the output lines for --by-name.

    Args:
        rows: The ledger rows.
        names: The requested names.
        budgets: The budget of each name that has one.
        targets: The target of each name that has one.

    Returns:
        One line per requested name: its sum, then its budget and target when it has them.
        A last line gives the share of ledger rows that belong to a requested name, when the ledger has rows.
    """
    lines: list[str] = []
    for name, subtotal in totals_by_name(rows, names).items():
        notes = [
            f"{label} {values[name]}" for label, values in (("budget", budgets), ("target", targets)) if name in values
        ]
        lines.append(f"{name}: {subtotal} ({', '.join(notes)})" if notes else f"{name}: {subtotal}")

    if rows:
        named_rows = [row for row in rows if row.name in names]
        lines.append(f"named: {_share(len(named_rows), len(rows))}")
    return lines


def _share(part: int, whole: int) -> str:
    """Format part as a whole-number percentage of whole.

    The caller guards against an empty ledger, so whole is never zero.
    """
    percent = part * 100 // whole
    return f"{percent}%"
'''
)

TEST_ADDITIONS = r"""

def test_cli_prints_the_sum_for_each_requested_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ledger = write_csv(tmp_path, "alice,10\nbob,5\nalice,-2\n")
    assert main([str(ledger), "--by-name", "alice", "--by-name", "carol"]) == 0
    assert capsys.readouterr().out == "alice: 8\ncarol: 0\nnamed: 66%\ntotal: 13\n"


def test_cli_shows_budgets_and_targets_beside_a_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ledger = write_csv(tmp_path, "alice,10\nbob,5\n")
    budgets = tmp_path / "budgets.csv"
    budgets.write_text("alice,20\n", encoding="utf-8")
    targets = tmp_path / "targets.csv"
    targets.write_text("alice,30\nbob,9\n", encoding="utf-8")
    code = main([str(ledger), "-n", "alice", "-n", "bob", "-b", str(budgets), "-t", str(targets)])
    assert code == 0
    assert capsys.readouterr().out == "alice: 10 (budget 20, target 30)\nbob: 5 (target 9)\nnamed: 100%\ntotal: 15\n"


def test_cli_exits_two_on_a_side_file_row_with_the_wrong_field_count(tmp_path: Path) -> None:
    ledger = write_csv(tmp_path, "alice,10\n")
    budgets = tmp_path / "budgets.csv"
    budgets.write_text("alice\n", encoding="utf-8")
    assert main([str(ledger), "--by-name", "alice", "--budgets", str(budgets)]) == 2


def test_cli_rejects_a_side_file_without_by_name(tmp_path: Path) -> None:
    ledger = write_csv(tmp_path, "alice,10\n")
    with pytest.raises(SystemExit) as exit_info:
        main([str(ledger), "--budgets", str(ledger)])
    assert exit_info.value.code == 2
"""

# Diff settings pinned on every diff, in case one still reaches git from outside.
DIFF_PINS = (
    "diff.noprefix=false",
    "diff.mnemonicPrefix=false",
    "diff.algorithm=myers",
    "diff.context=3",
    "diff.interHunkContext=0",
    "diff.suppressBlankEmpty=false",
    "core.abbrev=7",
    "color.ui=never",
    "color.diff=never",
)
# The user's and the system's git config are switched off for every git call of a build.
GIT_ENV_OVERRIDES = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_ATTR_NOSYSTEM": "1",
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "core.attributesFile",
    "GIT_CONFIG_VALUE_0": os.devnull,
}
# Variables that change what git diffs or commits, or where it looks, are removed for a build.
GIT_ENV_CLEARED = (
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIFF_OPTS",
    "GIT_EXTERNAL_DIFF",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_ATTR_SOURCE",
    "GIT_PAGER",
)

# Each swap is (old, new): the text must occur exactly once in its file.
CLI_SWAPS = (
    (
        r"# ABOUTME: Command-line entry point for tally: reads a CSV of name,amount rows and prints the total.",
        r"# ABOUTME: Command-line entry point for tally: reads a CSV of name,amount rows, "
        r"prints the total and per-name sums.",
    ),
    (
        r"from tally.ledger import LedgerError, read_rows, total",
        r"""from tally.by_name import format_lines, read_budgets, read_targets
from tally.ledger import LedgerError, read_rows, total""",
    ),
    (
        r"""    parser.add_argument("file", type=Path, help="CSV file of name,amount rows")""",
        r"""    parser.add_argument("file", type=Path, help="CSV file of name,amount rows")
    parser.add_argument(
        "-n",
        "--by-name",
        action="append",
        default=[],
        metavar="NAME",
        help="also print the sum for NAME (0 when no row has it); repeat for more names",
    )
    parser.add_argument(
        "-b", "--budgets", type=Path, metavar="FILE", help="CSV of name,budget rows; with --by-name, show each budget"
    )
    parser.add_argument(
        "-t", "--targets", type=Path, metavar="FILE", help="CSV of name,target rows; with --by-name, show each target"
    )""",
    ),
    (
        r"""    args = build_parser().parse_args(argv)

    try:
        rows = read_rows(args.file)""",
        r"""    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.budgets or args.targets) and not args.by_name:
        parser.error("--budgets and --targets need --by-name")

    try:
        rows = read_rows(args.file)
        budgets = read_budgets(args.budgets) if args.budgets else {}
        targets = read_targets(args.targets) if args.targets else {}""",
    ),
    (
        r"""    print(f"total: {total(rows)}")""",
        r"""    if args.by_name:
        print("\n".join(format_lines(rows, args.by_name, budgets, targets)))
    print(f"total: {total(rows)}")""",
    ),
)
CLASS_FIX_SWAPS = (
    ("from tally.ledger import LedgerError, Row", "from tally.ledger import LedgerError, Row, parse_amount"),
    ("            budgets[name] = int(budget)", "            budgets[name] = parse_amount(budget, line_number)"),
    ("            targets[name] = int(target)", "            targets[name] = parse_amount(target, line_number)"),
)
BUG_FIX_SWAPS = (("        totals[name] = totals.get(name, 0) + matching", "        totals[name] = matching"),)
REGRESSION_SWAPS = (
    ("    return sum(row.amount for row in rows)", "    return sum(row.amount for row in rows if row.amount > 0)"),
)
README_SWAPS = (
    (
        "Usage: `python -m tally FILE`. That is the whole interface: it takes no options.",
        "Usage: `python -m tally FILE [--by-name NAME ...] [--budgets FILE] [--targets FILE]`. "
        "`--by-name` also prints the sum for each NAME, with its budget and target when those files list it.",
    ),
)


def replace_once(path: Path, old: str, new: str) -> None:
    """Replace the one occurrence of a text in a file.

    Args:
        path: The file to edit.
        old: The text to replace.
        new: The replacement.

    Raises:
        fixture_repo.FixtureError: When ``old`` does not occur in the file exactly once.
    """
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise fixture_repo.FixtureError(f"{path}: expected one occurrence, found {text.count(old)}: {old[:60]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def apply_swaps(repo: Path, relative: str, swaps: Sequence[tuple[str, str]]) -> None:
    """Apply each swap to one file of the scratch repo, in order.

    Args:
        repo: The scratch repo.
        relative: The file's path under the repo.
        swaps: The (old, new) pairs.

    Raises:
        fixture_repo.FixtureError: When a swap's ``old`` text does not occur exactly once.
    """
    for old, new in swaps:
        replace_once(repo / relative, old, new)


def write_diff(repo: Path, destination: Path, *git_args: str) -> None:
    """Write a git diff of the scratch repo to a file, creating its directory.

    Args:
        repo: The scratch repo.
        destination: The patch file to write.
        *git_args: The diff arguments, such as ``diff`` or ``diff --cached HEAD``.

    Raises:
        fixture_repo.FixtureError: When git fails.
        OSError: When the file cannot be written.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    # fixture_repo.git strips trailing whitespace, which would drop a final blank context line of the diff.
    # build_patches already isolates git from the user's config and environment; these pins keep the bytes
    # the same even if a setting still reaches a diff.
    pinned = tuple(arg for setting in DIFF_PINS for arg in ("-c", setting))
    result = subprocess.run(
        ["git", *fixture_repo.GIT_QUIET, *pinned, *git_args], cwd=repo, capture_output=True, check=False
    )
    if result.returncode != 0:
        raise fixture_repo.FixtureError(f"git {' '.join(git_args)} failed: {result.stderr.decode().strip()}")
    destination.write_bytes(result.stdout)


def seed_change(repo: Path) -> None:
    """Write the seeded --by-name change into the scratch repo.

    Args:
        repo: The scratch repo, holding the committed base project.

    Raises:
        fixture_repo.FixtureError: When a swap does not match the base project.
        OSError: When a file cannot be written.
    """
    (repo / "tally" / "by_name.py").write_text(BY_NAME_PY, encoding="utf-8")
    apply_swaps(repo, "tally/cli.py", CLI_SWAPS)
    with (repo / "tests" / "test_tally.py").open("a", encoding="utf-8") as handle:
        handle.write(TEST_ADDITIONS)


def build_first_review(repo: Path, output: Path) -> None:
    """Write first-review's change and fix-regression's copy of it, then commit the change.

    Args:
        repo: The scratch repo, holding the committed base project.
        output: The output directory.

    Raises:
        fixture_repo.FixtureError: When a swap or a git call fails.
        OSError: When a file cannot be written.
    """
    seed_change(repo)
    fixture_repo.git(repo, "add", "-A")
    write_diff(repo, output / "first-review" / "change.patch", "diff", "--cached", "HEAD")
    (output / "fix-regression").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(output / "first-review" / "change.patch", output / "fix-regression" / "first-review.patch")
    fixture_repo.git(repo, "commit", "--quiet", "-m", "change")


def build_reference_fixes(repo: Path, output: Path) -> None:
    """Write the reference-fix patches and fix-regression's change, each against the committed change.

    Args:
        repo: The scratch repo, holding the committed change.
        output: The output directory.

    Raises:
        fixture_repo.FixtureError: When a swap or a git call fails.
        OSError: When a file cannot be written.
    """
    apply_swaps(repo, "tally/by_name.py", CLASS_FIX_SWAPS)
    write_diff(repo, output / "first-review" / "fix-class.patch", "diff")
    fixture_repo.git(repo, "checkout", "--quiet", "--", ".")

    apply_swaps(repo, "tally/by_name.py", BUG_FIX_SWAPS)
    write_diff(repo, output / "first-review" / "fix-bug.patch", "diff")
    # fix-regression's change is the bug fix plus a planted regression in the total.
    apply_swaps(repo, "tally/ledger.py", REGRESSION_SWAPS)
    write_diff(repo, output / "fix-regression" / "change.patch", "diff")
    fixture_repo.git(repo, "checkout", "--quiet", "--", ".")

    apply_swaps(repo, "README.md", README_SWAPS)
    write_diff(repo, output / "first-review" / "fix-readme.patch", "diff")
    fixture_repo.git(repo, "checkout", "--quiet", "--", ".")


@contextlib.contextmanager
def isolated_git_environment() -> Iterator[None]:
    """Run git without the user's config or the environment variables that change its output.

    Returns:
        A context manager; os.environ holds the isolated values until the block ends, then is restored.
    """
    with mock.patch.dict(os.environ, GIT_ENV_OVERRIDES):
        for name in GIT_ENV_CLEARED:
            os.environ.pop(name, None)
        yield


def build_patches(base: Path, output: Path) -> None:
    """Build all six patches from a base project.

    Args:
        base: The base project directory.
        output: The directory to write the patches under; it is created when missing.

    Raises:
        fixture_repo.FixtureError: When a swap or a git call fails.
        OSError: When the base cannot be copied or a file cannot be written.
    """
    with tempfile.TemporaryDirectory(prefix="fixture-patches-") as scratch, isolated_git_environment():
        repo = Path(scratch) / "repo"
        shutil.copytree(base, repo, ignore=shutil.ignore_patterns(*fixture_repo.IGNORED_COPY_NAMES))
        fixture_repo.git(repo, "init", "--quiet", "--initial-branch=main")
        fixture_repo.git(repo, "add", "-A")
        fixture_repo.git(repo, "commit", "--quiet", "-m", "base")
        build_first_review(repo, output)
        build_reference_fixes(repo, output)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the builder's options.
    """
    parser = argparse.ArgumentParser(
        prog="build_fixture_patches.py",
        description="Rebuild the first-review and fix-regression patches from the base project.",
    )
    parser.add_argument("-o", "--output-dir", type=Path, required=True, help="where to write the six patches")
    parser.add_argument(
        "-b", "--base", type=Path, default=fixture_repo.BASE_DIR, help="the base project (default: the seeded base)"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Build the patches.

    Args:
        argv: Command-line arguments without the program name; defaults to sys.argv.

    Returns:
        0 on success, 2 when the patches cannot be built.
    """
    args = build_parser().parse_args(argv)
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        build_patches(args.base, args.output_dir)
    except (fixture_repo.FixtureError, OSError) as problem:
        print(f"build_fixture_patches: {problem}", file=sys.stderr)
        return EXIT_SETUP
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
