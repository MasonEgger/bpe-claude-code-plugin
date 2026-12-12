#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
# ABOUTME: PostToolUse and Stop hook that runs check-artifacts.py on the root spec.md, plan.md, and todo.md.
# ABOUTME: Reports hard failures after a write and holds the end of a turn once; fails open on any problem.
"""PostToolUse and Stop hook: report hard failures in the BPE artifacts at a repo root.

Behavior and rationale: hooks/artifact-check.md.

Input: the hook JSON on stdin (`hook_event_name`, `cwd`, and for PostToolUse `tool_input.file_path`; for Stop
`stop_hook_active`).

The hook holds no rule of its own. Every rule comes from `../scripts/check-artifacts.py`, run with `--hard-only`;
the layout probe loads that script by path and reuses its `outside_fences` and `LAYOUT_HEADINGS`.

Output:
    PostToolUse  exit 2 with the failure lines on stderr after a write that left a hard failure.
    Stop         exit 2 with the failure lines on stderr the first time; once `stop_hook_active` is true, exit 0
                 with a JSON object on stdout carrying `systemMessage`.

Exit contract: when the hook cannot run its check (bad input, no git, no checker, a timeout, any exception) it
prints nothing and exits 0. Annotations are deferred so the script imports on Python 3.9.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

ARTIFACTS = ("spec.md", "plan.md", "todo.md")
CHECKER = Path(__file__).resolve().parent.parent / "scripts" / "check-artifacts.py"
TIMEOUT_SECONDS = 8.0

_deadline = 0.0


def remaining() -> float:
    """Seconds left on the run's one deadline.

    Returns:
        The time left; subprocess.run raises TimeoutExpired at once when it is zero or less.
    """
    return max(_deadline - time.monotonic(), 0.001)


def load_checker() -> ModuleType | None:
    """Load check-artifacts.py by path.

    Returns:
        The module, or None when the script is missing. A script that fails to load raises, and main fails open.
    """
    if not CHECKER.is_file():
        return None
    spec = importlib.util.spec_from_file_location("check_artifacts", CHECKER)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so register before executing.
    sys.modules["check_artifacts"] = module
    spec.loader.exec_module(module)
    return module


def repo_root(cwd: str) -> Path | None:
    """Find the git work tree root for a directory.

    Args:
        cwd: A directory path.

    Returns:
        The root, or None when `cwd` is not inside a git work tree or git fails.
    """
    done = subprocess.run(
        ["git", "-C", cwd, "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        timeout=remaining(),
        check=False,
    )
    top = done.stdout.strip()
    if done.returncode != 0 or not top:
        return None
    return Path(top)


def is_bpe_repo(root: Path) -> bool:
    """Tell whether a repo root holds a 0.7-layout spec.md, by the checker's own reading.

    Args:
        root: The repo root.

    Returns:
        True when root/spec.md exists and the checker's `outside_fences` yields one of its `LAYOUT_HEADINGS`;
        False when the spec or the checker script is missing.
    """
    spec = root / "spec.md"
    checker = load_checker()
    if checker is None or not spec.is_file():
        return False
    text = spec.read_text(encoding="utf-8")
    return any(line in checker.LAYOUT_HEADINGS for _, line in checker.outside_fences(text))


def root_artifact(root: Path, cwd: str, file_path: str) -> str | None:
    """Name the root artifact a written path refers to.

    Args:
        root: The repo root.
        cwd: The hook's `cwd`, which a relative path resolves against.
        file_path: The `tool_input.file_path` value.

    Returns:
        `spec.md`, `plan.md`, or `todo.md` when the path resolves to that file at the root, else None.
    """
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(cwd) / path
    # Resolve the directory only, so a root artifact that is itself a symlink still counts.
    if path.parent.resolve() == root.resolve() and path.name in ARTIFACTS:
        return path.name
    return None


def run_checker(root: Path, names: list[str]) -> list[str]:
    """Run check-artifacts.py --hard-only on root artifacts.

    Args:
        root: The repo root, used as the working directory so printed paths are short.
        names: Artifact file names at the root.

    Returns:
        The hard failure lines; empty when none, when the checker is missing, or when it did not run cleanly.
    """
    if not CHECKER.is_file() or not names:
        return []
    done = subprocess.run(
        [sys.executable, str(CHECKER), "--hard-only", *names],
        capture_output=True,
        text=True,
        cwd=root,
        timeout=remaining(),
        check=False,
    )
    if done.returncode != 1:
        return []
    return [line for line in done.stdout.splitlines() if line.strip()]


def failure_text(lines: list[str], closing: str) -> str:
    """Join failure lines with a closing instruction.

    Args:
        lines: Hard failure lines.
        closing: The sentence that ends the message.

    Returns:
        The text for stderr or the system message.
    """
    return "\n".join(["Artifact check found hard failures:", *lines, closing])


def failing_files(lines: list[str]) -> list[str]:
    """Collapse failure lines to one line per failing file.

    Args:
        lines: Hard failure lines of the form `path:line: rule: message`.

    Returns:
        One `<file>: <rule>, <rule>` line per file, in first-seen order, each rule once.
    """
    rules: dict[str, list[str]] = {}
    for line in lines:
        name, _, rest = line.partition(":")
        parts = rest.split(": ", 2)
        rule = parts[1] if len(parts) > 1 else rest.strip()
        found = rules.setdefault(name, [])
        if rule not in found:
            found.append(rule)
    return [f"{name}: {', '.join(found)}" for name, found in rules.items()]


def post_tool_use(root: Path, payload: dict[str, object]) -> int:
    """Check the artifact a write touched and report failures on stderr.

    Args:
        root: The repo root.
        payload: The hook JSON.

    Returns:
        2 after printing failures, else 0.
    """
    tool_input = payload.get("tool_input")
    cwd = payload.get("cwd")
    if not isinstance(tool_input, dict) or not isinstance(cwd, str):
        return 0
    file_path = tool_input.get("file_path")
    if not isinstance(file_path, str):
        return 0
    name = root_artifact(root, cwd, file_path)
    if name is None:
        return 0
    names = [name]
    if name == "plan.md" and (root / "todo.md").is_file():
        names.append("todo.md")
    lines = run_checker(root, names)
    if not lines:
        return 0
    print(failure_text(lines, "These are hard failures; fix before the turn ends."), file=sys.stderr)
    return 2


def changed_artifacts(root: Path) -> list[str]:
    """List the root artifacts that differ from HEAD.

    Args:
        root: The repo root.

    Returns:
        Names of modified, staged, added, or untracked artifacts that still exist, in spec, plan, todo order.
        A changed plan.md brings todo.md along when it exists, as a write to plan.md does.
    """
    done = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain", "--", *ARTIFACTS],
        capture_output=True,
        text=True,
        timeout=remaining(),
        check=False,
    )
    if done.returncode != 0:
        return []
    found = {line[3:].split(" -> ")[-1].strip() for line in done.stdout.splitlines() if len(line) > 3}
    names = [name for name in ARTIFACTS if name in found and (root / name).is_file()]
    if "plan.md" in names and "todo.md" not in names and (root / "todo.md").is_file():
        names.append("todo.md")
    return names


def stop(root: Path, payload: dict[str, object]) -> int:
    """Check the changed artifacts at the end of a turn; block once, then let the turn end.

    Args:
        root: The repo root.
        payload: The hook JSON.

    Returns:
        2 on the first stop with failures, else 0.
    """
    lines = run_checker(root, changed_artifacts(root))
    if not lines:
        return 0
    if payload.get("stop_hook_active") is True:
        print(json.dumps({"systemMessage": "\n".join(failing_files(lines))}))
        return 0
    print(
        failure_text(lines, "Before this turn ends, fix them, or tell the user which failure stands and why."),
        file=sys.stderr,
    )
    return 2


def run() -> int:
    """Read the hook JSON and dispatch on the event.

    Returns:
        The exit code.
    """
    global _deadline
    _deadline = time.monotonic() + TIMEOUT_SECONDS
    payload = json.load(sys.stdin)
    if not isinstance(payload, dict):
        return 0
    cwd = payload.get("cwd")
    event = payload.get("hook_event_name")
    if not isinstance(cwd, str) or event not in ("PostToolUse", "Stop"):
        return 0
    root = repo_root(cwd)
    if root is None or not is_bpe_repo(root):
        return 0
    return post_tool_use(root, payload) if event == "PostToolUse" else stop(root, payload)


def main() -> int:
    """Run the hook, failing open on any exception.

    Returns:
        The exit code; 0 when anything went wrong.
    """
    try:
        return run()
    except Exception:  # fail open on any input, git, or checker problem
        return 0


if __name__ == "__main__":
    sys.exit(main())
