# checks the two response headers every answer carries (threat T28) and the one line the service
# prints to stderr per answered check (threat T29)

import re
import subprocess

import pytest
from fastapi.testclient import TestClient

from GitHub_Connector import api
from GitHub_Connector.settings import get_settings

CODE = {"src/app.py": "def charge(amount):\n    return amount\n"}


@pytest.fixture
def head(tmp_path, monkeypatch):
    # serves a one-file repository as owner/repo, saved runs in an empty folder; returns its commit
    work, bare = tmp_path / "work", tmp_path / "remotes" / "owner" / "repo.git"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)

    def git(cwd, *args):
        return subprocess.run(["git", "-C", str(cwd), "-c", "user.email=ana@x.com", "-c", "user.name=x", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    git(bare, "config", "uploadpack.allowFilter", "true")
    git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    for path, text in CODE.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_bytes(text.encode())
    git(work, "add", "-A")
    git(work, "commit", "-qm", "root")
    git(work, "push", "-q", str(bare), "main")
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", (tmp_path / "remotes").as_uri() + "/")
    monkeypatch.setenv("DRIFTER_RUNS_DIR", str(tmp_path / "runs"))
    get_settings.cache_clear()
    yield git(work, "rev-parse", "HEAD")
    get_settings.cache_clear()

HEADERS = {"x-content-type-options": "nosniff", "x-frame-options": "SAMEORIGIN"}


@pytest.mark.parametrize("path", ["/", "/app.css", "/system/health", "/system", "/tester", "/system/analysis/nope", "/no/such/page"])
def test_every_answer_carries_the_two_headers(path):
    # a page, a file, a JSON answer, the tester's page, a 404 of ours and a 404 of the framework
    response = TestClient(api.app).get(path)

    assert {name: response.headers.get(name) for name in HEADERS} == HEADERS


def test_a_refused_request_carries_the_two_headers():
    response = TestClient(api.app).post("/system/analyze", json={"repository": "not a repository"})

    assert response.status_code == 400
    assert {name: response.headers.get(name) for name in HEADERS} == HEADERS


def test_no_content_security_policy_is_claimed():
    # the console loads a third-party script and fonts (D7.5), so no policy is sent that would be untrue
    assert "content-security-policy" not in TestClient(api.app).get("/").headers


def test_an_answered_check_prints_one_line_naming_the_repository_the_commit_and_the_run(head, capsys):
    response = TestClient(api.app).post("/system/analyze", json={"repository": "owner/repo", "commit_id": head})
    assert response.status_code == 200
    body = response.json()

    lines = [line for line in capsys.readouterr().err.splitlines() if line.startswith("check ")]
    assert len(lines) == 1
    stamp = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00"
    assert re.fullmatch(rf"check {stamp} analyze owner/repo {head} base=- analysis={body['analysis_id']}", lines[0])


def test_generate_prints_its_line_without_a_run(head, capsys):
    response = TestClient(api.app).post("/system/generate", json={"repository": "owner/repo", "commit_id": head})

    assert response.status_code == 200
    lines = [line for line in capsys.readouterr().err.splitlines() if line.startswith("check ")]
    assert len(lines) == 1 and lines[0].endswith(f" generate owner/repo {head} base=- analysis=-")


def test_a_refused_check_prints_no_line(capsys):
    # a refused value never reaches the log, so a crafted repository cannot write a line of its own
    TestClient(api.app).post("/system/analyze", json={"repository": "owner/repo\ncheck forged", "commit_id": "a" * 40})

    assert "check " not in capsys.readouterr().err
