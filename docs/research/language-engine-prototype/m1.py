# applies fix M1 of 04-one-template.md, leaving out test, fixture and vendored paths, and counts for each
# cloned repository the files the grammar cannot fully read, before and after it

from __future__ import annotations

import sys

import clone_repos
import engine

# names the folders M1 leaves out at any depth, and the two file-name patterns (04, "Four fixes", row M1)
FOLDERS = {"test", "tests", "spec", "fixtures", "examples", "testdata", "vendor", "deps", "third_party"}
MARKERS = ("spec", "test")


def excluded(path: str) -> bool:
    # says whether M1 leaves a repository path out: a listed folder above it, or a name like x.spec.y or x.test.y
    *folders, name = path.split("/")
    return bool(FOLDERS.intersection(folders)) or any(part in MARKERS for part in name.split(".")[1:-1])


def main() -> int:
    print("language files failed files_after_M1 failed_after_M1")
    for repository in clone_repos.repositories():
        files = failed = kept = failed_kept = 0
        for row in repository.rows():
            for path, source in engine.read_commit(repository.path, repository.commit, row.extensions).items():
                error = engine.extract(row, source)["has_error"]
                files += 1
                failed += error
                if not excluded(path):
                    kept += 1
                    failed_kept += error
        print(repository.language, files, failed, kept, failed_kept)
    return 0


if __name__ == "__main__":
    sys.exit(main())
