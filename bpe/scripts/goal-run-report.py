#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
# ABOUTME: Measures a /bpe:goal run from its session transcript and the subagent transcripts beside it.
# ABOUTME: Prints per-dispatch, by-kind, by-batch, found-after-finalize, and orchestrator tables.
"""Report dispatch counts, subagent cost, and orchestrator cost for a goal run.

Usage:
    goal-run-report.py SESSION_JSONL [--since ISO] [--until ISO] [--repo PATH]

SESSION_JSONL is the parent transcript at ~/.claude/projects/<project>/<session>.jsonl.
The subagent transcripts are read from <session>/subagents/agent-<agentId>.jsonl
next to it.
--since and --until are inclusive ISO 8601 UTC bounds (for example
2026-11-09T22:40:00Z) applied to dispatch and orchestrator timestamps. A bound
with no offset (2026-11-09T22:40:00) is read as UTC.
--repo PATH is the git repository the run committed to (default: the current
directory); only the Found After Finalize table reads it.
Only counts, token totals, times, agent types, models, and dispatch descriptions
are printed; message bodies never are.

Turns counts assistant transcript entries. Claude Code can split one API response
across several entries that share a message id, so the API responses column counts
the unique message ids among the same entries. Every other figure is summed per
entry, with no deduplication.

A SendMessage continuation resumes the same subagent, so its assistant turns land
in the same agent-<agentId>.jsonl as the Agent dispatch. Each assistant entry is
attributed to the one dispatch for that agent id whose window contains it. A
window opens at the dispatch's tool_use timestamp and closes at the next dispatch
to the same agent id, or at --until (or the end of the file) for the last one. The
parent transcript's tool_result arrives at launch (the dispatch is asynchronous),
so it cannot close a window. An entry before the first window or after --until is
attributed to no dispatch, for every dispatch alike. An Agent dispatch with no
continuations keeps its whole file up to --until.
A continuation's kind is the first word of its summary when that names a known
kind (implement, validate, re-validate, fix, finalize, sweep). Otherwise it is the
word on a "Mode: <word>" line in the message, then the first word of the message's
first non-empty line, then other. The message is read only to pick the kind and is
never printed or stored. The printed label is the summary, or the placeholder
"continuation". The "to" field may be an agentId or an agent name; a name is
resolved through the "name" input of the Agent dispatches. A continuation whose
target resolves to neither is kept, counted, and shown with its raw "to" value.

The By Batch table groups dispatches into batches. A batch opens at each
implement-kind Agent dispatch and holds every dispatch up to the next one, so no
batch name has to be parsed out of a description. A second implement dispatch with
no finalize between (a cold fallback) stays in the same batch. Dispatches before
the first implement form one batch named unassigned. Once no implement dispatch
follows, the first sweep-kind dispatch (or one to a final-validator agent) and
everything after it form one batch named sweep. A batch is named from the
top-level "batch" field of a findings JSON in one of its validators' hand-back reports,
otherwise batch-<n> in order. Columns:
    Batch               the name above.
    Implement dispatch  the implement dispatch's description.
    Passes              validator passes and final-sweep passes (a sweep-kind dispatch
                        to the step-executor is a fix, not a pass). A continuation is
                        never a pass. Review dispatches of one batch whose prompts carry
                        the same "Iteration: N" line are one pass, whatever sent them
                        again (a cold redispatch after a failed length-cap resend, a
                        redispatch after a stale block, a report-less validator sent
                        again, or a redispatch after a voided pass). A review dispatch
                        whose prompt has no Iteration line is a new pass unless its
                        previous dispatch in the batch is a continuation to a validator
                        agent (a length-cap resend that errored or returned no block).
                        A cold implement dispatch inside the batch starts the iterations
                        over, so a batch redone after a reset counts its passes again.
                        The prompt is read only for that number and is never printed.
    Pass 3              yes when Passes is 3 or more.
    Stop                every stop label in the batch's window, in order and comma-separated
                        (resume, checkpoint, or cap). The window runs from the batch's first
                        dispatch start to the next batch's first dispatch start; a message
                        counts when it holds the first line of the RESUME block, a line
                        starting "CHECKPOINT:", or "dispatch cap reached". A label repeated
                        with no dispatch of the batch started between the two messages is one
                        stop. Empty when the window has none. A batch that stopped and was
                        rerun in the same session shows the stops that interrupted it.
    Minutes             summed dispatch minutes.
    Cache-read, Output  summed token usage.
    Idle min            gaps over 10 minutes between the end of one dispatch (its last
                        subagent entry) and the start of the next, attributed to the
                        batch of the dispatch that ended.
The Orchestrator table adds Compactions (compact_boundary entries) and Stop-hook
rejections in span. A rejection is a goal_status attachment with met false that
follows an assistant message announcing a stop (the /goal evaluator turning down a
RESUME or CHECKPOINT stop), or a stop_hook_summary entry with preventedContinuation
true. A "not met" after an ordinary turn is the loop continuing and is not counted.
Each stop message is counted at most once, and the goal_status entry /goal writes
when a goal is set (sentinel true) is not a verdict on a turn and is never counted.

The Found After Finalize table counts block and warn findings raised by the final
sweep, by the batch that introduced the code. A batch's commit is the Commit: SHA
in its Finalize-Report. A subagent's final report reaches only the parent
transcript, so findings and commits are read there: in an interactive session as an
<agent-message from="<agentId>"> user entry, and in a headless run as the Agent
call's tool_result, after a "[Subagent hand-back]" line. A continuation's report reaches a
headless parent later, as a <task-notification> user entry keyed by its <task-id>.
A finding with a line goes to the batch whose commit
git blame names for that line; a finding without a line, or whose blame names no
batch commit, goes to the newest batch commit that touched the file; a finding in
a file no batch touched is unattributed. Info findings are not counted, and a
finding repeated across sweep passes (same file, line, and rule) counts once. A
--repo that is not a git repository prints a one-line note in place of the table.

Exit codes:
    0  Report written to stdout.
    1  The transcript path does not exist, or a bound is not a valid timestamp.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import textwrap
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator

JsonObject = dict[str, object]

KIND_BY_FIRST_WORD = {
    "implement": "implement",
    "validate": "validator",
    "re-validate": "validator",
    "fix": "fix",
    "finalize": "finalize",
    "sweep": "sweep",
}
MODE_LINE = re.compile(r"^\s*Mode:\s*(\S+)", re.IGNORECASE | re.MULTILINE)
# The pass number the orchestrator sends a validator or final-validator, such as "Iteration: 2" or "**Iteration:** 2".
ITERATION_LINE = re.compile(r"^[\s*-]*Iteration\**\s*[:=]\**\s*(\d+)", re.IGNORECASE | re.MULTILINE)
KIND_ORDER = ("implement", "validator", "fix", "finalize", "sweep", "other")
IDLE_GAP_MINUTES = 10
FINDINGS_BLOCK = re.compile(r"^[ \t]*```(?:findings|json)[ \t]*\n(.*?)\n[ \t]*```", re.DOTALL | re.MULTILINE)
AGENT_MESSAGE = re.compile(r'<agent-message from="([^"]+)">')
# The line the harness writes before a subagent's report in an Agent call's tool_result.
HAND_BACK_MARKER = "[Subagent hand-back]"
# A continued agent's report in a headless run: a user entry whose string content is a task-notification.
TASK_ID = re.compile(r"<task-id>([^<]+)</task-id>")
TASK_RESULT = re.compile(r"<result>(.*?)</result>", re.DOTALL)
COMMIT_LINE = re.compile(r"^\s*Commit:\s+([0-9a-f]{7,40})\b", re.MULTILINE)
CHECKPOINT_LINE = re.compile(r"^\s*CHECKPOINT:", re.MULTILINE)
# The first line of the "### RESUME" block in references/validator-protocol.md, or its heading.
RESUME_LINE = re.compile(r"^\s*(?:#+\s*RESUME\b|[-*]\s*Read the Failure or rule-violation reason above)", re.MULTILINE)
CAP_PHRASE = "dispatch cap reached"
COUNTED_SEVERITIES = ("block", "warn")
UNATTRIBUTED = "unattributed"
USAGE_FIELDS = (
    "input_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
    "output_tokens",
)


@dataclass
class Usage:
    """Token and activity totals for one transcript or one span of it."""

    turns: int = 0
    tools: int = 0
    input_tokens: int = 0
    cache_read: int = 0
    cache_create: int = 0
    output: int = 0
    message_ids: set[str] = field(default_factory=set)
    first: datetime | None = None
    last: datetime | None = None

    @property
    def responses(self) -> int:
        """Unique API responses among the entries summed so far."""
        return len(self.message_ids)

    @property
    def minutes(self) -> float:
        """Wall-clock minutes from the first to the last timestamp seen."""
        if self.first is None or self.last is None:
            return 0.0
        return (self.last - self.first).total_seconds() / 60


@dataclass
class Dispatch:
    """One Agent or SendMessage tool_use in the parent transcript."""

    start: datetime
    tool_use_id: str
    description: str
    subagent_type: str = "unknown"
    model: str = "unknown"
    agent_id: str | None = None
    name: str | None = None
    target: str | None = None
    continuation: bool = False
    kind: str = "other"
    iteration: int | None = None
    usage: Usage = field(default_factory=Usage)

    @property
    def end(self) -> datetime:
        """The timestamp of the dispatch's last subagent entry, or its start when it has none."""
        return self.usage.last or self.start


