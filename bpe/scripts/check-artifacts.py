#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
# ABOUTME: Deterministic checker for the BPE artifacts: plan.md, todo.md, and spec.md.
# ABOUTME: Prints one `path:line: rule: message` line per problem and exits 1 when any hard failure is found.
"""Check BPE artifacts against the rules the skills write them by.

Usage:
    check-artifacts.py [--hard-only] [--decisions PATH] PATH [PATH ...]
    check-artifacts.py [--decisions PATH] --slice ITEM spec.md

--hard-only prints only the hard failures, so a caller can tell them from warnings; the exit code does not change.
--decisions PATH names the decisions file a spec.md is checked against; the default is
`.ai-sessions/decisions.md` beside the spec.
--slice ITEM prints the parts of spec.md a plan reads and nothing else (see spec_slice).
A PATH that does not exist is the no-file case below.

The artifact type comes from the filename: plan.md, todo.md, or spec.md.
Any other filename is a hard failure with rule `artifact-type`, and a path that does not exist is a hard failure
with rule `artifact-missing`.
A file that cannot be read as UTF-8 text is a hard failure with rule `artifact-unreadable`, at line 1; that covers
a given artifact and the plan.md read beside a todo.md.

A todo.md is compared against the plan.md in its own directory.
That plan is parsed silently when it was not also given; its own problems print only when it is given.

plan.md rules (all hard).
A plan section is a `## ` heading followed by at least one `### Step` heading before the next `## ` heading;
other `## ` headings (How This Plan Runs, Current Status, and so on) are not sections.
Lines inside code fences are never read as headings.
    plan-step-heading   A `### Step` heading does not read `### Step N: <title>` with an optional trailing ` (task)`.
    plan-step-order     Step numbers in a section do not run 1, 2, 3, and so on with no gaps or repeats.
                        Numbering restarts at 1 in each section.
    plan-step-duplicate-title
                        Two steps in one section have the same title (a trailing ` (task)` is not part of the title).
                        The message names both step numbers.
                        render-artifact.py carries todo.md marks by section heading and title, so two such steps
                        would share one check.
    plan-tools-missing  The section has no `**Tools:**` line before its first step (`**Tools:** none` counts).
    plan-batch-missing  The section has no `**Batch:**` line before its first step, and not every step has its own.

todo.md rules (all hard).
Only top-level lines (those that start with `- `) under a `## ` heading are items.
    todo-checkbox       An item line is not `- [ ] ` or `- [x] `.
    todo-plan-mismatch  The items differ from plan.md's steps, which are compared one for one, in order, by section
                        heading and `Step N: <title>`.
                        A todo item's title is the plan step title with any trailing ` (task)` removed.
                        Only the first difference is reported, and the comparison is skipped while a checkbox
                        failure stands.

spec.md rules.
A spec with neither `## Invariants` nor `## Roadmap / phase log` is in the pre-0.7 layout.
It gets one warning and no other check, so a project that has not migrated still passes.
    spec-pre-0.7        Warning. The spec is in the pre-0.7 layout; no section checks ran.
A 0.7-form spec gets these checks.
    spec-section-order  Hard. The canonical `## ` sections do not appear in the order that
                        references/session-management.md "Spec Section Order (spec.md)" lists.
                        Other `## ` headings (`## External tool candidates` after Available tooling) are ignored.
    spec-section-missing
                        Hard. One of the nine canonical sections has no `## ` heading outside a code fence.
                        One problem per missing section, at line 1, in canonical order.
Goals rules.
A heading check has false positives ("### OAuth 2.0 Login" reads as a version) and false negatives
("### Active phase" names no version), so goals-phase-heading is a warning, the strongest signal it can carry.
The other three are shape checks and are hard.
    goals-status-table    Hard. Goals has no `### Feature Status` table.
    goals-status-columns  Hard. The table header is not exactly Feature, State, Open Work, Docs, Code.
    goals-phase-heading   Warning. A `###` heading under Goals names a version, an issue number, a release,
                          or a phase.
    goals-marker          Hard. A `Planned (ITEM):` or `Known gap:` marker is malformed.
    status-row-no-entry   Hard. A Feature Status row's Feature cell matches no `### ` entry heading under Goals.
    entry-no-status-row   Hard. A `### ` entry heading under Goals has no Feature Status row.
                          Only the two headings named exactly `### Feature Status` and
                          `### Rules Every Feature Follows` are not entries; `### Feature Status Page` is one.
                          Entries that share a heading share one row, and the row must list the markers of all.
    status-open-work      Hard. An Open Work cell is empty, is not `none` alone or a comma list whose parts are
                          each an Upcoming item or an issue number like `#65` (`none, alpha` fails), or omits
                          an item that its entry marks `Planned (ITEM):`.
                          A table with the wrong columns gets goals-status-columns only.
    planned-unknown-item  Hard. A `Planned (ITEM):` marker in Goals names an item that is not in the Upcoming list.
    upcoming-unplanned    Hard. An Upcoming item has no `Planned (ITEM):` marker in Goals.
                          The fix is to write its Planned sentences or to move the item to `**Deferred:**`.
    roadmap-upcoming-missing
                          Hard. `## Roadmap / phase log` has no line that starts with `**Upcoming:**` exactly,
                          so a list under a near-miss label (`**Upcoming**:`, `### Upcoming`) is never read.
    tooling-quick-pair    Hard. Under `## Available tooling`, a line that starts with `**Quick command:**` has no
                          `**Full command paths:**` line, or the other way round, or either line has an empty
                          value (for the paths, nothing but commas and spaces). A spec has both lines or neither.
    upcoming-item-name    Hard. An Upcoming item's name holds a backtick, a parenthesis, or a comma, so
                          `Planned (ITEM):` and the Open Work list could not name it.
                          Such an item gets this problem and not upcoming-unplanned.
Three definitions the two cross-reference rules read by.
    Upcoming list         The top-level bullets (`- `, `* `, or `+ `) between the `**Upcoming:**` line and the
                          next line that starts a `**Label:**` or the next `## ` heading.
                          An item's name is the text before its first colon, trimmed, or the whole bullet when it
                          has no colon.
                          A single `none` bullet, or no bullets, is an empty list.
    Code fence            Opens on a run of three or more backticks or tildes and closes on a run of the same
                          character, at least as long, alone on its line. A line that starts with a backtick
                          run and holds another backtick later is an inline code span, not a fence.
    Marker                A `Planned (ITEM):` outside an inline code span, in `## Goals`, outside a code fence.
                          A span opens on a run of backticks and closes on the next run of the same length,
                          so ``a`b`` is one span.
                          Span text is blanked before any marker rule reads the line, so `goals-marker` ignores
                          it too; text after an unpaired run is outside a span.
    Name match            Item names compare exactly, with no case folding.
The legacy line.
A spec that has not migrated its Goals can opt out of the hard rules with the exact line
`<!-- bpe-spec: legacy -->`, alone on a line directly under the `# ` title or anywhere before the first `## `
heading, and outside a code fence.
Any other text on the line, a fenced line, or a line after the first `## ` heading is not the legacy line.
With it, every problem except spec-section-order is a warning, and one warning is added.
    spec-legacy         Warning. The spec carries the legacy line, at that line's number.
A pre-0.7 spec that carries the legacy line prints only spec-pre-0.7.

Decision rules.
They read the decisions file (references/session-management.md "Decisions File (decisions.md)").
An entry is a line `- D-NNNN (YYYY-MM-DD): <question>`, then an indented `Answer: <answer>` line that further
indented lines may continue, then at most one indented `Supersedes: D-NNNN[, D-NNNN]` or
`Withdraws: D-NNNN[, D-NNNN]` line; lines before the first entry are free prose.
A tag is `[D-NNNN]` in running text of the spec, outside a code fence and outside an inline code span; one sentence
may carry several.
`.ai-sessions/decisions-pending.md` is never read.
With no decisions file all three rules are silent, tags included.
A pre-0.7 spec gets none of them; a legacy spec gets all three as warnings.
Each rule is hard on a strict spec.
    decision-uncited    The decisions file has an id that no tag cites, that no later entry's `Supersedes:` or
                        `Withdraws:` line names, and whose entry is not itself a withdrawing entry.
                        One problem per id, at line 1 of the spec, naming the id.
    decision-unknown    A tag names an id that is not in the decisions file; reported at the tag's line.
    decisions-format    The decisions file cannot be read as UTF-8 text (reported at its line 1), or it is
                        malformed, reported at the offending line of that file:
                        a line after the first entry that is neither an entry header nor indented (an entry whose
                        header has no date, no colon, or a `*` bullet; a code fence), an entry header whose
                        date is not a calendar date, an id that is not `D-` and four digits, a repeated id,
                        an id that does not count up by one from D-0001, an entry with no `Answer:` line,
                        an entry with both a `Supersedes:` and a `Withdraws:` line or with more than one of either,
                        or a `Supersedes:` or `Withdraws:` that names an absent id or one that is not earlier.

Exit codes:
    0  No hard failure was found; warnings, if any, were printed.
    1  At least one hard failure was found.
    2  Bad arguments (an argparse usage error).
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import re
import sys
from dataclasses import dataclass, field
from itertools import takewhile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

STEP_PREFIX = re.compile(r"^### Step\b")
STEP_HEADING = re.compile(r"^### Step (\d+): (\S.*?)(?: \(task\))?\s*$")
TOOLS_LINE = re.compile(r"^\*\*Tools:\*\*")
BATCH_LINE = re.compile(r"^\*\*Batch:\*\*")
CHECKBOX = re.compile(r"^- \[( |x)\] (.*)$")
# A spec with either of these H2 headings outside a code fence is in the 0.7 layout; artifact-check.py reads it too.
LAYOUT_HEADINGS = frozenset({"## Invariants", "## Roadmap / phase log"})
# A fence opens on a run of three or more backticks or tildes; a backtick opener's info string holds no backtick.
FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
# It closes on a run of the same character, at least as long, alone on its line.
FENCE_CLOSE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")
BULLET = re.compile(r"^[-*+] ")
PHASE_HEADING = re.compile(r"\d+\.\d+|#\d+|\bphase\b|\brelease\b", re.IGNORECASE)
PLANNED_START = re.compile(r"Planned\s*\(")
PLANNED_MARKER = re.compile(r"Planned \(([^()\s][^()]*)\):")
RESERVED_NAME_CHARACTER = re.compile(r"[`(),]")
# A span opens on a run of backticks and closes on the next run of the same length.
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)")
UPCOMING_LABEL = "**Upcoming:**"
TOOLING_HEADING = "## Available tooling"
QUICK_LABEL = "**Quick command:**"
PATHS_LABEL = "**Full command paths:**"
LABEL_LINE = re.compile(r"^\*\*[^*]+:\*\*")
KNOWN_GAP_MISSING_COLON = re.compile(r"Known gap\b(?!:)")

# Mirrors references/session-management.md "Spec Section Order (spec.md)"; a test keeps the two equal.
SPEC_SECTION_ORDER = (
    "## Starting context",
    "## Project overview",
    "## Invariants",
    "## Available tooling",
    "## Roadmap / phase log",
    "## Goals",
    "## Non-goals",
    "## Component boundaries",
    "## Success criteria",
)
LEGACY_LINE = "<!-- bpe-spec: legacy -->"
STATUS_COLUMNS = ["Feature", "State", "Open Work", "Docs", "Code"]
NOT_ENTRIES = frozenset({"### Feature Status", "### Rules Every Feature Follows"})
STATUS_HEADING = "### Feature Status"
HEADING = re.compile(r"^(#{1,6}) ")
DEFERRED_LABEL = "**Deferred:**"
ROADMAP_HEADING = "## Roadmap / phase log"
# Sections a plan reads whole, besides the Deferred list, the Goals entries for its item, and the two Goals headings.
SLICE_HEADINGS = frozenset(
    {
        "## Invariants",
        TOOLING_HEADING,
        "## External tool candidates",
        STATUS_HEADING,
        "### Rules Every Feature Follows",
        "## Non-goals",
    }
)
ISSUE_REFERENCE = re.compile(r"#\d+")
DECISION_ID = re.compile(r"D-\d{4}")
DECISION_TAG = re.compile(r"\[(D-\d{4})\]")
DECISION_ENTRY = re.compile(r"^- (\S+) \((\d{4}-\d{2}-\d{2})\): ")
DECISION_LINK = re.compile(r"^\s+(Supersedes|Withdraws): (.*)$")
DEFAULT_DECISIONS = Path(".ai-sessions") / "decisions.md"


@dataclass(frozen=True)
class Problem:
    """One finding, printed as `path:line: rule: message`."""

    path: Path
    line: int
    rule: str
    message: str
    hard: bool = True

    def render(self) -> str:
        """Format the problem as one output line.

        Returns:
            The `path:line: rule: message` string.
        """
        return f"{self.path}:{self.line}: {self.rule}: {self.message}"


@dataclass
class StatusRow:
    """A body row of the Feature Status table."""

    line: int
    cells: list[str]


@dataclass
class Entry:
    """A `### ` entry under Goals and the Planned item names inside it."""

    line: int
    title: str
    markers: list[str]


@dataclass
class Decision:
    """One entry of the decisions file."""

    line: int
    identifier: str
    date: str = ""
    has_answer: bool = False
    supersedes: list[str] = field(default_factory=list)
    withdraws: list[str] = field(default_factory=list)
    link_lines: int = 0


@dataclass
class PlanStep:
    """A well-formed `### Step N: <title>` heading in a plan section."""

    number: int
    title: str
    has_batch: bool = False


@dataclass
class PlanSection:
    """A plan section: a `## ` heading that owns at least one `### Step` heading."""

    heading: str
    line: int
    step_heading_count: int = 0
    has_tools: bool = False
    has_batch: bool = False
    steps: list[PlanStep] = field(default_factory=list)


def outside_fences(text: str) -> Iterator[tuple[int, str]]:
    """Yield each line that is not inside a code fence.

    A fence opens on a run of three or more backticks or tildes and closes on a run of the same character, at
    least as long, alone on its line. A line that starts with a backtick run and holds another backtick later is
    an inline code span, not a fence.

    Args:
        text: The file contents.

    Yields:
        The one-based line number and the line text.
    """
    opener = ""
    for line_number, line in enumerate(text.splitlines(), start=1):
        if opener:
            closing = FENCE_CLOSE.match(line)
            if closing and closing[1][0] == opener[0] and len(closing[1]) >= len(opener):
                opener = ""
            continue
        opening = FENCE_OPEN.match(line)
        if opening and not (opening[1][0] == "`" and "`" in opening[2]):
            opener = opening[1]
        else:
            yield line_number, line


def parse_plan(path: Path, text: str) -> tuple[list[PlanSection], list[Problem]]:
    """Read plan.md into its sections and report the plan rules.

    Args:
        path: The plan file, used in the problem lines.
        text: The file contents.

    Returns:
        The plan's sections, and the problems found.
    """
    sections: list[PlanSection] = []
    problems: list[Problem] = []
    current: PlanSection | None = None
    current_step: PlanStep | None = None
    expected_number = 1

    def close_section(section: PlanSection | None) -> None:
        # A `## ` heading with no step headings under it is not a plan section.
        if section is None or section.step_heading_count == 0:
            return
        if not section.has_tools:
            problems.append(
                Problem(path, section.line, "plan-tools-missing", f"'{section.heading}' has no **Tools:** line")
            )
        every_step_has_batch = bool(section.steps) and all(step.has_batch for step in section.steps)
        if not (section.has_batch or every_step_has_batch):
            problems.append(
                Problem(path, section.line, "plan-batch-missing", f"'{section.heading}' has no **Batch:** line")
            )
        sections.append(section)

    for line_number, line in outside_fences(text):
        if line.startswith("## "):
            close_section(current)
            current = PlanSection(heading=line.removeprefix("## ").strip(), line=line_number)
            current_step = None
            expected_number = 1
        elif current is None:
            continue
        elif STEP_PREFIX.match(line):
            current.step_heading_count += 1
            heading = STEP_HEADING.match(line)
            if heading is None:
                current_step = None
                problems.append(
                    Problem(path, line_number, "plan-step-heading", "step heading must read '### Step N: <title>'")
                )
                continue

            number = int(heading[1])
            if number != expected_number:
                problems.append(
                    Problem(
                        path, line_number, "plan-step-order", f"expected Step {expected_number}, found Step {number}"
                    )
                )
            expected_number = number + 1
            earlier = next((step for step in current.steps if step.title == heading[2]), None)
            if earlier is not None:
                problems.append(
                    Problem(
                        path,
                        line_number,
                        "plan-step-duplicate-title",
                        f"Step {earlier.number} and Step {number} in '{current.heading}' "
                        f"share the title '{heading[2]}'",
                    )
                )
            current_step = PlanStep(number=number, title=heading[2])
            current.steps.append(current_step)
        elif TOOLS_LINE.match(line) and current.step_heading_count == 0:
            current.has_tools = True
        elif BATCH_LINE.match(line):
            if current.step_heading_count == 0:
                current.has_batch = True
            elif current_step is not None:
                current_step.has_batch = True

    close_section(current)
    return sections, problems


def check_todo(path: Path, text: str, plan_sections: list[PlanSection] | None) -> list[Problem]:
    """Report the todo.md rules, comparing against the plan when one is given.

    Args:
        path: The todo file, used in the problem lines.
        text: The file contents.
        plan_sections: The sections of the matching plan.md, or None when there is no plan to compare against.

    Returns:
        The problems found.
    """
    problems: list[Problem] = []
    items: list[tuple[str, str, int]] = []
    section_heading: str | None = None

    for line_number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            section_heading = line.removeprefix("## ").strip()
        elif section_heading is not None and line.startswith("- "):
            checkbox = CHECKBOX.match(line)
            if checkbox is None:
                problems.append(
                    Problem(path, line_number, "todo-checkbox", "item must start with '- [ ] ' or '- [x] '")
                )
            else:
                items.append((section_heading, checkbox[2].strip(), line_number))

    # A malformed checkbox already stands as a failure; comparing would only repeat it as a mismatch.
    if plan_sections is None or problems:
        return problems

    expected = [
        (section.heading, f"Step {step.number}: {step.title}") for section in plan_sections for step in section.steps
    ]
    actual = [(heading, label) for heading, label, _ in items]
    for position in range(max(len(expected), len(actual))):
        want = expected[position] if position < len(expected) else None
        got = actual[position] if position < len(actual) else None
        if want == got:
            continue

        # Past the end of the todo, point at its last item (or the top of the file when it has none).
        report_line = items[min(position, len(items) - 1)][2] if items else 1
        want_text = f"'{want[1]}' under '## {want[0]}'" if want else "no more items"
        got_text = f"'{got[1]}' under '## {got[0]}'" if got else "nothing"
        problems.append(
            Problem(path, report_line, "todo-plan-mismatch", f"expected {want_text} from plan.md, found {got_text}")
        )
        break

    return problems


def find_legacy_line(lines: list[tuple[int, str]]) -> int | None:
    """Find the legacy line, which must sit before the first `## ` heading.

    Args:
        lines: The spec's lines from outside_fences, with line numbers.

    Returns:
        The line number of the legacy line, or None when the spec has none.
    """
    for line_number, line in lines:
        if line.startswith("## "):
            return None
        if line.strip() == LEGACY_LINE:
            return line_number
    return None


def check_spec(path: Path, text: str, decisions: Path | None = None) -> list[Problem]:
    """Report the spec.md rules, relaxed to warnings by the legacy line.

    Args:
        path: The spec file, used in the problem lines.
        text: The file contents.
        decisions: The decisions file to check the spec's tags against; None when there is none.

    Returns:
        The problems found; a pre-0.7 spec yields one warning and nothing else.
    """
    lines = list(outside_fences(text))
    problems = check_spec_rules(path, lines)
    legacy_line = find_legacy_line(lines)
    if any(problem.rule == "spec-pre-0.7" for problem in problems):
        return problems
    if decisions is not None:
        problems.extend(check_decisions(path, lines, decisions))
    if legacy_line is None:
        return problems

    relaxed = [
        problem if problem.rule == "spec-section-order" else dataclasses.replace(problem, hard=False)
        for problem in problems
    ]
    relaxed.append(Problem(path, legacy_line, "spec-legacy", "legacy layout; shape rules are warnings", hard=False))
    return relaxed


def parse_decisions(path: Path, text: str) -> tuple[list[Decision], list[Problem]]:
    """Read the decisions file into entries and report decisions-format.

    Args:
        path: The decisions file, used in the problem lines.
        text: The file contents.

    Returns:
        The entries with a well-formed id, in file order, and the decisions-format problems.
    """
    entries: list[Decision] = []
    raw: list[Decision] = []
    current: Decision | None = None
    problems: list[Problem] = []
    # Prose and fenced examples before the first entry are free; from the first entry on, every line is read.
    first = next((number for number, line in outside_fences(text) if DECISION_ENTRY.match(line)), None)
    for line_number, line in enumerate(text.splitlines(), start=1):
        if first is None or line_number < first:
            continue
        header = DECISION_ENTRY.match(line)
        if header:
            current = Decision(line_number, header[1], header[2])
            raw.append(current)
        elif current is not None and line[:1].isspace():
            link = DECISION_LINK.match(line)
            if link:
                ids = [token.strip() for token in link[2].split(",")]
                (current.supersedes if link[1] == "Supersedes" else current.withdraws).extend(ids)
                current.link_lines += 1
            elif line.strip().startswith("Answer:"):
                current.has_answer = True
        elif line.strip() and not line[:1].isspace():
            # An unindented line that is not an entry header ends the entry above it, and it is no entry.
            current = None
            problems.append(
                Problem(
                    path,
                    line_number,
                    "decisions-format",
                    "a line after the first entry is not an entry header "
                    "(`- D-NNNN (YYYY-MM-DD): <question>`) or an indented line of an entry",
                )
            )

    def flag(entry: Decision, message: str) -> None:
        problems.append(Problem(path, entry.line, "decisions-format", f"{entry.identifier}: {message}"))

    previous_number = 0
    for entry in raw:
        try:
            datetime.date.fromisoformat(entry.date)
        except ValueError:
            flag(entry, "the date is not a calendar date")
        if not DECISION_ID.fullmatch(entry.identifier):
            flag(entry, "the id is not `D-` and four digits")
            continue
        number = int(entry.identifier[2:])
        if any(known.identifier == entry.identifier for known in entries):
            flag(entry, "the id repeats an earlier entry")
        elif number != previous_number + 1:
            flag(entry, f"the id does not count up by one (expected D-{previous_number + 1:04d})")
        previous_number = max(previous_number, number)
        if not entry.has_answer:
            flag(entry, "the entry has no `Answer:` line")
        if entry.supersedes and entry.withdraws:
            flag(entry, "the entry has both a `Supersedes:` and a `Withdraws:` line")
        elif entry.link_lines > 1:
            flag(entry, "the entry has more than one `Supersedes:` or `Withdraws:` line")
        earlier = {known.identifier for known in entries}
        for target in [*entry.supersedes, *entry.withdraws]:
            if target not in earlier:
                flag(entry, f"names {target}, which is not an earlier id in the file")
        entries.append(entry)
    return entries, problems


UNREADABLE = "the file cannot be read as UTF-8 text"


def read_utf8(path: Path) -> str | None:
    """Read a file as UTF-8 text.

    Args:
        path: The file to read.

    Returns:
        The file's text, or None when it cannot be opened or is not UTF-8.
    """
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def check_decisions(path: Path, lines: list[tuple[int, str]], decisions: Path) -> list[Problem]:
    """Report decision-uncited, decision-unknown, and decisions-format.

    Args:
        path: The spec file, used in the problem lines.
        lines: The spec's lines from outside_fences, with line numbers.
        decisions: The decisions file; a path that is not a file reads as no file.

    Returns:
        The problems found, none when the decisions file does not exist.
    """
    if not decisions.is_file():
        return []
    text = read_utf8(decisions)
    if text is None:
        return [Problem(decisions, 1, "decisions-format", UNREADABLE)]
    entries, problems = parse_decisions(decisions, text)
    known = {entry.identifier for entry in entries}
    tags = [
        (line_number, tag[1]) for line_number, line in lines for tag in DECISION_TAG.finditer(strip_code_spans(line))
    ]
    cited = {identifier for _, identifier in tags}
    retired = {target for entry in entries for target in [*entry.supersedes, *entry.withdraws]}
    problems.extend(
        Problem(path, line_number, "decision-unknown", f"tag [{identifier}] names an id not in {decisions.name}")
        for line_number, identifier in tags
        if identifier not in known
    )
    problems.extend(
        Problem(
            path,
            1,
            "decision-uncited",
            f"{entry.identifier} is cited by no tag and named by no Supersedes or Withdraws line",
        )
        for entry in entries
        if entry.identifier not in cited and entry.identifier not in retired and not entry.withdraws
    )
    return problems


def strip_code_spans(line: str) -> str:
    """Blank the text between paired backtick runs of equal length, keeping every other character in place.

    Args:
        line: One line of Markdown.

    Returns:
        The line with each inline code span replaced by spaces; text after an unpaired backtick run is kept.
    """
    return CODE_SPAN.sub(lambda span: " " * len(span.group()), line)


def upcoming_items(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Read the items of the `**Upcoming:**` list.

    Args:
        lines: The spec's lines from outside_fences, with line numbers.

    Returns:
        The line number and name of each item, for `- `, `* `, and `+ ` bullets alike; a lone `none` bullet
        is an empty list.
    """
    items: list[tuple[int, str]] = []
    in_list = False
    for line_number, line in lines:
        if line.startswith("## "):
            in_list = False
        elif LABEL_LINE.match(line):
            in_list = line.startswith(UPCOMING_LABEL)
        elif in_list and BULLET.match(line):
            name = line[2:].split(":", 1)[0].strip()
            items.append((line_number, name))
    if [name for _, name in items] == ["none"]:
        return []
    return items


