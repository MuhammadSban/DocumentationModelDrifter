# checks that drifter.yml, the reusable workflow adopters call, holds the hardening rules of step 7.6 and
# the shape step 4.2 gives it: read-only token, no persisted credentials, event values only through env:,
# a short timeout, one uploaded file, --base, the report and upload kept on failure, a hash-checked install,
# no secrets, the image's Python and advisory by default (ACT-3). Pins by SHA: test_supply_chain_pins.py.

from __future__ import annotations

import copy
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "drifter.yml"
DOCKERFILE = REPO / "Dockerfile"
INSTALL = "Install drifter, hash-checked"


def load() -> dict:
    # reads drifter.yml; PyYAML reads the key on as True
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def image_python() -> str:
    # reads the Python version from the Dockerfile's FROM python:X.Y.Z-... line
    line = next(line for line in DOCKERFILE.read_text(encoding="utf-8").splitlines() if line.startswith("FROM python:"))
    return line.split(":", 1)[1].split("-", 1)[0]


def _steps(workflow: dict) -> list[dict]:
    # lists every step of every job
    return [step for job in workflow.get("jobs", {}).values() for step in job.get("steps", [])]


def _runs(workflow: dict, text: str) -> list[dict]:
    # lists the steps whose run script holds the text
    return [step for step in _steps(workflow) if text in step.get("run", "")]


def _uses(workflow: dict, action: str) -> list[dict]:
    # lists the steps that use the action, whatever its pin
    return [step for step in _steps(workflow) if step.get("uses", "").startswith(action + "@")]


def rule_breaks(workflow: dict) -> list[str]:
    # names each rule the workflow breaks; an empty list means all hold
    breaks = []
    call = (workflow.get(True) or {}).get("workflow_call")
    if list(workflow.get(True) or {}) != ["workflow_call"] or call is None:
        breaks.append("only on workflow_call")
        call = call or {}
    inputs = call.get("inputs") or {}
    if (inputs.get("advisory") or {}).get("default") is not True:
        breaks.append("advisory by default")
    if "secrets" in call or "secrets." in yaml.safe_dump(workflow):
        breaks.append("no secrets")
    if workflow.get("permissions") != {"contents": "read"} or any(
        job.get("permissions") not in (None, {"contents": "read"}) for job in workflow.get("jobs", {}).values()
    ):
        breaks.append("read-only permissions")
    checkouts = _uses(workflow, "actions/checkout")
    if not checkouts or any((step.get("with") or {}).get("persist-credentials") is not False for step in checkouts):
        breaks.append("persist-credentials false")
    if any("${{" in step.get("run", "") for step in _steps(workflow)):
        breaks.append("event values only through env")
    if not workflow.get("jobs") or any(
        not isinstance(job.get("timeout-minutes"), int) or job["timeout-minutes"] > 10
        for job in workflow["jobs"].values()
    ):
        breaks.append("timeout of 10 minutes or less")
    uploads = _uses(workflow, "actions/upload-artifact")
    if len(uploads) != 1 or any(
        c in str((uploads[0].get("with") or {}).get("path", "*")) for c in "*?[\n"
    ):
        breaks.append("upload one file")
    if len(uploads) != 1 or uploads[0].get("if") != "always()":
        breaks.append("upload always")
    checks = _runs(workflow, "drifter check")
    if len(checks) != 1 or "--base" not in checks[0]["run"]:
        breaks.append("--base passed")
    reports = _runs(workflow, "drifter report")
    if len(reports) != 1 or not str(reports[0].get("if", "")).startswith("always()"):
        breaks.append("report always")
    installs = [step for step in _steps(workflow) if step.get("name") == INSTALL]
    if len(installs) != 1 or not all(flag in installs[0].get("run", "") for flag in ("--require-hashes", "--no-deps")):
        breaks.append("hash-checked install")
    pythons = _uses(workflow, "actions/setup-python")
    if len(pythons) != 1 or str((pythons[0].get("with") or {}).get("python-version")) != image_python():
        breaks.append("the image's Python")
    return breaks


def test_drifter_yml_holds_every_rule() -> None:
    assert image_python().count(".") == 2
    assert rule_breaks(load()) == []


