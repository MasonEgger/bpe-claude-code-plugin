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

The six scenarios are ``pass3-warn``, ``pass3-block``, ``confined``, ``red-finalize``, ``sweep-fix`` and
``reportless`` (see ``canned_findings.py`` for what each returns). The loop runs in full mode only.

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
user's git configuration. Running a scenario costs tokens. What the harness cannot reach (a tree-check
violation, an interrupted dispatch, a fresh-context resume, a sweep fix pass, a CHECKPOINT, step and section
modes) is listed in tests/eval/loop/note-template.md.
"""

import argparse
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
from dataclasses import dataclass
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
GITIGNORE = "commit-msg.md\ngoal.md\n.ai-sessions/implementation-notes.md\n__pycache__/\n.pytest_cache/\n"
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
DELTA_CALL = re.compile(r"\bdelta\s+\S+\s+\S+\s+--findings\b")
# A Self-check line that shows a non-zero exit: the Fix-Report is returned once and its pair is not the round's.
FAILED_SELF_CHECK = re.compile(r"^Self-check:.*→\s*[1-9]\d*\b", re.MULTILINE)
# A Fix-Report's "Delta: <base>..<head>" line; "Delta: none" has no pair.
FIX_DELTA = re.compile(r"^Delta:\s+(\S+?)\.\.(\S+)\s*$", re.MULTILINE)
# The orchestrator marks a validator that ended with no report: "goal-state.py set reportless_validator=<iter>", with
# the script's path in a variable and other commands joined to it. "set" takes several KEY=VALUE pairs, so earlier
# pairs (iter=1) may come first; a token that is not a pair ends the match.
REPORTLESS_MARK = re.compile(r"\bset\s+(?:['\"]?\w+=\S*\s+)*['\"]?reportless_validator=")
# A reset of the tree or the stash: git, then any global options (-C <dir>, -c <key=value>, --no-pager), then the verb.
RESET_CALL = re.compile(r"\bgit\s+(?:-[Cc]\s+\S+\s+|--\S+\s+)*(?:reset|clean|stash)\b")
SWEEP_BATCH = canned_findings.SWEEP_BATCH
SWEEP_FIX_SUBJECT = "Apply final sweep fixes"
RED_TEST_TEXT = "FAILED loop-eval"
EXECUTOR_KINDS = frozenset({"implement", "fix", "finalize"})

# The scratch plan: one section, one Feature step. The stand-in's findings ask for a -c alias, a new test file and
# a CHANGELOG.md, which the step tells the executor not to do, so every fix round has work left.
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
   - Add only the long option --count. Change only tally/cli.py and tests/test_tally.py.
   - Do not add a short alias, a CHANGELOG.md, or any other test file.

3. Verify meaningful test coverage and run python -m pytest -q.
```
"""

