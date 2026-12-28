#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Validate a bpe:validator findings JSON block against the canonical schema.

Usage:
    validate-findings.py            # read JSON from stdin; it may sit inside one code fence
    validate-findings.py FILE       # read JSON from FILE
    validate-findings.py -          # read JSON from stdin (explicit)
    validate-findings.py --batch NAME [FILE | -]
                                    # also require the block's `tree` and a `batch` equal to NAME

`--batch NAME` is for a block a goal run dispatched: it must carry a `tree` and a `batch` that reads NAME.
The option may come before or after the FILE argument.

Length caps (CAPS holds them all):
    finding message       at most 240 characters
    top-level notes       at most 80 words
    evidence.command      at most 300 characters
    evidence.expect       at most 240 characters
    evidence.observed     at most 400 characters
    evidence.consequence  at most 240 characters

Owner reason (OWNER_REASONS holds the values):
    owner_reason  required on every info finding, refused on warn and block; one of
                  pre-existing-large, decision, environment

Rule (required on a `block` finding, optional on the others):
    rule  a non-empty string; a `block` finding without one exits 1, with or without --batch

Harmless (optional, a reason string):
    harmless  allowed only on a `warn` finding that has a non-empty `rule` and `evidence` in the
              {command, expect, observed} form; a non-empty string of at most 240 characters. It marks a
              shown bug that does no harm. Any other use exits 1; a reason over the cap exits 3.

Exit codes:
    0  Input is well-formed; canonical JSON is written to stdout.
    1  Input is malformed (structure), or the usage is wrong; a human-readable error is written to stderr.
    3  Structure is sound and only length caps are exceeded; every cap violation is
       written to stderr and nothing to stdout. Shorten the named fields and run again.
    4  Structure is sound, `--batch NAME` was given, and the block has no `tree`, has no `batch`, or names
       another batch; every problem is written to stderr and nothing to stdout. The dispatch check runs
       after the structure checks and before the length caps, so a block over a cap with no `tree` exits 4.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import NoReturn

SEVERITIES = frozenset({"block", "warn", "info"})
VERDICTS = frozenset({"block", "warn", "clean"})
SCOPES = frozenset({"instance", "class"})
OWNER_REASONS = frozenset({"pre-existing-large", "decision", "environment"})
REQUIRED_TOP = frozenset({"validator", "verdict", "findings", "iter"})
OPTIONAL_TOP = frozenset({"notes", "batch", "tree", "probes_dir"})
REQUIRED_FINDING = frozenset({"severity", "file", "message"})
OPTIONAL_FINDING = frozenset(
    {
        "owner_reason",
        "line",
        "rule",
        "suggested_fix",
        "reference",
        "evidence",
        "harmless",
        "scope",
        "sites",
        "sites_command",
        "patch_path",
        "patch_sha256",
    }
)
RUN_EVIDENCE_KEYS = ("command", "expect", "observed")
CONSEQUENCE_KEY = "consequence"
EVIDENCE_EXEMPT_RULES = frozenset({"finalize-test-failure", "full-test-failure", "mcp-unavailable"})
EVIDENCE_EXEMPT_PREFIX = "spec."
TREE_PATTERN = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")

# Every length cap in one place: name -> (limit, unit).
CAPS: dict[str, tuple[int, str]] = {
    "message": (240, "character"),
    "notes": (80, "word"),
    "command": (300, "character"),
    "expect": (240, "character"),
    "observed": (400, "character"),
    "consequence": (240, "character"),
    "harmless": (240, "character"),
}
MAX_MESSAGE_CHARS = CAPS["message"][0]
MAX_NOTES_WORDS = CAPS["notes"][0]

cap_violations: list[str] = []


def fail(msg: str) -> NoReturn:
    """Write an error to stderr and exit 1.

    Args:
        msg: Human-readable description of the schema violation.
    """
    sys.stderr.write(f"validate-findings: {msg}\n")
    sys.exit(1)


def check_cap(where: str, cap_name: str, value: str) -> None:
    """Record a violation when `value` is longer than its cap.

    Args:
        where: Path of the field in the block, used in the error.
        cap_name: Key into `CAPS`.
        value: The string to measure.
    """
    limit, unit = CAPS[cap_name]
    size = len(value.split()) if unit == "word" else len(value)
    if size > limit:
        cap_violations.append(f"{where}: {size} {unit}s exceeds the {limit}-{unit} cap")


