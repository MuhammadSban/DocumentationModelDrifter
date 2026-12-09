# checks that POST /system/analyze only reads the repository it judges (step 9.3, REQ-03, AC-04, AC-09):
# the served bare repository keeps its refs and objects, and the L8 code that writes a file beside
# itself is never run, in the clone, the working folder or the runs folder

import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from GitHub_Connector import api
from GitHub_Connector.settings import get_settings
from read_only import snapshot
from Tester import pod_tests

ROOT = Path(__file__).resolve().parents[2]
MODEL = pod_tests.MODEL_REPOSITORY
MARKER = "l8-code-was-run.txt"


def test_an_analysis_leaves_the_served_repository_unchanged(tmp_path, monkeypatch):
    work = tmp_path / "model"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "model_fixture.py"), str(work)], check=True)
    bare = tmp_path / "remotes" / (MODEL + ".git")
    subprocess.run(["git", "clone", "-q", "--mirror", str(work), str(bare)], check=True)
    for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        subprocess.run(["git", "-C", str(bare), "config", key, "true"], check=True)
    l8 = subprocess.run(["git", "-C", str(work), "rev-parse", "L8^{commit}"], check=True, capture_output=True,
                        text=True).stdout.strip()
    runs_dir = tmp_path / "runs"
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", (tmp_path / "remotes").as_uri() + "/")
    monkeypatch.setenv("DRIFTER_RUNS_DIR", str(runs_dir))
    # puts the service's clone under tmp_path, so the marker search below covers it
    monkeypatch.setenv("DRIFTER_CLONE_DIR", str(tmp_path / "clones"))
    get_settings.cache_clear()
    before = snapshot(bare, worktree=False)

    try:
        resp = TestClient(api.app).post("/system/analyze", json={"repository": MODEL, "commit_id": l8})
    finally:
        get_settings.cache_clear()

    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "SUCCESS"
    assert snapshot(bare, worktree=False) == before
    assert not list(tmp_path.rglob(MARKER))
    assert not (Path.cwd() / "src" / MARKER).exists()
