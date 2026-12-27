# ABOUTME: Tests that every skill write to spec.md goes through scratch, check, and the Writing spec.md rule.
# ABOUTME: Reads the skill and reference Markdown, as tests/test_issue_format.py reads the issue template.
"""Pin the scratch, check, and move path for spec.md writes in the skills that edit an existing spec."""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RETROFIT = REPO_ROOT / "bpe" / "skills" / "retrofit" / "SKILL.md"
PLAN = REPO_ROOT / "bpe" / "skills" / "plan" / "SKILL.md"
BRAINSTORM = REPO_ROOT / "bpe" / "skills" / "brainstorm" / "SKILL.md"
INIT = REPO_ROOT / "bpe" / "skills" / "init" / "SKILL.md"
GOAL = REPO_ROOT / "bpe" / "skills" / "goal" / "SKILL.md"
SESSION_MANAGEMENT = REPO_ROOT / "bpe" / "references" / "session-management.md"

MARKERS = (
    "<scratch-dir>/spec.md",
    "check-artifacts.py <scratch-dir>/spec.md",
    "Writing spec.md",
)
GH_ISSUE_PATH = REPO_ROOT / "bpe" / "skills" / "gh-issue" / "SKILL.md"
SPEC_WRITERS = (BRAINSTORM, RETROFIT, GH_ISSUE_PATH, PLAN, INIT)


def slice_from(path: Path, start: str, stop: re.Pattern[str]) -> str:
    """Return the text of a Markdown file from a start line up to the next stop match.

    Args:
        path: The Markdown file.
        start: The text that begins the slice; the first occurrence is used.
        stop: A pattern for the first line that ends the slice, searched after the start.

    Returns:
        The slice, from the start text up to but not including the stop match, or to the end of the file.
    """
    text = path.read_text(encoding="utf-8")
    begin = text.index(start)
    rest = text[begin + len(start) :]
    end = stop.search(rest)
    return text[begin : begin + len(start) + (end.start() if end else len(rest))]


def retrofit_step_5() -> str:
    return slice_from(RETROFIT, "5. **Write spec.md at the repo root.**", re.compile(r"\n6\. |\n## "))


def test_the_reference_states_the_spec_write_rule_once() -> None:
    text = SESSION_MANAGEMENT.read_text(encoding="utf-8")
    section = slice_from(SESSION_MANAGEMENT, "\n## Writing spec.md\n", re.compile(r"\n## "))

    assert text.count("\n## Writing spec.md\n") == 1
    assert "git status --porcelain --ignored -- spec.md" in section
    assert "no question" in section
    assert "exits 0 and prints nothing" in section
    assert "an ignored one" in section
    assert "fails" in section
    assert "/bpe:review spec" in section
    assert "/bpe:apply-review" in section


def test_the_reference_states_the_claude_md_write_rule_once_after_the_spec_rule() -> None:
    text = SESSION_MANAGEMENT.read_text(encoding="utf-8")
    section = slice_from(SESSION_MANAGEMENT, "\n## Writing CLAUDE.md\n", re.compile(r"\n## "))

    assert text.count("\n## Writing CLAUDE.md\n") == 1
    assert text.index("\n## Writing spec.md\n") < text.index("\n## Writing CLAUDE.md\n")
    assert text.index("\n## Writing CLAUDE.md\n") < text.index("\n## Decisions File (decisions.md)\n")
    for needle in (
        "git status --porcelain --ignored --",
        "no question",
        "asks one yes/no",
        "the code is taken as the right side",
        "every CLAUDE.md in the repo",
    ):
        assert needle in section, needle
    assert ".claude/rules/" in section
    assert "not covered" in section or "no file under `.claude/rules/`" in section


def test_every_skill_that_writes_an_existing_spec_names_the_rule() -> None:
    for path in SPEC_WRITERS:
        assert "Writing spec.md" in path.read_text(encoding="utf-8"), path.parent.name


def test_no_skill_moves_a_spec_only_after_the_user_confirms() -> None:
    removed = (
        "move it over spec.md only after the user confirms",
        "that step runs only after the user confirms the diff",
        "run the step only after the user confirms",
        "run only after the user confirms the diff",
        "replaces the file only after the user confirms a diff",
        "replaces it after a confirmed diff",
        "written only after the step 5 diff of the spec is confirmed",
        "only after the user confirms the spec diff",
        "move only after the user confirms",
        "On the user's confirmation, write the new spec over spec.md",
    )
    for path in (REPO_ROOT / "bpe" / "skills").glob("*/SKILL.md"):
        text = path.read_text(encoding="utf-8")
        for sentence in removed:
            assert sentence not in text, (path.parent.name, sentence)
    assert "only after the user confirms the spec diff" not in SESSION_MANAGEMENT.read_text(encoding="utf-8")


