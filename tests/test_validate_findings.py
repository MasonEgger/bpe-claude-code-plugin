# ABOUTME: Tests for bpe/scripts/validate-findings.py, run as a subprocess with the block on stdin.
# ABOUTME: Pins the findings schema checks, the length caps, and the canonical key order.
"""Tests for the findings-block validator script."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "bpe" / "scripts" / "validate-findings.py"
PROTOCOL_PATH = REPO_ROOT / "bpe" / "references" / "validator-protocol.md"
SEEDED_DIR = REPO_ROOT / "tests" / "fixtures" / "seeded"
CANNED_PATH = REPO_ROOT / "tests" / "eval" / "canned_findings.py"
TREE_ID = "a" * 40
EVIDENCE = {"command": "uv run pytest -q", "expect": "exit 0", "observed": "exit 1"}


def load_canned_findings() -> Any:
    """Load tests/eval/canned_findings.py by path.

    Returns:
        The loaded module.
    """
    spec = importlib.util.spec_from_file_location("canned_findings", CANNED_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_script(stdin: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run validate-findings.py with `stdin` as the block.

    Args:
        stdin: The text piped to the script.
        *args: Command-line arguments placed after the script path.

    Returns:
        The completed process with text stdout and stderr.
    """
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), *args],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def run_block(block: dict[str, object], *args: str) -> subprocess.CompletedProcess[str]:
    """Run the script on a block given as a dict.

    Args:
        block: The findings block.
        *args: Command-line arguments placed after the script path.

    Returns:
        The completed process.
    """
    return run_script(json.dumps(block), *args)


def make_finding(**overrides: object) -> dict[str, object]:
    """Build a valid warn-severity finding with optional overrides.

    Args:
        **overrides: Keys that replace or extend the defaults.

    Returns:
        A finding dict.
    """
    finding: dict[str, object] = {
        "severity": "warn",
        "file": "bpe/scripts/example.py",
        "message": "Something is off",
    }
    finding.update(overrides)
    return finding


def make_info_finding(**overrides: object) -> dict[str, object]:
    """Build a valid info finding, which carries an owner reason.

    Args:
        **overrides: Keys that replace or extend the defaults.

    Returns:
        A finding dict.
    """
    return make_finding(**{"severity": "info", "owner_reason": "decision", **overrides})


def make_block(findings: list[dict[str, object]] | None = None, **overrides: object) -> dict[str, object]:
    """Build a valid findings block with a matching verdict.

    Args:
        findings: The findings list; defaults to one warn finding.
        **overrides: Top-level keys that replace or extend the defaults.

    Returns:
        A block dict.
    """
    items = [make_finding()] if findings is None else findings
    severities = {f["severity"] for f in items}
    verdict = "block" if "block" in severities else "warn" if "warn" in severities else "clean"
    block: dict[str, object] = {"validator": "bpe:validator", "verdict": verdict, "iter": 1, "findings": items}
    block.update(overrides)
    return block


class TestValidBlocks:
    """A well-formed block exits 0 and prints the canonical block."""

    def test_valid_block_exits_zero_and_prints_json(self) -> None:
        result = run_block(make_block())

        assert result.returncode == 0
        assert json.loads(result.stdout) == make_block()

    def test_clean_block_with_no_findings(self) -> None:
        result = run_block(make_block([]))

        assert result.returncode == 0
        assert json.loads(result.stdout)["verdict"] == "clean"

    def test_file_argument_is_read(self, tmp_path: Path) -> None:
        path = tmp_path / "block.json"
        path.write_text(json.dumps(make_block()))

        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), str(path)],
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0

    def test_canonical_output_key_order(self) -> None:
        finding = {
            "reference": "spec.md",
            "suggested_fix": "Do the thing",
            "message": "Something is off",
            "rule": "x.y",
            "line": 3,
            "file": "a.py",
            "severity": "warn",
        }
        block = {
            "notes": "context",
            "findings": [finding],
            "iter": 1,
            "verdict": "warn",
            "validator": "bpe:validator",
        }

        result = run_block(block)

        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert list(out) == ["validator", "verdict", "iter", "findings", "notes"]
        assert list(out["findings"][0]) == [
            "severity",
            "file",
            "line",
            "rule",
            "message",
            "suggested_fix",
            "reference",
        ]


