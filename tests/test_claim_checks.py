# ABOUTME: Checks the claim check protocol reference and the claim-checker agent.
# ABOUTME: Pins the section list, rule names, dispatch fields, and that the example blocks pass validate-findings.py.
"""Structure checks for bpe/references/claim-check-protocol.md and bpe/agents/claim-checker.md."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PROTOCOL_PATH = REPO_ROOT / "bpe" / "references" / "claim-check-protocol.md"
VALIDATOR_PROTOCOL_PATH = REPO_ROOT / "bpe" / "references" / "validator-protocol.md"
AGENT_PATH = REPO_ROOT / "bpe" / "agents" / "claim-checker.md"
READER_PATH = REPO_ROOT / "bpe" / "agents" / "code-reader.md"
MODEL_TIERS_PATH = REPO_ROOT / "bpe" / "references" / "model-tiers.md"
VALIDATE_FINDINGS = REPO_ROOT / "bpe" / "scripts" / "validate-findings.py"

EXPECTED_HEADINGS = [
    "Roles",
    "What a Claim Is",
    "Evidence",
    "Dispatch Fields",
    "The Code Reader",
    "Plan Mode",
    "Spec Mode",
    "Comparing a Goals Entry Against the Code",
    "Rules and Severity",
    "Report",
    "Probes",
    "What the Dispatching Skill Does",
    "The Archive Check",
]
FINDINGS_FENCE = re.compile(r"^```findings\n(.*?)^```$", re.DOTALL | re.MULTILINE)


def protocol_text() -> str:
    """Return the claim check protocol, failing the test when the file is missing."""
    assert PROTOCOL_PATH.is_file(), f"{PROTOCOL_PATH} does not exist"
    return PROTOCOL_PATH.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """Return the body of one level-2 section, up to the next level-2 heading."""
    marker = f"\n## {heading}\n"
    assert marker in text, f"no section {heading!r}"
    return text.split(marker, 1)[1].split("\n## ", 1)[0]


def findings_blocks(text: str) -> list[str]:
    """Return the bodies of every fenced block tagged findings."""
    return FINDINGS_FENCE.findall(text)


def test_the_protocol_has_exactly_the_thirteen_sections_in_order() -> None:
    headings = re.findall(r"^## (.+)$", protocol_text(), re.MULTILINE)

    assert headings == EXPECTED_HEADINGS


def test_rules_and_severity_names_each_rule_and_the_no_warn_sentence() -> None:
    body = section(protocol_text(), "Rules and Severity")

    for rule in (
        "claim.false",
        "claim.unnamed-file",
        "claim.section-rule",
        "claim.entry-drift",
        "claim.unverified",
        "claim.doc-drift",
    ):
        assert f"`{rule}`" in body, rule
    assert "The claim checker emits no `warn`." in body


def test_the_example_findings_blocks_pass_validate_findings() -> None:
    blocks = findings_blocks(protocol_text())

    assert len(blocks) >= 2
    verdicts = []
    for position, body in enumerate(blocks):
        parsed = json.loads(body)
        assert parsed["validator"] == "bpe:claim-checker"
        verdicts.append(parsed["verdict"])
        # The first block keeps its fence lines, as the agent returns it.
        stdin = f"```findings\n{body}```\n" if position == 0 else body
        result = subprocess.run(
            [sys.executable, str(VALIDATE_FINDINGS)],
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
    assert "block" in verdicts
    clean = [json.loads(body) for body in blocks if json.loads(body)["verdict"] == "clean"]
    assert clean
    assert any(
        [(finding["severity"], finding["rule"], finding["owner_reason"]) for finding in block["findings"]]
        == [("info", "claim.unverified", "environment")]
        for block in clean
    )


def test_dispatch_fields_names_each_field() -> None:
    body = section(protocol_text(), "Dispatch Fields")

    for field in (
        "Mode:",
        "Draft:",
        "Spec:",
        "Entries:",
        "Bullets:",
        "Docs:",
        "Iteration:",
        "Rewritten steps:",
        "Previous findings:",
    ):
        assert f"`{field}`" in body, field


def test_the_validator_protocol_extends_environment_to_the_claim_checker() -> None:
    text = VALIDATOR_PROTOCOL_PATH.read_text(encoding="utf-8")

    assert "The claim checker's `claim.unverified` finding carries this reason too" in text


def agent_text() -> str:
    """Return the claim-checker agent file, failing the test when it is missing."""
    assert AGENT_PATH.is_file(), f"{AGENT_PATH} does not exist"
    return AGENT_PATH.read_text(encoding="utf-8")


def test_the_agent_frontmatter_pins_opus_and_removes_the_edit_tools() -> None:
    lines = agent_text().splitlines()

    assert lines[0] == "---"
    frontmatter = lines[1 : lines.index("---", 1)]
    for line in ("name: claim-checker", "model: opus", "disallowedTools: Write, Edit, NotebookEdit"):
        assert line in frontmatter, line


def test_the_agent_body_points_at_the_protocol_and_both_modes() -> None:
    text = agent_text()

    assert "${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md" in text
    assert "mode=plan" in text
    assert "mode=spec" in text
    assert "validate-findings.py" in text


def test_the_agent_dispatches_no_agents_and_uses_no_network() -> None:
    text = agent_text()

    assert "No agent dispatch" in text
    assert "no network" in text.lower()


def test_the_protocol_stops_when_the_tree_check_fails_outside_a_git_repo() -> None:
    text = PROTOCOL_PATH.read_text()

    assert "exits non-zero before the dispatch (not a git repository)" in text
    assert "names `git init`, dispatches nothing, and writes nothing" in text


@pytest.mark.parametrize("heading", ["Shipped Tiers"])
def test_model_tiers_names_the_claim_checker(heading: str) -> None:
    text = MODEL_TIERS_PATH.read_text(encoding="utf-8")

    assert "`claim-checker`" in section(text, heading)
    tables = re.split(r"^### ", text, flags=re.MULTILINE)[1]
    first_cells = [line.split("|")[1].strip() for line in tables.splitlines() if line.startswith("| ")]
    assert any("`claim-checker`" in cell for cell in first_cells)


PLAN_SKILL_PATH = REPO_ROOT / "bpe" / "skills" / "plan" / "SKILL.md"
BRAINSTORM_SKILL_PATH = REPO_ROOT / "bpe" / "skills" / "brainstorm" / "SKILL.md"
RETROFIT_SKILL_PATH = REPO_ROOT / "bpe" / "skills" / "retrofit" / "SKILL.md"
PROTOCOL_REF = "${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md"


def skill_text(path: Path) -> str:
    """Return a skill file's text."""
    return path.read_text(encoding="utf-8")