def is_absolute(value: object) -> bool:
    """Return whether `value` is a non-empty string holding an absolute path."""
    return isinstance(value, str) and value != "" and Path(value).is_absolute()


def check_top(data: object) -> dict[str, object]:
    """Check the top-level object of a findings block and each finding in it.

    Args:
        data: The parsed JSON value.

    Returns:
        The same object, narrowed to a dict, when it is structurally well-formed.
        Exits 1 through `fail` otherwise. Length-cap violations are recorded in
        `cap_violations` instead of failing.
    """
    if not isinstance(data, dict):
        fail(f"top-level value must be a JSON object, got {type(data).__name__}")
    keys = set(data.keys())
    missing = REQUIRED_TOP - keys
    if missing:
        fail(f"missing required top-level keys: {sorted(missing)}")
    unknown = keys - REQUIRED_TOP - OPTIONAL_TOP
    if unknown:
        fail(f"unknown top-level keys: {sorted(unknown)}")
    if not isinstance(data["validator"], str) or not data["validator"]:
        fail("validator: must be a non-empty string")
    if data["verdict"] not in VERDICTS:
        fail(f"verdict: expected one of {sorted(VERDICTS)}, got {data['verdict']!r}")
    if not isinstance(data["iter"], int) or isinstance(data["iter"], bool) or data["iter"] < 1:
        fail(f"iter: must be a positive integer, got {data['iter']!r}")
    if not isinstance(data["findings"], list):
        fail(f"findings: must be a list, got {type(data['findings']).__name__}")
    if "notes" in data and not isinstance(data["notes"], str):
        fail(f"notes: must be a string, got {type(data['notes']).__name__}")
    if "notes" in data:
        check_cap("notes", "notes", str(data["notes"]))
    check_batch(data)
    check_tree(data)
    check_probes_dir(data)

    # Check each finding here, where `findings` is known to be a list.
    for finding_index, finding in enumerate(data["findings"]):
        check_finding(finding_index, finding)
    return data


def check_batch(data: dict[str, object]) -> None:
    """Check the optional top-level `batch` key: a non-empty string."""
    if "batch" in data and (not isinstance(data["batch"], str) or not data["batch"]):
        fail(f"batch: must be a non-empty string, got {data['batch']!r}")


def dispatch_problems(data: dict[str, object], batch: str) -> list[str]:
    """List what a block lacks to be tied to the dispatch of `batch`.

    Args:
        data: A block that passed the structure checks.
        batch: The batch name the dispatch carried.

    Returns:
        One message per problem: a missing `tree`, a missing `batch`, or another batch name.
    """
    problems: list[str] = []
    if "tree" not in data:
        problems.append("tree is missing")
    if "batch" not in data:
        problems.append("batch is missing")
    elif data["batch"] != batch:
        problems.append(f"batch is {data['batch']!r}, expected {batch!r}")
    return problems


def check_tree(data: dict[str, object]) -> None:
    """Check the optional top-level `tree` key: a 40 or 64 character lowercase hex id."""
    if "tree" in data and not (isinstance(data["tree"], str) and TREE_PATTERN.fullmatch(data["tree"])):
        fail(f"tree: must be 40 or 64 lowercase hex characters, got {data['tree']!r}")


def check_probes_dir(data: dict[str, object]) -> None:
    """Check the optional top-level `probes_dir` key: an absolute path."""
    if "probes_dir" in data and not is_absolute(data["probes_dir"]):
        fail(f"probes_dir: must be an absolute path, got {data['probes_dir']!r}")