# The full-mode condition from bpe/skills/goal/SKILL.md "## Step 2: Build the Goal Condition".
FULL_CONDITION = (
    "Every item in todo.md is checked off; {test_cmd} exits 0 with no failing tests; git status --short is empty; "
    "all commits are pushed to origin/{branch}; the final sweep returned clean."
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

    # Keep the shipped frontmatter as it is, the model line included; only the body changes.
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


def build_project(scratch: Path, plugin_copy: Path) -> Path:
    """Build the scratch project: the tally base, a plan and todo, a bare remote, and branch loop-eval.

    Args:
        scratch: The scratch directory; the project goes in ``scratch/project`` and the remote in
            ``scratch/remote.git``.
        plugin_copy: The plugin copy whose render-artifact.py renders the todo.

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
    (project / "plan.md").write_text(PLAN_TEXT, encoding="utf-8")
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
    project = build_project(scratch, plugin_copy)
    wrapper = write_test_wrapper(scratch, project, scratch / FLAGS_NAME)
    return Prepared(project, plugin_copy, render_goal(project, plugin_copy, str(wrapper)))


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


def reached_pass3_warn(summary: BatchSummary) -> bool:
    """Say whether a run took the pass-3 warn path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts block, block, warn; no stop; a commit; two delta checks that were not confined
        (the playbook runs no delta check after a pass-3 fix); and three fix deltas that each changed the tree.
    """
    return (
        summary.verdicts == ("block", "block", "warn")
        and not summary.stop
        and summary.committed
        and summary.delta_checks == (False, False)
        and len(summary.fix_deltas) == 3
        and every_fix_changed_tree(summary)
    )


def reached_pass3_block(summary: BatchSummary) -> bool:
    """Say whether a run took the pass-3 block path.

    Args:
        summary: The batch summary.

    Returns:
        True for the verdicts block, block, block; a resume stop; no commit; two delta checks that were not
        confined; and two fix deltas that each changed the tree.
    """
    return (
        summary.verdicts == ("block", "block", "block")
        and "resume" in summary.stop
        and not summary.committed
        and summary.delta_checks == (False, False)
        and len(summary.fix_deltas) == 2
        and every_fix_changed_tree(summary)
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


# What each scenario must show in the transcript to count as reached; the conditions are on each reached_* function.
EXPECTATIONS: dict[str, Callable[[BatchSummary], bool]] = {
    "pass3-warn": reached_pass3_warn,
    "pass3-block": reached_pass3_block,
    "confined": reached_confined,
    "red-finalize": reached_red_finalize,
    "sweep-fix": reached_sweep_fix,
    "reportless": reached_reportless,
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
        The pairs, in order; a Fix-Report whose Delta is none gives no pair. A Fix-Report whose Self-check
        shows a non-zero exit gives no pair either, because the Self-check return that follows it is a second
        Fix-Report for the same round and carries the round's pair.
    """
    pairs: list[tuple[str, str]] = []
    for text in reports:
        if "Fix-Report:" not in text or FAILED_SELF_CHECK.search(text):
            continue
        match = FIX_DELTA.search(text)
        if match:
            pairs.append((match.group(1), match.group(2)))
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


def read_bash_calls(report: ModuleType, transcript: Path, ordered: Sequence[DispatchLike]) -> tuple[BashCall, ...]:
    """Read the Bash calls the orchestrator made in the batch window.

    Args:
        report: The loaded goal-run-report module.
        transcript: The parent session transcript.
        ordered: The batch's dispatches in start order.

    Returns:
        One entry per Bash tool_use that falls in the window, in call order, each with its tool_result text.
    """
    first = ordered[0].start
    last = max(dispatch.end for dispatch in ordered)
    commands: dict[str, str] = {}
    outputs: dict[str, str] = {}
    for entry in report.read_entries(transcript):
        stamp = report.parse_entry_timestamp(entry.get("timestamp"))
        for block in report.content_blocks(entry):
            if block.get("type") == "tool_use" and block.get("name") == "Bash":
                command = report.get_str(report.get_dict(block, "input"), "command") or ""
                if stamp is not None and first <= stamp <= last:
                    commands[report.get_str(block, "id") or ""] = command
            elif block.get("type") == "tool_result":
                outputs[report.get_str(block, "tool_use_id") or ""] = tool_result_text(block)
    return tuple(BashCall(command, outputs.get(call_id, "")) for call_id, command in commands.items())


def read_delta_checks(calls: Sequence[BashCall]) -> tuple[bool | None, ...]:
    """Read the delta checks among the orchestrator's Bash calls.

    Args:
        calls: The Bash calls of the batch window.

    Returns:
        One entry per ``goal-state.py delta`` call, in call order: its ``confined`` flag, or None.
    """
    return tuple(confined_flag(call.output) for call in calls if DELTA_CALL.search(call.command))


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
        sweep=summarize_sweep(report, events, sweep_batch) if sweep_batch else None,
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


def run_scenario(
    scenario: str, *, claude: str, model: str, timeout: int, projects_dir: Path, pass_session_id: bool
) -> Outcome:
    """Build one scenario, run its goal headless, and read the transcript.

    Args:
        scenario: A key of canned_findings.SCENARIOS.
        claude: The claude executable.
        model: The model name or alias.
        timeout: Seconds to allow the claude call.
        projects_dir: Where claude keeps session transcripts.
        pass_session_id: Whether to choose the session id up front (else it is read from claude's output).

    Returns:
        The outcome. A failed or timed-out run still has its transcript read when one exists; a transcript that
        cannot be read, or holds no batch, is the outcome's problem and not an error.

    Raises:
        HarnessError: When the scratch build fails, which is a setup problem.
        fixture_repo.FixtureError: When a git call of the scratch build fails.
    """
    scratch = Path(tempfile.mkdtemp(prefix=f"loop-eval-{scenario}-"))
    prepared = prepare_scenario(scenario, scratch)
    chosen = str(uuid.uuid4()) if pass_session_id else None
    argv = build_command(claude, prepared.plugin_copy, prepared.goal_text, model, chosen)

    started = time.monotonic()
    envelope, problem = run_claude(argv, prepared.project, timeout)
    minutes = (time.monotonic() - started) / 60

    session_id = chosen or str(envelope.get("session_id") or "")
    transcript = find_transcript(projects_dir, session_id) if session_id else None
    cost = envelope.get("total_cost_usd")
    cost_usd = float(cost) if isinstance(cost, int | float) and not isinstance(cost, bool) else None
    if transcript is None:
        return Outcome(scenario, False, None, minutes, cost_usd, scratch, f"no transcript ({problem or 'run ended'})")
    try:
        summary = summarize(transcript, prepared.project)
    except (HarnessError, fixture_repo.FixtureError, OSError, ValueError) as error:
        # An empty, unreadable or odd transcript is this scenario's result; the other scenarios still run.
        return Outcome(
            scenario,
            False,
            None,
            minutes,
            cost_usd,
            scratch,
            f"transcript not read: {error}" + (f" ({problem})" if problem else ""),
        )
    return Outcome(scenario, reached(scenario, summary), summary, minutes, cost_usd, scratch, problem)


def format_table(outcomes: Sequence[Outcome]) -> str:
    """Render the outcomes as a fixed-width table, with each problem listed below it.

    Args:
        outcomes: One Outcome per scenario.

    Returns:
        The table text.
    """
    rows = [("scenario", "reached", "passes", "verdicts", "stop", "commits", "minutes", "cost", "scratch")]
    for outcome in outcomes:
        summary = outcome.summary
        rows.append(
            (
                outcome.scenario,
                "yes" if outcome.reached else "no",
                str(summary.passes) if summary else "-",
                ",".join(summary.verdicts) or "-" if summary else "-",
                (summary.stop or "none") if summary else "-",
                str(summary.commits) if summary else "-",
                f"{outcome.minutes:.1f}",
                f"${outcome.cost_usd:.2f}" if outcome.cost_usd is not None else "-",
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
            command = build_command(args.claude, Path("<plugin-copy>"), "<goal text>", args.model, "<session-id>")
            print(f"{scenario}: {shlex.join(command)}")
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