def level2_headings(text: str) -> list[str]:
    """Return the level-2 headings of a Markdown text, in order."""
    return re.findall(r"^## (.+)$", text, re.MULTILINE)


def test_plan_skill_has_the_claims_pass_between_batch_boundaries_and_output_format() -> None:
    headings = level2_headings(skill_text(PLAN_SKILL_PATH))

    assert "Claims Pass" in headings
    assert headings.index("Batch Boundaries") < headings.index("Claims Pass") < headings.index("Output Format")


def test_plan_claims_pass_names_the_checker_and_its_fields() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Claims Pass")

    for needle in ("bpe:claim-checker", "Mode: plan", PROTOCOL_REF, "goal-state.py tree", "Check first:"):
        assert needle in body, needle


def test_plan_claims_pass_holds_the_three_kinds_sentence() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Claims Pass")

    assert (
        "The pass looks for three kinds of plan error: a false claim about existing code, "
        "a change that reaches files the step does not name, and an instruction that breaks "
        "a rule of the section it edits."
    ) in body


def test_plan_claims_pass_caps_dispatches_and_has_no_skip_flag() -> None:
    text = skill_text(PLAN_SKILL_PATH)

    claims = section(text, "Claims Pass")
    assert "three checker dispatches at most" in claims
    assert "review, confirm, confirm" in claims
    assert "--no-check" not in text


