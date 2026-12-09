# checks that a hosted check stops at its deadline in its CPU part too, not only at a git call
# (spec 7.3; Epic E23). Each test asserts its own premise, so a machine too slow for it fails the
# test instead of passing it on code that does not stop: the last git call ends before the deadline.

import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from drifter import check
from GitHub_Connector import analysis, api, fetch
from GitHub_Connector.settings import get_settings
from models.common import write_model
from models.structural_model import generate_structural

CODE = {"src/app.py": "def charge(amount):\n    return amount\n"}
SCOPE = {"exclude": ["tests/**"], "include": ["**/*.py"]}
# names 3,000 one-line files, so a slowed parse of each takes 30 s in all
MANY = {f"src/d{i // 100}/m{i}.py": f"X{i} = {i}\n" for i in range(3000)}


def _models(files):
    # renders four valid /models files; the structural one describes files, which may be empty
    return {
        "models/behavioral.json": write_model({"schema_version": 1, "states": [], "transitions": []}),
        "models/ownership.json": write_model({"rules": [], "schema_version": 1}),
        "models/scope.json": write_model(SCOPE),
        "models/structural.json": write_model(generate_structural(files)),
    }


def _git(cwd, *args):
    # runs one git command as a scripted author and returns its text
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.email=ana@x.com", "-c", "user.name=x", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def _publish(root, files):
    # commits files as one root commit and serves it as the bare repo owner/repo under root; returns its SHA
    work, bare = root / "work", root / "remotes" / "owner" / "repo.git"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    _git(bare, "config", "uploadpack.allowFilter", "true")
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    for path, text in files.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_bytes(text.encode())
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "root")
    _git(work, "push", "-q", str(bare), "main")
    return _git(work, "rev-parse", "HEAD")


@pytest.fixture(scope="module")
def many(tmp_path_factory):
    # builds the 3,000-file repository once, its committed models small and not matching the code
    root = tmp_path_factory.mktemp("many")
    return root, _publish(root, {**MANY, **_models({})})


@pytest.fixture
def small(tmp_path):
    # builds a one-file repository whose committed models match its code
    return tmp_path, _publish(tmp_path, {**CODE, **_models(CODE)})


@pytest.fixture
def serve(tmp_path, monkeypatch):
    # points the service at one test repository's remotes, and saved runs at an empty folder
    runs = tmp_path / "runs"

    def to(root):
        monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", (root / "remotes").as_uri() + "/")
        monkeypatch.setenv("DRIFTER_RUNS_DIR", str(runs))
        get_settings.cache_clear()
        return runs

    yield to
    get_settings.cache_clear()


@pytest.fixture
def git_ends(monkeypatch):
    # records when each git call of the service ends
    ends = []
    real = fetch._run

    def timed(*args, **kwargs):
        try:
            return real(*args, **kwargs)
        finally:
            ends.append(time.monotonic())

    monkeypatch.setattr(fetch, "_run", timed)
    return ends


def _deadline(monkeypatch, seconds):
    # shortens the check's deadline, the cached settings object is the one the code reads
    monkeypatch.setattr(get_settings(), "analysis_deadline", seconds)


def _slow_generators(monkeypatch, seconds):
    # makes each generator sleep before it runs, one call that the deadline cannot interrupt
    for name, generate in list(check.GENERATORS.items()):
        def slow(*args, _generate=generate):
            time.sleep(seconds)
            return _generate(*args)

        monkeypatch.setitem(check.GENERATORS, name, slow)


def _slow_parse(monkeypatch):
    # makes the core's per-file parse sleep 0.01 s, and counts its calls
    calls = []
    real = check.parse_files

    def slow(files):
        calls.append(1)
        time.sleep(0.01)
        return real(files)

    monkeypatch.setattr(check, "parse_files", slow)
    return calls


def _timed(method, path, **kwargs):
    # calls one route and returns the response, its start and the seconds it took
    start = time.monotonic()
    response = TestClient(api.app).request(method, path, **kwargs)
    return response, start, time.monotonic() - start


