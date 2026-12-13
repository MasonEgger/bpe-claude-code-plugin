# ABOUTME: Tests for bpe/hooks/install-check.py, run as a subprocess against a scratch plugins directory.
# ABOUTME: Pins the warning, every silent case, the version compare, the registration, and the size guard.
"""Tests for the install-check SessionStart hook."""

import importlib.util
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest
from test_artifact_check import PRE_07_SPEC, make_repo

REPO_ROOT = Path(__file__).resolve().parent.parent
BPE = REPO_ROOT / "bpe"
HOOK_PATH = BPE / "hooks" / "install-check.py"
HOOKS_JSON = BPE / "hooks" / "hooks.json"
COPIES = ("hooks/install-check.py", "hooks/artifact-check.py", "scripts/check-artifacts.py")

Result = tuple[int, str, str]


def write_json(path: Path, value: object) -> None:
    """Write a JSON file, creating its directory.

    Args:
        path: The file.
        value: The value to dump.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def make_plugins(
    tmp_path: Path, installed: str = "0.7.9", checkout: str = "0.7.10", source: str = "./bpe"
) -> tuple[Path, Path]:
    """Build a scratch plugins directory with an installed copy, a checkout, and the marketplace map.

    Args:
        tmp_path: The scratch directory.
        installed: The installed plugin's version.
        checkout: The checkout's plugin version.
        source: The `source` path the checkout's marketplace.json gives the plugin.

    Returns:
        The plugins directory and the installed hook script's path.
    """
    plugins = tmp_path / "plugins"
    root = plugins / "cache" / "mk" / "bpe" / installed
    for rel in COPIES:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(BPE / rel, target)
    write_json(root / ".claude-plugin" / "plugin.json", {"name": "bpe", "version": installed})
    mk = tmp_path / "checkout"
    write_json(
        mk / ".claude-plugin" / "marketplace.json", {"name": "mk", "plugins": [{"name": "bpe", "source": source}]}
    )
    write_json(mk / source / ".claude-plugin" / "plugin.json", {"name": "bpe", "version": checkout})
    write_json(plugins / "known_marketplaces.json", {"mk": {"installLocation": str(mk)}})
    return plugins, root / "hooks" / "install-check.py"


def session(cwd: Path, script: Path) -> Result:
    """Run the hook for a SessionStart event.

    Args:
        cwd: The event's `cwd`.
        script: The hook script.

    Returns:
        The exit code, stdout, and stderr.
    """
    return run_raw(json.dumps({"hook_event_name": "SessionStart", "cwd": str(cwd)}), script, cwd)


def run_raw(text: str, script: Path, cwd: Path) -> Result:
    """Run the hook with raw stdin.

    Args:
        text: The stdin contents.
        script: The hook script.
        cwd: The process working directory.

    Returns:
        The exit code, stdout, and stderr.
    """
    done = subprocess.run(
        [sys.executable, str(script)], input=text, capture_output=True, text=True, cwd=cwd, check=False
    )
    return done.returncode, done.stdout, done.stderr


def load_hook() -> ModuleType:
    """Load install-check.py as a module.

    Returns:
        The executed module.

    Raises:
        ImportError: When the script cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location("install_check", HOOK_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(str(HOOK_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assert_silent(result: Result) -> None:
    """Assert exit 0 with empty stdout and stderr.

    Args:
        result: The hook result.
    """
    assert result == (0, "", "")


class TestWarning:
    def test_newer_checkout_warns_each_reader(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path)
        repo = make_repo(tmp_path / "repo")
        code, out, err = session(repo, script)
        assert (code, err) == (0, "")
        data = json.loads(out)
        message = data["systemMessage"]
        assert "0.7.9" in message
        assert "0.7.10" in message
        assert "claude plugin update bpe@mk" in message
        extra = data["hookSpecificOutput"]
        assert extra["hookEventName"] == "SessionStart"
        assert extra["additionalContext"].startswith(message)
        assert "may be out of date" in extra["additionalContext"]

    def test_source_path_finds_the_plugin_directory(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path, source="./plugins/bpe")
        code, out, _ = session(make_repo(tmp_path / "repo"), script)
        assert code == 0
        assert "0.7.10" in json.loads(out)["systemMessage"]

    def test_versions_compare_as_integers(self) -> None:
        hook = load_hook()
        assert hook.parse_version("0.7.10") > hook.parse_version("0.7.9")
        assert not hook.parse_version("0.7.9") > hook.parse_version("0.7.10")

    @pytest.mark.parametrize("text", ["a.b.c", "0.7.x", "", "1..2", "-1.2.3", "latest"])
    def test_parse_version_rejects_non_integers(self, text: str) -> None:
        assert load_hook().parse_version(text) is None

    def test_locate_needs_the_cache_layout(self, tmp_path: Path) -> None:
        hook = load_hook()
        assert hook.locate(tmp_path / "plugins" / "cache" / "mk" / "bpe" / "0.7.9") == (
            tmp_path / "plugins",
            "mk",
            "bpe",
        )
        assert hook.locate(tmp_path / "a" / "b" / "c" / "d") is None


class TestSilence:
    def test_equal_versions(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path, installed="0.7.10", checkout="0.7.10")
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_installed_newer(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path, installed="0.7.10", checkout="0.7.9")
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_no_known_marketplaces(self, tmp_path: Path) -> None:
        plugins, script = make_plugins(tmp_path)
        (plugins / "known_marketplaces.json").unlink()
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_marketplace_missing_from_map(self, tmp_path: Path) -> None:
        plugins, script = make_plugins(tmp_path)
        write_json(plugins / "known_marketplaces.json", {"other": {"installLocation": str(tmp_path / "checkout")}})
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_missing_checkout(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path)
        shutil.rmtree(tmp_path / "checkout")
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_marketplace_does_not_list_the_plugin(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path)
        write_json(
            tmp_path / "checkout" / ".claude-plugin" / "marketplace.json",
            {"plugins": [{"name": "other", "source": "./bpe"}]},
        )
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    @pytest.mark.parametrize("bad", ["latest", "0.7.x", "1..2"])
    def test_unparsable_checkout_version(self, tmp_path: Path, bad: str) -> None:
        _, script = make_plugins(tmp_path, checkout=bad)
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_unparsable_installed_version(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path, installed="latest")
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_json_that_does_not_parse(self, tmp_path: Path) -> None:
        plugins, script = make_plugins(tmp_path)
        (plugins / "known_marketplaces.json").write_text("{not json")
        assert_silent(session(make_repo(tmp_path / "repo"), script))

    def test_repo_copy_is_not_under_the_cache(self, tmp_path: Path) -> None:
        make_plugins(tmp_path)
        assert_silent(session(make_repo(tmp_path / "repo"), HOOK_PATH))

    def test_repo_with_no_spec(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path)
        repo = tmp_path / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
        assert_silent(session(repo, script))

    def test_pre_07_spec(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path)
        repo = make_repo(tmp_path / "repo", {"spec.md": PRE_07_SPEC})
        assert_silent(session(repo, script))

    def test_non_git_directory(self, tmp_path: Path) -> None:
        _, script = make_plugins(tmp_path)
        plain = tmp_path / "plain"
        plain.mkdir()
        assert_silent(session(plain, script))

    @pytest.mark.parametrize("text", ["", "not json", "[]", '{"hook_event_name": "SessionStart"}'])
    def test_bad_stdin(self, tmp_path: Path, text: str) -> None:
        _, script = make_plugins(tmp_path)
        assert_silent(run_raw(text, script, tmp_path))


class TestRegistration:
    def test_registered_under_session_start(self) -> None:
        config = json.loads(HOOKS_JSON.read_text())["hooks"]["SessionStart"]
        commands = [(hook["command"], hook["timeout"]) for group in config for hook in group["hooks"]]
        assert ('python3 "${CLAUDE_PLUGIN_ROOT}/hooks/install-check.py"', 10) in commands

    def test_description_names_all_three_hooks(self) -> None:
        description = json.loads(HOOKS_JSON.read_text())["description"]
        for name in ("context-check", "artifact-check", "install-check"):
            assert name in description


class TestSizeGuard:
    def test_large_marketplace_map_finishes_in_time_and_is_silent(self, tmp_path: Path) -> None:
        plugins, script = make_plugins(tmp_path)
        known = json.loads((plugins / "known_marketplaces.json").read_text())
        known["pad"] = "x" * 50_000_000
        write_json(plugins / "known_marketplaces.json", known)
        repo = make_repo(tmp_path / "repo")
        start = time.monotonic()
        result = session(repo, script)
        assert time.monotonic() - start < 10
        assert_silent(result)
