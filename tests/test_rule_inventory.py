# ABOUTME: Tests for tests/rules/check_inventory.py and render_inventory.py, and the gate on tests/rules/inventory.json.
# ABOUTME: Builds small inventories over tmp_path sources, then runs the checker and the renderer on the real inventory.
"""Tests for the rule inventory checker and its rendered view."""

import copy
import importlib.util
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = Path(__file__).resolve().parent / "rules"
INVENTORY_JSON = RULES_DIR / "inventory.json"
INVENTORY_MD = RULES_DIR / "inventory.md"

SOURCE = """Intro text before any heading, long enough to quote.

## Alpha

The alpha rule says never do the forbidden thing here.
A second alpha sentence that states a different requirement.

### Beta

The beta rule says always do the required thing here.

## Alpha

The repeated heading holds the unique sentence about gamma behavior.

```text
## Not A Heading
Fenced text that is long enough to quote but sits in a fence.
```

## Empty

Nothing normative is stated in this section at all.
"""

SCRIPT = '# plan-step is named here only in a comment\nRULES = ("plan-step-order", "plan-step-order-extended")\n'
TEST_FILE = """# test_ghost is named here only in a comment
class TestGroup:
    def test_member(self) -> None:
        pass


def test_it_fails_on_a_violation() -> None:
    pass
"""


def load_module(name: str, path: Path) -> ModuleType:
    """Load a module by path.

    Args:
        name: The module name to register.
        path: The file.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def checker() -> ModuleType:
    """Load check_inventory.py by path.

    Returns:
        The executed module.
    """
    return load_module("check_inventory", RULES_DIR / "check_inventory.py")


@pytest.fixture(scope="module")
def renderer() -> ModuleType:
    """Load render_inventory.py by path.

    Returns:
        The executed module.
    """
    return load_module("render_inventory", RULES_DIR / "render_inventory.py")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Build a scratch repo root holding one source, one script, one test file, and one evidence file.

    Args:
        tmp_path: The pytest temporary directory.

    Returns:
        The scratch root.
    """
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text(SOURCE)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "s.py").write_text(SCRIPT)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text(TEST_FILE)
    (tmp_path / "notes.md").write_text("evidence\n")
    return tmp_path


def valid() -> dict[str, object]:
    """Build a valid inventory over the scratch source, one row of each class.

    Returns:
        The inventory object.
    """
    return {
        "sources": ["docs/a.md"],
        "pending_sources": [],
        "rules": [
            {
                "id": "a-enforced",
                "source": "docs/a.md",
                "section": "## Alpha",
                "occurrence": 1,
                "quote": "never do the forbidden thing here",
                "class": "enforced",
                "gate": "scripts/s.py:plan-step-order",
            },
            {
                "id": "a-checkable",
                "source": "docs/a.md",
                "section": "### Beta",
                "quote": "always do the required thing here",
                "class": "checkable",
                "decision": "not-gated",
                "reason": "no recorded failure",
            },
            {
                "id": "a-judgment",
                "source": "docs/a.md",
                "section": "## Alpha",
                "occurrence": 2,
                "quote": "the unique sentence about gamma behavior",
                "class": "judgment",
                "reason": "needs a reader",
            },
        ],
        "no_rules": [{"source": "docs/a.md", "section": "## Empty"}],
    }


def rows(inventory: dict[str, object]) -> list[dict[str, object]]:
    """Return the rules list of an inventory built by valid().

    Args:
        inventory: The inventory.

    Returns:
        The rows, as the mutable list inside the inventory.
    """
    found = inventory["rules"]
    assert isinstance(found, list)
    return found


def has_problem(found: list[str], *fragments: str) -> bool:
    """Say whether one problem line holds every fragment.

    Args:
        found: The problems.
        *fragments: Text one problem must contain.

    Returns:
        True when some problem holds all fragments.
    """
    return any(all(fragment in line for fragment in fragments) for line in found)