@dataclass
class Batch:
    """The dispatches between one implement dispatch and the next."""

    name: str
    implement: Dispatch | None = None
    dispatches: list[Dispatch] = field(default_factory=list)
    stop: str = ""
    idle_minutes: float = 0.0
    commit: str | None = None

    @property
    def implement_description(self) -> str:
        """The description of the dispatch that opened the batch, empty when none did."""
        return self.implement.description if self.implement else ""

    @property
    def passes(self) -> int:
        """Validator and final-sweep review passes in the batch.

        Review dispatches that carry the same iteration are one pass, because the playbook sends a
        validator again with the same iteration whenever the pass itself has to be redone. A cold
        implement dispatch inside the batch starts the count of iterations over, because a batch
        redone after a reset reviews a new tree from pass 1. A review dispatch with no iteration is
        a new pass unless it comes right after a continuation to a validator, which makes it the
        cold redispatch of a failed length-cap resend.
        """
        count = 0
        seen_iterations: set[int] = set()
        previous: Dispatch | None = None
        for dispatch in sorted(self.dispatches, key=lambda item: item.start):
            if dispatch.kind == "implement" and not dispatch.continuation:
                seen_iterations.clear()
            if is_review_pass(dispatch):
                if dispatch.iteration is not None:
                    new_pass = dispatch.iteration not in seen_iterations
                    seen_iterations.add(dispatch.iteration)
                else:
                    resent = previous is not None and previous.continuation and "validator" in previous.subagent_type
                    new_pass = not resent
                if new_pass:
                    count += 1
            previous = dispatch
        return count

    @property
    def pass_3(self) -> str:
        """yes when the batch needed three or more passes, otherwise no."""
        return "yes" if self.passes >= 3 else "no"

    @property
    def is_regular(self) -> bool:
        """True for a batch an implement dispatch opened, false for unassigned and sweep."""
        return self.implement is not None


