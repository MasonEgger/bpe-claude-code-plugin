#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
# ABOUTME: SessionStart hook that warns when the marketplace checkout holds a newer plugin version.
# ABOUTME: Makes no network call and fails open: it prints nothing and exits 0 whenever it cannot or should not speak.
"""SessionStart hook: warn when the installed plugin is older than its marketplace checkout.

Behavior and rationale: hooks/install-check.md.

Input: the hook JSON on stdin (`hook_event_name`, `cwd`).

Output: one JSON object on stdout with `systemMessage` (the user's line) and `hookSpecificOutput`
(`hookEventName: "SessionStart"`, `additionalContext`, the model's copy), exit 0, only when the checkout's
version is newer. In every other case nothing is printed and the exit code is 0.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

HERE = Path(__file__).resolve().parent
ARTIFACT_CHECK = HERE / "artifact-check.py"
TIMEOUT_SECONDS = 8.0
MAX_BYTES = 1_000_000
STALE_NOTE = "A rule quoted from the installed copy of this plugin may be out of date."


def parse_version(text: object) -> tuple[int, ...] | None:
    """Parse a dot-separated integer version.

    Args:
        text: A `version` value.

    Returns:
        The integers as a tuple, or None when the value is not a string of dot-separated integers.
    """
    if not isinstance(text, str):
        return None
    parts = text.strip().split(".")
    if not all(part.isascii() and part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def read_json(path: Path) -> object | None:
    """Read a small JSON file.

    Args:
        path: The file.

    Returns:
        The parsed value, or None when the file is missing, over MAX_BYTES, or does not parse.
    """
    try:
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            return None
        value: object = json.loads(path.read_text(encoding="utf-8"))
        return value
    except (OSError, ValueError):
        return None


def locate(root: Path) -> tuple[Path, str, str] | None:
    """Name the plugins directory, the marketplace, and the plugin a cache path holds.

    Args:
        root: The running plugin's root, `<plugins>/cache/<marketplace>/<plugin>/<version>`.

    Returns:
        The plugins directory, the marketplace name, and the plugin name; None outside the plugins cache.
    """
    if len(root.parents) < 4 or root.parents[2].name != "cache":
        return None
    return root.parents[3], root.parents[1].name, root.parents[0].name


def checkout_version(plugins: Path, marketplace: str, plugin: str) -> tuple[int, ...] | None:
    """Read the plugin's version from the marketplace checkout.

    Args:
        plugins: The plugins directory.
        marketplace: The marketplace name.
        plugin: The plugin name.

    Returns:
        The checkout's version, or None when any file on the way is missing or malformed.
    """
    known = read_json(plugins / "known_marketplaces.json")
    entry = known.get(marketplace) if isinstance(known, dict) else None
    location = entry.get("installLocation") if isinstance(entry, dict) else None
    if not isinstance(location, str):
        return None
    checkout = Path(location)
    listing = read_json(checkout / ".claude-plugin" / "marketplace.json")
    entries = listing.get("plugins") if isinstance(listing, dict) else None
    if not isinstance(entries, list):
        return None
    for item in entries:
        if isinstance(item, dict) and item.get("name") == plugin and isinstance(item.get("source"), str):
            manifest = read_json(checkout / item["source"] / ".claude-plugin" / "plugin.json")
            return parse_version(manifest.get("version")) if isinstance(manifest, dict) else None
    return None


def load_artifact_check() -> ModuleType | None:
    """Load artifact-check.py by path for its repo tests.

    Returns:
        The module with a fresh deadline set, or None when the file is missing.
    """
    if not ARTIFACT_CHECK.is_file():
        return None
    spec = importlib.util.spec_from_file_location("artifact_check", ARTIFACT_CHECK)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    setattr(module, "_deadline", time.monotonic() + TIMEOUT_SECONDS)  # noqa: B010
    return module


def run() -> int:
    """Read the hook JSON and warn when the checkout is newer.

    Returns:
        Always 0.
    """
    payload = json.load(sys.stdin)
    if not isinstance(payload, dict) or not isinstance(payload.get("cwd"), str):
        return 0
    root = HERE.parent
    found = locate(root)
    if found is None:
        return 0
    plugins, marketplace, plugin = found
    manifest = read_json(root / ".claude-plugin" / "plugin.json")
    installed = parse_version(manifest.get("version")) if isinstance(manifest, dict) else None
    newer = checkout_version(plugins, marketplace, plugin)
    if installed is None or newer is None or newer <= installed:
        return 0
    checker = load_artifact_check()
    if checker is None:
        return 0
    repo = checker.repo_root(payload["cwd"])
    if repo is None or not checker.is_bpe_repo(repo):
        return 0
    line = (
        f"The {plugin} plugin is at {'.'.join(map(str, installed))} but its marketplace checkout holds "
        f"{'.'.join(map(str, newer))}. Run `claude plugin update {plugin}@{marketplace}`."
    )
    print(
        json.dumps(
            {
                "systemMessage": line,
                "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": f"{line} {STALE_NOTE}"},
            }
        )
    )
    return 0


def main() -> int:
    """Run the hook, failing open on any exception.

    Returns:
        Always 0.
    """
    try:
        return run()
    except Exception:  # fail open on any input, file, or git problem
        return 0


if __name__ == "__main__":
    sys.exit(main())