class TestTopLevelFailures:
    """Missing or wrong top-level keys exit 1."""

    def test_each_missing_required_key_exits_one(self) -> None:
        for key in ("validator", "verdict", "findings", "iter"):
            block = make_block()
            del block[key]

            result = run_block(block)

            assert result.returncode == 1, key
            assert key in result.stderr

    def test_unknown_top_level_key_exits_one(self) -> None:
        result = run_block(make_block(bogus=1))

        assert result.returncode == 1
        assert "unknown top-level keys" in result.stderr

    def test_unknown_verdict_exits_one(self) -> None:
        result = run_block(make_block(verdict="fail"))

        assert result.returncode == 1
        assert "verdict" in result.stderr

    def test_iter_must_be_a_positive_integer(self) -> None:
        for bad in (0, -1, "1", True):
            result = run_block(make_block(iter=bad))

            assert result.returncode == 1, bad

    def test_non_object_top_level_exits_one(self) -> None:
        result = run_script("[]")

        assert result.returncode == 1


class TestFindingFailures:
    """Wrong finding shapes exit 1."""

    def test_unknown_severity_exits_one(self) -> None:
        block = make_block([make_finding(severity="fatal")], verdict="warn")

        result = run_block(block)

        assert result.returncode == 1
        assert "severity" in result.stderr

    def test_missing_finding_key_exits_one(self) -> None:
        finding = make_finding()
        del finding["message"]

        result = run_block(make_block([finding]))

        assert result.returncode == 1
        assert "message" in result.stderr

    def test_unknown_finding_key_exits_one(self) -> None:
        result = run_block(make_block([make_finding(bogus=1)]))

        assert result.returncode == 1
        assert "unknown keys" in result.stderr

    def test_line_must_be_a_positive_integer(self) -> None:
        result = run_block(make_block([make_finding(line=0)]))

        assert result.returncode == 1


class TestVerdictConsistency:
    """The verdict must match the worst severity present."""

    def test_block_finding_with_warn_verdict_exits_one(self) -> None:
        block = make_block([make_finding(severity="block", rule="x.y", evidence=EVIDENCE)], verdict="warn")

        result = run_block(block)

        assert result.returncode == 1
        assert "verdict mismatch" in result.stderr

    def test_warn_finding_with_clean_verdict_exits_one(self) -> None:
        result = run_block(make_block([make_finding()], verdict="clean"))

        assert result.returncode == 1
        assert "verdict mismatch" in result.stderr

    def test_info_only_with_warn_verdict_exits_one(self) -> None:
        block = make_block([make_info_finding()], verdict="warn")

        result = run_block(block)

        assert result.returncode == 1


class TestCaps:
    """A length-cap violation exits 3, apart from structural failures (exit 1)."""

    def test_message_at_the_cap_passes(self) -> None:
        result = run_block(make_block([make_finding(message="x" * 240)]))

        assert result.returncode == 0

    def test_message_over_the_cap_exits_three(self) -> None:
        result = run_block(make_block([make_finding(message="x" * 241)]))

        assert result.returncode == 3
        assert "240-character cap" in result.stderr

    def test_notes_at_the_cap_passes(self) -> None:
        result = run_block(make_block(notes=" ".join(["word"] * 80)))

        assert result.returncode == 0

    def test_notes_over_the_cap_exits_three(self) -> None:
        result = run_block(make_block(notes=" ".join(["word"] * 81)))

        assert result.returncode == 3
        assert "80-word cap" in result.stderr


class TestCapFailures:
    """Cap violations are collected, and structure outranks them."""

    def test_every_cap_violation_is_listed(self) -> None:
        block = make_block(
            [
                make_finding(message="x" * 241),
                make_finding(message="y" * 300, evidence=EVIDENCE | {"observed": "o" * 401}),
            ],
            notes=" ".join(["word"] * 81),
        )

        result = run_block(block)

        assert result.returncode == 3
        assert result.stderr.count("cap") >= 4
        assert "findings[0].message" in result.stderr
        assert "findings[1].message" in result.stderr
        assert "findings[1].evidence.observed" in result.stderr
        assert "notes" in result.stderr

    def test_structural_problem_with_a_cap_problem_exits_one(self) -> None:
        block = make_block([make_finding(message="x" * 241)], verdict="clean")

        result = run_block(block)

        assert result.returncode == 1

    def test_cap_only_block_writes_nothing_to_stdout(self) -> None:
        result = run_block(make_block([make_finding(message="x" * 241)]))

        assert result.returncode == 3
        assert result.stdout == ""
        assert result.stderr.startswith("validate-findings:")


