# checks that CI's actions and the image's base are pinned by content, not by a movable tag (threat T24, step 7.4)

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
DOCKERFILE = REPO / "Dockerfile"

USES = re.compile(r"^\s*-?\s*uses:\s*['\"]?([^\s'\"#]+)", re.MULTILINE)
BY_SHA = re.compile(r"@[0-9a-f]{40}$")
FROM = re.compile(r"^\s*FROM\s+(\S+)", re.MULTILINE | re.IGNORECASE)
BY_DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")


def unpinned_actions(text: str) -> list[str]:
    # names each action a workflow uses by anything but a 40-character commit SHA; a local ./ action has no ref
    return [ref for ref in USES.findall(text) if not ref.startswith("./") and not BY_SHA.search(ref)]


def unpinned_bases(text: str) -> list[str]:
    # names each FROM image a Dockerfile takes without a sha256 digest
    return [image for image in FROM.findall(text) if not BY_DIGEST.search(image)]


def test_every_workflow_pins_its_actions_by_sha() -> None:
    files = sorted(WORKFLOWS.glob("*.y*ml"))
    assert files
    assert {f.name: unpinned_actions(f.read_text(encoding="utf-8")) for f in files} == {f.name: [] for f in files}


def test_the_dockerfile_pins_its_base_by_digest() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert FROM.findall(text)
    assert unpinned_bases(text) == []


def test_an_action_by_tag_is_reported() -> None:
    planted = "    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/setup-python@" + "a" * 40 + " # v6\n"
    assert unpinned_actions(planted) == ["actions/checkout@v4"]


def test_a_base_by_tag_is_reported() -> None:
    digest = "sha256:" + "b" * 64
    planted = f"FROM python:3.12-slim\nFROM python:3.12-slim@{digest}\n"
    assert unpinned_bases(planted) == ["python:3.12-slim"]
