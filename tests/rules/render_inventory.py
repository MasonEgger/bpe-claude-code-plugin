#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
# ABOUTME: Renders tests/rules/inventory.json as the Markdown view tests/rules/inventory.md, one table per source file.
# ABOUTME: With --owner it prints the owner rows as a Needs you list instead.
"""Render the rule inventory.

Usage:
    render_inventory.py [--inventory PATH] [--output PATH]
    render_inventory.py [--inventory PATH] --owner

Without --output the view goes to stdout. --owner prints the `Needs you` list of the `owner` rows and nothing else.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

DEFAULT_INVENTORY = Path(__file__).resolve().parent / "inventory.json"
TITLE = "# Rule Inventory"
INTRO = (
    "Rendered from `tests/rules/inventory.json` by `tests/rules/render_inventory.py`; edit the JSON and rerender.",
    "A test keeps this view byte-identical to the script's output.",
)
COLUMNS = "| Id | Section | Class | Gate or Decision | Quote |"
DIVIDER = "|---|---|---|---|---|"
BEFORE_FIRST_HEADING = "(before the first heading)"

Entry = dict[str, object]


def entries(value: object) -> list[Entry]:
    """Return the dict items of a JSON list.

    Args:
        value: A value read from the inventory.

    Returns:
        The items that are objects, or an empty list.
    """
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def cell_text(text: object) -> str:
    """Collapse a value to one line.

    Args:
        text: The value.

    Returns:
        The text with every run of whitespace, newlines included, as one space.
    """
    return " ".join(str(text).split())


def cell(text: object) -> str:
    """Make a value safe for one table cell: no newline, and every pipe escaped.

    Args:
        text: The value.

    Returns:
        The cell text.
    """
    return cell_text(text).replace("|", "\\|")


def section_label(entry: Entry) -> str:
    """Name an entry's section for the view, with its occurrence when it is not the first.

    Args:
        entry: A row or a `no_rules` item.

    Returns:
        The section text.
    """
    section = str(entry.get("section", ""))
    if not section:
        return BEFORE_FIRST_HEADING
    occurrence = entry.get("occurrence", 1)
    return section if occurrence == 1 else f"{section} (occurrence {occurrence})"


def gate_or_decision(row: Entry) -> str:
    """Give the Gate or Decision column for one row.

    Args:
        row: The row.

    Returns:
        The gate for an enforced row, the decision and reason for a checkable one, the reason for a judgment.
    """
    if row.get("class") == "enforced":
        return str(row.get("gate", ""))
    if row.get("class") == "checkable":
        return f"{row.get('decision')}: {row.get('reason')}"
    return str(row.get("reason", ""))


def render(inventory: Entry) -> str:
    """Render the inventory as Markdown.

    Args:
        inventory: The parsed inventory.

    Returns:
        The view: one `##` heading per source in `sources` order and then `pending_sources`, one table row per rule,
        and the sections that state no rule listed under their file.
    """
    rows = entries(inventory.get("rules"))
    no_rules = entries(inventory.get("no_rules"))
    ordered = [*strings(inventory.get("sources")), *strings(inventory.get("pending_sources"))]
    lines = [TITLE, "", *INTRO]
    for source in ordered:
        lines.extend(["", f"## {source}", "", COLUMNS, DIVIDER])
        for row in (row for row in rows if row.get("source") == source):
            lines.append(
                f"| {cell(row.get('id'))} | {cell(section_label(row))} | {cell(row.get('class'))} "
                f"| {cell(gate_or_decision(row))} | {cell(row.get('quote'))} |"
            )
        quiet = [section_label(entry) for entry in no_rules if entry.get("source") == source]
        if quiet:
            lines.extend(["", "No rules stated in:", ""])
            lines.extend(f"- {cell(label)}" for label in quiet)
    return "\n".join(lines) + "\n"


def strings(value: object) -> list[str]:
    """Return the string items of a JSON list.

    Args:
        value: A value read from the inventory.

    Returns:
        The string items, or an empty list.
    """
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def owner_list(inventory: Entry) -> str:
    """Render the `owner` rows as a `Needs you` list.

    Args:
        inventory: The parsed inventory.

    Returns:
        `Needs you: nothing.` when no row is an owner row, else `Needs you:` and one numbered item per owner row:
        `decision  <source>`, then the quote, the reason, and the evidence on lines of their own.
    """
    owners = [row for row in entries(inventory.get("rules")) if row.get("decision") == "owner"]
    if not owners:
        return "Needs you: nothing.\n"
    lines = ["Needs you:"]
    for number, row in enumerate(owners, start=1):
        lines.extend(
            [
                f"{number}. decision  {row.get('source')}",
                f"   {cell_text(row.get('quote'))}",
                f"   {cell_text(row.get('reason'))}",
                f"   Evidence: {cell_text(row.get('evidence'))}",
            ]
        )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Run the renderer.

    Args:
        argv: The arguments; defaults to the process arguments.

    Returns:
        The exit code: 0 on success.
    """
    parser = argparse.ArgumentParser(description="Render the rule inventory as Markdown, or print its Needs you list.")
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY, help="the inventory JSON to read")
    parser.add_argument("--output", type=Path, help="write the view to this path instead of stdout")
    parser.add_argument("--owner", action="store_true", help="print the owner rows as a Needs you list")
    arguments = parser.parse_args(argv)

    inventory = json.loads(arguments.inventory.read_text())
    if arguments.owner:
        sys.stdout.write(owner_list(inventory))
        return 0
    view = render(inventory)
    if arguments.output is None:
        sys.stdout.write(view)
    else:
        arguments.output.write_text(view)
    return 0


if __name__ == "__main__":
    sys.exit(main())