def test_the_archive_refuses_on_uncommitted_plan_files() -> None:
    command = "git status --porcelain -- plan.md todo.md .ai-sessions/notes.md"
    routine = slice_from(PLAN, "### Archive routine", re.compile(r"\n### |\n## "))
    reference = slice_from(SESSION_MANAGEMENT, "## Plan Archives", re.compile(r"\n## "))

    for text in (routine, reference):
        assert command in text
        assert "uncommitted" in text


def test_retrofit_still_asks_before_each_write_the_spec_rule_does_not_cover() -> None:
    text = RETROFIT.read_text(encoding="utf-8")

    assert "remove the three groups?" in text
    assert "one confirmation per section" in text
    assert "Replace only the files the user confirms." in text
    assert "The legacy line is added only when the user chooses it" in text


def test_retrofit_vendoring_and_archive_moves_follow_the_spec_write() -> None:
    step = retrofit_step_5()
    migration = slice_from(RETROFIT, "2. Classify what maps nowhere.", re.compile(r"\n3\. "))

    assert "Vendoring writes" in step
    assert "when the spec write asked and got a no" in step
    assert "when the spec write asked and got a no" in migration


def test_plan_caches_tool_candidates_through_a_scratch_spec() -> None:
    section = slice_from(PLAN, "### Caching results to spec.md", re.compile(r"\n##"))

    for marker in MARKERS:
        assert marker in section, marker


def test_the_section_order_names_external_tool_candidates() -> None:
    section = slice_from(SESSION_MANAGEMENT, "## Spec Section Order (spec.md)", re.compile(r"\n## "))

    assert "## External tool candidates" in section
    assert "optional" in section
    assert "directly after `## Available tooling`" in section


def test_retrofit_step_1_no_longer_says_step_5_overwrites_the_file() -> None:
    assert "step 5 overwrites the file" not in RETROFIT.read_text(encoding="utf-8")


def test_init_records_the_verification_command_through_a_scratch_spec() -> None:
    step = slice_from(INIT, "4. Verification command.", re.compile(r"\n\n"))

    for marker in MARKERS:
        assert marker in step, marker
    assert "got a no, leave spec.md as it is" in step


def test_init_may_run_the_tools_its_spec_write_needs() -> None:
    allowed = next(line for line in INIT.read_text(encoding="utf-8").splitlines() if line.startswith("allowed-tools:"))

    for tool in ("Bash(mktemp:*)", "Bash(diff:*)", "Bash(python3:*)", "Bash(mv:*)", "Bash(cp:*)"):
        assert tool in allowed, tool


LEGACY_LINE = "<!-- bpe-spec: legacy -->"


def test_the_reference_holds_the_legacy_line_and_the_new_rules() -> None:
    text = SESSION_MANAGEMENT.read_text(encoding="utf-8")

    assert LEGACY_LINE in text
    for rule in (
        "spec-section-missing",
        "planned-unknown-item",
        "upcoming-unplanned",
        "upcoming-item-name",
        "roadmap-upcoming-missing",
        "status-row-no-entry",
        "entry-no-status-row",
        "status-open-work",
        "spec-legacy",
    ):
        assert f"`{rule}`" in text, rule


def test_the_available_tooling_section_defines_the_quick_pair_and_the_cascade() -> None:
    text = SESSION_MANAGEMENT.read_text(encoding="utf-8")
    start = text.index("## Available Tooling Section (spec.md)")
    section = text[start : text.index("\n## ", start + 1)]

    assert "`**Quick command:**`" in section
    assert "`**Full command paths:**`" in section
    assert "`tooling-quick-pair`" in section
    cascade = section[section.index("pre-flight resolves") :]
    assert cascade.index("this field first") < cascade.index("manifest autodetect") < cascade.index("asking the user")


def test_brainstorm_sends_later_items_to_deferred() -> None:
    saving = slice_from(BRAINSTORM, "5. `## Roadmap / phase log`", re.compile(r"\n6\. "))

    assert "and nothing else" in saving
    assert "go in `**Deferred:**`" in saving


def test_brainstorm_and_retrofit_never_write_the_legacy_line() -> None:
    for path in (BRAINSTORM, RETROFIT):
        assert "never writes the legacy line" in path.read_text(encoding="utf-8"), path.name


def test_retrofit_resync_names_both_repairs() -> None:
    resync = slice_from(RETROFIT, "## Resync Mode", re.compile(r"\n### "))

    assert "rebuild Goals into entries" in resync
    assert "add the legacy line `<!-- bpe-spec: legacy -->` under the `# ` title and change nothing else" in resync
    assert "only when the user chooses it" in resync


def test_only_retrofit_holds_the_legacy_line_text() -> None:
    holders = {
        path.parent.name
        for path in (REPO_ROOT / "bpe" / "skills").glob("*/SKILL.md")
        if LEGACY_LINE in path.read_text(encoding="utf-8")
    }

    assert holders <= {"retrofit"}


