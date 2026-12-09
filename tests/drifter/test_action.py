# checks how drifter.yml picks the base and the head of a check (python -m drifter.action): the pull
# request's ends (ACT-1), a push's before, a new branch's split point (ACT-2), a new repository's root
# (E24-b, OWN-2), and no verdict with an empty answer file when there is no base (ACT-2, E24-a)

import json
import subprocess

import pytest

from drifter import action

ZERO = "0" * 40
AUTHOR = ["-c", "user.email=ana@x.com", "-c", "user.name=ana"]


def _git(path, *args):
    # runs git in path as one scripted author and returns its stdout
    return subprocess.run(["git", "-C", str(path), *AUTHOR, *args], check=True, capture_output=True, text=True).stdout.strip()


def _commit(path, message):
    # commits an empty change and returns its sha
    _git(path, "commit", "-q", "--allow-empty", "-m", message)
    return _git(path, "rev-parse", "HEAD")


def _has(path, sha):
    # tells whether the repository holds the commit
    return subprocess.run(["git", "-C", str(path), "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True).returncode == 0


def _is_ancestor(path, old, new):
    # tells whether old is an ancestor of new
    return subprocess.run(["git", "-C", str(path), "merge-base", "--is-ancestor", old, new]).returncode == 0


@pytest.fixture
def origin(tmp_path):
    # makes a bare origin that serves any commit by sha, as GitHub does, and a work repository pushing to it
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    _git(bare, "config", "uploadpack.allowAnySHA1InWant", "true")
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    _git(work, "remote", "add", "origin", str(bare))
    return bare, work


def _clone(tmp_path, bare):
    # clones the origin as actions/checkout does with fetch-depth 0; --no-local copies no unreachable commit
    co = tmp_path / "checkout"
    subprocess.run(["git", "clone", "-q", "--no-local", str(bare), str(co)], check=True)
    return co


def _push_event(before, after, ref="refs/heads/main"):
    # builds the fields of a push payload drifter.action reads
    return {"before": before, "after": after, "ref": ref, "repository": {"default_branch": "main"}}


def test_a_pull_request_is_judged_from_its_base_to_its_last_commit(tmp_path, origin):
    bare, work = origin
    a = _commit(work, "a")
    _git(work, "switch", "-q", "-c", "feature")
    b = _commit(work, "b")
    _git(work, "switch", "-q", "main")
    c = _commit(work, "c")
    _git(work, "push", "-q", "origin", "main", "feature")
    co = _clone(tmp_path, bare)
    # checks out a merge commit, as GitHub does on pull_request, so the head is told apart from it
    _git(co, "checkout", "-q", "--detach", c)
    _git(co, "merge", "-q", "--no-edit", b)
    merge = _git(co, "rev-parse", "HEAD")
    assert merge not in (b, c) and len(_git(co, "rev-list", "--parents", "-n", "1", merge).split()) == 3
    assert a

    event = {"pull_request": {"base": {"sha": c}, "head": {"sha": b}}}

    assert action.choose(co, "pull_request", event) == (c, b)


def test_a_fast_forward_push_is_judged_from_before(tmp_path, origin):
    bare, work = origin
    a = _commit(work, "a")
    b = _commit(work, "b")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)
    assert _is_ancestor(co, a, b)

    assert action.choose(co, "push", _push_event(a, b)) == (a, b)


def test_a_force_push_is_judged_from_before_itself(tmp_path, origin):
    bare, work = origin
    a = _commit(work, "a")
    old = _commit(work, "old")
    _git(work, "branch", "old")
    _git(work, "reset", "-q", "--hard", a)
    new = _commit(work, "new")
    _git(work, "push", "-q", "origin", "main", "old")
    co = _clone(tmp_path, bare)
    assert _has(co, old) and not _is_ancestor(co, old, new)

    # spec 3.2: the ownership.json "as it was before the push", which is before, never the merge-base
    assert action.choose(co, "push", _push_event(old, new)) == (old, new)


@pytest.mark.parametrize("ref", ["refs/heads/feature", "refs/tags/v1"])
def test_a_new_branch_or_tag_is_judged_from_where_it_split_from_the_default_branch(tmp_path, origin, ref):
    bare, work = origin
    a = _commit(work, "a")
    _git(work, "switch", "-q", "-c", "feature")
    b = _commit(work, "b")
    _git(work, "tag", "v1")
    _git(work, "switch", "-q", "main")
    _commit(work, "c")
    _git(work, "push", "-q", "origin", "main", "feature", "v1")
    co = _clone(tmp_path, bare)
    assert _has(co, b) and _git(co, "rev-parse", "origin/main") not in (a, b)

    assert action.choose(co, "push", _push_event(ZERO, b, ref)) == (a, b)


def test_a_new_repository_whose_head_is_its_root_commit_has_no_base(tmp_path, origin):
    bare, work = origin
    root = _commit(work, "root")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)
    assert _git(co, "rev-list", "--parents", "-n", "1", root).split() == [root]

    # OWN-2, E24-b: no --base, so drifter check judges the root commit with its own ownership.json
    assert action.choose(co, "push", _push_event(ZERO, root)) == ("", root)