def test_plan_output_format_drafts_in_a_scratch_directory() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Output Format")

    assert "mktemp -d" in body
    assert "Store the plan in @plan.md" not in skill_text(PLAN_SKILL_PATH)


def test_plan_description_mentions_the_claim_check() -> None:
    text = skill_text(PLAN_SKILL_PATH)
    description = next(line for line in text.splitlines() if line.startswith("description:"))

    assert "before plan.md is written" in description
    assert "existing code" in description


def test_brainstorm_has_the_drift_check_between_mode_and_blindspot() -> None:
    headings = level2_headings(skill_text(BRAINSTORM_SKILL_PATH))

    assert "Drift Check (Merge Mode)" in headings
    assert (
        headings.index("Mode: New Spec or Merge")
        < headings.index("Drift Check (Merge Mode)")
        < headings.index("Step 0: Blindspot pass")
    )


def test_brainstorm_drift_check_names_the_checker_and_its_fields() -> None:
    body = section(skill_text(BRAINSTORM_SKILL_PATH), "Drift Check (Merge Mode)")

    for needle in (
        "bpe:claim-checker",
        "Mode: spec",
        "Entries:",
        "Bullets:",
        PROTOCOL_REF,
        "goal-state.py tree",
        "Known gap:",
    ):
        assert needle in body, needle


def test_brainstorm_drift_check_needs_the_table_and_has_no_skip_flag() -> None:
    text = skill_text(BRAINSTORM_SKILL_PATH)
    body = section(text, "Drift Check (Merge Mode)")

    assert "no Feature Status table" in body
    assert "--no-check" not in text


def test_brainstorm_merge_bullet_and_decisions_name_the_drift_check() -> None:
    text = skill_text(BRAINSTORM_SKILL_PATH)

    assert "Drift Check" in section(text, "Mode: New Spec or Merge")
    assert "drift-check answer" in section(text, "Recording Decisions")
    description = next(line for line in text.splitlines() if line.startswith("description:"))
    assert "against the code" in description


def test_the_comparison_wording_lives_in_one_markdown_file() -> None:
    phrase = "against whether the gap is still open"
    holders = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "bpe").rglob("*.md")
        if phrase in path.read_text(encoding="utf-8")
    ]

    assert holders == ["bpe/references/claim-check-protocol.md"]


def test_retrofit_resync_points_at_the_comparison_rule() -> None:
    text = skill_text(RETROFIT_SKILL_PATH)

    assert PROTOCOL_REF in text
    assert "Comparing a Goals Entry Against the Code" in text
    assert "dispatches no checker" in text
    assert "no longer exists" in text or "still exists" in text
    assert "no entry covers" in text


def test_plan_confirm_pass_carries_mode_and_draft() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Claims Pass")
    confirm = next(line for line in body.splitlines() if line.startswith("Confirm:"))

    for field in ("Mode: plan", "Draft:", "Iteration: 2", "Iteration: 3", "Rewritten steps:", "Previous findings:"):
        assert field in confirm, field


def test_the_lessons_command_is_gone_from_the_plugin_and_the_readme() -> None:
    assert not (REPO_ROOT / "bpe" / "skills" / "lessons").exists()

    holders = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in [*(REPO_ROOT / "bpe").rglob("*.md"), REPO_ROOT / "README.md"]
        if "/bpe:lessons" in path.read_text(encoding="utf-8")
    ]

    assert holders == []


def test_no_skill_or_reference_names_lessons_md_as_a_file() -> None:
    for relative in ("bpe/skills/handoff/SKILL.md", "bpe/references/session-management.md"):
        text = (REPO_ROOT / relative).read_text(encoding="utf-8")
        assert text.count("lessons.md") == 0, relative


SESSION_MANAGEMENT_PATH = REPO_ROOT / "bpe" / "references" / "session-management.md"


