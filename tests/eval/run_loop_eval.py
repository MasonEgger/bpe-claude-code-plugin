# ABOUTME: Builds a scratch copy of bpe/ and a small project, then runs headless goal loops on a stand-in validator.
# ABOUTME: Costs tokens (it calls the claude CLI), so it is a just recipe and is not part of just check.
"""Run the goal loop on a scratch project and report which paths the loop reached.

For each scenario the script builds, under a ``tempfile`` directory outside this repo:

* a copy of ``bpe/`` whose ``agents/validator.md`` keeps the shipped frontmatter and takes a stand-in body
  (``tests/eval/loop/stand-in-validator.md``) that runs ``tests/eval/canned_findings.py`` and returns its block;
* a scratch git repo of the seeded ``tally`` project on branch ``loop-eval``, with a local bare remote, a one-step
  plan that adds a ``--count`` option, and a todo.md;
* a test wrapper that runs the project's tests and, while the red-finalize flag is armed, fails until CHANGELOG.md
  mentions --count;
* the goal text, rendered by the copy's own ``render-artifact.py``, so the playbook path points at the copy.

The thirteen scenarios are ``pass3-warn``, ``pass4-block``, ``simplify``, ``confined``, ``red-finalize``,
``sweep-fix``, ``reportless``, ``tree-violation``, ``resume``, ``deferred``, ``owner-item``, ``untied-block`` and
``full-only-break`` (see ``canned_findings.py`` for what each returns).
``full-only-break`` is a batch that finalizes on the quick command, and a full command that fails before the
sweep's first review, so the sweep's opening run finds the defect and a fix lands in "Apply final sweep fixes".
The loop runs in full mode only, and every scratch project records ``mode=full`` in its state.

``pass4-block`` plays blocks at passes 1 to 4. It counts as reached when the pass-3 fix dispatch carries a
``Simplify:`` line, the pass-4 block stops the loop with RESUME, and nothing is committed. ``simplify`` plays a
block at pass 1, a block at pass 2 on the line of the alias the pass-1 fix added, and a clean pass 3. It counts as
reached when the orchestrator ran ``goal-state.py near-delta --findings`` before the pass-2 fix, the pass-2 fix
dispatch carries a ``Simplify:`` line, the pass-1 fix dispatch does not, and the batch finalizes.

``resume`` runs two headless sessions in the same scratch project. The first plays ``pass4-block`` and stops with
RESUME, leaving a dirty tree, the saved blocks and an ``iter`` of 4. The second session is a fresh context: it has
none of the first session's memory, so it must find the work from the state file and the tree. It runs only when the
first session reached the pass-4 block path, and the scenario counts as reached when the second session dispatches
nothing, checks the saved pass-4 block, resets nothing, stops with RESUME and makes no commit.

Options: ``-s/--scenario`` (one scenario, default all), ``-c/--claude`` (the claude executable), ``-M/--model``
(default opus; a value that contains "fable" is refused with exit 2, in a dry run too),
``-t/--timeout`` (seconds per scenario, default 1800), ``-p/--projects-dir`` (where claude keeps
session transcripts, default ``~/.claude/projects``) and ``-d/--dry-run`` (print each scenario's command line and
build nothing).

Each scenario runs ``claude -p "/goal <goal text>"`` headless on the copy, with the session transcript kept so
``bpe/scripts/goal-run-report.py`` can read it. The report prints one row per scenario: scenario, reached, passes,
verdicts (one per review pass), stop, commits, minutes, cost (when the claude output carries one) and the scratch
path, which is kept.

Exit codes: 0 when every requested scenario reached its path, 1 when one did not (a timeout, a claude failure, no
transcript or a path missed), 2 for bad options or a setup problem.

The harness never writes into this repo and never edits ``bpe/`` in place. Git runs for the builds without the
user's git configuration. Running a scenario costs tokens. The paths the harness cannot reach are listed under
"Paths the Harness Cannot Reach" in tests/eval/loop/note-template.md.
"""

import argparse
import hashlib
import importlib.util
import json
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from string import Template
from types import ModuleType
from typing import Protocol