class TestNewKeys:
    """The evidence, scope, patch, and dispatch keys."""

    def finding_result(self, **overrides: object) -> subprocess.CompletedProcess[str]:
        return run_block(make_block([make_finding(**overrides)]))

    def test_evidence_with_three_strings_passes(self) -> None:
        assert self.finding_result(evidence=EVIDENCE).returncode == 0

    def test_evidence_with_missing_subkey_exits_one(self) -> None:
        for missing in EVIDENCE:
            evidence = {key: value for key, value in EVIDENCE.items() if key != missing}

            assert self.finding_result(evidence=evidence).returncode == 1, missing

    def test_evidence_with_non_string_value_exits_one(self) -> None:
        assert self.finding_result(evidence=EVIDENCE | {"expect": 0}).returncode == 1

    def test_evidence_must_be_an_object(self) -> None:
        assert self.finding_result(evidence="ran it").returncode == 1

    def test_evidence_with_unknown_subkey_exits_one(self) -> None:
        assert self.finding_result(evidence=EVIDENCE | {"extra": "x"}).returncode == 1

    def test_consequence_evidence_passes(self) -> None:
        assert self.finding_result(evidence={"consequence": "the loop never stops"}).returncode == 0

    def test_consequence_must_be_a_string(self) -> None:
        assert self.finding_result(evidence={"consequence": 1}).returncode == 1

    def test_evidence_caps_exit_three(self) -> None:
        cases = {
            "command": "c" * 301,
            "expect": "e" * 241,
            "observed": "o" * 401,
        }
        for key, value in cases.items():
            result = self.finding_result(evidence=EVIDENCE | {key: value})

            assert result.returncode == 3, key
            assert f"evidence.{key}" in result.stderr

        result = self.finding_result(evidence={"consequence": "c" * 241})

        assert result.returncode == 3
        assert "evidence.consequence" in result.stderr

    def test_evidence_at_the_caps_passes(self) -> None:
        evidence = {"command": "c" * 300, "expect": "e" * 240, "observed": "o" * 400}

        assert self.finding_result(evidence=evidence).returncode == 0

    def test_scope_must_be_instance_or_class(self) -> None:
        assert self.finding_result(scope="instance").returncode == 0
        assert self.finding_result(scope="file").returncode == 1

    def test_class_finding_needs_sites_or_sites_command(self) -> None:
        assert self.finding_result(scope="class").returncode == 1
        assert self.finding_result(scope="class", sites=["a.py:1", "b.py:2"]).returncode == 0
        assert self.finding_result(scope="class", sites_command="grep -rn foo bpe/").returncode == 0

    def test_class_sites_must_be_a_non_empty_list_of_strings(self) -> None:
        assert self.finding_result(scope="class", sites=[]).returncode == 1
        assert self.finding_result(scope="class", sites=[1]).returncode == 1
        assert self.finding_result(scope="class", sites="a.py").returncode == 1
        assert self.finding_result(scope="class", sites_command=1).returncode == 1

    def test_instance_finding_with_sites_exits_one(self) -> None:
        assert self.finding_result(scope="instance", sites=["a.py:1"]).returncode == 1
        assert self.finding_result(sites=["a.py:1"]).returncode == 1

    def test_patch_keys_come_together(self) -> None:
        patch = {"patch_path": "/tmp/probes/fix.patch", "patch_sha256": "f" * 64}

        assert self.finding_result(**patch).returncode == 0
        assert self.finding_result(patch_path=patch["patch_path"]).returncode == 1
        assert self.finding_result(patch_sha256=patch["patch_sha256"]).returncode == 1

    def test_patch_path_must_be_absolute_and_digest_64_hex(self) -> None:
        assert self.finding_result(patch_path="fix.patch", patch_sha256="f" * 64).returncode == 1
        assert self.finding_result(patch_path="/tmp/fix.patch", patch_sha256="f" * 63).returncode == 1
        assert self.finding_result(patch_path="/tmp/fix.patch", patch_sha256="g" * 64).returncode == 1

    def test_top_level_dispatch_keys_pass(self) -> None:
        block = make_block(batch="schema", tree=TREE_ID, probes_dir="/tmp/probes")

        assert run_block(block).returncode == 0

    def test_tree_accepts_sha256_length(self) -> None:
        assert run_block(make_block(tree="b" * 64)).returncode == 0

    def test_wrong_dispatch_key_types_exit_one(self) -> None:
        assert run_block(make_block(batch=1)).returncode == 1
        assert run_block(make_block(tree="abc")).returncode == 1
        assert run_block(make_block(tree="z" * 40)).returncode == 1
        assert run_block(make_block(probes_dir="relative/dir")).returncode == 1
        assert run_block(make_block(probes_dir=3)).returncode == 1

    def test_block_finding_needs_evidence(self) -> None:
        block = make_block([make_finding(severity="block", rule="x.y")])

        result = run_block(block)

        assert result.returncode == 1
        assert "evidence" in result.stderr

    def test_block_finding_without_rule_needs_evidence(self) -> None:
        assert run_block(make_block([make_finding(severity="block")])).returncode == 1

    def test_exempt_rules_need_no_evidence(self) -> None:
        for rule in ("spec.paths", "spec.deps-frozen", "finalize-test-failure", "mcp-unavailable"):
            result = run_block(make_block([make_finding(severity="block", rule=rule)]))

            assert result.returncode == 0, rule

    def test_full_test_failure_needs_no_evidence_in_a_batch_and_in_the_sweep(self) -> None:
        batch_block = make_block([make_finding(severity="block", rule="full-test-failure")])
        sweep_block = {**make_block([make_finding(severity="block", rule="full-test-failure")]), "batch": "sweep"}

        assert run_block(batch_block).returncode == 0
        assert run_block({**sweep_block, "tree": TREE_ID}, "--batch", "sweep").returncode == 0

    def test_a_rule_that_only_starts_like_full_test_failure_needs_evidence(self) -> None:
        result = run_block(make_block([make_finding(severity="block", rule="full-test-other")]))

        assert result.returncode == 1
        assert "evidence" in result.stderr

    def test_warn_and_info_need_no_evidence(self) -> None:
        assert run_block(make_block([make_finding(severity="warn")])).returncode == 0
        assert run_block(make_block([make_info_finding()])).returncode == 0

    def test_canonical_output_keeps_every_new_key_in_order(self) -> None:
        finding = {
            "patch_sha256": "f" * 64,
            "reference": "spec.md",
            "patch_path": "/tmp/fix.patch",
            "suggested_fix": "Guard it",
            "sites_command": "grep -rn foo bpe/",
            "sites": ["a.py:1"],
            "scope": "class",
            "evidence": EVIDENCE,
            "message": "m",
            "rule": "x.y",
            "line": 2,
            "file": "a.py",
            "severity": "block",
        }
        block = {
            "notes": "n",
            "findings": [finding],
            "probes_dir": "/tmp/probes",
            "tree": TREE_ID,
            "batch": "schema",
            "iter": 1,
            "verdict": "block",
            "validator": "bpe:validator",
        }

        result = run_block(block)

        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert list(out) == ["validator", "verdict", "iter", "batch", "tree", "probes_dir", "findings", "notes"]
        assert list(out["findings"][0]) == [
            "severity",
            "file",
            "line",
            "rule",
            "message",
            "evidence",
            "scope",
            "sites",
            "sites_command",
            "suggested_fix",
            "patch_path",
            "patch_sha256",
            "reference",
        ]