def archive_routine_text() -> str:
    """Return the plan skill's Archive routine, from its heading to the end of the flag-handling section."""
    text = skill_text(PLAN_SKILL_PATH)
    assert "### Archive routine\n" in text, "no Archive routine"
    return text.split("### Archive routine\n", 1)[1].split("\n## ", 1)[0]


def test_the_archive_routine_dispatches_the_checker_in_spec_mode_over_the_branch_base() -> None:
    body = archive_routine_text()

    for needle in (
        "bpe:claim-checker",
        "Mode: spec",
        "Bullets: none",
        "goal-state.py base",
        "goal-state.py tree",
        PROTOCOL_REF,
        "The Archive Check",
        "Docs:",
    ):
        assert needle in body, needle


def test_the_archive_check_runs_for_every_plan_and_has_no_skip_flag() -> None:
    body = archive_routine_text()

    assert "no flag" in body
    assert "did not converge" in body
    assert "--no-check" not in skill_text(PLAN_SKILL_PATH)
    assert "--skip-check" not in skill_text(PLAN_SKILL_PATH)
    assert "a checker that fails twice" in body.lower()


def test_the_archive_routine_rewrites_a_sentence_the_item_replaces() -> None:
    body = archive_routine_text()

    assert "replaces" in body
    assert "never left beside the new one" in body


def test_the_protocol_names_the_archive_as_a_dispatcher() -> None:
    text = protocol_text()
    opening = text.split("\n## ", 1)[0]

    assert "`/bpe:plan --archive`" in opening
    assert "`/bpe:plan --archive`" in section(text, "Roles")


def test_the_archive_check_section_says_which_entries_and_what_each_finding_does() -> None:
    body = section(protocol_text(), "The Archive Check")

    for needle in (
        "Planned (ITEM):",
        "Feature Status",
        "git diff --name-only",
        "goal-state.py base",
        "`Bullets:` is `none`",
        "scratch spec",
        "Spec wrong",
        "Code wrong",
        "Known gap:",
        "no issue tracks it yet",
        "claim.unverified",
        "did not converge",
    ):
        assert needle in body, needle


def test_plan_archives_names_the_check_and_the_rewrite() -> None:
    body = section(SESSION_MANAGEMENT_PATH.read_text(encoding="utf-8"), "Plan Archives")

    assert "claim" in body.lower()
    assert "The Archive Check" in body
    assert "never left beside the new one" in body


def test_plan_archives_places_notes_entries_beside_the_change_summary() -> None:
    text = SESSION_MANAGEMENT_PATH.read_text(encoding="utf-8")
    body = section(text, "Plan Archives")

    assert "beside the change summary" in body
    for old in ("beside the diff", "go through the diff", "no diff places"):
        assert old not in body, old
    assert "waits for the user's confirmation" not in text


def test_the_archive_check_covers_claude_md() -> None:
    body = section(protocol_text(), "The Archive Check")

    for needle in ("`Docs:`", "`claim.doc-drift`", "Writing CLAUDE.md"):
        assert needle in body, needle
    assert re.search(r"when `base` exits 1,? every paragraph of each", body)


def test_the_plan_skill_archive_routine_rewrites_claude_md_after_the_spec_write() -> None:
    body = archive_routine_text()

    assert "Docs:" in body
    assert "Writing CLAUDE.md" in body
    assert "after the spec write" in body


def test_the_plan_skill_claims_pass_rewrites_claude_md_before_the_draft_moves() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Claims Pass")

    assert "Writing CLAUDE.md" in body
    assert "after the last checker dispatch and before the draft is moved to the repo root" in body


def test_the_checker_agent_names_docs_in_inputs() -> None:
    assert "`Docs:`" in section(agent_text(), "Inputs")


def test_the_claim_checker_agent_names_the_archive() -> None:
    text = agent_text()

    assert text.count("/bpe:plan --archive") >= 2


EVIDENCE_NOT_EVIDENCE = "CLAUDE.md, the spec, a list of names, and a read from earlier in the session are not evidence."


