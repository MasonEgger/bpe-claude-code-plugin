# ABOUTME: Reads a CSV of name,amount rows into Row objects and sums them.
# ABOUTME: Seeded-fixture base project; it is clean, and every planted defect lives in a patch file.
"""Ledger reading and totalling for the tally CLI."""

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path


class LedgerError(ValueError):
    """A row in the ledger file cannot be read."""


@dataclass(frozen=True)
class Row:
    """One ledger row.

    Attributes:
        name: Who the amount belongs to.
        amount: The amount as a whole number; negative values are refunds.
    """

    name: str
    amount: int


def parse_amount(text: str, line_number: int) -> int:
    """Parse the amount field of one row.

    Args:
        text: The raw field.
        line_number: The 1-based line the field came from, for the error message.

    Returns:
        The amount as an int.

    Raises:
        LedgerError: When the field is not an integer.
    """
    try:
        return int(text)
    except ValueError as error:
        raise LedgerError(f"line {line_number}: amount {text!r} is not an integer") from error


def read_rows(path: Path) -> list[Row]:
    """Read every row of a name,amount CSV file.

    Args:
        path: The CSV file; blank lines are skipped.

    Returns:
        The rows in file order; an empty file gives an empty list.

    Raises:
        LedgerError: When a line does not have exactly two fields or its amount is not an integer.
        OSError: When the file cannot be read.
    """
    rows: list[Row] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for line_number, fields in enumerate(csv.reader(handle), start=1):
            if not fields:
                continue
            if len(fields) != 2:
                raise LedgerError(f"line {line_number}: expected name,amount")
            name, amount = fields
            rows.append(Row(name=name, amount=parse_amount(amount, line_number)))
    return rows


def total(rows: Iterable[Row]) -> int:
    """Sum the amounts of the rows.

    Args:
        rows: The rows to add up.

    Returns:
        The sum; zero for no rows.
    """
    return sum(row.amount for row in rows)
