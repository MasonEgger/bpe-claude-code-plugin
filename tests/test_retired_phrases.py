# ABOUTME: Guards against retired wording coming back into the plugin, the README, or CLAUDE.md.
# ABOUTME: Reads tests/retired-phrases.txt and scans text files line by line, case-insensitively.
"""Retired-phrase guard.

The scan is line-based: a phrase split across two lines is not matched.
"""

from collections.abc import Iterable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PHRASES_FILE = Path(__file__).resolve().parent / "retired-phrases.txt"
SCANNED_SUFFIXES = frozenset({".md", ".tmpl", ".py", ".json"})
ROOTS = (REPO_ROOT / "bpe", REPO_ROOT / "README.md", REPO_ROOT / "CLAUDE.md")


def load_phrases(path: Path) -> list[str]:
    """Return the phrases in a list file, skipping blank lines and # comments."""
    phrases: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            phrases.append(line)
    return phrases


def _files(roots: Iterable[Path]) -> Iterable[Path]:
    for root in roots:
        if root.is_file():
            if root.suffix in SCANNED_SUFFIXES:
                yield root
        elif root.is_dir():
            for path in sorted(root.rglob("*")):
                if path.is_file() and path.suffix in SCANNED_SUFFIXES:
                    yield path


def find_retired(roots: Iterable[Path], phrases: Iterable[str]) -> list[tuple[Path, int, str]]:
    """Return (path, line number, phrase) for every retired phrase found under the roots."""
    lowered = [(phrase, phrase.lower()) for phrase in phrases]
    hits: list[tuple[Path, int, str]] = []
    for path in _files(roots):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            text = line.lower()
            hits.extend((path, number, phrase) for phrase, needle in lowered if needle in text)
    return hits


def test_finds_a_phrase_with_path_and_line(tmp_path: Path) -> None:
    doc = tmp_path / "a.md"
    doc.write_text("fine\nthis is retired wording\n", encoding="utf-8")
    assert find_retired([tmp_path], ["retired wording"]) == [(doc, 2, "retired wording")]


def test_match_is_case_insensitive(tmp_path: Path) -> None:
    doc = tmp_path / "a.md"
    doc.write_text("NEVER runs tests\n", encoding="utf-8")
    assert find_retired([tmp_path], ["never runs tests"]) == [(doc, 1, "never runs tests")]


def test_files_outside_roots_and_other_types_are_ignored(tmp_path: Path) -> None:
    inside = tmp_path / "in"
    inside.mkdir()
    (tmp_path / "out.md").write_text("bad phrase\n", encoding="utf-8")
    (inside / "notes.txt").write_text("bad phrase\n", encoding="utf-8")
    (inside / "ok.json").write_text('{"k": "bad phrase"}\n', encoding="utf-8")
    hits = find_retired([inside], ["bad phrase"])
    assert [hit[0].name for hit in hits] == ["ok.json"]


def test_blank_and_comment_lines_are_skipped(tmp_path: Path) -> None:
    listing = tmp_path / "phrases.txt"
    listing.write_text("# header\n\nfirst phrase\n  \n# another\nsecond phrase\n", encoding="utf-8")
    assert load_phrases(listing) == ["first phrase", "second phrase"]


def test_a_phrase_split_across_two_lines_is_not_matched(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("never runs\ntests\n", encoding="utf-8")
    assert find_retired([tmp_path], ["never runs tests"]) == []


def test_repo_has_no_retired_phrases() -> None:
    hits = find_retired(ROOTS, load_phrases(PHRASES_FILE))
    report = "\n".join(f"{path.relative_to(REPO_ROOT)}:{number}: {phrase}" for path, number, phrase in hits)
    assert not hits, f"retired phrases found:\n{report}"
