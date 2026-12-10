# holds two guards of the threat model: a crafted analysis id reads no file outside the run store (T18),
# and a repository or commit that is not owner/name and 7-40 hex is refused before any git call (T30)

import pytest
from fastapi.testclient import TestClient

from GitHub_Connector import analysis, api, fetch, runs
from GitHub_Connector.settings import get_settings

SECRET = b'{"secret": "outside the store"}'
ID = "an-" + "0" * 32
SHA = "a" * 40


@pytest.fixture
def store(monkeypatch, tmp_path):
    # points the run store at a folder with a file beside it and a stray file in it, the targets a crafted id names
    folder = tmp_path / "runs"
    folder.mkdir()
    (tmp_path / "secret.json").write_bytes(SECRET)
    (folder / "notes.json").write_bytes(SECRET)
    monkeypatch.setenv("DRIFTER_RUNS_DIR", str(folder))
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


@pytest.fixture
def no_git(monkeypatch):
    # fails the test if a request gets as far as a clone, and lists the calls that did
    calls = []

    def reached(*args):
        calls.append(args)
        raise AssertionError(f"fetch was reached with {args[:3]}")

    monkeypatch.setattr(analysis, "fetch", reached)
    return calls


# --- T18: the analysis id ---------------------------------------------

def crafted_ids(tmp_path):
    # names the planted files as an unguarded load would reach them: runs_dir / f"{id}.json"
    return [
        "../secret",
        "..\\secret",
        f"{ID}/../../secret",
        str(tmp_path / "secret"),
        "notes",
        "./notes",
    ]


def test_the_planted_files_are_what_an_unguarded_load_would_read(store, tmp_path):
    # shows the cases below would leak without the guard: the path load builds from each id is a real file
    for crafted in ("../secret", f"{ID}/../../secret", "notes"):
        assert (store / f"{crafted}.json").resolve().read_bytes() == SECRET
    assert (tmp_path / "secret.json").read_bytes() == SECRET


def test_load_reads_no_file_for_an_id_that_is_not_an_analysis_id(store, tmp_path):
    for crafted in crafted_ids(tmp_path):
        assert runs.load(crafted) is None, crafted


@pytest.mark.parametrize("bad", [
    ID + "\n",
    ID.upper(),
    "an-" + "0" * 31,
    "an-" + "0" * 33,
    "an-" + "g" * 32,
    " " + ID,
    ID + ".json",
    "",
], ids=["trailing-newline", "upper-case", "31-hex", "33-hex", "not-hex", "leading-space", "with-suffix", "empty"])
def test_load_refuses_an_id_that_only_resembles_one(store, bad):
    # saves a file under the look-alike name where the platform allows it, so a loose pattern would find it
    try:
        (store / f"{bad}.json").write_bytes(SECRET)
    except (OSError, ValueError):
        pass

    assert runs.load(bad) is None


def test_load_still_returns_a_saved_run(store):
    runs.save(ID, b"{}")

    assert runs.load(ID) == b"{}"


@pytest.mark.parametrize("path", [
    "..%2Fsecret",
    "%2E%2E%2Fsecret",
    "..%5Csecret",
    ID + "%2F..%2F..%2Fsecret",
    "notes",
], ids=["dot-dot-slash", "encoded-dots", "backslash", "valid-id-then-dots", "stray-file-in-the-store"])
def test_the_route_answers_404_and_never_the_file(store, path):
    resp = TestClient(api.app).get(f"/system/analysis/{path}")

    assert (resp.status_code, resp.json()["code"]) == (404, "ANALYSIS_NOT_FOUND")
    assert b"outside the store" not in resp.content


# --- T30: repository and commit_id ------------------------------------

BAD_REPOSITORIES = [
    "http://169.254.169.254/latest",
    "https://example.com/owner/repo",
    "file:///etc/passwd",
    "git@github.com:owner/repo",
    "ext::sh -c id/x",
    "--upload-pack=id/x",
    "owner/repo --upload-pack=id",
    "owner/repo/../../other",
    "owner/repo/extra",
    "owner@127.0.0.1/repo",
    "owner/repo?x=1",
    "owner/repo#x",
    "owner/repo\n",
    "owner/re po",
    "/repo",
    "owner/",
]

BAD_COMMITS = [
    "--upload-pack=id",
    "-n",
    "HEAD",
    "main",
    "refs/heads/main",
    "a" * 6,
    "a" * 41,
    SHA + "\n",
    "aaaaaaa;id",
    "aaaaaaa..bbbbbbb",
    "aaaaaaa^{tree}",
]


@pytest.mark.parametrize("route", ["/system/analyze", "/system/generate"])
@pytest.mark.parametrize("repository", BAD_REPOSITORIES)
def test_a_repository_that_is_not_owner_name_is_400_before_any_git_call(store, no_git, route, repository):
    resp = TestClient(api.app).post(route, json={"repository": repository, "commit_id": SHA})

    assert (resp.status_code, resp.json()["code"]) == (400, "INVALID_REQUEST")
    assert no_git == []


@pytest.mark.parametrize("route", ["/system/analyze", "/system/generate"])
@pytest.mark.parametrize("field", ["commit_id", "base_commit"])
@pytest.mark.parametrize("commit", BAD_COMMITS)
def test_a_commit_that_is_not_7_to_40_hex_is_400_before_any_git_call(store, no_git, route, field, commit):
    body = {"repository": "owner/repo", "commit_id": SHA, field: commit}

    resp = TestClient(api.app).post(route, json=body)

    assert (resp.status_code, resp.json()["code"]) == (400, "INVALID_REQUEST")
    assert no_git == []


def test_a_well_formed_request_does_reach_the_clone(store, no_git):
    # shows the two tests above can fail: a request the pattern accepts is the one that reaches fetch
    resp = TestClient(api.app, raise_server_exceptions=False).post(
        "/system/analyze", json={"repository": "owner/repo", "commit_id": SHA})

    assert resp.status_code == 500
    assert [call[:3] for call in no_git] == [("owner/repo", SHA, None)]


@pytest.mark.parametrize("repository", ["--orphan/x", "-u/x", "owner/..", "owner/-x"])
def test_a_repository_the_pattern_accepts_reaches_git_only_inside_the_clone_url(repository):
    # a leading hyphen or dots pass the pattern; they stay harmless because git gets the value as part of
    # one URL argument under the fixed base, never as an argument of its own
    assert analysis.REPOSITORY.match(repository)
    assert fetch._remote_url(repository) == f"https://github.com/{repository}.git"