class TestValid:
    def test_one_row_of_each_class_is_clean(self, checker: ModuleType, root: Path) -> None:
        assert checker.problems(valid(), root) == []

    def test_an_issue_number_is_evidence_without_a_file_lookup(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1].update({"decision": "owner", "evidence": "#65"})
        assert checker.problems(inventory, root) == []

    def test_an_evidence_path_that_exists_is_accepted(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1].update({"decision": "owner", "evidence": "notes.md"})
        assert checker.problems(inventory, root) == []

    def test_a_gate_test_is_found_by_path_and_name(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_x.py::test_it_fails_on_a_violation"
        assert checker.problems(inventory, root) == []

    def test_a_gate_script_needs_no_rule_name(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "scripts/s.py"
        assert checker.problems(inventory, root) == []

    def test_an_empty_section_names_text_before_the_first_heading(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory).append(
            {
                "id": "a-intro",
                "source": "docs/a.md",
                "section": "",
                "quote": "Intro text before any heading",
                "class": "judgment",
                "reason": "needs a reader",
            }
        )
        assert checker.problems(inventory, root) == []

    def test_the_text_before_the_first_heading_needs_no_entry(self, checker: ModuleType, root: Path) -> None:
        # valid() has no row for the intro, and the coverage check does not ask for one.
        assert not has_problem(checker.problems(valid(), root), "intro")


class TestRowChecks:
    def test_missing_source_file(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["source"] = "docs/gone.md"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "docs/gone.md")

    def test_quote_not_in_source(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["quote"] = "a sentence the source never holds"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "quote")

    def test_quote_under_twenty_characters(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["quote"] = "forbidden thing"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "20")

    def test_quote_that_occurs_twice(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["quote"] = "The alpha rule says never do the forbidden thing here.\nA second alpha sentence"
        (root / "docs" / "a.md").write_text(SOURCE + "\n" + SOURCE.split("## Alpha")[1].split("### Beta")[0])
        assert has_problem(checker.problems(inventory, root), "a-enforced", "once")

    def test_quote_under_another_section(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["section"] = "### Beta"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "under")

    def test_a_quote_that_runs_across_a_heading_into_the_next_section(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["quote"] = "different requirement.\n\n### Beta\n\nThe beta rule says always"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "runs")

    def test_section_that_is_not_a_heading(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["section"] = "## Nowhere"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "## Nowhere")

    def test_a_heading_in_a_code_fence_is_not_a_section(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["section"] = "## Not A Heading"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "## Not A Heading")

    def test_repeated_heading_with_no_occurrence(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[2]["occurrence"]
        assert has_problem(checker.problems(inventory, root), "a-judgment", "occurrence")

    def test_occurrence_past_the_last_repeat(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[2]["occurrence"] = 3
        assert has_problem(checker.problems(inventory, root), "a-judgment", "occurrence")

    def test_class_outside_the_three(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["class"] = "mandatory"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "class")

    def test_repeated_id(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1]["id"] = "a-enforced"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "repeated")

    def test_id_that_is_not_kebab_case(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1]["id"] = "A_checkable"
        assert has_problem(checker.problems(inventory, root), "A_checkable", "kebab")

    def test_row_with_a_missing_key(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[0]["quote"]
        assert has_problem(checker.problems(inventory, root), "a-enforced", "quote")


class TestGates:
    def test_enforced_row_with_no_gate(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[0]["gate"]
        assert has_problem(checker.problems(inventory, root), "a-enforced", "gate")

    def test_gate_script_that_does_not_exist(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "scripts/gone.py:plan-step-order"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "scripts/gone.py")

    def test_gate_rule_name_that_is_not_in_the_script(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "scripts/s.py:no-such-rule"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "no-such-rule")

    def test_gate_test_file_that_does_not_exist(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_gone.py::test_it"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "tests/test_gone.py")

    def test_gate_test_name_that_is_not_in_the_file(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_x.py::test_not_there"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "test_not_there")

    def test_gate_test_name_that_is_a_prefix_of_a_real_test(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_x.py::test_it"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "test_it")

    def test_gate_test_name_that_appears_only_in_a_comment(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_x.py::test_ghost"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "test_ghost")

    def test_gate_test_in_a_class_is_found(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_x.py::TestGroup::test_member"
        assert checker.problems(inventory, root) == []

    def test_gate_class_that_does_not_exist(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "tests/test_x.py::TestOther::test_member"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "TestOther")

    def test_gate_rule_name_that_is_a_prefix_of_a_real_rule(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[0]["gate"] = "scripts/s.py:plan-step"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "plan-step")


class TestDecisions:
    def test_checkable_row_with_no_decision(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[1]["decision"]
        assert has_problem(checker.problems(inventory, root), "a-checkable", "decision")

    def test_decision_outside_the_two_values(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1]["decision"] = "later"
        assert has_problem(checker.problems(inventory, root), "a-checkable", "decision")

    def test_checkable_row_with_no_reason(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[1]["reason"]
        assert has_problem(checker.problems(inventory, root), "a-checkable", "reason")

    def test_judgment_row_with_no_reason(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[2]["reason"]
        assert has_problem(checker.problems(inventory, root), "a-judgment", "reason")

    def test_owner_row_with_no_evidence(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1]["decision"] = "owner"
        assert has_problem(checker.problems(inventory, root), "a-checkable", "evidence")

    def test_evidence_path_that_does_not_exist(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        rows(inventory)[1].update({"decision": "owner", "evidence": ".ai-sessions/gone.md"})
        assert has_problem(checker.problems(inventory, root), "a-checkable", ".ai-sessions/gone.md")


class TestCoverage:
    def test_a_section_with_no_row_and_no_entry_names_the_file_and_the_heading(
        self, checker: ModuleType, root: Path
    ) -> None:
        inventory = valid()
        inventory["no_rules"] = []
        assert has_problem(checker.problems(inventory, root), "docs/a.md", "## Empty")

    def test_a_third_level_section_is_covered_too(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[1]
        assert has_problem(checker.problems(inventory, root), "docs/a.md", "### Beta")

    def test_a_repeated_heading_is_covered_per_occurrence(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[2]
        assert has_problem(checker.problems(inventory, root), "docs/a.md", "## Alpha", "2")

    def test_a_heading_inside_a_code_fence_is_not_read(self, checker: ModuleType, root: Path) -> None:
        assert not has_problem(checker.problems(valid(), root), "Not A Heading")

    def test_a_no_rules_entry_for_a_section_with_a_row_is_a_problem(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        no_rules = inventory["no_rules"]
        assert isinstance(no_rules, list)
        no_rules.append({"source": "docs/a.md", "section": "### Beta"})
        assert has_problem(checker.problems(inventory, root), "### Beta", "row")

    def test_a_no_rules_entry_for_a_section_that_is_not_a_heading(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        no_rules = inventory["no_rules"]
        assert isinstance(no_rules, list)
        no_rules.append({"source": "docs/a.md", "section": "## Nowhere"})
        assert has_problem(checker.problems(inventory, root), "## Nowhere")

    def test_a_repeated_heading_in_no_rules_needs_its_occurrence(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        del rows(inventory)[2]
        inventory["no_rules"] = [
            {"source": "docs/a.md", "section": "## Empty"},
            {"source": "docs/a.md", "section": "## Alpha"},
        ]
        assert has_problem(checker.problems(inventory, root), "## Alpha", "occurrence")


class TestSourceLists:
    def test_a_row_whose_source_is_in_neither_list(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        inventory["sources"] = []
        assert has_problem(checker.problems(inventory, root), "a-enforced", "docs/a.md", "sources")

    def test_a_pending_source_gets_every_row_check(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        inventory["sources"] = []
        inventory["pending_sources"] = ["docs/a.md"]
        rows(inventory)[0]["quote"] = "a sentence the source never holds"
        assert has_problem(checker.problems(inventory, root), "a-enforced", "quote")

    def test_a_pending_source_gets_no_coverage_check(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        inventory["sources"] = []
        inventory["pending_sources"] = ["docs/a.md"]
        inventory["no_rules"] = []
        del rows(inventory)[1]
        assert checker.problems(inventory, root) == []

    def test_a_file_in_both_lists(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        inventory["pending_sources"] = ["docs/a.md"]
        assert has_problem(checker.problems(inventory, root), "docs/a.md", "both")

    def test_a_listed_source_that_does_not_exist(self, checker: ModuleType, root: Path) -> None:
        inventory = valid()
        inventory["sources"] = ["docs/a.md", "docs/gone.md"]
        assert has_problem(checker.problems(inventory, root), "docs/gone.md")


def test_the_real_inventory_has_no_problem(checker: ModuleType) -> None:
    inventory = json.loads(INVENTORY_JSON.read_text())
    assert checker.problems(inventory, REPO_ROOT) == []


def test_the_real_inventory_has_rows_of_every_covered_group() -> None:
    inventory = json.loads(INVENTORY_JSON.read_text())
    covered = set(inventory["sources"])
    assert "bpe/agents/step-executor.md" in covered
    assert "bpe/hooks/install-check.md" in covered
    assert "bpe/templates/goal.md.tmpl" in covered
    assert {row["source"] for row in inventory["rules"]} >= covered


COVERED_GLOBS = (
    "bpe/skills/*/SKILL.md",
    "bpe/references/*.md",
    "bpe/agents/*.md",
    "bpe/templates/*",
    "bpe/hooks/*.md",
)


def test_the_sources_are_every_skill_reference_agent_template_and_hook_doc() -> None:
    inventory = json.loads(INVENTORY_JSON.read_text())
    found = sorted(
        path.relative_to(REPO_ROOT).as_posix()
        for pattern in COVERED_GLOBS
        for path in REPO_ROOT.glob(pattern)
        if path.is_file()
    )
    assert sorted(inventory["sources"]) == found
    assert inventory["pending_sources"] == []


GATE_CASES: dict[str, Callable[[dict[str, str]], bool]] = {
    "the report gate": lambda row: row["gate"] == "bpe/scripts/validate-report.py",
    "the recorded test run": lambda row: (
        row["gate"] == "bpe/scripts/validate-report.py" and "run-tests" in row["quote"]
    ),
    "the findings gate": lambda row: row["gate"] == "bpe/scripts/validate-findings.py:--batch",
    "the decision ids": lambda row: row["gate"] == "bpe/scripts/check-artifacts.py:decision-uncited",
    "the stale install warning": lambda row: row["gate"].startswith("tests/test_install_check.py::"),
}

# The ids of the rows that are each gate's own, taken from the inventory: dropping them from the real inventory must
# fail that gate's case, so a predicate that matches a looser set of rows (a prefix, another script) fails this test.
GATE_OWN_ROWS: dict[str, frozenset[str]] = {
    "the report gate": frozenset(
        {
            "g-intro-run-tests-validate-report",
            "se-failure-template",
            "se-finalize-tests-line",
            "se-fix-tests-line",
            "se-implement-known-defects",
            "se-implement-tests-line",
            "se-ready-reads-none",
            "se-run-tests-only",
            "sep-ev-tests",
            "sep-fail-action",
            "sep-fail-failure",
            "sep-fail-mode",
            "sep-fail-step",
            "sep-fin-2-run-tests",
            "sep-fp-4-run-tests",
            "sep-fr-applied",
            "sep-fr-blockers",
            "sep-fr-deferred",
            "sep-fr-delta",
            "sep-fr-evidence",
            "sep-fr-findings",
            "sep-fr-iter",
            "sep-fr-kd",
            "sep-fr-kd-not-ready",
            "sep-fr-mode",
            "sep-fr-ready",
            "sep-fr-reproduced",
            "sep-fr-selfcheck",
            "sep-fr-selfcheck-form",
            "sep-fr-sites",
            "sep-fr-step",
            "sep-fr-tests",
            "sep-fr-tests-form",
            "sep-fr-tree",
            "sep-fz-batch",
            "sep-fz-blockers",
            "sep-fz-commit",
            "sep-fz-files",
            "sep-fz-info",
            "sep-fz-lessons",
            "sep-fz-mode",
            "sep-fz-push",
            "sep-fz-status",
            "sep-fz-step",
            "sep-fz-tests",
            "sep-fz-tests-form",
            "sep-fz-todo",
            "sep-hi-orch-absent",
            "sep-hi-orch-other",
            "sep-hi-ready-none",
            "sep-hi-test-cmd-run-tests",
            "sep-ip-5-run-tests",
            "sep-ir-batch",
            "sep-ir-blockers",
            "sep-ir-files",
            "sep-ir-kd",
            "sep-ir-kd-not-ready",
            "sep-ir-mode",
            "sep-ir-ready",
            "sep-ir-selfcheck",
            "sep-ir-selfcheck-form",
            "sep-ir-step",
            "sep-ir-tests",
            "sep-ir-tests-form",
            "sep-ir-todo",
            "sep-ir-tree",
            "sep-rs-every-field",
            "sep-sc-linters-failure",
            "sep-sc-report-form",
            "sep-sc-script-refuses",
        }
    ),
    "the recorded test run": frozenset(
        {
            "g-intro-run-tests-validate-report",
            "se-finalize-tests-line",
            "se-fix-tests-line",
            "se-implement-tests-line",
            "se-run-tests-only",
            "sep-fin-2-run-tests",
            "sep-fp-4-run-tests",
            "sep-ip-5-run-tests",
        }
    ),
    "the findings gate": frozenset(
        {
            "fv-validate-batch-sweep",
            "v-batch-input",
            "v-validate-before-return",
            "vp-flow-exit4-untied",
            "vp-fs-exit4",
            "vp-pc-validate-batch",
            "vp-pt5-exit4",
        }
    ),
    "the decision ids": frozenset(
        {
            "ar-s4-keep-tag",
            "b-sv-keep-tag",
            "b-sv-supersedes",
            "b-sv-withdraws",
            "gi-plan-keep-tag",
            "p-ar-7-keep-tag",
            "p-ar-7-withdraws",
            "rf-rm-5-keep-tag",
            "rf-rm-5-withdraws",
            "sm-df-drop-fails",
            "sm-df-rule-uncited",
        }
    ),
    "the stale install warning": frozenset(
        {
            "ich-additional-context",
            "ich-bad-stdin",
            "ich-bad-version",
            "ich-cache-layout",
            "ich-equal-or-older",
            "ich-install-location",
            "ich-integer-tuples",
            "ich-no-checkout",
            "ich-no-marketplace-entry",
            "ich-not-a-bpe-session",
            "ich-one-json-object",
            "ich-only-in-bpe-repo",
            "ich-only-when-newer",
            "ich-plugin-dir-session",
            "ich-session-start",
            "ich-size-guard",
            "ich-source-path",
            "ich-system-message",
            "ich-two-versions",
            "ich-warns-when-newer",
        }
    ),
}


def enforced_rows(rules: list[dict[str, str]]) -> list[dict[str, str]]:
    return [row for row in rules if row["class"] == "enforced"]


@pytest.mark.parametrize("gate", list(GATE_CASES))
def test_each_gate_the_release_built_has_an_enforced_row(gate: str) -> None:
    inventory = json.loads(INVENTORY_JSON.read_text())
    assert any(GATE_CASES[gate](row) for row in enforced_rows(inventory["rules"])), gate


@pytest.mark.parametrize("gate", list(GATE_CASES))
def test_dropping_a_gates_own_rows_fails_its_case(gate: str) -> None:
    inventory = json.loads(INVENTORY_JSON.read_text())
    own = GATE_OWN_ROWS[gate]
    rows = enforced_rows(inventory["rules"])
    assert own <= {row["id"] for row in rows}, gate
    left = [row for row in rows if row["id"] not in own]
    assert [row["id"] for row in left if GATE_CASES[gate](row)] == [], gate


def small_inventory() -> dict[str, object]:
    """Build a two-file inventory for the renderer, with a pipe in one quote.

    Returns:
        The inventory object.
    """
    return {
        "sources": ["docs/b.md", "docs/a.md"],
        "pending_sources": [],
        "rules": [
            {
                "id": "a-one",
                "source": "docs/a.md",
                "section": "## Alpha",
                "quote": "never use a | pipe in a cell",
                "class": "enforced",
                "gate": "scripts/s.py:rule",
            },
            {
                "id": "b-one",
                "source": "docs/b.md",
                "section": "",
                "quote": "an intro quote long enough",
                "class": "checkable",
                "decision": "not-gated",
                "reason": "no recorded failure",
            },
            {
                "id": "b-two",
                "source": "docs/b.md",
                "section": "### Deep",
                "occurrence": 2,
                "quote": "a judgment quote long enough",
                "class": "judgment",
                "reason": "needs a reader",
            },
        ],
        "no_rules": [{"source": "docs/b.md", "section": "## Quiet"}],
    }


class TestRenderer:
    def test_the_committed_view_is_byte_identical_to_the_renderer_output(self, renderer: ModuleType) -> None:
        inventory = json.loads(INVENTORY_JSON.read_text())
        assert renderer.render(inventory) == INVENTORY_MD.read_text()

    def test_one_source_heading_per_file_in_sources_order(self, renderer: ModuleType) -> None:
        text = renderer.render(small_inventory())
        headings = [line for line in text.splitlines() if line.startswith("## ")]
        assert headings == ["## docs/b.md", "## docs/a.md"]

    def test_one_table_row_per_rule_with_the_five_columns(self, renderer: ModuleType) -> None:
        text = renderer.render(small_inventory())
        assert "| Id | Section | Class | Gate or Decision | Quote |" in text
        table_rows = [line for line in text.splitlines() if line.startswith("| a-one") or line.startswith("| b-")]
        assert len(table_rows) == 3
        assert "enforced" in text
        assert "scripts/s.py:rule" in text
        assert "not-gated" in text
        assert "no recorded failure" in text

    def test_a_pipe_in_a_quote_is_escaped(self, renderer: ModuleType) -> None:
        text = renderer.render(small_inventory())
        assert "never use a \\| pipe in a cell" in text

    def test_the_no_rules_sections_are_listed_under_their_file(self, renderer: ModuleType) -> None:
        text = renderer.render(small_inventory())
        before_a = text.split("## docs/a.md")[0]
        assert "## Quiet" in before_a
        assert "## Quiet" not in text.split("## docs/a.md")[1]

    def test_a_pending_source_renders_after_the_sources(self, renderer: ModuleType) -> None:
        inventory = small_inventory()
        inventory["sources"] = ["docs/b.md"]
        inventory["pending_sources"] = ["docs/a.md"]
        headings = [line for line in renderer.render(inventory).splitlines() if line.startswith("## ")]
        assert headings == ["## docs/b.md", "## docs/a.md"]

    def test_owner_prints_nothing_to_settle_when_no_row_is_owner(self, renderer: ModuleType) -> None:
        assert renderer.owner_list(small_inventory()) == "Needs you: nothing.\n"

    def test_owner_prints_one_numbered_item_per_owner_row(self, renderer: ModuleType) -> None:
        inventory = small_inventory()
        extra = copy.deepcopy(rows(inventory)[1])
        extra.update(
            {
                "id": "b-owner",
                "quote": "an owner quote that is long enough",
                "decision": "owner",
                "reason": "a script could decide it and a run broke it",
                "evidence": "#65",
            }
        )
        rows(inventory).append(extra)
        lines = renderer.owner_list(inventory).splitlines()
        assert lines[0] == "Needs you:"
        assert lines[1] == "1. decision  docs/b.md"
        assert "an owner quote that is long enough" in lines[2]
        assert "a script could decide it and a run broke it" in lines[3]
        assert "#65" in lines[4]
        assert len(lines) == 5

    def test_a_newline_in_the_reason_or_evidence_keeps_the_four_line_shape(self, renderer: ModuleType) -> None:
        inventory = small_inventory()
        extra = copy.deepcopy(rows(inventory)[1])
        extra.update(
            {
                "id": "b-owner",
                "quote": "an owner quote that is long enough",
                "decision": "owner",
                "reason": "a reason\nover two lines",
                "evidence": "notes\nover two lines",
            }
        )
        rows(inventory).append(extra)
        assert len(renderer.owner_list(inventory).splitlines()) == 5

    def test_the_command_writes_the_output_file(self, tmp_path: Path) -> None:
        target = tmp_path / "view.md"
        done = subprocess.run(
            [sys.executable, str(RULES_DIR / "render_inventory.py"), "--output", str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stderr
        assert target.read_text() == INVENTORY_MD.read_text()

    def test_the_command_prints_to_stdout_by_default(self) -> None:
        done = subprocess.run(
            [sys.executable, str(RULES_DIR / "render_inventory.py")], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr
        assert done.stdout == INVENTORY_MD.read_text()

    def test_the_owner_flag_prints_the_list(self) -> None:
        done = subprocess.run(
            [sys.executable, str(RULES_DIR / "render_inventory.py"), "--owner"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stderr
        assert done.stdout.startswith("Needs you:")