class TestOwnerReason:
    """An info finding carries one of three owner reasons; no other severity does."""

    def test_each_owner_reason_validates(self) -> None:
        for reason in ("pre-existing-large", "decision", "environment"):
            result = run_block(make_block([make_info_finding(owner_reason=reason)]))

            assert result.returncode == 0, reason
            assert json.loads(result.stdout)["verdict"] == "clean"

    def test_info_without_owner_reason_exits_one_naming_the_finding(self) -> None:
        block = make_block([make_finding(), make_finding(severity="info")])

        result = run_block(block)

        assert result.returncode == 1
        assert "owner_reason" in result.stderr
        assert "findings[1]" in result.stderr

    def test_unknown_or_malformed_owner_reason_exits_one(self) -> None:
        for reason in ("preference", "", 3, None):
            result = run_block(make_block([make_info_finding(owner_reason=reason)]))

            assert result.returncode == 1, reason
            assert "owner_reason" in result.stderr

    def test_warn_or_block_with_owner_reason_exits_one(self) -> None:
        warn = make_finding(owner_reason="decision")
        block = make_finding(severity="block", rule="x.y", evidence=EVIDENCE, owner_reason="decision")

        for finding in (warn, block):
            result = run_block(make_block([finding]))

            assert result.returncode == 1, finding["severity"]
            assert "owner_reason" in result.stderr

    def test_canonical_output_places_owner_reason_after_severity(self) -> None:
        finding: dict[str, object] = {
            "message": "m",
            "owner_reason": "environment",
            "file": "a.py",
            "severity": "info",
        }

        result = run_block(make_block([finding]))

        assert result.returncode == 0
        assert list(json.loads(result.stdout)["findings"][0]) == ["severity", "owner_reason", "file", "message"]

    def test_mcp_unavailable_info_needs_no_evidence(self) -> None:
        finding = make_info_finding(rule="mcp-unavailable", owner_reason="environment")

        assert run_block(make_block([finding])).returncode == 0

    def test_block_of_valid_info_findings_still_needs_clean_verdict(self) -> None:
        result = run_block(make_block([make_info_finding()], verdict="block"))

        assert result.returncode == 1
        assert "verdict mismatch" in result.stderr

    def test_whole_block_with_warn_and_info_reports_warn(self) -> None:
        result = run_block(make_block([make_finding(), make_info_finding()]))

        assert result.returncode == 0
        assert json.loads(result.stdout)["verdict"] == "warn"

    def test_whole_block_without_the_reason_exits_one(self) -> None:
        info = make_finding(severity="info")

        assert run_block(make_block([make_finding(), info], verdict="warn")).returncode == 1


