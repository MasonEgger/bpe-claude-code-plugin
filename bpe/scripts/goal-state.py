#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
# ABOUTME: Records and compares the working-tree tuple a /bpe:goal run uses to detect repo changes around a validator.
# ABOUTME: Prints a tree id for the working tree without touching the real index, and keeps run state in the git dir.
"""Working-tree tuple and run state for /bpe:goal.

Usage:
    goal-state.py [--state PATH] tree
    goal-state.py [--state PATH] base
    goal-state.py [--state PATH] snapshot
    goal-state.py [--state PATH] compare
    goal-state.py [--state PATH] path
    goal-state.py [--state PATH] show
    goal-state.py [--state PATH] set KEY=VALUE [KEY=VALUE ...]
    goal-state.py [--state PATH] append KEY VALUE
    goal-state.py [--state PATH] start-batch NAME
    goal-state.py [--state PATH] run-tests -- "COMMAND"
    goal-state.py [--state PATH] check-block FILE
    goal-state.py [--state PATH] delta BASE HEAD --findings FILE [--bound N]
    goal-state.py [--state PATH] near-delta BASE HEAD [--findings FILE]
    goal-state.py [--state PATH] test-command --full "COMMAND" [--rev SHA]

tree
    Print a tree id for the working tree, untracked files included and ignored
    files left out. The id comes from a temporary copy of the index, so the real
    index and every file stay as they were.
base
    Print the merge base of HEAD and the default branch, the first of these that
    resolves: origin/HEAD's target, origin/main, origin/master, local main, local
    master. Remote-tracking refs come first because a local main can be stale.
    Exits 1 when none exists. It reads only, so a validator may run it.
snapshot
    Record the tuple {tree, head, index_tree, stash_count, worktree_count} under
    the "tuple" key of the state file and print it as JSON. index_tree is the
    tree id of the real index (written from a temporary copy of it).
compare
    Compute the tuple again and compare it with the recorded one. Prints a JSON
    object {"status": ..., "paths": [...]} and exits 0 when the status is "same".
    Statuses, in the order they win:
    repo-state      HEAD, the real index, the stash count, or the worktree count
                    changed. "changed" names the fields.
    untracked-only  only the working tree changed, and only by added files.
    batch-files     a file in the snapshot tree changed or vanished.
    same            nothing changed.

The state file is .ai-sessions/goal/goal-state.json at the repo root; --state PATH overrides it. The first write puts a
.gitignore in that directory that ignores everything in it, so git never lists the loop's files and never cleans them.
Writes are atomic (a temporary file, then a rename).

path
    Print the state file path.
show
    Print the state as JSON ({} when there is no state file), plus a top-level
    "branch" field: the live output of git rev-parse --abbrev-ref HEAD, or null
    when git cannot name it. The branch is never stored in the state file. Exits
    3 when the branch is main or master.
set
    Store each KEY=VALUE. A VALUE that parses as JSON (2, null, ["a"]) is stored
    as that JSON value, anything else as a string.
append
    Add VALUE (parsed the same way) to the list at KEY, creating the list when
    the key is absent.
start-batch
    Begin a batch: set batch to NAME and iter to 0, and remove every other
    batch-scoped key. Run-scoped keys stay.
run-tests
    Run COMMAND with bash -c in the repo, its output going straight to the
    caller's stdout and stderr, then append {command, exit, tree, time} to the
    state's test_runs list: the command as given, its exit code (128 plus the
    signal number for a command a signal killed), the tree id taken after the
    command ended, and an ISO 8601 UTC time. The whole command is one quoted
    argument after "--"; any other count exits 1 with nothing run or recorded.
    run-tests exits with the command's own exit code, so it is the one
    subcommand that can exit with a code outside 0 to 3.
check-block
    Read a findings block (plain JSON, or inside a fenced block) and compare its
    top-level "tree" with the recorded tuple's tree. Prints {"status": "fresh"}
    and exits 0 when they match; prints {"status": "stale", ...} and exits 2 when
    they differ. A block with no "tree" is untied: it prints {"status": "untied",
    ...} and exits 2, like a stale block, because a block that names no tree
    cannot vouch for the one on disk.
    On a fresh block it also appends the block's absolute probes_dir to the
    state's probes_dir list (once), so the orchestrator never records it by hand;
    the printed JSON gains "probes_dir_recorded" (the path, or null).
    The orchestrator's synthesized finalize-test-failure block is never sent
    through this command; it names no tree by design.
delta
    BASE and HEAD are tree ids (the pair a fix pass reports as <base>..<head>).
    Prints {"confined": true} when the block holds no block finding, the fix
    changed at least one file, every
    changed file is named by a finding (its "file", or the path part of an entry
    in its "sites": the text before the first ":" or whitespace) or is a test
    path, and added plus deleted lines total at most --bound (default 40).
    Otherwise prints
    {"confined": false, "reasons": [...]} with one reason per failing rule.
    A binary file counts as over the bound. Exit code 0 either way.
near-delta
    BASE and HEAD are tree ids. Prints "lines: +A -R", the added and removed line
    counts of the delta (a binary file adds nothing to either). With --findings
    FILE it then prints one line per reported finding: a block finding, or a warn
    finding that carries a "harmless" key, whose file the delta touched and whose
    line falls inside a hunk of the head side (the changed lines plus three lines
    of context). A reported finding is "<severity> <rule> <file>:<line>", or
    "unknown <severity> <rule> <file>" when it has no line. Every other finding
    is left out. It needs no recorded snapshot. Exit code 0 for an answer, 1 for
    an error (a base or head that is not a tree id, an unreadable findings file).
test-command
    Print the test command for the current changes. It only reads: no state, file,
    or index changes. spec.md's "## Available tooling" section (outside a code
    fence) may hold "**Quick command:**" and "**Full command paths:**" lines. The
    quick command is printed only when both lines are present, the state's mode is
    full or section, the batch is not sweep, at least one path changed, and no
    changed path matches a path glob (** crosses directories, * and ? do not).
    Every doubt prints the --full command, which is the dispatch's Test: line.
    A path value is a doubt when a glob, after one code span around the whole list or
    one around each glob is read, holds a character outside A-Z a-z 0-9 . _ * ? / @ + -,
    starts or ends with /, or has an empty, . or .. segment. It is also a doubt when it
    ends with a comma (a list wrapped onto the next line, which is not read) or when
    either label appears twice in the section.
    The changed paths are those of the working tree against HEAD (both names of a
    moved file, untracked files included). With --rev SHA they are the paths that
    commit changed against its first parent (against the empty tree for a root
    commit), and the working tree is not read; a SHA git cannot resolve exits 1.

State keys. Batch-scoped (start-batch resets them): batch, iter, executor_id,
validator_ids (no longer written; start-batch still clears it from an old state
file), probes_dir, class_sites, tuple, fix_delta (the latest passing
Fix-Report's Delta, read by a cold confirm), test_runs (the records run-tests made),
dropped (a list: the cases simplify rounds dropped, one entry per case) and
simplify_lines (a list: one "lines:" line per simplify round, kept for a finalize sent from a
fresh context), reportless_validator (the iter on
which a validator already ended with no report), deferred (the latest passing
Fix-Report's Deferred line, read by a confirm and by finalize). Run-scoped (start-batch keeps
them): unconfirmed_deltas, mode (full, section, or step; test-command reads it),
and any other key set by hand.

Exit codes: 0 (same, fresh, or answered), 1 (error, with a message on stderr),
2 (mismatch, stale, or untied, with the JSON classification on stdout),
3 (show only: HEAD is on main or master).
"""

