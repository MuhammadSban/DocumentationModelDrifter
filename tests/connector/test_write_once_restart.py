# checks that a saved run never changes and survives a restart (AC-06, step 9.2): a second save to a saved
# id is refused, and both runs of one commit read back byte-equal after the server is killed and restarted

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from GitHub_Connector import runs
from GitHub_Connector.settings import get_settings
from Tester import pod_tests

ROOT = Path(__file__).resolve().parents[2]
MODEL = pod_tests.MODEL_REPOSITORY
ID = "an-" + "1" * 32


@pytest.fixture
def runs_dir(monkeypatch, tmp_path):
    # points the run store at a temp folder and clears the settings cache around the test
    monkeypatch.setenv("DRIFTER_RUNS_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_a_second_save_to_a_saved_id_is_refused_and_keeps_the_first_bytes(runs_dir):
    runs.save(ID, b"1")

    with pytest.raises(FileExistsError):
        runs.save(ID, b"2")

    assert runs.load(ID) == b"1"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start(env: dict, port: int) -> subprocess.Popen:
    # starts the service as the Dockerfile does, as its own process, and waits for /system/health
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "--app-dir", str(ROOT / "Source"), "GitHub_Connector.api:app",
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        env=env,
    )
    deadline = time.monotonic() + 60
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/system/health", timeout=2):
                return proc
        except OSError:
            assert proc.poll() is None, "the service exited before it answered"
            assert time.monotonic() < deadline, "the service did not start within 60 s"
            time.sleep(0.2)


def _stop(proc: subprocess.Popen) -> None:
    # kills the service with no clean shutdown, as a crash or a redeploy would
    proc.kill()
    proc.wait(timeout=30)


def _get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as resp:
        assert resp.status == 200
        return resp.read()


def _post(url: str, body: dict) -> bytes:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        assert resp.status == 200
        return resp.read()


def test_two_runs_read_back_unchanged_after_a_restart(tmp_path):
    # serves the local model fixture, so no network is needed
    fixture = tmp_path / "model"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "model_fixture.py"), str(fixture)], check=True)
    bare = tmp_path / "remotes" / (MODEL + ".git")
    subprocess.run(["git", "clone", "-q", "--mirror", str(fixture), str(bare)], check=True, timeout=300)
    for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        subprocess.run(["git", "-C", str(bare), "config", key, "true"], check=True)
    head = subprocess.run(["git", "-C", str(fixture), "rev-parse", "HEAD"], check=True, capture_output=True,
                          text=True).stdout.strip()

    env = {**os.environ, "DRIFTER_REMOTE_BASE_URL": (tmp_path / "remotes").as_uri() + "/",
           "DRIFTER_RUNS_DIR": str(tmp_path / "runs")}
    for name in ("RAILWAY_PROJECT_ID", "RAILWAY_VOLUME_MOUNT_PATH"):
        env.pop(name, None)

    port = _free_port()
    system = f"http://127.0.0.1:{port}/system"
    proc = _start(env, port)
    try:
        bodies = [_post(system + "/analyze", {"repository": MODEL, "commit_id": head}) for _ in range(2)]
    finally:
        _stop(proc)
    ids = [json.loads(b)["analysis_id"] for b in bodies]
    assert ids[0] != ids[1]

    proc = _start(env, port)
    try:
        for analysis_id, body in zip(ids, bodies):
            assert _get(f"{system}/analysis/{analysis_id}") == body
    finally:
        _stop(proc)
