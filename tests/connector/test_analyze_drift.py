# checks drift and drift_error on POST /system/analyze against local bare repos: the same answer
# drifter check gives, a no-verdict that keeps 200 and SUCCESS, and a check that still runs over
# the change limit (issue #19)

import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from drifter import cli
from GitHub_Connector import api, rules
from GitHub_Connector.settings import get_settings
from models.behavioral_model import generate_behavioral
from models.common import write_model
from models.structural_model import generate_structural

CODE = {"src/app.py": "def charge(amount):\n    return amount\n"}
OWNED = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/app.py"}], "schema_version": 1}
SCOPE = {"exclude": ["tests/**"], "include": ["**/*.py"]}


def _git(cwd, *args, author="ana@x.com"):
    # runs one git command as a scripted author and returns its text
    return subprocess.run(["git", "-C", str(cwd), "-c", f"user.email={author}", "-c", "user.name=x", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def _commit(work, files, author="ana@x.com"):
    # writes files, commits them as author and returns the new head SHA
    for path, text in files.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_bytes(text.encode())
    _git(work, "add", "-A", author=author)
    _git(work, "commit", "-qm", "change", author=author)
    return _git(work, "rev-parse", "HEAD")


def _models(files):
    # renders four /models files that match files, so the commit starts aligned
    return {
        "models/behavioral.json": write_model({"schema_version": 1, "states": [], "transitions": []}),
        "models/ownership.json": write_model(OWNED),
        "models/scope.json": write_model(SCOPE),
        "models/structural.json": write_model(generate_structural(files)),
    }


@pytest.fixture
def repo(tmp_path, monkeypatch):
    # returns the work checkout and a publish() that serves its current state as the bare repo owner/repo
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    # sets the email drifter init names as the first rules admin, whatever the machine's config holds
    _git(work, "config", "user.email", "ana@x.com")
    bare = tmp_path / "remotes" / "owner" / "repo.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    _git(bare, "config", "uploadpack.allowFilter", "true")
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")

    def publish():
        # pushes every commit so far to the bare repo the service clones
        _git(work, "push", "-q", str(bare), "main")

    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", (tmp_path / "remotes").as_uri() + "/")
    monkeypatch.setenv("DRIFTER_RUNS_DIR", str(tmp_path / "runs"))
    get_settings.cache_clear()
    yield work, publish
    get_settings.cache_clear()


def _analyze(commit):
    # calls the route the way a tester does
    return TestClient(api.app).post("/system/analyze", json={"repository": "owner/repo", "commit_id": commit})


def _cli_check(work, commit, capsysbinary):
    # runs drifter check on the work checkout, expecting drift (exit 1), and returns the contract's four
    # fields of its answer as canonical bytes: within_tolerance is the CLI's own key, never in drift (VOL-1)
    assert cli.main(["check", commit, "--repo", str(work)]) == 1
    printed = json.loads(capsysbinary.readouterr().out)
    assert isinstance(printed.pop("within_tolerance"), bool)
    return write_model(printed).encode("utf-8")


def _drifted(work):
    # commits aligned code, then a second author adds a function: structural drift and an ownership violation
    _commit(work, {**CODE, **_models(CODE)})
    return _commit(work, {"src/app.py": CODE["src/app.py"] + "\n\ndef refund(amount):\n    return -amount\n"},
                   author="bob@x.com")


def test_a_tolerated_difference_is_not_aligned_through_the_route(repo):
    # at volatility 3 two added functions are within the tolerance, yet the contract's aligned is
    # false and drift keeps exactly its four keys: the tolerance never reaches /analyze (VOL-1)
    work, publish = repo
    models = {**_models(CODE), "models/scope.json": write_model({**SCOPE, "volatility": 3})}
    _commit(work, {**CODE, **models})
    more = CODE["src/app.py"] + "\n\ndef refund(amount):\n    return -amount\n\n\ndef void(amount):\n    return 0\n"
    head = _commit(work, {"src/app.py": more})
    publish()

    drift = _analyze(head).json()["drift"]

    assert set(drift) == {"aligned", "behavioral", "ownership", "structural"}
    assert drift["aligned"] is False
    assert [d["id"] for d in drift["structural"]] == ["app:refund", "app:void"]
    assert drift["ownership"] == []


def test_an_aligned_commit_is_aligned_and_saved_with_drift_and_drift_error(repo):
    work, publish = repo
    head = _commit(work, {**CODE, **_models(CODE)})
    publish()

    resp = _analyze(head)

    assert resp.status_code == 200
    body = resp.json()
    assert (body["status"], body["drift"], body["drift_error"]) == (
        "SUCCESS", {"aligned": True, "behavioral": [], "ownership": [], "structural": []}, None)
    saved = TestClient(api.app).get(f"/system/analysis/{body['analysis_id']}")
    assert saved.content == resp.content


def test_a_commit_without_models_is_200_success_with_models_not_found(repo):
    work, publish = repo
    head = _commit(work, CODE)
    publish()

    resp = _analyze(head)

    assert resp.status_code == 200
    body = resp.json()
    assert (body["status"], body["drift"], body["drift_error"]["code"]) == ("SUCCESS", None, "MODELS_NOT_FOUND")


def test_a_structural_model_breaking_its_schema_is_200_success_with_invalid_models(repo):
    work, publish = repo
    unknown_edge = {**generate_structural(CODE), "edges": [
        {"file": "src/app.py", "id": "calls:app->app", "kind": "calls", "source": "app", "target": "app"}]}
    head = _commit(work, {**CODE, **_models(CODE), "models/structural.json": write_model(unknown_edge)})
    publish()

    body = _analyze(head).json()

    assert (body["status"], body["drift"], body["drift_error"]["code"]) == ("SUCCESS", None, "INVALID_MODELS")
    assert "models/structural.json" in body["drift_error"]["message"]


def test_an_ownership_model_breaking_its_schema_is_200_success_with_invalid_models(repo):
    work, publish = repo
    unknown_key = {**OWNED, "default": ["ana@x.com"]}
    head = _commit(work, {**CODE, **_models(CODE), "models/ownership.json": write_model(unknown_key)})
    publish()

    body = _analyze(head).json()

    assert (body["status"], body["drift"], body["drift_error"]["code"]) == ("SUCCESS", None, "INVALID_MODELS")
    assert "models/ownership.json" in body["drift_error"]["message"]


def test_a_behavioral_model_breaking_its_schema_is_200_success_with_invalid_models(repo):
    work, publish = repo
    no_source = {**generate_behavioral(CODE), "transitions": [
        {"file": "src/app.py", "guard": "s == 'a'", "id": "transition:x", "kind": "transition",
         "target": "state:y", "trigger": "app:step"}]}
    head = _commit(work, {**CODE, **_models(CODE), "models/behavioral.json": write_model(no_source)})
    publish()

    body = _analyze(head).json()

    assert (body["status"], body["drift"], body["drift_error"]["code"]) == ("SUCCESS", None, "INVALID_MODELS")
    assert "models/behavioral.json" in body["drift_error"]["message"]


def test_drift_written_canonically_is_byte_identical_to_drifter_checks_contract_fields(repo, capsysbinary):
    work, publish = repo
    head = _drifted(work)
    publish()

    body = _analyze(head).json()

    out = _cli_check(work, head, capsysbinary)
    assert write_model(body["drift"]).encode("utf-8") == out
    # pins the drift both found, so an empty answer on both sides cannot pass
    assert [d["id"] for d in body["drift"]["structural"]] == ["app:refund"]
    assert [v["author"] for v in body["drift"]["ownership"]] == ["bob@x.com"]


def test_a_new_elif_state_gives_the_same_behavioral_drift_as_drifter_check(repo, capsysbinary):
    work, publish = repo
    machine = "class Order:\n    def advance(self):\n        if self.status == 'open':\n            self.status = 'paid'\n"
    first = _commit(work, {"src/order.py": machine})
    assert cli.main(["init", first, "--repo", str(work)]) == 0
    _commit(work, {})
    head = _commit(work, {"src/order.py": machine + (
        "        elif self.status == 'paid':\n            self.status = 'shipped'\n")})
    publish()
    capsysbinary.readouterr()

    body = _analyze(head).json()

    out = _cli_check(work, head, capsysbinary)
    assert write_model(body["drift"]).encode("utf-8") == out
    assert [(d["change"], d["kind"]) for d in body["drift"]["behavioral"]] == [
        ("ADDED", "state"), ("ADDED", "transition")]
    assert (body["drift"]["structural"], body["drift"]["ownership"]) == ([], [])


def test_over_the_change_limit_drift_still_equals_drifter_check(repo, monkeypatch, capsysbinary):
    work, publish = repo
    head = _drifted(work)
    publish()
    monkeypatch.setattr(rules, "max_changed_files", lambda: 0)

    body = _analyze(head).json()

    assert (body["status"], body["error"]["code"]) == ("ERROR", "CHANGE_LIMIT_EXCEEDED")
    assert body["drift"] == json.loads(_cli_check(work, head, capsysbinary))
    assert body["drift"]["aligned"] is False


# ------------------------------------- the hosted path at a level below the default (E02, step 9)

# a class with a method, so a level below MEMBERS has something to drop
LADDER = {
    "src/shop/models.py": "class Base:\n    def save(self):\n        pass\n",
    "src/shop/orders.py": "from shop.models import Base\n\n\nclass Order(Base):\n    pass\n",
}
LADDER_OWNED = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/**"}], "schema_version": 1}


def _ladder_models(level):
    # four /models files at one verbosity level, with the level declared, as init or update writes
    # them. The route must regenerate at the committed level and not at the default.
    return {
        "models/behavioral.json": write_model({"schema_version": 1, "states": [], "transitions": []}),
        "models/ownership.json": write_model(LADDER_OWNED),
        "models/scope.json": write_model({**SCOPE, "verbosity": level}),
        "models/structural.json": write_model(generate_structural(LADDER, level)),
    }


@pytest.mark.parametrize("level", [1, 2, 3, 4])
def test_a_repository_at_any_level_is_aligned_through_the_route(repo, level):
    # the hosted path is the one other teams and the graders call, and it reaches the generators by
    # a third route of its own: not _regenerate and not the page's snapshot, but model_differences
    work, publish = repo
    head = _commit(work, {**LADDER, **_ladder_models(level)})
    publish()

    body = _analyze(head).json()

    assert (body["status"], body["drift_error"]) == ("SUCCESS", None)
    assert body["drift"] == {"aligned": True, "behavioral": [], "ownership": [], "structural": []}


def test_a_committed_level_the_models_do_not_match_is_drift_through_the_route(repo):
    # the models are at level 1 while scope.json declares 4, which is the shape of editing the
    # level without regenerating: the route reports what the level now describes and the models lack
    work, publish = repo
    mismatched = {**_ladder_models(4), "models/structural.json": write_model(generate_structural(LADDER, 1))}
    head = _commit(work, {**LADDER, **mismatched})
    publish()

    body = _analyze(head).json()

    assert (body["status"], body["drift_error"]) == ("SUCCESS", None)
    assert body["drift"]["aligned"] is False
    assert {d["change"] for d in body["drift"]["structural"]} == {"ADDED"}


def test_the_route_at_a_lowered_level_agrees_with_drifter_check(repo, capsysbinary):
    # the one answer two of the three generation sites must give alike, at a level below the default
    work, publish = repo
    mismatched = {**_ladder_models(1), "models/structural.json": write_model(generate_structural(LADDER, 4))}
    head = _commit(work, {**LADDER, **mismatched})
    publish()

    body = _analyze(head).json()

    assert body["drift"] == json.loads(_cli_check(work, head, capsysbinary))
    assert body["drift"]["aligned"] is False


def test_a_self_grant_in_one_push_is_the_same_violation_through_the_route(repo, capsysbinary):
    # judges bob's commit by ana's rule at the base, not by the grant it makes, which is itself a
    # change to the rules only ana may make, and says so in the same bytes as drifter check (W0-7, OWN-4)
    work, publish = repo
    _commit(work, {**CODE, **_models(CODE)})
    grant = {"rules": [{"owners": ["ana@x.com", "bob@x.com"], "pattern": "src/app.py"}], "schema_version": 1}
    head = _commit(work, {"models/ownership.json": write_model(grant),
                          "src/app.py": CODE["src/app.py"] + "# bob's note\n"}, author="bob@x.com")
    publish()

    body = _analyze(head).json()

    assert body["drift"]["ownership"] == [
        {"author": "bob@x.com", "change": "VIOLATION", "commit": head, "owners": ["ana@x.com"],
         "path": "models/ownership.json"},
        {"author": "bob@x.com", "change": "VIOLATION", "commit": head, "owners": ["ana@x.com"], "path": "src/app.py"},
    ]
    assert write_model(body["drift"]).encode("utf-8") == _cli_check(work, head, capsysbinary)


def test_a_non_owner_adding_themselves_to_a_rule_is_the_same_violation_through_the_route(repo, capsysbinary):
    # judges bob's grant, pushed alone, by who may change ana's rule, in the same bytes as drifter
    # check (OWN-4)
    work, publish = repo
    _commit(work, {**CODE, **_models(CODE)})
    grant = {"rules": [{"owners": ["ana@x.com", "bob@x.com"], "pattern": "src/app.py"}], "schema_version": 1}
    head = _commit(work, {"models/ownership.json": write_model(grant)}, author="bob@x.com")
    publish()

    body = _analyze(head).json()

    assert body["drift"]["ownership"] == [
        {"author": "bob@x.com", "change": "VIOLATION", "commit": head, "owners": ["ana@x.com"],
         "path": "models/ownership.json"},
    ]
    assert write_model(body["drift"]).encode("utf-8") == _cli_check(work, head, capsysbinary)