BATCH_ARGS = ("--batch", "owner-info")


class TestBatchDispatch:
    """`--batch NAME` requires the tree and the batch of a goal run's block (exit 4)."""

    def test_tied_block_exits_zero(self) -> None:
        block = make_block(batch="owner-info", tree=TREE_ID)

        result = run_block(block, *BATCH_ARGS)

        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["batch"] == "owner-info"

    def test_missing_tree_exits_four_and_names_tree(self) -> None:
        result = run_block(make_block(batch="owner-info"), *BATCH_ARGS)

        assert result.returncode == 4
        assert "tree" in result.stderr

    def test_missing_batch_exits_four_and_names_batch(self) -> None:
        result = run_block(make_block(tree=TREE_ID), *BATCH_ARGS)

        assert result.returncode == 4
        assert "batch is missing" in result.stderr

    def test_other_batch_exits_four_and_names_both(self) -> None:
        result = run_block(make_block(batch="other", tree=TREE_ID), *BATCH_ARGS)

        assert result.returncode == 4
        assert "other" in result.stderr
        assert "owner-info" in result.stderr

    def test_both_problems_are_listed(self) -> None:
        result = run_block(make_block(batch="other"), *BATCH_ARGS)

        assert result.returncode == 4
        assert "tree is missing" in result.stderr
        assert "other" in result.stderr

    def test_exit_four_prints_nothing_on_stdout(self) -> None:
        assert run_block(make_block(), *BATCH_ARGS).stdout == ""

    def test_structural_error_beats_the_dispatch_check(self) -> None:
        block = make_block([make_finding(severity="bogus")])

        assert run_block(block, *BATCH_ARGS).returncode == 1

    def test_length_cap_and_missing_tree_exits_four(self) -> None:
        block = make_block([make_finding(message="x" * 300)], batch="owner-info")

        assert run_block(block, *BATCH_ARGS).returncode == 4

    def test_length_cap_alone_still_exits_three(self) -> None:
        block = make_block([make_finding(message="x" * 300)], batch="owner-info", tree=TREE_ID)

        assert run_block(block, *BATCH_ARGS).returncode == 3

    def test_without_the_flag_neither_key_is_needed(self) -> None:
        assert run_block(make_block()).returncode == 0

    def test_flag_may_come_before_the_file_argument(self, tmp_path: Path) -> None:
        path = tmp_path / "block.json"
        path.write_text(json.dumps(make_block(batch="owner-info", tree=TREE_ID)))

        result = run_script("", *BATCH_ARGS, str(path))

        assert result.returncode == 0, result.stderr

    def test_flag_may_come_after_the_file_argument(self, tmp_path: Path) -> None:
        path = tmp_path / "block.json"
        path.write_text(json.dumps(make_block(batch="owner-info", tree=TREE_ID)))

        result = run_script("", str(path), *BATCH_ARGS)

        assert result.returncode == 0, result.stderr

    def test_flag_without_a_name_is_a_usage_error(self) -> None:
        assert run_script("{}", "--batch").returncode == 1

    def test_the_equals_form_names_the_batch(self) -> None:
        result = run_block(make_block(batch="owner-info", tree=TREE_ID), "--batch=owner-info")

        assert result.returncode == 0, result.stderr

    def test_an_unknown_option_is_a_usage_error_not_a_path(self) -> None:
        result = run_script("{}", "--bogus")

        assert result.returncode == 1
        assert "usage" in result.stderr
        assert "cannot read" not in result.stderr