import argparse
import contextlib
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TypeAlias

Json: TypeAlias = dict[str, "Json"] | list["Json"] | str | int | float | bool | None

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_MISMATCH = 2
EXIT_ON_DEFAULT = 3
PROTECTED_BRANCHES = ("main", "master")
TUPLE_KEY = "tuple"
STATE_DIR = Path(".ai-sessions") / "goal"
DEFAULT_BOUND = 40
TREE_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
FENCE = re.compile(r"```[A-Za-z]*\n(.*?)\n```", re.DOTALL)
# A class finding's site is "path:line (note)", "path via note", or a bare path; the path ends at the first match.
SITE_PATH_END = re.compile(r"[:\s]")
# The state schema: start-batch clears BATCH_SCOPED keys and keeps everything else (run-scoped).
BATCH_SCOPED = (
    "batch",
    "iter",
    "executor_id",
    "validator_ids",  # no longer written; start-batch still clears it from an old state file
    "probes_dir",
    "class_sites",
    TUPLE_KEY,
    "fix_delta",
    "reportless_validator",
    "deferred",
    "test_runs",
    "dropped",
    "simplify_lines",
)
MISMATCH_STATUSES = frozenset({"stale", "untied"})
RUN_SCOPED = ("unconfirmed_deltas", "mode")
TEST_DIRS = frozenset({"tests", "test"})
REPO_STATE_FIELDS = ("head", "index_tree", "stash_count", "worktree_count")
TOOLING_HEADING = "## Available tooling"
QUICK_LABEL = "**Quick command:**"
PATHS_LABEL = "**Full command paths:**"
QUICK_MODES = frozenset({"full", "section"})
SWEEP_BATCH = "sweep"
# A fence opens and closes as check-artifacts.py reads one.
FENCE_OPEN = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
FENCE_CLOSE = re.compile(r"^\s*(`{3,}|~{3,})\s*$")
# One escape inside a path git C-quotes: three octal digits (one byte) or one character.
PATH_ESCAPE = re.compile(r"\\([0-7]{3}|.)", re.DOTALL)
PATH_ESCAPES = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, "\\": 92, '"': 34}
HUNK_HEADER = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
GLOB_TOKEN = re.compile(r"\*\*/|\*\*|\*|\?|[^*?]+")
GLOB_ALLOWED = re.compile(r"[A-Za-z0-9._*?/@+-]+")
GLOB_PATTERNS = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}


DIFF_ENV_VARS = ("GIT_DIFF_OPTS", "GIT_EXTERNAL_DIFF")
# Options that pin every `git diff` setting a user's configuration could change in the paths or counts we read.
DIFF_PIN = ("--no-renames", "--ignore-submodules=none", "--submodule=short")


# Config pins as `-c` keys: an older git ignores a key it does not know, where it rejects the matching option.
GIT_PIN = ("-c", "diff.relative=false", "-c", "diff.indentHeuristic=true")


