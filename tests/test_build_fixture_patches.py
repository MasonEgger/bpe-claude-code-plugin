# ABOUTME: Tests for tests/eval/build_fixture_patches.py, which rebuilds the first-review and fix-regression patches.
# ABOUTME: Pins its output byte-for-byte to the committed patches and checks it never writes outside --output-dir.
"""Tests for the fixture patch builder."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = REPO_ROOT / "tests" / "eval"
SEEDED = REPO_ROOT / "tests" / "fixtures" / "seeded"
PATCHES = (
    "first-review/change.patch",
    "first-review/fix-class.patch",
    "first-review/fix-bug.patch",
    "first-review/fix-readme.patch",
    "fix-regression/first-review.patch",
    "fix-regression/change.patch",
)


@pytest.fixture(scope="module")
def builder() -> ModuleType:
    """Load build_fixture_patches.py by path, with tests/eval on sys.path for its sibling imports.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    sys.path.insert(0, str(EVAL_DIR))
    try:
        spec = importlib.util.spec_from_file_location("build_fixture_patches", EVAL_DIR / "build_fixture_patches.py")
        if spec is None or spec.loader is None:
            raise ImportError("cannot load build_fixture_patches.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(EVAL_DIR))
    return module


@pytest.fixture(scope="module")
def built(builder: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run the builder once into a temporary directory.

    Returns:
        The output directory.
    """
    output = tmp_path_factory.mktemp("patches") / "out"
    assert builder.main(["--output-dir", str(output)]) == 0
    return output


def repo_status() -> str:
    return subprocess.run(
        ["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout


def test_a_run_writes_exactly_the_six_patches(built: Path) -> None:
    written = sorted(path.relative_to(built).as_posix() for path in built.rglob("*") if path.is_file())
    assert written == sorted(PATCHES)


@pytest.mark.parametrize("name", PATCHES)
def test_each_patch_is_byte_identical_to_the_committed_one(built: Path, name: str) -> None:
    assert (built / name).read_bytes() == (SEEDED / name).read_bytes()


def test_a_run_with_no_output_dir_exits_two_and_writes_nothing(
    builder: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exit_info:
        builder.main([])
    assert exit_info.value.code == 2
    assert list(tmp_path.iterdir()) == []


def test_a_run_leaves_the_repo_status_unchanged(builder: ModuleType, tmp_path: Path) -> None:
    before = repo_status()
    assert builder.main(["--output-dir", str(tmp_path / "out")]) == 0
    assert repo_status() == before


def test_the_script_runs_as_a_subprocess(tmp_path: Path) -> None:
    output = tmp_path / "out"
    result = subprocess.run(
        ["uv", "run", "python", str(EVAL_DIR / "build_fixture_patches.py"), "--output-dir", str(output)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert sorted(path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()) == sorted(
        PATCHES
    )


HOSTILE_GIT_CONFIG = """\
[diff]
\tnoprefix = true
\tmnemonicPrefix = true
\talgorithm = patience
\tcontext = 5
\tinterHunkContext = 4
\tsuppressBlankEmpty = true
\tcolorMoved = zebra
[core]
\tabbrev = 12
\tautocrlf = true
\twhitespace = trailing-space
[color]
\tui = always
[commit]
\tgpgsign = true
"""


def test_the_patches_do_not_depend_on_the_users_git_config_or_environment(
    builder: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "gitconfig"
    config.write_text(HOSTILE_GIT_CONFIG, encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(config))
    monkeypatch.setenv("GIT_DIFF_OPTS", "--unified=9")
    monkeypatch.setenv("GIT_EXTERNAL_DIFF", "/bin/false")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "diff.noprefix")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    # A global attributes file is read from XDG_CONFIG_HOME, apart from any git config.
    attributes = tmp_path / "xdg" / "git" / "attributes"
    attributes.parent.mkdir(parents=True)
    attributes.write_text("*.py diff=python\n", encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    output = tmp_path / "out"
    assert builder.main(["--output-dir", str(output)]) == 0
    for name in PATCHES:
        assert (output / name).read_bytes() == (SEEDED / name).read_bytes(), name
    assert os.environ["GIT_DIFF_OPTS"] == "--unified=9"
