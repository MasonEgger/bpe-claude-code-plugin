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
MODEL_TIERS_PATH = REPO_ROOT / "bpe" / "references" / "model-tiers.md"
VALIDATE_FINDINGS = REPO_ROOT / "bpe" / "scripts" / "validate-findings.py"

EXPECTED_HEADINGS = [
    "Roles",
    "What a Claim Is",
    "Dispatch Fields",
    "Plan Mode",
    "Spec Mode",
    "Comparing a Goals Entry Against the Code",
    "Rules and Severity",
    "Report",
    "Probes",
    "What the Dispatching Skill Does",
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


def test_the_protocol_has_exactly_the_ten_sections_in_order() -> None:
    headings = re.findall(r"^## (.+)$", protocol_text(), re.MULTILINE)

    assert headings == EXPECTED_HEADINGS


def test_rules_and_severity_names_each_rule_and_the_no_warn_sentence() -> None:
    body = section(protocol_text(), "Rules and Severity")

    for rule in ("claim.false", "claim.unnamed-file", "claim.section-rule", "claim.entry-drift", "claim.unverified"):
        assert f"`{rule}`" in body, rule
    assert "The claim checker emits no `warn`." in body


def test_the_example_findings_blocks_pass_validate_findings() -> None:
    blocks = findings_blocks(protocol_text())

    assert len(blocks) >= 2
    verdicts = []
    for body in blocks:
        parsed = json.loads(body)
        assert parsed["validator"] == "bpe:claim-checker"
        verdicts.append(parsed["verdict"])
        result = subprocess.run(
            [sys.executable, str(VALIDATE_FINDINGS)],
            input=body,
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


@pytest.mark.parametrize("heading", ["Shipped Tiers"])
def test_model_tiers_names_the_claim_checker(heading: str) -> None:
    text = MODEL_TIERS_PATH.read_text(encoding="utf-8")

    assert "`claim-checker`" in section(text, heading)
    tables = re.split(r"^### ", text, flags=re.MULTILINE)[1]
    first_cells = [line.split("|")[1].strip() for line in tables.splitlines() if line.startswith("| ")]
    assert any("`claim-checker`" in cell for cell in first_cells)
