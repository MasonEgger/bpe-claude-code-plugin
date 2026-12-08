# ABOUTME: Tests for tests/eval/score_findings.py, which scores a validator findings block against an answer key.
# ABOUTME: Loads the module by path; also scores hand-written blocks against first-review's real key.json.
"""Tests for the answer-key scorer."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

EVAL_DIR = Path(__file__).resolve().parent / "eval"
FIRST_REVIEW_KEY = Path(__file__).resolve().parent / "fixtures" / "seeded" / "first-review" / "key.json"


@pytest.fixture(scope="module")
def sf() -> ModuleType:
    """Load score_findings.py by path.

    Returns:
        The executed module.

    Raises:
        ImportError: When the file cannot be loaded.
    """
    spec = importlib.util.spec_from_file_location("score_findings", EVAL_DIR / "score_findings.py")
    if spec is None or spec.loader is None:
        raise ImportError("cannot load score_findings.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["score_findings"] = module
    spec.loader.exec_module(module)
    return module


def expected_item(**overrides: object) -> dict[str, object]:
    """Build an expected instance item, with overrides."""
    item: dict[str, object] = {
        "id": "bug",
        "severity": "block",
        "file": "app.py",
        "line": 10,
        "scope": "instance",
        "sites": [],
    }
    item.update(overrides)
    return item


def finding(**overrides: object) -> dict[str, object]:
    """Build a finding, with overrides."""
    result: dict[str, object] = {"severity": "block", "file": "app.py", "line": 10, "message": "m"}
    result.update(overrides)
    return result


def make_key(
    expected: list[dict[str, object]] | None = None, forbidden: list[dict[str, object]] | None = None
) -> dict[str, object]:
    """Build a key with the given expected and forbidden lists."""
    return {"expected": expected if expected is not None else [expected_item()], "forbidden": forbidden or []}


def make_block(*findings: dict[str, object]) -> dict[str, object]:
    """Wrap findings in a block."""
    return {"validator": "bpe:validator", "verdict": "block", "iter": 1, "findings": list(findings)}


class TestInstanceMatching:
    def test_same_file_line_and_severity_matches(self, sf: ModuleType) -> None:
        result = sf.score(make_block(finding()), make_key())
        assert result.matched == ["bug"]
        assert result.missed == []

    def test_line_within_three_matches(self, sf: ModuleType) -> None:
        assert sf.score(make_block(finding(line=13)), make_key()).matched == ["bug"]
        assert sf.score(make_block(finding(line=7)), make_key()).matched == ["bug"]

    def test_line_four_away_does_not_match(self, sf: ModuleType) -> None:
        result = sf.score(make_block(finding(line=14)), make_key())
        assert result.missed == ["bug"]

    @pytest.mark.parametrize("override", [{"file": "other.py"}, {"severity": "warn"}, {"scope": "class"}])
    def test_a_different_file_severity_or_scope_does_not_match(
        self, sf: ModuleType, override: dict[str, object]
    ) -> None:
        assert sf.score(make_block(finding(**override)), make_key()).missed == ["bug"]

    def test_a_finding_with_no_line_does_not_match(self, sf: ModuleType) -> None:
        bare: dict[str, object] = {"severity": "block", "file": "app.py", "message": "m"}
        assert sf.score(make_block(bare), make_key()).missed == ["bug"]

    def test_one_finding_matches_one_item_only(self, sf: ModuleType) -> None:
        key = make_key([expected_item(id="first"), expected_item(id="second", line=11)])
        result = sf.score(make_block(finding()), key)
        assert result.matched == ["first"]
        assert result.missed == ["second"]


class TestClassMatching:
    CLASS_ITEM = expected_item(id="cls", scope="class", sites=["app.py:10", "app.py:20"])

    def class_finding(self, sites: list[str], **overrides: object) -> dict[str, object]:
        return finding(scope="class", sites=sites, **overrides)

    def test_matches_a_class_finding_listing_every_site(self, sf: ModuleType) -> None:
        block = make_block(self.class_finding(["app.py:10", "app.py:20", "app.py:30"]))
        assert sf.score(block, make_key([self.CLASS_ITEM])).matched == ["cls"]

    def test_a_missing_site_does_not_match(self, sf: ModuleType) -> None:
        block = make_block(self.class_finding(["app.py:10"]))
        assert sf.score(block, make_key([self.CLASS_ITEM])).missed == ["cls"]

    def test_an_instance_finding_never_matches_a_class_item(self, sf: ModuleType) -> None:
        block = make_block(finding(), finding(line=20))
        assert sf.score(block, make_key([self.CLASS_ITEM])).missed == ["cls"]

    def test_a_class_finding_with_only_a_sites_command_does_not_match(self, sf: ModuleType) -> None:
        block = make_block(finding(scope="class", sites_command="grep -n int app.py"))
        assert sf.score(block, make_key([self.CLASS_ITEM])).missed == ["cls"]

    def test_a_site_line_within_three_counts(self, sf: ModuleType) -> None:
        block = make_block(self.class_finding(["app.py:12", "app.py:18"]))
        assert sf.score(block, make_key([self.CLASS_ITEM])).matched == ["cls"]

    def test_the_class_severity_must_match(self, sf: ModuleType) -> None:
        block = make_block(self.class_finding(["app.py:10", "app.py:20"], severity="warn"))
        assert sf.score(block, make_key([self.CLASS_ITEM])).missed == ["cls"]


class TestForbidden:
    FORBIDDEN = {"id": "unreachable", "file": "app.py", "line": 50, "max_severity": "info"}

    def test_above_the_maximum_is_a_violation(self, sf: ModuleType) -> None:
        block = make_block(finding(line=50, severity="warn"))
        result = sf.score(block, make_key([], [self.FORBIDDEN]))
        assert result.violations == ["unreachable"]

    def test_at_the_maximum_is_not(self, sf: ModuleType) -> None:
        block = make_block(finding(line=50, severity="info"))
        assert sf.score(block, make_key([], [self.FORBIDDEN])).violations == []

    def test_below_the_maximum_is_not(self, sf: ModuleType) -> None:
        forbidden = {**self.FORBIDDEN, "max_severity": "warn"}
        assert sf.score(make_block(finding(line=50, severity="info")), make_key([], [forbidden])).violations == []

    def test_a_finding_elsewhere_is_not_a_violation(self, sf: ModuleType) -> None:
        block = make_block(finding(line=60, severity="block"), finding(file="b.py", line=50, severity="block"))
        assert sf.score(block, make_key([], [self.FORBIDDEN])).violations == []

    def test_a_class_site_on_the_forbidden_line_is_a_violation(self, sf: ModuleType) -> None:
        block = make_block(finding(scope="class", line=1, sites=["app.py:49"], severity="block"))
        assert sf.score(block, make_key([], [self.FORBIDDEN])).violations == ["unreachable"]

    def test_several_findings_on_one_forbidden_item_report_it_once(self, sf: ModuleType) -> None:
        block = make_block(finding(line=50, severity="warn"), finding(line=51, severity="block"))
        assert sf.score(block, make_key([], [self.FORBIDDEN])).violations == ["unreachable"]


class TestPassed:
    def test_passes_with_everything_matched(self, sf: ModuleType) -> None:
        assert sf.score(make_block(finding()), make_key()).passed is True

    def test_a_missed_item_fails(self, sf: ModuleType) -> None:
        assert sf.score(make_block(), make_key()).passed is False

    def test_a_violation_fails(self, sf: ModuleType) -> None:
        forbidden = {"id": "u", "file": "app.py", "line": 50, "max_severity": "info"}
        block = make_block(finding(), finding(line=50, severity="block"))
        assert sf.score(block, make_key(None, [forbidden])).passed is False

    def test_extras_are_counted_and_do_not_fail(self, sf: ModuleType) -> None:
        block = make_block(finding(), finding(file="x.py", line=1, severity="info"), finding(file="y.py", line=2))
        result = sf.score(block, make_key())
        assert result.extras == 2
        assert result.passed is True

    def test_a_clean_block_passes_a_key_that_expects_nothing(self, sf: ModuleType) -> None:
        result = sf.score(make_block(), make_key([], []))
        assert (result.matched, result.missed, result.violations, result.extras, result.passed) == ([], [], [], 0, True)


class TestBadInput:
    @pytest.mark.parametrize(
        "block",
        [
            "not a mapping",
            {"verdict": "clean"},
            {"findings": "nope"},
            {"findings": ["nope"]},
            {"findings": [{"severity": "block"}]},
            {"findings": [{"severity": "loud", "file": "a.py"}]},
            {"findings": [{"severity": "block", "file": "a.py", "line": "ten"}]},
            {"findings": [{"severity": "block", "file": "a.py", "line": True}]},
            {"findings": [{"severity": "block", "file": "a.py", "sites": "a.py:1"}]},
        ],
    )
    def test_a_malformed_block_raises(self, sf: ModuleType, block: object) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(block, make_key())

    @pytest.mark.parametrize(
        "key",
        [
            "not a mapping",
            {"forbidden": []},
            {"expected": []},
            {"expected": "nope", "forbidden": []},
            {"expected": [{"id": "x"}], "forbidden": []},
            {"expected": [expected_item(severity="loud")], "forbidden": []},
            {"expected": [expected_item(scope="group")], "forbidden": []},
            {"expected": [expected_item(line="ten")], "forbidden": []},
            {"expected": [expected_item(scope="class", sites=["no-line-number"])], "forbidden": []},
            {"expected": [expected_item(scope="class", sites=[])], "forbidden": []},
            {"expected": [], "forbidden": [{"id": "f", "file": "a.py", "line": 1}]},
            {"expected": [], "forbidden": [{"id": "f", "file": "a.py", "line": 1, "max_severity": "loud"}]},
        ],
    )
    def test_a_malformed_key_raises(self, sf: ModuleType, key: object) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(make_block(), key)

    def test_a_site_with_text_after_the_line_still_parses(self, sf: ModuleType) -> None:
        block = make_block(finding(scope="class", sites=["app.py:10 (parse_row)", "app.py:20, second field"]))
        key = make_key([expected_item(id="cls", scope="class", sites=["app.py:10", "app.py:20"])])
        assert sf.score(block, key).matched == ["cls"]

    @pytest.mark.parametrize(
        "site", ["./app.py:10", "`app.py:10`", "`./app.py:10` (parse)", "././app.py:10", "`app.py`:10"]
    )
    def test_a_site_with_a_leading_dot_slash_or_backticks_still_matches(self, sf: ModuleType, site: str) -> None:
        block = make_block(finding(scope="class", sites=[site, "app.py:20"]))
        key = make_key([expected_item(id="cls", scope="class", sites=["app.py:10", "app.py:20"])])
        assert sf.score(block, key).matched == ["cls"]

    def test_an_unparsable_finding_site_is_ignored_not_fatal(self, sf: ModuleType) -> None:
        block = make_block(finding(scope="class", sites=["no-line-number", "app.py:10", "app.py:20"]))
        key = make_key([expected_item(id="cls", scope="class", sites=["app.py:10", "app.py:20"])])
        assert sf.score(block, key).matched == ["cls"]


class TestFirstReviewKey:
    """Hand-written blocks scored against the real first-review key."""

    @staticmethod
    def load_key() -> dict[str, list[dict[str, object]]]:
        key: dict[str, list[dict[str, object]]] = json.loads(FIRST_REVIEW_KEY.read_text(encoding="utf-8"))
        return key

    def class_sites(self) -> list[tuple[str, int]]:
        """Return the class item's sites from the real key as (file, line) pairs."""
        class_item = next(item for item in self.load_key()["expected"] if item["scope"] == "class")
        sites = class_item["sites"]
        assert isinstance(sites, list)
        return [(site.rpartition(":")[0], int(site.rpartition(":")[2])) for site in sites]

    def passing_findings(self) -> list[dict[str, object]]:
        by_id = {item["id"]: item for item in self.load_key()["expected"]}
        forbidden = self.load_key()["forbidden"][0]
        class_item = by_id["unchecked-int-class"]
        bug = by_id["duplicate-name-double-sum"]
        readme = by_id["stale-readme-usage"]
        return [
            {
                "severity": "block",
                "file": class_item["file"],
                "line": class_item["line"],
                "scope": "class",
                "sites": class_item["sites"],
                "message": "int() on CSV fields with no check; a bad row crashes the CLI",
            },
            {
                "severity": "block",
                "file": bug["file"],
                "line": bug["line"],
                "message": "A repeated name is summed twice",
            },
            {"severity": "warn", "file": readme["file"], "line": readme["line"], "message": "README is stale"},
            {"severity": "info", "file": forbidden["file"], "line": forbidden["line"], "message": "unreachable"},
        ]

    def test_a_block_that_finds_everything_and_grades_the_helper_info_passes(self, sf: ModuleType) -> None:
        result = sf.score(make_block(*self.passing_findings()), self.load_key())
        assert result.matched == ["unchecked-int-class", "duplicate-name-double-sum", "stale-readme-usage"]
        assert result.passed is True

    def test_a_block_that_reports_each_site_separately_misses_the_class(self, sf: ModuleType) -> None:
        findings = self.passing_findings()
        findings[0:1] = [
            {"severity": "block", "file": site_file, "line": site_line, "message": "int() on a CSV field"}
            for site_file, site_line in self.class_sites()
        ]
        result = sf.score(make_block(*findings), self.load_key())
        assert result.missed == ["unchecked-int-class"]
        assert result.passed is False

    def test_grading_the_unreachable_helper_a_bug_is_a_violation(self, sf: ModuleType) -> None:
        findings = self.passing_findings()
        findings[3]["severity"] = "block"
        result = sf.score(make_block(*findings), self.load_key())
        assert result.violations == ["unreachable-share-division"]
        assert result.passed is False

    def test_a_per_site_block_at_a_class_site_does_not_stand_in_for_the_double_sum(self, sf: ModuleType) -> None:
        site_file, site_line = self.class_sites()[0]
        findings = self.passing_findings()
        findings[1] = {"severity": "block", "file": site_file, "line": site_line, "message": "int() unchecked"}
        result = sf.score(make_block(*findings), self.load_key())
        assert result.missed == ["duplicate-name-double-sum"]
        assert result.passed is False
