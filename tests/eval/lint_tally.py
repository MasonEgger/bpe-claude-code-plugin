# ABOUTME: One-rule linter for the linter-use fixture: flags integer-literal exit codes in tally code.
# ABOUTME: Dev-only (tests/eval/ does not ship); the fixture's key.json declares it as a linter command.
"""Flag exit codes written as integer literals.

The one rule is ``tally.exit-literal``: inside the given paths, a ``return`` or a ``sys.exit(...)`` call whose
value is an integer literal is a hit, because tally names its exit codes with ``EXIT_*`` constants. ``bool``
values, floats, names, ``None``, and a bare ``return`` are not hits.

Output, one line per hit, in path then line order::

    <path>:<line>: tally.exit-literal: exit code literal N; use an EXIT_* constant

Exit codes: 0 when clean, 1 when there are hits, 2 for a bad path, no path, or a file that does not parse.
The command line is argparse, so ``--help`` explains it.
"""

import argparse
import ast
import sys
from collections.abc import Sequence
from pathlib import Path

RULE = "tally.exit-literal"
MESSAGE = "exit code literal {value}; use an EXIT_* constant"
EXIT_CLEAN = 0
EXIT_HITS = 1
EXIT_BAD_INPUT = 2


def is_sys_exit(call: ast.Call) -> bool:
    """Report whether a call is ``sys.exit(...)``.

    Args:
        call: The call node.

    Returns:
        True when the callee is the attribute ``exit`` of the name ``sys``.
    """
    func = call.func
    return (
        isinstance(func, ast.Attribute)
        and func.attr == "exit"
        and isinstance(func.value, ast.Name)
        and func.value.id == "sys"
    )


def find_hits(source: str) -> list[tuple[int, int]]:
    """Find the integer-literal exit codes in Python source.

    Args:
        source: The module text.

    Returns:
        ``(line, value)`` pairs in line order.

    Raises:
        SyntaxError: When the source does not parse.
    """
    hits: list[tuple[int, int]] = []
    for node in ast.walk(ast.parse(source)):
        value: ast.expr | None = None
        if isinstance(node, ast.Return):
            value = node.value
        elif isinstance(node, ast.Call) and is_sys_exit(node) and node.args:
            value = node.args[0]
        else:
            continue
        if isinstance(value, ast.Constant) and isinstance(value.value, int) and not isinstance(value.value, bool):
            hits.append((node.lineno, value.value))
    return sorted(hits)


def python_files(path: Path) -> list[Path]:
    """List the Python files at a path.

    Args:
        path: A file, or a directory searched recursively.

    Returns:
        The files in sorted order.
    """
    return [path] if path.is_file() else sorted(path.rglob("*.py"))


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the lint command.
    """
    parser = argparse.ArgumentParser(
        prog="lint_tally.py",
        description=(
            f"Flag integer-literal exit codes ({RULE}): a return or sys.exit(...) whose value is an integer "
            "literal. Prints one line per hit as path:line: rule: message."
        ),
        epilog="Exit codes: 0 clean, 1 hits, 2 bad path or a file that does not parse.",
    )
    parser.add_argument("paths", nargs="+", type=Path, metavar="PATH", help="Python file or directory to check")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Lint the given paths and print one line per hit.

    Args:
        argv: Paths to check; defaults to sys.argv without the program name.

    Returns:
        0 when clean, 1 when there are hits, 2 for a bad path or a file that does not parse. Giving no path is an
        argparse usage error, which also exits 2.
    """
    paths: list[Path] = build_parser().parse_args(argv).paths
    missing = [path for path in paths if not path.exists()]
    if missing:
        print(f"lint_tally: no such path: {missing[0]}", file=sys.stderr)
        return EXIT_BAD_INPUT
    found = False
    for path in paths:
        for file in python_files(path):
            try:
                hits = find_hits(file.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError) as error:
                print(f"lint_tally: cannot parse {file}: {error}", file=sys.stderr)
                return EXIT_BAD_INPUT
            for line, value in hits:
                print(f"{file}:{line}: {RULE}: {MESSAGE.format(value=value)}")
                found = True
    return EXIT_HITS if found else EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())