def test_a_new_repository_with_several_commits_is_judged_from_its_root(tmp_path, origin):
    bare, work = origin
    root = _commit(work, "root")
    _commit(work, "second")
    head = _commit(work, "third")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)
    assert len(_git(co, "rev-list", "--parents", "-n", "1", head).split()) == 2

    assert action.choose(co, "push", _push_event(ZERO, head)) == (root, head)


def test_a_before_missing_from_the_checkout_is_fetched_from_origin(tmp_path, origin):
    bare, work = origin
    a = _commit(work, "a")
    gone = _commit(work, "gone")
    _git(work, "push", "-q", "origin", "main", f"{gone}:refs/heads/gone")
    _git(work, "push", "-q", "origin", "--delete", "gone")
    _git(work, "reset", "-q", "--hard", a)
    head = _commit(work, "head")
    _git(work, "push", "-q", "--force", "origin", "main")
    co = _clone(tmp_path, bare)
    assert _has(bare, gone) and not _has(co, gone)

    assert action.choose(co, "push", _push_event(gone, head)) == (gone, head)


def test_a_before_on_neither_side_gives_no_base(tmp_path, origin):
    bare, work = origin
    head = _commit(work, "head")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)
    missing = "1" * 40
    assert not _has(co, missing) and not _has(bare, missing)

    with pytest.raises(action.NoBase):
        action.choose(co, "push", _push_event(missing, head))


def test_the_ref_and_base_inputs_must_come_together_and_resolve(tmp_path, origin):
    bare, work = origin
    a = _commit(work, "a")
    b = _commit(work, "b")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)
    event = _push_event(ZERO, b)

    assert action.choose(co, "push", event, ref=b, base=a) == (a, b)
    for ref, base in [(b, ""), ("", a), (b, "2" * 40), ("2" * 40, a)]:
        with pytest.raises(action.NoBase):
            action.choose(co, "push", event, ref=ref, base=base)


def test_a_deleted_branch_and_an_unknown_event_give_no_base(tmp_path, origin):
    bare, work = origin
    a = _commit(work, "a")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)

    with pytest.raises(action.NoBase):
        action.choose(co, "push", _push_event(a, ZERO))
    with pytest.raises(action.NoBase):
        action.choose(co, "workflow_dispatch", {})


def _main(tmp_path, monkeypatch, capsys, co, event):
    # runs main as drifter.yml does and returns its exit code, stdout, stderr, the outputs file and the answer path
    path, out, answer = tmp_path / "event.json", tmp_path / "outputs", tmp_path / "answer.json"
    path.write_text(json.dumps(event), encoding="utf-8")
    out.write_text("", encoding="utf-8")
    for name, value in {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": str(path), "GITHUB_OUTPUT": str(out)}.items():
        monkeypatch.setenv(name, value)
    for name in ("DRIFTER_REF", "DRIFTER_BASE"):
        monkeypatch.delenv(name, raising=False)
    code = action.main([str(co), str(answer)])
    std = capsys.readouterr()
    return code, std.out, std.err, out.read_text(encoding="utf-8"), answer


def test_main_writes_the_two_outputs_and_no_answer(tmp_path, origin, monkeypatch, capsys):
    bare, work = origin
    a = _commit(work, "a")
    b = _commit(work, "b")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)

    code, out, err, outputs, answer = _main(tmp_path, monkeypatch, capsys, co, _push_event(a, b))

    assert (code, out, err) == (0, "", "")
    assert outputs.splitlines() == [f"base={a}", f"head={b}"]
    assert not answer.exists()


def test_main_without_a_base_writes_an_empty_answer_and_one_error_line(tmp_path, origin, monkeypatch, capsys):
    bare, work = origin
    head = _commit(work, "head")
    _git(work, "push", "-q", "origin", "main")
    co = _clone(tmp_path, bare)

    code, out, err, outputs, answer = _main(tmp_path, monkeypatch, capsys, co, _push_event("1" * 40, head))

    assert (code, out, outputs) == (2, "", "")
    assert len(err.splitlines()) == 1 and err.startswith("::error::No verdict: ")
    # E24-a: an empty file, the same ending as a crash of drifter check, so the report gives no verdict
    assert answer.read_bytes() == b""
