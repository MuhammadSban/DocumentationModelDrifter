# reads the analysed repo from GitHub with git, the hosted service's reader; the CLI reads a local checkout with drifter.check.LocalReader

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from drifter.check import LOG_ARGS, REGULAR
from GitHub_Connector import rules
from GitHub_Connector.schemas import AnalysisError, ChangeType, ErrorCode
from GitHub_Connector.settings import get_settings

# maps git's status letters to the contract's change types
_STATUS = {
    "A": ChangeType.ADDED,
    "M": ChangeType.MODIFIED,
    "D": ChangeType.DELETED,
    "R": ChangeType.RENAMED,
    "T": ChangeType.TYPE_CHANGED,
}

# lists symlinks and submodules in changes[] and skips them unread, as the reference does (decision T12-Q10)
LINKS = {"120000", "160000"}

# names the one skip reason v1.1 allows, for a path off the mapping's allowlist (v1.1 SPEC section 5.1)
SKIP_UNSUPPORTED = "UNSUPPORTED_FILE_TYPE"

# holds the kept clones when no clone_dir is set, one folder per repository inside it (Epic E30)
CACHE_FOLDER = "drifter-clones"

# keeps at most this many repositories cached, least recently used first out; a test lowers it
CACHED_REPOS = 10

# one lock per cached repository, so two checks never run git in one directory at once; the registry
# itself is guarded, and each lock stays non-reentrant so a holder skips its own folder when evicting
_locks_guard = threading.Lock()
_locks: dict[str, threading.Lock] = {}


@dataclass(frozen=True)
class FileChange:
    # describes one changed path as git reports it
    path: str
    change_type: ChangeType
    old_path: str | None = None


@dataclass(frozen=True)
class SkippedFile:
    # names a changed path that could not be checked, with a reason code
    path: str
    reason: str


