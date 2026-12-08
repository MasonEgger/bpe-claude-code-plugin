# ABOUTME: Command-line entry point for tally: reads a CSV of name,amount rows and prints the total.
# ABOUTME: Seeded-fixture base project; it is clean, and every planted defect lives in a patch file.
"""The tally command line."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tally.ledger import LedgerError, read_rows, total

EXIT_OK = 0
EXIT_BAD_INPUT = 2


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the tally command.
    """
    parser = argparse.ArgumentParser(prog="tally", description="Sum the amounts in a CSV of name,amount rows.")
    parser.add_argument("file", type=Path, help="CSV file of name,amount rows")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tally command.

    Args:
        argv: Command-line arguments without the program name; defaults to sys.argv.

    Returns:
        The process exit code: 0 on success, 2 on an unreadable file or a bad row.
    """
    args = build_parser().parse_args(argv)

    try:
        rows = read_rows(args.file)
    except (LedgerError, OSError) as error:
        print(f"tally: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT

    print(f"total: {total(rows)}")
    return EXIT_OK