def test_evidence_section_states_each_citation_rule() -> None:
    body = section(protocol_text(), "Evidence")

    for needle in (
        "`path:line`",
        "only",
        "every",
        "the one",
        "no other",
        "nowhere",
        "hit count",
        "`Check first:`",
        EVIDENCE_NOT_EVIDENCE,
    ):
        assert needle in body, needle
    assert "where the code was when the plan was written" in body


def test_the_code_reader_section_names_its_fields_files_and_report() -> None:
    body = section(protocol_text(), "The Code Reader")

    for field in ("Section:", "Scope:", "Evidence file:", "Need:"):
        assert f"`{field}`" in body, field
    for heading in ("## Quotes", "## Commands", "## Absent", "## CLAUDE.md"):
        assert f'"{heading}"' in body, heading
    for line in ("Evidence:", "Quotes:"):
        assert f"`{line}" in body, line
    assert "never a summary" in body
    assert "outside the repo" in body


def test_the_protocol_opening_and_roles_name_the_code_reader() -> None:
    text = protocol_text()

    assert "`bpe:code-reader`" in text.split("\n## ", 1)[0]
    assert "`bpe:code-reader`" in section(text, "Roles")


def test_the_evidence_rule_is_stated_once() -> None:
    for path in (PLAN_SKILL_PATH, AGENT_PATH):
        assert EVIDENCE_NOT_EVIDENCE not in path.read_text(encoding="utf-8"), path


def reader_text() -> str:
    """Return the code-reader agent file, failing the test when it is missing."""
    assert READER_PATH.is_file(), f"{READER_PATH} does not exist"
    return READER_PATH.read_text(encoding="utf-8")


def test_the_reader_frontmatter_pins_opus_and_removes_the_edit_tools() -> None:
    lines = reader_text().splitlines()

    assert lines[0] == "---"
    frontmatter = lines[1 : lines.index("---", 1)]
    for line in ("name: code-reader", "model: opus", "disallowedTools: Write, Edit, NotebookEdit"):
        assert line in frontmatter, line


def test_the_reader_has_bash_and_no_web_tool() -> None:
    lines = reader_text().splitlines()
    frontmatter = lines[1 : lines.index("---", 1)]
    tools = next(line for line in frontmatter if line.startswith("tools:"))

    assert "Bash" in tools
    assert "WebFetch" not in tools
    assert "WebSearch" not in tools


def test_the_reader_tree_check_is_one_before_and_one_after_the_group() -> None:
    body = section(protocol_text(), "The Code Reader")

    assert "once before the group of reader dispatches and once after it" in body


def test_the_reader_body_points_at_the_protocol_sections() -> None:
    text = reader_text()

    assert "${CLAUDE_PLUGIN_ROOT}/references/claim-check-protocol.md" in text
    assert "## The Code Reader" in text
    assert "## Evidence" in text


def test_the_reader_dispatches_no_agents_uses_no_network_and_never_summarizes() -> None:
    text = reader_text()

    assert "No agent dispatch" in text
    assert "no network" in text.lower()
    assert "never a summary" in text


def test_the_reader_names_its_fields_and_report_lines() -> None:
    text = reader_text()

    for needle in ("`Section:`", "`Scope:`", "`Evidence file:`", "`Need:`", "`Evidence:", "`Quotes:"):
        assert needle in text, needle


def test_model_tiers_names_the_code_reader() -> None:
    text = MODEL_TIERS_PATH.read_text(encoding="utf-8")

    assert "`code-reader`" in section(text, "Shipped Tiers")
    tables = re.split(r"^### ", text, flags=re.MULTILINE)[1]
    first_cells = [line.split("|")[1].strip() for line in tables.splitlines() if line.startswith("| ")]
    assert any("`code-reader`" in cell for cell in first_cells)