@dataclass
class Comparison:
    # carries what changed between base and head, valid only inside fetch()
    repo: str
    head: str
    base: str | None
    changes: list[FileChange] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    _git: _Git | None = None
    _tree: dict[str, str] | None = None

    def _handle(self) -> _Git:
        # returns the clone's git handle, which fetch() always sets; a comparison built without one reads nothing
        if self._git is None:
            raise RuntimeError("this comparison has no clone to read from")
        return self._git

    def tree(self, commit: str | None = None) -> dict[str, str]:
        # maps every readable file at head, or at another commit, to its object, so a caller
        # chooses what to read before any of it is downloaded; symlinks and submodules are left
        # out, as unread. No sizes: ls-tree -l reports them only by fetching every blob, which is
        # the file-by-file crawl the batch below exists to avoid, so size is judged after the download.
        if commit is not None and commit != self.head:
            return self.tree_at(commit)
        if self._tree is None:
            self._tree = self.tree_at(self.head)
        return self._tree

    def tree_at(self, commit: str) -> dict[str, str]:
        # lists any commit in the clone the same way, so a caller that compares two commits reads
        # both through one clone; only head's listing is cached, being the one read twice
        raw = self._handle().run("ls-tree", "-r", "-z", commit).stdout
        tree: dict[str, str] = {}
        for entry in raw.decode("utf-8", "surrogateescape").split("\0"):
            if not entry:
                continue
            meta, _, path = entry.partition("\t")
            mode, _, sha = meta.split()
            if mode in REGULAR:
                tree[path] = sha
        return tree

    def sizes(self, paths: list[str], commit: str | None = None) -> dict[str, int]:
        # returns each path's size in bytes at head, or at another commit, without reading its bytes:
        # the same one-batch download as read, then git's size of each blob, so a caller can refuse
        # a file over its limit before read brings it into memory (T04, path 2). A later read of the
        # same blobs downloads nothing again, git skipping a fetch whose objects are all present.
        at = commit or self.head
        tree = self.tree() if at == self.head else self.tree_at(at)
        unknown = [path for path in paths if path not in tree]
        if unknown:
            raise AnalysisError(ErrorCode.ANALYSIS_FAILED, f"{unknown[0]} is not a file at {at}")
        if not paths:
            return {}
        shas = sorted({tree[path] for path in paths})
        # sends no "have" lines, as read does
        git = self._handle()
        proc = git.run(
            "-c", "fetch.negotiationAlgorithm=noop",
            "fetch", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "--stdin", "origin",
            input=_lines(shas), check=False,
        )
        if proc.returncode != 0:
            raise AnalysisError(ErrorCode.ANALYSIS_FAILED, f"{len(shas)} files could not be downloaded")
        # asks with lazy fetching off, as _blobs does, so a missing object is the batch having failed
        git.env["GIT_NO_LAZY_FETCH"] = "1"
        try:
            raw = git.run("cat-file", "--batch-check", input=_lines(shas)).stdout
        finally:
            del git.env["GIT_NO_LAZY_FETCH"]
        sizes: dict[str, int] = {}
        for line in raw.decode().splitlines():
            # reads "<sha> blob <size>", or "<sha> missing"
            header = line.split(" ")
            if len(header) != 3:
                raise AnalysisError(
                    ErrorCode.ANALYSIS_FAILED,
                    f"the download did not bring {header[0]}, so the batch failed",
                )
            sizes[header[0]] = int(header[2])
        return {path: sizes[tree[path]] for path in paths}

    def read(self, paths: list[str], commit: str | None = None) -> dict[str, bytes]:
        # returns each path's bytes at head, or at another commit of the same clone, downloading
        # every blob in one fetch so a check never crawls file by file; a batch that does not
        # bring them all fails at once (D11)
        at = commit or self.head
        tree = self.tree() if at == self.head else self.tree_at(at)
        unknown = [path for path in paths if path not in tree]
        if unknown:
            raise AnalysisError(ErrorCode.ANALYSIS_FAILED, f"{unknown[0]} is not a file at {at}")
        if not paths:
            return {}
        shas = sorted({tree[path] for path in paths})
        # sends no "have" lines, as git's own lazy fetch does: GitHub leaves out a wanted blob
        # reachable from a commit the client says it has
        proc = self._handle().run(
            "-c", "fetch.negotiationAlgorithm=noop",
            "fetch", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "--stdin", "origin",
            input=_lines(shas), check=False,
        )
        if proc.returncode != 0:
            raise AnalysisError(ErrorCode.ANALYSIS_FAILED, f"{len(shas)} files could not be downloaded")
        blobs = self._blobs(shas)
        return {path: blobs[tree[path]] for path in paths}

    def _blobs(self, shas: list[str]) -> dict[str, bytes]:
        # reads objects the batch already brought, with lazy fetching off (git 2.44+ honours the
        # flag), so a missing one is the batch having failed and not a slow object-by-object fetch
        git = self._handle()
        git.env["GIT_NO_LAZY_FETCH"] = "1"
        try:
            raw = git.run("cat-file", "--batch", input=_lines(shas)).stdout
        finally:
            del git.env["GIT_NO_LAZY_FETCH"]
        blobs: dict[str, bytes] = {}
        at = 0
        while at < len(raw):
            # reads "<sha> blob <size>" then that many bytes and the newline after them
            end = raw.index(b"\n", at)
            header = raw[at:end].split(b" ")
            if len(header) != 3:
                raise AnalysisError(
                    ErrorCode.ANALYSIS_FAILED,
                    f"the download did not bring {header[0].decode()}, so the batch failed",
                )
            size = int(header[2])
            blobs[header[0].decode()] = raw[end + 1:end + 1 + size]
            at = end + 1 + size + 1
        return blobs

    def log(self) -> str:
        # returns the commits the ownership check judges, newest first: those base..head, or the
        # head alone for a root commit (spec 3.1). Text, so the check owns the parsing.
        span = f"{self.base}..{self.head}" if self.base else self.head
        return self._handle().out(*LOG_ARGS, span)

    def history(self) -> str:
        # returns every commit reachable from head, for proposing ownership as drifter init does
        return self._handle().out(*LOG_ARGS, self.head)


def _lines(values: list[str]) -> bytes:
    # feeds one value per line to a git command that reads its input
    return ("\n".join(values) + "\n").encode()


