# ABOUTME: Tests for bpe/hooks/context-check.py, run as a subprocess with the hook JSON on stdin.
# ABOUTME: Pins the 1,000,000-token window, the token sum, the sidechain skip, and the fail-open exit.
"""Tests for the context-check PostToolUse hook."""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "bpe" / "hooks" / "context-check.py"


def assistant_entry(
    model: str,
    input_tokens: int,
    cache_read: int,
    cache_creation: int,
    *,
    sidechain: bool = False,
) -> dict[str, object]:
    """Build one assistant transcript entry with a usage object.

    Args:
        model: The value for `requestedModel`.
        input_tokens: Uncached input tokens.
        cache_read: Tokens read from the prompt cache.
        cache_creation: Tokens written to the prompt cache.
        sidechain: Whether the entry belongs to a subagent.

    Returns:
        The entry as a dict, ready to dump as one JSONL line.
    """
    return {
        "type": "assistant",
        "isSidechain": sidechain,
        "requestedModel": model,
        "message": {
            "usage": {
                "input_tokens": input_tokens,
                "cache_read_input_tokens": cache_read,
                "cache_creation_input_tokens": cache_creation,
                "output_tokens": 999_999,
            }
        },
    }


def write_transcript(path: Path, entries: list[dict[str, object]]) -> Path:
    """Write entries to a JSONL transcript.

    Args:
        path: Where to write the file.
        entries: The transcript entries, oldest first.

    Returns:
        The path written.
    """
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    return path


def run_hook(stdin: str) -> subprocess.CompletedProcess[str]:
    """Run context-check.py with `stdin` as the hook input.

    Args:
        stdin: The text piped to the script.

    Returns:
        The completed process with text stdout and stderr.
    """
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH)],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def reading_for(transcript: Path) -> str:
    """Run the hook on a transcript and return its context reading.

    Args:
        transcript: Path to a JSONL transcript.

    Returns:
        The `additionalContext` string the hook printed.
    """
    result = run_hook(json.dumps({"transcript_path": str(transcript), "tool_name": "Agent"}))
    assert result.returncode == 0
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == "PostToolUse"
    reading = output["additionalContext"]
    assert isinstance(reading, str)
    return reading


class TestWindow:
    def test_model_without_a_marker_reads_against_one_million(self, tmp_path: Path) -> None:
        transcript = write_transcript(
            tmp_path / "t.jsonl", [assistant_entry("claude-fable-5-2", 10_000, 150_000, 30_000)]
        )

        assert reading_for(transcript) == "Context: 19% of 1000000"

    def test_model_with_the_1m_marker_reads_the_same(self, tmp_path: Path) -> None:
        transcript = write_transcript(
            tmp_path / "t.jsonl", [assistant_entry("claude-opus-5-5[1m]", 10_000, 150_000, 30_000)]
        )

        assert reading_for(transcript) == "Context: 19% of 1000000"

    def test_usage_past_200k_is_not_a_full_window(self, tmp_path: Path) -> None:
        transcript = write_transcript(tmp_path / "t.jsonl", [assistant_entry("claude-fable-5-2", 4, 231_618, 14)])

        assert reading_for(transcript) == "Context: 23% of 1000000"


class TestEntrySelection:
    def test_last_parent_entry_wins_over_a_later_sidechain_entry(self, tmp_path: Path) -> None:
        transcript = write_transcript(
            tmp_path / "t.jsonl",
            [
                assistant_entry("claude-fable-5-2", 0, 100_000, 0),
                assistant_entry("claude-fable-5-2", 0, 500_000, 0),
                assistant_entry("claude-sonnet-5-5", 0, 900_000, 0, sidechain=True),
            ],
        )

        assert reading_for(transcript) == "Context: 50% of 1000000"

    def test_output_tokens_are_not_counted(self, tmp_path: Path) -> None:
        transcript = write_transcript(tmp_path / "t.jsonl", [assistant_entry("claude-fable-5-2", 0, 0, 0)])

        assert reading_for(transcript) == "Context: 0% of 1000000"


class TestFailOpen:
    def test_missing_transcript_prints_nothing_and_exits_zero(self) -> None:
        result = run_hook(json.dumps({"transcript_path": "/nonexistent/transcript.jsonl"}))

        assert result.returncode == 0
        assert result.stdout == ""

    def test_malformed_hook_input_prints_nothing_and_exits_zero(self) -> None:
        result = run_hook("not json")

        assert result.returncode == 0
        assert result.stdout == ""

    def test_transcript_without_an_assistant_entry_prints_nothing(self, tmp_path: Path) -> None:
        transcript = write_transcript(tmp_path / "t.jsonl", [{"type": "user"}])
        result = run_hook(json.dumps({"transcript_path": str(transcript)}))

        assert result.returncode == 0
        assert result.stdout == ""
