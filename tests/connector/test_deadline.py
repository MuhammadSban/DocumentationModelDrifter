# checks that a hosted check stops at its deadline in its CPU part too, not only at a git call
# (spec 7.3; Epic E23). The git part runs under a long deadline, and the short one starts when the
# CPU part does, so a runner whose git calls are slow cannot spend the deadline before the part
# under test begins (a Windows runner's git calls took over 3 s, Cross-OS run 48660113087).

import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from drifter import check
from GitHub_Connector import analysis, api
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


# the deadline the git part runs under, long enough for any runner
LONG = 120


class _Clock:
    # gives the check `seconds` from the first call of its CPU part, and remembers when that was
    def __init__(self, monkeypatch, seconds):
        # sets the long deadline; the cached settings object is the one the code reads
        monkeypatch.setattr(get_settings(), "analysis_deadline", LONG)
        self.seconds, self.start = seconds, None

    def started(self):
        # moves the slot's deadline to `seconds` from now, once; the slot resets it on its way out
        if self.start is None:
            self.start = time.monotonic()
            check.DEADLINE.set(self.start + self.seconds)

    def took(self):
        # returns the seconds since the CPU part began
        assert self.start is not None, "premise: the CPU part must be reached"
        return time.monotonic() - self.start


def _slow_generators(monkeypatch, seconds, clock=None):
    # makes each generator sleep before it runs, one call that the deadline cannot interrupt
    for name, generate in list(check.GENERATORS.items()):
        def slow(*args, _generate=generate):
            if clock:
                clock.started()
            time.sleep(seconds)
            return _generate(*args)

        monkeypatch.setitem(check.GENERATORS, name, slow)


def _slow_parse(monkeypatch, clock):
    # makes the core's per-file parse sleep 0.01 s, and counts its calls
    calls = []
    real = check.extract_file

    def slow(path, source):
        clock.started()
        calls.append(1)
        time.sleep(0.01)
        return real(path, source)

    monkeypatch.setattr(check, "extract_file", slow)
    return calls


def _call(method, path, **kwargs):
    # calls one route and returns the response
    return TestClient(api.app).request(method, path, **kwargs)


def _saved(runs):
    # lists the run files the service saved
    return [p for p in runs.rglob("*") if p.is_file()] if runs.exists() else []


def _stopped(response):
    # asserts a 500 ANALYSIS_FAILED naming the deadline the service was given
    assert response.status_code == 500, response.text[:300]
    assert response.json() == {"code": "ANALYSIS_FAILED", "message": f"The analysis took longer than {LONG:g} s"}


def test_a_check_whose_generators_overrun_stops_at_the_deadline(monkeypatch, small, serve):
    root, head = small
    runs = serve(root)
    # two generator calls of 1.2 s pass a 2 s deadline, so the second is never followed by a third
    clock = _Clock(monkeypatch, 2)
    _slow_generators(monkeypatch, 1.2, clock)
    response = _call("POST", "/system/analyze", json={"repository": "owner/repo", "commit_id": head})
    took = clock.took()
    print(f"generators: {response.status_code}, {took:.2f} s after the CPU part began")
    _stopped(response)
    assert took < 4.0
    assert _saved(runs) == []


def test_a_check_whose_parsing_overruns_stops_at_the_deadline(monkeypatch, many, serve):
    root, head = many
    serve(root)
    clock = _Clock(monkeypatch, 3)
    calls = _slow_parse(monkeypatch, clock)
    response = _call("POST", "/system/analyze", json={"repository": "owner/repo", "commit_id": head})
    took = clock.took()
    print(f"parsing: {response.status_code}, {took:.2f} s after the CPU part began, {len(calls)} parses")
    assert 1 <= len(calls) < 3000, "premise: the parse loop must be entered and left early"
    _stopped(response)
    assert took < 3.5


def test_generate_stops_at_the_deadline(monkeypatch, many, serve):
    root, head = many
    serve(root)
    clock = _Clock(monkeypatch, 3)
    calls = _slow_parse(monkeypatch, clock)
    response = _call("POST", "/system/generate", json={"repository": "owner/repo", "commit_id": head})
    took = clock.took()
    print(f"generate: {response.status_code}, {took:.2f} s after the CPU part began, {len(calls)} parses")
    assert 1 <= len(calls) < 3000, "premise: the parse loop must be entered and left early"
    _stopped(response)
    assert took < 3.5


def test_the_models_view_stops_at_the_deadline(monkeypatch, small, serve):
    # a root commit, so nothing follows the head's snapshot inside the slot; each generator sleeps
    # longer than the deadline, so the check after the first call fails on any machine
    root, head = small
    serve(root)
    clock = _Clock(monkeypatch, 2)
    _slow_generators(monkeypatch, 2.4, clock)
    response = _call("GET", "/models/view", params={"repository": "owner/repo", "commit_id": head})
    took = clock.took()
    print(f"models view: {response.status_code}, {took:.2f} s after the CPU part began")
    _stopped(response)
    assert took < 5.2


def test_a_check_in_time_still_answers_200(monkeypatch, small, serve):
    root, head = small
    runs = serve(root)
    _slow_generators(monkeypatch, 0.6)
    response = _call("POST", "/system/analyze", json={"repository": "owner/repo", "commit_id": head})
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