class _Git:
    # runs git anonymously inside one temporary clone

    def __init__(self, workdir: Path, deadline: float | None = None) -> None:
        self.workdir = workdir
        self.deadline = deadline
        self.timeout = get_settings().git_timeout
        self.env = {
            **os.environ,
            "GIT_TERMINAL_PROMPT": "0",  # fails a private repo at once instead of asking
            "GIT_ASKPASS": "",
            "SSH_ASKPASS": "",
            "LC_ALL": "C",
        }

    def run(
        self, *args: str, cwd: Path | None = None, check: bool = True, input: bytes | None = None
    ) -> subprocess.CompletedProcess[bytes]:
        # runs one git command with no credential helper, returns raw bytes
        cmd = ["git", "-c", "credential.helper=", "-c", "core.quotepath=false", *args]
        limit, overall = self.timeout, False
        if self.deadline is not None:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise _deadline_passed()
            if remaining < limit:
                limit, overall = remaining, True
        proc = _run(cmd, cwd or self.workdir / "clone", self.env, input or b"", limit)
        if proc is None:
            if overall:
                raise _deadline_passed()
            raise AnalysisError(ErrorCode.ANALYSIS_FAILED, f"A git call took longer than {self.timeout:g} s")
        if check and proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, cmd, proc.stdout, proc.stderr)
        return proc

    def ok(self, *args: str) -> bool:
        # reports whether a git command succeeds, used for probes like rev-parse
        return self.run(*args, check=False).returncode == 0

    def out(self, *args: str) -> str:
        # runs a git command and returns its trimmed text output
        return self.run(*args).stdout.decode("utf-8", "surrogateescape").strip()


def _deadline_passed() -> AnalysisError:
    # words the overall deadline failure
    return AnalysisError(
        ErrorCode.ANALYSIS_FAILED,
        f"The analysis took longer than {get_settings().analysis_deadline:g} s",
    )


def _run(cmd: list[str], cwd: Path, env: dict, data: bytes, limit: float):
    # runs one process in its own group, killing the whole group if it overruns; None on timeout
    # asks for the group the platform's way: a creation flag on Windows, a new session elsewhere
    if sys.platform == "win32":
        flags, session = subprocess.CREATE_NEW_PROCESS_GROUP, False
    else:
        flags, session = 0, True
    proc = subprocess.Popen(
        cmd, cwd=cwd, env=env, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=flags, start_new_session=session,
    )
    try:
        out, err = proc.communicate(data, timeout=limit)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        proc.communicate()
        return None
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _kill_group(proc: subprocess.Popen) -> None:
    # stops git and every helper it started, such as upload-pack or index-pack
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        import signal

        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    proc.kill()


def _remote_url(repo: str) -> str:
    # builds the clone URL, tests repoint the base at local bare repos
    base = get_settings().remote_base_url
    return base.rstrip("/") + "/" + repo + ".git"


def _rmtree(path: Path) -> None:
    # deletes a clone, clearing read-only bits that git sets on pack files (Windows)
    def _retry(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_retry)
    else:
        shutil.rmtree(path, onerror=_retry)


def _cache_root() -> Path:
    # names the folder the kept clones live in: the container's own disk, never the run store's volume
    root = get_settings().clone_dir or Path(tempfile.gettempdir()) / CACHE_FOLDER
    # 0700 because the system temp folder is world-writable and the service reads repository code out of this one
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def _cache_dir(repo: str) -> Path:
    # names one repository's folder by its clone URL, so the same owner/name on two remotes never share one
    return _cache_root() / hashlib.sha256(_remote_url(repo).encode()).hexdigest()[:32]


def _lock_for(key: str) -> threading.Lock:
    # hands out the one lock of a cached repository, making it on first use
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


@contextmanager
def _repo_lock(key: str, deadline: float | None) -> Iterator[None]:
    # holds one repository's lock for a whole context, because read() writes blobs into the clone after
    # fetch() has yielded, so the write window is the context and nothing finer would be honest. The wait
    # counts against the deadline, as the slot wait does; the clamp is needed at both ends, since a
    # deadline far away overflows the platform's time type and one gone by is a negative timeout.
    lock = _lock_for(key)
    if deadline is None:
        lock.acquire()
    elif not lock.acquire(timeout=min(threading.TIMEOUT_MAX, max(0.0, deadline - time.monotonic()))):
        raise _deadline_passed()
    try:
        yield
    finally:
        lock.release()


def _evict(root: Path, keep: int) -> None:
    # makes room before a new clone, oldest first by the stamp each context leaves. A folder whose lock
    # is held is skipped, so one another request is reading is never removed; the caller's own folder is
    # skipped the same way, because a non-reentrant lock refuses the thread that already holds it.
    folders = [path for path in root.iterdir() if path.is_dir()]
    excess = len(folders) - max(0, keep - 1)
    for folder in sorted(folders, key=lambda path: path.stat().st_mtime):
        if excess <= 0:
            return
        lock = _lock_for(folder.name)
        if not lock.acquire(blocking=False):
            continue
        try:
            _rmtree(folder)
            excess -= 1
        except OSError:
            pass
        finally:
            lock.release()


