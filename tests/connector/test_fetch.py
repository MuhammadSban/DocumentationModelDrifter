# checks the batched blob reader on a fresh blobless clone of a local bare repo (D11, issue #18):
# the same sources as a local checkout, a failed batch that fails at once, one download per read,
# and git calls held to the deadline with the clone kept afterwards (E30 keeps it; it used to be deleted)

import subprocess
from types import SimpleNamespace

import pytest

from drifter.check import LocalReader, read_sources
from GitHub_Connector import fetch as fetch_module
from GitHub_Connector.fetch import fetch
from GitHub_Connector.schemas import AnalysisError, ErrorCode
from GitHub_Connector.settings import get_settings
from models.common import write_model
from models.structural_model import generate_structural

CODE = {"src/app.py": "def charge(amount):\n    return amount\n", "src/util.py": "X = 1\n"}
OWNED = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/**"}], "schema_version": 1}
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


@pytest.fixture
def served(tmp_path, monkeypatch):
    # commits aligned code then a second author's change, serves both as owner/repo, and returns
    # the work checkout, the head SHA and the folder clones are made in
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    models = {
        "models/behavioral.json": write_model({"schema_version": 1, "states": [], "transitions": []}),
        "models/ownership.json": write_model(OWNED),
        "models/scope.json": write_model(SCOPE),
        "models/structural.json": write_model(generate_structural(CODE)),
    }
    _commit(work, {**CODE, **models})
    head = _commit(work, {"src/util.py": "X = 2\n", "tests/test_app.py": "def test_x():\n    pass\n"},
                   author="bob@x.com")
    bare = tmp_path / "remotes" / "owner" / "repo.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    _git(bare, "config", "uploadpack.allowFilter", "true")
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    _git(work, "push", "-q", str(bare), "main")
    clones = tmp_path / "clones"
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", (tmp_path / "remotes").as_uri() + "/")
    monkeypatch.setenv("DRIFTER_CLONE_DIR", str(clones))
    get_settings.cache_clear()
    yield work, head, clones
    get_settings.cache_clear()


def _kept(clones):
    # says whether the cache kept this repository's clone, which it does whatever the ending (E30)
    folders = [path for path in clones.iterdir() if path.is_dir()]
    return len(folders) == 1 and (folders[0] / "clone" / ".git").is_dir()


def test_the_remote_reader_reads_what_the_local_reader_reads(served):
    work, head, _ = served

    with fetch("owner/repo", head) as cmp:
        remote = read_sources(cmp)

    assert remote == read_sources(LocalReader(work, head))
    # pins what both read, so two empty answers cannot pass
    assert sorted(remote.files) == ["src/app.py", "src/util.py"]
    assert [c.author_email for c in remote.commits] == ["bob@x.com"]


def test_the_remote_reader_reads_a_file_at_a_given_commit(served):
    # lists and reads src/util.py at the base, which the head has changed, through one clone
    _, head, _ = served

    with fetch("owner/repo", head) as cmp:
        base = cmp.base
        at_base, at_head = cmp.tree(base), cmp.tree()
        blobs = cmp.read(["src/util.py"], base)

    assert at_base["src/util.py"] != at_head["src/util.py"]
    assert "tests/test_app.py" not in at_base
    assert blobs == {"src/util.py": b"X = 1\n"}


def test_an_unchanged_ownership_json_is_not_downloaded_again(served, monkeypatch):
    # runs the three batches it ran before the base read, /models, then the in-scope files' sizes
    # and their read, because ownership.json has the same blob at base and head. Counts batches,
    # not packs: a read of a blob the clone already holds adds no pack. A guard of the skip.
    _, head, _ = served
    run, batches = fetch_module._Git.run, []

    def counted(self, *args, **kwargs):
        # records each batch fetch before running it
        if "fetch" in args and "--stdin" in args:
            batches.append(kwargs.get("input"))
        return run(self, *args, **kwargs)

    monkeypatch.setattr(fetch_module._Git, "run", counted)

    with fetch("owner/repo", head) as cmp:
        assert cmp.tree(cmp.base)["models/ownership.json"] == cmp.tree()["models/ownership.json"]
        read_sources(cmp)

    assert len(batches) == 3


def test_sizes_come_from_git_without_reading_the_bytes(served, monkeypatch):
    # asks git for each blob's size after the batch fetch, at head and at the base, and never
    # runs cat-file --batch, which is the call that brings a blob's bytes into memory
    _, head, _ = served
    run, batches = fetch_module._Git.run, []

    def counted(self, *args, **kwargs):
        # records each cat-file --batch call before running it
        if "--batch" in args:
            batches.append(kwargs.get("input"))
        return run(self, *args, **kwargs)

    monkeypatch.setattr(fetch_module._Git, "run", counted)

    with fetch("owner/repo", head) as cmp:
        at_head = cmp.sizes(["src/app.py", "src/util.py"])
        at_base = cmp.sizes(["src/util.py"], cmp.base)

    assert at_head == {"src/app.py": len(CODE["src/app.py"]), "src/util.py": len(b"X = 2\n")}
    assert at_base == {"src/util.py": len(b"X = 1\n")}
    assert batches == []


def test_a_skipped_batch_fails_at_once_instead_of_fetching_lazily(served, monkeypatch):
    _, head, _ = served
    run = fetch_module._Git.run

    def no_batch(self, *args, **kwargs):
        # answers the batch fetch as if it succeeded without downloading anything
        if "fetch" in args and "--stdin" in args:
            return subprocess.CompletedProcess(args, 0, b"", b"")
        return run(self, *args, **kwargs)

    monkeypatch.setattr(fetch_module._Git, "run", no_batch)

    with fetch("owner/repo", head) as cmp, pytest.raises(AnalysisError) as err:
        cmp.read(["src/app.py"])

    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    assert "so the batch failed" in err.value.message


def test_one_read_leaves_exactly_two_promisor_packs(served):
    _, head, clones = served

    with fetch("owner/repo", head) as cmp:
        blobs = cmp.read(["models/scope.json", "src/app.py", "src/util.py"])
        packs = list(clones.glob("*/clone/.git/objects/pack/*.promisor"))

    assert blobs["src/util.py"] == b"X = 2\n"
    assert len(packs) == 2
    assert _kept(clones)


def test_the_batch_tells_the_server_no_commits_it_has(served, tmp_path):
    # GitHub leaves out a wanted blob reachable from a commit the client says it has, so the
    # batch must send no "have" lines; stock git sends the blob anyway, so this checks the cause
    _, head, _ = served
    trace = tmp_path / "packets.txt"

    with fetch("owner/repo", head) as cmp:
        cmp._git.env["GIT_TRACE_PACKET"] = str(trace)
        cmp.read(["src/app.py"])

    sent = [line for line in trace.read_text().splitlines() if "fetch> " in line]
    assert any("fetch> want " in line for line in sent)
    assert not [line for line in sent if "fetch> have " in line]


def test_a_git_call_over_its_timeout_fails_the_read(served):
    _, head, clones = served

    with fetch("owner/repo", head) as cmp, pytest.raises(AnalysisError) as err:
        # caps each git call far below what any call takes, once the clone exists
        cmp._git.timeout = 1e-6
        cmp.read(["src/app.py"])

    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    assert "A git call took longer than" in err.value.message
    assert _kept(clones)


def test_a_read_past_the_deadline_fails(served, monkeypatch):
    _, head, clones = served

    with pytest.raises(AnalysisError) as err:
        with fetch("owner/repo", head, deadline=1e12) as cmp:
            # moves the clock past the deadline once the clone exists
            monkeypatch.setattr(fetch_module, "time", SimpleNamespace(monotonic=lambda: 2e12))
            cmp.read(["src/app.py"])

    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    assert f"longer than {get_settings().analysis_deadline:g} s" in err.value.message
    assert _kept(clones)


def test_a_comparison_built_without_a_clone_says_so_when_asked_to_read():
    # fetch() always passes the git handle; one built by hand without it fails with a clear error, not an AttributeError
    cmp = fetch_module.Comparison(repo="owner/repo", head="a" * 40, base=None)

    with pytest.raises(RuntimeError, match="no clone"):
        cmp.tree()
    with pytest.raises(RuntimeError, match="no clone"):
        cmp.log()

