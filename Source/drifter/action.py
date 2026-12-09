# picks the base and the head that drifter.yml checks, from the GitHub event: a pull request's base and
# last commit (ACT-1); a push's before, a new branch's or tag's split point from the default branch, or
# a new repository's root (ACT-2, E24-b, OWN-2). With no base it writes an empty answer file and exits 2,
# the ending of a crash of drifter check, so the report gives no verdict (E24-a). Run as
# python -m drifter.action CHECKOUT ANSWER; it runs git with an argument list, never a shell.

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ZERO = "0" * 40


class NoBase(Exception):
    """The check has no base it may use, so it gives no verdict (ACT-2)."""


def choose(repo: Path, event_name: str, event: dict, ref: str = "", base: str = "") -> tuple[str, str]:
    # returns the base and the head as full shas; the base is empty only for a new repository's root commit
    if ref or base:
        if not (ref and base):
            raise NoBase("the ref and base inputs must be given together")
        return _commit(repo, base), _commit(repo, ref)
    if event_name == "pull_request":
        pull = event["pull_request"]
        return _commit(repo, pull["base"]["sha"]), _commit(repo, pull["head"]["sha"])
    if event_name != "push":
        raise NoBase(f"drifter.yml runs on push and pull_request, not on {event_name}")
    if event["after"] == ZERO:
        raise NoBase("the push deleted the branch")
    head = _commit(repo, event["after"])
    if event["before"] != ZERO:
        # takes before even after a force-push: spec 3.2 judges against the rules as they were before the push
        return _commit(repo, event["before"]), head
    default = event["repository"]["default_branch"]
    if event["ref"] == f"refs/heads/{default}":
        return _root(repo, head), head
    try:
        return _git(repo, "merge-base", f"origin/{default}", head), head
    except subprocess.CalledProcessError:
        raise NoBase(f"no split point between {head} and origin/{default}") from None


def _root(repo: Path, head: str) -> str:
    # gives no base for a root commit, which drifter check judges with its own rules (OWN-2), else the
    # root reached by first parents, one commit even when the history has several roots (E24-b)
    if not _git(repo, "rev-list", "--parents", "-n", "1", head).split()[1:]:
        return ""
    return _git(repo, "rev-list", "--first-parent", "--max-parents=0", head)


def _commit(repo: Path, sha: str) -> str:
    # resolves a sha to its commit, fetching it once by sha when the checkout lacks it (ACT-2)
    if not sha or sha.startswith("-"):
        # refuses an empty value or one git would read as an option (T22)
        raise NoBase(f"{sha!r} is not a commit")
    for attempt in range(2):
        try:
            return _git(repo, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
        except subprocess.CalledProcessError:
            if attempt == 0:
                try:
                    _git(repo, "fetch", "--quiet", "--no-tags", "origin", sha)
                except subprocess.CalledProcessError:
                    break
    raise NoBase(f"commit {sha} cannot be fetched")


def _git(repo: Path, *args: str) -> str:
    # runs one git command in the checkout and returns its stdout, stripped
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def main(argv: list[str] | None = None) -> int:
    # writes base= and head= to GITHUB_OUTPUT and exits 0, or writes an empty answer file and exits 2
    repo, answer = (argv if argv is not None else sys.argv[1:])[:2]
    try:
        with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as file:
            event = json.load(file)
        base, head = choose(
            Path(repo), os.environ["GITHUB_EVENT_NAME"], event,
            os.environ.get("DRIFTER_REF", ""), os.environ.get("DRIFTER_BASE", ""),
        )
    except Exception as exc:
        # turns every failure into no verdict, so a broken event never reads as a check that passed
        reason = str(exc) if isinstance(exc, NoBase) else f"the base could not be picked: {exc!r}"
        Path(answer).write_bytes(b"")
        print(f"::error::No verdict: {reason}", file=sys.stderr)
        return 2
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as outputs:
        outputs.write(f"base={base}\nhead={head}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