def _ensure_clone(git: _Git, repo: str) -> bool:
    # clones a repository the cache does not hold yet and keeps it; says whether this call made the clone
    clone = git.workdir / "clone"
    if (clone / ".git").is_dir():
        return False
    if clone.exists():
        # a half-made clone from an attempt that failed; git clone refuses a folder with anything in it
        _rmtree(clone)
    _evict(git.workdir.parent, CACHED_REPOS)
    git.workdir.mkdir(parents=True, exist_ok=True)
    try:
        _clone(git, repo)
    except BaseException:
        # leaves nothing half-made, so the next request clones afresh instead of inheriting it
        _rmtree(git.workdir)
        raise
    # keeps git from repacking or pruning objects another request is reading, the one way a kept clone
    # can spoil a read that a fresh one never could
    git.run("config", "gc.auto", "0")
    git.run("config", "maintenance.auto", "false")
    return True


def _refresh(git: _Git, repo: str) -> None:
    # brings the kept clone up to date before anything resolves. A refresh that exits non-zero is the
    # 404 a failed clone is, which is what keeps "missing or private repository" a 404 for a cached
    # repository too (docs/contract/spec-v1.1.md:63), since a cached repository never clones.
    proc = git.run(
        "fetch", "--quiet", "--filter=blob:none", "--prune", "--tags", "origin", check=False
    )
    if proc.returncode != 0:
        raise AnalysisError(
            ErrorCode.REPOSITORY_NOT_FOUND,
            f"repository {repo} was not found or is not public",
        )


def _sync_local_head(git: _Git) -> None:
    # fast-forwards the one local branch the clone made. A plain fetch updates only the remote-tracking
    # reference, and rev-parse of a bare branch name prefers the local head, so without this a branch
    # name would resolve to the commit the clone was made at. No route can send one, so this serves
    # fetch()'s own callers.
    proc = git.run("symbolic-ref", "--short", "HEAD", check=False)
    if proc.returncode != 0:
        return
    name = proc.stdout.decode("utf-8", "surrogateescape").strip()
    if name and git.ok("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}"):
        git.run("update-ref", f"refs/heads/{name}", f"refs/remotes/origin/{name}", check=False)


def _reachable(git: _Git, sha: str) -> bool:
    # says whether any refreshed reference contains this commit, which is what a fresh clone would hold.
    # Runs on the resolved 40-character SHA: --contains on an abbreviation exits 129 with "malformed
    # object name", and a non-zero exit counts as not found, so an unresolved name stays a 404 and does
    # not become a 500.
    proc = git.run(
        "for-each-ref", f"--contains={sha}", "--count=1", "refs/remotes/", "refs/tags/", check=False
    )
    return proc.returncode == 0 and bool(proc.stdout.strip())


@contextmanager
def fetch(
    repo: str, head: str, base: str | None = None, deadline: float | None = None
) -> Iterator[Comparison]:
    # yields the comparison on this repository's kept blobless clone, cloning it only the first time;
    # git calls past deadline (monotonic) fail with ANALYSIS_FAILED
    cache = _cache_dir(repo)
    with _repo_lock(cache.name, deadline):
        git = _Git(cache, deadline)
        # a clone made just now is already current, so refreshing it would pay a round trip for nothing.
        # The flag is this context's, not the folder's: a later context that found a half-made folder
        # must still refresh.
        if not _ensure_clone(git, repo):
            _refresh(git, repo)
            _sync_local_head(git)
        # stamps the folder as used, which is the order _evict reads
        os.utime(cache, None)
        head_sha = _resolve(git, head, repo)
        base_sha = _resolve(git, base, repo) if base is not None else _first_parent(git, head_sha)
        cmp = Comparison(repo=repo, head=head_sha, base=base_sha, _git=git)
        # compares a first audit against the empty tree, so every file counts as added
        old = base_sha if base_sha is not None else git.out("hash-object", "-t", "tree", "--stdin")
        cmp.changes = _diff(git, old, head_sha)
        cmp.skipped = _skipped(cmp.changes)
        yield cmp