def check_evidence(prefix: str, evidence: object) -> None:
    """Check a finding's `evidence` object.

    Two forms are valid: {command, expect, observed} (all strings) and {consequence} (a string).

    Args:
        prefix: Path of the finding, used in errors.
        evidence: The parsed value.
    """
    if not isinstance(evidence, dict):
        fail(f"{prefix}.evidence: must be an object, got {type(evidence).__name__}")
    keys = set(evidence.keys())
    if keys == {CONSEQUENCE_KEY}:
        form: tuple[str, ...] = (CONSEQUENCE_KEY,)
    elif keys == set(RUN_EVIDENCE_KEYS):
        form = RUN_EVIDENCE_KEYS
    else:
        fail(
            f"{prefix}.evidence: keys must be exactly {list(RUN_EVIDENCE_KEYS)} or ['{CONSEQUENCE_KEY}'], "
            f"got {sorted(keys)}"
        )
    for key in form:
        value = evidence[key]
        if not isinstance(value, str) or not value:
            fail(f"{prefix}.evidence.{key}: must be a non-empty string")
        check_cap(f"{prefix}.evidence.{key}", key, value)


def check_scope(prefix: str, finding: dict[str, object]) -> None:
    """Check `scope`, `sites`, and `sites_command` together.

    A class finding needs a non-empty list of strings in `sites` or a string in `sites_command`.
    An instance finding (the default) carries neither.

    Args:
        prefix: Path of the finding, used in errors.
        finding: The finding object.
    """
    scope = finding.get("scope", "instance")
    if scope not in SCOPES:
        fail(f"{prefix}.scope: expected one of {sorted(SCOPES)}, got {scope!r}")
    if "sites" in finding:
        sites = finding["sites"]
        if not isinstance(sites, list) or not sites or not all(isinstance(site, str) and site for site in sites):
            fail(f"{prefix}.sites: must be a non-empty list of non-empty strings")
    if "sites_command" in finding and (not isinstance(finding["sites_command"], str) or not finding["sites_command"]):
        fail(f"{prefix}.sites_command: must be a non-empty string")
    if scope == "class" and "sites" not in finding and "sites_command" not in finding:
        fail(f"{prefix}: a class finding needs sites or sites_command")
    if scope == "instance" and ("sites" in finding or "sites_command" in finding):
        fail(f"{prefix}: sites and sites_command belong to scope 'class'")


def check_owner_reason(prefix: str, finding: dict[str, object]) -> None:
    """Require `owner_reason` on an info finding and refuse it on any other severity.

    Args:
        prefix: Path of the finding, used in errors.
        finding: The finding object.
    """
    if finding["severity"] != "info":
        if "owner_reason" in finding:
            fail(f"{prefix}.owner_reason: belongs to info findings only, not {finding['severity']!r}")
        return
    reason = finding.get("owner_reason")
    if not isinstance(reason, str) or reason not in OWNER_REASONS:
        fail(f"{prefix}.owner_reason: an info finding needs one of {sorted(OWNER_REASONS)}, got {reason!r}")


def check_harmless(prefix: str, finding: dict[str, object]) -> None:
    """Check `harmless`, which belongs to a warn finding with a rule and run evidence.

    Args:
        prefix: Path of the finding, used in errors.
        finding: The finding object.
    """
    if "harmless" not in finding:
        return
    reason = finding["harmless"]
    if finding["severity"] != "warn":
        fail(f"{prefix}.harmless: belongs to warn findings only, not {finding['severity']!r}")
    if not isinstance(reason, str) or not reason.strip():
        fail(f"{prefix}.harmless: must be a non-empty string")
    evidence = finding.get("evidence")
    if not finding.get("rule") or not isinstance(evidence, dict) or set(evidence) != set(RUN_EVIDENCE_KEYS):
        fail(
            f"{prefix}.harmless: needs a rule and {{command, expect, observed}} evidence, "
            "because a harmless bug is a shown one"
        )
    check_cap(f"{prefix}.harmless", "harmless", reason)


def check_patch(prefix: str, finding: dict[str, object]) -> None:
    """Check `patch_path` and `patch_sha256`, which come together.

    Args:
        prefix: Path of the finding, used in errors.
        finding: The finding object.
    """
    has_path = "patch_path" in finding
    has_digest = "patch_sha256" in finding
    if has_path != has_digest:
        fail(f"{prefix}: patch_path and patch_sha256 must come together")
    if has_path and not is_absolute(finding["patch_path"]):
        fail(f"{prefix}.patch_path: must be an absolute path, got {finding['patch_path']!r}")
    if has_digest and not (
        isinstance(finding["patch_sha256"], str) and SHA256_PATTERN.fullmatch(finding["patch_sha256"])
    ):
        fail(f"{prefix}.patch_sha256: must be 64 lowercase hex characters, got {finding['patch_sha256']!r}")


