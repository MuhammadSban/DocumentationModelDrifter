# checks the kept clone cache (Epic E30) on local bare repos, with no network: one clone per repository
# reused across requests, one lock per repository whose wait counts against the deadline, a refresh that
# keeps today's 404, and a bounded cache that heals itself

import contextlib
import os
import shutil
import subprocess
import threading
import time

import pytest

from drifter.check import read_sources
from GitHub_Connector import fetch as fetch_module
from GitHub_Connector.fetch import fetch
from GitHub_Connector.schemas import AnalysisError, ErrorCode
from GitHub_Connector.settings import get_settings
from models.common import write_model
from models.structural_model import generate_structural

CODE = {"src/app.py": "def charge(amount):\n    return amount\n"}
OWNED = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/**"}], "schema_version": 1}
SCOPE = {"exclude": ["tests/**"], "include": ["**/*.py"]}


def _git(cwd, *args, author="ana@x.com"):
    # runs one git command as a scripted author and returns its text
    return subprocess.run(["git", "-C", str(cwd), "-c", f"user.email={author}", "-c", "user.name=x", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def _serve(tmp_path, name, files=None):
    # commits code and a full /models in a work tree, pushes it to remotes/owner/<name>.git and returns
    # the work tree, the head SHA and the bare repo, so a test can push more commits or delete the remote
    work = tmp_path / f"work-{name}"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    code = files if files is not None else CODE
    models = {
        "models/behavioral.json": write_model({"schema_version": 1, "states": [], "transitions": []}),
        "models/ownership.json": write_model(OWNED),
        "models/scope.json": write_model(SCOPE),
        "models/structural.json": write_model(generate_structural(code)),
    }
    for path, text in {**code, **models}.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_bytes(text.encode())
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "first")
    head = _git(work, "rev-parse", "HEAD")
    bare = tmp_path / "remotes" / "owner" / f"{name}.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    _git(bare, "config", "uploadpack.allowFilter", "true")
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    _git(work, "push", "-q", str(bare), "main")
    # points the bare repo's HEAD at the branch it actually has, as every real remote does. Without this
    # the default branch of `git init --bare` decides it, which is `main` only where init.defaultBranch
    # says so: on a runner with no global git config it is `master`, the clone then finds HEAD dangling
    # and makes no local branch at all, and a bare branch name resolves to nothing.
    _git(bare, "symbolic-ref", "HEAD", "refs/heads/main")
    return work, head, bare


@pytest.fixture
def cache(tmp_path, monkeypatch):
    # serves one repository as owner/repo and points the cache root at a folder this test owns
    root = tmp_path / "cache"
    monkeypatch.setenv("DRIFTER_REMOTE_BASE_URL", (tmp_path / "remotes").as_uri() + "/")
    monkeypatch.setenv("DRIFTER_CLONE_DIR", str(root))
    get_settings.cache_clear()
    work, head, bare = _serve(tmp_path, "repo")
    yield work, head, bare, root
    get_settings.cache_clear()


@pytest.fixture
def recorder(monkeypatch):
    # records the arguments of every git call, so a test can prove a clone did or did not happen
    calls: list[tuple] = []
    run = fetch_module._Git.run

    def record(self, *args, **kwargs):
        calls.append(args)
        return run(self, *args, **kwargs)

    monkeypatch.setattr(fetch_module._Git, "run", record)
    return calls


def _ran(calls, name):
    # says whether any recorded git call was this subcommand
    return any(name in args for args in calls)


@contextlib.contextmanager
def _held(repo, head):
    # keeps one fetch context open in another thread for the body of this one, so a second fetch of the
    # same repository meets a lock that is really held
    opened, release, failed = threading.Event(), threading.Event(), []

    def hold():
        try:
            with fetch(repo, head):
                opened.set()
                release.wait(30)
        except BaseException as err:  # reported to the test rather than lost in the thread
            failed.append(err)
            opened.set()

    thread = threading.Thread(target=hold, daemon=True)
    thread.start()
    assert opened.wait(30), "the held context never opened"
    assert not failed, f"the held context failed: {failed!r}"
    try:
        yield
    finally:
        release.set()
        thread.join(30)


def test_a_second_check_of_the_same_repo_runs_no_clone(cache, recorder):
    _, head, _, _ = cache

    with fetch("owner/repo", head) as first:
        assert first.head == head
    first_calls = len(recorder)
    assert _ran(recorder, "clone")

    with fetch("owner/repo", head) as second:
        assert second.head == head

    assert not _ran(recorder[first_calls:], "clone")


def test_the_cache_keeps_the_clone_after_the_request(cache):
    _, head, _, root = cache

    with fetch("owner/repo", head):
        pass

    kept = [path for path in root.iterdir() if path.is_dir()]
    assert len(kept) == 1
    assert (kept[0] / "clone" / ".git").is_dir()


def test_a_cached_check_answers_what_a_fresh_one_answers(cache):
    _, head, _, _ = cache

    with fetch("owner/repo", head) as fresh:
        first = read_sources(fresh)
    with fetch("owner/repo", head) as cached:
        second = read_sources(cached)

    assert first == second
    # pins what both read, so two empty answers cannot pass
    assert sorted(first.files) == ["src/app.py"]


def test_two_checks_of_one_repo_do_not_share_the_clone_at_once(cache, recorder):
    _, head, _, _ = cache

    with fetch("owner/repo", head):  # makes the clone, so the second attempt has only the lock to wait for
        pass
    with _held("owner/repo", head):
        held_calls = len(recorder)
        started = time.monotonic()
        with pytest.raises(AnalysisError) as err:
            with fetch("owner/repo", head, deadline=time.monotonic() + 0.5):
                pass
        waited = time.monotonic() - started

    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    # it waited for the lock, and never reached git: both together rule out the deadline check in _Git.run
    assert waited >= 0.4
    assert recorder[held_calls:] == []


def test_checks_of_different_repos_are_not_blocked_by_each_other(cache, tmp_path):
    _, head, _, _ = cache
    _, other_head, _ = _serve(tmp_path, "other")

    with _held("owner/repo", head):
        started = time.monotonic()
        with fetch("owner/other", other_head) as cmp:
            assert cmp.head == other_head
        waited = time.monotonic() - started

    assert waited < 20


def test_the_repo_lock_is_released_after_a_failure(cache):
    _, head, _, _ = cache

    with pytest.raises(RuntimeError):
        with fetch("owner/repo", head):
            raise RuntimeError("the caller's body raised, as read() does on a bad batch")

    # a release written after the yield instead of in a finally would make this wait out the deadline
    with fetch("owner/repo", head, deadline=time.monotonic() + 10) as cmp:
        assert cmp.head == head


def test_a_commit_pushed_after_the_clone_is_found(cache):
    work, head, _, _ = cache

    with fetch("owner/repo", head):
        pass
    (work / "src" / "app.py").write_bytes(b"def charge(amount):\n    return amount * 2\n")
    _git(work, "commit", "-qam", "second")
    pushed = _git(work, "rev-parse", "HEAD")
    _git(work, "push", "-q", str(work.parent / "remotes" / "owner" / "repo.git"), "main")

    # the short SHA is the case a route can reach, since every caller validates 7 to 40 hex first
    with fetch("owner/repo", pushed[:7]) as cmp:
        assert cmp.head == pushed


def test_a_branch_name_resolves_to_the_current_head(cache):
    work, head, _, _ = cache

    with fetch("owner/repo", head):
        pass
    (work / "src" / "app.py").write_bytes(b"def charge(amount):\n    return amount * 3\n")
    _git(work, "commit", "-qam", "third")
    pushed = _git(work, "rev-parse", "HEAD")
    _git(work, "push", "-q", str(work.parent / "remotes" / "owner" / "repo.git"), "main")

    # without the local-head fast-forward this resolves to the commit the clone was made at
    with fetch("owner/repo", "main") as cmp:
        assert cmp.head == pushed


def test_a_short_sha_for_an_unreachable_commit_is_not_found(cache):
    work, head, bare, _ = cache
    _git(work, "checkout", "-q", "-b", "side")
    (work / "src" / "app.py").write_bytes(b"def charge(amount):\n    return amount + 1\n")
    _git(work, "commit", "-qam", "side")
    side = _git(work, "rev-parse", "HEAD")
    _git(work, "push", "-q", str(bare), "side")

    # brings the side commit into the kept store by its full id, as _resolve does
    with fetch("owner/repo", side) as cmp:
        assert cmp.head == side
    _git(bare, "update-ref", "-d", "refs/heads/side")

    # auto-gc is off, so the object is still there; a fresh clone would answer 404, and so must this
    with pytest.raises(AnalysisError) as err:
        with fetch("owner/repo", side[:7]):
            pass

    assert err.value.code == ErrorCode.COMMIT_NOT_FOUND


def test_a_repo_that_disappeared_is_a_404(cache):
    _, head, bare, _ = cache

    with fetch("owner/repo", head):
        pass
    fetch_module._rmtree(bare)

    # the refresh fails where a clone would have, so docs/contract/spec-v1.1.md:63 still holds
    with pytest.raises(AnalysisError) as err:
        with fetch("owner/repo", head):
            pass

    assert err.value.code == ErrorCode.REPOSITORY_NOT_FOUND


def test_the_cache_keeps_at_most_the_configured_repos(cache, tmp_path, monkeypatch):
    _, head, _, root = cache
    _, other_head, _ = _serve(tmp_path, "other")
    monkeypatch.setattr(fetch_module, "CACHED_REPOS", 1)

    with fetch("owner/repo", head):
        pass
    first = {path.name for path in root.iterdir() if path.is_dir()}
    with fetch("owner/other", other_head):
        pass

    kept = {path.name for path in root.iterdir() if path.is_dir()}
    assert len(kept) == 1
    assert kept != first


def test_a_failed_clone_leaves_no_cache_directory(cache):
    _, _, _, root = cache

    with pytest.raises(AnalysisError) as err:
        with fetch("owner/missing", "0" * 40):
            pass

    assert err.value.code == ErrorCode.REPOSITORY_NOT_FOUND
    # nothing half-made is left, so the next attempt clones afresh instead of inheriting it
    assert [path for path in root.iterdir() if path.is_dir()] == []


def test_a_cache_directory_without_a_clone_is_remade(cache):
    _, head, _, root = cache

    with fetch("owner/repo", head):
        pass
    folder = next(path for path in root.iterdir() if path.is_dir())
    fetch_module._rmtree(folder / "clone")

    with fetch("owner/repo", head) as cmp:
        assert cmp.head == head
    assert (folder / "clone" / ".git").is_dir()


def test_a_disk_too_full_to_clone_is_a_500_not_a_404(cache, monkeypatch):
    _, head, _, _ = cache
    low = shutil.disk_usage(".")._replace(free=fetch_module.MIN_FREE_BYTES - 1)
    monkeypatch.setattr(fetch_module.shutil, "disk_usage", lambda _path: low)

    with pytest.raises(AnalysisError) as err:
        with fetch("owner/repo", head):
            pass

    # a clone started on a full disk fails, and a failed clone reads as REPOSITORY_NOT_FOUND, which
    # would report a healthy public repository as missing
    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    assert "MiB of disk left" in err.value.message


def test_a_clone_that_runs_out_of_space_is_a_500_not_a_404(cache, monkeypatch):
    _, head, _, _ = cache
    run = fetch_module._Git.run

    def out_of_space(self, *args, **kwargs):
        if "clone" in args:
            return subprocess.CompletedProcess(args, 128, b"", b"fatal: write error: No space left on device")
        return run(self, *args, **kwargs)

    monkeypatch.setattr(fetch_module._Git, "run", out_of_space)

    with pytest.raises(AnalysisError) as err:
        with fetch("owner/repo", head):
            pass

    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    assert "out of disk space" in err.value.message


def test_the_budget_evicts_another_repo_before_it_clones(cache, tmp_path, monkeypatch):
    _, head, _, root = cache
    _, other_head, _ = _serve(tmp_path, "other")

    with fetch("owner/repo", head):
        pass
    first = {path.name for path in root.iterdir() if path.is_dir()}
    monkeypatch.setattr(fetch_module, "MAX_CACHE_BYTES", 1)

    with fetch("owner/other", other_head):
        pass

    kept = {path.name for path in root.iterdir() if path.is_dir()}
    assert first - kept == first, "the over-budget repository should be gone"


def test_an_over_budget_repo_drops_its_own_clone_and_clones_again(cache, recorder, monkeypatch):
    _, head, _, root = cache

    with fetch("owner/repo", head):
        pass
    monkeypatch.setattr(fetch_module, "MAX_CACHE_BYTES", 1)
    before = len(recorder)

    # auto-gc never reclaims inside a kept clone, so the only way back under budget is a fresh clone
    with fetch("owner/repo", head) as cmp:
        assert cmp.head == head

    assert _ran(recorder[before:], "clone")


def test_each_check_logs_whether_the_cache_was_hit(cache, capfd):
    _, head, _, _ = cache

    with fetch("owner/repo", head):
        pass
    with fetch("owner/repo", head):
        pass

    lines = [line for line in capfd.readouterr().err.splitlines() if line.startswith("clone-cache ")]
    assert len(lines) == 2
    assert lines[0].startswith("clone-cache miss repo=owner/repo bytes=")
    assert lines[1].startswith("clone-cache hit repo=owner/repo bytes=")


@pytest.mark.skipif(os.name == "nt", reason="flock is POSIX; the service runs on Linux only")
def test_a_second_process_holding_the_clone_is_a_500(cache):
    _, head, _, root = cache

    with fetch("owner/repo", head):
        pass
    # flock belongs to the open file description, so a second descriptor stands in for a second worker
    import fcntl

    held = os.open(root / f"{fetch_module._cache_dir('owner/repo').name}.lock", os.O_CREAT | os.O_RDWR, 0o600)
    fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        with pytest.raises(AnalysisError) as err:
            with fetch("owner/repo", head):
                pass
    finally:
        fcntl.flock(held, fcntl.LOCK_UN)
        os.close(held)

    assert err.value.code == ErrorCode.ANALYSIS_FAILED
    assert "one worker" in err.value.message
