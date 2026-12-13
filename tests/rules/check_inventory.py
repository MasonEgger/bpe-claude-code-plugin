# ABOUTME: Checks the rule inventory (tests/rules/inventory.json) against the repo files its rows quote.
# ABOUTME: problems() returns one line per defect; headings are read outside code fences by check-artifacts.py.
"""Check the rule inventory for rows that no longer match the files they quote.

The inventory is an object with `sources`, `pending_sources`, `rules`, and `no_rules`; tests/rules/README.md
documents every key. `problems(inventory, repo_root)` returns the defects as strings, and an empty list is a pass.
"""

import importlib.util
import re
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType

CHECKER_PATH = Path(__file__).resolve().parent.parent.parent / "bpe" / "scripts" / "check-artifacts.py"
CLASSES = frozenset({"enforced", "checkable", "judgment"})
DECISIONS = frozenset({"not-gated", "owner"})
MIN_QUOTE_LENGTH = 20
HEADING = re.compile(r"^#{1,6} \S")
COVERED_LEVELS = frozenset({2, 3})
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ISSUE_NUMBER = re.compile(r"^#\d+$")
REQUIRED_KEYS = ("id", "source", "section", "quote", "class")

Entry = dict[str, object]


@dataclass(frozen=True)
class Heading:
    """One heading line of a source file.

    Attributes:
        line_number: The one-based line.
        text: The heading line as written, with its `#` marks.
        occurrence: 1 for the first heading line with this text, 2 for the second, and so on.
    """

    line_number: int
    text: str
    occurrence: int

    @property
    def level(self) -> int:
        """Return the number of `#` marks."""
        return len(self.text) - len(self.text.lstrip("#"))


