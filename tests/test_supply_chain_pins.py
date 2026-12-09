# checks that CI's actions and the image's base are pinned by content, not by a movable tag (threat T24, step 7.4)

from __future__ import annotations

import re
import tomllib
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


CLI_LOCK = REPO / "requirements-cli.txt"
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==\S+")
HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}")


def locked(text: str) -> dict[str, int]:
    # maps each requirement of a uv lock to how many sha256 hashes follow it; an unpinned line maps to -1
    found: dict[str, int] = {}
    name = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            pin = PIN.match(line)
            name = pin.group(1).lower() if pin else line.split()[0]
            found[name] = 0 if pin else -1
        elif name is not None and found[name] >= 0:
            found[name] += len(HASH.findall(line))
    return found


def test_the_action_lock_pins_every_package_by_hash() -> None:
    # step 7.7: the Action installs only what this file names, each with its hashes (T23)
    found = locked(CLI_LOCK.read_text(encoding="utf-8"))
    assert found
    assert {name: count for name, count in found.items() if count < 1} == {}


def test_the_action_lock_holds_every_dependency_and_the_build_backend() -> None:
    # names pyproject's dependencies and its build backend, so --no-deps --no-build-isolation needs nothing unlocked
    project = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    wanted = [PIN.match(d).group(1) if PIN.match(d) else d for d in project["project"]["dependencies"]]
    wanted += [r.split(">")[0].split("=")[0] for r in project["build-system"]["requires"]]
    assert wanted
    found = locked(CLI_LOCK.read_text(encoding="utf-8"))
    assert [name for name in wanted if name.lower() not in found] == []


def test_an_unhashed_or_unpinned_lock_line_is_reported() -> None:
    planted = "a==1 \\\n    --hash=sha256:" + "c" * 64 + "\nb==2\nc>=3\n"
    assert locked(planted) == {"a": 1, "b": 0, "c>=3": -1}


def test_an_action_by_tag_is_reported() -> None:
    planted = "    steps:\n      - uses: actions/checkout@v4\n      - uses: actions/setup-python@" + "a" * 40 + " # v6\n"
    assert unpinned_actions(planted) == ["actions/checkout@v4"]


def test_a_base_by_tag_is_reported() -> None:
    digest = "sha256:" + "b" * 64
    planted = f"FROM python:3.12-slim\nFROM python:3.12-slim@{digest}\n"
    assert unpinned_bases(planted) == ["python:3.12-slim"]