@dataclass
class ParentEvents:
    """Counts, stop labels, and subagent hand-back reports read from the parent transcript, in span."""

    compactions: int = 0
    rejections: int = 0
    stops: list[tuple[datetime, str]] = field(default_factory=list)
    reports: dict[str, list[str]] = field(default_factory=dict)


def parse_timestamp(text: str) -> datetime:
    """Parse an ISO 8601 timestamp, accepting a trailing Z.

    Args:
        text: Timestamp such as 2026-11-09T22:40:00Z or one with milliseconds.
            A value with no offset is read as UTC.

    Returns:
        A timezone-aware datetime.

    Raises:
        ValueError: If the text is not an ISO 8601 timestamp.
    """
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def parse_entry_timestamp(value: object) -> datetime | None:
    """Parse a transcript entry's timestamp field without raising.

    Args:
        value: The raw timestamp field of an entry.

    Returns:
        A timezone-aware datetime, or None when the field is missing or will not parse.
    """
    if not isinstance(value, str):
        return None
    try:
        return parse_timestamp(value)
    except ValueError:
        return None


def get_str(mapping: JsonObject, key: str) -> str | None:
    """Read a string field.

    Args:
        mapping: Parsed JSON object.
        key: Field name.

    Returns:
        The value when it is a string, otherwise None.
    """
    value = mapping.get(key)
    return value if isinstance(value, str) else None


def get_dict(mapping: JsonObject, key: str) -> JsonObject:
    """Read an object field.

    Args:
        mapping: Parsed JSON object.
        key: Field name.

    Returns:
        The value when it is an object, otherwise an empty object.
    """
    value = mapping.get(key)
    return value if isinstance(value, dict) else {}


def get_int(mapping: JsonObject, key: str) -> int:
    """Read an integer field.

    Args:
        mapping: Parsed JSON object.
        key: Field name.

    Returns:
        The value when it is an integer, otherwise 0.
    """
    value = mapping.get(key)
    return value if isinstance(value, int) else 0


def read_entries(path: Path) -> Iterator[JsonObject]:
    """Stream the JSON object on each line of a transcript, skipping other lines.

    Args:
        path: Transcript file to read line by line.

    Yields:
        Each line that parses as a JSON object.
    """
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(entry, dict):
                yield entry


def content_blocks(entry: JsonObject) -> list[JsonObject]:
    """Return the content blocks of an entry's message, or an empty list.

    Args:
        entry: One transcript entry.

    Returns:
        The message content blocks when content is a list of objects.
    """
    content = get_dict(entry, "message").get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def add_assistant_entry(usage: Usage, entry: JsonObject, stamp: datetime) -> None:
    """Add one assistant entry's turn, tool_use blocks, and usage to a total.

    Args:
        usage: Running total to update in place.
        entry: An assistant transcript entry.
        stamp: The entry's parsed timestamp.
    """
    message = get_dict(entry, "message")
    raw_usage = get_dict(message, "usage")

    usage.turns += 1
    message_id = get_str(message, "id")
    if message_id:
        usage.message_ids.add(message_id)
    usage.tools += sum(1 for block in content_blocks(entry) if block.get("type") == "tool_use")
    usage.input_tokens += get_int(raw_usage, "input_tokens")
    usage.cache_read += get_int(raw_usage, "cache_read_input_tokens")
    usage.cache_create += get_int(raw_usage, "cache_creation_input_tokens")
    usage.output += get_int(raw_usage, "output_tokens")

    # Track the first and last timestamps for the minutes column.
    if usage.first is None or stamp < usage.first:
        usage.first = stamp
    if usage.last is None or stamp > usage.last:
        usage.last = stamp


def classify(description: str) -> str:
    """Classify a dispatch by the first word of its description.

    Args:
        description: The Agent tool_use description.

    Returns:
        implement, validator, fix, finalize, sweep, or other.
    """
    return kind_of_first_word(description) or "other"


def kind_of_first_word(text: str) -> str | None:
    """Map the first word of a text to a known dispatch kind.

    Args:
        text: A description, summary, or message line.

    Returns:
        The kind, or None when the text is empty or its first word is not a known kind.
    """
    words = text.split()
    if not words:
        return None
    return KIND_BY_FIRST_WORD.get(words[0].lower())


def classify_continuation(summary: str, message: str) -> str:
    """Classify a SendMessage continuation without keeping the message.

    Args:
        summary: The SendMessage summary, possibly empty.
        message: The SendMessage body, read only to pick a kind.

    Returns:
        The kind from the summary's first word, else a "Mode: <word>" line in the
        message, else the first word of the message's first non-empty line, else other.
    """
    kind = kind_of_first_word(summary)
    if kind:
        return kind
    mode_match = MODE_LINE.search(message)
    if mode_match:
        kind = KIND_BY_FIRST_WORD.get(mode_match.group(1).lower())
        if kind:
            return kind
    for line in message.splitlines():
        if line.strip():
            return kind_of_first_word(line) or "other"
    return "other"