class GoalStateError(Exception):
    """A failure the script reports on stderr with exit code 1."""


def git(repo: Path, *args: str, env: Mapping[str, str] | None = None) -> str:
    """Run git in repo and return stdout.

    Args:
        repo: Directory to run in.
        *args: Git arguments.
        env: Extra environment variables for the command.

    Returns:
        Stdout with trailing whitespace removed.

    Raises:
        GoalStateError: When git exits nonzero or is not installed; the message carries the stderr text.
    """
    # GIT_DIFF_OPTS and GIT_EXTERNAL_DIFF change what `git diff` prints, so no caller sees them.
    full_env = {k: v for k, v in {**os.environ, **(env or {})}.items() if k not in DIFF_ENV_VARS}
    try:
        result = subprocess.run(
            ["git", *GIT_PIN, *args],
            cwd=repo,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            env=full_env,
        )
    except FileNotFoundError as error:
        raise GoalStateError("git is not installed") from error
    if result.returncode != 0:
        raise GoalStateError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.rstrip()


def real_index_path(repo: Path) -> Path:
    """Locate the real index file.

    Args:
        repo: Any directory inside the repository.

    Returns:
        Absolute path to the index (it may not exist yet in a fresh repository).
    """
    return (repo / git(repo, "rev-parse", "--git-path", "index")).resolve()


def temp_index_tree(repo: Path, *, add_all: bool) -> str:
    """Write a tree from a temporary copy of the index.

    Args:
        repo: Any directory inside the repository.
        add_all: When true, stage the whole working tree into the copy first.

    Returns:
        The tree id.
    """
    with tempfile.TemporaryDirectory(prefix="goal-state-") as scratch:
        copy = Path(scratch) / "index"
        real = real_index_path(repo)
        if real.exists():
            shutil.copy2(real, copy)
        env = {"GIT_INDEX_FILE": str(copy)}
        if add_all:
            git(repo, "add", "-A", env=env)
        return git(repo, "write-tree", env=env)


def tree_id(repo: Path) -> str:
    """Compute a tree id for the working tree, untracked files included.

    Args:
        repo: Any directory inside the repository.

    Returns:
        The tree id.
    """
    return temp_index_tree(repo, add_all=True)


