# snapshots a git repository so a test can show a check left it unchanged (step 9.3): its refs, its
# status, a hash of every worktree file and its object count

import hashlib
import os
import subprocess
from pathlib import Path

# keeps the snapshot from refreshing .git/index itself, and from reading any git config on the machine
QUIET = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **QUIET}).stdout


def _files(repo: Path) -> dict[str, str]:
    # hashes every file outside .git, by its path relative to the repository
    return {
        path.relative_to(repo).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(repo.rglob("*"))
        if path.is_file() and ".git" not in path.relative_to(repo).parts
    }


def snapshot(repo: Path, worktree: bool = True) -> dict:
    # records what a write to the repository would change; a bare repository has no worktree to compare
    state = {"refs": _git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
             "objects": _git(repo, "count-objects", "-v")}
    if worktree:
        state["status"] = _git(repo, "status", "--porcelain", "--ignored")
        state["files"] = _files(repo)
    return state
