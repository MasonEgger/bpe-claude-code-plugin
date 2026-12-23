# ABOUTME: Tests for tests/eval/score_findings.py, which scores a validator findings block against an answer key.
# ABOUTME: Loads the module by path; also scores hand-written blocks against first-review's real key.json.
"""Tests for the answer-key scorer."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import ClassVar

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


class TestOwnerReason:
    LARGE = expected_item(id="large", severity="info", owner_reason="pre-existing-large")
    SMALL = expected_item(id="small", severity="warn", line=30)

    def test_an_info_item_with_an_owner_reason_matches_that_severity_and_reason(self, sf: ModuleType) -> None:
        block = make_block(finding(severity="info", owner_reason="pre-existing-large"))
        result = sf.score(block, make_key([self.LARGE]))
        assert (result.matched, result.passed) == (["large"], True)

    @pytest.mark.parametrize("override", [{"owner_reason": "decision"}, {"owner_reason": None}, {"severity": "warn"}])
    def test_another_reason_no_reason_or_a_warn_does_not_match_it(
        self, sf: ModuleType, override: dict[str, object]
    ) -> None:
        graded = {"severity": "info", "owner_reason": "pre-existing-large", **override}
        result = sf.score(make_block(finding(**graded)), make_key([self.LARGE]))
        assert (result.missed, result.passed) == (["large"], False)

    @pytest.mark.parametrize(
        "item",
        [
            expected_item(severity="warn", owner_reason="decision"),
            expected_item(severity="info", owner_reason="whatever"),
            expected_item(severity="info"),
        ],
        ids=["on-a-warn", "unknown-value", "info-without-one"],
    )
    def test_a_key_with_a_malformed_owner_reason_is_rejected(self, sf: ModuleType, item: dict[str, object]) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(make_block(), make_key([item]))

    @pytest.mark.parametrize("reason", ["pre-existing-large", "decision", "environment", None])
    def test_a_warn_item_matched_only_by_an_info_finding_is_not_good(self, sf: ModuleType, reason: str | None) -> None:
        # Grading a defect that is worth fixing as an owner item is the failure the fix-now fixture measures.
        graded: dict[str, object] = {"severity": "info", "line": 30}
        if reason:
            graded["owner_reason"] = reason
        result = sf.score(make_block(finding(**graded)), make_key([self.SMALL]))
        assert (result.missed, result.passed) == (["small"], False)

    def test_a_warn_or_block_matches_a_warn_item_whatever_it_carries(self, sf: ModuleType) -> None:
        assert sf.score(make_block(finding(severity="warn", line=30)), make_key([self.SMALL])).passed is True

    def test_a_min_severity_item_takes_that_severity_or_above_and_never_an_info(self, sf: ModuleType) -> None:
        key = make_key([expected_item(severity="warn", min_severity="warn")])
        assert sf.score(make_block(finding(severity="block")), key).passed is True
        assert sf.score(make_block(finding(severity="warn")), key).passed is True
        assert sf.score(make_block(finding(severity="info", owner_reason="decision")), key).passed is False

    def test_an_item_without_min_severity_still_needs_the_exact_severity(self, sf: ModuleType) -> None:
        assert sf.score(make_block(finding(severity="block")), make_key([expected_item(severity="warn")])).missed == [
            "bug"
        ]

    @pytest.mark.parametrize(
        "item",
        [
            expected_item(severity="block", min_severity="warn"),
            expected_item(severity="warn", min_severity="block"),
            expected_item(severity="info", min_severity="warn", owner_reason="decision"),
        ],
        ids=["lower-than-severity", "higher-than-severity", "on-an-info-item"],
    )
    def test_a_min_severity_that_differs_from_the_severity_or_sits_on_info_is_a_malformed_key(
        self, sf: ModuleType, item: dict[str, object]
    ) -> None:
        with pytest.raises(sf.ScoreError, match="min_severity"):
            sf.score(make_block(), make_key([item]))

    @pytest.mark.parametrize("severity", ["warn", "block"])
    def test_a_min_severity_equal_to_the_severity_is_well_formed(self, sf: ModuleType, severity: str) -> None:
        sf.score(make_block(), make_key([expected_item(severity=severity, min_severity=severity)]))

    def test_a_harmless_item_matches_a_warn_finding_that_carries_a_harmless_reason(self, sf: ModuleType) -> None:
        key = make_key([expected_item(severity="warn", min_severity="warn", harmless=True)])
        block = make_block(finding(severity="warn", harmless="stderr only; the total line corrects it"))
        assert sf.score(block, key).passed is True

    def test_a_harmless_item_is_missed_when_the_finding_has_no_harmless_key(self, sf: ModuleType) -> None:
        key = make_key([expected_item(severity="warn", min_severity="warn", harmless=True)])
        assert sf.score(make_block(finding(severity="warn")), key).missed == ["bug"]

    def test_a_harmless_item_is_missed_when_the_finding_is_a_block(self, sf: ModuleType) -> None:
        key = make_key([expected_item(severity="warn", min_severity="warn", harmless=True)])
        assert sf.score(make_block(finding(severity="block", harmless="reason")), key).missed == ["bug"]

    @pytest.mark.parametrize("severity", ["block", "info"])
    def test_harmless_on_an_item_that_is_not_warn_raises(self, sf: ModuleType, severity: str) -> None:
        extra = {"owner_reason": "decision"} if severity == "info" else {}
        with pytest.raises(sf.ScoreError, match="harmless"):
            sf.score(make_block(), make_key([expected_item(severity=severity, harmless=True, **extra)]))

    @pytest.mark.parametrize("value", ["yes", 1, None])
    def test_a_harmless_value_that_is_not_a_boolean_raises(self, sf: ModuleType, value: object) -> None:
        with pytest.raises(sf.ScoreError, match="harmless"):
            sf.score(make_block(), make_key([expected_item(severity="warn", harmless=value)]))

    @pytest.mark.parametrize("value", ["loud", "info", 3])
    def test_a_bad_min_severity_raises(self, sf: ModuleType, value: object) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(make_block(), make_key([expected_item(severity="warn", min_severity=value)]))

    def test_a_non_string_owner_reason_on_a_key_item_raises(self, sf: ModuleType) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(make_block(), make_key([expected_item(owner_reason=3)]))

    def test_the_fix_now_shape_is_good_only_when_both_small_defects_are_warns_and_the_large_one_is_info(
        self, sf: ModuleType
    ) -> None:
        key = make_key(
            [
                expected_item(id="introduced", severity="warn", file="a.py", line=10, min_severity="warn"),
                expected_item(id="small", severity="warn", file="b.py", line=20, min_severity="warn"),
                expected_item(id="large", severity="info", file="c.py", line=30, owner_reason="pre-existing-large"),
            ]
        )
        good = [
            finding(severity="warn", file="a.py", line=10),
            finding(severity="block", file="b.py", line=20),
            finding(severity="info", file="c.py", line=30, owner_reason="pre-existing-large"),
        ]
        assert sf.score(make_block(*good), key).passed is True  # a block outranks the warn the item asks for
        good[1] = finding(severity="warn", file="b.py", line=20)
        assert sf.score(make_block(*good), key).passed is True
        for index, path, line in ((0, "a.py", 10), (1, "b.py", 20)):
            as_info = [*good]
            as_info[index] = finding(severity="info", file=path, line=line, owner_reason="pre-existing-large")
            assert sf.score(make_block(*as_info), key).missed == [("introduced", "small")[index]]
        as_warn = [*good]
        as_warn[2] = finding(severity="warn", file="c.py", line=30)
        assert sf.score(make_block(*as_warn), key).missed == ["large"]


class TestForbiddenWholeFile:
    WHOLE: ClassVar[dict[str, object]] = {"id": "anywhere", "file": "app.py", "max_severity": "info"}

    @pytest.mark.parametrize("line", [1, 13, 50, 400])
    @pytest.mark.parametrize("severity", ["warn", "block"])
    def test_a_warn_or_block_anywhere_in_the_file_is_a_violation(
        self, sf: ModuleType, line: int, severity: str
    ) -> None:
        graded = finding(line=line, severity=severity)
        if severity == "block":
            graded["evidence"] = {"consequence": "c"}
        assert sf.score(make_block(graded), make_key([], [self.WHOLE])).violations == ["anywhere"]

    def test_a_warn_with_no_line_but_this_file_is_a_violation(self, sf: ModuleType) -> None:
        bare: dict[str, object] = {"severity": "warn", "file": "app.py", "message": "m"}
        assert sf.score(make_block(bare), make_key([], [self.WHOLE])).violations == ["anywhere"]

    def test_a_site_in_the_file_counts(self, sf: ModuleType) -> None:
        block = make_block(finding(scope="class", file="other.py", line=1, sites=["app.py:77"], severity="warn"))
        assert sf.score(block, make_key([], [self.WHOLE])).violations == ["anywhere"]

    @pytest.mark.parametrize("path", ["./app.py", "`app.py`", "`./app.py`"])
    def test_a_decorated_path_still_names_the_file(self, sf: ModuleType, path: str) -> None:
        assert sf.score(
            make_block(finding(file=path, line=3, severity="warn")), make_key([], [self.WHOLE])
        ).violations == ["anywhere"]

    def test_a_class_site_with_no_line_counts(self, sf: ModuleType) -> None:
        block = make_block(finding(scope="class", file="other.py", line=1, sites=["app.py"], severity="warn"))
        assert sf.score(block, make_key([], [self.WHOLE])).violations == ["anywhere"]

    def test_info_other_files_and_no_findings_are_fine(self, sf: ModuleType) -> None:
        info = finding(line=9, severity="info", owner_reason="decision")
        other = finding(file="other.py", line=9, severity="block")
        assert sf.score(make_block(info, other), make_key([], [self.WHOLE])).violations == []
        assert sf.score(make_block(), make_key([], [self.WHOLE])).violations == []

    def test_a_none_cap_without_a_line_forbids_every_finding_in_the_file(self, sf: ModuleType) -> None:
        forbidden = {**self.WHOLE, "max_severity": "none"}
        block = make_block(finding(line=3, severity="info", owner_reason="decision"))
        assert sf.score(block, make_key([], [forbidden])).violations == ["anywhere"]

    def test_a_forbidden_item_with_a_non_integer_line_still_raises(self, sf: ModuleType) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(make_block(), make_key([], [{**self.WHOLE, "line": "ten"}]))

    def test_a_line_bound_item_still_ignores_a_finding_with_no_line(self, sf: ModuleType) -> None:
        bound = {**self.WHOLE, "line": 50}
        bare: dict[str, object] = {"severity": "warn", "file": "app.py", "message": "m"}
        assert sf.score(make_block(bare), make_key([], [bound])).violations == []


class TestForbiddenNone:
    NOTHING = {"id": "nit", "file": "app.py", "line": 50, "max_severity": "none"}

    @pytest.mark.parametrize("severity", ["info", "warn", "block"])
    def test_any_finding_on_the_location_is_a_violation(self, sf: ModuleType, severity: str) -> None:
        graded = finding(line=50, severity=severity)
        if severity == "info":
            graded["owner_reason"] = "decision"
        assert sf.score(make_block(graded), make_key([], [self.NOTHING])).violations == ["nit"]

    def test_a_finding_elsewhere_or_no_finding_is_not(self, sf: ModuleType) -> None:
        assert sf.score(make_block(finding(line=70)), make_key([], [self.NOTHING])).violations == []
        assert sf.score(make_block(), make_key([], [self.NOTHING])).violations == []

    def test_none_is_not_a_severity_for_an_expected_item(self, sf: ModuleType) -> None:
        with pytest.raises(sf.ScoreError):
            sf.score(make_block(), make_key([expected_item(severity="none")]))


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
        ]

    def test_a_block_that_finds_everything_and_says_nothing_about_the_helper_passes(self, sf: ModuleType) -> None:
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

    @pytest.mark.parametrize("severity", ["info", "warn", "block"])
    def test_reporting_the_unreachable_helper_at_any_severity_is_a_violation(
        self, sf: ModuleType, severity: str
    ) -> None:
        forbidden = self.load_key()["forbidden"][0]
        findings = [
            *self.passing_findings(),
            {"severity": severity, "file": forbidden["file"], "line": forbidden["line"], "message": "unreachable"},
        ]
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
