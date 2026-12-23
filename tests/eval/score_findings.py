# ABOUTME: Scores a validator findings block against a seeded fixture's answer key.
# ABOUTME: Dev-only (tests/eval/ does not ship); imported by tests/eval/run_validator_eval.py.
"""Score a findings block against an answer key.

The key is a fixture's ``key.json``; only ``expected`` and ``forbidden`` are read. The block is a validator's
findings block; only ``findings`` is read, and each finding needs ``file`` and ``severity``.

Matching rules:

* An expected instance item matches a finding with the same ``file``, a ``line`` within 3 of the item's
  line, the same severity, and scope ``instance`` (the default). A finding with no line never matches.
* An expected item may carry ``min_severity``, which must equal its ``severity`` and be ``warn`` or ``block``
  (any other value, or one on an ``info`` item, is a malformed key). It then matches any finding ranked at or
  above that severity, so a ``block`` satisfies a ``warn`` item; an ``info`` never does. Without it the
  severity must be equal.
* An expected item may carry ``owner_reason`` (a string). The matched finding must then carry the same
  ``owner_reason``. A defect the run must fix is an item with severity ``warn``, so an ``info`` finding
  (an owner item, whatever its reason) never matches it, and the run misses it.
* An expected item may carry ``harmless`` (a boolean, ``warn`` items only). The matched finding must then be a
  ``warn`` that carries a non-empty ``harmless`` string, the validator's reason the defect is harmless. A ``block``
  never matches it, and neither does a ``warn`` with no ``harmless`` key.
* An expected class item matches a finding with scope ``class`` and the same severity whose ``sites`` include
  every site of the item. A site is ``path:line``, optionally followed by other text (``a.py:22 (parse)``),
  and a leading ``./`` or backtick is dropped. It is included when the finding lists the same path with a
  line within 3. A class finding that carries only
  ``sites_command`` has no sites to compare, so it always misses
  (the protocol allows it, and this scorer does not run the command).
* Each finding satisfies at most one expected item, and items are served in key order (a greedy match).
* A forbidden item is a violation when some finding is located on it, in the same file within 3 lines
  (by ``line`` or by any site), and ranks above the item's ``max_severity`` (info below warn below block).
  A ``max_severity`` of ``none`` makes any finding there a violation: the location is no finding at all.
  A finding with no line and no sites is not located. A forbidden item is reported once however many
  findings hit it.
* A forbidden item with no ``line`` covers the whole file: a finding is located on it when its ``file`` or any
  site's file is that file, whatever its line, and that includes a finding with no line.

The result is a ``Score``:

* ``matched``: ids of the expected items that matched, in key order.
* ``missed``: ids of the expected items that did not.
* ``violations``: ids of the forbidden items that were graded above their maximum.
* ``extras``: the number of findings that satisfied no expected item. Extras never fail a score.
* ``passed``: true only when nothing is missed and there are no violations.

Malformed input raises ``ScoreError``: a block or key that is not a mapping, a missing ``findings``,
``expected``, or ``forbidden`` list, a severity outside info, warn, and block, a non-integer line, or an
expected class item with no parsable site.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

LINE_TOLERANCE = 3
SEVERITY_RANK = {"info": 0, "warn": 1, "block": 2}
# A forbidden item may also cap a location at none: any finding on it ranks above this.
FORBIDDEN_RANK = {"none": -1, **SEVERITY_RANK}
SCOPES = ("instance", "class")
OWNER_REASONS = ("pre-existing-large", "decision", "environment")
# A site starts with path:line, optionally wrapped in backticks (around the whole site or only the path) or
# prefixed with any number of ./; text after the line (a function name, a note) is ignored.
SITE = re.compile(r"`?(?:\./)*([^`]+?)`?:(\d+)(?!\d)")
# The path at the start of a site or a file field, with or without a line: backticks and leading ./ are dropped.
SITE_PATH = re.compile(r"`?(?:\./)*([^`\s:]+)")


class ScoreError(ValueError):
    """The findings block or the answer key is malformed."""


@dataclass(frozen=True)
class Score:
    """The outcome of scoring one findings block.

    Attributes:
        matched: Ids of expected items a finding matched, in key order.
        missed: Ids of expected items no finding matched.
        violations: Ids of forbidden items a finding graded above their maximum.
        extras: Count of findings that matched no expected item.
    """

    matched: list[str]
    missed: list[str]
    violations: list[str]
    extras: int

    @property
    def passed(self) -> bool:
        """Say whether the findings passed the key.

        Returns:
            True when no expected item is missed and no forbidden item is violated.
        """
        return not self.missed and not self.violations


@dataclass(frozen=True)
class Site:
    """A file and line a finding or key item points at."""

    file: str
    line: int

    def near(self, other: "Site") -> bool:
        """Say whether another site is in the same file within the line tolerance.

        Args:
            other: The site to compare with.

        Returns:
            True when the files are equal and the lines differ by at most LINE_TOLERANCE.
        """
        return self.file == other.file and abs(self.line - other.line) <= LINE_TOLERANCE


@dataclass(frozen=True)
class Finding:
    """The fields of a validator finding that scoring reads."""

    severity: str
    file: str
    line: int | None
    scope: str
    sites: list[Site]
    owner_reason: str | None = None
    harmless: str | None = None
    site_files: tuple[str, ...] = ()

    def locations(self) -> list[Site]:
        """List every place the finding points at.

        Returns:
            The finding's own line (when it has one), then each of its sites.
        """
        own = [Site(self.file, self.line)] if self.line is not None else []
        return own + self.sites


@dataclass(frozen=True)
class ExpectedItem:
    """An answer-key entry a validator must report."""

    id: str
    severity: str
    file: str
    line: int
    scope: str
    sites: list[Site]
    min_severity: str | None = None
    owner_reason: str | None = None
    harmless: bool = False


@dataclass(frozen=True)
class ForbiddenItem:
    """An answer-key location a validator must not grade above max_severity."""

    id: str
    file: str
    line: int | None
    max_severity: str

    def covers(self, finding: Finding) -> bool:
        """Say whether a finding is located on this item.

        Args:
            finding: The finding to test.

        Returns:
            For an item with a line, True when one of the finding's locations is in the same file within the line
            tolerance. For an item with no line, True when the finding or any of its sites (a site with no line
            included) is in the file, the paths read without backticks and a leading ``./``.
        """
        if self.line is None:
            return any(_clean_path(path) == self.file for path in (finding.file, *finding.site_files))
        wanted = Site(self.file, self.line)
        return any(wanted.near(location) for location in finding.locations())


def _mapping(value: object, what: str) -> Mapping[str, object]:
    """Require a mapping.

    Args:
        value: The parsed JSON value.
        what: A name for the value, used in the error message.

    Returns:
        The value, typed as a mapping.

    Raises:
        ScoreError: When the value is not a mapping.
    """
    if not isinstance(value, Mapping):
        raise ScoreError(f"{what} must be a mapping, got {type(value).__name__}")
    return value


def _list(container: Mapping[str, object], key: str, what: str) -> list[object]:
    """Require a list under a key.

    Args:
        container: The mapping to read.
        key: The key to look up.
        what: A name for the container, used in the error message.

    Returns:
        The list.

    Raises:
        ScoreError: When the key is absent or holds something other than a list.
    """
    value = container.get(key)
    if not isinstance(value, list):
        raise ScoreError(f"{what} needs a list under {key!r}")
    return value


def _text(container: Mapping[str, object], key: str, what: str) -> str:
    """Require a string under a key.

    Args:
        container: The mapping to read.
        key: The key to look up.
        what: A name for the container, used in the error message.

    Returns:
        The string.

    Raises:
        ScoreError: When the key is absent or holds something other than a string.
    """
    value = container.get(key)
    if not isinstance(value, str):
        raise ScoreError(f"{what} needs a string under {key!r}")
    return value


def _integer(container: Mapping[str, object], key: str, what: str) -> int:
    """Require an integer under a key; a bool does not count.

    Args:
        container: The mapping to read.
        key: The key to look up.
        what: A name for the container, used in the error message.

    Returns:
        The integer.

    Raises:
        ScoreError: When the key is absent or holds something other than an integer.
    """
    value = container.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ScoreError(f"{what} needs an integer under {key!r}")
    return value


def _severity(container: Mapping[str, object], key: str, what: str) -> str:
    """Require a severity (info, warn, or block) under a key.

    Args:
        container: The mapping to read.
        key: The key to look up.
        what: A name for the container, used in the error message.

    Returns:
        The severity string.

    Raises:
        ScoreError: When the value is missing, not a string, or not a known severity.
    """
    value = _text(container, key, what)
    if value not in SEVERITY_RANK:
        raise ScoreError(f"{what} has severity {value!r}; expected one of {', '.join(SEVERITY_RANK)}")
    return value


def _optional_text(container: Mapping[str, object], key: str, what: str) -> str | None:
    """Read a string under a key that may be absent.

    Args:
        container: The mapping to read.
        key: The key to look up.
        what: A name for the container, used in the error message.

    Returns:
        The string, or None when the key is absent.

    Raises:
        ScoreError: When the key holds something other than a string.
    """
    return _text(container, key, what) if key in container else None


def _clean_path(text: str) -> str:
    """Drop the backticks and leading ``./`` of a path.

    Args:
        text: A file field or a site string, with or without a line.

    Returns:
        The path it starts with, or the text unchanged when it holds no path.
    """
    found = SITE_PATH.match(text)
    return found.group(1) if found else text


def _parse_site(text: str) -> Site | None:
    """Parse a leading ``path:line`` from a site string.

    Args:
        text: A site such as ``tally/by_name.py:22`` or ``tally/by_name.py:22 (totals_by_name)``.
            A leading ``./`` or backtick is dropped.

    Returns:
        The Site, or None when the text does not start with a path and an integer line.
    """
    found = SITE.match(text)
    return Site(found.group(1), int(found.group(2))) if found else None


def _parse_finding(raw: object, position: int) -> Finding:
    """Read one finding of a block.

    Args:
        raw: The parsed JSON finding.
        position: The 1-based position in the block, for error messages.

    Returns:
        The Finding. Sites that do not parse are dropped.

    Raises:
        ScoreError: When the finding is not a mapping or has a bad severity, file, line, or sites list.
    """
    what = f"finding {position}"
    item = _mapping(raw, what)
    line = item.get("line")
    if line is not None and (not isinstance(line, int) or isinstance(line, bool)):
        raise ScoreError(f"{what} has a non-integer line")
    scope = item.get("scope", "instance")
    owner_reason = item.get("owner_reason")
    harmless = item.get("harmless")
    raw_sites = item.get("sites", [])
    if not isinstance(raw_sites, list):
        raise ScoreError(f"{what} has sites that are not a list")
    parsed = [_parse_site(site) for site in raw_sites if isinstance(site, str)]
    return Finding(
        severity=_severity(item, "severity", what),
        file=_text(item, "file", what),
        line=line,
        scope=scope if isinstance(scope, str) else "instance",
        sites=[site for site in parsed if site is not None],
        owner_reason=owner_reason if isinstance(owner_reason, str) else None,
        harmless=harmless if isinstance(harmless, str) and harmless else None,
        site_files=tuple(_clean_path(site) for site in raw_sites if isinstance(site, str)),
    )


def _parse_expected(raw: object, position: int) -> ExpectedItem:
    """Read one expected item of a key.

    Args:
        raw: The parsed JSON item.
        position: The 1-based position in the key, for error messages.

    Returns:
        The ExpectedItem.

    Raises:
        ScoreError: When a field is missing or mistyped, the scope is unknown, a site does not parse, a
            class item has no sites, or owner_reason sits on a non-info item, is not one of the three reasons, or is
            missing from an info item.
    """
    what = f"expected item {position}"
    item = _mapping(raw, what)
    scope = _text(item, "scope", what)
    if scope not in SCOPES:
        raise ScoreError(f"{what} has scope {scope!r}; expected instance or class")
    sites: list[Site] = []
    for text in _list(item, "sites", what):
        site = _parse_site(text) if isinstance(text, str) else None
        if site is None:
            raise ScoreError(f"{what} has a site that is not path:line: {text!r}")
        sites.append(site)
    if scope == "class" and not sites:
        raise ScoreError(f"{what} is a class item and needs at least one site")
    min_severity = _optional_text(item, "min_severity", what)
    severity = _severity(item, "severity", what)
    owner_reason = _optional_text(item, "owner_reason", what)
    if owner_reason is not None and severity != "info":
        raise ScoreError(
            f"{what} has owner_reason {owner_reason!r} but severity {severity!r}; only info items carry one"
        )
    if owner_reason is not None and owner_reason not in OWNER_REASONS:
        raise ScoreError(f"{what} has owner_reason {owner_reason!r}; expected one of {', '.join(OWNER_REASONS)}")
    if owner_reason is None and severity == "info":
        raise ScoreError(f"{what} is an info item and needs an owner_reason")
    if min_severity is not None and min_severity not in ("warn", "block"):
        raise ScoreError(f"{what} has min_severity {min_severity!r}; expected warn or block")
    if min_severity is not None and min_severity != severity:
        raise ScoreError(f"{what} has min_severity {min_severity!r} but severity {severity!r}; they must be equal")
    harmless = item.get("harmless", False)
    if not isinstance(harmless, bool):
        raise ScoreError(f"{what} has a harmless value that is not a boolean")
    if harmless and severity != "warn":
        raise ScoreError(f"{what} has harmless but severity {severity!r}; only warn items carry it")
    return ExpectedItem(
        id=_text(item, "id", what),
        severity=severity,
        file=_text(item, "file", what),
        line=_integer(item, "line", what),
        scope=scope,
        sites=sites,
        min_severity=min_severity,
        owner_reason=owner_reason,
        harmless=harmless,
    )


def _parse_forbidden(raw: object, position: int) -> ForbiddenItem:
    """Read one forbidden item of a key.

    Args:
        raw: The parsed JSON item.
        position: The 1-based position in the key, for error messages.

    Returns:
        The ForbiddenItem.

    Raises:
        ScoreError: When a field is missing or mistyped, or max_severity is unknown.
    """
    what = f"forbidden item {position}"
    item = _mapping(raw, what)
    max_severity = _text(item, "max_severity", what)
    if max_severity not in FORBIDDEN_RANK:
        raise ScoreError(f"{what} has max_severity {max_severity!r}; expected one of {', '.join(FORBIDDEN_RANK)}")
    return ForbiddenItem(
        id=_text(item, "id", what),
        file=_text(item, "file", what),
        line=_integer(item, "line", what) if "line" in item else None,
        max_severity=max_severity,
    )


def _matches(item: ExpectedItem, finding: Finding) -> bool:
    """Decide whether a finding satisfies an expected item.

    Args:
        item: The expected item.
        finding: The finding to test.

    Returns:
        True when severity, owner reason, and scope agree and the location (a line within tolerance, or every
        site) matches.
    """
    if item.min_severity is None:
        severity_ok = finding.severity == item.severity
    else:
        severity_ok = SEVERITY_RANK[finding.severity] >= SEVERITY_RANK[item.min_severity]
    if not severity_ok or finding.scope != item.scope:
        return False
    if item.owner_reason is not None and finding.owner_reason != item.owner_reason:
        return False
    if item.harmless and (finding.severity != "warn" or finding.harmless is None):
        return False
    if item.scope == "class":
        return all(any(wanted.near(found) for found in finding.sites) for wanted in item.sites)
    return finding.line is not None and Site(finding.file, finding.line).near(Site(item.file, item.line))


def _violates(item: ForbiddenItem, finding: Finding) -> bool:
    """Decide whether a finding grades a forbidden location too high.

    Args:
        item: The forbidden item.
        finding: The finding to test.

    Returns:
        True when the finding is located on the item and ranks above its maximum severity.
    """
    return item.covers(finding) and SEVERITY_RANK[finding.severity] > FORBIDDEN_RANK[item.max_severity]


def score(block: object, key: object) -> Score:
    """Score a findings block against an answer key.

    Args:
        block: A findings block (a mapping with a ``findings`` list), as parsed from JSON.
        key: An answer key (a mapping with ``expected`` and ``forbidden`` lists), as parsed from JSON.

    Returns:
        The Score; see the module docstring for the rules.

    Raises:
        ScoreError: When the block or the key is malformed.
    """
    key_map = _mapping(key, "key")
    expected = [_parse_expected(raw, position) for position, raw in enumerate(_list(key_map, "expected", "key"), 1)]
    forbidden = [_parse_forbidden(raw, position) for position, raw in enumerate(_list(key_map, "forbidden", "key"), 1)]
    block_map = _mapping(block, "block")
    findings = [_parse_finding(raw, position) for position, raw in enumerate(_list(block_map, "findings", "block"), 1)]

    matched: list[str] = []
    missed: list[str] = []
    used: set[int] = set()
    for item in expected:
        hit = next((index for index, found in enumerate(findings) if index not in used and _matches(item, found)), None)
        if hit is None:
            missed.append(item.id)
        else:
            used.add(hit)
            matched.append(item.id)

    violations = [item.id for item in forbidden if any(_violates(item, found) for found in findings)]
    return Score(matched=matched, missed=missed, violations=violations, extras=len(findings) - len(used))