def check_evidence_required(prefix: str, finding: dict[str, object]) -> None:
    """Require evidence on a block finding unless its rule is exempt.

    Exempt rules start with `spec.` or are `finalize-test-failure`, `full-test-failure`, or `mcp-unavailable`.

    Args:
        prefix: Path of the finding, used in errors.
        finding: The finding object.
    """
    if finding["severity"] != "block" or "evidence" in finding:
        return
    rule = finding.get("rule")
    if isinstance(rule, str) and (rule.startswith(EVIDENCE_EXEMPT_PREFIX) or rule in EVIDENCE_EXEMPT_RULES):
        return
    fail(f"{prefix}: a block finding needs evidence unless its rule starts with 'spec.' or is an exempt rule")


def check_finding(idx: int, finding: object) -> None:
    """Check one finding object.

    Args:
        idx: Position of the finding in the `findings` list, used in errors.
        finding: The parsed finding value.

    Returns:
        None when the finding is structurally well-formed. Exits 1 through
        `fail` otherwise. A `message` over its cap is recorded in `cap_violations`.
    """
    prefix = f"findings[{idx}]"
    if not isinstance(finding, dict):
        fail(f"{prefix}: must be an object, got {type(finding).__name__}")
    keys = set(finding.keys())
    missing = REQUIRED_FINDING - keys
    if missing:
        fail(f"{prefix}: missing required keys: {sorted(missing)}")
    unknown = keys - REQUIRED_FINDING - OPTIONAL_FINDING
    if unknown:
        fail(f"{prefix}: unknown keys: {sorted(unknown)}")
    if finding["severity"] not in SEVERITIES:
        fail(f"{prefix}.severity: expected one of {sorted(SEVERITIES)}, got {finding['severity']!r}")
    if not isinstance(finding["file"], str) or not finding["file"]:
        fail(f"{prefix}.file: must be a non-empty string")
    if not isinstance(finding["message"], str) or not finding["message"]:
        fail(f"{prefix}.message: must be a non-empty string")
    check_cap(f"{prefix}.message", "message", finding["message"])
    if finding["severity"] == "block" and not finding.get("rule"):
        fail(f"{prefix}.rule: a block finding needs a non-empty rule")
    if "line" in finding and (
        not isinstance(finding["line"], int) or isinstance(finding["line"], bool) or finding["line"] < 1
    ):
        fail(f"{prefix}.line: must be a positive integer, got {finding['line']!r}")
    for opt in ("rule", "suggested_fix", "reference"):
        if opt in finding and not isinstance(finding[opt], str):
            fail(f"{prefix}.{opt}: must be a string, got {type(finding[opt]).__name__}")
    if "rule" in finding and not finding["rule"].strip():
        fail(f"{prefix}.rule: must be a non-empty string when present")
    if "evidence" in finding:
        check_evidence(prefix, finding["evidence"])
    check_scope(prefix, finding)
    check_owner_reason(prefix, finding)
    check_harmless(prefix, finding)
    check_patch(prefix, finding)
    check_evidence_required(prefix, finding)


def finding_items(data: dict[str, object]) -> list[dict[str, object]]:
    """Return the findings of a validated block as a typed list.

    Args:
        data: A top-level object already accepted by `check_top` and whose
            findings all passed `check_finding`.

    Returns:
        The `findings` list, narrowed to a list of dicts.
    """
    findings = data["findings"]
    if not isinstance(findings, list):
        fail("findings: must be a list")
    return [f for f in findings if isinstance(f, dict)]


def check_consistency(data: dict[str, object]) -> None:
    """Check that the verdict matches the worst finding severity.

    Args:
        data: A top-level object already accepted by `check_top`.
    """
    severities = [f["severity"] for f in finding_items(data)]
    has_block = "block" in severities
    has_warn = "warn" in severities
    verdict = data["verdict"]
    if has_block and verdict != "block":
        fail(f"verdict mismatch: findings contain a 'block' severity but verdict is {verdict!r}; expected 'block'")
    if not has_block and has_warn and verdict != "warn":
        fail(f"verdict mismatch: findings contain 'warn' but no 'block', so verdict must be 'warn'; got {verdict!r}")
    if not has_block and not has_warn and verdict != "clean":
        fail(f"verdict mismatch: no 'block' or 'warn' findings, so verdict must be 'clean'; got {verdict!r}")