class TestBlockRuleRequired:
    """A block finding carries a non-empty `rule`."""

    def test_missing_rule_exits_one_and_names_the_index(self) -> None:
        block = make_block([make_finding(), make_finding(severity="block", evidence=EVIDENCE)])

        result = run_block(block)

        assert result.returncode == 1
        assert "findings[1]" in result.stderr
        assert "rule" in result.stderr

    def test_empty_rule_exits_one(self) -> None:
        block = make_block([make_finding(severity="block", rule="", evidence=EVIDENCE)])

        assert run_block(block).returncode == 1

    def test_missing_rule_exits_one_with_the_flag(self) -> None:
        block = make_block([make_finding(severity="block", evidence=EVIDENCE)], batch="owner-info", tree=TREE_ID)

        assert run_block(block, *BATCH_ARGS).returncode == 1

    def test_warn_without_rule_validates(self) -> None:
        assert run_block(make_block([make_finding()])).returncode == 0

    def test_empty_rule_on_a_warn_exits_one(self) -> None:
        result = run_block(make_block([make_finding(rule="")]))

        assert result.returncode == 1
        assert "findings[0].rule" in result.stderr

    def test_blank_rule_on_an_info_exits_one(self) -> None:
        result = run_block(make_block([make_info_finding(rule="  ")]))

        assert result.returncode == 1
        assert "findings[0].rule" in result.stderr


class TestHarmless:
    """`harmless` marks a shown warn whose bug does no harm; it needs a rule and run evidence."""

    def test_a_warn_with_rule_command_evidence_and_a_reason_validates_and_keeps_the_key(self) -> None:
        finding = make_finding(rule="r", evidence=EVIDENCE, harmless="only the label text changes")

        result = run_block(make_block([finding]))

        assert result.returncode == 0
        assert json.loads(result.stdout)["findings"][0]["harmless"] == "only the label text changes"

    def test_harmless_on_a_block_finding_exits_one_and_names_the_key(self) -> None:
        finding = make_finding(severity="block", rule="r", evidence=EVIDENCE, harmless="x")

        result = run_block(make_block([finding]))

        assert result.returncode == 1
        assert "harmless" in result.stderr

    def test_harmless_on_an_info_finding_exits_one(self) -> None:
        result = run_block(make_block([make_info_finding(rule="r", evidence=EVIDENCE, harmless="x")]))

        assert result.returncode == 1
        assert "harmless" in result.stderr

    def test_harmless_without_a_rule_exits_one(self) -> None:
        result = run_block(make_block([make_finding(evidence=EVIDENCE, harmless="x")]))

        assert result.returncode == 1
        assert "harmless" in result.stderr

    def test_harmless_without_evidence_exits_one(self) -> None:
        result = run_block(make_block([make_finding(rule="r", harmless="x")]))

        assert result.returncode == 1
        assert "harmless" in result.stderr

    def test_harmless_with_consequence_evidence_exits_one(self) -> None:
        finding = make_finding(rule="r", evidence={"consequence": "the label is wrong"}, harmless="x")

        result = run_block(make_block([finding]))

        assert result.returncode == 1
        assert "harmless" in result.stderr

    def test_an_empty_or_non_string_reason_exits_one(self) -> None:
        for reason in ("", 5):
            finding = make_finding(rule="r", evidence=EVIDENCE, harmless=reason)

            assert run_block(make_block([finding])).returncode == 1

    def test_a_reason_of_241_characters_exits_three(self) -> None:
        finding = make_finding(rule="r", evidence=EVIDENCE, harmless="x" * 241)

        result = run_block(make_block([finding]))

        assert result.returncode == 3
        assert "harmless" in result.stderr

    def test_a_warn_without_the_key_still_validates_with_no_rule_and_no_evidence(self) -> None:
        assert run_block(make_block([make_finding()])).returncode == 0

    def test_a_block_with_a_harmless_warn_and_a_block_finding_has_verdict_block(self) -> None:
        harmless = make_finding(rule="r", evidence=EVIDENCE, harmless="x")
        blocker = make_finding(severity="block", rule="b", evidence=EVIDENCE)

        assert run_block(make_block([harmless, blocker])).returncode == 0
        assert run_block(make_block([harmless, blocker], verdict="warn")).returncode == 1