def test_plan_checks_the_spec_before_reading_goals() -> None:
    section = slice_from(PLAN, "## What to Plan", re.compile(r"\n## Honor"))

    assert section.index("check-artifacts.py spec.md") < section.index("Goals has a `### Feature Status` table")
    assert "name `/bpe:retrofit --resync` as the fix, write no plan.md, and stop" in section


def test_plan_fold_in_leaves_none_when_the_last_item_goes() -> None:
    assert "the list reads `- none`" in PLAN.read_text(encoding="utf-8")


GH_ISSUE = REPO_ROOT / "bpe" / "skills" / "gh-issue" / "SKILL.md"
BPE_README = REPO_ROOT / "bpe" / "README.md"


def test_the_reference_states_the_spec_routes_once() -> None:
    text = SESSION_MANAGEMENT.read_text(encoding="utf-8")
    routes = slice_from(SESSION_MANAGEMENT, "- **Spec routes**", re.compile(r"\n- \*\*Checker"))

    assert text.count("- **Spec routes**") == 1
    assert "pre-0.7" in routes
    assert "the legacy line means nothing" in routes
    assert "the table decides" in routes
    assert "`/bpe:init` stops" in routes


def test_plan_has_a_route_for_a_pre_0_7_spec_and_a_table_decides_the_fold_in() -> None:
    text = PLAN.read_text(encoding="utf-8")
    section = slice_from(PLAN, "## What to Plan", re.compile(r"\n## Honor"))
    fold_in = next(line for line in text.splitlines() if "The fold-in. Run this edit only when" in line)

    assert "pre-0.7" in section
    assert "legacy spec" not in fold_in
    assert "a spec without the table" in fold_in
    assert "(legacy spec)" not in text


def test_gh_issue_plan_route_checks_the_spec_and_routes_a_pre_0_7_spec() -> None:
    route = slice_from(GH_ISSUE, "- **Plan route**", re.compile(r"\n\n|\n[^ \n-]"))

    assert "check-artifacts.py" in route
    assert "pre-0.7" in route


def test_brainstorm_merge_mode_routes_a_pre_0_7_spec_as_before() -> None:
    merge = slice_from(BRAINSTORM, "- Present: merge mode.", re.compile(r"\n\n"))

    assert "pre-0.7" in merge


def test_init_stops_on_a_spec_that_already_fails_the_checker() -> None:
    step = slice_from(INIT, "4. Verification command.", re.compile(r"\n\n"))

    assert "already fails the checker" in step
    assert "/bpe:retrofit --resync" in step


def test_the_legacy_repair_restores_the_section_order_and_a_rebuild_removes_the_line() -> None:
    resync = slice_from(RETROFIT, "## Resync Mode", re.compile(r"\n### "))
    reference = SESSION_MANAGEMENT.read_text(encoding="utf-8")

    assert "restores the canonical section order" in resync
    assert "removes the legacy line" in resync
    assert "removes the legacy line" in reference


def test_the_readme_describes_the_second_stop_as_the_hook_prints_it() -> None:
    text = BPE_README.read_text(encoding="utf-8")

    assert "a one-line message" not in text
    assert "names each file that still fails" in text


def test_every_description_of_the_legacy_repair_names_the_section_order_exception() -> None:
    intro = "\n".join(RETROFIT.read_text(encoding="utf-8").splitlines()[:16])
    gate = slice_from(BPE_README, "## Artifact Gate", re.compile(r"\n## "))

    assert "restoring the canonical section order" in intro
    assert "restoring the canonical section order" in gate
    assert "leave the spec as it is" not in gate


def test_the_gh_issue_brainstorm_route_names_the_pre_0_7_case() -> None:
    route = slice_from(GH_ISSUE, "- **Brainstorm route**", re.compile(r"\n   - \*\*Plan route"))

    assert "pre-0.7" in route
    assert "/bpe:retrofit --resync" in route


def test_the_readme_lines_about_the_legacy_line_hold_one_sentence() -> None:
    for line in BPE_README.read_text(encoding="utf-8").splitlines():
        if "bpe-spec: legacy" in line:
            assert ". A " not in line, line


def test_the_reference_words_the_pre_0_7_legacy_line_once() -> None:
    text = SESSION_MANAGEMENT.read_text(encoding="utf-8")

    assert "the legacy line means nothing on it" not in text
    assert "On a pre-0.7 spec the legacy line means nothing:" in text


