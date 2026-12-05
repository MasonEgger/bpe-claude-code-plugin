# ABOUTME: Tests for the tally base project: reading rows, totalling, and the CLI exit codes.
# ABOUTME: Run only inside a copied scratch repo; the repo's own pytest run skips this directory.
"""Tests for the tally base project."""

from pathlib import Path

import pytest
from tally.cli import main
from tally.ledger import LedgerError, Row, read_rows, total


def write_csv(tmp_path: Path, text: str) -> Path:
    """Write a CSV file under tmp_path and return its path."""
    path = tmp_path / "ledger.csv"
    path.write_text(text, encoding="utf-8")
    return path


def test_read_rows_parses_name_and_amount(tmp_path: Path) -> None:
    rows = read_rows(write_csv(tmp_path, "alice,10\nbob,-3\n"))
    assert rows == [Row("alice", 10), Row("bob", -3)]


def test_read_rows_rejects_a_non_integer_amount(tmp_path: Path) -> None:
    with pytest.raises(LedgerError, match="line 2"):
        read_rows(write_csv(tmp_path, "alice,10\nbob,x\n"))


def test_total_keeps_refunds(tmp_path: Path) -> None:
    assert total(read_rows(write_csv(tmp_path, "alice,10\nbob,-3\n"))) == 7


def test_cli_prints_the_total(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(write_csv(tmp_path, "alice,10\nalice,5\n"))]) == 0
    assert capsys.readouterr().out == "total: 15\n"


def test_cli_exits_zero_on_an_empty_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(write_csv(tmp_path, ""))]) == 0
    assert capsys.readouterr().out == "total: 0\n"


def test_cli_exits_two_on_a_bad_row(tmp_path: Path) -> None:
    assert main([str(write_csv(tmp_path, "alice,x\n"))]) == 2