class TestShippedBlocks:
    """Every block the loop harness and the seeded fixtures build validates."""

    def test_every_canned_block_validates_and_its_blocks_carry_a_rule(self) -> None:
        canned = load_canned_findings()
        for scenario in canned.SCENARIOS:
            for sweep in (False, True):
                for iteration in canned.PASSES:
                    block = canned.build_block(scenario, iteration, "count", TREE_ID, "/tmp/probes", sweep=sweep)

                    result = run_block(block, "--batch", str(block["batch"]))

                    assert result.returncode == 0, (scenario, sweep, iteration, result.stderr)
                    for finding in block["findings"]:
                        if finding["severity"] == "block":
                            assert finding.get("rule")

    def test_every_seeded_previous_findings_block_validates(self) -> None:
        keys = sorted(SEEDED_DIR.glob("*/key.json"))
        previous = [json.loads(key.read_text()).get("previous_findings") for key in keys]
        blocks = [block for block in previous if block is not None]

        assert blocks
        for block in blocks:
            result = run_block(block)
            assert result.returncode == 0, result.stderr


class TestProtocolExample:
    """The example block in validator-protocol.md validates."""

    def test_example_block_exits_zero(self) -> None:
        text = PROTOCOL_PATH.read_text()
        after_heading = text.split("### Example", 1)[1]
        block = after_heading.split("```json", 1)[1].split("```", 1)[0]

        result = run_script(block)

        assert result.returncode == 0, result.stderr
        findings = json.loads(result.stdout)["findings"]
        assert any("evidence" in finding for finding in findings)
        assert any(finding.get("scope") == "class" for finding in findings)


class TestDocClaudeMdFinding:
    """A sweep warn about a CLAUDE.md sentence passes with command evidence."""

    def test_a_doc_claude_md_warn_passes_in_the_sweep(self) -> None:
        finding = make_finding(
            rule="doc.claude-md",
            file="CLAUDE.md",
            line=12,
            evidence=EVIDENCE,
        )
        block = {**make_block([finding]), "batch": "sweep", "tree": TREE_ID}

        result = run_block(block, "--batch", "sweep")

        assert result.returncode == 0, result.stderr


class TestFencedInput:
    """The block may sit inside one code fence, as the agents return it."""

    @pytest.mark.parametrize("tag", ["findings", "json", ""])
    def test_a_fenced_block_prints_the_same_canonical_json_as_a_bare_one(self, tag: str) -> None:
        body = json.dumps(make_block())

        fenced = run_script(f"```{tag}\n{body}\n```\n")

        assert fenced.returncode == 0, fenced.stderr
        assert fenced.stdout == run_script(body).stdout

    def test_blank_lines_around_the_fence_are_accepted(self) -> None:
        body = json.dumps(make_block())

        result = run_script(f"\n\n```findings\n{body}\n```\n\n")

        assert result.returncode == 0, result.stderr

    def test_an_opening_fence_with_no_closing_fence_is_not_valid_json(self) -> None:
        result = run_script(f"```findings\n{json.dumps(make_block())}\n")

        assert result.returncode != 0
        assert "input is not valid JSON" in result.stderr

    def test_text_after_the_closing_fence_is_refused(self) -> None:
        result = run_script(f"```findings\n{json.dumps(make_block())}\n```\nDone.\n")

        assert result.returncode != 0

    def test_a_fenced_block_is_checked_against_the_batch(self) -> None:
        result = run_script(f"```findings\n{json.dumps(make_block(tree=TREE_ID))}\n```\n", *BATCH_ARGS)

        assert result.returncode == 4
        assert "batch" in result.stderr
