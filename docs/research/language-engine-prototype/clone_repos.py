# fetches each repository of repos.txt at its pinned commit into repos/, a folder git ignores; the code is
# only ever read from git's objects, never checked out, built or run

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import engine

HERE = Path(__file__).resolve().parent
REPOS = HERE / "repos"


class Repository(NamedTuple):
    language: str
    url: str
    commit: str
    tag: str

    @property
    def name(self) -> str:
        # names the repository by its language and the last part of its URL, so a language can have several
        return f"{self.language}-{self.url.rsplit('/', 1)[1]}"

    @property
    def path(self) -> Path:
        # names the bare clone, repos/<name>.git
        return REPOS / f"{self.name}.git"

    def rows(self, query: Path | None = None) -> list[engine.Row]:
        # loads every row that shares this language's query file, so TypeScript reads .ts and .tsx,
        # with another query file when one is given
        rows = engine.load_rows()
        shared = rows[self.language]["query"]
        return [engine.load(name, query) for name, row in rows.items() if row["query"] == shared]


def repositories() -> list[Repository]:
    # reads repos.txt, skipping comments and blank lines
    lines = (HERE / "repos.txt").read_text(encoding="utf-8").splitlines()
    return [Repository(*line.split()) for line in lines if line.strip() and not line.startswith("#")]


def main() -> int:
    for repository in repositories():
        if not repository.path.exists():
            subprocess.run(["git", "init", "--quiet", "--bare", str(repository.path)], check=True)
        git = ["git", "-C", str(repository.path)]
        if subprocess.run([*git, "cat-file", "-e", repository.commit + "^{commit}"], capture_output=True).returncode:
            subprocess.run([*git, "fetch", "--quiet", "--depth", "1", repository.url, repository.commit], check=True)
        print(f"{repository.name} {repository.url} {repository.commit}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