def attribute_usage(session: Path, dispatches: list[Dispatch], until: datetime | None) -> None:
    """Add each subagent assistant entry to the dispatch whose window contains it.

    A window opens at a dispatch's start and closes at the next dispatch to the
    same agent id. Entries before the first window, or after until, belong to no
    dispatch and are dropped.

    Args:
        session: Parent transcript path; subagents live in <stem>/subagents/.
        dispatches: In-span dispatches with agent ids resolved, updated in place.
        until: Inclusive upper bound that closes the last window, or None.
    """
    by_agent: dict[str, list[Dispatch]] = {}
    for dispatch in dispatches:
        if dispatch.agent_id:
            by_agent.setdefault(dispatch.agent_id, []).append(dispatch)

    for agent_id, members in by_agent.items():
        members.sort(key=lambda dispatch: dispatch.start)
        starts = [dispatch.start for dispatch in members]
        path = session.with_suffix("") / "subagents" / f"agent-{agent_id}.jsonl"
        if not path.is_file():
            continue
        for entry in read_entries(path):
            stamp = parse_entry_timestamp(entry.get("timestamp"))
            if get_str(entry, "type") != "assistant" or stamp is None:
                continue
            if until is not None and stamp > until:
                continue
            index = bisect_right(starts, stamp) - 1
            if index >= 0:
                add_assistant_entry(members[index].usage, entry, stamp)


def scan_parent(session: Path, since: datetime | None, until: datetime | None) -> tuple[list[Dispatch], Usage]:
    """Stream the parent transcript once for dispatches and orchestrator usage.

    Args:
        session: Parent transcript path.
        since: Inclusive lower bound, or None for no lower bound.
        until: Inclusive upper bound, or None for no upper bound.

    Returns:
        The in-span dispatches (Agent first, then continuations, in file order)
        with agent ids and models filled in, and the orchestrator usage in span.
    """
    dispatches: list[Dispatch] = []
    by_tool_use: dict[str, Dispatch] = {}
    orchestrator = Usage()

    for entry in read_entries(session):
        stamp = parse_entry_timestamp(entry.get("timestamp"))
        if stamp is None:
            continue
        in_span = (since is None or stamp >= since) and (until is None or stamp <= until)

        entry_type = get_str(entry, "type")
        if entry_type == "assistant":
            if not in_span:
                continue
            add_assistant_entry(orchestrator, entry, stamp)
            for block in content_blocks(entry):
                if block.get("type") != "tool_use":
                    continue
                name = get_str(block, "name")
                tool_input = get_dict(block, "input")
                if name == "Agent":
                    dispatch = Dispatch(
                        start=stamp,
                        tool_use_id=get_str(block, "id") or "",
                        description=get_str(tool_input, "description") or "",
                        subagent_type=get_str(tool_input, "subagent_type") or "general-purpose",
                        name=get_str(tool_input, "name"),
                    )
                    dispatch.kind = classify(dispatch.description)
                    iteration_match = ITERATION_LINE.search(get_str(tool_input, "prompt") or "")
                    if iteration_match:
                        dispatch.iteration = int(iteration_match.group(1))
                elif name == "SendMessage":
                    summary = get_str(tool_input, "summary") or ""
                    dispatch = Dispatch(
                        start=stamp,
                        tool_use_id=get_str(block, "id") or "",
                        description=summary or "continuation",
                        target=get_str(tool_input, "to"),
                        continuation=True,
                    )
                    dispatch.kind = classify_continuation(summary, get_str(tool_input, "message") or "")
                else:
                    continue
                dispatches.append(dispatch)
                by_tool_use[dispatch.tool_use_id] = dispatch

        elif entry_type == "user":
            result = get_dict(entry, "toolUseResult")
            result_agent_id = get_str(result, "agentId")
            if not result_agent_id:
                continue
            for block in content_blocks(entry):
                if get_str(block, "type") != "tool_result":
                    continue
                answered_dispatch = by_tool_use.get(get_str(block, "tool_use_id") or "")
                if answered_dispatch is not None and not answered_dispatch.continuation:
                    answered_dispatch.agent_id = result_agent_id
                    answered_dispatch.model = get_str(result, "resolvedModel") or "unknown"

    return dispatches, orchestrator


def resolve_continuations(dispatches: list[Dispatch]) -> int:
    """Point each continuation at the agentId it addresses.

    The "to" value may be an agentId of a dispatch in the span or an agent name
    from an Agent dispatch's "name" input.

    Args:
        dispatches: The in-span dispatches, updated in place.

    Returns:
        The number of continuations whose target resolved to neither. A resolved
        continuation also takes the agent type and model of the dispatch it continues.
    """
    by_id: dict[str, Dispatch] = {}
    ids_by_name: dict[str, str] = {}
    for dispatch in dispatches:
        if dispatch.continuation or not dispatch.agent_id:
            continue
        by_id[dispatch.agent_id] = dispatch
        if dispatch.name:
            ids_by_name[dispatch.name] = dispatch.agent_id

    unresolved = 0
    for dispatch in dispatches:
        if not dispatch.continuation:
            continue
        target = dispatch.target or ""
        continued = by_id.get(ids_by_name.get(target, target))
        if continued is None:
            unresolved += 1
            continue
        dispatch.agent_id = continued.agent_id
        dispatch.subagent_type = continued.subagent_type
        dispatch.model = continued.model
    return unresolved


def classify_stop(text: str) -> str:
    """Label an orchestrator message by the kind of stop it announces.

    Args:
        text: The message text, read only to pick a label.

    Returns:
        cap, checkpoint, or resume; empty when the message announces none of them.
    """
    if CAP_PHRASE in text:
        return "cap"
    if CHECKPOINT_LINE.search(text):
        return "checkpoint"
    if RESUME_LINE.search(text):
        return "resume"
    return ""