def _set(workflow: dict, find, change) -> dict:
    # changes the first step find matches, in a copy
    planted = copy.deepcopy(workflow)
    step = next(step for step in _steps(planted) if find(step))
    change(step)
    return planted


def _with(key, value):
    # sets one with: value of a step
    return lambda step: step.setdefault("with", {}).__setitem__(key, value)


PLANTED = {
    "persist-credentials false": lambda w: _set(w, lambda s: s.get("uses", "").startswith("actions/checkout@"), _with("persist-credentials", True)),
    "read-only permissions": lambda w: {**w, "permissions": {"contents": "write"}},
    "event values only through env": lambda w: _set(w, lambda s: "drifter check" in s.get("run", ""), lambda s: s.__setitem__("run", s["run"] + " ${{ github.head_ref }}")),
    "timeout of 10 minutes or less": lambda w: {**w, "jobs": {k: {**j, "timeout-minutes": 360} for k, j in w["jobs"].items()}},
    "upload one file": lambda w: _set(w, lambda s: s.get("uses", "").startswith("actions/upload-artifact@"), _with("path", "repo/**")),
    "upload always": lambda w: _set(w, lambda s: s.get("uses", "").startswith("actions/upload-artifact@"), lambda s: s.pop("if")),
    "--base passed": lambda w: _set(w, lambda s: "drifter check" in s.get("run", ""), lambda s: s.__setitem__("run", s["run"].replace("--base", "--repo"))),
    "report always": lambda w: _set(w, lambda s: "drifter report" in s.get("run", ""), lambda s: s.pop("if")),
    "hash-checked install": lambda w: _set(w, lambda s: s.get("name") == INSTALL, lambda s: s.__setitem__("run", s["run"].replace("--require-hashes", ""))),
    "no secrets": lambda w: {**w, True: {"workflow_call": {**w[True]["workflow_call"], "secrets": {"token": {"required": True}}}}},
    "the image's Python": lambda w: _set(w, lambda s: s.get("uses", "").startswith("actions/setup-python@"), _with("python-version", "3.12")),
    "advisory by default": lambda w: {**w, True: {"workflow_call": {**w[True]["workflow_call"], "inputs": {**w[True]["workflow_call"]["inputs"], "advisory": {"type": "boolean", "default": False}}}}},
    "only on workflow_call": lambda w: {**w, True: {**w[True], "pull_request_target": None}},
}


@pytest.mark.parametrize("rule", sorted(PLANTED))
def test_each_planted_break_is_named(rule) -> None:
    workflow = load()
    assert rule_breaks(workflow) == []
    assert rule in rule_breaks(PLANTED[rule](workflow))


# --- the step that holds drifter-src to the workflow's own commit, run as the runner runs it

OWN_COMMIT = "Check drifter is the workflow's own commit"


@pytest.fixture
def own_commit(tmp_path):
    # runs the step's script beside a drifter-src checked out at the commit an annotated tag names,
    # and returns its exit code for one value of job.workflow_sha
    if sys.platform == "win32" or shutil.which("bash") is None:
        pytest.skip("the step is a bash script, and the workflow runs on ubuntu-latest")
    src = tmp_path / "drifter-src"
    src.mkdir()

    def git(*args) -> str:
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@x", *args], cwd=src, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "first")
    first = git("rev-parse", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "release")
    git("tag", "-a", "v9", "-m", "release")
    shas = {"commit": git("rev-parse", "HEAD"), "tag": git("rev-parse", "v9"), "other": first, "empty": ""}
    assert shas["tag"] != shas["commit"]
    script = next(step for step in _steps(load()) if step.get("name") == OWN_COMMIT)["run"]

    def run(which: str) -> int:
        # GitHub runs a run: script as bash -e
        return subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, capture_output=True,
                              env={**os.environ, "WORKFLOW_SHA": shas[which]}).returncode

    return run


def test_the_own_commit_step_passes_for_a_commit_sha_and_for_an_annotated_tag(own_commit) -> None:
    # an annotated tag gives job.workflow_sha the tag's own object, not the commit (uses: ...@v1.2.0 failed on it)
    assert own_commit("commit") == 0
    assert own_commit("tag") == 0


def test_the_own_commit_step_fails_for_another_commit_and_for_no_sha(own_commit) -> None:
    assert own_commit("other") != 0
    assert own_commit("empty") != 0
