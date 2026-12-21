# ABOUTME: Builds a scratch git repo from a seeded or claims fixture over tests/fixtures/seeded/base/.
# ABOUTME: Shared by the seeded and claim fixture tests and run_validator_eval.py; loaded by path, not installed.
"""Build the scratch repo for a seeded validator fixture or a claims fixture.

A fixture directory holds ``key.json`` (the answer key), any setup patches the key names, and optional
reference-fix patches. A seeded fixture also holds ``change.patch`` (the diff under review); a claims fixture
holds a ``plan.md`` instead. ``build_base_repo`` copies the shared base project, commits it, and commits each
setup patch in order. ``build_patched_repo`` does that and then applies ``change.patch`` without committing,
which is the state a validator sees when it reviews an uncommitted batch.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import NotRequired, TypedDict

FIXTURES_ROOT = Path(__file__).resolve().parent.parent / "fixtures" / "seeded"
BASE_DIR = FIXTURES_ROOT / "base"
# Commits in a scratch repo skip the global hooks and signing, and carry a throwaway identity.
GIT_QUIET = (
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "user.name=fixture",
    "-c",
    "user.email=fixture@example.invalid",
)
IGNORED_COPY_NAMES = ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache")


class FixtureError(Exception):
    """A fixture is missing a file, or a patch does not apply."""


class ExpectedItem(TypedDict):
    """One finding a validator must report."""

    id: str
    severity: str
    file: str
    line: int
    scope: str
    sites: list[str]
    probe: str
    reference_fix: NotRequired[str]
    min_severity: NotRequired[str]
    owner_reason: NotRequired[str]


class ForbiddenItem(TypedDict):
    """A location a validator must not grade above max_severity."""

    id: str
    file: str
    max_severity: str
    line: NotRequired[int]
    reason: NotRequired[str]
    probe: NotRequired[str]


# The "pass" key is a keyword, so the functional syntax is the only way to declare it.
Key = TypedDict(
    "Key",
    {
        "pass": str,
        "setup": list[str],
        "expected": list[ExpectedItem],
        "forbidden": list[ForbiddenItem],
        "previous_findings": NotRequired[dict[str, object]],
        "linters": NotRequired[list[str]],
    },
)


def git(repo: Path, *args: str) -> str:
    """Run git in a scratch repo.

    Args:
        repo: The working directory.
        *args: Git arguments.

    Returns:
        Stdout with trailing whitespace removed.

    Raises:
        FixtureError: When git exits non-zero.
    """
    result = subprocess.run(["git", *GIT_QUIET, *args], cwd=repo, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise FixtureError(f"git {' '.join(args)} failed in {repo}: {result.stderr.strip()}")
    return result.stdout.strip()


def load_key(fixture: str | Path) -> Key:
    """Read a fixture's key.json.

    Args:
        fixture: A fixture name under FIXTURES_ROOT, or a directory path.

    Returns:
        The key as written; shape checks live in tests/test_seeded_fixtures.py.

    Raises:
        FixtureError: When the directory or key.json is missing, or key.json is not valid JSON.
    """
    fixture_dir = FIXTURES_ROOT / fixture
    key_path = fixture_dir / "key.json"
    if not fixture_dir.is_dir():
        raise FixtureError(f"fixture {fixture} not found: {fixture_dir} is not a directory")
    if not key_path.is_file():
        raise FixtureError(f"fixture {fixture} has no key.json")
    try:
        key: Key = json.loads(key_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise FixtureError(f"{key_path} is not valid JSON: {error}") from error
    return key


def apply_patch(repo: Path, patch: Path) -> None:
    """Check that a patch applies to the working tree, then apply it without staging.

    Args:
        repo: The scratch repo.
        patch: The patch file.

    Raises:
        FixtureError: When the patch file is missing or does not apply.
    """
    if not patch.is_file():
        raise FixtureError(f"patch file {patch.name} not found at {patch}")
    git(repo, "apply", "--check", str(patch))
    git(repo, "apply", str(patch))


def build_base_repo(fixture: str | Path, tmp_path: Path) -> Path:
    """Build the committed scratch repo for one fixture, with no change applied.

    Args:
        fixture: A fixture name under FIXTURES_ROOT, or a directory path.
        tmp_path: A directory the repo is created under, as ``tmp_path/repo``.

    Returns:
        The repo path. HEAD holds the base project plus each setup patch, one commit each, and the tree is clean.

    Raises:
        FixtureError: When a fixture file is missing or a setup patch does not apply.
    """
    key = load_key(fixture)
    fixture_dir = FIXTURES_ROOT / fixture
    repo = tmp_path / "repo"

    shutil.copytree(BASE_DIR, repo, ignore=shutil.ignore_patterns(*IGNORED_COPY_NAMES))
    git(repo, "init", "--quiet", "--initial-branch=main")
    git(repo, "add", "-A")
    git(repo, "commit", "--quiet", "-m", "base project")

    for patch_name in key["setup"]:
        apply_patch(repo, fixture_dir / patch_name)
        git(repo, "add", "-A")
        git(repo, "commit", "--quiet", "-m", f"setup: {patch_name}")
    return repo


def build_patched_repo(fixture: str | Path, tmp_path: Path) -> Path:
    """Build the scratch repo a validator reviews for one fixture.

    Args:
        fixture: A fixture name under FIXTURES_ROOT, or a directory path.
        tmp_path: A directory the repo is created under, as ``tmp_path/repo``.

    Returns:
        The repo path. HEAD holds the base project plus each setup patch, one commit each, and
        ``change.patch`` is applied on top, uncommitted.

    Raises:
        FixtureError: When a fixture file is missing or a patch does not apply.
    """
    repo = build_base_repo(fixture, tmp_path)
    apply_patch(repo, FIXTURES_ROOT / fixture / "change.patch")
    return repo