def hand_back_text(text: str) -> str | None:
    """Extract the report from the text of a headless Agent tool_result.

    Args:
        text: The tool_result text.

    Returns:
        The report with the harness's two-space indentation removed, or None when the text
        has no hand-back line. The report ends at the first non-blank line that is not
        indented, which is where the agentId and usage trailer starts.
    """
    marker = text.find(HAND_BACK_MARKER)
    if marker < 0:
        return None
    _, _, after_preamble = text[marker:].partition("\n")
    indented: list[str] = []
    for line in after_preamble.splitlines():
        if line.strip() and not line.startswith(" "):
            break
        indented.append(line)
    return textwrap.dedent("\n".join(indented)).strip("\n")


def read_headless_reports(entry: JsonObject) -> list[tuple[str, str]]:
    """Read the subagent reports a headless user entry carries.

    Args:
        entry: One user entry of the parent transcript.

    Returns:
        (agent id, report text) pairs. An Agent call's tool_result gives one pair for each
        block whose text holds the hand-back line, keyed by the entry's toolUseResult agentId.
        A task-notification gives one pair, keyed by its task-id, when it has a result element.
    """
    content = get_dict(entry, "message").get("content")
    if isinstance(content, str):
        task = TASK_ID.search(content) if content.startswith("<task-notification>") else None
        result = TASK_RESULT.search(content)
        return [(task.group(1), result.group(1))] if task and result else []

    agent_id = get_str(get_dict(entry, "toolUseResult"), "agentId")
    if not agent_id:
        return []
    reports: list[tuple[str, str]] = []
    for block in content_blocks(entry):
        if get_str(block, "type") != "tool_result":
            continue
        result_parts = block.get("content")
        for part in result_parts if isinstance(result_parts, list) else []:
            body = hand_back_text(get_str(part, "text") or "") if isinstance(part, dict) else None
            if body is not None:
                reports.append((agent_id, body))
    return reports


def scan_parent_events(session: Path, since: datetime | None, until: datetime | None) -> ParentEvents:
    """Stream the parent transcript for compactions, stop-hook rejections, and stop labels.

    Args:
        session: Parent transcript path.
        since: Inclusive lower bound, or None for no lower bound.
        until: Inclusive upper bound, or None for no upper bound.

    Returns:
        The counts; for each in-span assistant message with text, its timestamp and stop label; and
        the hand-back reports each subagent sent to the parent, keyed by agent id. A subagent's
        final report reaches only the parent transcript: in an interactive session as a user entry
        that holds an <agent-message from="<agentId>"> frame, and in a headless run as the Agent
        call's tool_result after a "[Subagent hand-back]" line. A SendMessage continuation's
        report arrives as a user entry whose string content is a <task-notification>, keyed by
        its <task-id>, once for each time the agent stops.
    """
    events = ParentEvents()
    last_label = ""
    for entry in read_entries(session):
        stamp = parse_entry_timestamp(entry.get("timestamp"))
        if stamp is None or (since is not None and stamp < since) or (until is not None and stamp > until):
            continue
        entry_type = get_str(entry, "type")
        if entry_type == "assistant":
            texts = [get_str(block, "text") or "" for block in content_blocks(entry) if block.get("type") == "text"]
            if texts:
                last_label = classify_stop("\n".join(texts))
                events.stops.append((stamp, last_label))
        elif entry_type == "user":
            content = get_dict(entry, "message").get("content")
            frame = AGENT_MESSAGE.search(content) if isinstance(content, str) else None
            if frame and isinstance(content, str):
                events.reports.setdefault(frame.group(1), []).append(content)
            for agent_id, body in read_headless_reports(entry):
                events.reports.setdefault(agent_id, []).append(body)
        elif entry_type == "system":
            subtype = get_str(entry, "subtype")
            if subtype == "compact_boundary":
                events.compactions += 1
            elif subtype == "stop_hook_summary" and entry.get("preventedContinuation") is True:
                events.rejections += 1
        elif entry_type == "attachment":
            # The /goal evaluator's verdict. "Not met" right after a stop message is a rejected stop.
            # The entry written when a goal is set (sentinel true) judges no turn and is skipped.
            verdict = get_dict(entry, "attachment")
            if get_str(verdict, "type") != "goal_status" or verdict.get("sentinel") is True:
                continue
            if verdict.get("met") is False and last_label:
                events.rejections += 1
            last_label = ""
    events.stops.sort(key=lambda item: item[0])
    return events