def default_branch(repo: Path) -> str:
    """Resolve the default branch, remote-tracking refs before local branches.

    The order is origin/HEAD's target, origin/main, origin/master, local main, local master.
    A local main can lag the remote, so it is tried only when no remote-tracking ref resolves.

    Args:
        repo: Any directory inside the repository.

    Returns:
        A ref name that git can resolve.

    Raises:
        GoalStateError: When none of origin/HEAD, origin/main, origin/master, main, or master exists.
    """
    candidates: list[str] = []
    with contextlib.suppress(GoalStateError):
        candidates.append(git(repo, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"))
    candidates += [f"refs/remotes/origin/{name}" for name in ("main", "master")]
    candidates += [f"refs/heads/{name}" for name in ("main", "master")]
    for ref in candidates:
        try:
            git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        except GoalStateError:
            continue
        return ref
    raise GoalStateError("no default branch found; tried origin/HEAD, origin/main, origin/master, main, and master")


def merge_base(repo: Path) -> str:
    """Find the merge base of HEAD and the default branch.

    Args:
        repo: Any directory inside the repository.

    Returns:
        The merge base commit id.

    Raises:
        GoalStateError: When there is no default branch or no merge base.
    """
    return git(repo, "merge-base", default_branch(repo), "HEAD")


def head_id(repo: Path) -> str:
    """Resolve HEAD.

    Args:
        repo: Any directory inside the repository.

    Returns:
        The commit id, or an empty string in a repository with no commits.
    """
    try:
        return git(repo, "rev-parse", "--verify", "-q", "HEAD")
    except GoalStateError:
        return ""


def snapshot_tuple(repo: Path) -> dict[str, Json]:
    """Compute the tuple that describes the repository now.

    Args:
        repo: Any directory inside the repository.

    Returns:
        tree, head, index_tree, stash_count, and worktree_count.
    """
    stashes = git(repo, "stash", "list").splitlines()
    worktrees = [
        line for line in git(repo, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")
    ]
    return {
        "tree": tree_id(repo),
        "head": head_id(repo),
        "index_tree": temp_index_tree(repo, add_all=False),
        "stash_count": len(stashes),
        "worktree_count": len(worktrees),
    }


def state_path(repo: Path, override: Path | None) -> Path:
    """Locate the state file.

    Args:
        repo: Any directory inside the repository.
        override: The --state value, if given.

    Returns:
        The state file path.
    """
    if override is not None:
        return override
    return Path(git(repo, "rev-parse", "--show-toplevel")) / STATE_DIR / "goal-state.json"


def load_state(path: Path) -> dict[str, Json]:
    """Read the state file.

    Args:
        path: The state file.

    Returns:
        The parsed state, or an empty dict when the file does not exist.

    Raises:
        GoalStateError: When the file is not a JSON object.
    """
    if not path.exists():
        return {}
    try:
        loaded = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        raise GoalStateError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(loaded, dict):
        raise GoalStateError(f"{path} does not hold a JSON object")
    return loaded


def save_state(path: Path, state: Mapping[str, Json]) -> None:
    """Write the state file atomically (temporary file, then rename).

    In the loop's own directory the first write also adds the .gitignore that hides the directory from git.

    Args:
        path: The state file.
        state: The state to store.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    ignore_file = path.parent / ".gitignore"
    if path.parent.parts[-len(STATE_DIR.parts) :] == STATE_DIR.parts and not ignore_file.exists():
        ignore_file.write_text("*\n")
    scratch = path.with_name(f".{path.name}.tmp")
    scratch.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")
    scratch.replace(path)


def decode_git_path(text: str) -> str:
    """Undo the C-quoting git applies to a path with a quote, backslash, control, or non-ASCII character.

    Args:
        text: A path as git printed it, quoted or not.

    Returns:
        The path itself; a text that does not start with a double quote is returned as it is.
    """
    if not text.startswith('"'):
        return text
    inner = text[1:-1] if text.endswith('"') and len(text) > 1 else text[1:]
    raw = bytearray()
    position = 0
    for escape in PATH_ESCAPE.finditer(inner):
        raw += inner[position : escape.start()].encode()
        code = escape[1]
        raw.append(int(code, 8) if len(code) == 3 and code.isdigit() else PATH_ESCAPES.get(code, ord(code[0])))
        position = escape.end()
    raw += inner[position:].encode()
    return raw.decode(errors="replace")


def classify_change(repo: Path, old_tree: str, new_tree: str) -> tuple[str, list[str]]:
    """Classify how the working tree moved between two tree ids.

    Args:
        repo: Any directory inside the repository.
        old_tree: The recorded tree id.
        new_tree: The current tree id.

    Returns:
        ("untracked-only", added paths) when only files were added, else ("batch-files", changed or removed paths).
    """
    added: list[str] = []
    other: list[str] = []
    raw = git(repo, "diff", "--name-status", *DIFF_PIN, old_tree, new_tree)
    for line in raw.splitlines():
        code, _, path = line.partition("\t")
        (added if code == "A" else other).append(decode_git_path(path))
    if other:
        return "batch-files", sorted(other)
    return "untracked-only", sorted(added)


def compare(repo: Path, recorded: Mapping[str, Json]) -> dict[str, Json]:
    """Compare the repository now with a recorded tuple.

    Args:
        repo: Any directory inside the repository.
        recorded: The tuple stored by snapshot.

    Returns:
        status, paths, and (for repo-state) the names of the changed fields.
    """
    current = snapshot_tuple(repo)
    changed = [field for field in REPO_STATE_FIELDS if recorded.get(field) != current[field]]
    if changed:
        return {"status": "repo-state", "paths": [], "changed": list(changed)}
    if recorded.get("tree") == current["tree"]:
        return {"status": "same", "paths": []}
    status, paths = classify_change(repo, str(recorded.get("tree")), str(current["tree"]))
    return {"status": status, "paths": list(paths)}


def parse_value(text: str) -> Json:
    """Parse a command-line value as JSON, falling back to the raw string.

    Args:
        text: The value text.

    Returns:
        The JSON value when text parses, else text itself.
    """
    try:
        parsed: Json = json.loads(text)
    except json.JSONDecodeError:
        return text
    return parsed


def read_block(path: Path) -> dict[str, Json]:
    """Read a findings block from a file.

    Args:
        path: A file holding the block as JSON, or inside a fenced block.

    Returns:
        The parsed block.

    Raises:
        GoalStateError: When the file is missing or holds no JSON object.
    """
    try:
        text = path.read_text()
    except OSError as error:
        raise GoalStateError(f"cannot read {path}: {error}") from error
    fenced = FENCE.search(text)
    candidate = fenced.group(1) if fenced else text
    try:
        block = json.loads(candidate)
    except json.JSONDecodeError as error:
        raise GoalStateError(f"{path} holds no JSON findings block: {error}") from error
    if not isinstance(block, dict):
        raise GoalStateError(f"{path} does not hold a JSON object")
    return block


def append_to_list(state: dict[str, Json], key: str, value: Json) -> None:
    """Add value to the list at key in state, creating the list when the key is absent.

    Args:
        state: The loaded state, changed in place.
        key: The state key holding the list.
        value: The value to add.

    Raises:
        GoalStateError: When the key holds something other than a list.
    """
    existing = state.get(key, [])
    if not isinstance(existing, list):
        raise GoalStateError(f"{key} is not a list")
    existing.append(value)
    state[key] = existing


def build_test_run(command: str, exit_code: int, tree: str) -> dict[str, Json]:
    """Build one test_runs entry.

    Args:
        command: The command as the caller gave it.
        exit_code: Its exit code.
        tree: The tree id taken after it ended.

    Returns:
        The record, with an ISO 8601 UTC time.
    """
    stamp = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    return {"command": command, "exit": exit_code, "tree": tree, "time": stamp}


def run_tests(repo: Path, state_file: Path, words: Sequence[str]) -> int:
    """Run a test command and record the run.

    Args:
        repo: The directory to run the command in.
        state_file: The state file to append the record to.
        words: The arguments after the subcommand, a leading "--" allowed.

    Returns:
        The command's own exit code.

    Raises:
        GoalStateError: When the arguments are not exactly one command.
    """
    arguments = list(words)
    if arguments[:1] == ["--"]:
        arguments = arguments[1:]
    if len(arguments) != 1:
        raise GoalStateError("run-tests takes one argument after --: quote the whole command")
    command = arguments[0]
    returncode = subprocess.run(["bash", "-c", command], cwd=repo, check=False).returncode
    exit_code = 128 - returncode if returncode < 0 else returncode
    state = load_state(state_file)
    append_to_list(state, "test_runs", build_test_run(command, exit_code, tree_id(repo)))
    save_state(state_file, state)
    return exit_code


def record_probes_dir(path: Path, block: Mapping[str, Json]) -> str | None:
    """Append a fresh block's absolute probes_dir to the state file's probes_dir list, once.

    Args:
        path: The state file.
        block: The fresh findings block.

    Returns:
        The path recorded, or None when the block names no absolute probes_dir.
    """
    probes_dir = block.get("probes_dir")
    if not isinstance(probes_dir, str) or not Path(probes_dir).is_absolute():
        return None
    state = load_state(path)
    listed = state.get("probes_dir")
    if not (isinstance(listed, list) and probes_dir in listed):
        append_to_list(state, "probes_dir", probes_dir)
        save_state(path, state)
    return probes_dir


def check_block(block: Mapping[str, Json], recorded: Mapping[str, Json]) -> tuple[str, str]:
    """Compare a block's tree with the recorded tuple's tree.

    Args:
        block: The findings block.
        recorded: The tuple stored by snapshot.

    Returns:
        (status, detail) where status is fresh, stale, or untied.
    """
    claimed = block.get("tree")
    if claimed is None:
        return "untied", "the block has no tree"
    if claimed == recorded.get("tree"):
        return "fresh", ""
    return "stale", f"block tree {claimed} differs from recorded tree {recorded.get('tree')}"


def is_test_path(path: str) -> bool:
    """Tell whether a path is a test file by name.

    Args:
        path: A repo-relative path.

    Returns:
        True for a file under tests/ or test/, or named test_*, *_test.*, *.test.*, or *.spec.*.
    """
    parts = Path(path).parts
    name = parts[-1] if parts else ""
    stem = name.split(".", 1)[0]
    return (
        bool(TEST_DIRS.intersection(parts[:-1]))
        or stem.startswith("test_")
        or stem.endswith("_test")
        or ".test." in name
        or ".spec." in name
    )


def changed_lines(repo: Path, base: str, head: str) -> dict[str, int]:
    """Count added plus deleted lines per file between two trees.

    Args:
        repo: Any directory inside the repository.
        base: Base tree id.
        head: Head tree id.

    Returns:
        Path to added plus deleted line count; -1 for a binary file (delta counts it as bound + 1).
    """
    counts: dict[str, int] = {}
    for line in git(repo, "diff", "--numstat", *DIFF_PIN, base, head).splitlines():
        added, deleted, path = line.split("\t", 2)
        counts[decode_git_path(path)] = -1 if added == "-" else int(added) + int(deleted)
    return counts


def require_tree_ids(base: str, head: str) -> None:
    """Check that both arguments look like tree ids.

    Args:
        base: Base tree id.
        head: Head tree id.

    Raises:
        GoalStateError: When base or head is not a tree id.
    """
    for label, value in (("BASE", base), ("HEAD", head)):
        if not TREE_ID.fullmatch(value):
            raise GoalStateError(f"{label} {value!r} is not a tree id (40 or 64 hex characters)")


def delta(repo: Path, base: str, head: str, block: Mapping[str, Json], bound: int) -> dict[str, Json]:
    """Decide whether a fix pass stayed inside what its findings named.

    Args:
        repo: Any directory inside the repository.
        base: Base tree id.
        head: Head tree id.
        block: The findings block the fix answered.
        bound: Most added plus deleted lines allowed.

    Returns:
        {"confined": true}, or {"confined": false, "reasons": [...]}.

    Raises:
        GoalStateError: When base or head is not a tree id.
    """
    require_tree_ids(base, head)
    findings = block.get("findings")
    entries = [item for item in findings if isinstance(item, dict)] if isinstance(findings, list) else []
    named = {str(item.get("file", "")).removeprefix("./") for item in entries}
    # A class finding's sites name files too; a site reads "path:line (note)" or is a bare path.
    for item in entries:
        sites = item.get("sites")
        if isinstance(sites, list):
            named.update(SITE_PATH_END.split(str(site).strip(), maxsplit=1)[0].removeprefix("./") for site in sites)
    reasons: list[str] = []
    if block.get("verdict") == "block" or any(item.get("severity") == "block" for item in entries):
        reasons.append("a block finding is present")
    counts = changed_lines(repo, base, head)
    if not counts:
        # A fix that changed no file fixed nothing: the finding is still open, so the round needs a confirm.
        reasons.append("the fix changed nothing")
    for path in sorted(counts):
        if path not in named and not is_test_path(path):
            reasons.append(f"{path} changed but no finding names it and it is not a test path")
    total = sum(bound + 1 if count < 0 else count for count in counts.values())
    if total > bound:
        reasons.append(f"{total} changed lines exceed the bound of {bound}")
    return {"confined": True} if not reasons else {"confined": False, "reasons": list(reasons)}


def hunk_ranges(repo: Path, base: str, head: str) -> dict[str, list[range]]:
    """Read the head-side line ranges of each hunk between two trees.

    Args:
        repo: Any directory inside the repository.
        base: Base tree id.
        head: Head tree id.

    Returns:
        Path to the line ranges of its hunks, each with three lines of context; a deleted file is left out.
    """
    ranges: dict[str, list[range]] = {}
    current: list[range] | None = None
    old_left = new_left = 0
    for line in git(
        repo,
        "diff",
        "-U3",
        "--inter-hunk-context=0",
        "--diff-algorithm=default",
        *DIFF_PIN,
        "--no-color",
        "--no-ext-diff",
        "--no-textconv",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        base,
        head,
    ).splitlines():
        if old_left > 0 or new_left > 0:
            # Inside a hunk every line is content, so a line that reads "+++ x" is an added line, not a header.
            if line.startswith("+"):
                new_left -= 1
            elif line.startswith("-"):
                old_left -= 1
            elif not line.startswith("\\"):
                old_left -= 1
                new_left -= 1
        elif line.startswith("+++ "):
            target = decode_git_path(line.removeprefix("+++ ").split("\t")[0])
            current = ranges.setdefault(target.removeprefix("b/"), []) if target != "/dev/null" else None
        elif current is not None and (header := HUNK_HEADER.match(line)):
            start = int(header[2])
            new_count = int(header[3] or 1)
            current.append(range(start, start + new_count))
            old_left, new_left = int(header[1] or 1), new_count
    return ranges


def near_delta(repo: Path, base: str, head: str, block: Mapping[str, Json] | None) -> list[str]:
    """Report the size of a delta and the findings that sit next to what it changed.

    Args:
        repo: Any directory inside the repository.
        base: Base tree id.
        head: Head tree id.
        block: The findings block, or None to report the line counts only.

    Returns:
        "lines: +A -R", then one line per reported finding.

    Raises:
        GoalStateError: When base or head is not a tree id.
    """
    require_tree_ids(base, head)
    added = removed = 0
    for line in git(repo, "diff", "--numstat", *DIFF_PIN, base, head).splitlines():
        added_text, removed_text, _ = line.split("\t", 2)
        if added_text != "-":
            added += int(added_text)
            removed += int(removed_text)
    lines = [f"lines: +{added} -{removed}"]
    findings = block.get("findings") if block is not None else None
    if not isinstance(findings, list):
        return lines

    touched = hunk_ranges(repo, base, head)
    for item in findings:
        if not isinstance(item, dict):
            continue
        severity = item.get("severity")
        if severity != "block" and not (severity == "warn" and "harmless" in item):
            continue
        file = str(item.get("file", "")).removeprefix("./")
        if file not in touched:
            continue

        line_number = item.get("line")
        if line_number is None:
            lines.append(f"unknown {severity} {item.get('rule')} {file}")
        elif isinstance(line_number, int) and any(line_number in hunk for hunk in touched[file]):
            lines.append(f"{severity} {item.get('rule')} {file}:{line_number}")
    return lines


def unquote(value: str) -> str:
    """Strip whitespace and one pair of surrounding backticks from a spec value.

    Args:
        value: A quick command or one glob as written in spec.md.

    Returns:
        The value without the backticks that mark it as code.
    """
    value = value.strip()
    if len(value) > 1 and value[0] == value[-1] == "`":
        return value[1:-1].strip()
    return value


def tooling_lines(text: str) -> tuple[str, str]:
    """Read the quick command and the full-command paths from a spec.

    Only lines under the "## Available tooling" heading and outside a code fence count. Lines end at a
    newline only, so any other line separator stays in the value, and a label that appears twice is a doubt.

    Args:
        text: The contents of spec.md.

    Returns:
        The quick command and the paths value; an empty string for a line that is absent, and two empty
        strings when either label appears more than once.
    """
    quick = paths = ""
    quick_lines = paths_lines = 0
    in_section = False
    opener = ""
    for line in text.split("\n"):
        if opener:
            closing = FENCE_CLOSE.match(line)
            if closing and closing[1][0] == opener[0] and len(closing[1]) >= len(opener):
                opener = ""
            continue
        opening = FENCE_OPEN.match(line)
        if opening and not (opening[1][0] == "`" and "`" in opening[2]):
            opener = opening[1]
        elif line.startswith("## "):
            in_section = line.strip() == TOOLING_HEADING
        elif in_section and line.startswith(QUICK_LABEL):
            quick = unquote(line.removeprefix(QUICK_LABEL))
            quick_lines += 1
        elif in_section and line.startswith(PATHS_LABEL):
            paths = line.removeprefix(PATHS_LABEL).strip()
            paths_lines += 1
    if quick_lines > 1 or paths_lines > 1:
        return "", ""
    return quick, paths


def glob_regex(glob: str) -> re.Pattern[str]:
    """Turn a path glob into a regular expression.

    Args:
        glob: A glob where ** matches any number of directories, and * and ? stay inside one.

    Returns:
        The compiled pattern, to be matched against a whole repo-relative path.
    """
    parts = [GLOB_PATTERNS.get(token, re.escape(token)) for token in GLOB_TOKEN.findall(glob)]
    return re.compile("".join(parts))


def glob_is_readable(item: str) -> bool:
    """Say whether a glob is plain enough to be sure it can match a repo-relative path.

    Args:
        item: One unquoted glob.

    Returns:
        True when it holds only letters, digits, and . _ * ? / @ + -, has no leading or trailing "/",
        and has no segment that is empty, ".", or "..".
    """
    if not GLOB_ALLOWED.fullmatch(item) or item.startswith("/") or item.endswith("/"):
        return False
    return all(segment not in ("", ".", "..") for segment in item.split("/"))


def parse_globs(paths: str) -> list[re.Pattern[str]]:
    """Read the full-command globs, or give up when any of them could silently match nothing.

    A value that is one code span holding the whole list loses its backticks first; otherwise each item
    loses one pair of its own. An item that is not a plain glob (see glob_is_readable) cannot be trusted to
    match a repo-relative path the way its author meant, so it is a doubt. A value that ends with a comma
    reads as a list that continues on the next line, which is not read, so it is a doubt too. Items between
    commas that are blank are skipped.

    Args:
        paths: The spec's comma-separated full-command globs.

    Returns:
        The compiled globs, or an empty list on a doubt (the caller then picks the full command).
    """
    value = paths.strip()
    if value.count("`") == 2:
        value = unquote(value)
    if value.endswith(","):
        return []
    globs: list[re.Pattern[str]] = []
    for raw in value.split(","):
        if not raw.strip():
            continue
        item = unquote(raw)
        if not glob_is_readable(item):
            return []
        globs.append(glob_regex(item))
    return globs


def choose_test_command(quick: str, paths: str, changed: Sequence[str], full: str, *, quick_allowed: bool) -> str:
    """Pick the quick command or the full one for a set of changed paths.

    Args:
        quick: The spec's quick command, or an empty string.
        paths: The spec's comma-separated full-command globs, or an empty string.
        changed: The repo-relative changed paths.
        full: The full test command.
        quick_allowed: False when the run's mode or batch rules the quick command out.

    Returns:
        The quick command when every condition holds, else the full command.
    """
    globs = parse_globs(paths)
    if not (quick_allowed and quick and globs and changed):
        return full
    if any(pattern.fullmatch(path) for pattern in globs for path in changed):
        return full
    return quick


def split_paths(raw: str) -> list[str]:
    """Split NUL-separated git path output, which git never quotes.

    Args:
        raw: Output of a git command run with -z.

    Returns:
        The paths, without empty entries.
    """
    return [path for path in raw.split("\0") if path]


def changed_paths(repo: Path, rev: str | None) -> list[str]:
    """List the paths the picker compares with the full-command globs.

    Args:
        repo: The repository root: ls-files lists untracked paths under the directory it runs in.
        rev: A commit to read against its first parent, or None to read the working tree against HEAD.

    Returns:
        The changed paths: with rev, the commit's own; without it, tracked changes (both names of a moved
        file) plus untracked files.

    Raises:
        GoalStateError: When rev does not resolve to a commit.
    """
    if rev is None:
        tracked = git(repo, "diff", "HEAD", "--name-only", *DIFF_PIN, "-z")
        untracked = git(repo, "ls-files", "--others", "--exclude-standard", "-z")
        return split_paths(tracked) + split_paths(untracked)
    try:
        commit = git(repo, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    except GoalStateError as error:
        raise GoalStateError(f"--rev {rev!r} is not a commit git can resolve") from error
    try:
        parent = git(repo, "rev-parse", "--verify", "--quiet", f"{commit}^")
    except GoalStateError:
        # A root commit has no first parent: compare it with the empty tree.
        parent = git(repo, "hash-object", "-t", "tree", os.devnull)
    return split_paths(git(repo, "diff", "--name-only", *DIFF_PIN, "-z", parent, commit))


def pick_test_command(repo: Path, state: Mapping[str, Json], full: str, rev: str | None) -> str:
    """Pick the test command for the current changes.

    Args:
        repo: Any directory inside the repository.
        state: The loaded state, read for mode and batch.
        full: The full test command, the dispatch's Test: line.
        rev: A commit whose changed paths to read, or None for the working tree.

    Returns:
        The quick command, or the full command on any doubt.

    Raises:
        GoalStateError: When rev does not resolve to a commit.
    """
    root = Path(git(repo, "rev-parse", "--show-toplevel"))
    changed = changed_paths(root, rev)
    try:
        quick, paths = tooling_lines((root / "spec.md").read_text())
    except (OSError, UnicodeDecodeError):
        return full
    quick_allowed = state.get("mode") in QUICK_MODES and state.get("batch") != SWEEP_BATCH
    return choose_test_command(quick, paths, changed, full, quick_allowed=quick_allowed)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser.

    Returns:
        The parser with one subcommand per operation.
    """
    parser = argparse.ArgumentParser(
        prog="goal-state.py", description="Working-tree tuple and run state for /bpe:goal."
    )
    parser.add_argument(
        "--state", type=Path, default=None, help="state file (default: .ai-sessions/goal/goal-state.json)"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("tree", help="print a tree id for the working tree")
    commands.add_parser("base", help="print the merge base of HEAD and the default branch")
    commands.add_parser("snapshot", help="record the tuple and print it")
    commands.add_parser("compare", help="compare the repository with the recorded tuple")
    commands.add_parser("path", help="print the state file path")
    commands.add_parser("show", help="print the state as JSON")
    set_parser = commands.add_parser("set", help="store KEY=VALUE pairs")
    set_parser.add_argument("pairs", nargs="+", metavar="KEY=VALUE")
    append_parser = commands.add_parser("append", help="add VALUE to the list at KEY")
    append_parser.add_argument("key")
    append_parser.add_argument("value")
    batch_parser = commands.add_parser("start-batch", help="begin a batch and reset batch-scoped keys")
    batch_parser.add_argument("name")
    tests_parser = commands.add_parser("run-tests", help="run one quoted test command and record the run")
    tests_parser.add_argument("words", nargs=argparse.REMAINDER, metavar="-- COMMAND")
    block_parser = commands.add_parser("check-block", help="compare a findings block's tree with the recorded tree")
    block_parser.add_argument("file", type=Path)
    delta_parser = commands.add_parser("delta", help="decide whether a fix pass stayed inside its findings")
    delta_parser.add_argument("base")
    delta_parser.add_argument("head")
    delta_parser.add_argument("--findings", type=Path, required=True)
    delta_parser.add_argument("--bound", type=int, default=DEFAULT_BOUND)
    near_parser = commands.add_parser("near-delta", help="print a delta's line counts and the findings next to it")
    near_parser.add_argument("base")
    near_parser.add_argument("head")
    near_parser.add_argument(
        "--findings",
        type=Path,
        default=None,
        help="findings block; blocks and harmless warns inside a hunk of the delta are printed after the line counts",
    )
    pick_parser = commands.add_parser("test-command", help="print the test command for the current changes")
    pick_parser.add_argument("--full", required=True, help="the full test command, the dispatch's Test: line")
    pick_parser.add_argument(
        "--rev", default=None, help="read the paths this commit changed against its first parent, not the working tree"
    )
    return parser


def run(args: argparse.Namespace, repo: Path) -> int:
    """Run the chosen subcommand.

    Args:
        args: Parsed arguments.
        repo: The working directory.

    Returns:
        The exit code.

    Raises:
        GoalStateError: When the command cannot complete.
    """
    command: str = args.command
    if command == "tree":
        print(tree_id(repo))
        return EXIT_OK
    if command == "base":
        print(merge_base(repo))
        return EXIT_OK
    path = state_path(repo, args.state)
    if command == "path":
        print(path)
        return EXIT_OK
    if command == "snapshot":
        current = snapshot_tuple(repo)
        state = load_state(path)
        state[TUPLE_KEY] = current
        save_state(path, state)
        print(json.dumps(current))
        return EXIT_OK
    if command == "show":
        try:
            branch: str | None = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        except GoalStateError:
            branch = None
        print(json.dumps({**load_state(path), "branch": branch}, indent=2, sort_keys=True))
        return EXIT_ON_DEFAULT if branch in PROTECTED_BRANCHES else EXIT_OK
    if command == "set":
        state = load_state(path)
        for pair in args.pairs:
            key, separator, value = pair.partition("=")
            if not separator or not key:
                raise GoalStateError(f"{pair!r} is not KEY=VALUE")
            state[key] = parse_value(value)
        save_state(path, state)
        return EXIT_OK
    if command == "append":
        state = load_state(path)
        append_to_list(state, args.key, parse_value(args.value))
        save_state(path, state)
        return EXIT_OK
    if command == "start-batch":
        state = {key: value for key, value in load_state(path).items() if key not in BATCH_SCOPED}
        state["batch"] = args.name
        state["iter"] = 0
        save_state(path, state)
        return EXIT_OK
    if command == "run-tests":
        return run_tests(repo, path, args.words)
    if command == "test-command":
        print(pick_test_command(repo, load_state(path), args.full, args.rev))
        return EXIT_OK
    if command == "delta":
        result = delta(repo, args.base, args.head, read_block(args.findings), args.bound)
        print(json.dumps(result))
        return EXIT_OK
    if command == "near-delta":
        findings_block = read_block(args.findings) if args.findings else None
        print("\n".join(near_delta(repo, args.base, args.head, findings_block)))
        return EXIT_OK
    recorded = load_state(path).get(TUPLE_KEY)
    if not isinstance(recorded, dict):
        raise GoalStateError("no snapshot is recorded; run snapshot first")
    if command == "check-block":
        block = read_block(args.file)
        status, detail = check_block(block, recorded)
        report: dict[str, Json] = {"status": status, "detail": detail}
        if status == "fresh":
            report["probes_dir_recorded"] = record_probes_dir(path, block)
        print(json.dumps(report))
        return EXIT_MISMATCH if status in MISMATCH_STATUSES else EXIT_OK
    result = compare(repo, recorded)
    print(json.dumps(result))
    return EXIT_OK if result["status"] == "same" else EXIT_MISMATCH


def main(argv: Sequence[str] | None = None, *, cwd: Path | None = None) -> int:
    """Entry point.

    Args:
        argv: Arguments after the program name; defaults to sys.argv.
        cwd: Directory to treat as the working directory; defaults to the current one.

    Returns:
        The exit code.
    """
    args = build_parser().parse_args(argv)
    repo = cwd if cwd is not None else Path.cwd()
    try:
        return run(args, repo)
    except GoalStateError as error:
        print(f"goal-state.py: {error}", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