@cache
def load_checker() -> ModuleType:
    """Load check-artifacts.py by path, so fences are read the way the checker reads them.

    Returns:
        The executed module.

    Raises:
        ImportError: When the script cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location("check_artifacts", CHECKER_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {CHECKER_PATH}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so register before executing.
    sys.modules["check_artifacts"] = module
    spec.loader.exec_module(module)
    return module


def frontmatter_end(lines: list[str]) -> int:
    """Return the one-based line of the closing `---` of a leading frontmatter block, or 0 when there is none.

    Args:
        lines: The file's lines.

    Returns:
        The closing line number, or 0.
    """
    if not lines or lines[0].strip() != "---":
        return 0
    for line_number, line in enumerate(lines[1:], start=2):
        if line.strip() == "---":
            return line_number
    return 0


def read_headings(text: str) -> list[Heading]:
    """Read the heading lines of a file, outside code fences and frontmatter.

    Args:
        text: The file contents.

    Returns:
        The headings in file order, each numbered among the headings with the same text.
    """
    skipped = frontmatter_end(text.splitlines())
    seen: dict[str, int] = {}
    found: list[Heading] = []
    for line_number, line in load_checker().outside_fences(text):
        if line_number <= skipped or not HEADING.match(line):
            continue
        heading_text = line.rstrip()
        seen[heading_text] = seen.get(heading_text, 0) + 1
        found.append(Heading(line_number, heading_text, seen[heading_text]))
    return found


def as_entries(value: object) -> list[Entry]:
    """Return the dict items of a JSON list, or an empty list for anything else.

    Args:
        value: A value read from the inventory.

    Returns:
        The items that are objects.
    """
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def as_strings(value: object) -> list[str]:
    """Return the string items of a JSON list, or an empty list for anything else.

    Args:
        value: A value read from the inventory.

    Returns:
        The items that are strings.
    """
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def occurrence_of(entry: Entry) -> object:
    """Return an entry's `occurrence`, which is 1 when the key is absent.

    Args:
        entry: A row or a `no_rules` item.

    Returns:
        The value as written.
    """
    return entry.get("occurrence", 1)


def find_heading(headings: list[Heading], entry: Entry) -> Heading | None:
    """Find the heading a row or a `no_rules` item names.

    Args:
        headings: The headings of the entry's source.
        entry: The row or item, with `section` and optionally `occurrence`.

    Returns:
        The heading, or None when no heading line matches.
    """
    occurrence = occurrence_of(entry)
    for heading in headings:
        if heading.text == entry.get("section") and heading.occurrence == occurrence:
            return heading
    return None


def check_section(entry: Entry, headings: list[Heading], label: str) -> list[str]:
    """Check that an entry's `section` and `occurrence` name one heading of the file.

    Args:
        entry: The row or `no_rules` item.
        headings: The headings of the entry's source.
        label: How to name the entry in a problem line.

    Returns:
        The problems found.
    """
    section = entry.get("section")
    if not isinstance(section, str):
        return [f"{label}: section must be a string"]
    if section == "":
        return []
    repeats = sum(1 for heading in headings if heading.text == section)
    if repeats == 0:
        return [f"{label}: section {section!r} is not a heading line of the source"]
    if repeats > 1 and "occurrence" not in entry:
        return [f"{label}: section {section!r} repeats {repeats} times, so the entry needs an occurrence"]
    if find_heading(headings, entry) is None:
        return [f"{label}: section {section!r} has no occurrence {occurrence_of(entry)!r}"]
    return []


def governing_heading(headings: list[Heading], line_number: int) -> Heading | None:
    """Find the heading a line sits under: the last heading on or before it.

    Args:
        headings: The headings of a file, in order.
        line_number: A one-based line.

    Returns:
        The heading, or None for a line before the first heading.
    """
    above = [heading for heading in headings if heading.line_number <= line_number]
    return above[-1] if above else None


def check_quote(row: Entry, text: str, headings: list[Heading], label: str) -> list[str]:
    """Check a row's quote against its source text and section.

    Args:
        row: The row.
        text: The source file contents.
        headings: The source's headings.
        label: How to name the row in a problem line.

    Returns:
        The problems found.
    """
    quote = row.get("quote")
    if not isinstance(quote, str):
        return [f"{label}: quote must be a string"]
    if len(quote) < MIN_QUOTE_LENGTH:
        return [f"{label}: quote is {len(quote)} characters, under the {MIN_QUOTE_LENGTH} minimum"]
    count = text.count(quote)
    if count == 0:
        return [f"{label}: quote is not in the source"]
    if count > 1:
        return [f"{label}: quote must occur once in the source, and it occurs {count} times"]
    start = text.index(quote)
    governing = governing_heading(headings, text.count("\n", 0, start) + 1)
    last_governing = governing_heading(headings, text.count("\n", 0, start + len(quote) - 1) + 1)
    if last_governing != governing:
        return [f"{label}: quote runs across a heading into the next section"]
    section = row.get("section")
    if section == "":
        if governing is not None:
            return [
                f"{label}: quote sits under {governing.text!r}, and the row names the text before the first heading"
            ]
        return []
    if governing is None or find_heading(headings, row) != governing:
        under = governing.text if governing else "no heading"
        return [f"{label}: quote sits under {under!r}, not under the section the row names"]
    return []


def check_gate(row: Entry, repo_root: Path, label: str) -> list[str]:
    """Check an `enforced` row's gate: a script with an optional rule name, or a test.

    Args:
        row: The row.
        repo_root: The repo root.
        label: How to name the row in a problem line.

    Returns:
        The problems found.
    """
    gate = row.get("gate")
    if not isinstance(gate, str) or not gate:
        return [f"{label}: an enforced row needs a gate"]
    if "::" in gate:
        path_text, name = gate.split("::", 1)
        kind = "test"
    else:
        path_text, _, name = gate.partition(":")
        kind = "rule"
    path = repo_root / path_text
    if not path.is_file():
        return [f"{label}: gate file {path_text} does not exist"]
    text = path.read_text()
    if kind == "test":
        *classes, function = name.split("::")
        missing = [part for part in classes if not re.search(rf"^class {re.escape(part)}\b", text, re.MULTILINE)]
        if not re.search(rf"^\s*(?:async\s+)?def {re.escape(function)}\(", text, re.MULTILINE):
            missing.append(function)
        if missing:
            return [f"{label}: gate test {name} is not defined in {path_text} ({', '.join(missing)})"]
    elif name and not re.search(rf"[\"']{re.escape(name)}[\"']", text):
        return [f"{label}: gate rule {name} is not a quoted name in {path_text}"]
    return []


def check_decision(row: Entry, repo_root: Path, label: str) -> list[str]:
    """Check a `checkable` row's decision, reason, and evidence.

    Args:
        row: The row.
        repo_root: The repo root.
        label: How to name the row in a problem line.

    Returns:
        The problems found.
    """
    decision = row.get("decision")
    if decision not in DECISIONS:
        return [f"{label}: a checkable row needs a decision of not-gated or owner, not {decision!r}"]
    found: list[str] = []
    if not row.get("reason"):
        found.append(f"{label}: a checkable row needs a reason")
    if decision == "owner":
        evidence = row.get("evidence")
        if not isinstance(evidence, str) or not evidence:
            found.append(f"{label}: an owner row needs evidence")
        elif not ISSUE_NUMBER.match(evidence) and not (repo_root / evidence).exists():
            found.append(f"{label}: evidence {evidence} does not exist")
    return found


def check_row(row: Entry, repo_root: Path, texts: dict[str, str], listed: set[str]) -> list[str]:
    """Run every check on one row.

    Args:
        row: The row.
        repo_root: The repo root.
        texts: The source texts already read, keyed by repo path; filled as rows name new sources.
        listed: The sources named in `sources` or `pending_sources`.

    Returns:
        The problems found.
    """
    label = f"row {row.get('id', '<no id>')}"
    missing = [key for key in REQUIRED_KEYS if key not in row]
    if missing:
        return [f"{label}: missing key {key}" for key in missing]
    found: list[str] = []
    if not isinstance(row["id"], str) or not KEBAB.match(row["id"]):
        found.append(f"{label}: id must be kebab-case")
    if row["class"] not in CLASSES:
        found.append(f"{label}: class {row['class']!r} is not one of enforced, checkable, judgment")
    source = row["source"]
    if not isinstance(source, str) or not (repo_root / source).is_file():
        return [*found, f"{label}: source {source} does not exist"]
    if source not in listed:
        found.append(f"{label}: source {source} is in neither sources nor pending_sources")
    if source not in texts:
        texts[source] = (repo_root / source).read_text()
    headings = read_headings(texts[source])
    section_problems = check_section(row, headings, label)
    found.extend(section_problems)
    quote_problems = check_quote(row, texts[source], headings, label)
    # A bad section would make the "under" check restate it, so the section problem stands alone.
    found.extend(problem for problem in quote_problems if not section_problems or "sits under" not in problem)
    found.extend(check_class_fields(row, repo_root, label))
    return found


def check_class_fields(row: Entry, repo_root: Path, label: str) -> list[str]:
    """Check the keys a row's class requires.

    Args:
        row: The row.
        repo_root: The repo root.
        label: How to name the row in a problem line.

    Returns:
        The problems found.
    """
    row_class = row["class"]
    if row_class == "enforced":
        return check_gate(row, repo_root, label)
    if row_class == "checkable":
        return check_decision(row, repo_root, label)
    if row_class == "judgment" and not row.get("reason"):
        return [f"{label}: a judgment row needs a reason"]
    return []


def check_coverage(source: str, text: str, rows: list[Entry], no_rules: list[Entry]) -> list[str]:
    """Check that every `##` and `###` section of a covered source has a row or a `no_rules` entry.

    Args:
        source: The source's repo path.
        text: The source contents.
        rows: Every row of the inventory.
        no_rules: Every `no_rules` entry of the inventory.

    Returns:
        The problems found.
    """
    headings = read_headings(text)
    row_headings = {
        (heading.text, heading.occurrence)
        for row in rows
        if row.get("source") == source and (heading := find_heading(headings, row)) is not None
    }
    quiet_headings = {
        (heading.text, heading.occurrence)
        for entry in no_rules
        if entry.get("source") == source and (heading := find_heading(headings, entry)) is not None
    }
    found: list[str] = []
    for section_key in sorted(row_headings & quiet_headings):
        found.append(f"{source}: section {section_key[0]!r} has a row, so it cannot also be in no_rules")
    for heading in headings:
        if heading.level in COVERED_LEVELS and (heading.text, heading.occurrence) not in row_headings | quiet_headings:
            suffix = f" (occurrence {heading.occurrence})" if heading.occurrence > 1 else ""
            found.append(f"{source}: section {heading.text!r}{suffix} has no row and no no_rules entry")
    return found


def check_no_rules(entries: list[Entry], repo_root: Path) -> list[str]:
    """Check each `no_rules` entry names a heading of an existing source.

    Args:
        entries: The `no_rules` items.
        repo_root: The repo root.

    Returns:
        The problems found.
    """
    found: list[str] = []
    for entry in entries:
        source = entry.get("source")
        label = f"no_rules {source} {entry.get('section')}"
        if not isinstance(source, str) or not (repo_root / source).is_file():
            found.append(f"{label}: source does not exist")
            continue
        found.extend(check_section(entry, read_headings((repo_root / source).read_text()), label))
        if not entry.get("section"):
            found.append(f"{label}: a no_rules entry names a heading")
    return found


def problems(inventory: Entry, repo_root: Path) -> list[str]:
    """Check the whole inventory.

    Args:
        inventory: The parsed inventory.
        repo_root: The repo root that every path in the inventory is relative to.

    Returns:
        One line per defect; an empty list means the inventory passes.
    """
    sources = as_strings(inventory.get("sources"))
    pending = as_strings(inventory.get("pending_sources"))
    rows = as_entries(inventory.get("rules"))
    no_rules = as_entries(inventory.get("no_rules"))
    found: list[str] = []
    for source in sorted(set(sources) & set(pending)):
        found.append(f"{source}: is in both sources and pending_sources")
    for source in [*sources, *pending]:
        if not (repo_root / source).is_file():
            found.append(f"{source}: listed source does not exist")
    texts: dict[str, str] = {}
    listed = set(sources) | set(pending)
    seen_ids: set[object] = set()
    for row in rows:
        found.extend(check_row(row, repo_root, texts, listed))
        if row.get("id") in seen_ids:
            found.append(f"row {row.get('id')}: id is repeated")
        seen_ids.add(row.get("id"))
    found.extend(check_no_rules(no_rules, repo_root))
    for source in sources:
        if (repo_root / source).is_file():
            found.extend(check_coverage(source, (repo_root / source).read_text(), rows, no_rules))
    return found