def parse_findings(text: str) -> JsonObject | None:
    """Parse the last fenced findings block in a validator reply.

    Args:
        text: The reply text.

    Returns:
        The findings object, or None when there is no block or it is not a JSON object.
    """
    blocks = FINDINGS_BLOCK.findall(text)
    if not blocks:
        return None
    try:
        parsed = json.loads(blocks[-1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def final_findings(events: ParentEvents, dispatch: Dispatch) -> JsonObject | None:
    """Read the findings block a validator dispatch reported.

    Args:
        events: The parent events, holding each subagent's hand-back reports.
        dispatch: A dispatch with an agent id.

    Returns:
        The findings object from the agent's newest report that holds one, or None.
    """
    for report in reversed(events.reports.get(dispatch.agent_id or "", [])):
        findings = parse_findings(report)
        if findings:
            return findings
    return None


def is_review_pass(dispatch: Dispatch) -> bool:
    """Tell whether a dispatch is a validator pass or a final sweep pass.

    A sweep-kind dispatch counts unless it went to the step-executor, because a
    description such as "Sweep fix iter 1" names the executor's fix of a sweep.
    A dispatch to a validator agent counts whatever its description says, because
    "Final sweep iter 1" has no known first word.

    Args:
        dispatch: One dispatch.

    Returns:
        True for a validator-kind dispatch, a sweep-kind dispatch to a reviewer, or a dispatch to a validator agent.
        False for every continuation: a message sent back to a validator, such as a request to shorten a block
        that failed a length cap, is part of the pass it answers.
    """
    if dispatch.continuation:
        return False
    if dispatch.kind == "validator" or "validator" in dispatch.subagent_type:
        return True
    return dispatch.kind == "sweep" and "step-executor" not in dispatch.subagent_type


def is_sweep_dispatch(dispatch: Dispatch) -> bool:
    """Tell whether a dispatch is a final sweep pass.

    Args:
        dispatch: One dispatch.

    Returns:
        True for a sweep-kind dispatch or one to a final-validator agent.
    """
    return dispatch.kind == "sweep" or "final-validator" in dispatch.subagent_type


def group_batches(dispatches: list[Dispatch]) -> list[Batch]:
    """Group dispatches into batches in start order.

    Args:
        dispatches: Every in-span dispatch.

    Returns:
        The batches. Names are empty for a batch an implement dispatch opened; naming
        happens in name_batches because it reads subagent transcripts.
    """
    ordered = sorted(dispatches, key=lambda dispatch: dispatch.start)
    last_implement = max(
        (index for index, dispatch in enumerate(ordered) if dispatch.kind == "implement" and not dispatch.continuation),
        default=-1,
    )
    sweep_start = next(
        (index for index in range(last_implement + 1, len(ordered)) if is_sweep_dispatch(ordered[index])),
        len(ordered),
    )

    batches: list[Batch] = []
    current: Batch | None = None
    finalized = False
    for dispatch in ordered[:sweep_start]:
        opens = dispatch.kind == "implement" and not dispatch.continuation
        if opens and (current is None or current.implement is None or finalized):
            current = Batch(name="", implement=dispatch)
            batches.append(current)
            finalized = False
        elif current is None:
            current = Batch(name="unassigned")
            batches.append(current)
        current.dispatches.append(dispatch)
        finalized = finalized or dispatch.kind == "finalize"
    if sweep_start < len(ordered):
        batches.append(Batch(name="sweep", dispatches=ordered[sweep_start:]))
    return batches


def name_batches(events: ParentEvents, batches: list[Batch]) -> None:
    """Name each implement-led batch from its findings, else batch-<n> in order.

    Args:
        events: The parent events, holding each validator's findings report.
        batches: The batches from group_batches, updated in place.
    """
    ordinal = 0
    for batch in batches:
        if not batch.is_regular:
            continue
        ordinal += 1
        batch.name = f"batch-{ordinal}"
        for dispatch in batch.dispatches:
            findings = final_findings(events, dispatch) if dispatch.kind == "validator" else None
            named = get_str(findings, "batch") if findings else None
            if named:
                batch.name = named
                break


def find_commit(events: ParentEvents, batch: Batch) -> str | None:
    """Find the short SHA in the batch's last Finalize-Report.

    Args:
        events: The parent events, holding each subagent's hand-back reports.
        batch: One batch.

    Returns:
        The SHA from the last "Commit:" line the batch's agents reported, or None.
    """
    commit = None
    agent_ids = dict.fromkeys(dispatch.agent_id for dispatch in batch.dispatches if dispatch.agent_id)
    for agent_id in agent_ids:
        for report in events.reports.get(agent_id, []):
            matches = COMMIT_LINE.findall(report)
            if matches:
                commit = matches[-1]
    return commit


def add_idle_minutes(batches: list[Batch]) -> None:
    """Attribute each idle gap to the batch of the dispatch that ended before it.

    Args:
        batches: The batches, updated in place.
    """
    batch_of = {id(dispatch): batch for batch in batches for dispatch in batch.dispatches}
    ordered = sorted((dispatch for batch in batches for dispatch in batch.dispatches), key=lambda item: item.start)
    for earlier, later in zip(ordered, ordered[1:], strict=False):
        gap = (later.start - earlier.end).total_seconds() / 60
        if gap > IDLE_GAP_MINUTES:
            batch_of[id(earlier)].idle_minutes += gap


def stops_in_window(
    events: ParentEvents, start: datetime, end: datetime | None, dispatch_starts: list[datetime]
) -> str:
    """List the stop labels of a batch's window.

    Args:
        events: The parent events, holding each stop message's timestamp and label.
        start: When the batch's first dispatch started; a stop must come after it.
        end: When the next batch's first dispatch started, or None for the last batch.
        dispatch_starts: When each dispatch of the batch started.

    Returns:
        The labels in order, comma-separated. A label equal to the previous kept one is dropped
        when no dispatch of the batch started between the two messages.
    """
    kept: list[tuple[datetime, str]] = []
    for stamp, label in events.stops:
        if not label or stamp <= start or (end is not None and stamp >= end):
            continue
        if kept and kept[-1][1] == label and not any(kept[-1][0] < begun < stamp for begun in dispatch_starts):
            continue
        kept.append((stamp, label))
    return ", ".join(label for _, label in kept)


def build_batches(dispatches: list[Dispatch], events: ParentEvents) -> list[Batch]:
    """Group, name, and measure the batches of a run.

    Args:
        dispatches: In-span dispatches with agent ids resolved.
        events: The parent events from scan_parent_events.

    Returns:
        The batches with names, commits, stops, and idle minutes filled in.
    """
    batches = group_batches(dispatches)
    name_batches(events, batches)
    starts = [min(dispatch.start for dispatch in batch.dispatches) for batch in batches]
    for index, batch in enumerate(batches):
        if batch.is_regular:
            batch.commit = find_commit(events, batch)

        # A stop belongs to the batch it interrupts or ends: from its first dispatch to the next batch's first.
        next_start = starts[index + 1] if index + 1 < len(batches) else None
        batch.stop = stops_in_window(events, starts[index], next_start, [item.start for item in batch.dispatches])
    add_idle_minutes(batches)
    return batches


def run_git(repo: Path, *args: str) -> str | None:
    """Run git in a repository.

    Args:
        repo: Repository directory.
        *args: Git arguments.

    Returns:
        Stdout, or None when git is missing or exits non-zero.
    """
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None


def batch_for_sha(sha: str, commits: dict[str, str]) -> str | None:
    """Look up the batch whose commit a full SHA names.

    Args:
        sha: A full or short commit SHA.
        commits: Short commit SHA mapped to batch name.

    Returns:
        The batch name, or None when no batch committed it.
    """
    return next((name for short, name in commits.items() if sha.startswith(short)), None)


def attribute_finding(repo: Path, last_sha: str, commits: dict[str, str], item: JsonObject) -> str:
    """Pick the batch that introduced the code a finding names.

    Args:
        repo: Repository directory.
        last_sha: The newest batch commit; blame and log start from it.
        commits: Short commit SHA mapped to batch name.
        item: One finding object.

    Returns:
        A batch name, or unattributed.
    """
    path = get_str(item, "file") or ""
    line = item.get("line")
    if isinstance(line, int) and not isinstance(line, bool):
        blamed = run_git(repo, "blame", "-L", f"{line},{line}", "--porcelain", last_sha, "--", path)
        name = batch_for_sha(blamed.split()[0], commits) if blamed and blamed.split() else None
        if name:
            return name
    history = run_git(repo, "log", "--format=%H", last_sha, "--", path) or ""
    return next((name for sha in history.split() if (name := batch_for_sha(sha, commits))), UNATTRIBUTED)


def attribute_findings(repo: Path, batches: list[Batch], findings: list[JsonObject]) -> dict[str, tuple[int, int]]:
    """Count block and warn findings per batch that introduced the code.

    Args:
        repo: Repository directory.
        batches: The batches; those with a commit are candidates.
        findings: Finding objects; info findings are skipped.

    Returns:
        Batch name (or unattributed) mapped to (block count, warn count), with a row for
        every batch that has a commit.
    """
    committed = [batch for batch in batches if batch.is_regular and batch.commit]
    counts: dict[str, list[int]] = {batch.name: [0, 0] for batch in committed}
    counts[UNATTRIBUTED] = [0, 0]
    commits = {batch.commit: batch.name for batch in committed if batch.commit}
    last_sha = committed[-1].commit if committed else None
    for item in findings:
        severity = get_str(item, "severity")
        if severity not in COUNTED_SEVERITIES:
            continue
        owner = attribute_finding(repo, last_sha, commits, item) if last_sha else UNATTRIBUTED
        counts[owner][COUNTED_SEVERITIES.index(severity)] += 1
    return {name: (block, warn) for name, (block, warn) in counts.items()}


def sweep_findings(events: ParentEvents, batches: list[Batch]) -> list[JsonObject]:
    """Collect the findings the final sweep raised, once each across its passes.

    Args:
        events: The parent events, holding each reviewer's findings report.
        batches: The batches; the one named sweep holds the sweep passes.

    Returns:
        Finding objects, deduplicated on file, line, and rule.
    """
    seen: set[tuple[object, object, object]] = set()
    collected: list[JsonObject] = []
    for batch in batches:
        if batch.name != "sweep":
            continue
        for dispatch in batch.dispatches:
            findings = final_findings(events, dispatch) if is_review_pass(dispatch) else None
            raw = findings.get("findings") if findings else None
            for item in raw if isinstance(raw, list) else []:
                if not isinstance(item, dict):
                    continue
                key = (item.get("file"), item.get("line"), item.get("rule"))
                if key not in seen:
                    seen.add(key)
                    collected.append(item)
    return collected


def count_found_after_finalize(repo: Path, events: ParentEvents, batches: list[Batch]) -> dict[str, tuple[int, int]]:
    """Count sweep findings per batch that introduced the code.

    Args:
        repo: Repository directory.
        events: The parent events, holding each subagent's hand-back reports.
        batches: The batches of the run.

    Returns:
        Batch name (or unattributed) mapped to (block count, warn count).
    """
    return attribute_findings(repo, batches, sweep_findings(events, batches))


def print_by_batch(batches: list[Batch]) -> None:
    """Print the By Batch table.

    Args:
        batches: The batches of the run.
    """
    print("## By Batch")
    print()
    rows = [
        [
            batch.name,
            batch.implement_description,
            str(batch.passes),
            batch.pass_3,
            batch.stop,
            f"{sum(dispatch.usage.minutes for dispatch in batch.dispatches):.1f}",
            f"{sum(dispatch.usage.cache_read for dispatch in batch.dispatches):,}",
            f"{sum(dispatch.usage.output for dispatch in batch.dispatches):,}",
            f"{batch.idle_minutes:.1f}",
        ]
        for batch in batches
    ]
    print_table(
        ["Batch", "Implement dispatch", "Passes", "Pass 3", "Stop", "Minutes", "Cache-read", "Output", "Idle min"],
        rows,
    )


def print_found_after_finalize(repo: Path, events: ParentEvents, batches: list[Batch]) -> None:
    """Print the Found After Finalize table, or a note when repo is not a git repository.

    Args:
        repo: Repository directory.
        events: The parent events, holding each subagent's hand-back reports.
        batches: The batches of the run.
    """
    print("## Found After Finalize")
    print()
    if run_git(repo, "rev-parse", "--git-dir") is None:
        print(f"Skipped: {repo} is not a git repository.")
        return
    counts = count_found_after_finalize(repo, events, batches)
    print_table(["Batch", "Block", "Warn"], [[name, str(block), str(warn)] for name, (block, warn) in counts.items()])


def format_row(cells: list[str]) -> str:
    """Join cells into one Markdown table row.

    Args:
        cells: Already formatted cell text.

    Returns:
        A pipe-delimited row.
    """
    return "| " + " | ".join(cells) + " |"


def print_table(headers: list[str], rows: list[list[str]]) -> None:
    """Print a Markdown table.

    Args:
        headers: Column titles.
        rows: Cell text per row.
    """
    print(format_row(headers))
    print(format_row(["---"] * len(headers)))
    for row in rows:
        print(format_row(row))


def main(argv: list[str] | None = None) -> int:
    """Run the report.

    Args:
        argv: Command-line arguments, or None to use sys.argv.

    Returns:
        The process exit code.
    """
    parser = argparse.ArgumentParser(description="Report dispatch counts and token cost for a /bpe:goal run.")
    parser.add_argument("session", type=Path, help="parent session transcript (.jsonl)")
    parser.add_argument(
        "--since",
        help="inclusive lower bound, ISO 8601 UTC such as 2026-11-09T22:40:00Z (no offset is read as UTC)",
    )
    parser.add_argument(
        "--until",
        help="inclusive upper bound, ISO 8601 UTC such as 2026-11-10T01:00:00Z (no offset is read as UTC)",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path(),
        help="git repository the run committed to, read for Found After Finalize (default: current directory)",
    )
    args = parser.parse_args(argv)

    if not args.session.is_file():
        sys.stderr.write(f"goal-run-report: transcript not found: {args.session}\n")
        return 1

    try:
        since = parse_timestamp(args.since) if args.since else None
        until = parse_timestamp(args.until) if args.until else None
    except ValueError as error:
        sys.stderr.write(f"goal-run-report: invalid timestamp: {error}\n")
        return 1

    dispatches, orchestrator = scan_parent(args.session, since, until)
    unresolved = resolve_continuations(dispatches)

    attribute_usage(args.session, dispatches, until)

    print("## Per-Dispatch")
    print()
    rows = [
        [
            dispatch.start.strftime("%H:%M"),
            dispatch.subagent_type + continuation_label(dispatch),
            dispatch.model,
            dispatch.kind,
            dispatch.description,
            f"{dispatch.usage.minutes:.1f}",
            f"{dispatch.usage.turns:,}",
            f"{dispatch.usage.responses:,}",
            f"{dispatch.usage.tools:,}",
            f"{dispatch.usage.cache_read:,}",
            f"{dispatch.usage.cache_create:,}",
            f"{dispatch.usage.output:,}",
        ]
        for dispatch in dispatches
    ]
    print_table(
        [
            "Start (UTC)",
            "Agent",
            "Model",
            "Kind",
            "Dispatch",
            "Min",
            "Turns",
            "API responses",
            "Tools",
            "Cache-read",
            "Cache-create",
            "Output",
        ],
        rows,
    )

    print()
    print("## By Kind")
    print()
    kind_rows: list[list[str]] = []
    total = Usage()
    total_count = 0
    for kind in KIND_ORDER:
        members = [dispatch for dispatch in dispatches if dispatch.kind == kind]
        if not members:
            continue
        minutes = sum(dispatch.usage.minutes for dispatch in members)
        cache_read = sum(dispatch.usage.cache_read for dispatch in members)
        cache_create = sum(dispatch.usage.cache_create for dispatch in members)
        output = sum(dispatch.usage.output for dispatch in members)
        total.cache_read += cache_read
        total.cache_create += cache_create
        total.output += output
        total_count += len(members)
        kind_rows.append(
            [
                kind,
                f"{len(members):,}",
                f"{minutes:.1f}",
                f"{cache_read:,}",
                f"{cache_create:,}",
                f"{output:,}",
            ]
        )
    kind_rows.append(
        [
            "all subagents",
            f"{total_count:,}",
            f"{sum(dispatch.usage.minutes for dispatch in dispatches):.1f}",
            f"{total.cache_read:,}",
            f"{total.cache_create:,}",
            f"{total.output:,}",
        ]
    )
    print_table(
        ["Kind", "Dispatches", "Minutes", "Cache-read", "Cache-create", "Output"],
        kind_rows,
    )

    events = scan_parent_events(args.session, since, until)
    batches = build_batches(dispatches, events)
    print()
    print_by_batch(batches)
    print()
    print_found_after_finalize(args.repo, events, batches)

    print()
    print("## Orchestrator")
    print()
    print_table(
        [
            "Assistant turns",
            "API responses",
            "Cache-read",
            "Cache-create",
            "Output",
            "Compactions",
            "Stop-hook rejections",
        ],
        [
            [
                f"{orchestrator.turns:,}",
                f"{orchestrator.responses:,}",
                f"{orchestrator.cache_read:,}",
                f"{orchestrator.cache_create:,}",
                f"{orchestrator.output:,}",
                f"{events.compactions:,}",
                f"{events.rejections:,}",
            ]
        ],
    )
    if unresolved:
        print()
        print(f"Continuations with an unresolved target: {unresolved}")
    return 0


def continuation_label(dispatch: Dispatch) -> str:
    """Return the Agent column suffix for a dispatch.

    Args:
        dispatch: One dispatch.

    Returns:
        An empty string for an Agent dispatch, otherwise the continuation marker,
        with the raw "to" value when the target did not resolve.
    """
    if not dispatch.continuation:
        return ""
    if dispatch.agent_id is None:
        return f" (continuation, unresolved to={dispatch.target})"
    return " (continuation)"


if __name__ == "__main__":
    sys.exit(main())