def _clone(git: _Git, repo: str) -> None:
    # makes a blobless, no-checkout clone, so nothing from the repo lands on disk as files
    proc = git.run(
        "clone", "--filter=blob:none", "--no-checkout", "--quiet",
        _remote_url(repo), str(git.workdir / "clone"),
        cwd=git.workdir, check=False,
    )
    if proc.returncode != 0:
        raise AnalysisError(
            ErrorCode.REPOSITORY_NOT_FOUND,
            f"repository {repo} was not found or is not public",
        )


def _resolve(git: _Git, sha: str, repo: str) -> str:
    # expands a SHA to its full 40-hex form, fetching a full SHA by id when no branch reaches it
    sha = sha.lower()
    full = len(sha) == 40
    if full and not _present(git, sha):
        # asks for the commit by id, GitHub serves any commit in the repo this way
        git.run("fetch", "--quiet", "--no-tags", "--filter=blob:none", "origin", sha, check=False)
    proc = git.run("rev-parse", "--verify", "--quiet", "--end-of-options", f"{sha}^{{commit}}", check=False)
    short = AnalysisError(
        ErrorCode.COMMIT_NOT_FOUND,
        f"Commit {sha} not found or ambiguous; a short SHA only works for a commit on a "
        "branch or tag, so send the full 40-character SHA",
    )
    if proc.returncode != 0:
        if full:
            raise AnalysisError(ErrorCode.COMMIT_NOT_FOUND, f"commit {sha} was not found in {repo}")
        raise short
    resolved = proc.stdout.decode().strip()
    # auto-gc is off, so a commit once fetched by its full id stays resolvable by an abbreviation after
    # it becomes unreachable upstream, where a fresh clone answers 404. A full SHA keeps today's
    # meaning: an unreachable one is fetched by id and accepted.
    if not full and not _reachable(git, resolved):
        raise short
    return resolved


def _present(git: _Git, sha: str) -> bool:
    # checks the clone for an object without a lazy fetch (git 2.44+ honours the flag)
    git.env["GIT_NO_LAZY_FETCH"] = "1"
    try:
        return git.ok("cat-file", "-e", sha)
    finally:
        del git.env["GIT_NO_LAZY_FETCH"]


def _first_parent(git: _Git, head: str) -> str | None:
    # returns the head's first parent, None for a root commit
    proc = git.run("rev-parse", "--verify", "--quiet", f"{head}^1", check=False)
    return proc.stdout.decode().strip() if proc.returncode == 0 else None


def listed(path: str, mode: str) -> bool:
    # admits a changed path for changes[], a kept file or a symlink or submodule with no hidden segment
    return (mode in REGULAR or mode in LINKS) and not _hidden(path)


def _hidden(path: str) -> bool:
    # tells a hidden path, any segment starting with a dot
    return any(part.startswith(".") for part in path.split("/"))


def _diff(git: _Git, old: str, head: str) -> list[FileChange]:
    # lists changed paths between old and head, renames only, never copies
    raw = git.run("diff", "--raw", "-z", "-M", "--no-abbrev", "--no-ext-diff", old, head).stdout
    fields = raw.decode("utf-8", "surrogateescape").split("\0")
    changes: list[FileChange] = []
    i = 0
    while i < len(fields) and fields[i]:
        # reads ":oldmode newmode oldsha newsha status" then one or two paths
        old_mode, new_mode, _, _, status = fields[i][1:].split(" ")
        letter = status[0]
        if letter == "R":
            old_path, new_path = fields[i + 1], fields[i + 2]
            i += 3
            # checks each side on its own, so an ignored path never shows, not even as old_path
            old_ok, new_ok = listed(old_path, old_mode), listed(new_path, new_mode)
            if old_ok and new_ok:
                changes.append(FileChange(new_path, ChangeType.RENAMED, old_path))
            elif new_ok:
                changes.append(FileChange(new_path, ChangeType.ADDED))
            elif old_ok:
                changes.append(FileChange(old_path, ChangeType.DELETED))
            continue
        path = fields[i + 1]
        i += 2
        # judges the head side, or the base side for a deletion
        if letter == "D":
            if listed(path, old_mode):
                changes.append(FileChange(path, ChangeType.DELETED))
        elif listed(path, new_mode):
            changes.append(FileChange(path, _STATUS[letter]))
    return changes


def _skipped(changes: list[FileChange]) -> list[SkippedFile]:
    # lists the changes off the mapping's allowlist, by name only, nothing is read
    return [SkippedFile(c.path, SKIP_UNSUPPORTED) for c in changes if rules.is_unsupported(c.path)]
