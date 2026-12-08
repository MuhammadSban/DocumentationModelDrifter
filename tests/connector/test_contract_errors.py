# checks the contract's error answers that were checked only live before (pod-contract.md section 7, step 9.1):
# a short SHA, 400 for malformed input, 404 for unknown commits and run ids, and nothing saved on any of them

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from GitHub_Connector import api
from GitHub_Connector.settings import get_settings

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = json.loads((ROOT / "docs" / "contract" / "model-golden-outputs.json").read_text(encoding="utf-8"))
REPOSITORY = GOLDEN["fixture_repo"]
L2 = next(c for c in GOLDEN["cases"] if c["case"] == "L2")["request"]["commit_id"]


def _git(cwd, *args, check=True):
    return subprocess.run(["git", "-C", str(cwd), *args], check=check, capture_output=True, text=True)


@pytest.fixture(scope="module")
def remotes(tmp_path_factory):
    # builds the model fixture once and mirrors it to the bare repo the service clones
    base = tmp_path_factory.mktemp("model-fixture")
    work = base / "build"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "model_fixture.py"), str(work)], check=True)
    bare = base / "remotes" / (REPOSITORY + ".git")
    subprocess.run(["git", "clone", "-q", "--mirror", str(work), str(bare)], check=True)
    _git(bare, "config", "uploadpack.allowFilter", "true")
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    return base / "remotes"


@pytest.fixture
def service(remotes, tmp_path, monkeypatch):
    # points the service at the mirror, with a runs folder of this case's own; yields the client and that folder
    runs_dir = tmp_path / "runs"
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", remotes.as_uri() + "/")
    monkeypatch.setenv("DRIFTER_RUNS_DIR", str(runs_dir))
    get_settings.cache_clear()
    yield TestClient(api.app), runs_dir
    get_settings.cache_clear()


def _nothing_saved(runs_dir: Path) -> bool:
    return not runs_dir.exists() or not any(runs_dir.iterdir())


def _error(resp, status: int, code: str) -> None:
    assert resp.status_code == status, resp.text
    assert resp.json()["code"] == code


def test_a_short_sha_answers_as_the_full_sha(service):
    client, _ = service
    full = client.post("/system/analyze", json={"repository": REPOSITORY, "commit_id": L2})
    short = client.post("/system/analyze", json={"repository": REPOSITORY, "commit_id": L2[:7]})

    assert full.status_code == short.status_code == 200
    assert short.json()["head_commit"] == full.json()["head_commit"] == L2
    assert short.json()["drift"] == full.json()["drift"]


def test_an_unknown_short_sha_is_404_asking_for_the_full_sha(service, remotes):
    client, runs_dir = service
    unknown = next(p for p in ("0000000", "1234567", "abcdef0")
                   if _git(remotes / (REPOSITORY + ".git"), "rev-parse", "--verify", "--quiet", p + "^{commit}",
                           check=False).returncode != 0)
    resp = client.post("/system/analyze", json={"repository": REPOSITORY, "commit_id": unknown})

    _error(resp, 404, "COMMIT_NOT_FOUND")
    assert "full 40-character SHA" in resp.json()["message"]
    assert _nothing_saved(runs_dir)


@pytest.mark.parametrize("body", [
    {"repository": REPOSITORY, "commit_id": L2, "base_commit": "nothex!"},
    {"repository": REPOSITORY, "commit_id": "xyz"},
    {"repository": REPOSITORY},
    {"repository": REPOSITORY, "commit_id": 12345},
], ids=["base-not-hex", "commit-too-short", "commit-missing", "commit-an-integer"])
def test_a_malformed_request_is_400_never_422(service, body):
    client, runs_dir = service
    resp = client.post("/system/analyze", json=body)

    _error(resp, 400, "INVALID_REQUEST")
    assert _nothing_saved(runs_dir)


def test_malformed_json_is_400_never_422(service):
    client, runs_dir = service
    resp = client.post("/system/analyze", content=b'{"repository": ', headers={"Content-Type": "application/json"})

    _error(resp, 400, "INVALID_REQUEST")
    assert _nothing_saved(runs_dir)


@pytest.mark.parametrize("analysis_id", ["an-" + "0" * 32, "an-xyz", "..%2F..%2Fetc%2Fpasswd"],
                         ids=["unknown", "malformed", "path-traversal"])
def test_an_unknown_run_id_is_404(service, analysis_id):
    client, runs_dir = service
    resp = client.get(f"/system/analysis/{analysis_id}")

    _error(resp, 404, "ANALYSIS_NOT_FOUND")
    assert _nothing_saved(runs_dir)
