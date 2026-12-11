# ABOUTME: Tests for dispatch usage attribution in bpe/scripts/goal-run-report.py.
# ABOUTME: Loads the script by path because its hyphenated filename cannot be imported by name.
"""Tests for how goal-run-report.py attributes subagent usage to Agent and SendMessage dispatches."""

import importlib.util
import json
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Protocol

import pytest

REPORT_PATH = Path(__file__).resolve().parent.parent / "bpe" / "scripts" / "goal-run-report.py"
AGENT_ID = "aaaa1111"
BASE_HOUR = 10


@pytest.fixture(scope="module")
def report() -> ModuleType:
    """Load goal-run-report.py as a module.

    Returns:
        The executed module object.

    Raises:
        ImportError: When the script cannot be located for loading.
    """
    spec = importlib.util.spec_from_file_location("goal_run_report", REPORT_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {REPORT_PATH}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so register before executing.
    sys.modules["goal_run_report"] = module
    spec.loader.exec_module(module)
    return module


def stamp(minute: int, second: int = 0) -> str:
    """Build a UTC timestamp string inside the fixture hour.

    Args:
        minute: Minute of the hour.
        second: Second of the minute.

    Returns:
        An ISO 8601 timestamp ending in Z.
    """
    return f"2026-11-11T{BASE_HOUR:02d}:{minute:02d}:{second:02d}.000Z"


def agent_call(minute: int, call_id: str, description: str) -> dict[str, object]:
    """Build a parent assistant entry holding an Agent tool_use.

    Args:
        minute: Minute of the fixture hour.
        call_id: The tool_use id.
        description: The dispatch description.

    Returns:
        A transcript entry.
    """
    block = {
        "type": "tool_use",
        "id": call_id,
        "name": "Agent",
        "input": {"description": description, "subagent_type": "bpe:step-executor"},
    }
    return {"type": "assistant", "timestamp": stamp(minute), "message": {"id": f"m-{call_id}", "content": [block]}}


def agent_result(minute: int, call_id: str) -> dict[str, object]:
    """Build the immediate async tool_result that carries the agent id.

    Args:
        minute: Minute of the fixture hour.
        call_id: The tool_use id being answered.

    Returns:
        A transcript entry.
    """
    return {
        "type": "user",
        "timestamp": stamp(minute, 1),
        "toolUseResult": {"agentId": AGENT_ID, "resolvedModel": "test-model"},
        "message": {"content": [{"type": "tool_result", "tool_use_id": call_id}]},
    }


def send_call(minute: int, call_id: str, summary: str) -> dict[str, object]:
    """Build a parent assistant entry holding a SendMessage tool_use.

    Args:
        minute: Minute of the fixture hour.
        call_id: The tool_use id.
        summary: The continuation summary.

    Returns:
        A transcript entry.
    """
    block = {
        "type": "tool_use",
        "id": call_id,
        "name": "SendMessage",
        "input": {"to": AGENT_ID, "summary": summary, "message": "Mode: fix"},
    }
    return {"type": "assistant", "timestamp": stamp(minute), "message": {"id": f"m-{call_id}", "content": [block]}}


def sub_turn(minute: int, second: int, cache_read: int = 100, output: int = 10) -> dict[str, object]:
    """Build one subagent assistant entry with usage.

    Args:
        minute: Minute of the fixture hour.
        second: Second of the minute.
        cache_read: Cache-read tokens to record.
        output: Output tokens to record.

    Returns:
        A transcript entry.
    """
    usage = {"cache_read_input_tokens": cache_read, "output_tokens": output}
    return {
        "type": "assistant",
        "timestamp": stamp(minute, second),
        "message": {"id": f"s-{minute}-{second}", "usage": usage, "content": [{"type": "text", "text": "x"}]},
    }


def write_lines(path: Path, entries: Sequence[dict[str, object]]) -> None:
    """Write entries as JSON lines, creating parent directories.

    Args:
        path: File to write.
        entries: Entries to serialize, one per line.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")


def build_session(tmp_path: Path, parent: Sequence[dict[str, object]], sub: Sequence[dict[str, object]]) -> Path:
    """Write a parent transcript and the subagent transcript beside it.

    Args:
        tmp_path: Test directory.
        parent: Parent transcript entries.
        sub: Entries for the subagent transcript of AGENT_ID.

    Returns:
        The parent transcript path.
    """
    session = tmp_path / "session.jsonl"
    write_lines(session, parent)
    write_lines(tmp_path / "session" / "subagents" / f"agent-{AGENT_ID}.jsonl", sub)
    return session


def warm_batch() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build an implement dispatch with two SendMessage continuations.

    Returns:
        The parent entries and the subagent entries.
    """
    parent = [
        agent_call(0, "t1", "Implement batch x"),
        agent_result(0, "t1"),
        send_call(10, "t2", "Fix pass 1"),
        send_call(20, "t3", "Finalize batch x"),
    ]
    sub = [
        sub_turn(1, 0, cache_read=100),
        sub_turn(2, 0, cache_read=200),
        sub_turn(11, 0, cache_read=300),
        sub_turn(21, 0, cache_read=400),
        sub_turn(23, 0, cache_read=500),
    ]
    return parent, sub


class TestContinuationAttribution:
    """A SendMessage continuation owns the entries between its start and the next dispatch."""

    def test_three_rows_sum_to_the_file_total(self, report: ModuleType, tmp_path: Path) -> None:
        parent, sub = warm_batch()
        session = build_session(tmp_path, parent, sub)

        dispatches, _ = report.scan_parent(session, None, None)
        report.resolve_continuations(dispatches)
        report.attribute_usage(session, dispatches, None)

        assert [dispatch.usage.cache_read for dispatch in dispatches] == [300, 300, 900]
        assert sum(dispatch.usage.cache_read for dispatch in dispatches) == 1500
        assert sum(dispatch.usage.turns for dispatch in dispatches) == 5

    def test_each_entry_goes_to_the_window_that_contains_it(self, report: ModuleType, tmp_path: Path) -> None:
        parent, sub = warm_batch()
        session = build_session(tmp_path, parent, sub)

        dispatches, _ = report.scan_parent(session, None, None)
        report.resolve_continuations(dispatches)
        report.attribute_usage(session, dispatches, None)

        assert [dispatch.usage.turns for dispatch in dispatches] == [2, 1, 2]
        assert dispatches[2].usage.minutes == pytest.approx(2.0)

    def test_entry_outside_every_window_is_not_attributed(self, report: ModuleType, tmp_path: Path) -> None:
        parent, sub = warm_batch()
        sub = [*sub, sub_turn(25, 0, cache_read=7000)]
        later = datetime(2026, 11, 11, BASE_HOUR, 22, tzinfo=UTC)
        session = build_session(tmp_path, parent, sub)

        dispatches, _ = report.scan_parent(session, None, None)
        report.resolve_continuations(dispatches)
        report.attribute_usage(session, dispatches, later)

        assert sum(dispatch.usage.cache_read for dispatch in dispatches) == 100 + 200 + 300 + 400
        assert dispatches[0].usage.cache_read == 300

    def test_cold_dispatch_without_continuations_keeps_the_whole_file(self, report: ModuleType, tmp_path: Path) -> None:
        parent = [agent_call(0, "t1", "Implement batch x"), agent_result(0, "t1")]
        sub = [sub_turn(1, 0, cache_read=100), sub_turn(2, 0, cache_read=200), sub_turn(40, 0, cache_read=50)]
        session = build_session(tmp_path, parent, sub)

        dispatches, _ = report.scan_parent(session, None, None)
        report.resolve_continuations(dispatches)
        report.attribute_usage(session, dispatches, None)

        assert len(dispatches) == 1
        assert dispatches[0].usage.cache_read == 350
        assert dispatches[0].usage.turns == 3

    def test_cold_dispatch_drops_entries_after_until(self, report: ModuleType, tmp_path: Path) -> None:
        parent = [agent_call(0, "t1", "Implement batch x"), agent_result(0, "t1")]
        sub = [sub_turn(1, 0, cache_read=100), sub_turn(40, 0, cache_read=50)]
        session = build_session(tmp_path, parent, sub)
        until = datetime(2026, 11, 11, BASE_HOUR, 30, tzinfo=UTC)

        dispatches, _ = report.scan_parent(session, None, None)
        report.resolve_continuations(dispatches)
        report.attribute_usage(session, dispatches, until)

        assert dispatches[0].usage.cache_read == 100
        assert dispatches[0].usage.turns == 1


class RunBuilder:
    """Builds a parent transcript and one subagent transcript per dispatch."""

    def __init__(self) -> None:
        self.parent: list[dict[str, object]] = []
        self.subs: dict[str, list[dict[str, object]]] = {}
        self.count = 0

    def dispatch(
        self,
        minute: int,
        description: str,
        *,
        agent_type: str = "bpe:step-executor",
        end: int | None = None,
        text: str = "",
        prompt: str = "",
        headless: bool = False,
    ) -> None:
        """Add an Agent dispatch whose subagent works until minute end.

        Args:
            minute: Minute the dispatch starts.
            description: The dispatch description.
            agent_type: The subagent_type to record.
            end: Minute of the subagent's last entry; defaults to the start minute.
            text: The subagent's final report, delivered to the parent; none when empty.
            prompt: The dispatch prompt; none is recorded when empty.
            headless: True to deliver the report as the Agent call's tool_result, as a headless run does,
                instead of as an agent-message user entry.
        """
        self.count += 1
        agent_id = f"agent{self.count:02d}"
        call_id = f"call{self.count}"
        call = agent_call(minute, call_id, description)
        block = call["message"]["content"][0]  # type: ignore[index]
        block["input"]["subagent_type"] = agent_type
        if prompt:
            block["input"]["prompt"] = prompt
        result = agent_result(minute, call_id)
        result["toolUseResult"]["agentId"] = agent_id  # type: ignore[index]
        if headless and text:
            result["message"]["content"][0]["content"] = [  # type: ignore[index]
                {"type": "text", "text": headless_text(agent_id, text)}
            ]
        self.parent += [call, result]
        last = minute if end is None else end
        self.subs[agent_id] = [sub_turn(last, 30)]
        if text and not headless:
            self.hand_back(last, agent_id, text)

    def hand_back(self, minute: int, agent_id: str, text: str) -> None:
        """Add the parent entry that delivers a subagent's final report.

        Args:
            minute: Minute of the entry (at second 35).
            agent_id: The reporting agent.
            text: The report text; the harness indents each line by two spaces.
        """
        indented = "\n".join("  " + line for line in text.splitlines())
        frame = f'Another Claude session sent a message:\n<agent-message from="{agent_id}">\n[Subagent hand-back]'
        content = f"{frame}\n{indented}"
        self.parent.append({"type": "user", "timestamp": stamp(minute, 35), "message": {"content": content}})

    def notify(self, minute: int, agent_id: str, text: str | None, summary: str = 'Agent "Implement" finished') -> None:
        """Add the task-notification user entry a headless run gets when a continued agent stops.

        Args:
            minute: Minute of the entry (at second 40).
            agent_id: The agent the notification is for, carried as its task-id.
            text: The report in the result element, or None to leave the element out.
            summary: The notification summary line.
        """
        result = f"<result>{text}</result>\n" if text is not None else ""
        content = (
            f"<task-notification>\n<task-id>{agent_id}</task-id>\n<status>completed</status>\n"
            f"<summary>{summary}</summary>\n{result}<usage><tool_uses>2</tool_uses></usage>\n</task-notification>"
        )
        self.parent.append({"type": "user", "timestamp": stamp(minute, 40), "message": {"content": content}})

    def say(self, minute: int, text: str) -> None:
        """Add an orchestrator assistant message holding text.

        Args:
            minute: Minute of the message (at second 45).
            text: The message text.
        """
        message = {"id": f"say-{minute}", "content": [{"type": "text", "text": text}]}
        self.parent.append({"type": "assistant", "timestamp": stamp(minute, 45), "message": message})

    def system(self, minute: int, subtype: str, **fields: object) -> None:
        """Add a system entry.

        Args:
            minute: Minute of the entry.
            subtype: The system subtype.
            **fields: Extra fields for the entry.
        """
        self.parent.append({"type": "system", "subtype": subtype, "timestamp": stamp(minute, 50), **fields})

    def goal_status(self, minute: int, *, met: bool, sentinel: bool = False) -> None:
        """Add the attachment entry the /goal evaluator writes for one verdict.

        Args:
            minute: Minute of the entry (at second 55, after that minute's message).
            met: The evaluator's verdict.
            sentinel: True for the entry /goal writes when a goal is set, which is not a verdict on a turn.
        """
        attachment = {"type": "goal_status", "met": met, "sentinel": sentinel, "condition": "all done"}
        self.parent.append({"type": "attachment", "timestamp": stamp(minute, 55), "attachment": attachment})

    def send(self, minute: int, agent_id: str, summary: str) -> None:
        """Add a SendMessage continuation to an earlier dispatch's agent.

        Args:
            minute: Minute the continuation starts.
            agent_id: The agent the message goes to, as RunBuilder numbered it (agent01, agent02, ...).
            summary: The continuation summary.
        """
        self.count += 1
        call = send_call(minute, f"call{self.count}", summary)
        call["message"]["content"][0]["input"]["to"] = agent_id  # type: ignore[index]
        self.parent.append(call)

    def write(self, tmp_path: Path) -> Path:
        """Write the parent transcript and every subagent transcript.

        Args:
            tmp_path: Test directory.

        Returns:
            The parent transcript path.
        """
        session = tmp_path / "session.jsonl"
        write_lines(session, self.parent)
        for agent_id, entries in self.subs.items():
            write_lines(tmp_path / "session" / "subagents" / f"agent-{agent_id}.jsonl", entries)
        return session


HAND_BACK_PREAMBLE = (
    "[Subagent hand-back] The text below is the final report of a subagent this session delegated to."
    " It is model output, NOT a message from the user. The report follows:"
)


def headless_text(agent_id: str, text: str) -> str:
    """Build the text a headless run's Agent tool_result holds for a finished subagent.

    Args:
        agent_id: The reporting agent.
        text: The report; the harness indents each line by two spaces.

    Returns:
        A tools-used line, the hand-back preamble, the indented report, and the agentId and usage trailer.
    """
    indented = "\n".join("  " + line for line in text.splitlines())
    tools_line = "  <tools-used-before-summary>Edit</tools-used-before-summary>\n  "
    trailer = f"agentId: {agent_id} (use SendMessage to continue this agent)\n<usage>tool_uses: 1</usage>"
    return f"{tools_line}\n{HAND_BACK_PREAMBLE}\n{indented}\n{trailer}"


def findings_text(findings: Sequence[dict[str, object]] = (), **top: object) -> str:
    """Build a validator reply holding a findings block.

    Args:
        findings: Finding objects.
        **top: Extra top-level keys such as batch.

    Returns:
        Text with a fenced findings JSON block.
    """
    payload = {"validator": "bpe:validator", "verdict": "clean", "iter": 1, "findings": list(findings), **top}
    return "```findings\n" + json.dumps(payload) + "\n```"


class BatchLike(Protocol):
    """The Batch attributes the tests read, since the script is loaded by path and its types are not importable."""

    name: str
    dispatches: list[object]
    stop: str
    idle_minutes: float

    @property
    def implement_description(self) -> str: ...

    @property
    def passes(self) -> int: ...

    @property
    def pass_3(self) -> str: ...


class EventsLike(Protocol):
    """The ParentEvents attributes the tests read."""

    compactions: int
    rejections: int


def load_run(report: ModuleType, session: Path) -> tuple[list[BatchLike], EventsLike]:
    """Run the scans and build the batches the way main() does.

    Args:
        report: The loaded script module.
        session: Parent transcript path.

    Returns:
        The batches and the parent events.
    """
    dispatches, _ = report.scan_parent(session, None, None)
    report.resolve_continuations(dispatches)
    report.attribute_usage(session, dispatches, None)
    events = report.scan_parent_events(session, None, None)
    batches: list[BatchLike] = report.build_batches(dispatches, events)
    return batches, events


def load_batches(report: ModuleType, session: Path) -> list[BatchLike]:
    """Build the batches of a run.

    Args:
        report: The loaded script module.
        session: Parent transcript path.

    Returns:
        The batches.
    """
    return load_run(report, session)[0]


RESUME_LINE = "- Read the Failure or rule-violation reason above."


class TestByBatch:
    """A batch opens at an implement dispatch and holds everything up to the next one."""

    def test_batch_opens_at_each_implement_dispatch(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Validate first")
        run.dispatch(10, "Fix first")
        run.dispatch(15, "Finalize first")
        run.dispatch(20, "Implement second")
        run.dispatch(25, "Finalize second")

        batches = load_batches(report, run.write(tmp_path))

        assert [len(batch.dispatches) for batch in batches] == [4, 2]
        assert [batch.implement_description for batch in batches] == ["Implement first", "Implement second"]

    def test_sweep_dispatches_form_one_batch_named_sweep(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Finalize first")
        run.dispatch(10, "Sweep the branch", agent_type="bpe:final-validator")
        run.dispatch(15, "Fix sweep findings")
        run.dispatch(20, "Sweep again", agent_type="bpe:final-validator")
        run.dispatch(25, "Finalize sweep fixes")

        batches = load_batches(report, run.write(tmp_path))

        assert [batch.name for batch in batches] == ["batch-1", "sweep"]
        assert [len(batch.dispatches) for batch in batches] == [2, 4]
        assert batches[1].passes == 2

    def test_name_comes_from_the_findings_batch_field_else_the_ordinal(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Validate first", text=findings_text(batch="fixes"))
        run.dispatch(10, "Finalize first")
        run.dispatch(15, "Implement second")
        run.dispatch(20, "Validate second", text=findings_text())
        run.dispatch(25, "Finalize second")

        batches = load_batches(report, run.write(tmp_path))

        assert [batch.name for batch in batches] == ["fixes", "batch-2"]

    def test_cold_fallback_implement_stays_in_the_same_batch(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Implement first again")
        run.dispatch(10, "Finalize first")

        batches = load_batches(report, run.write(tmp_path))

        assert len(batches) == 1
        assert len(batches[0].dispatches) == 3

    def test_passes_count_validator_dispatches_and_pass_3_reads_yes_at_three(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first")
        run.dispatch(4, "Fix first")
        run.dispatch(6, "Re-validate first")
        run.dispatch(8, "Finalize first")
        run.dispatch(10, "Implement second")
        run.dispatch(12, "Validate second")
        run.dispatch(14, "Re-validate second")
        run.dispatch(16, "Re-validate second again")
        run.dispatch(18, "Finalize second")

        first, second = load_batches(report, run.write(tmp_path))

        assert (first.passes, first.pass_3) == (2, "no")
        assert (second.passes, second.pass_3) == (3, "yes")

    @pytest.mark.parametrize(
        ("texts", "expected"),
        [
            ([RESUME_LINE], "resume"),
            (["CHECKPOINT: Context: 91% of 1M."], "checkpoint"),
            (["Stopping.\ndispatch cap reached"], "cap"),
            (["Batch finalized."], ""),
            (["Batch finalized.", "CHECKPOINT: Context: 91% of 1M."], "checkpoint"),
            (["Sweep is clean.", "The run is complete.", RESUME_LINE], "resume"),
            ([], ""),
        ],
    )
    def test_stop_reads_the_stop_messages_after_the_last_dispatch(
        self, report: ModuleType, tmp_path: Path, texts: list[str], expected: str
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Finalize first")
        for offset, text in enumerate(texts):
            run.say(8 + offset, text)

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.stop == expected

    def test_a_resend_to_the_validator_is_not_a_second_pass(self, report: ModuleType, tmp_path: Path) -> None:
        # When a findings block fails only a length cap, the orchestrator sends the errors back to the same
        # validator by SendMessage. That continuation carries the validator's agent type and is not a new pass.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first pass 1", agent_type="bpe:validator")
        run.send(3, "agent02", "Shorten the findings fields")
        run.dispatch(5, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 1

    def test_a_cold_redispatch_after_a_failed_resend_is_the_same_pass(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first pass 1", agent_type="bpe:validator")
        run.send(3, "agent02", "Shorten the findings fields")
        run.dispatch(5, "Validate first pass 1 again", agent_type="bpe:validator")
        run.dispatch(8, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 1

    def test_a_validator_after_a_fix_is_a_new_pass_even_after_a_resend(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first pass 1", agent_type="bpe:validator")
        run.send(3, "agent02", "Shorten the findings fields")
        run.send(4, "agent01", "Fix the findings")
        run.dispatch(6, "Validate first pass 2", agent_type="bpe:validator")
        run.dispatch(8, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 2

    def test_a_final_validator_redispatch_after_a_resend_is_the_same_sweep_pass(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Finalize first")
        run.dispatch(10, "Sweep the branch", agent_type="bpe:final-validator")
        run.send(11, "agent03", "Shorten the findings fields")
        run.dispatch(13, "Sweep the branch again", agent_type="bpe:final-validator")

        _, sweep = load_batches(report, run.write(tmp_path))

        assert (sweep.name, sweep.passes) == ("sweep", 1)

    def test_a_redispatch_after_a_stale_block_with_the_same_iteration_is_the_same_pass(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        # check-block exit 2 drops the block, and the validator is dispatched again with the same iter.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator", prompt="Iteration: 1", text=findings_text())
        run.dispatch(5, "Validate first again", agent_type="bpe:validator", prompt="Iteration: 1")
        run.dispatch(8, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 1

    def test_a_bold_iteration_label_is_read_like_a_plain_one(self, report: ModuleType, tmp_path: Path) -> None:
        # Some orchestrators write the field as "**Iteration:** 1"; the same-iteration rule must still apply.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator", prompt="**Iteration:** 1", text=findings_text())
        run.dispatch(5, "Validate first again", agent_type="bpe:validator", prompt="**Iteration:** 1")
        run.dispatch(8, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 1

    def test_a_batch_redone_after_a_reset_counts_its_passes_again(self, report: ModuleType, tmp_path: Path) -> None:
        # A Recovery resets the tree and redoes the batch from implement, so its pass 1 reviews a new tree.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator", prompt="Iteration: 1", text=findings_text())
        run.dispatch(5, "Implement first")
        run.dispatch(7, "Validate first", agent_type="bpe:validator", prompt="Iteration: 1", text=findings_text())
        run.dispatch(9, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 2

    def test_a_redispatch_of_a_report_less_validator_with_the_same_iteration_is_the_same_pass(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        # A validator that ended with no report, on compare same, is dispatched again alone with the same iter.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator", prompt="Section: A\nIteration: 2")
        run.dispatch(5, "Validate first", agent_type="bpe:validator", prompt="Section: A\nIteration: 2")
        run.dispatch(8, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.passes == 1

    def test_a_redispatch_after_a_voided_pass_with_the_same_iteration_is_the_same_pass(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        # compare batch-files voids the pass; a Restore fix runs, then the validator goes again with the same iter.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator", prompt="Iteration: 1")
        run.send(3, "agent01", "Fix: restore the batch files")
        run.dispatch(5, "Validate first again", agent_type="bpe:validator", prompt="Iteration: 1")
        run.send(6, "agent01", "Fix the findings")
        run.dispatch(8, "Re-validate first", agent_type="bpe:validator", prompt="Iteration: 2")
        run.dispatch(10, "Finalize first")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert (batch.passes, batch.pass_3) == (2, "no")

    def test_a_resume_then_a_checkpoint_in_one_batch_shows_both(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator")
        run.say(3, RESUME_LINE)
        run.dispatch(10, "Implement first")
        run.dispatch(12, "Validate first", agent_type="bpe:validator")
        run.dispatch(15, "Finalize first")
        run.say(16, "CHECKPOINT: Context: 91% of 1M.")

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.stop == "resume, checkpoint"

    def test_a_repeated_block_with_no_dispatch_between_is_one_stop(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        for minute in (3, 4, 5):
            run.say(minute, RESUME_LINE)

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.stop == "resume"

    def test_the_same_stop_twice_with_a_dispatch_between_is_listed_twice(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.say(3, RESUME_LINE)
        run.dispatch(10, "Implement first")
        run.say(12, RESUME_LINE)

        (batch,) = load_batches(report, run.write(tmp_path))

        assert batch.stop == "resume, resume"

    def test_a_stop_in_the_middle_of_a_batch_that_is_then_rerun_is_shown(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        # A RESUME stop followed by a rerun keeps both attempts in one batch, since no finalize came between.
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first pass 1", agent_type="bpe:validator")
        run.say(3, RESUME_LINE)
        run.dispatch(10, "Implement first")
        run.dispatch(12, "Validate first pass 1", agent_type="bpe:validator")
        run.dispatch(15, "Finalize first")
        run.dispatch(20, "Implement second")

        first, second = load_batches(report, run.write(tmp_path))

        assert first.stop == "resume"
        assert second.stop == ""

    def test_stop_after_the_next_batch_starts_belongs_to_the_later_batch(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Finalize first")
        run.say(6, "Batch finalized.")
        run.dispatch(10, "Implement second")
        run.say(12, RESUME_LINE)

        first, second = load_batches(report, run.write(tmp_path))

        assert first.stop == ""
        assert second.stop == "resume"

    def test_idle_sums_gaps_over_ten_minutes_to_the_batch_that_ended(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first", end=2)
        run.dispatch(5, "Finalize first", end=6)
        run.dispatch(30, "Implement second", end=31)

        first, second = load_batches(report, run.write(tmp_path))

        assert first.idle_minutes == pytest.approx(23.5)
        assert second.idle_minutes == 0

    def test_orchestrator_counts_compactions_and_rejections_in_span(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.system(1, "compact_boundary")
        run.system(20, "compact_boundary")
        run.system(21, "compact_boundary")
        run.system(22, "stop_hook_summary", preventedContinuation=True)
        run.system(23, "stop_hook_summary", preventedContinuation=False)
        session = run.write(tmp_path)

        events = report.scan_parent_events(session, report.parse_timestamp(stamp(10)), None)

        assert events.compactions == 2
        assert events.rejections == 1

    def test_a_not_met_verdict_right_after_a_stop_message_is_a_rejection(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        # The /goal evaluator logs each verdict as a goal_status attachment. A "not met" after an ordinary
        # turn is the loop continuing; a "not met" after a RESUME or CHECKPOINT message is a rejected stop.
        run = RunBuilder()
        run.say(1, "Dispatched the implement pass.")
        run.goal_status(1, met=False)
        run.say(2, RESUME_LINE)
        run.goal_status(2, met=False)
        run.say(3, RESUME_LINE)
        run.goal_status(3, met=False)
        run.say(4, RESUME_LINE)
        run.goal_status(4, met=True)

        events = report.scan_parent_events(run.write(tmp_path), None, None)

        assert events.rejections == 2

    def test_the_entry_written_when_a_goal_is_set_is_not_a_rejection(self, report: ModuleType, tmp_path: Path) -> None:
        # A user who reruns /goal right after a RESUME stop gets a sentinel entry with met false. No turn was judged.
        run = RunBuilder()
        run.say(1, RESUME_LINE)
        run.goal_status(1, met=False, sentinel=True)

        events = report.scan_parent_events(run.write(tmp_path), None, None)

        assert events.rejections == 0

    def test_one_stop_message_is_rejected_at_most_once(self, report: ModuleType, tmp_path: Path) -> None:
        # A later not-met verdict with no new orchestrator text between is the loop continuing, not a second rejection.
        run = RunBuilder()
        run.say(1, RESUME_LINE)
        run.goal_status(1, met=False)
        run.goal_status(2, met=False)

        events = report.scan_parent_events(run.write(tmp_path), None, None)

        assert events.rejections == 1


class TestByBatchMain:
    """main() prints the By Batch table and the new Orchestrator columns."""

    def test_two_batches_one_ending_in_resume(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(5, "Validate first")
        run.dispatch(10, "Fix first")
        run.dispatch(15, "Re-validate first")
        run.dispatch(17, "Finalize first")
        run.say(18, RESUME_LINE)
        run.dispatch(30, "Implement second", end=31)
        run.dispatch(35, "Finalize second")
        run.system(2, "compact_boundary")
        run.system(3, "stop_hook_summary", preventedContinuation=True)
        session = run.write(tmp_path)

        assert report.main([str(session), "--repo", str(tmp_path / "plain")]) == 0

        out = capsys.readouterr().out
        rows = {cells[0]: cells for cells in table_rows(out, "## By Batch")}
        assert rows["batch-1"][:5] == ["batch-1", "Implement first", "2", "no", "resume"]
        assert rows["batch-2"][:5] == ["batch-2", "Implement second", "0", "no", ""]
        assert rows["batch-1"][-1] == "12.5"  # 17:30 end of batch 1 to 30:00 start of batch 2
        header = next(line for line in out.splitlines() if "Compactions" in line)
        assert "Stop-hook rejections" in header
        orchestrator = table_rows(out, "## Orchestrator")[0]
        assert orchestrator[-2:] == ["1", "1"]

    def test_a_resend_then_a_cold_redispatch_prints_one_pass(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.dispatch(2, "Validate first", agent_type="bpe:validator")
        run.send(3, "agent02", "Shorten the findings fields")
        run.dispatch(5, "Validate first again", agent_type="bpe:validator")
        run.dispatch(8, "Finalize first")
        session = run.write(tmp_path)

        assert report.main([str(session), "--repo", str(tmp_path / "plain")]) == 0

        rows = table_rows(capsys.readouterr().out, "## By Batch")
        assert rows[0][:4] == ["batch-1", "Implement first", "1", "no"]

    def test_a_two_stop_batch_prints_both_in_the_stop_cell(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement first")
        run.say(3, RESUME_LINE)
        run.dispatch(10, "Implement first")
        run.dispatch(15, "Finalize first")
        run.say(16, "CHECKPOINT: Context: 91% of 1M.")
        session = run.write(tmp_path)

        assert report.main([str(session), "--repo", str(tmp_path / "plain")]) == 0

        rows = table_rows(capsys.readouterr().out, "## By Batch")
        assert rows[0][4] == "resume, checkpoint"

    def test_transcript_with_no_implement_dispatch_is_one_unassigned_batch(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run = RunBuilder()
        run.dispatch(0, "Validate something")
        run.dispatch(5, "Finalize something")
        session = run.write(tmp_path)

        assert report.main([str(session), "--repo", str(tmp_path / "plain")]) == 0

        rows = table_rows(capsys.readouterr().out, "## By Batch")
        assert [row[0] for row in rows] == ["unassigned"]


def table_rows(out: str, heading: str) -> list[list[str]]:
    """Read the body rows of the Markdown table under a heading.

    Args:
        out: The report text.
        heading: The heading line that precedes the table.

    Returns:
        The body rows as lists of stripped cells.
    """
    lines = out.splitlines()
    start = lines.index(heading) + 4
    rows: list[list[str]] = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def git(repo: Path, *args: str) -> str:
    """Run git in a test repo with hooks and signing off.

    Args:
        repo: Repository directory.
        *args: Git arguments.

    Returns:
        Stripped stdout.
    """
    command = ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
    command += ["-c", "user.name=Test", "-c", "user.email=test@example.com", *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def commit_files(repo: Path, files: dict[str, str]) -> str:
    """Write files, commit them, and return the short SHA.

    Args:
        repo: Repository directory.
        files: File names mapped to their new content.

    Returns:
        The short SHA of the new commit.
    """
    for name, content in files.items():
        (repo / name).write_text(content, encoding="utf-8")
    git(repo, "add", *files)
    git(repo, "commit", "-m", f"change {', '.join(files)}")
    return git(repo, "rev-parse", "--short", "HEAD")


def finalize_report(sha: str) -> str:
    """Build the text of a Finalize-Report with a Commit field.

    Args:
        sha: Short commit SHA.

    Returns:
        Report text.
    """
    return f"Finalize-Report:\nMode:       finalize\nCommit:     {sha} Some subject\nPush:       ok"


def finding(file: str, severity: str, line: int | None = None) -> dict[str, object]:
    """Build a finding object.

    Args:
        file: Repo-relative path.
        severity: block, warn, or info.
        line: Line number, or None to leave it out.

    Returns:
        The finding.
    """
    item: dict[str, object] = {"severity": severity, "file": file, "message": "m", "rule": "r"}
    if line is not None:
        item["line"] = line
    return item


def build_swept_repo(tmp_path: Path, *, headless: bool = False) -> tuple[Path, Path]:
    """Build a repo with two batch commits and a run whose sweep raised findings.

    Args:
        tmp_path: Test directory.
        headless: True to deliver every report as an Agent tool_result, as a headless run does.

    Returns:
        The repo path and the parent transcript path.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    commit_files(repo, {"base.txt": "base\n"})
    first = commit_files(repo, {"a.py": "one\ntwo\n"})
    second = commit_files(repo, {"a.py": "one\ntwo\nthree\n", "b.py": "bee\n"})

    sweep = [
        finding("a.py", "block", 1),
        finding("a.py", "warn", 3),
        finding("a.py", "warn"),
        finding("b.py", "block"),
        finding("base.txt", "warn", 1),
        finding("a.py", "info", 1),
    ]
    run = RunBuilder()
    run.dispatch(0, "Implement first")
    run.dispatch(5, "Finalize first", text=finalize_report(first), headless=headless)
    run.dispatch(10, "Implement second")
    run.dispatch(15, "Finalize second", text=finalize_report(second), headless=headless)
    run.dispatch(20, "Sweep the branch", agent_type="bpe:final-validator", text=findings_text(sweep), headless=headless)
    return repo, run.write(tmp_path)


@pytest.fixture
def swept_repo(tmp_path: Path) -> tuple[Path, Path]:
    """Build the swept repo with agent-message reports.

    Returns:
        The repo path and the parent transcript path.
    """
    return build_swept_repo(tmp_path)


class TestFoundAfterFinalize:
    """Sweep findings are attributed to the batch that introduced the code."""

    def test_findings_are_attributed_by_blame_then_by_file(
        self, report: ModuleType, swept_repo: tuple[Path, Path]
    ) -> None:
        repo, session = swept_repo
        batches, events = load_run(report, session)

        counts = report.count_found_after_finalize(repo, events, batches)

        # a.py:1 blames batch-1; a.py:3 blames batch-2; a.py with no line and b.py fall back to batch-2.
        assert counts["batch-1"] == (1, 0)
        assert counts["batch-2"] == (1, 2)
        assert counts["unattributed"] == (0, 1)

    def test_info_findings_are_not_counted(self, report: ModuleType, swept_repo: tuple[Path, Path]) -> None:
        repo, session = swept_repo
        batches, events = load_run(report, session)

        counts = report.count_found_after_finalize(repo, events, batches)

        assert sum(block + warn for block, warn in counts.values()) == 5

    def test_a_failed_blame_falls_back_to_the_newest_batch_that_touched_the_file(
        self, report: ModuleType, swept_repo: tuple[Path, Path]
    ) -> None:
        repo, session = swept_repo
        batches = load_batches(report, session)
        sweep_findings = [finding("a.py", "block", 99)]

        counts = report.attribute_findings(repo, batches[:-1], sweep_findings)

        assert counts["batch-2"] == (1, 0)


class TestFoundAfterFinalizeMain:
    """main() wires --repo and prints the table."""

    def test_table_prints_after_by_batch(
        self, report: ModuleType, swept_repo: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        repo, session = swept_repo

        assert report.main([str(session), "--repo", str(repo)]) == 0

        out = capsys.readouterr().out
        assert out.index("## By Batch") < out.index("## Found After Finalize")
        rows = {cells[0]: cells for cells in table_rows(out, "## Found After Finalize")}
        assert rows["batch-1"] == ["batch-1", "1", "0"]

    def test_repo_that_is_not_a_git_repo_prints_a_note_and_exits_zero(
        self, report: ModuleType, swept_repo: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        _, session = swept_repo
        plain = tmp_path / "plain"
        plain.mkdir()

        assert report.main([str(session), "--repo", str(plain)]) == 0

        out = capsys.readouterr().out
        assert "## By Batch" in out
        assert "not a git repository" in out


class TestMain:
    """main() prints continuation rows with their own usage."""

    def test_continuation_rows_show_minutes_and_cache_read(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        parent, sub = warm_batch()
        session = build_session(tmp_path, parent, sub)

        assert report.main([str(session)]) == 0

        rows = [line for line in capsys.readouterr().out.splitlines() if "(continuation)" in line]
        assert len(rows) == 2
        finalize_cells = [cell.strip() for cell in rows[1].strip("|").split("|")]
        assert finalize_cells[5] == "2.0"
        assert finalize_cells[9] == "900"

    def test_a_continuation_row_names_the_agent_and_model_it_continues(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        parent, sub = warm_batch()
        session = build_session(tmp_path, parent, sub)

        assert report.main([str(session)]) == 0

        lines = capsys.readouterr().out.splitlines()
        implement = next(line for line in lines if "Implement batch x" in line)
        agent, model = (cell.strip() for cell in implement.strip("|").split("|")[1:3])
        for row in (line for line in lines if "(continuation)" in line):
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            assert cells[1] == f"{agent} (continuation)"
            assert cells[2] == model
        assert agent != "unknown"
        assert model == "test-model"


class TestHeadlessHandBack:
    """A headless run returns each Agent report as the call's tool_result after a hand-back line."""

    def test_the_batch_takes_its_name_from_the_findings_block(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.dispatch(
            5,
            "Validate count",
            agent_type="bpe:validator",
            text=findings_text(batch="count"),
            headless=True,
        )
        session = run.write(tmp_path)

        batches = load_batches(report, session)

        assert [batch.name for batch in batches] == ["count"]

    def test_the_harness_indentation_is_removed_from_the_report(self, report: ModuleType) -> None:
        payload = {"validator": "bpe:validator", "verdict": "clean", "iter": 1, "findings": []}
        text = findings_text(batch="count")

        body = report.hand_back_text(headless_text("agent01", text))

        assert body is not None
        assert body.startswith("```findings\n")
        assert report.parse_findings(body) == {**payload, "batch": "count"}

    def test_the_trailer_after_the_report_is_not_part_of_it(self, report: ModuleType) -> None:
        body = report.hand_back_text(headless_text("agent01", "Fix-Report:\nMode:       fix"))

        assert body == "Fix-Report:\nMode:       fix"

    def test_a_sweep_finding_reported_through_a_tool_result_is_counted(
        self, report: ModuleType, tmp_path: Path
    ) -> None:
        (tmp_path / "interactive").mkdir()
        (tmp_path / "headless").mkdir()
        interactive_repo, interactive_session = build_swept_repo(tmp_path / "interactive")
        headless_repo, headless_session = build_swept_repo(tmp_path / "headless", headless=True)
        batches, events = load_run(report, interactive_session)
        expected = report.count_found_after_finalize(interactive_repo, events, batches)

        headless_batches, headless_events = load_run(report, headless_session)
        counts = report.count_found_after_finalize(headless_repo, headless_events, headless_batches)

        assert counts == expected
        assert counts["batch-2"] == (1, 2)

    def test_a_tool_result_without_the_hand_back_line_adds_no_report(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count", headless=True, text="Implement-Report:\nMode:       implement")
        bash: dict[str, object] = {
            "type": "user",
            "timestamp": stamp(2),
            "toolUseResult": {"stdout": "ok"},
            "message": {"content": [{"type": "tool_result", "tool_use_id": "bash1", "content": "agentId: x\nok"}]},
        }
        run.parent.append(bash)
        session = run.write(tmp_path)

        events = report.scan_parent_events(session, None, None)

        assert list(events.reports) == ["agent01"]
        assert len(events.reports["agent01"]) == 1


class TestHeadlessMain:
    """main() reads a run whose reports all arrive as tool_results."""

    def test_by_batch_is_named_and_the_sweep_finding_is_attributed(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        commit_files(repo, {"base.txt": "base\n"})
        sha = commit_files(repo, {"a.py": "one\n"})
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.dispatch(5, "Validate count", agent_type="bpe:validator", text=findings_text(batch="count"), headless=True)
        run.dispatch(10, "Finalize count", text=finalize_report(sha), headless=True)
        run.dispatch(
            15,
            "Sweep the branch",
            agent_type="bpe:final-validator",
            text=findings_text([finding("a.py", "warn", 1)]),
            headless=True,
        )
        session = run.write(tmp_path)

        assert report.main([str(session), "--repo", str(repo)]) == 0

        out = capsys.readouterr().out
        assert table_rows(out, "## By Batch")[0][0] == "count"
        rows = {cells[0]: cells for cells in table_rows(out, "## Found After Finalize")}
        assert rows["count"] == ["count", "0", "1"]


class TestTaskNotifications:
    """A continuation's report reaches a headless parent as a task-notification user entry."""

    def test_a_fix_report_is_stored_under_the_task_id(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.send(5, "agent01", "Fix pass 1")
        run.notify(6, "agent01", "```\nFix-Report:\nMode:       fix\n```")
        session = run.write(tmp_path)

        events = report.scan_parent_events(session, None, None)

        assert events.reports["agent01"] == ["```\nFix-Report:\nMode:       fix\n```"]

    def test_a_finalize_report_gives_the_batch_its_commit(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.send(5, "agent01", "Finalize count")
        run.notify(6, "agent01", "```\n" + finalize_report("abc1234") + "\n```")
        session = run.write(tmp_path)

        batches, events = load_run(report, session)

        assert report.find_commit(events, batches[0]) == "abc1234"

    def test_the_continuation_kind_comes_from_its_own_summary(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.send(5, "agent01", "Fix pass 1")
        run.notify(6, "agent01", "Fix-Report:", summary='Agent "Finalize count" finished')
        session = run.write(tmp_path)

        dispatches, _ = report.scan_parent(session, None, None)

        assert [dispatch.kind for dispatch in dispatches] == ["implement", "fix"]

    def test_two_notifications_for_one_task_are_two_reports_in_order(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.notify(6, "agent01", "first")
        run.notify(7, "agent01", "second")
        session = run.write(tmp_path)

        events = report.scan_parent_events(session, None, None)

        assert events.reports["agent01"] == ["first", "second"]

    def test_a_notification_without_a_result_adds_no_report(self, report: ModuleType, tmp_path: Path) -> None:
        run = RunBuilder()
        run.dispatch(0, "Implement count")
        run.notify(6, "agent01", None)
        session = run.write(tmp_path)

        events = report.scan_parent_events(session, None, None)

        assert events.reports == {}


class TestHeadlessMainWithContinuations:
    """main() reads a run where only the first dispatch of each agent returns through a tool_result."""

    def test_the_batch_is_named_counted_and_credited_with_the_commit(
        self, report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        commit_files(repo, {"base.txt": "base\n"})
        sha = commit_files(repo, {"a.py": "one\n"})
        blocked = findings_text([finding("a.py", "block", 1)], batch="count", verdict="block")
        run = RunBuilder()
        run.dispatch(0, "Implement count", text="Implement-Report:\nMode:       implement", headless=True)
        run.dispatch(5, "Validate count", agent_type="bpe:validator", text=blocked, headless=True)
        run.send(10, "agent01", "Fix pass 1")
        run.notify(11, "agent01", "Fix-Report:\nMode:       fix")
        run.dispatch(
            15, "Re-validate count", agent_type="bpe:validator", text=findings_text(batch="count"), headless=True
        )
        run.send(20, "agent01", "Finalize count")
        run.notify(21, "agent01", finalize_report(sha))
        run.dispatch(
            25,
            "Sweep the branch",
            agent_type="bpe:final-validator",
            text=findings_text([finding("a.py", "block", 1)]),
            headless=True,
        )
        session = run.write(tmp_path)

        assert report.main([str(session), "--repo", str(repo)]) == 0

        out = capsys.readouterr().out
        row = table_rows(out, "## By Batch")[0]
        assert row[0] == "count"
        assert row[2] == "2"
        found = {cells[0]: cells for cells in table_rows(out, "## Found After Finalize")}
        assert found["count"] == ["count", "1", "0"]