GH_ISSUE = REPO_ROOT / "bpe" / "skills" / "gh-issue" / "SKILL.md"
APPLY_REVIEW = REPO_ROOT / "bpe" / "skills" / "apply-review" / "SKILL.md"
DECISIONS_RULES = ("decision-uncited", "decision-unknown", "decisions-format")
# A checker call on a placeholder path (a scratch directory or the edited file), not on the literal spec.md.
SCRATCH_CHECK = re.compile(r"check-artifacts\.py (<[^>\s]+>/spec\.md|<edited-file>)([^`]*)`")
SCRATCH_CHECKS_PER_SKILL = {
    BRAINSTORM: 1,
    RETROFIT: 2,
    PLAN: 2,
    GH_ISSUE: 1,
    APPLY_REVIEW: 1,
    INIT: 1,
}


def test_the_reference_defines_the_decisions_file_and_the_three_rules() -> None:
    section = slice_from(SESSION_MANAGEMENT, "## Decisions File (decisions.md)", re.compile(r"\n## "))

    for rule in DECISIONS_RULES:
        assert rule in section, rule
    assert "`.ai-sessions/decisions-pending.md`" in section
    assert "Supersedes:" in section
    assert "Withdraws:" in section
    assert "- `.ai-sessions/decisions.md`" in SESSION_MANAGEMENT.read_text(encoding="utf-8")


def test_brainstorm_and_retrofit_record_answers_and_withdraw_dropped_decisions() -> None:
    for skill in (BRAINSTORM, RETROFIT):
        text = skill.read_text(encoding="utf-8")
        for needle in (".ai-sessions/decisions-pending.md", ".ai-sessions/decisions.md", "Withdraws:"):
            assert needle in text, (skill.parent.name, needle)


def test_every_scratch_spec_check_passes_decisions_after_the_spec_path() -> None:
    for skill, expected in SCRATCH_CHECKS_PER_SKILL.items():
        text = skill.read_text(encoding="utf-8")
        checks = SCRATCH_CHECK.findall(text)

        assert len(checks) == expected, (skill.parent.name, checks)
        for _, flags in checks:
            assert flags.lstrip().startswith("--decisions "), (skill.parent.name, flags)


def test_goal_resolves_the_spec_line_before_the_manifest_and_records_the_mode() -> None:
    text = GOAL.read_text(encoding="utf-8")
    section = text[text.index("## Step 1: Pre-Flight Checks") : text.index("## Step 2:")]

    assert section.index("`**Verification command:**`") < section.index("`pyproject.toml` present")
    assert "goal-state.py set mode=" in text
    assert "`**Quick command:**` in the spec never fills either" in section


def test_init_reads_the_spec_line_first_and_does_not_offer_the_quick_pair() -> None:
    step = slice_from(INIT, "4. Verification command.", re.compile(r"\n\n"))

    assert step.index("**Verification command:**") < step.index("`pyproject.toml`")
    assert "does not offer `**Quick command:**` or `**Full command paths:**`" in step


def test_brainstorm_offers_the_quick_pair_only_on_a_slow_check() -> None:
    text = BRAINSTORM.read_text(encoding="utf-8")

    assert "`**Quick command:**`" in text
    assert "`**Full command paths:**`" in text
    assert "the full check is slow" in text
    assert "With no such statement, do not ask" in text


def test_retrofit_offers_the_quick_pair_in_new_spec_mode_and_resync() -> None:
    text = RETROFIT.read_text(encoding="utf-8")
    new_spec = text[text.index("4. **Shortened Q&A.**") : text.index("5. **Write spec.md at the repo root.**")]
    resync = text[text.index("## Resync Mode") : text.index("## Old Records")]

    for part in (new_spec, resync):
        assert "`**Quick command:**`" in part
        assert "`**Full command paths:**`" in part
        assert "version matrix" in part
        assert "end-to-end" in part


def test_no_skill_says_goal_falls_back_to_the_verification_command_field() -> None:
    for path in (BRAINSTORM, RETROFIT):
        assert "falls back to this field" not in path.read_text(encoding="utf-8"), path.name


def test_the_quick_pair_part_proposes_the_full_command_in_both_skills_and_the_reference() -> None:
    text = RETROFIT.read_text(encoding="utf-8")
    resync = text[text.index("## Resync Mode") : text.index("## Old Records")]
    new_spec = text[text.index("4. **Shortened Q&A.**") : text.index("5. **Write spec.md at the repo root.**")]
    brainstorm = BRAINSTORM.read_text(encoding="utf-8")
    reference = SESSION_MANAGEMENT.read_text(encoding="utf-8")
    start = reference.index("- **Verification command field**")
    field = reference[start : reference.index("- **Quick command and full", start)]

    for part in (brainstorm, new_spec, resync):
        assert "propose the full command" in part
    assert "written too when absent" in resync
    assert "quick pair" in field


def test_resync_step_4_names_the_quick_pair_offer_as_an_exception() -> None:
    step = slice_from(RETROFIT, "4. Ask only about contradictions", re.compile(r"\n5\. "))

    assert "quick pair" in step