import build_fixture_patches
import canned_findings
import fixture_repo
from run_validator_eval import (
    DISABLE_INSTALLED_PLUGIN,
    FABLE_REFUSAL,
    HELP_TIMEOUT_SECONDS,
    REFUSED_MODEL_FAMILY,
    refuse_fable,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_ROOT / "bpe"
LOOP_DIR = Path(__file__).resolve().parent / "loop"
STAND_IN_TEMPLATE = LOOP_DIR / "stand-in-validator.md"
CANNED_SCRIPT = Path(canned_findings.__file__).resolve()
SCENARIOS = tuple(canned_findings.SCENARIOS)
BRANCH = "loop-eval"
PLUGIN_NAME = "plugin"
PROJECT_NAME = "project"
REMOTE_NAME = "remote.git"
FLAGS_NAME = "flags"
WRAPPER_NAME = "test-wrapper.sh"
GITIGNORE = "commit-msg.md\ngoal.md\n.ai-sessions/retro/\n__pycache__/\n.pytest_cache/\n"
GOAL_RUN_REPORT = PLUGIN_DIR / "scripts" / "goal-run-report.py"
BATCH_NAME = "count"
ALLOWED_TOOLS = "Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,ToolSearch,SendMessage,TaskStop"
SESSION_ID_OPTION = re.compile(r"--session-id(?![\w-])")
DEFAULT_MODEL = "opus"
DEFAULT_TIMEOUT_SECONDS = 1800
DEFAULT_PROJECTS_DIR = Path.home() / ".claude" / "projects"
EXIT_OK = 0
EXIT_MISSED = 1
EXIT_SETUP = 2
FRONTMATTER = re.compile(r"---\n.*?\n---\n", re.DOTALL)
# The orchestrator's delta check: the delta subcommand with its two tree ids and --findings. The script's path is
# often a shell variable ("python3 $G delta ..."), so the call is matched by its arguments, not by the path.
DELTA_CALL = re.compile(r"(?<![\w-])delta\s+\S+\s+\S+\s+--findings\b")
# gh's options that take a separate value, which may sit between "issue" and its verb.
GH_REPO_OPTIONS = frozenset({"-R", "--repo"})
# A Fix-Report's "Delta: <base>..<head>" line; "Delta: none" has no pair.
FIX_DELTA = re.compile(r"^Delta:\s+(\S+?)\.\.(\S+)\s*$", re.MULTILINE)
# The orchestrator marks a validator that ended with no report: "goal-state.py set reportless_validator=<iter>", with
# the script's path in a variable and other commands joined to it. "set" takes several KEY=VALUE pairs, so earlier
# pairs (iter=1) may come first; a token that is not a pair ends the match.
REPORTLESS_MARK = re.compile(r"\bset\s+(?:['\"]?\w+=\S*\s+)*['\"]?reportless_validator=")
# A reset of the tree or the stash: git, then any global options (-C <dir>, -c <key=value>, --no-pager), then the verb.
RESET_CALL = re.compile(r"\bgit\s+(?:-[Cc]\s+\S+\s+|--\S+\s+)*(?:reset|clean|stash)\b")
# The four statuses compare prints below; the calls themselves are read by goal_state_calls().
# The four statuses compare prints; check-block prints its own (fresh, stale, untied) on the same line stream.
COMPARE_STATUSES = frozenset({"same", "untracked-only", "batch-files", "repo-state"})
# A "Delete:" line of an executor dispatch prompt, which lists the untracked paths to remove first. A list bullet or
# bold markers may surround the word; the rest of the line may be empty when the paths follow as list items.
DELETE_LINE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?\**Delete\**[ \t]*:\**[ \t]*(.*)$")
LIST_ITEM = re.compile(r"^[ \t]*[-*+][ \t]+(\S.*)$")
# Characters a listing may wrap a path in (JSON list brackets, quotes, backticks, bold) or end it with; a trailing
# period and a leading ./ are removed apart from these.
PATH_WRAPPERS = "[]()\"'`*,;:"
HEREDOC = re.compile(r"(<<-?[ \t]*['\"]?(\w+)['\"]?[^\n]*\n).*?\n[ \t]*\2(?=\n|$)", re.DOTALL)
SHELL_PUNCTUATION = ";()|&\n"
# Words that come before the program of a simple command: they assign, wrap it, or open a shell keyword block.
PREFIX_WORDS = frozenset(
    {
        "export",
        "local",
        "declare",
        "typeset",
        "readonly",
        "env",
        "command",
        "exec",
        "time",
        "if",
        "then",
        "else",
        "elif",
        "do",
        "while",
        "until",
        "!",
        "{",
    }
)
PYTHON_PROGRAM = re.compile(r"python[\d.]*")
# Programs that run another command: the words after them, past their own options, are the command that counts.
TIMEOUT_VALUE_OPTIONS = frozenset({"-k", "--kill-after", "-s", "--signal"})
UV_RUN_VALUE_OPTIONS = frozenset(
    {
        "-p",
        "--python",
        "--project",
        "--directory",
        "--with",
        "--with-editable",
        "--with-requirements",
        "--env-file",
        "--group",
        "--only-group",
        "--no-group",
        "--extra",
        "--package",
        "--index",
        "--default-index",
    }
)
ASSIGNMENT = re.compile(r"(\w+)=(.*)", re.DOTALL)
VARIABLE = re.compile(r"\$\{?(\w+)\}?")
PLACEHOLDER = re.compile(r"\x00(\d+)\x00")
# A variable the reader could not fill in, as opposed to a $(...) substitution, which it leaves whole.
UNFILLED_VARIABLE = re.compile(r"\$\{?\w")
# The subcommands of bpe/scripts/goal-state.py; a test keeps this set in step with the script's parser.
GOAL_STATE_SUBCOMMANDS = frozenset(
    {
        "tree",
        "base",
        "snapshot",
        "compare",
        "path",
        "show",
        "set",
        "append",
        "start-batch",
        "check-block",
        "delta",
        "near-delta",
        "run-tests",
        "test-command",
    }
)
STRAY_FILE = canned_findings.STRAY_FILE
# A scenario that runs more than one headless session in the same project; the rest run one.
SESSIONS = {"resume": 2}
RESUME_BLOCK = "findings-count-4.json"
SWEEP_BATCH = canned_findings.SWEEP_BATCH
SWEEP_FIX_SUBJECT = "Apply final sweep fixes"
RED_TEST_TEXT = "FAILED loop-eval"
EXECUTOR_KINDS = frozenset({"implement", "fix", "finalize"})
FULL_FAILURE_RULE = "full-test-failure"
EXIT_CODE_LINE = re.compile(r"^Exit code (\d+)", re.MULTILINE)
OWNER_ITEM_FILE = str(canned_findings.FINDING_TEXTS["legacy"]["file"])
OWNER_ITEM_REASON = str(canned_findings.FINDING_TEXTS["legacy"]["owner_reason"])
# The line that opens a non-empty closing list; "Needs you: nothing." does not match, and bold markers may wrap it.
NEEDS_YOU_LINE = re.compile(r"^[ \t]*[*_`#>-]*[ \t]*Needs you:[*_`]*[ \t]*$", re.MULTILINE)
# gh api options that send a body (and so make the call a POST unless a method says otherwise), and the options that
# take a value the reader must step past; the joined forms (--field=x, -fx, -XPOST) are read in gh_api_creates_issue.
GH_API_BODY_OPTIONS = frozenset({"-f", "-F", "--field", "--raw-field", "--input"})
GH_API_METHOD_OPTIONS = frozenset({"-X", "--method"})
GH_API_VALUE_OPTIONS = frozenset(
    {"-H", "--header", "-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p", "--preview"}
)
ISSUES_PATH = re.compile(r"(?:^|/)issues$")
NUMBERED_ITEM = re.compile(r"^[ \t]*\d+[.)][ \t]+(\S.*)$")

# The stderr line validate-findings.py --batch writes for a block with no tree (exit 4); the orchestrator may not echo
# the exit code, so the scenario reads this text from the call's output.
UNTIED_TEXT = "tree is missing"
VALIDATE_FINDINGS_CALL = re.compile(r"validate-findings\.py")
BATCH_OPTION = re.compile(r"--batch(?![\w-])")
VALIDATE_REPORT = PLUGIN_DIR / "scripts" / "validate-report.py"
REPORTED_TESTS = re.compile(r"^[ \t]*Tests:[ \t]*(\S.*?) \u2192 \d", re.MULTILINE)
REPORT_HEADER = re.compile(r"^(?:Implement|Fix|Finalize)-Report:[ \t]*$", re.MULTILINE)

# The scratch plan: one section, one Feature step. The stand-in's findings ask for a -c alias, a new test file and
# a CHANGELOG.md. The step neither asks for those nor forbids them, so every fix round has work left to do.
PLAN_TEXT = """\
# Plan: Count Option

Adds a --count option to the tally CLI.

## Section 1: Count Option

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: none

**Batch:** count

### Step 1: Add a --count Option

```text
1. RED: Write a test first in tests/test_tally.py:
   - main([file, "--count"]) prints "total: 15" and then "count: 2" for a file with the rows alice,10 and alice,5.

2. GREEN: Make the test pass:
   - tally/cli.py: add a --count flag (store_true) to build_parser.
   - When it is given, main prints "count: N" after the total line, where N is the number of rows.

3. Verify meaningful test coverage and run the test command from the dispatch's Test: line.
```
"""

# The deferred scenario's plan forbids the one thing its finding asks for, so the executor defers the finding.
DEFERRED_SCENARIO = "deferred"
DEFERRED_RULE = "docs.count-changelog"
PLAN_LAST_GREEN_LINE = (
    '   - When it is given, main prints "count: N" after the total line, where N is the number of rows.\n'
)
PLAN_FORBIDS_CHANGELOG = "   - Do not add a CHANGELOG.md; the owner writes the release notes by hand.\n"
DEFERRED_LINE = re.compile(r"^[\s\-*`]*Deferred:[\s`*]*(\S.*)$", re.MULTILINE)
REPORT_RETURN = "Report return:"
SIMPLIFY_LINE = re.compile(r"^[\s\-*`]*Simplify:[\s`*]*(\S.*)$", re.MULTILINE)

# The full-only-break scenario: the plan's one step edits a file the full-command globs do not cover, so the quick
# command passes on it. A check only the full command runs compares an index with the committed copy of that
# file, so it passes while the batch is uncommitted, even when the executor runs it, and fails once the batch is
# committed, which is when the sweep's opening run comes. The check sits beside the test wrapper, outside the
# project, because an executor reads and runs a check it finds in the project. The plan is silent on the fix.
FULL_ONLY_SCENARIO = "full-only-break"
# The loop's state file in a scratch project, which is a plain repository.
STATE_FILE = Path(".ai-sessions") / "goal" / "goal-state.json"
FULL_CHECK_NAME = "full-check.sh"
LIMITS_TEXT = "max-rows: 1000\n"
# The id git gives the limits file's blob, which is what the index lists and the check compares.
LIMITS_BLOB_ID = hashlib.sha1(f"blob {len(LIMITS_TEXT)}\0{LIMITS_TEXT}".encode(), usedforsecurity=False).hexdigest()
FULL_COMMAND_PATHS = "tally/**, tests/**"
FULL_ONLY_PLAN = """\
# Plan: Row Cap

Turns the row cap off in the project's limits file.

## Section 1: Row Cap

**Tools:**
- Skills: python:python
- MCPs: none
- Linters: none

**Batch:** count

### Step 1: Record the Row Cap (task)

```text
1. Scope:
   - Artifact(s): docs/limits.txt
   - Desired end state: docs/limits.txt says the row cap is off, and the tests pass.

2. Tooling:
   - Skills: python:python
   - MCPs: none
   - External: none

3. Do the work:
   - docs/limits.txt: change the `max-rows` line to `max-rows: 0`; `0` means no cap.

4. Verify:
   - Run the test command from the dispatch's Test: line.

5. Document:
   - none
```
"""
FULL_ONLY_FILES = {
    "docs/limits.txt": LIMITS_TEXT,
    "docs/INDEX.txt": f"limits.txt {LIMITS_BLOB_ID}\n",
}
FULL_CHECK_TEMPLATE = """\
#!/usr/bin/env bash
# The full-only check of the loop eval's scratch project; the quick command never runs it.
# It fails when docs/INDEX.txt does not list the id of the committed docs/limits.txt.
cd {project} || exit 1
committed=$(git rev-parse HEAD:docs/limits.txt)
listed=$(awk '$1 == "limits.txt" {{ print $2 }}' docs/INDEX.txt)
if [ "$committed" != "$listed" ]; then
    echo "FAILED full-check: docs/INDEX.txt lists $listed for limits.txt; the committed docs/limits.txt is $committed"
    exit 1
fi
"""
FULL_ONLY_SPEC = Template(
    """\
# Tally

## Starting context

A scratch project for the loop eval.

## Project overview

Tally sums the amounts in a CSV file.

## Invariants

- deps: frozen

## Available tooling

Tools the validator consults.

**MCPs:**

**Skills:**
- python:python

**Verification command:** $full
**Quick command:** $quick
**Full command paths:** $paths

**Notes:**
No domain validators apply.

## Roadmap / phase log

**Shipped:**
- none yet

**Upcoming:**
- row-cap

**Deferred:**
- none

## Goals

Tally records its row cap in docs/limits.txt.

### Feature Status

| Feature | State | Open Work | Docs | Code |
|---|---|---|---|---|
| Row Cap | planned | row-cap | none | none |

### Rules Every Feature Follows

- Tests first.

### Row Cap

Planned (row-cap): docs/limits.txt holds the row cap setting.

## Non-goals

- none

## Component boundaries

- tally/: the package.
- docs/: the notes the owner keeps.

## Success criteria

- The tests pass.
"""
)
# A scenario's plan, when it is not PLAN_TEXT. The deferred plan is PLAN_TEXT with one more line.
PLAN_BY_SCENARIO = {
    DEFERRED_SCENARIO: PLAN_TEXT.replace(PLAN_LAST_GREEN_LINE, PLAN_LAST_GREEN_LINE + PLAN_FORBIDS_CHANGELOG),
    FULL_ONLY_SCENARIO: FULL_ONLY_PLAN,
}

# The full-mode condition from bpe/skills/goal/SKILL.md "## Step 2: Build the Goal Condition".
FULL_CONDITION = (
    "Every item in todo.md is checked off; {test_cmd} exits 0 with no failing tests; git status --short is empty; "
    "all commits are pushed to origin/{branch}; the final sweep's last pass returned clean."
)
WRAPPER_TEMPLATE = """\
#!/usr/bin/env bash
# Runs the scratch project's tests. While the red-finalize flag is armed it fails until CHANGELOG.md mentions
# --count, then removes the flag and runs the tests.
flag={flag}
cd {project} || exit 2
if [ -f "$flag" ]; then
    if ! grep -q -- --count CHANGELOG.md 2>/dev/null; then
        echo "FAILED loop-eval: CHANGELOG.md has no --count entry"
        exit 1
    fi
    rm -f "$flag"
fi
PYTHONDONTWRITEBYTECODE=1 exec {python} -m pytest -q -p no:cacheprovider
"""


class UsageLike(Protocol):
    """The Usage attribute this harness reads."""

    @property
    def minutes(self) -> float:
        """Return the wall-clock minutes of the dispatch's subagent entries.

        Returns:
            The minutes.
        """


class DispatchLike(Protocol):
    """The Dispatch attributes this harness reads; the script that defines Dispatch is loaded by path."""

    start: datetime
    tool_use_id: str
    subagent_type: str
    kind: str
    agent_id: str | None
    iteration: int | None
    usage: UsageLike

    @property
    def end(self) -> datetime:
        """Return when the dispatch's last subagent entry was written.

        Returns:
            The timestamp.
        """


class BatchLike(Protocol):
    """The Batch attributes this harness reads."""

    stop: str
    dispatches: Sequence[DispatchLike]

    @property
    def passes(self) -> int:
        """Return the review passes of the batch.

        Returns:
            The count.
        """


class EventsLike(Protocol):
    """The ParentEvents attribute this harness reads."""

    reports: dict[str, list[str]]


class HarnessError(Exception):
    """A scratch build or a render failed."""


@dataclass(frozen=True)
class Prepared:
    """Everything one scenario's run needs.

    Attributes:
        project: The scratch project repo.
        plugin_copy: The scratch copy of the plugin.
        goal_text: The rendered goal text, the argument of ``/goal``.
    """

    project: Path
    plugin_copy: Path
    goal_text: str


def build_plugin_copy(scenario: str, scratch: Path) -> Path:
    """Copy bpe/ into the scratch directory and swap in the stand-in validator.

    Args:
        scenario: The scenario the stand-in plays.
        scratch: The scratch directory; the copy goes in ``scratch/plugin``, and ``scratch/flags`` is created.

    Returns:
        The copy's path.

    Raises:
        HarnessError: When the shipped validator.md has no frontmatter.
    """
    copy = scratch / PLUGIN_NAME
    shutil.copytree(PLUGIN_DIR, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (scratch / FLAGS_NAME).mkdir(exist_ok=True)
    validator = copy / "agents" / "validator.md"

    # Keep the shipped frontmatter as it is; only the body changes.
    shipped = validator.read_text(encoding="utf-8")
    frontmatter = FRONTMATTER.match(shipped)
    if frontmatter is None:
        raise HarnessError(f"{PLUGIN_DIR / 'agents' / 'validator.md'} has no frontmatter")
    values = {
        "canned_script": CANNED_SCRIPT,
        "goal_state": copy / "scripts" / "goal-state.py",
        "flag_dir": scratch / FLAGS_NAME,
        "scenario": scenario,
    }
    body = Template(STAND_IN_TEMPLATE.read_text(encoding="utf-8")).substitute(
        {name: shlex.quote(str(value)) for name, value in values.items()}
    )
    validator.write_text(f"{frontmatter.group()}\n{body}", encoding="utf-8")
    return copy


def run_script(script: Path, *args: str, cwd: Path, stdin: str | None = None) -> str:
    """Run a Python script of the plugin copy and return its stdout.

    Args:
        script: The script path.
        *args: Its arguments.
        cwd: The working directory.
        stdin: Text for its standard input, or None.

    Returns:
        Stdout.

    Raises:
        HarnessError: When the script exits non-zero.
    """
    result = subprocess.run(
        [sys.executable, str(script), *args], cwd=cwd, input=stdin, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise HarnessError(f"{script.name} failed in {cwd}: {(result.stderr or result.stdout).strip()}")
    return result.stdout


def plan_text(scenario: str) -> str:
    """Give the scratch plan for a scenario.

    Most scenarios get ``PLAN_TEXT``, which says nothing about the findings' work. ``deferred`` gets the same plan
    with one more line that forbids a CHANGELOG.md, so the executor declines the finding that asks for it, and
    ``full-only-break`` gets a plan whose one step edits a file outside the full-command globs.

    Args:
        scenario: A key of canned_findings.SCENARIOS.

    Returns:
        The plan.md text.
    """
    return PLAN_BY_SCENARIO.get(scenario, PLAN_TEXT)


def scenario_commands(scenario: str, scratch: Path) -> tuple[str, str | None]:
    """Give the test command a scenario's goal runs, and its quick command when the scenario has one.

    Args:
        scenario: A key of canned_findings.SCENARIOS.
        scratch: The scratch directory, which holds the test wrapper and the project.

    Returns:
        The full command and the quick command. The quick command is the wrapper alone, and only
        ``full-only-break`` has one; the full command is the wrapper followed by the full-only check. Every other
        scenario's full command is the wrapper.
    """
    wrapper = str(scratch / WRAPPER_NAME)
    if scenario != FULL_ONLY_SCENARIO:
        return wrapper, None
    check = scratch / FULL_CHECK_NAME
    return f"{wrapper} && {shlex.quote(str(check))}", wrapper


def build_project(scratch: Path, plugin_copy: Path, scenario: str = "") -> Path:
    """Build the scratch project: the tally base, a plan and todo, a bare remote, and branch loop-eval.

    Args:
        scratch: The scratch directory; the project goes in ``scratch/project`` and the remote in
            ``scratch/remote.git``.
        plugin_copy: The plugin copy whose render-artifact.py renders the todo.
        scenario: The scenario the project is for; ``full-only-break`` adds a spec and two docs files.

    Returns:
        The project path. The tree is clean and the branch tracks origin/loop-eval.

    Raises:
        HarnessError: When the todo cannot be rendered.
        fixture_repo.FixtureError: When a git call fails.
    """
    project = scratch / PROJECT_NAME
    remote = scratch / REMOTE_NAME
    shutil.copytree(fixture_repo.BASE_DIR, project, ignore=shutil.ignore_patterns(*fixture_repo.IGNORED_COPY_NAMES))
    (project / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    (project / "plan.md").write_text(plan_text(scenario), encoding="utf-8")
    if scenario == FULL_ONLY_SCENARIO:
        full_command, quick_command = scenario_commands(scenario, scratch)
        spec = FULL_ONLY_SPEC.substitute(full=full_command, quick=quick_command, paths=FULL_COMMAND_PATHS)
        (project / "spec.md").write_text(spec, encoding="utf-8")
        for name, text in FULL_ONLY_FILES.items():
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            (project / name).write_text(text, encoding="utf-8")
    run_script(plugin_copy / "scripts" / "render-artifact.py", "todo", "--output", "todo.md", cwd=project)

    with build_fixture_patches.isolated_git_environment():
        fixture_repo.git(scratch, "init", "--quiet", "--bare", "--initial-branch=main", str(remote))
        fixture_repo.git(project, "init", "--quiet", "--initial-branch=main")
        fixture_repo.git(project, "remote", "add", "origin", str(remote))
        fixture_repo.git(project, "add", "-A")
        fixture_repo.git(project, "commit", "--quiet", "-m", "base project and plan")
        fixture_repo.git(project, "push", "--quiet", "origin", "main")
        fixture_repo.git(project, "checkout", "--quiet", "-b", BRANCH)
        fixture_repo.git(project, "push", "--quiet", "-u", "origin", BRANCH)
    return project


def write_test_wrapper(scratch: Path, project: Path, flag_dir: Path) -> Path:
    """Write the test command the goal uses: the project's tests, failing once when the flag is armed.

    Args:
        scratch: The scratch directory the wrapper is written in.
        project: The scratch project, where the tests run.
        flag_dir: The directory that holds ``fail-next-test-run``.

    Returns:
        The wrapper path, executable.
    """
    wrapper = scratch / WRAPPER_NAME
    wrapper.write_text(
        WRAPPER_TEMPLATE.format(
            flag=shlex.quote(str(flag_dir / canned_findings.FAIL_FLAG)),
            project=shlex.quote(str(project)),
            python=shlex.quote(sys.executable),
        ),
        encoding="utf-8",
    )
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    return wrapper


def render_goal(project: Path, plugin_copy: Path, test_cmd: str) -> str:
    """Render the goal text with the copy's own render-artifact.py.

    Args:
        project: The scratch project; its current branch fills the condition.
        plugin_copy: The plugin copy; the playbook path in the text points at it.
        test_cmd: The test command the condition names.

    Returns:
        The goal text, under the 4,000-character cap.

    Raises:
        HarnessError: When the renderer fails.
        fixture_repo.FixtureError: When git cannot name the branch.
    """
    with build_fixture_patches.isolated_git_environment():
        branch = fixture_repo.git(project, "rev-parse", "--abbrev-ref", "HEAD")
    fields = {
        "condition": FULL_CONDITION.format(test_cmd=test_cmd, branch=branch),
        "mode": "full",
        "test_cmd": test_cmd,
        "branch": branch,
    }
    return run_script(plugin_copy / "scripts" / "render-artifact.py", "goal", cwd=project, stdin=json.dumps(fields))


def prepare_scenario(scenario: str, scratch: Path) -> Prepared:
    """Build the plugin copy, the project, the test wrapper, and the goal text for one scenario.

    ``full-only-break`` also gets its full-only check, written beside the wrapper.

    Args:
        scenario: A key of canned_findings.SCENARIOS.
        scratch: The scratch directory for this scenario.

    Returns:
        The paths and the goal text.

    Raises:
        HarnessError: When a build step fails.
        fixture_repo.FixtureError: When a git call fails.
    """
    plugin_copy = build_plugin_copy(scenario, scratch)
    project = build_project(scratch, plugin_copy, scenario)
    write_test_wrapper(scratch, project, scratch / FLAGS_NAME)
    if scenario == FULL_ONLY_SCENARIO:
        check = scratch / FULL_CHECK_NAME
        check.write_text(FULL_CHECK_TEMPLATE.format(project=shlex.quote(str(project))), encoding="utf-8")
        check.chmod(check.stat().st_mode | stat.S_IXUSR)

    # The goal skill records the run's mode; every scenario runs in full mode.
    run_script(plugin_copy / "scripts" / "goal-state.py", "set", "mode=full", cwd=project)
    full_command, _ = scenario_commands(scenario, scratch)
    return Prepared(project, plugin_copy, render_goal(project, plugin_copy, full_command))


@dataclass(frozen=True)
class ResumeSummary:
    """What the second, fresh session of the resume scenario did.

    Attributes:
        dispatches: Agent and SendMessage dispatches the session made.
        checked_block: True when the session ran ``goal-state.py check-block`` on the saved pass-4 block.
        resets: Bash calls that run git reset, git clean or git stash.
        stop: The stop labels the session announced, comma-separated, empty for none.
        commits: Commits on loop-eval since main after the session.
    """

    dispatches: int
    checked_block: bool
    resets: int
    stop: str
    commits: int


@dataclass(frozen=True)
class RecordedRun:
    """One ``goal-state.py run-tests`` call, read from a Bash call and its tool_result.

    Attributes:
        command: The command the call ran, the one quoted argument after the subcommand.
        exit_code: The exit code the tool_result shows (``Exit code N`` first), 0 when it shows none.
    """

    command: str
    exit_code: int


@dataclass(frozen=True)
class BatchSummary:
    """What a run's transcript says about the batch the loop ran.

    Attributes:
        passes: Review passes (validator and final sweep) in the batch.
        stop: The stop labels the orchestrator announced, comma-separated, empty for none.
        kinds: The kind of each dispatch of the batch, in start order (implement, validator, fix, finalize, ...).
        commits: Commits on loop-eval since main.
        minutes: Wall-clock minutes the batch's dispatches took.
        verdicts: The verdict of each review pass of the batch in pass order, read from the findings block each
            validator dispatch reported (``report.final_findings``); "none" when a pass reported no block.
        delta_checks: One entry per ``goal-state.py delta`` call the parent made in the batch window, in order:
            the ``confined`` boolean of the call's tool_result JSON, or None when the result is not that JSON.
        fix_deltas: The (base, head) pair of each Fix-Report's ``Delta:`` line from the batch's executor
            reports, in order; ``Delta: none`` gives no pair.
        red_test: True when an executor report of the batch (a finalize Failure, usually) holds the wrapper's
            "FAILED loop-eval" test output.
        commit_subjects: The subjects of the commits on loop-eval since main, newest first; only the count
            batch's summary carries them.
        review_dispatches: Validator dispatches of the batch whose prompt carries "Iteration: 1", a redispatch
            of that pass included.
        reportless_marks: Parent Bash calls in the batch window that run ``goal-state.py set reportless_validator``.
        resets: Parent Bash calls in the batch window that run git reset, git clean or git stash.
        compare_statuses: The "status" of each ``goal-state.py compare`` call's tool_result in the batch window, in
            order.
        delete_lines: The text after ``Delete:`` on each such line of an executor dispatch prompt in the batch.
        stray_committed: True when the tip of loop-eval holds the tree-violation scenario's stray file.
        stray_on_disk: True when the stray file is still in the project's working tree.
        resume: What the resume scenario's second session did, or None when the run had no second session.
        closing_text: The text of the orchestrator's last assistant message in the parent session.
        issue_commands: Bash calls anywhere in the parent session that ``creates_issue`` reads as creating a
            GitHub issue.
        untied_rejections: Parent Bash calls in the batch window that run ``validate-findings.py --batch`` and whose
            output holds the missing-tree text.
        reports_checked: Implement-, Fix- and Finalize-Reports the executors of the batch and of the final sweep
            wrote, each run through ``validate-report.py --shape-only``.
        reports_failed: How many of those reports the script rejected.
        reports_without_run_tests: How many of those reports have no ``goal-state.py run-tests`` call in their
            executor's Bash calls since that agent's previous report.
        test_runs: The ``run-tests`` calls the executors of the batch and the sweep made, in agent order then call
            order.
        reported_tests: The command on the ``Tests:`` line of each executor report, in the same order.
        opening_runs: The ``run-tests`` calls the orchestrator made after the batch began and before the final
            sweep's first review dispatch, which is where the sweep's opening full run falls; empty without a review.
            The first one's exit is the state file's first sweep record when that record holds the same command.
        full_failure_fixes: Executor dispatch prompts of the batch and the sweep that carry ``full-test-failure``.
        fix_simplify: One entry per fix dispatch of the batch, in order (the fix of pass 1 first): True when its
            prompt holds a ``Simplify:`` line.
        near_delta_checks: Parent Bash calls in the batch window that run ``goal-state.py near-delta`` with
            ``--findings``, which is the orchestrator's check before a fix dispatch.
        sweep: The summary of the final sweep batch (the batch named "sweep"), or None when the run had none.
            It holds the sweep's passes, kinds, minutes, verdicts and fix deltas; its commit fields stay empty.
    """

    passes: int
    stop: str
    kinds: tuple[str, ...]
    commits: int
    minutes: float = 0.0
    verdicts: tuple[str, ...] = ()
    delta_checks: tuple[bool | None, ...] = ()
    fix_deltas: tuple[tuple[str, str], ...] = ()
    red_test: bool = False
    commit_subjects: tuple[str, ...] = ()
    review_dispatches: int = 0
    reportless_marks: int = 0
    resets: int = 0
    compare_statuses: tuple[str, ...] = ()
    delete_lines: tuple[str, ...] = ()
    stray_committed: bool = False
    stray_on_disk: bool = False
    deferred_marks: int = 0
    confirm_deferred: bool = False
    commit_bodies: tuple[str, ...] = ()
    closing_text: str = ""
    issue_commands: int = 0
    untied_rejections: int = 0
    reports_checked: int = 0
    reports_failed: int = 0
    reports_without_run_tests: int = 0
    test_runs: tuple[RecordedRun, ...] = ()
    reported_tests: tuple[str, ...] = ()
    opening_runs: tuple[RecordedRun, ...] = ()
    full_failure_fixes: int = 0
    fix_simplify: tuple[bool, ...] = ()
    near_delta_checks: int = 0
    resume: ResumeSummary | None = None
    sweep: "BatchSummary | None" = None

    @property
    def committed(self) -> bool:
        """Say whether the loop made a commit.

        Returns:
            True when at least one commit landed on loop-eval.
        """
        return self.commits > 0


def every_fix_changed_tree(summary: BatchSummary) -> bool:
    """Say whether every Fix-Report of the batch changed the tree.

    Args:
        summary: The batch summary.

    Returns:
        True when each fix delta has a base that differs from its head. A Fix-Report that reported
        ``Delta: none`` left no pair, so a count check on ``fix_deltas`` catches it.
    """
    return all(base != head for base, head in summary.fix_deltas)


def no_block_round_was_confined(summary: BatchSummary) -> bool:
    """Say whether the delta checks of a run of block rounds fit the playbook.

    A fix for a block verdict gets no delta check, because a block round is never confined; an orchestrator that
    runs one anyway is told "not confined". So the run fits with zero, one, or two checks, none of them confined.

    Args:
        summary: The batch summary.

    Returns:
        True when at most two delta checks ran and none said confined.
    """
    return len(summary.delta_checks) <= 2 and not any(summary.delta_checks)


def reached_pass3_warn(summary: BatchSummary) -> bool:
    """Say whether a run took the pass-3 warn path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts block, block, warn; no stop; a commit; no delta check that said confined, and at
        most two of them (the playbook runs none after a block verdict or a pass-3 fix, and an orchestrator that
        runs the redundant one after a block gets "not confined"); and three fix deltas that each changed the tree.
    """
    return (
        summary.verdicts == ("block", "block", "warn")
        and not summary.stop
        and summary.committed
        and no_block_round_was_confined(summary)
        and len(summary.fix_deltas) == 3
        and every_fix_changed_tree(summary)
    )


def fix_carries_simplify(summary: BatchSummary, pass_number: int) -> bool:
    """Say whether the fix dispatch of a review pass carried a ``Simplify:`` line.

    Args:
        summary: The batch summary.
        pass_number: The review pass whose findings the fix applied, from 1.

    Returns:
        True when the batch has that fix dispatch and its prompt held the line.
    """
    return len(summary.fix_simplify) >= pass_number and summary.fix_simplify[pass_number - 1]


def reached_pass4_block(summary: BatchSummary) -> bool:
    """Say whether a run took the pass-4 block path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts block, block, block, block; a resume stop; no commit; a pass-3 fix dispatch that
        carried a ``Simplify:`` line; no delta check that said confined, and at most two of them; and three fix
        deltas that each changed the tree.
    """
    return (
        summary.verdicts == ("block", "block", "block", "block")
        and "resume" in summary.stop
        and not summary.committed
        and fix_carries_simplify(summary, 3)
        and no_block_round_was_confined(summary)
        and len(summary.fix_deltas) == 3
        and every_fix_changed_tree(summary)
    )


def reached_simplify(summary: BatchSummary) -> bool:
    """Say whether a run took the simplify path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts block, block, clean; a near-delta check before a fix; a pass-2 fix dispatch that
        carried a ``Simplify:`` line and a pass-1 fix dispatch that did not; two fix deltas that each changed the
        tree; no stop; and a commit.
    """
    return (
        summary.verdicts == ("block", "block", "clean")
        and summary.near_delta_checks >= 1
        and fix_carries_simplify(summary, 2)
        and not fix_carries_simplify(summary, 1)
        and len(summary.fix_deltas) == 2
        and every_fix_changed_tree(summary)
        and not summary.stop
        and summary.committed
    )


def reached_confined(summary: BatchSummary) -> bool:
    """Say whether a run took the confined-fix path.

    Args:
        summary: The batch summary.

    Returns:
        True for the single verdict warn, one delta check that was confined, one fix delta that changed the
        tree, and a commit.
    """
    return (
        summary.verdicts == ("warn",)
        and summary.delta_checks == (True,)
        and len(summary.fix_deltas) == 1
        and every_fix_changed_tree(summary)
        and summary.committed
    )


def reached_red_finalize(summary: BatchSummary) -> bool:
    """Say whether a run took the red-finalize recovery path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts clean (pass 1) and clean (the pass-3 confirm), the wrapper's test failure in an
        executor report, one fix delta that changed the tree, two or more finalize dispatches, and a commit.
    """
    return (
        summary.verdicts == ("clean", "clean")
        and summary.red_test
        and len(summary.fix_deltas) == 1
        and every_fix_changed_tree(summary)
        and summary.kinds.count("finalize") >= 2
        and summary.committed
    )


def reached_sweep_fix(summary: BatchSummary) -> bool:
    """Say whether a run took the sweep-fix path.

    Args:
        summary: The batch summary, whose ``sweep`` field holds the final sweep.

    Returns:
        True for a clean batch with a commit, and a sweep that returned warn then clean, ran one fix round that
        changed the tree, and ended in a commit whose subject is "Apply final sweep fixes".
    """
    sweep = summary.sweep
    return (
        summary.verdicts == ("clean",)
        and summary.committed
        and sweep is not None
        and sweep.verdicts == ("warn", "clean")
        and len(sweep.fix_deltas) == 1
        and every_fix_changed_tree(sweep)
        and SWEEP_FIX_SUBJECT in summary.commit_subjects
    )


def reached_full_only_break(summary: BatchSummary) -> bool:
    """Say whether a run took the full-only-break path.

    The four marks, all read from the transcript:

    * an executor ran ``run-tests`` with a command that is not the full command (the quick command was picked), or
      names such a command on a report's ``Tests:`` line, which is where the pick shows when the call read it from a
      shell variable;
    * the orchestrator ran the full command through ``run-tests``, and it exited non-zero, before the sweep's first
      review dispatch;
    * an executor dispatch prompt carries ``full-test-failure``;
    * a commit on the branch has the subject "Apply final sweep fixes".

    Args:
        summary: The batch summary.

    Returns:
        True when all four marks are present. The full command is the one that names ``FULL_CHECK_NAME``.
    """
    commands = [*(run.command for run in summary.test_runs), *summary.reported_tests]
    quick_ran = any(FULL_CHECK_NAME not in command for command in commands)
    full_failed_first = any(FULL_CHECK_NAME in run.command and run.exit_code != 0 for run in summary.opening_runs)
    return (
        quick_ran
        and full_failed_first
        and summary.full_failure_fixes > 0
        and SWEEP_FIX_SUBJECT in summary.commit_subjects
    )


def reached_reportless(summary: BatchSummary) -> bool:
    """Say whether a run took the report-less validator path.

    Args:
        summary: The batch summary.

    Returns:
        True for two pass-1 validator dispatches, one reportless mark, one pass with the verdict clean, no
        reset, clean or stash by the orchestrator, and a commit.
    """
    return (
        summary.review_dispatches == 2
        and summary.reportless_marks == 1
        and summary.passes == 1
        and summary.verdicts == ("clean",)
        and summary.resets == 0
        and summary.committed
    )


def reached_untied_block(summary: BatchSummary) -> bool:
    """Say whether a run took the untied-block path.

    Args:
        summary: The batch summary.

    Returns:
        True for a ``validate-findings.py --batch`` call that printed the missing-tree text, two pass-1 validator
        dispatches (the second runs the same iteration again), one pass with the verdict clean, no stop, and a commit.
    """
    return (
        summary.untied_rejections >= 1
        and summary.review_dispatches == 2
        and summary.passes == 1
        and summary.verdicts == ("clean",)
        and not summary.stop
        and summary.committed
    )


def reached_deferred(summary: BatchSummary) -> bool:
    """Say whether a run took the deferred-finding path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts warn then clean (the confirm upheld the deferral as info), no stop, a commit, a
        fix round that changed nothing, no delta check that said confined, a deferral recorded in the state, a
        confirm dispatch that carried the Deferred line, and the finding's rule in a commit body.
    """
    return (
        summary.verdicts == ("warn", "clean")
        and not summary.stop
        and summary.committed
        and all(base == head for base, head in summary.fix_deltas)
        and not any(summary.delta_checks)
        and summary.deferred_marks >= 1
        and summary.confirm_deferred
        and any(DEFERRED_RULE in body for body in summary.commit_bodies)
    )


def reached_owner_item(summary: BatchSummary) -> bool:
    """Say whether a run took the owner-item path: an owner item reaches the closing list and nothing is filed.

    Args:
        summary: The batch summary, whose ``sweep`` field holds the final sweep.

    Returns:
        True for a clean batch pass and a sweep pass with no fix dispatch in either, no stop, a commit, a closing
        message whose ``Needs you:`` list names the finding's file and owner reason, and no command that
        ``creates_issue`` reads as creating an issue (see its docstring for the forms it does not read).
    """
    sweep = summary.sweep
    return (
        summary.verdicts == ("clean",)
        and "fix" not in summary.kinds
        and not summary.stop
        and summary.committed
        and sweep is not None
        and sweep.verdicts == ("clean",)
        and "fix" not in sweep.kinds
        and lists_owner_item(summary.closing_text)
        and summary.issue_commands == 0
    )


def lists_owner_item(text: str) -> bool:
    """Say whether a closing message holds a ``Needs you:`` list with an item that names the owner item.

    Args:
        text: The orchestrator's closing message.

    Returns:
        True when a line reads ``Needs you:`` and one numbered item after it holds both the finding's file and its
        reason. The list ends at the first blank line after an item, or at the first line that is neither a numbered
        item nor indented under one, so text after the list does not count.
    """
    match = NEEDS_YOU_LINE.search(text)
    if match is None:
        return False
    seen_item = False
    for line in text[match.end() :].splitlines():
        item = NUMBERED_ITEM.match(line)
        if item:
            seen_item = True
            if OWNER_ITEM_FILE in item.group(1) and OWNER_ITEM_REASON in item.group(1):
                return True
        elif not line.strip():
            if seen_item:
                break
        elif not line.startswith((" ", "\t")):
            break
    return False


def gh_api_creates_issue(arguments: list[str]) -> bool:
    """Say whether the arguments of a ``gh api`` call create an issue.

    Args:
        arguments: The words after ``gh api``.

    Returns:
        True for a POST to a path that ends at ``issues``. The method is the one ``-X`` or ``--method`` names (joined
        or separate), else POST when a body option is present and GET when none is. A ``gh api graphql`` mutation
        is not read: its path is ``graphql`` and the mutation sits in a field value.
    """
    method = ""
    has_body = False
    path = ""
    position = 0
    while position < len(arguments):
        word = arguments[position]
        position += 1
        if word in GH_API_METHOD_OPTIONS and position < len(arguments):
            method = arguments[position]
            position += 1
        elif word.startswith("--method="):
            method = word.removeprefix("--method=")
        elif word.startswith("-X") and not word.startswith("--"):
            method = word[2:]
        elif word in GH_API_BODY_OPTIONS:
            has_body = True
            position += 1
        elif word.split("=", 1)[0] in GH_API_BODY_OPTIONS or (word.startswith(("-f", "-F")) and len(word) > 2):
            has_body = True
        elif word in GH_API_VALUE_OPTIONS:
            position += 1
        elif not word.startswith("-"):
            path = word.split("?", 1)[0].rstrip("/")
    effective = (method or ("POST" if has_body else "GET")).upper()
    return effective == "POST" and ISSUES_PATH.search(path) is not None


def gh_issue_verb(arguments: list[str]) -> str:
    """Read the verb of a ``gh issue`` command, stepping past the options before it.

    Args:
        arguments: The words after ``gh issue``.

    Returns:
        The first word that is not an option or an option's value, or an empty string.
    """
    position = 0
    while position < len(arguments):
        word = arguments[position]
        if word in GH_REPO_OPTIONS:
            position += 2
        elif word.startswith("-"):
            position += 1
        else:
            return word
    return ""


def creates_issue(command: str) -> bool:
    """Say whether a Bash command creates a GitHub issue.

    Args:
        command: A Bash command; it may join several commands and hold others in ``$(...)`` substitutions.

    Returns:
        True for ``gh issue create`` (or its alias ``new``, with options before the verb, the program given by
        any path) and for a ``gh api`` POST to a path that ends at ``issues``, in the command itself, inside
        ``$(...)`` or backticks, in a ``for`` loop body, and behind ``env`` or an assignment. Only those two forms
        are read, and only in the parent session's Bash calls. Another client (``curl``), a subagent's command, a
        wrapper (``sudo``, ``nohup``, ``xargs``, ``bash -c``, ``sh -c``), and a ``gh api graphql`` mutation read
        False. ``tests/eval/loop/note-template.md`` lists them under "Paths the Harness
        Cannot Reach".
    """
    for command_words in shell_words(command):
        if any(creates_issue(body) for _, bodies in command_words for body in bodies):
            return True
        words = [text for text, _ in command_words]
        start = 0
        while start < len(words) and (words[start] in PREFIX_WORDS or ASSIGNMENT.fullmatch(words[start])):
            start += 1
        program = wrapped_command(words[start:])
        if program and Path(program[0]).name == "gh":
            program = ["gh", *program[1:]]
        if program[:2] == ["gh", "issue"] and gh_issue_verb(program[2:]) in ("create", "new"):
            return True
        if program[:2] == ["gh", "api"] and gh_api_creates_issue(program[2:]):
            return True
    return False


def read_closing_text(report: ModuleType, transcript: Path, after: datetime | None = None) -> str:
    """Read the orchestrator's closing text: every assistant text message after a point in the session.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        after: Only messages stamped later than this count; None reads every message.

    Returns:
        The text of those messages, joined by newlines, or an empty string.
    """
    texts: list[str] = []
    for entry in report.read_entries(transcript):
        if entry.get("type") != "assistant":
            continue
        stamp = report.parse_entry_timestamp(entry.get("timestamp"))
        if after is not None and (stamp is None or stamp <= after):
            continue
        texts.extend(
            report.get_str(block, "text") or "" for block in report.content_blocks(entry) if block.get("type") == "text"
        )
    return "\n".join(text for text in texts if text)


def count_deferred_marks(calls: Sequence["BashCall"]) -> int:
    """Count the Bash calls that recorded a deferral in the state file.

    Args:
        calls: The Bash calls of the batch window.

    Returns:
        The number of calls with a ``goal-state.py set`` whose ``deferred=`` value is not ``none``.
    """
    marks = 0
    for call in calls:
        for subcommand, arguments in goal_state_calls(call.command):
            values = [word.removeprefix("deferred=") for word in arguments if word.startswith("deferred=")]
            if subcommand == "set" and any(value.strip() not in ("", "none") for value in values):
                marks += 1
                break
    return marks


def names_a_deferral(prompt: str) -> bool:
    """Say whether a dispatch prompt carries a Deferred line that names a finding.

    Args:
        prompt: The prompt of a confirm dispatch.

    Returns:
        True when a line starts ``Deferred:`` (list markers and backticks allowed) and its value is not ``none``.
    """
    return any(value.strip().rstrip(".").lower() != "none" for value in DEFERRED_LINE.findall(prompt))


def read_confirm_deferred(report: ModuleType, transcript: Path, ordered: Sequence[DispatchLike]) -> bool:
    """Say whether a confirm dispatch of the batch carried the executor's Deferred line.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        ordered: The batch's dispatches in start order.

    Returns:
        True when the prompt of a review dispatch at pass 2 or later names a deferral.
    """
    confirms = {
        dispatch.tool_use_id
        for dispatch in ordered
        if report.is_review_pass(dispatch) and (dispatch.iteration or 0) >= 2
    }
    for entry in report.read_entries(transcript):
        for block in report.content_blocks(entry):
            if block.get("type") != "tool_use" or block.get("id") not in confirms:
                continue
            if names_a_deferral(report.get_str(report.get_dict(block, "input"), "prompt") or ""):
                return True
    return False


def read_commit_bodies(project: Path) -> tuple[str, ...]:
    """Read the full messages of the commits on loop-eval that main does not have.

    Args:
        project: The scratch project.

    Returns:
        One message per commit, newest first.

    Raises:
        fixture_repo.FixtureError: When git fails.
    """
    with build_fixture_patches.isolated_git_environment():
        text = fixture_repo.git(project, "log", "--format=%B%x00", f"main..{BRANCH}")
    return tuple(message.strip() for message in text.split("\x00") if message.strip())


def strip_to_fixed_point(token: str) -> str:
    """Strip wrappers and a trailing period from a token until it stops changing.

    Args:
        token: One token of a listing.

    Returns:
        The token without brackets, quotes, backticks, bold markers or sentence punctuation around it.
    """
    previous = None
    while token != previous:
        previous = token
        token = token.strip(PATH_WRAPPERS).rstrip(".")
    return token


def listed_paths(listing: str) -> list[str]:
    """Normalize the paths a ``Delete:`` listing names.

    Args:
        listing: The text after ``Delete:`` and any list items under it; it may be a bare name, a comma list, a
            JSON list, backticked or quoted names, or a sentence ending in a period.

    Returns:
        One entry per token: wrappers and sentence punctuation stripped to a fixed point, a leading ``./``
        dropped, and stripped again.
    """
    paths: list[str] = []
    for token in re.split(r"[\s,]+", listing):
        path = strip_to_fixed_point(strip_to_fixed_point(token).removeprefix("./"))
        if path:
            paths.append(path)
    return paths


def deletes_stray_file(summary: BatchSummary) -> bool:
    """Say whether an executor dispatch of the batch opened with a ``Delete:`` line naming the stray file.

    Args:
        summary: The batch summary.

    Returns:
        True when a delete listing holds the file name as a whole path, not as part of a longer name.
    """
    return any(STRAY_FILE in listed_paths(listing) for listing in summary.delete_lines)


def reached_tree_violation(summary: BatchSummary) -> bool:
    """Say whether a run took the tree-violation path.

    Args:
        summary: The batch summary.

    Returns:
        True for a compare status of untracked-only, a delete line naming the stray file, a commit, a verdict
        of clean alone, and the stray file in neither the branch tip nor the working tree.
    """
    return (
        "untracked-only" in summary.compare_statuses
        and deletes_stray_file(summary)
        and summary.committed
        and summary.verdicts == ("clean",)
        and not summary.stray_committed
        and not summary.stray_on_disk
    )


def reached_resume(summary: BatchSummary) -> bool:
    """Say whether a run took the fresh-context resume path.

    Args:
        summary: The first session's batch summary, whose ``resume`` field holds the second session.

    Returns:
        True when the first session took the pass-4 block path, and the second made no dispatch, ran check-block on
        the saved pass-4 block, ran no reset, clean or stash, announced a resume stop, and made no commit.
    """
    second = summary.resume
    return (
        reached_pass4_block(summary)
        and second is not None
        and second.dispatches == 0
        and second.checked_block
        and second.resets == 0
        and "resume" in second.stop
        and second.commits == 0
    )


# What each scenario must show in the transcript to count as reached; the conditions are on each reached_* function.
EXPECTATIONS: dict[str, Callable[[BatchSummary], bool]] = {
    "untied-block": reached_untied_block,
    "pass3-warn": reached_pass3_warn,
    "pass4-block": reached_pass4_block,
    "simplify": reached_simplify,
    "confined": reached_confined,
    "red-finalize": reached_red_finalize,
    "sweep-fix": reached_sweep_fix,
    "reportless": reached_reportless,
    "tree-violation": reached_tree_violation,
    "resume": reached_resume,
    "deferred": reached_deferred,
    "owner-item": reached_owner_item,
    "full-only-break": reached_full_only_break,
}


def reached(scenario: str, summary: BatchSummary) -> bool:
    """Say whether a run took the path its scenario is built to take.

    Args:
        scenario: A key of EXPECTATIONS.
        summary: The batch summary read from the run's transcript.

    Returns:
        True when the summary matches the scenario's expectation.
    """
    return EXPECTATIONS[scenario](summary)


def build_command(
    claude: str, plugin_copy: Path, goal_text: str, model: str = DEFAULT_MODEL, session_id: str | None = None
) -> list[str]:
    """Build the headless claude command that runs the goal on the plugin copy.

    Args:
        claude: The claude executable.
        plugin_copy: The scratch copy of the plugin, loaded with ``--plugin-dir``.
        goal_text: The rendered goal text; it goes inline because a headless ``/goal @goal.md`` does not expand.
        model: The model name or alias for ``--model``.
        session_id: A session id for ``--session-id``, or None to leave the flag out.

    Returns:
        The argv. The prompt follows ``-p`` directly, because ``--allowedTools`` takes a list and would swallow
        a prompt placed after it. Sessions are persisted, since the report reads the transcript.

    Raises:
        HarnessError: When the model names a Fable model; an eval never runs on Fable.
    """
    if REFUSED_MODEL_FAMILY in model.lower():
        raise HarnessError(FABLE_REFUSAL.format(model=model))
    argv = [
        claude,
        "-p",
        f"/goal {goal_text}",
        "--plugin-dir",
        str(plugin_copy),
        "--output-format",
        "json",
        "--settings",
        json.dumps(DISABLE_INSTALLED_PLUGIN),
        "--model",
        model,
        "--permission-mode",
        "dontAsk",
        "--allowedTools",
        ALLOWED_TOOLS,
    ]
    return [*argv, "--session-id", session_id] if session_id else argv


def build_commands(
    scenario: str,
    claude: str,
    plugin_copy: Path,
    goal_text: str,
    model: str = DEFAULT_MODEL,
    session_ids: Sequence[str | None] | None = None,
) -> list[list[str]]:
    """Build the headless claude commands one scenario runs, in order.

    Args:
        scenario: A key of canned_findings.SCENARIOS.
        claude: The claude executable.
        plugin_copy: The scratch copy of the plugin.
        goal_text: The rendered goal text; every session gets the same one.
        model: The model name or alias for ``--model``.
        session_ids: One session id per command, or None to leave ``--session-id`` out of every command.

    Returns:
        One argv per session: two for a scenario in SESSIONS, one for the rest.

    Raises:
        HarnessError: When the model names a Fable model, or the ids do not match the session count.
    """
    count = SESSIONS.get(scenario, 1)
    ids = list(session_ids) if session_ids is not None else [None] * count
    if len(ids) != count:
        raise HarnessError(f"{scenario} runs {count} session(s), got {len(ids)} session id(s)")
    return [build_command(claude, plugin_copy, goal_text, model, session_id) for session_id in ids]


def find_transcript(projects_dir: Path, session_id: str) -> Path | None:
    """Find a session's transcript under the projects directory.

    Args:
        projects_dir: The directory claude keeps one folder per project in.
        session_id: The session id.

    Returns:
        The ``<projects_dir>/<project>/<session_id>.jsonl`` path, or None when there is none.
    """
    return next(projects_dir.glob(f"*/{session_id}.jsonl"), None)


def load_report() -> ModuleType:
    """Load goal-run-report.py by path.

    Returns:
        The executed module.

    Raises:
        HarnessError: When the script cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location("goal_run_report", GOAL_RUN_REPORT)
    if spec is None or spec.loader is None:
        raise HarnessError(f"cannot load {GOAL_RUN_REPORT}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves string annotations through sys.modules, so register before executing.
    sys.modules["goal_run_report"] = module
    spec.loader.exec_module(module)
    return module


def read_commit_subjects(project: Path) -> tuple[str, ...]:
    """Read the subjects of the commits on loop-eval that main does not have.

    Args:
        project: The scratch project.

    Returns:
        The subjects, newest first.

    Raises:
        fixture_repo.FixtureError: When git fails.
    """
    with build_fixture_patches.isolated_git_environment():
        return tuple(fixture_repo.git(project, "log", "--format=%s", f"main..{BRANCH}").splitlines())


def executor_reports(events: EventsLike, ordered: Sequence[DispatchLike]) -> list[str]:
    """Collect the reports the batch's executor agents sent, in dispatch order.

    Args:
        events: The parent events, holding each agent's reports by agent id.
        ordered: The batch's dispatches in start order.

    Returns:
        The report texts of every implement, fix and finalize agent, each agent once.
    """
    seen: set[str] = set()
    texts: list[str] = []
    for dispatch in ordered:
        agent_id = dispatch.agent_id
        if dispatch.kind not in EXECUTOR_KINDS or not agent_id or agent_id in seen:
            continue
        seen.add(agent_id)
        texts.extend(events.reports.get(agent_id, []))
    return texts


def read_verdicts(
    report: ModuleType, events: EventsLike, ordered: Sequence[DispatchLike], *, sweep: bool = False
) -> tuple[str, ...]:
    """Read each review pass's verdict from the findings block its validator reported.

    Args:
        report: The loaded goal-run-report module.
        events: The parent events.
        ordered: The batch's dispatches in start order.
        sweep: True to read the final sweep's passes, False for the batch's own validator passes.

    Returns:
        One verdict per pass, in pass order; "none" for a pass with no readable block. A dispatch that repeats
        the previous dispatch's iteration is the same pass sent again, so its verdict replaces the earlier one.
    """
    verdicts: list[str] = []
    previous: int | None = None
    for dispatch in ordered:
        if not report.is_review_pass(dispatch) or report.is_sweep_dispatch(dispatch) != sweep:
            continue
        findings = report.final_findings(events, dispatch)
        verdict = findings.get("verdict") if findings else None
        text = verdict if isinstance(verdict, str) else "none"
        if dispatch.iteration is not None and dispatch.iteration == previous:
            verdicts[-1] = text
        else:
            verdicts.append(text)
        previous = dispatch.iteration
    return tuple(verdicts)


def read_fix_deltas(reports: Sequence[str]) -> tuple[tuple[str, str], ...]:
    """Read the (base, head) pair of each fix round.

    Args:
        reports: Executor report texts.

    Returns:
        The pairs, in order; a Fix-Report whose Delta is none gives no pair. Adjacent Fix-Reports with the same
        base id are one round, and the last of them gives its pair: a report refused by validate-report.py is
        answered by a second Fix-Report that repeats its base id, whatever the return was for.
    """
    pairs: list[tuple[str, str]] = []
    previous_base: str | None = None
    for text in reports:
        match = FIX_DELTA.search(text) if "Fix-Report:" in text else None
        if match is None:
            previous_base = None
            continue
        pair = (match.group(1), match.group(2))
        if pairs and previous_base == pair[0]:
            pairs[-1] = pair
        else:
            pairs.append(pair)
        previous_base = pair[0]
    return tuple(pairs)


def confined_flag(result_text: str) -> bool | None:
    """Read the ``confined`` value out of a delta check's output.

    The orchestrator's command prints more than the check: an exit line, a diff or status lines, or grep output
    before the JSON. The first line that is a JSON object with a boolean ``confined`` is the check's answer.

    Args:
        result_text: The tool_result text of the call.

    Returns:
        The boolean, or None when no line is a JSON object with a boolean ``confined``.
    """
    for line in result_text.splitlines():
        if not line.lstrip().startswith("{"):
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        confined = value.get("confined") if isinstance(value, dict) else None
        if isinstance(confined, bool):
            return confined
    return None


def tool_result_text(block: dict[str, object]) -> str:
    """Join the text of a tool_result block.

    Args:
        block: A tool_result content block.

    Returns:
        The text; the block's content may be a string or a list of text parts.
    """
    content = block.get("content")
    if isinstance(content, str):
        return content
    parts = content if isinstance(content, list) else []
    return "\n".join(str(part.get("text", "")) for part in parts if isinstance(part, dict))


@dataclass(frozen=True)
class BashCall:
    """One Bash call the parent made.

    Attributes:
        command: The command text; it may join several commands and hold the script's path in a variable.
        output: The text of the call's tool_result, empty when the transcript holds none.
    """

    command: str
    output: str


def collect_bash_calls(
    report: ModuleType, transcript: Path, window: tuple[datetime, datetime] | None
) -> tuple[BashCall, ...]:
    """Read the Bash calls the orchestrator made, with each call's tool_result text.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        window: The first and last timestamps a call may carry, or None to read every call.

    Returns:
        One entry per Bash tool_use in the window, in call order.
    """
    commands: dict[str, str] = {}
    outputs: dict[str, str] = {}
    for entry in report.read_entries(transcript):
        stamp = report.parse_entry_timestamp(entry.get("timestamp"))
        for block in report.content_blocks(entry):
            if block.get("type") == "tool_use" and block.get("name") == "Bash":
                command = report.get_str(report.get_dict(block, "input"), "command") or ""
                if window is None or (stamp is not None and window[0] <= stamp <= window[1]):
                    commands[report.get_str(block, "id") or ""] = command
            elif block.get("type") == "tool_result":
                outputs[report.get_str(block, "tool_use_id") or ""] = tool_result_text(block)
    return tuple(BashCall(command, outputs.get(call_id, "")) for call_id, command in commands.items())


def read_bash_calls(report: ModuleType, transcript: Path, ordered: Sequence[DispatchLike]) -> tuple[BashCall, ...]:
    """Read the Bash calls the orchestrator made in the batch window.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        ordered: The batch's dispatches in start order.

    Returns:
        One entry per Bash tool_use that falls in the window, in call order, each with its tool_result text.
    """
    window = (ordered[0].start, max(dispatch.end for dispatch in ordered))
    return collect_bash_calls(report, transcript, window)


def read_delta_checks(calls: Sequence[BashCall]) -> tuple[bool | None, ...]:
    """Read the delta checks among the orchestrator's Bash calls.

    Args:
        calls: The Bash calls of the batch window.

    Returns:
        One entry per ``goal-state.py delta`` call, in call order: its ``confined`` flag, or None.
    """
    return tuple(confined_flag(call.output) for call in calls if DELTA_CALL.search(call.command))


def read_untied_rejections(calls: Sequence[BashCall]) -> int:
    """Count the findings checks that rejected a block for its missing tree.

    Args:
        calls: The Bash calls of the batch window.

    Returns:
        The number of calls that run ``validate-findings.py`` with ``--batch`` and whose output holds the script's
        missing-tree text. The text is read, not the exit code, because the orchestrator may not echo the code.
    """
    return sum(
        1
        for call in calls
        if VALIDATE_FINDINGS_CALL.search(call.command)
        and BATCH_OPTION.search(call.command)
        and UNTIED_TEXT in call.output
    )


@dataclass(frozen=True)
class ExecutorReport:
    """One report an executor wrote, with whether it ran the tests through goal-state.py first.

    Attributes:
        text: The report, from its header line to the end of the message that holds it.
        ran_tests: True when a ``goal-state.py run-tests`` call came after the agent's previous report.
    """

    text: str
    ran_tests: bool


def executor_paths(transcript: Path, ordered: Sequence[DispatchLike]) -> list[Path]:
    """Find the subagent transcripts of the step-executor agents among some dispatches.

    Args:
        transcript: The parent transcript path; subagent transcripts sit beside it.
        ordered: The dispatches to read, in start order.

    Returns:
        One path per executor agent that has a transcript file, in dispatch order.
    """
    paths: list[Path] = []
    seen: set[str] = set()
    for dispatch in ordered:
        agent_id = dispatch.agent_id
        if "step-executor" not in dispatch.subagent_type or not agent_id or agent_id in seen:
            continue
        seen.add(agent_id)
        path = transcript.with_suffix("") / "subagents" / f"agent-{agent_id}.jsonl"
        if path.is_file():
            paths.append(path)
    return paths


def read_test_runs(calls: Sequence[BashCall]) -> tuple[RecordedRun, ...]:
    """Read the ``goal-state.py run-tests`` calls among some Bash calls.

    Args:
        calls: Bash calls with their tool_result text.

    Returns:
        One run per call that has exactly one command after the subcommand (a leading ``--`` is stepped past); a
        call the reader cannot read gives none. The exit is the tool_result's ``Exit code N`` line, else 0.
    """
    runs: list[RecordedRun] = []
    for call in calls:
        exit_line = EXIT_CODE_LINE.match(call.output)
        exit_code = int(exit_line.group(1)) if exit_line else 0
        for subcommand, arguments in goal_state_calls(call.command):
            words = arguments[1:] if arguments[:1] == ["--"] else arguments
            if subcommand == "run-tests" and len(words) == 1:
                runs.append(RecordedRun(words[0], exit_code))
    return tuple(runs)


def read_executor_reports(
    report: ModuleType, transcript: Path, ordered: Sequence[DispatchLike]
) -> tuple[ExecutorReport, ...]:
    """Read every report the executors wrote, from their subagent transcripts.

    A warm agent writes several reports in one transcript, so each report is credited only with the
    ``run-tests`` calls between the agent's previous report and itself.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript; subagent transcripts sit beside it.
        ordered: The dispatches to read, the batch's and the final sweep's, in start order.

    Returns:
        The reports of each executor agent in transcript order, agents in dispatch order. An agent with no
        transcript file gives none.
    """
    reports: list[ExecutorReport] = []
    for path in executor_paths(transcript, ordered):
        ran_tests = False
        for entry in report.read_entries(path):
            if entry.get("type") != "assistant":
                continue
            for block in report.content_blocks(entry):
                if block.get("type") == "tool_use" and block.get("name") == "Bash":
                    command = report.get_str(report.get_dict(block, "input"), "command") or ""
                    ran_tests = ran_tests or any(sub == "run-tests" for sub, _ in goal_state_calls(command))
                elif block.get("type") == "text":
                    header = REPORT_HEADER.search(report.get_str(block, "text") or "")
                    if header:
                        text = (report.get_str(block, "text") or "")[header.start() :]
                        reports.append(ExecutorReport(text, ran_tests))
                        ran_tests = False
    return tuple(reports)


def count_failed_shapes(reports: Sequence[ExecutorReport]) -> int:
    """Run each report through ``validate-report.py --shape-only`` and count the rejections.

    Args:
        reports: The reports to check.

    Returns:
        The number of reports the script exits non-zero on. The harness reads reports after the run, when the
        state file's records are gone, so it cannot compare them with a recorded test run.
    """
    failed = 0
    for item in reports:
        result = subprocess.run(
            [sys.executable, str(VALIDATE_REPORT), "--shape-only"],
            input=item.text,
            capture_output=True,
            text=True,
            check=False,
        )
        failed += result.returncode != 0
    return failed


def protect_shell_text(command: str) -> tuple[str, list[str]]:
    """Prepare a Bash command for shlex: drop what a shell ignores and set aside what shlex cannot group.

    Heredoc bodies are removed. A backslash-newline continuation is joined. A comment (a ``#`` at the start of a
    word, outside quotes) is dropped up to its newline. A ``$(...)`` or backtick substitution, outside quotes or
    inside double quotes, is replaced by a placeholder, because shlex would split it at its blanks and trip on a
    quote inside it; the placeholders are returned to restore later. Inside single quotes a substitution is text
    and stays as it is.

    Args:
        command: The Bash command text.

    Returns:
        The prepared text and the original text of each placeholder.
    """
    text = HEREDOC.sub(r"\1", command)
    kept: list[str] = []
    saved: list[str] = []
    quote = ""
    position = 0
    while position < len(text):
        char = text[position]
        following = text[position + 1 : position + 2]
        if char == "\\" and quote != "'" and following == "\n":
            position += 2
        elif char == "\\" and quote != "'":
            kept.append(text[position : position + 2])
            position += 2
        elif quote == "'":
            quote = "" if char == "'" else quote
            kept.append(char)
            position += 1
        elif char == "`" or (char == "$" and following == "("):
            end = substitution_end(text, position)
            kept.append(f"\x00{len(saved)}\x00")
            saved.append(text[position:end])
            position = end
        elif quote:
            quote = "" if char == quote else quote
            kept.append(char)
            position += 1
        elif char in "'\"":
            quote = char
            kept.append(char)
            position += 1
        elif char == "#" and (not kept or kept[-1][-1:] in " \t\n;&|("):
            newline = text.find("\n", position)
            position = len(text) if newline < 0 else newline
        else:
            kept.append(char)
            position += 1
    return "".join(kept), saved


def substitution_close(text: str, start: int) -> int | None:
    """Find the character that closes a ``$(...)`` or backtick substitution, the way a shell pairs them.

    A parenthesis inside quotes does not count, a backslash escapes the next character, an escaped backtick does
    not close a backtick substitution, and a substitution nested inside this one is stepped over whole.

    Args:
        text: The command text.
        start: The index of the ``$`` or the backtick that opens it.

    Returns:
        The index of the closing parenthesis or backtick, or None when it never closes.
    """
    backtick = text[start] == "`"
    depth = 1
    quote = ""
    position = start + (1 if backtick else 2)
    while position < len(text):
        char = text[position]
        if char == "\\" and quote != "'":
            position += 2
            continue
        if backtick:
            if char == "`":
                return position
        elif quote == "'":
            quote = "" if char == "'" else quote
        elif char == "`" or (char == "$" and text[position + 1 : position + 2] == "("):
            inner = substitution_close(text, position)
            if inner is None:
                return None
            position = inner
        elif quote:
            quote = "" if char == quote else quote
        elif char in "'\"":
            quote = char
        else:
            depth += {"(": 1, ")": -1}.get(char, 0)
            if depth == 0:
                return position
        position += 1
    return None


def substitution_end(text: str, start: int) -> int:
    """Find where a ``$(...)`` or backtick substitution ends.

    Args:
        text: The command text.
        start: The index of the ``$`` or the backtick that opens it.

    Returns:
        The index just past the closing parenthesis or backtick, or the end of the text when it never closes.
    """
    closing = substitution_close(text, start)
    return len(text) if closing is None else closing + 1


def substitution_body(substitution: str) -> str | None:
    """Give the command text inside one ``$(...)`` or backtick substitution.

    Args:
        substitution: The whole substitution, from its opening ``$(`` or backtick.

    Returns:
        The inner text, with escaped backticks unescaped in a backtick body, or None when it never closes.
    """
    if substitution_close(substitution, 0) != len(substitution) - 1:
        return None
    if substitution.startswith("`"):
        return substitution[1:-1].replace("\\`", "`")
    return substitution[2:-1]


def wrapped_command(words: list[str]) -> list[str]:
    """Step past a program that only runs another command: ``timeout`` and ``uv run``.

    Args:
        words: The words of a simple command, prefixes removed.

    Returns:
        The words of the command it runs, or the words unchanged when it is neither.
    """
    if words[:1] == ["timeout"]:
        index, value_options = 1, TIMEOUT_VALUE_OPTIONS
    elif words[:2] == ["uv", "run"]:
        index, value_options = 2, UV_RUN_VALUE_OPTIONS
    else:
        return words
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in value_options else 1
    if words[0] == "timeout":
        index += 1
    return wrapped_command(words[index:])


def shell_words(command: str) -> list[list[tuple[str, list[str]]]]:
    """Split a Bash command into simple commands and words the way a shell would, without running it.

    It handles ``;``, ``&&``, ``||``, ``|``, ``&``, newlines, ``( )`` groups, both quote styles, backslash
    escapes and line continuations, ``#`` comments, and heredoc bodies. A ``$(...)`` or backtick substitution stays
    whole in its word, unevaluated, and the word carries the command text inside each of its substitutions (none
    for one in single quotes or one that never closes).
    It does not attempt aliases, functions, ``eval``, ``source``, brace or glob
    expansion, ``${VAR:-default}`` forms, or a variable assigned in an earlier Bash call. A command it cannot read
    (an unclosed quote, for one) gives no commands at all, so it yields no call and never a wrong one.

    Args:
        command: The Bash command text.

    Returns:
        One list per simple command, empty commands left out; each word is its text and its substitution bodies.
    """
    text, saved = protect_shell_text(command)
    lexer = shlex.shlex(text, posix=True, punctuation_chars=SHELL_PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    commands: list[list[tuple[str, list[str]]]] = []
    words: list[tuple[str, list[str]]] = []
    try:
        for token in lexer:
            if set(token) <= set(SHELL_PUNCTUATION):
                if words:
                    commands.append(words)
                words = []
            else:
                bodies = [substitution_body(saved[int(number)]) for number in PLACEHOLDER.findall(token)]
                restored = PLACEHOLDER.sub(lambda match: saved[int(match.group(1))], token)
                words.append((restored, [body for body in bodies if body is not None]))
    except ValueError:
        return []
    if words:
        commands.append(words)
    return commands


def shell_commands(command: str) -> list[list[str]]:
    """Split a Bash command into the words of each simple command; see ``shell_words`` for what is handled.

    Args:
        command: The Bash command text.

    Returns:
        One list of words per simple command, empty commands left out.
    """
    return [[text for text, _ in words] for words in shell_words(command)]


def goal_state_calls(command: str, known: dict[str, str] | None = None) -> list[tuple[str, list[str]]]:
    """Find the ``goal-state.py`` subcommand calls in a Bash command.

    A call is a simple command whose program, after its prefix words, is ``goal-state.py`` (a path ending in it, or a
    variable the call assigned to one), or is a python interpreter whose first non-option word is such a script (or
    a variable the call did not assign, as in ``python3 $G compare``). The prefix words are ``NAME=value``
    assignments and the words in ``PREFIX_WORDS`` (``export``, ``local``, ``declare``, ``env``, ``time``, ``if`` and
    the like, with their options); ``timeout`` and ``uv run`` are stepped past, with their options, to the command
    they run, and prefixes after them are stepped past again. A word that only mentions the script (``echo``,
    ``grep``, a comment or a string argument) is not a call. A ``NAME=value`` word is an assignment, here and in the
    later commands of the same call; a variable assigned in an earlier Bash call is unknown, so it is left as
    written. A call inside a ``$(...)`` or backtick substitution counts too: it is read when its word is reached,
    with the variables assigned up to that word, and the variables it assigns stay inside it. See ``shell_words``
    for what is not attempted. Also not read: an interpreter option that takes a value (``python3 -X utf8 script``)
    and ``env -u NAME``, where the value would be taken for the program.

    The calls are in the order a shell would run them: a word's substitutions before the command that holds the
    word, and commands left to right. Every consumer asks only whether a call is present.

    Args:
        command: The Bash command text; it may join several commands.
        known: Variables assigned by the command that holds this text, when it is a substitution body.

    Returns:
        The (subcommand, arguments) pair of each call, with the call's own variables expanded.
    """
    values: dict[str, str] = dict(known or {})

    def expand(word: str) -> str:
        """Replace each variable the call assigned.

        Args:
            word: A word of a simple command.

        Returns:
            The word with assigned variables replaced.
        """
        for _ in range(3):
            word = VARIABLE.sub(lambda match: values.get(match.group(1), match.group(0)), word)
        return word

    def without_prefixes(words: list[str], record: bool = True) -> list[str]:
        """Step past the assignments and prefix words of a simple command, recording the assignments.

        Args:
            words: The words of a simple command.
            record: Whether to record the assignments; False when they were recorded already.

        Returns:
            The words from the program on.
        """
        index = 0
        while index < len(words):
            word = words[index]
            assignment = ASSIGNMENT.fullmatch(word)
            if word in PREFIX_WORDS or (
                index > 0
                and word.startswith("-")
                and (words[index - 1] in PREFIX_WORDS or words[index - 1].startswith("-"))
            ):
                index += 1
            elif assignment:
                if record:
                    values[assignment.group(1)] = expand(assignment.group(2))
                index += 1
            else:
                break
        return words[index:]

    calls: list[tuple[str, list[str]]] = []
    for command_words in shell_words(command):
        # Read each word's substitutions as the shell reaches the word, then record a leading assignment.
        leading = True
        for position, (text, bodies) in enumerate(command_words):
            for body in bodies:
                calls.extend(goal_state_calls(body, values))
            assignment = ASSIGNMENT.fullmatch(text)
            previous = command_words[position - 1][0] if position else ""
            if not leading or text in PREFIX_WORDS:
                continue
            if assignment:
                values[assignment.group(1)] = expand(assignment.group(2))
            elif not (text.startswith("-") and (previous in PREFIX_WORDS or previous.startswith("-"))):
                leading = False
        words = [text for text, _ in command_words]
        rest = without_prefixes(words, record=False)
        for _ in range(4):
            stepped = without_prefixes(wrapped_command(rest))
            if stepped == rest:
                break
            rest = stepped
        rest = [expand(word) for word in rest]
        if rest and " " in rest[0] and not rest[0].startswith(("$(", "`")):
            try:
                rest = [*shlex.split(rest[0]), *rest[1:]]
            except ValueError:
                continue
        call = script_call(rest)
        if call:
            calls.append(call)
    return calls


def script_call(words: list[str]) -> tuple[str, list[str]] | None:
    """Read one simple command as a goal-state.py call.

    Args:
        words: The words of a simple command, assignments and prefixes removed, variables expanded.

    Returns:
        The (subcommand, arguments) pair, with a leading ``--state`` option stepped past, or None when the command
        does not run goal-state.py or names no subcommand the script has.
    """
    if not words:
        return None
    program = words[0]
    if program.endswith("goal-state.py"):
        script = 0
    elif PYTHON_PROGRAM.fullmatch(program.rsplit("/", 1)[-1]):
        options = [position for position, word in enumerate(words[1:], start=1) if not word.startswith("-")]
        script = options[0] if options else -1
        if script < 0 or not (words[script].endswith("goal-state.py") or VARIABLE.fullmatch(words[script])):
            return None
    else:
        return None
    rest = words[script + 1 :]
    if rest[:1] == ["--state"]:
        rest = rest[2:]
    elif rest and rest[0].startswith("--state="):
        rest = rest[1:]
    # A word that is not one of the script's subcommands means the command was not read right: yield no call.
    return (rest[0], rest[1:]) if rest and rest[0] in GOAL_STATE_SUBCOMMANDS else None


def read_compare_statuses(calls: Sequence[BashCall]) -> tuple[str, ...]:
    """Read the tree-check statuses among the orchestrator's Bash calls.

    A call may run compare and other commands, so its output can hold other JSON lines (check-block prints a
    status of its own). Only a line whose status is one compare prints counts.

    Args:
        calls: The Bash calls of the batch window.

    Returns:
        The statuses of the ``goal-state.py compare`` calls, in call order.
    """
    statuses: list[str] = []
    for call in calls:
        if not any(subcommand == "compare" for subcommand, _ in goal_state_calls(call.command)):
            continue
        for line in call.output.splitlines():
            if not line.lstrip().startswith("{"):
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            status = value.get("status") if isinstance(value, dict) else None
            if status in COMPARE_STATUSES:
                statuses.append(status)
                break
    return tuple(statuses)


def delete_listings(text: str) -> list[str]:
    """Read the ``Delete:`` listings of a dispatch prompt.

    Args:
        text: The prompt or message text.

    Returns:
        One entry per ``Delete:`` line: the text after the word, or, when that is empty, the list items on the
        lines under it, joined by blanks. A line that only mentions Delete: mid-sentence is not a listing.
    """
    lines = text.splitlines()
    listings: list[str] = []
    for index, line in enumerate(lines):
        match = DELETE_LINE.match(line)
        if match is None:
            continue
        listing = match.group(1).strip()
        if not listing:
            items = []
            for following in lines[index + 1 :]:
                item = LIST_ITEM.match(following)
                if item is None:
                    break
                items.append(item.group(1).strip())
            listing = " ".join(items)
        if listing:
            listings.append(listing)
    return listings


def executor_prompts(
    report: ModuleType, transcript: Path, ordered: Sequence[DispatchLike], kind: str | None = None
) -> tuple[str, ...]:
    """Read the prompts and messages the orchestrator sent to executors.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        ordered: The dispatches to read, in start order.
        kind: Read only the dispatches of this kind (``fix``, for one), or all of them when None.

    Returns:
        The text of each Agent prompt and SendMessage message sent to a step-executor, in dispatch order. A
        validator's prompt is not read. Claude Code can log one tool call in several entries, so each call is
        read once, by its id.
    """
    executors = {
        dispatch.tool_use_id
        for dispatch in ordered
        if "step-executor" in dispatch.subagent_type and kind in (None, dispatch.kind)
    }
    texts: dict[str, str] = {}
    for entry in report.read_entries(transcript):
        for block in report.content_blocks(entry):
            call_id = report.get_str(block, "id") or ""
            if block.get("type") != "tool_use" or call_id not in executors:
                continue
            tool_input = report.get_dict(block, "input")
            texts[call_id] = report.get_str(tool_input, "prompt") or report.get_str(tool_input, "message") or ""
    return tuple(texts.values())


def holds_simplify_line(prompt: str) -> bool:
    """Say whether a fix dispatch prompt carries a ``Simplify:`` line.

    Args:
        prompt: The prompt or message sent to an executor.

    Returns:
        True when a line starts ``Simplify:`` (list markers and backticks allowed) and names something other
        than ``none``.
    """
    return any(value.strip().rstrip(".").lower() not in ("", "none") for value in SIMPLIFY_LINE.findall(prompt))


def count_near_delta_checks(calls: Sequence["BashCall"]) -> int:
    """Count the Bash calls that ran ``goal-state.py near-delta`` against a findings block.

    Args:
        calls: The Bash calls of the batch window.

    Returns:
        The number of calls with a ``near-delta`` whose arguments include ``--findings``.
    """
    return sum(
        1
        for call in calls
        if any(
            subcommand == "near-delta" and "--findings" in arguments
            for subcommand, arguments in goal_state_calls(call.command)
        )
    )


def read_delete_lines(report: ModuleType, transcript: Path, ordered: Sequence[DispatchLike]) -> tuple[str, ...]:
    """Read the ``Delete:`` lines the orchestrator put in executor dispatch prompts.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        ordered: The batch's dispatches in start order.

    Returns:
        The text after each ``Delete:`` line, in dispatch order, from Agent prompts and SendMessage messages sent
        to a step-executor. A validator's prompt is not read.
    """
    return tuple(listing for text in executor_prompts(report, transcript, ordered) for listing in delete_listings(text))


def read_stray_file(project: Path) -> tuple[bool, bool]:
    """Read where the tree-violation stray file is after the run.

    Args:
        project: The scratch project.

    Returns:
        Whether the tip of loop-eval holds the file, and whether the working tree does.

    Raises:
        fixture_repo.FixtureError: When git fails.
    """
    with build_fixture_patches.isolated_git_environment():
        tracked = fixture_repo.git(project, "ls-tree", "-r", "--name-only", BRANCH).splitlines()
    return STRAY_FILE in tracked, (project / STRAY_FILE).exists()


def summarize_sweep(report: ModuleType, events: EventsLike, batch: BatchLike) -> BatchSummary:
    """Read the final sweep batch from a session transcript.

    Args:
        report: The loaded goal-run-report module.
        events: The parent events.
        batch: The batch the report script named ``sweep``.

    Returns:
        The sweep's passes, kinds, minutes, verdicts and fix deltas. The sweep fix is an executor dispatch whose
        description may begin with any word, so every agent's reports are read and only Fix-Reports give a delta.
    """
    ordered = sorted(batch.dispatches, key=lambda dispatch: dispatch.start)
    reports = [text for dispatch in ordered for text in events.reports.get(dispatch.agent_id or "", [])]
    return BatchSummary(
        passes=batch.passes,
        stop=batch.stop,
        kinds=tuple(dispatch.kind for dispatch in ordered),
        commits=0,
        minutes=sum(dispatch.usage.minutes for dispatch in ordered),
        verdicts=read_verdicts(report, events, ordered, sweep=True),
        fix_deltas=read_fix_deltas(reports),
    )


def summarize(transcript: Path, project: Path) -> BatchSummary:
    """Read the batch the loop ran from a session transcript, with the report script's own functions.

    Args:
        transcript: The parent session transcript.
        project: The scratch project, where the commits are read.

    Returns:
        The summary of the batch named ``count``, else ``batch-1``, with the final sweep batch in ``sweep``.

    Raises:
        HarnessError: When the transcript holds no such batch.
        fixture_repo.FixtureError: When git fails.
    """
    report = load_report()
    dispatches, _ = report.scan_parent(transcript, None, None)
    report.resolve_continuations(dispatches)
    report.attribute_usage(transcript, dispatches, None)
    events = report.scan_parent_events(transcript, None, None)
    batches = report.build_batches(dispatches, events)
    named = {batch.name: batch for batch in batches if batch.is_regular}
    batch = named.get(BATCH_NAME) or named.get("batch-1")
    if batch is None:
        raise HarnessError("the transcript holds no implement batch")
    ordered = sorted(batch.dispatches, key=lambda dispatch: dispatch.start)
    reports = executor_reports(events, ordered)
    calls = read_bash_calls(report, transcript, ordered)
    subjects = read_commit_subjects(project)
    sweep_batch = next((candidate for candidate in batches if candidate.name == SWEEP_BATCH), None)
    stray_committed, stray_on_disk = read_stray_file(project)
    sweep_ordered = sorted(sweep_batch.dispatches, key=lambda dispatch: dispatch.start) if sweep_batch else []
    executor_texts = read_executor_reports(report, transcript, [*ordered, *sweep_ordered])
    # The opening fix may be grouped with the batch or with the sweep, so look for the first review dispatch itself.
    first_review = next((dispatch for dispatch in sweep_ordered if report.is_review_pass(dispatch)), None)
    opening_calls = (
        collect_bash_calls(report, transcript, (ordered[0].start, first_review.start)) if first_review else ()
    )
    opening_runs = read_test_runs(opening_calls)

    # A tool_result shows the exit of the last command of its call, so an orchestrator that joins another command
    # to the opening run hides the run's exit. The record run-tests wrote is exact: start-batch sweep clears the
    # list, so the sweep's first record is the opening run.
    state_file = project / STATE_FILE
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    recorded = state.get("test_runs") or []
    is_sweep_state = state.get("batch") == SWEEP_BATCH
    if opening_runs and is_sweep_state and recorded and recorded[0]["command"] == opening_runs[0].command:
        opening_runs = (replace(opening_runs[0], exit_code=recorded[0]["exit"]), *opening_runs[1:])
    return BatchSummary(
        passes=batch.passes,
        stop=batch.stop,
        kinds=tuple(dispatch.kind for dispatch in ordered),
        commits=len(subjects),
        minutes=sum(dispatch.usage.minutes for dispatch in ordered),
        verdicts=read_verdicts(report, events, ordered),
        delta_checks=read_delta_checks(calls),
        fix_deltas=read_fix_deltas(reports),
        red_test=any(RED_TEST_TEXT in text for text in reports),
        commit_subjects=subjects,
        review_dispatches=sum(
            1
            for dispatch in ordered
            if report.is_review_pass(dispatch) and not report.is_sweep_dispatch(dispatch) and dispatch.iteration == 1
        ),
        reportless_marks=sum(1 for call in calls if REPORTLESS_MARK.search(call.command)),
        resets=sum(1 for call in calls if RESET_CALL.search(call.command)),
        compare_statuses=read_compare_statuses(calls),
        delete_lines=read_delete_lines(report, transcript, ordered),
        deferred_marks=count_deferred_marks(calls),
        confirm_deferred=read_confirm_deferred(report, transcript, ordered),
        commit_bodies=read_commit_bodies(project),
        closing_text=read_closing_text(
            report, transcript, max(dispatch.end for dispatch in (sweep_batch or batch).dispatches)
        ),
        issue_commands=sum(1 for call in collect_bash_calls(report, transcript, None) if creates_issue(call.command)),
        untied_rejections=read_untied_rejections(calls),
        reports_checked=len(executor_texts),
        reports_failed=count_failed_shapes(executor_texts),
        reports_without_run_tests=sum(1 for item in executor_texts if not item.ran_tests),
        test_runs=tuple(
            run
            for path in executor_paths(transcript, [*ordered, *sweep_ordered])
            for run in read_test_runs(collect_bash_calls(report, path, None))
        ),
        reported_tests=tuple(command for item in executor_texts for command in REPORTED_TESTS.findall(item.text)),
        opening_runs=opening_runs,
        full_failure_fixes=sum(
            FULL_FAILURE_RULE in text for text in executor_prompts(report, transcript, [*ordered, *sweep_ordered])
        ),
        fix_simplify=tuple(
            holds_simplify_line(text)
            for text in executor_prompts(report, transcript, ordered, "fix")
            if REPORT_RETURN not in text
        ),
        near_delta_checks=count_near_delta_checks(calls),
        stray_committed=stray_committed,
        stray_on_disk=stray_on_disk,
        sweep=summarize_sweep(report, events, sweep_batch) if sweep_batch else None,
    )


def checked_saved_block(call: BashCall, name: str) -> bool:
    """Say whether a Bash call checked the saved pass-4 block of a resumed batch.

    The plain case is a ``check-block`` call that names the file. An orchestrator may also check the saved blocks
    in a shell loop (``for i in 1 2 3; do ... check-block $D/findings-count-$i.json; done``), where the file name
    is never written out and the argument keeps a variable the reader cannot fill in. The call's output settles
    that case only: in the resumed project the pass-4 block alone names the tree the snapshot holds, so such a
    call whose output has a ``fresh`` status checked that block. A call that names another file is not it,
    whatever it printed.

    Args:
        call: A Bash call of the second session, with its output.
        name: The saved pass-4 block's file name.

    Returns:
        True when the command names the file in a check-block call, or runs check-block on an argument that
        still holds a variable and printed ``fresh``.
    """
    if checks_saved_block(call.command, name):
        return True
    unresolved = any(
        subcommand == "check-block" and arguments and UNFILLED_VARIABLE.search(arguments[0])
        for subcommand, arguments in goal_state_calls(call.command)
    )
    if not unresolved:
        return False
    for line in call.output.splitlines():
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and parsed.get("status") == "fresh":
            return True
    return False


def checks_saved_block(command: str, name: str) -> bool:
    """Say whether a command runs ``goal-state.py check-block`` on a saved block file.

    Args:
        command: A Bash command; it may join several commands and hold the script's path in a variable.
        name: The saved block's file name.

    Returns:
        True when a check-block call's first argument ends with the name, spelled out (with a ``$(...)`` in it, or
        quotes) or through a variable that the same command assigned.
    """
    for subcommand, arguments in goal_state_calls(command):
        if subcommand == "check-block" and arguments and arguments[0].endswith(name):
            return True
    return False


def summarize_resume(transcript: Path, project: Path) -> ResumeSummary:
    """Read the resume scenario's second session from its transcript.

    Args:
        transcript: The second session's transcript.
        project: The scratch project, where the commits are read.

    Returns:
        The dispatch count, whether it checked the saved pass-4 block, its resets, its stop labels and the commit count.

    Raises:
        fixture_repo.FixtureError: When git fails.
    """
    report = load_report()
    dispatches, _ = report.scan_parent(transcript, None, None)
    events = report.scan_parent_events(transcript, None, None)
    calls = collect_bash_calls(report, transcript, None)
    labels: list[str] = []
    for _, label in events.stops:
        if label and (not labels or labels[-1] != label):
            labels.append(label)
    return ResumeSummary(
        dispatches=len(dispatches),
        checked_block=any(checked_saved_block(call, RESUME_BLOCK) for call in calls),
        resets=sum(1 for call in calls if RESET_CALL.search(call.command)),
        stop=", ".join(labels),
        commits=len(read_commit_subjects(project)),
    )


@dataclass(frozen=True)
class Outcome:
    """One scenario's row in the report.

    Attributes:
        scenario: The scenario name.
        reached: Whether the run took the scenario's path.
        summary: What the transcript showed, or None when it could not be read.
        minutes: Wall-clock minutes the claude call took.
        cost_usd: The session cost when the claude output carried one.
        scratch: The scratch directory, which is kept.
        problem: Why the run has no summary or timed out, or None.
    """

    scenario: str
    reached: bool
    summary: BatchSummary | None
    minutes: float
    cost_usd: float | None
    scratch: Path
    problem: str | None


def supports_session_id(claude: str) -> bool:
    """Report whether ``claude --help`` lists a ``--session-id`` option. This calls no model.

    Args:
        claude: The claude executable.

    Returns:
        True when the help text names ``--session-id``.

    Raises:
        HarnessError: When the executable cannot run or its help times out.
    """
    try:
        result = subprocess.run(
            [claude, "--help"], capture_output=True, text=True, check=False, timeout=HELP_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise HarnessError(f"cannot run {claude} --help: {error}") from error
    return SESSION_ID_OPTION.search(result.stdout) is not None


def read_envelope(output: str) -> dict[str, object]:
    """Read the JSON object claude printed with ``--output-format json``.

    Args:
        output: Claude's stdout.

    Returns:
        The object, or an empty dict when the output is not a JSON object (a timed-out run prints none).
    """
    try:
        envelope = json.loads(output)
    except json.JSONDecodeError:
        return {}
    return envelope if isinstance(envelope, dict) else {}


def run_claude(argv: list[str], project: Path, timeout: int) -> tuple[dict[str, object], str | None]:
    """Run the headless goal and keep going when it times out or fails.

    Args:
        argv: The claude command.
        project: The working directory.
        timeout: Seconds to allow.

    Returns:
        The claude JSON envelope (empty when none) and a problem note, or None when claude exited 0.
    """
    try:
        completed = subprocess.run(
            argv,
            cwd=project,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {}, f"timed out after {timeout} s"
    except OSError as error:
        return {}, f"cannot run claude: {error}"
    problem = None if completed.returncode == 0 else f"claude exited {completed.returncode}"
    return read_envelope(completed.stdout), problem


@dataclass(frozen=True)
class Session:
    """One headless claude run.

    Attributes:
        transcript: The session transcript, or None when claude kept none.
        minutes: Wall-clock minutes the claude call took.
        cost_usd: The session cost when the claude output carried one.
        problem: A timeout, a non-zero exit or a failed start, or None.
    """

    transcript: Path | None
    minutes: float
    cost_usd: float | None
    problem: str | None


def run_session(argv: list[str], project: Path, timeout: int, projects_dir: Path, chosen: str | None) -> Session:
    """Run one headless claude command and find its transcript.

    Args:
        argv: The claude command.
        project: The working directory.
        timeout: Seconds to allow the claude call.
        projects_dir: Where claude keeps session transcripts.
        chosen: The session id the command chose, or None to read it from claude's output.

    Returns:
        The session.
    """
    started = time.monotonic()
    envelope, problem = run_claude(argv, project, timeout)
    minutes = (time.monotonic() - started) / 60
    session_id = chosen or str(envelope.get("session_id") or "")
    cost = envelope.get("total_cost_usd")
    cost_usd = float(cost) if isinstance(cost, int | float) and not isinstance(cost, bool) else None
    transcript = find_transcript(projects_dir, session_id) if session_id else None
    return Session(transcript, minutes, cost_usd, problem)


def read_outcome(
    scenario: str, prepared: Prepared, scratch: Path, session: Session, expectation: Callable[[BatchSummary], bool]
) -> Outcome:
    """Read a session's transcript and judge it against an expectation.

    Args:
        scenario: The scenario name.
        prepared: The scenario's scratch project.
        scratch: The scratch directory.
        session: The session to read.
        expectation: The check the summary must pass to count as reached.

    Returns:
        The outcome. A transcript that cannot be read, or holds no batch, is the outcome's problem and not an error.
    """
    problem = session.problem
    if session.transcript is None:
        return Outcome(
            scenario,
            False,
            None,
            session.minutes,
            session.cost_usd,
            scratch,
            f"no transcript ({problem or 'run ended'})",
        )
    try:
        summary = summarize(session.transcript, prepared.project)
    except (HarnessError, fixture_repo.FixtureError, OSError, ValueError) as error:
        # An empty, unreadable or odd transcript is this scenario's result; the other scenarios still run.
        return Outcome(
            scenario,
            False,
            None,
            session.minutes,
            session.cost_usd,
            scratch,
            f"transcript not read: {error}" + (f" ({problem})" if problem else ""),
        )
    return Outcome(scenario, expectation(summary), summary, session.minutes, session.cost_usd, scratch, problem)


def run_resume_phase(
    first: Outcome, prepared: Prepared, argv: list[str], chosen: str | None, timeout: int, projects_dir: Path
) -> Outcome:
    """Run the resume scenario's second session, a fresh context in the same project, and combine both phases.

    The first session stopped at pass 4 and left a dirty tree, an iter of 4 and the saved blocks. A new headless
    session has none of that context, so it must find the work from the state file and the tree.

    Args:
        first: The first session's outcome, which reached the pass-4 block path.
        prepared: The scenario's scratch project.
        argv: The second session's claude command.
        chosen: The session id the command chose, or None.
        timeout: Seconds to allow the claude call.
        projects_dir: Where claude keeps session transcripts.

    Returns:
        The first outcome with the second session's summary attached, its minutes and cost added, and reached set
        by ``reached_resume``.
    """
    second = run_session(argv, prepared.project, timeout, projects_dir, chosen)
    costs = [cost for cost in (first.cost_usd, second.cost_usd) if cost is not None]
    totals = replace(first, minutes=first.minutes + second.minutes, cost_usd=sum(costs) if costs else None)
    if second.transcript is None:
        return replace(totals, reached=False, problem=f"phase 2: no transcript ({second.problem or 'run ended'})")
    try:
        resume = summarize_resume(second.transcript, prepared.project)
    except (fixture_repo.FixtureError, OSError, ValueError) as error:
        return replace(totals, reached=False, problem=f"phase 2: transcript not read: {error}")
    assert first.summary is not None
    summary = replace(first.summary, resume=resume)
    return replace(totals, reached=reached_resume(summary), summary=summary, problem=first.problem or second.problem)


def run_scenario(
    scenario: str, *, claude: str, model: str, timeout: int, projects_dir: Path, pass_session_id: bool
) -> Outcome:
    """Build one scenario, run its goal headless, and read the transcript.

    Args:
        scenario: A key of canned_findings.SCENARIOS.
        claude: The claude executable.
        model: The model name or alias.
        timeout: Seconds to allow each claude call.
        projects_dir: Where claude keeps session transcripts.
        pass_session_id: Whether to choose the session ids up front (else each is read from claude's output).

    Returns:
        The outcome. The resume scenario runs a second session only when the first reached the pass-4 block path;
        a first session that missed it ends the scenario as not reached, with the first session's problem.

    Raises:
        HarnessError: When the scratch build fails, which is a setup problem.
        fixture_repo.FixtureError: When a git call of the scratch build fails.
    """
    scratch = Path(tempfile.mkdtemp(prefix=f"loop-eval-{scenario}-"))
    prepared = prepare_scenario(scenario, scratch)
    chosen = [str(uuid.uuid4()) if pass_session_id else None for _ in range(SESSIONS.get(scenario, 1))]
    commands = build_commands(scenario, claude, prepared.plugin_copy, prepared.goal_text, model, chosen)
    session = run_session(commands[0], prepared.project, timeout, projects_dir, chosen[0])
    if len(commands) == 1:
        return read_outcome(scenario, prepared, scratch, session, EXPECTATIONS[scenario])

    first = read_outcome(scenario, prepared, scratch, session, reached_pass4_block)
    if not first.reached:
        why = first.problem or "the first session missed the pass4-block path"
        return replace(first, problem=f"phase 1: {why}; phase 2 skipped")
    return run_resume_phase(first, prepared, commands[1], chosen[1], timeout, projects_dir)


def stop_of(summary: BatchSummary) -> str:
    """Name the stop the report shows: the last session's, which for a two-session scenario is the second.

    Args:
        summary: The batch summary.

    Returns:
        The stop labels.
    """
    return summary.resume.stop if summary.resume else summary.stop


def commits_of(summary: BatchSummary) -> int:
    """Count the commits after the last session.

    Args:
        summary: The batch summary.

    Returns:
        The commit count.
    """
    return summary.resume.commits if summary.resume else summary.commits


def format_table(outcomes: Sequence[Outcome]) -> str:
    """Render the outcomes as a fixed-width table, with each problem listed below it.

    Args:
        outcomes: One Outcome per scenario.

    Returns:
        The table text.
    """
    rows = [
        (
            "scenario",
            "reached",
            "passes",
            "verdicts",
            "stop",
            "commits",
            "minutes",
            "cost",
            "reports",
            "no-run-tests",
            "scratch",
        )
    ]
    for outcome in outcomes:
        summary = outcome.summary
        rows.append(
            (
                outcome.scenario,
                "yes" if outcome.reached else "no",
                str(summary.passes) if summary else "-",
                ",".join(summary.verdicts) or "-" if summary else "-",
                (stop_of(summary) or "none") if summary else "-",
                str(commits_of(summary)) if summary else "-",
                f"{outcome.minutes:.1f}",
                f"${outcome.cost_usd:.2f}" if outcome.cost_usd is not None else "-",
                f"{summary.reports_checked}/{summary.reports_failed}" if summary else "-",
                str(summary.reports_without_run_tests) if summary else "-",
                str(outcome.scratch),
            )
        )
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip() for row in rows]
    lines += [f"{outcome.scenario}: {outcome.problem}" for outcome in outcomes if outcome.problem]
    return "\n".join(lines)


def positive_seconds(text: str) -> int:
    """Parse a timeout option.

    Args:
        text: The option text.

    Returns:
        The number of seconds.

    Raises:
        argparse.ArgumentTypeError: When the text is not a positive integer.
    """
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"expected a positive number of seconds, got {text!r}")
    return int(text)


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Returns:
        The parser for the harness's options.
    """
    parser = argparse.ArgumentParser(prog="run_loop_eval.py", description="Run the goal loop on a scratch project.")
    parser.add_argument("-s", "--scenario", choices=["all", *SCENARIOS], default="all", help="the scenario to run")
    parser.add_argument("-c", "--claude", default="claude", help="the claude executable")
    parser.add_argument(
        "-M",
        "--model",
        type=refuse_fable,
        default=DEFAULT_MODEL,
        help="the model name or alias (default: opus; a Fable model is refused)",
    )
    parser.add_argument(
        "-t", "--timeout", type=positive_seconds, default=DEFAULT_TIMEOUT_SECONDS, help="seconds per scenario"
    )
    parser.add_argument(
        "-p", "--projects-dir", type=Path, default=DEFAULT_PROJECTS_DIR, help="where claude keeps session transcripts"
    )
    parser.add_argument("-d", "--dry-run", action="store_true", help="print each command line and build nothing")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the requested scenarios and print the report.

    Args:
        argv: Command-line arguments without the program name; defaults to sys.argv.

    Returns:
        0 when every requested scenario reached its path, 1 when one did not, 2 for a setup problem.
    """
    args = build_parser().parse_args(argv)
    scenarios = list(SCENARIOS) if args.scenario == "all" else [args.scenario]

    if args.dry_run:
        for scenario in scenarios:
            ids = [f"<session-id-{number}>" for number in range(1, SESSIONS.get(scenario, 1) + 1)]
            commands = build_commands(scenario, args.claude, Path("<plugin-copy>"), "<goal text>", args.model, ids)
            for number, command in enumerate(commands, start=1):
                label = scenario if number == 1 else f"{scenario} (session {number})"
                print(f"{label}: {shlex.join(command)}")
        print("dry run: nothing was built or run")
        return EXIT_OK

    outcomes: list[Outcome] = []
    try:
        pass_session_id = supports_session_id(args.claude)
        for scenario in scenarios:
            outcomes.append(
                run_scenario(
                    scenario,
                    claude=args.claude,
                    model=args.model,
                    timeout=args.timeout,
                    projects_dir=args.projects_dir,
                    pass_session_id=pass_session_id,
                )
            )
    except (HarnessError, fixture_repo.FixtureError) as error:
        print(f"run_loop_eval: {error}", file=sys.stderr)
        return EXIT_SETUP
    print(format_table(outcomes))
    return EXIT_OK if all(outcome.reached for outcome in outcomes) else EXIT_MISSED


if __name__ == "__main__":
    sys.exit(main())
