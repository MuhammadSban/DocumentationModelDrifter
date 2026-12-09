"""Guards CI holds for every route and every person, not only for an agent's tools (step 7.16).

A ruling in docs/decisions/RULED/ is never edited, renamed or removed: a new ruling supersedes it
(RULED/README.md). Only the README, the index, may change; this is the human's choice of
2026-12-09, strict with the index exempt. No symbolic link is tracked, so a committed link cannot
point a write at a file outside the checkout.

CI checks out the whole history (ci.yml, fetch-depth: 0), so a push to main's `before`, a pull
request's base or origin/main is there to compare with.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RULED = "docs/decisions/ruled/"
INDEX = RULED + "readme.md"
LINK_MODE = "120000"
NO_COMMIT = "0" * 40


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout


def _is_commit(repo: Path, rev: str) -> bool:
    done = subprocess.run(
        ["git", "cat-file", "-e", f"{rev}^{{commit}}"], cwd=repo, capture_output=True
    )
    return done.returncode == 0


def ruling_changes(repo: Path, base: str, head: str = "HEAD") -> list[str]:
    """Each ruling the range base..head modifies, removes or renames away, as 'status path'.

    Names compare case-blind, since Windows and macOS ignore case. A rename shows as a delete of
    the old name and an add of the new one, so moving a ruling is caught like removing it.
    """
    out = _git(repo, "diff", "--name-status", "--no-renames", "-z", base, head)
    fields = out.split("\0")
    found = []
    for status, path in zip(fields[0::2], fields[1::2]):
        name = path.lower()
        if name.startswith(RULED) and name != INDEX and status != "A":
            found.append(f"{status} {path}")
    return found


def tracked_links(repo: Path) -> list[str]:
    """Every path the index tracks as a symbolic link (mode 120000)."""
    out = _git(repo, "ls-files", "-s", "-z")
    links = []
    for entry in filter(None, out.split("\0")):
        meta, path = entry.split("\t", 1)
        if meta.split()[0] == LINK_MODE:
            links.append(path)
    return links


def _base(repo: Path) -> str | None:
    # compares a pull request with its split point from the base branch, a push to main with its
    # `before`, anything else with the split point from origin/main, or, on main itself, with HEAD's
    # first parent. A branch push never uses `before`: an edit in an earlier push would then pass.
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if event_path and Path(event_path).is_file():
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        pr_base = (event.get("pull_request") or {}).get("base", {}).get("sha")
        if pr_base and _is_commit(repo, pr_base):
            return _git(repo, "merge-base", "HEAD", pr_base).strip()
        before = event.get("before")
        if (event.get("ref") == "refs/heads/main" and before and before != NO_COMMIT
                and _is_commit(repo, before)):
            return before
    if _is_commit(repo, "origin/main"):
        split = _git(repo, "merge-base", "HEAD", "origin/main").strip()
        if split != _git(repo, "rev-parse", "HEAD").strip():
            return split
    if _is_commit(repo, "HEAD^1"):
        return "HEAD^1"
    return None


def test_no_ruling_is_edited_renamed_or_removed():
    base = _base(ROOT)
    if base is None:
        if os.environ.get("CI"):
            pytest.fail("no commit to compare with: CI must check out the history (fetch-depth: 0)")
        pytest.skip("no commit to compare with in this checkout")
    changed = ruling_changes(ROOT, base)
    assert not changed, (
        "a ruling is never edited, renamed or removed, only superseded by a new file "
        f"(docs/decisions/RULED/README.md); changed since {base[:12]}: {changed}"
    )


def test_no_symbolic_link_is_tracked():
    assert not tracked_links(ROOT), f"tracked symbolic links: {tracked_links(ROOT)}"


# planted violations on a scratch repository, so each check is seen to turn red


@pytest.fixture
def scratch(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "test")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "core.autocrlf", "false")
    ruled = repo / "docs" / "decisions" / "RULED"
    ruled.mkdir(parents=True)
    (ruled / "README.md").write_text("index\n", encoding="utf-8")
    (ruled / "A-1-first.md").write_text("ruling one\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo, _git(repo, "rev-parse", "HEAD").strip()


def _commit(repo: Path) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "change")


def test_an_edited_ruling_is_caught(scratch):
    repo, base = scratch
    (repo / "docs/decisions/RULED/A-1-first.md").write_text("ruling one, reworded\n", encoding="utf-8")
    _commit(repo)
    assert ruling_changes(repo, base) == ["M docs/decisions/RULED/A-1-first.md"]


def test_a_removed_ruling_is_caught(scratch):
    repo, base = scratch
    (repo / "docs/decisions/RULED/A-1-first.md").unlink()
    _commit(repo)
    assert ruling_changes(repo, base) == ["D docs/decisions/RULED/A-1-first.md"]


def test_a_renamed_ruling_is_caught(scratch):
    repo, base = scratch
    _git(repo, "mv", "docs/decisions/RULED/A-1-first.md", "docs/decisions/RULED/A-1-renamed.md")
    _commit(repo)
    assert ruling_changes(repo, base) == ["D docs/decisions/RULED/A-1-first.md"]


def test_a_new_ruling_and_an_index_change_pass(scratch):
    repo, base = scratch
    (repo / "docs/decisions/RULED/A-2-second.md").write_text("ruling two\n", encoding="utf-8")
    (repo / "docs/decisions/RULED/README.md").write_text("index, with A-2\n", encoding="utf-8")
    _commit(repo)
    assert ruling_changes(repo, base) == []


def test_a_change_outside_ruled_passes(scratch):
    repo, base = scratch
    (repo / "notes.md").write_text("not a ruling\n", encoding="utf-8")
    _commit(repo)
    assert ruling_changes(repo, base) == []


def _split_push(repo: Path, monkeypatch, event: dict) -> str:
    # plants a ruling edit in one push and an unrelated change in the next, then returns the base
    # _base picks for the second push's event
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    (repo / "docs/decisions/RULED/A-1-first.md").write_text("ruling one, reworded\n", encoding="utf-8")
    _commit(repo)
    first_push = _git(repo, "rev-parse", "HEAD").strip()
    (repo / "notes.md").write_text("unrelated\n", encoding="utf-8")
    _commit(repo)
    event_file = repo.parent / "event.json"
    event_file.write_text(json.dumps({k: (first_push if v == "FIRST" else v) for k, v in event.items()}),
                          encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event_file))
    return _base(repo)


def test_an_edit_in_an_earlier_branch_push_is_caught(scratch, monkeypatch):
    repo, _ = scratch
    base = _split_push(repo, monkeypatch, {"ref": "refs/heads/topic", "before": "FIRST"})
    assert ruling_changes(repo, base) == ["M docs/decisions/RULED/A-1-first.md"]


def test_an_edit_in_an_earlier_pull_request_push_is_caught(scratch, monkeypatch):
    repo, start = scratch
    base = _split_push(repo, monkeypatch, {"before": "FIRST", "pull_request": {"base": {"sha": start}}})
    assert ruling_changes(repo, base) == ["M docs/decisions/RULED/A-1-first.md"]


def test_a_push_to_main_compares_with_its_before(scratch, monkeypatch):
    repo, _ = scratch
    base = _split_push(repo, monkeypatch, {"ref": "refs/heads/main", "before": "FIRST"})
    assert ruling_changes(repo, base) == []


def test_a_tracked_link_is_caught(scratch):
    repo, _ = scratch
    # stages a link without making one on disk, which Windows may not allow
    blob = subprocess.run(
        ["git", "hash-object", "-w", "--stdin"], cwd=repo, input="../outside",
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    _git(repo, "update-index", "--add", "--cacheinfo", f"{LINK_MODE},{blob},docs/link")
    assert tracked_links(repo) == ["docs/link"]