def _saved(runs):
    # lists the run files the service saved
    return [p for p in runs.rglob("*") if p.is_file()] if runs.exists() else []


def _stopped(response, seconds):
    # asserts a 500 ANALYSIS_FAILED naming the deadline
    assert response.status_code == 500, response.text[:300]
    assert response.json() == {"code": "ANALYSIS_FAILED", "message": f"The analysis took longer than {seconds:g} s"}


def test_a_check_whose_generators_overrun_stops_at_the_deadline(monkeypatch, small, serve, git_ends):
    root, head = small
    runs = serve(root)
    # gives 2 s, since a Windows runner's git calls alone can take 1 s
    _deadline(monkeypatch, 2)
    _slow_generators(monkeypatch, 1.2)
    response, start, took = _timed("POST", "/system/analyze", json={"repository": "owner/repo", "commit_id": head})
    print(f"generators: {response.status_code} after {took:.2f} s")
    assert git_ends and git_ends[-1] < start + 2, "premise: the git part must end before the deadline"
    _stopped(response, 2)
    assert took < 4.0
    assert _saved(runs) == []


def test_a_check_whose_parsing_overruns_stops_at_the_deadline(monkeypatch, many, serve, git_ends):
    root, head = many
    serve(root)
    _deadline(monkeypatch, 3)
    calls = _slow_parse(monkeypatch)
    response, start, took = _timed("POST", "/system/analyze", json={"repository": "owner/repo", "commit_id": head})
    print(f"parsing: {response.status_code} after {took:.2f} s, {len(calls)} parses")
    assert git_ends and git_ends[-1] < start + 3, "premise: the git part must end before the deadline"
    assert 1 <= len(calls) < 3000, "premise: the parse loop must be entered and left early"
    _stopped(response, 3)
    assert took < 3.5


def test_generate_stops_at_the_deadline(monkeypatch, many, serve, git_ends):
    root, head = many
    serve(root)
    _deadline(monkeypatch, 3)
    calls = _slow_parse(monkeypatch)
    response, start, took = _timed("POST", "/system/generate", json={"repository": "owner/repo", "commit_id": head})
    print(f"generate: {response.status_code} after {took:.2f} s, {len(calls)} parses")
    assert git_ends and git_ends[-1] < start + 3, "premise: the git part must end before the deadline"
    assert 1 <= len(calls) < 3000, "premise: the parse loop must be entered and left early"
    _stopped(response, 3)
    assert took < 3.5


def test_the_models_view_stops_at_the_deadline(monkeypatch, small, serve, git_ends):
    # a root commit, so nothing follows the head's snapshot inside the slot; each generator sleeps
    # longer than the deadline, so once the first check passes the second fails on any machine
    root, head = small
    serve(root)
    # gives 2 s, since a Windows runner's git calls alone can take 1 s
    _deadline(monkeypatch, 2)
    _slow_generators(monkeypatch, 2.4)
    response, start, took = _timed("GET", "/models/view", params={"repository": "owner/repo", "commit_id": head})
    print(f"models view: {response.status_code} after {took:.2f} s")
    assert git_ends and git_ends[-1] < start + 2, "premise: the git part must end before the deadline"
    _stopped(response, 2)
    assert took < 5.2


def test_a_check_in_time_still_answers_200(monkeypatch, small, serve):
    root, head = small
    runs = serve(root)
    _slow_generators(monkeypatch, 0.6)
    response, _, _ = _timed("POST", "/system/analyze", json={"repository": "owner/repo", "commit_id": head})
    assert response.status_code == 200, response.text[:300]
    assert response.json()["drift"]["aligned"] is True
    assert len(_saved(runs)) == 1


def test_no_deadline_is_set_outside_a_slot():
    # the CLI never sets one, so stop_at_deadline does nothing there
    assert check.DEADLINE.get() is None
    check.stop_at_deadline()
    deadline = time.monotonic() + 60
    with analysis.slot_until(deadline):
        assert check.DEADLINE.get() == deadline
    assert check.DEADLINE.get() is None
