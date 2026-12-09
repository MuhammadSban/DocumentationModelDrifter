# checks the drift pair on /analyze against real clones: one verdict per outcome, one per
# no-verdict code (spec 5.2, phase4.md v1.1)

import hashlib
import json
import subprocess
import tracemalloc

import pytest

from drifter.check import MAX_FILE_BYTES, local_sources
from GitHub_Connector import analysis, fetch, runs
from GitHub_Connector.schemas import AnalysisRequest
from GitHub_Connector.settings import get_settings
from models.common import write_model
from models.structural_model import generate_structural

# the smallest repository the check accepts: one in-scope file and all four model files
CODE = {"src/app.py": "def charge(amount):\n    return amount\n"}
SCOPE = {"exclude": ["tests/**"], "include": ["**/*.py"]}
EMPTY_BEHAVIORAL = {"schema_version": 1, "states": [], "transitions": []}
NO_RULES = {"rules": [], "schema_version": 1}


def _git(cwd, *args, author="ana@x.com"):
    # runs one git command with a scripted author, so ownership has something to judge
    env = ["-c", "user.email=" + author, "-c", "user.name=" + author.split("@")[0]]
    subprocess.run(["git", "-C", str(cwd), *env, *args], check=True, capture_output=True)


def _repo(tmp_path, files, author="ana@x.com", second=None, odd_names=False):
    # builds a bare repository holding files, and points the connector's clone URL at its folder;
    # returns owner/name and the head SHA. A second dict adds one more commit on top.
    work = tmp_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    if odd_names:
        # lets the index hold names Windows cannot put on disk, such as one with a tab
        _git(work, "config", "core.protectNTFS", "false")
    for commit in (files, second):
        if commit is None:
            continue
        for path, text in commit.items():
            data = text if isinstance(text, bytes) else text.encode()
            if odd_names:
                # stages the file by plumbing, never on disk, so any name git allows can be committed
                blob = subprocess.run(["git", "-C", str(work), "hash-object", "-w", "--stdin"],
                                      check=True, capture_output=True, input=data).stdout.decode().strip()
                _git(work, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
            else:
                target = work / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        if not odd_names:
            _git(work, "add", "-A", author=author)
        _git(work, "commit", "-qm", "change", author=author)
    bare = tmp_path / "remotes" / "owner" / "repo.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(work), str(bare)], check=True)
    # lets a partial clone filter and ask for objects by id, as GitHub does
    _git(bare, "config", "uploadpack.allowFilter", "true")
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    head = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()
    return "owner/repo", head, tmp_path / "remotes"


def _models(code, **overrides):
    # writes the four model files that match code, before any override makes one of them wrong
    files = {
        "models/structural.json": write_model(generate_structural(code)),
        "models/behavioral.json": write_model(EMPTY_BEHAVIORAL),
        "models/ownership.json": write_model(NO_RULES),
        "models/scope.json": write_model(SCOPE),
    }
    files.update(overrides)
    return files


def _analyze(tmp_path, monkeypatch, files, author="ana@x.com", second=None, odd_names=False):
    # runs one analysis against a fresh local repository and returns the result
    repo, head, remotes = _repo(tmp_path, files, author=author, second=second, odd_names=odd_names)
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", remotes.as_uri() + "/")
    monkeypatch.setattr(runs, "save", lambda *args: None)
    get_settings.cache_clear()
    try:
        return analysis.analyze(AnalysisRequest(repository=repo, commit_id=head))
    finally:
        get_settings.cache_clear()


def test_models_that_match_the_code_are_aligned(tmp_path, monkeypatch):
    result = _analyze(tmp_path, monkeypatch, {**CODE, **_models(CODE)})

    assert result.drift_error is None
    assert result.drift.aligned is True
    assert (result.drift.structural, result.drift.behavioral, result.drift.ownership) == ([], [], [])


def test_code_the_model_does_not_know_is_one_added_difference(tmp_path, monkeypatch):
    # commits models for CODE, then adds a function without updating them
    grown = {"src/app.py": CODE["src/app.py"] + "\n\ndef refund(amount):\n    return -amount\n"}

    result = _analyze(tmp_path, monkeypatch, {**CODE, **_models(CODE)}, second=grown)

    assert result.drift.aligned is False
    assert [(d.change, d.id, d.kind) for d in result.drift.structural] == [
        ("ADDED", "app:refund", "function")
    ]


def test_a_commit_by_a_non_owner_is_one_violation(tmp_path, monkeypatch):
    rules = {"rules": [{"owners": ["bob@x.com"], "pattern": "src/app.py"}], "schema_version": 1}
    files = {**CODE, **_models(CODE, **{"models/ownership.json": write_model(rules)})}

    result = _analyze(tmp_path, monkeypatch, files, author="ana@x.com")

    assert result.drift.aligned is False
    assert [(v.author, v.change, v.owners, v.path) for v in result.drift.ownership] == [
        ("ana@x.com", "VIOLATION", ["bob@x.com"], "src/app.py")
    ]


def test_an_owners_own_commit_is_no_violation(tmp_path, monkeypatch):
    rules = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/**"}], "schema_version": 1}
    files = {**CODE, **_models(CODE, **{"models/ownership.json": write_model(rules)})}

    result = _analyze(tmp_path, monkeypatch, files, author="ana@x.com")

    assert result.drift.ownership == []


# names git quotes in a plain log, which must still meet the rules as they are
ODD_NAMES = ["src/a\tb.txt", 'src/say "hi".txt', "src/café.txt"]


def test_a_non_owner_is_judged_under_any_name_git_allows(tmp_path, monkeypatch):
    rules = {"rules": [{"owners": ["bob@x.com"], "pattern": "src/**"}], "schema_version": 1}
    files = {**CODE, **_models(CODE, **{"models/ownership.json": write_model(rules)})}

    result = _analyze(tmp_path, monkeypatch, files, second=dict.fromkeys(ODD_NAMES, "x\n"), odd_names=True)

    assert sorted(v.path for v in result.drift.ownership) == sorted(ODD_NAMES)


def test_the_local_reader_keeps_any_name_git_allows(tmp_path):
    _repo(tmp_path, {**CODE, **_models(CODE)}, second=dict.fromkeys(ODD_NAMES, "x\n"), odd_names=True)

    sources = local_sources(tmp_path / "work", "HEAD")

    assert sorted(t.path for c in sources.commits for t in c.paths) == sorted(ODD_NAMES)

@pytest.mark.parametrize(
    "code, overrides, expected",
    [
        pytest.param(CODE, {"models/structural.json": None}, "MODELS_NOT_FOUND", id="MODELS_NOT_FOUND"),
        pytest.param(CODE, {"models/scope.json": "{not json"}, "INVALID_MODELS", id="INVALID_MODELS"),
        pytest.param({"src/app.py": "def f(:\n"}, {}, "PARSE_FAILED", id="PARSE_FAILED-syntax"),
        pytest.param({"src/app.py": b"\xff\xfe\x00bin"}, {}, "PARSE_FAILED", id="PARSE_FAILED-not-utf8"),
        pytest.param({"src/app.py": "x = 1\n" + "# pad\n" * 180_000}, {}, "FILE_TOO_LARGE", id="FILE_TOO_LARGE"),
    ],
)
def test_each_no_verdict_code(tmp_path, monkeypatch, code, overrides, expected):
    # every one of the four codes leaves status SUCCESS, drift null and change detection intact
    # the models are always the ones CODE deserves: each case fails before any comparison
    files = {**code, **_models(CODE)}
    for path, text in overrides.items():
        files.pop(path) if text is None else files.update({path: text})

    result = _analyze(tmp_path, monkeypatch, files)

    assert result.drift is None
    assert result.drift_error.code == expected
    assert result.status == "SUCCESS"
    assert result.changes


def test_drift_is_byte_identical_across_runs(tmp_path, monkeypatch):
    # REQ-07: the same repository and models give the same answer every time
    files = {**CODE, **_models(CODE)}

    first = _analyze(tmp_path / "a", monkeypatch, files)
    second = _analyze(tmp_path / "b", monkeypatch, files)

    assert json.dumps(first.drift.model_dump(mode="json"), sort_keys=True) == json.dumps(
        second.drift.model_dump(mode="json"), sort_keys=True
    )


def test_the_local_reader_keeps_renames_and_commits_with_no_paths(tmp_path):
    _repo(tmp_path, {**CODE, **_models(CODE)})
    work = tmp_path / "work"
    root = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()
    blob = subprocess.run(["git", "-C", str(work), "rev-parse", ":src/app.py"],
                          check=True, capture_output=True, text=True).stdout.strip()
    _git(work, "update-index", "--force-remove", "src/app.py")
    _git(work, "update-index", "--add", "--cacheinfo", f"100644,{blob},src/main.py")
    _git(work, "commit", "-qm", "rename", author="bob@x.com")
    _git(work, "commit", "-q", "--allow-empty", "-m", "empty", author="ana@x.com")

    sources = local_sources(work, "HEAD", base=root)

    assert [(c.author_email, [(t.change_type, t.path, t.old_path) for t in c.paths]) for c in sources.commits] == [
        ("ana@x.com", []),
        ("bob@x.com", [("RENAMED", "src/main.py", "src/app.py")]),
    ]


def _long(length):
    # builds a glob of exactly length characters, with wildcards, that matches no file here
    return "**/" + "a" * (length - 6) + ".py"


def _over_the_limit(where):
    # writes the models with one pattern of 4097 characters in the named place
    rules = {"rules": [{"owners": ["ana@x.com"], "pattern": _long(4097)}], "schema_version": 1}
    if where == "scope-include":
        return _models(CODE, **{"models/scope.json": write_model({**SCOPE, "include": ["**/*.py", _long(4097)]})}), None
    if where == "scope-exclude":
        return _models(CODE, **{"models/scope.json": write_model({**SCOPE, "exclude": ["tests/**", _long(4097)]})}), None
    if where == "ownership-head":
        return _models(CODE, **{"models/ownership.json": write_model(rules)}), None
    # puts the long rule at the base only: the head's push fixes it, but the base's rules judge it
    return _models(CODE, **{"models/ownership.json": write_model(rules)}), {"models/ownership.json": write_model(NO_RULES)}


@pytest.mark.parametrize("where", ["scope-include", "scope-exclude", "ownership-head", "ownership-base"])
def test_a_pattern_over_4096_characters_is_invalid_models(tmp_path, monkeypatch, where):
    # bounds a pattern's length, the second guard on the matcher's cost (threat T31)
    files, second = _over_the_limit(where)

    result = _analyze(tmp_path, monkeypatch, {**CODE, **files}, second=second)

    assert result.drift is None
    assert result.drift_error.code == "INVALID_MODELS"
    name = "models/scope.json" if where.startswith("scope") else "models/ownership.json"
    assert name in result.drift_error.message
    if where == "ownership-base":
        assert f"at the base {result.base_commit}" in result.drift_error.message


def test_a_pattern_of_4096_characters_is_read(tmp_path, monkeypatch):
    scope = {"exclude": ["tests/**", _long(4096)], "include": ["**/*.py", _long(4096)]}
    rules = {"rules": [{"owners": ["ana@x.com"], "pattern": _long(4096)}], "schema_version": 1}
    files = _models(CODE, **{"models/scope.json": write_model(scope), "models/ownership.json": write_model(rules)})

    result = _analyze(tmp_path, monkeypatch, {**CODE, **files})

    assert result.drift_error is None
    assert result.drift is not None


# one byte over the check's limit: a file of exactly MAX_FILE_BYTES passes
OVER = b"#" * MAX_FILE_BYTES + b"\n"


def _batch_inputs(monkeypatch):
    # records what each cat-file --batch is given, the call that brings a blob's bytes into memory
    run, fed = fetch._Git.run, []

    def spied(self, *args, **kwargs):
        if args[:2] == ("cat-file", "--batch"):
            fed.append(kwargs.get("input") or b"")
        return run(self, *args, **kwargs)

    monkeypatch.setattr(fetch._Git, "run", spied)
    return fed


def test_no_blob_over_the_limit_reaches_cat_file_batch(tmp_path, monkeypatch):
    fed = _batch_inputs(monkeypatch)
    sha = hashlib.sha1(b"blob %d\0" % len(OVER) + OVER).hexdigest().encode()

    result = _analyze(tmp_path, monkeypatch, {**CODE, "src/big.py": OVER, **_models(CODE)})

    assert result.drift_error.code == "FILE_TOO_LARGE"
    assert result.drift_error.message == "src/big.py is 1048577 bytes, over 1 MB"
    assert fed and not any(sha in given for given in fed)


def test_an_earlier_bad_encoding_is_reported_before_a_later_oversized_file(tmp_path, monkeypatch):
    files = {"src/a.py": b"\xff\xfe\x00bin", "src/b.py": OVER, **_models(CODE)}

    result = _analyze(tmp_path, monkeypatch, files)

    assert result.drift_error.code == "PARSE_FAILED"
    assert result.drift_error.message == "src/a.py is not UTF-8 text"


def _peak(tmp_path, monkeypatch, files):
    # builds the repository first, then traces only the analysis, and returns its answer and the
    # peak of memory it allocated
    repo, head, remotes = _repo(tmp_path, files)
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", remotes.as_uri() + "/")
    monkeypatch.setattr(runs, "save", lambda *args: None)
    get_settings.cache_clear()
    tracemalloc.start()
    try:
        result = analysis.analyze(AnalysisRequest(repository=repo, commit_id=head))
        return result, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
        get_settings.cache_clear()


def test_three_50_mb_files_stay_bounded_in_memory(tmp_path, monkeypatch):
    # three files of zeros, each after its own first byte so git keeps three blobs, not one
    _, small = _peak(tmp_path / "small", monkeypatch, {**CODE, **_models(CODE)})
    big = {f"src/big{i}.py": bytes([i]) + bytes(50 * 1024 * 1024) for i in (1, 2, 3)}

    result, peak = _peak(tmp_path / "big", monkeypatch, {**CODE, **big, **_models(CODE)})

    print(f"tracemalloc peak: small fixture {small} bytes, 3 x 50 MB fixture {peak} bytes")
    assert result.drift_error.code == "FILE_TOO_LARGE"
    assert result.drift_error.message == "src/big1.py is 52428801 bytes, over 1 MB"
    assert peak < small + 2 * MAX_FILE_BYTES
