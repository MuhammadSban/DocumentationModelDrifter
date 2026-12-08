# runs the whole pod suite (T-01 to T-33) against our own service on 127.0.0.1, as the course autograder's tester
# does against the deployed one, so CI catches a broken route before Railway deploys it (step 9.1, ruling D9.4)

import json
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

import pytest
import uvicorn

from fixture_access import skip_offline
from GitHub_Connector.settings import get_settings
from Tester import pod_tests

ROOT = Path(__file__).resolve().parents[2]
TEAM16 = pod_tests.REPOSITORY
MODEL = pod_tests.MODEL_REPOSITORY
EXPECTED_SKIPS = ["T-18", "T-19", "T-20"]

# skips offline only when CI is unset; in CI an unreachable fixture fails (ruling D9.4)
pytestmark = skip_offline(TEAM16)


def _mirror(source: str, bare: Path) -> None:
    # mirrors a repository into the remotes folder and lets the service's blobless clone fetch any SHA from it
    subprocess.run(["git", "clone", "-q", "--mirror", source, str(bare)], check=True, timeout=300)
    for key in ("uploadpack.allowFilter", "uploadpack.allowAnySHA1InWant"):
        subprocess.run(["git", "-C", str(bare), "config", key, "true"], check=True)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def system(tmp_path_factory):
    # serves both fixtures from local mirrors and starts our app on 127.0.0.1; yields its /system base URL
    base = tmp_path_factory.mktemp("pod-suite")
    remotes = base / "remotes"
    _mirror(f"https://github.com/{TEAM16}.git", remotes / (TEAM16 + ".git"))
    subprocess.run([sys.executable, str(ROOT / "scripts" / "model_fixture.py"), str(base / "model")], check=True)
    _mirror(str(base / "model"), remotes / (MODEL + ".git"))

    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DRIFTER_REMOTE_BASE_URL", remotes.as_uri() + "/")
        mp.setenv("DRIFTER_RUNS_DIR", str(base / "runs"))
        get_settings.cache_clear()
        port = _free_port()
        server = uvicorn.Server(uvicorn.Config("GitHub_Connector.api:app", host="127.0.0.1", port=port,
                                               log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        deadline = time.monotonic() + 30
        while not server.started:
            assert time.monotonic() < deadline, "the service did not start within 30 s"
            time.sleep(0.05)
        yield f"http://127.0.0.1:{port}/system"
        server.should_exit = True
        thread.join(timeout=10)
    get_settings.cache_clear()


def _setup(system: str, session_id: str) -> int:
    # opens a coverage session, as the hosted tester does before its run (Tester/api.py)
    body = json.dumps({"session_id": session_id, "setup": {}}).encode()
    req = urllib.request.Request(system + "/test/setup", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        return resp.status


def test_the_pod_suite_passes_against_our_own_service(system):
    session_id = str(uuid.uuid4())
    assert _setup(system, session_id) == 201

    report = pod_tests.run_suite(system, session_id)

    results = report["results"]
    not_passed = [r for r in results if r["outcome"] != "pass" and r["test_id"] not in EXPECTED_SKIPS]
    assert not not_passed, "\n".join(f"{r['test_id']} {r['outcome']}: {r.get('message')}" for r in not_passed)
    assert sum(r["outcome"] == "pass" for r in results) == 30
    assert [r["test_id"] for r in results if r["outcome"] == "skip"] == EXPECTED_SKIPS
    coverage = report["coverage"]
    assert (coverage["component"]["covered"], coverage["component"]["total"]) == (7, 7)
    assert (coverage["system"]["covered"], coverage["system"]["total"]) == (10, 10)
    code = coverage["code"]
    assert isinstance(code["covered"], int) and isinstance(code["total"], int), code
    assert 0 < code["covered"] <= code["total"], code
