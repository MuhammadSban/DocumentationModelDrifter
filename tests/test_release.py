# checks what the tagged release promises: one version everywhere (REL-1), the root README's adopt
# section (REL-2) and the release notes' known limits

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from GitHub_Connector import rules
from GitHub_Connector.settings import VERSION

REPO = Path(__file__).resolve().parents[1]
PACKAGED = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
CONSOLE = (REPO / "Source" / "Frontend" / "index.html").read_text(encoding="utf-8")


def _sample(key: str) -> str:
    # reads one key of DEMO_RUN, the sample run the console shows before any real one
    return re.search(rf'{key}:"([^"]*)"', CONSOLE.split("const DEMO_RUN", 1)[1]).group(1)


def _adopt_section() -> str:
    # cuts the adopt section out of the root README, up to the next heading of its level
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    return " ".join(readme.split("## Adopt the check", 1)[1].split("\n## ", 1)[0].split())


def test_the_package_the_service_and_the_console_sample_state_one_version() -> None:
    assert PACKAGED == VERSION == _sample("tool_version")


def test_the_console_sample_names_the_real_config_version() -> None:
    assert _sample("config_version") == rules.config_version()


def test_the_adopt_section_gives_the_three_sentences() -> None:
    # checks the line to add, that drift only warns at first, and how to make the check block (REL-2)
    section = _adopt_section()
    assert f"uses: MuhammadSban/DocumentationModelDrifter/.github/workflows/drifter.yml@v{PACKAGED}" in section
    assert "Drift only warns until you set `advisory: false`" in section
    assert "To make the check required" in section


def test_the_adopt_section_gives_the_three_warnings() -> None:
    # checks the lines the threat model sends to this section for T01, T33 and T40
    section = _adopt_section()
    assert "An author email is a claim, not proof" in section and "rely on GitHub review" in section
    assert "Always give the base" in section
    assert "Protect the caller workflow file" in section


def test_the_release_notes_state_the_known_limits() -> None:
    # checks the two limits the release ships with: the forged author email, and what a plain pip install pins
    notes = " ".join((REPO / "docs" / "releases" / f"v{PACKAGED}.md").read_text(encoding="utf-8").split())
    assert "forged author email" in notes and "D7.4" in notes
    assert "`jsonschema` unpinned" in notes and "requirements-cli.txt" in notes