FINDING_KEY_ORDER = (
    "severity",
    "owner_reason",
    "file",
    "line",
    "rule",
    "message",
    "evidence",
    "harmless",
    "scope",
    "sites",
    "sites_command",
    "suggested_fix",
    "patch_path",
    "patch_sha256",
    "reference",
)
TOP_DISPATCH_KEYS = ("batch", "tree", "probes_dir")


def canonicalize(data: dict[str, object]) -> dict[str, object]:
    """Rebuild a validated block with keys in canonical order.

    Args:
        data: A block that passed every check.

    Returns:
        A new dict with top-level and finding keys in schema order.
    """
    canon_findings: list[dict[str, object]] = []
    canon: dict[str, object] = {
        "validator": data["validator"],
        "verdict": data["verdict"],
        "iter": data["iter"],
    }
    for key in TOP_DISPATCH_KEYS:
        if key in data:
            canon[key] = data[key]
    canon["findings"] = canon_findings
    for f in finding_items(data):
        canon_findings.append({key: f[key] for key in FINDING_KEY_ORDER if key in f})
    if "notes" in data:
        canon["notes"] = data["notes"]
    return canon


USAGE = "usage: validate-findings.py [--batch NAME | --batch=NAME] [PATH | -]   (default: stdin)"


def parse_args(argv: list[str]) -> tuple[str, str | None]:
    """Read the source and the optional `--batch` name by hand.

    Args:
        argv: The arguments after the program name.

    Returns:
        The source (a path, or `-` for stdin) and the batch name, or None without the flag.
    """
    source: str | None = None
    batch: str | None = None
    args = iter(argv)
    for arg in args:
        if arg == "--batch":
            batch = next(args, None)
            if not batch:
                fail(f"--batch needs a name; {USAGE}")
        elif arg.startswith("--batch="):
            batch = arg.removeprefix("--batch=")
            if not batch:
                fail(f"--batch needs a name; {USAGE}")
        elif arg.startswith("-") and arg != "-":
            fail(f"unknown option {arg!r}; {USAGE}")
        elif source is None:
            source = arg
        else:
            fail(USAGE)
    return source or "-", batch


def strip_fence(raw: str) -> str:
    """Remove one code fence that wraps the whole input.

    Args:
        raw: The input text.

    Returns:
        The lines between the fences when the first non-blank line starts with three backticks and the last
        non-blank line is a run of three or more backticks alone; otherwise the input unchanged.
    """
    lines = raw.strip().splitlines()
    if len(lines) >= 2 and lines[0].startswith("```") and re.fullmatch(r"`{3,}", lines[-1].strip()):
        return "\n".join(lines[1:-1])
    return raw


def main() -> None:
    source, batch = parse_args(sys.argv[1:])
    try:
        raw = sys.stdin.read() if source == "-" else Path(source).read_text()
    except OSError as e:
        fail(f"cannot read {source!r}: {e}")
    try:
        data = json.loads(strip_fence(raw))
    except json.JSONDecodeError as e:
        fail(f"input is not valid JSON: {e}")
    data = check_top(data)
    check_consistency(data)
    if batch is not None:
        problems = dispatch_problems(data, batch)
        if problems:
            sys.stderr.write(f"validate-findings: the block is not tied to this dispatch (batch {batch!r}):\n")
            for problem in problems:
                sys.stderr.write(f"  {problem}\n")
            sys.exit(4)
    if cap_violations:
        sys.stderr.write("validate-findings: length caps exceeded; shorten these and run again:\n")
        for violation in cap_violations:
            sys.stderr.write(f"  {violation}\n")
        sys.exit(3)
    canon = canonicalize(data)
    sys.stdout.write(json.dumps(canon, indent=2, sort_keys=False) + "\n")


if __name__ == "__main__":
    main()
