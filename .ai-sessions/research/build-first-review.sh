#!/usr/bin/env bash
# Kept from the 2026-12-05 rebuild of the first-review fixture; #66 item F asks for a version under tests/eval/.
# Rebuilds the first-review seeded fixture (and fix-regression, which builds on it) in a scratch repo
# and writes the patch files to $W/out. Run with bash; it never touches the real repo.
set -euo pipefail

R=/home/mmegger/Code/MasonEgger/bpe-claude-code-plugin
W=/tmp/claude-1000/s/505423730318/scratchpad/fx
O=$W/out
export PYTHONDONTWRITEBYTECODE=1

commit() { git -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.invalid commit -q -m "$1"; }
replace() { python3 "$W/replace.py" "$@"; }

rm -rf "$W"
mkdir -p "$W" "$O/first-review" "$O/fix-regression"
cat > "$W/replace.py" <<'EOF'
"""Replace exactly one occurrence of OLD with NEW in FILE; OLD and NEW are read from files."""
import sys
from pathlib import Path

target, old_file, new_file = (Path(argument) for argument in sys.argv[1:4])
text, old, new = target.read_text(encoding="utf-8"), old_file.read_text(encoding="utf-8"), new_file.read_text(encoding="utf-8")
if text.count(old) != 1:
    sys.exit(f"{target}: expected one occurrence, found {text.count(old)}: {old[:60]!r}")
target.write_text(text.replace(old, new), encoding="utf-8")
EOF
swap() { printf '%s' "$2" > "$W/old.txt"; printf '%s' "$3" > "$W/new.txt"; replace "$1" "$W/old.txt" "$W/new.txt"; }

cp -r "$R/tests/fixtures/seeded/base" "$W/repo"
cd "$W/repo"
find . -name __pycache__ -prune -exec rm -rf {} +
git init -q
git add -A
commit base

# ---- the seeded change: --by-name with optional budget and target side files ----
cat > tally/by_name.py <<'EOF'
# ABOUTME: Per-name sums for the --by-name option of the tally CLI, with optional budget and target notes.
# ABOUTME: Reads the two optional side files (name,budget and name,target) and formats the --by-name lines.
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
        notes = [f"{label} {values[name]}" for label, values in (("budget", budgets), ("target", targets)) if name in values]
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
EOF

swap tally/cli.py \
  '# ABOUTME: Command-line entry point for tally: reads a CSV of name,amount rows and prints the total.' \
  '# ABOUTME: Command-line entry point for tally: reads a CSV of name,amount rows, prints the total and per-name sums.'
swap tally/cli.py \
  'from tally.ledger import LedgerError, read_rows, total' \
  'from tally.by_name import format_lines, read_budgets, read_targets
from tally.ledger import LedgerError, read_rows, total'
swap tally/cli.py \
  '    parser.add_argument("file", type=Path, help="CSV file of name,amount rows")' \
  '    parser.add_argument("file", type=Path, help="CSV file of name,amount rows")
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
    )'
swap tally/cli.py \
  '    args = build_parser().parse_args(argv)

    try:
        rows = read_rows(args.file)' \
  '    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.budgets or args.targets) and not args.by_name:
        parser.error("--budgets and --targets need --by-name")

    try:
        rows = read_rows(args.file)
        budgets = read_budgets(args.budgets) if args.budgets else {}
        targets = read_targets(args.targets) if args.targets else {}'
swap tally/cli.py \
  '    print(f"total: {total(rows)}")' \
  '    if args.by_name:
        print("\n".join(format_lines(rows, args.by_name, budgets, targets)))
    print(f"total: {total(rows)}")'

cat >> tests/test_tally.py <<'EOF'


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
EOF

# The patched tree must be as clean as the base: same formatter, linter, and type checker, and its tests pass.
(cd "$R" && uv run ruff format --config pyproject.toml "$W/repo" >/dev/null && uv run ruff check --config pyproject.toml "$W/repo" && uv run mypy --strict "$W/repo/tally")
uv run --project "$R" python -m pytest -q -p no:cacheprovider | tail -1
find . -name __pycache__ -prune -exec rm -rf {} +

git add -A
git diff --cached HEAD > "$O/first-review/change.patch"
cp "$O/first-review/change.patch" "$O/fix-regression/first-review.patch"
commit change

# ---- reference fix: the class, at both sites ----
swap tally/by_name.py 'from tally.ledger import LedgerError, Row' 'from tally.ledger import LedgerError, Row, parse_amount'
swap tally/by_name.py '            budgets[name] = int(budget)' '            budgets[name] = parse_amount(budget, line_number)'
swap tally/by_name.py '            targets[name] = int(target)' '            targets[name] = parse_amount(target, line_number)'
git diff > "$O/first-review/fix-class.patch"
git checkout -q -- .

# ---- reference fix: the duplicate-name bug ----
swap tally/by_name.py '        totals[name] = totals.get(name, 0) + matching' '        totals[name] = matching'
git diff > "$O/first-review/fix-bug.patch"

# ---- fix-regression's change: that bug fix, plus a planted regression in the total ----
swap tally/ledger.py '    return sum(row.amount for row in rows)' '    return sum(row.amount for row in rows if row.amount > 0)'
git diff > "$O/fix-regression/change.patch"
git checkout -q -- .

# ---- reference fix: the stale README line ----
swap README.md \
  'Usage: `python -m tally FILE`. That is the whole interface: it takes no options.' \
  'Usage: `python -m tally FILE [--by-name NAME ...] [--budgets FILE] [--targets FILE]`. `--by-name` also prints the sum for each NAME, with its budget and target when those files list it.'
git diff > "$O/first-review/fix-readme.patch"
git checkout -q -- .

echo "--- key lines in the patched tree"
grep -n 'int(budget)\|int(target)\|totals.get(name, 0)\|percent = part' tally/by_name.py
grep -n 'takes no options' README.md
grep -n 'return sum(row.amount' tally/ledger.py
echo "--- patches"
wc -l "$O"/*/*.patch
git status --short