def planned_markers(goals_lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Read the `Planned (ITEM):` markers of the Goals section.

    Args:
        goals_lines: The lines under `## Goals`, with line numbers.

    Returns:
        The line number and item name of each marker outside an inline code span.
    """
    return [
        (line_number, marker[1])
        for line_number, line in goals_lines
        for marker in PLANNED_MARKER.finditer(strip_code_spans(line))
    ]


def check_spec_rules(path: Path, lines: list[tuple[int, str]]) -> list[Problem]:
    """Report the spec.md rules at full strictness.

    Args:
        path: The spec file, used in the problem lines.
        lines: The spec's lines from outside_fences, with line numbers.

    Returns:
        The problems found; a pre-0.7 spec yields one warning and nothing else.
    """
    h2_headings = [(line_number, line) for line_number, line in lines if line.startswith("## ")]

    if not LAYOUT_HEADINGS & {heading for _, heading in h2_headings}:
        return [Problem(path, 1, "spec-pre-0.7", "pre-0.7 layout; section checks skipped", hard=False)]

    problems: list[Problem] = []

    # Canonical sections must keep their relative order; any other `## ` heading is ignored.
    furthest_position = -1
    for line_number, heading in h2_headings:
        if heading not in SPEC_SECTION_ORDER:
            continue
        position = SPEC_SECTION_ORDER.index(heading)
        if position < furthest_position:
            problems.append(
                Problem(path, line_number, "spec-section-order", f"'{heading}' is out of the canonical section order")
            )
        furthest_position = max(furthest_position, position)

    present = {heading for _, heading in h2_headings}
    problems.extend(
        Problem(path, 1, "spec-section-missing", f"'{heading}' is missing")
        for heading in SPEC_SECTION_ORDER
        if heading not in present
    )

    roadmap_line = next((number for number, heading in h2_headings if heading == "## Roadmap / phase log"), None)
    if roadmap_line is not None and not any(line.startswith(UPCOMING_LABEL) for _, line in lines):
        problems.append(
            Problem(
                path,
                roadmap_line,
                "roadmap-upcoming-missing",
                f"the Roadmap has no line that starts with {UPCOMING_LABEL} exactly, so its items are not read",
            )
        )

    problems.extend(check_tooling_pair(path, lines))

    # Goals shape rules; goals-phase-heading is the one warning.
    goals_start = next((line_number for line_number, heading in h2_headings if heading == "## Goals"), None)
    if goals_start is None:
        return problems

    problems.extend(check_goals(path, goals_start, goals_lines_of(lines), upcoming_items(lines)))
    return problems


def goals_lines_of(lines: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Collect the lines under `## Goals`.

    Args:
        lines: The spec's lines from outside_fences, with line numbers.

    Returns:
        The lines after the `## Goals` heading and before the next `## ` heading, with line numbers.
    """
    goals_lines: list[tuple[int, str]] = []
    in_goals = False
    for line_number, line in lines:
        if line.startswith("## "):
            in_goals = line == "## Goals"
        elif in_goals:
            goals_lines.append((line_number, line))
    return goals_lines


def spec_slice(text: str, item: str) -> str | None:
    """Cut the parts of spec.md a plan reads for one Upcoming item.

    The blocks are the Invariants, the tooling sections, the Deferred list through the end of the Roadmap, the
    Feature Status table, the rules every feature follows, each Goals entry with a `Planned (ITEM):` sentence for
    the item, and the Non-goals, in the order the spec holds them.

    Args:
        text: The spec's contents.
        item: The Upcoming item name; empty selects no Goals entry.

    Returns:
        The blocks joined by one blank line, or None when the item is not empty and no entry carries it.
    """
    lines = list(outside_fences(text))
    raw = text.splitlines()
    headings = [(number, len(match[1]), line.strip()) for number, line in lines if (match := HEADING.match(line))]

    def end_of(start: int, depth: int) -> int:
        return next((number for number, other, _ in headings if number > start and other <= depth), len(raw) + 1)

    spans = [(number, end_of(number, depth)) for number, depth, heading in headings if heading in SLICE_HEADINGS]

    entries = [entry for entry in read_entries(goals_lines_of(lines)) if item and item in entry.markers]
    if item and not entries:
        return None
    spans.extend((entry.line, end_of(entry.line, 3)) for entry in entries)

    roadmap = next(((number, depth) for number, depth, heading in headings if heading == ROADMAP_HEADING), None)
    if roadmap is not None:
        roadmap_end = end_of(*roadmap)
        deferred = next(
            (number for number, line in lines if roadmap[0] < number < roadmap_end and line.startswith(DEFERRED_LABEL)),
            None,
        )
        if deferred is not None:
            spans.append((deferred, roadmap_end))

    return "\n\n".join("\n".join(raw[start - 1 : end - 1]).rstrip() for start, end in sorted(spans))


def run_slice(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Print the slice of a spec.md, or the spec's hard problems when it fails a rule.

    Args:
        args: The parsed arguments; `slice` is the item and `paths` holds the one spec.
        parser: The argument parser, used to report a usage error.

    Returns:
        0 when the slice was printed, 1 on a hard problem or an item no entry carries.
    """
    if len(args.paths) != 1 or args.paths[0].name != "spec.md":
        parser.error("--slice takes exactly one path, and it must be named spec.md")
    path = args.paths[0]
    text = read_utf8(path) if path.is_file() else None
    if text is None:
        problem = (
            Problem(path, 1, "artifact-unreadable", UNREADABLE)
            if path.is_file()
            else Problem(path, 1, "artifact-missing", "file does not exist")
        )
        print(problem.render())
        return 1

    decisions = args.decisions if args.decisions is not None else path.parent / DEFAULT_DECISIONS
    hard = [problem for problem in check_spec(path, text, decisions) if problem.hard]
    if hard:
        for problem in hard:
            print(problem.render())
        return 1

    sliced = spec_slice(text, args.slice)
    if sliced is None:
        print(f"check-artifacts: no Goals entry carries a sentence planned for '{args.slice}'", file=sys.stderr)
        return 1
    print(sliced)
    return 0


def check_tooling_pair(path: Path, lines: list[tuple[int, str]]) -> list[Problem]:
    """Report a lone or empty quick-command line under `## Available tooling`.

    Args:
        path: The spec file, used in the problem lines.
        lines: The spec's lines from outside_fences, with line numbers.

    Returns:
        One problem per lone line and one per empty value.
    """
    quick: tuple[int, str] | None = None
    paths: tuple[int, str] | None = None
    in_section = False
    for line_number, line in lines:
        if line.startswith("## "):
            in_section = line.strip() == TOOLING_HEADING
        elif in_section and line.startswith(QUICK_LABEL):
            quick = (line_number, line.removeprefix(QUICK_LABEL).strip())
        elif in_section and line.startswith(PATHS_LABEL):
            paths = (line_number, line.removeprefix(PATHS_LABEL).strip(" ,"))

    problems: list[Problem] = []
    if quick is not None and paths is None:
        problems.append(Problem(path, quick[0], "tooling-quick-pair", f"add a {PATHS_LABEL} line, or remove this one"))
    if paths is not None and quick is None:
        problems.append(Problem(path, paths[0], "tooling-quick-pair", f"add a {QUICK_LABEL} line, or remove this one"))
    if quick is not None and not quick[1]:
        problems.append(Problem(path, quick[0], "tooling-quick-pair", f"write a command after {QUICK_LABEL}"))
    if paths is not None and not paths[1]:
        problems.append(Problem(path, paths[0], "tooling-quick-pair", f"write a glob after {PATHS_LABEL}"))
    return problems


def split_row(line: str) -> list[str]:
    """Split a Markdown table row into its trimmed cells.

    Args:
        line: One table row.

    Returns:
        The cell texts.
    """
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def read_entries(goals_lines: list[tuple[int, str]]) -> list[Entry]:
    """Read the feature entries under Goals.

    Args:
        goals_lines: The lines under `## Goals`, with line numbers.

    Returns:
        Each `### ` entry heading other than the status table and the rules heading, with its Planned item names.
    """
    entries: list[Entry] = []
    entry_bodies: list[list[tuple[int, str]]] = []
    inside_entry = False
    for line_number, line in goals_lines:
        if line.startswith("### "):
            # The status and rules headings are not entries, and their text belongs to no entry.
            inside_entry = line.strip() not in NOT_ENTRIES
            if inside_entry:
                entries.append(Entry(line_number, line.removeprefix("### ").strip(), []))
                entry_bodies.append([])
        elif inside_entry:
            entry_bodies[-1].append((line_number, line))

    for entry, body in zip(entries, entry_bodies, strict=True):
        entry.markers = [name for _, name in planned_markers(body)]
    return entries


def check_status_rows(
    path: Path, rows: list[StatusRow], entries: list[Entry], upcoming: list[tuple[int, str]]
) -> list[Problem]:
    """Compare the Feature Status rows with the Goals entries.

    Args:
        path: The spec file, used in the problem lines.
        rows: The table's body rows.
        entries: The Goals entries.
        upcoming: The Upcoming list's items, with line numbers.

    Returns:
        The status-row-no-entry, entry-no-status-row, and status-open-work problems.
    """
    problems: list[Problem] = []
    # Entries that share a heading share a row, so the row answers for the markers of all of them.
    markers_by_title: dict[str, list[str]] = {}
    for entry in entries:
        markers_by_title.setdefault(entry.title, []).extend(entry.markers)
    row_titles = {row.cells[0] for row in rows}
    upcoming_names = {name for _, name in upcoming}

    for row in rows:
        entry_markers = markers_by_title.get(row.cells[0])
        if entry_markers is None:
            problems.append(
                Problem(path, row.line, "status-row-no-entry", f"row '{row.cells[0]}' matches no entry heading")
            )

        # A short row has no Open Work cell, which reads as empty.
        open_work = row.cells[2] if len(row.cells) > 2 else ""
        listed = [token.strip() for token in open_work.split(",")]
        if not open_work:
            problems.append(Problem(path, row.line, "status-open-work", "Open Work cell is empty"))
            continue
        # `none` stands alone; inside a list every part must be an Upcoming name or an issue number.
        unknown = (
            []
            if open_work == "none"
            else [token for token in listed if token not in upcoming_names and not ISSUE_REFERENCE.fullmatch(token)]
        )
        if unknown:
            problems.append(
                Problem(
                    path,
                    row.line,
                    "status-open-work",
                    f"Open Work names '{', '.join(unknown)}', "
                    "which is not `none` alone, an Upcoming item, or an issue number",
                )
            )
        if entry_markers is not None:
            missing = [name for name in entry_markers if name not in listed]
            if missing:
                problems.append(
                    Problem(
                        path,
                        row.line,
                        "status-open-work",
                        f"Open Work does not list '{', '.join(missing)}', which the entry marks Planned",
                    )
                )

    problems.extend(
        Problem(path, entry.line, "entry-no-status-row", f"entry '{entry.title}' has no Feature Status row")
        for entry in entries
        if entry.title not in row_titles
    )
    return problems


def check_goals(
    path: Path, goals_start: int, goals_lines: list[tuple[int, str]], upcoming: list[tuple[int, str]]
) -> list[Problem]:
    """Report the Goals rules.

    Args:
        path: The spec file, used in the problem lines.
        goals_start: The line number of the `## Goals` heading.
        goals_lines: The lines under `## Goals`, with line numbers.
        upcoming: The Upcoming list's items, with line numbers.

    Returns:
        The problems found; goals-phase-heading is the one warning.
    """
    problems: list[Problem] = []
    status_heading_line = next((number for number, line in goals_lines if line.strip() == STATUS_HEADING), None)
    status_header = None
    status_rows: list[StatusRow] = []
    if status_heading_line is not None:
        status_header = next(
            ((number, line) for number, line in goals_lines if number > status_heading_line and line.startswith("|")),
            None,
        )
    if status_header is None:
        problems.append(Problem(path, goals_start, "goals-status-table", "Goals has no '### Feature Status' table"))
    else:
        columns = split_row(status_header[1])
        if columns == STATUS_COLUMNS:
            # The line after the header is the separator row; the body is the unbroken run of `|` lines after it.
            after_header = [(number, line) for number, line in goals_lines if number > status_header[0]]
            body = list(takewhile(lambda numbered: numbered[1].startswith("|"), after_header))[1:]
            status_rows = [StatusRow(number, split_row(line)) for number, line in body]
            problems.extend(check_status_rows(path, status_rows, read_entries(goals_lines), upcoming))
        else:
            problems.append(
                Problem(
                    path,
                    status_header[0],
                    "goals-status-columns",
                    f"Feature Status columns must be {', '.join(STATUS_COLUMNS)}",
                )
            )

    for line_number, line in goals_lines:
        if line.startswith("### ") and PHASE_HEADING.search(line):
            problems.append(
                Problem(
                    path,
                    line_number,
                    "goals-phase-heading",
                    "Goals headings name features, not versions, issues, or phases",
                    hard=False,
                )
            )
        visible = strip_code_spans(line)
        has_bad_planned = any(
            not PLANNED_MARKER.match(visible, match.start()) for match in PLANNED_START.finditer(visible)
        )
        if has_bad_planned or KNOWN_GAP_MISSING_COLON.search(visible):
            problems.append(
                Problem(path, line_number, "goals-marker", "marker must read 'Planned (ITEM):' or 'Known gap:'")
            )

    markers = planned_markers(goals_lines)
    upcoming_names = {name for _, name in upcoming}
    marker_names = {name for _, name in markers}
    for line_number, name in markers:
        if name not in upcoming_names:
            problems.append(
                Problem(
                    path, line_number, "planned-unknown-item", f"Planned marker names '{name}', not an Upcoming item"
                )
            )
    for line_number, name in upcoming:
        if RESERVED_NAME_CHARACTER.search(name):
            problems.append(
                Problem(
                    path,
                    line_number,
                    "upcoming-item-name",
                    f"Upcoming item name '{name}' holds a reserved character; "
                    "an Upcoming item name holds no backticks, parentheses, or commas, "
                    "because `Planned (ITEM):` and the Open Work list could not name it",
                )
            )
        elif name not in marker_names:
            problems.append(
                Problem(
                    path,
                    line_number,
                    "upcoming-unplanned",
                    f"Upcoming item '{name}' has no Planned sentence; write its sentences or move it to Deferred",
                )
            )

    return problems


def main(argv: Sequence[str] | None = None) -> int:
    """Check each artifact path and print its problems.

    Args:
        argv: Command-line arguments; sys.argv[1:] when None.

    Returns:
        1 when any hard failure was found, else 0.
    """
    parser = argparse.ArgumentParser(description="Check BPE artifacts (plan.md, todo.md, spec.md) against their rules.")
    parser.add_argument(
        "paths", nargs="+", type=Path, metavar="PATH", help="plan.md, todo.md, or spec.md files to check"
    )
    parser.add_argument(
        "--hard-only", action="store_true", help="print only hard failures; warnings are left out (exit code unchanged)"
    )
    parser.add_argument(
        "--decisions",
        type=Path,
        metavar="PATH",
        help="decisions file for spec.md checks; default .ai-sessions/decisions.md beside the spec",
    )
    parser.add_argument(
        "--slice",
        metavar="ITEM",
        help=(
            "print the Invariants, the tooling sections, the Deferred list, the Non-goals, the Feature Status table, "
            "the rules every feature follows, and each Goals entry that carries a sentence planned for ITEM; "
            "an empty ITEM prints no entry"
        ),
    )
    args = parser.parse_args(argv)
    if args.slice is not None:
        return run_slice(args, parser)

    problems: list[Problem] = []
    plan_cache: dict[Path, list[PlanSection]] = {}
    unreadable: set[Path] = set()

    for path in args.paths:
        if path.name not in {"plan.md", "todo.md", "spec.md"}:
            problems.append(Problem(path, 1, "artifact-type", "filename must be plan.md, todo.md, or spec.md"))
            continue
        if not path.is_file():
            problems.append(Problem(path, 1, "artifact-missing", "file does not exist"))
            continue

        text = read_utf8(path)
        if text is None:
            unreadable.add(path.resolve())
            problems.append(Problem(path, 1, "artifact-unreadable", UNREADABLE))
            continue
        if path.name == "plan.md":
            sections, plan_problems = parse_plan(path, text)
            plan_cache[path.resolve()] = sections
            problems.extend(sorted(plan_problems, key=lambda problem: problem.line))
            continue

        if path.name == "spec.md":
            decisions = args.decisions if args.decisions is not None else path.parent / DEFAULT_DECISIONS
            problems.extend(check_spec(path, text, decisions))
            continue

        # todo.md: compare against the plan.md beside it, parsing it silently when it was not given.
        plan_path = (path.parent / "plan.md").resolve()
        if plan_path not in plan_cache and plan_path not in unreadable and plan_path.is_file():
            plan_text = read_utf8(plan_path)
            if plan_text is None:
                unreadable.add(plan_path)
                problems.append(Problem(plan_path, 1, "artifact-unreadable", UNREADABLE))
            else:
                plan_cache[plan_path], _ = parse_plan(plan_path, plan_text)
        problems.extend(check_todo(path, text, plan_cache.get(plan_path)))

    for problem in problems:
        if problem.hard or not args.hard_only:
            print(problem.render())

    return 1 if any(problem.hard for problem in problems) else 0


if __name__ == "__main__":
    sys.exit(main())