def test_dispatch_fields_and_plan_mode_use_three_passes_and_citations() -> None:
    text = protocol_text()
    fields = section(text, "Dispatch Fields")
    plan_mode = section(text, "Plan Mode")

    assert "`Iteration:` is 1, or 2 or 3 for a confirm pass" in fields
    assert "your iteration N block" in fields
    assert "in full on a cold dispatch" in fields
    assert "open the cited line first" in plan_mode
    assert "`claim.false`" in plan_mode
    assert "run that command" in plan_mode
    assert "run a search of your own" in plan_mode
    assert "never reported as `claim.unverified` for lacking one" in plan_mode
    assert "iteration 2 or 3" in plan_mode
    assert "`Rewritten steps:` names, and nothing else" in plan_mode


def test_no_line_under_bpe_holds_the_two_pass_wording() -> None:
    holders = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "bpe").rglob("*")
        if path.is_file() and "1, or 2 for a confirm" in path.read_text(encoding="utf-8", errors="ignore")
    ]

    assert holders == []


def test_plan_skill_never_loads_the_whole_spec() -> None:
    text = skill_text(PLAN_SKILL_PATH)
    what_to_plan = section(text, "What to Plan")

    assert "@spec.md" not in text
    assert "check-artifacts.py spec.md --slice" in what_to_plan
    assert "never the whole spec" in what_to_plan
    assert "the whole spec to" not in text


def test_plan_finds_the_item_before_it_reads_the_slice() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "What to Plan")

    assert "item's name is found before the slice is read" in body
    assert body.index("Planned (") < body.index("--slice")


def test_plan_builds_the_scratch_spec_from_a_copy() -> None:
    text = skill_text(PLAN_SKILL_PATH)
    caching = text.split("### Caching results to spec.md\n", 1)[1].split("\n## ", 1)[0]

    assert "cp spec.md" in caching
    assert "edit" in caching


def test_tool_discovery_prints_the_project_overview_with_sed() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Tool discovery")

    assert "sed -n '/^## Project overview$/,/^## /p' spec.md" in body


def test_plan_has_code_evidence_between_batch_boundaries_and_claims_pass() -> None:
    headings = level2_headings(skill_text(PLAN_SKILL_PATH))

    assert headings.index("Batch Boundaries") < headings.index("Code Evidence") < headings.index("Claims Pass")


def test_plan_code_evidence_names_the_reader_and_its_fields() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Code Evidence")

    for needle in ("bpe:code-reader", "Section:", "Scope:", "Evidence file:", "goal-state.py tree", PROTOCOL_REF):
        assert needle in body, needle
    for needle in ("every section", "at once", "one section at a time", "`Need:`"):
        assert needle in body, needle
    assert "reads source only for a lookup of a few lines" in body


def test_plan_code_evidence_points_at_the_protocol_without_restating_the_word_list() -> None:
    body = section(skill_text(PLAN_SKILL_PATH), "Code Evidence")

    assert '"## Evidence"' in body
    assert '"only", "every", "the one", "no other"' not in body


def test_plan_description_names_the_reader() -> None:
    description = next(line for line in skill_text(PLAN_SKILL_PATH).splitlines() if line.startswith("description:"))

    assert "reader agent" in description
    assert "before plan.md is written" in description
    assert "existing code" in description


def test_plan_templates_cite_their_notes() -> None:
    text = skill_text(PLAN_SKILL_PATH)

    assert "**NOTE**: [What the existing code does, each sentence with its `path:line`; see Code Evidence]" in text
    assert "**NOTE**: [Optional context, cited the same way]" in text


def test_plan_claims_pass_rewrites_from_quotes_and_settles_leftovers() -> None:
    text = skill_text(PLAN_SKILL_PATH)
    body = section(text, "Claims Pass")

    assert "only after the reader has quoted the code at the finding and whatever the new approach leans on" in body
    assert "gets its sentence corrected to what the finding's `observed` text shows" in body
    assert "is listed in the closing message" in body
    assert "only when the correction changes what the step builds" in body
    assert "numbered `0.`" in body
    assert "two checker dispatches" not in text
    assert "rewrite the step from the finding's evidence" not in text.lower()
