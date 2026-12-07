# applies fix M1 of 04-one-template.md, leaving out test, fixture and vendored paths, and counts for each
# cloned repository the files the grammar cannot fully read: before M1, after it, and after it without
# Go's _test.go files, which M1's list does not cover; then names each file that still fails after M1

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


def go_test(path: str) -> bool:
    # says whether a path is a Go test file, which M1 keeps
    return path.endswith("_test.go")


def unreadable(row: engine.Row, source: bytes) -> tuple[float, int, str]:
    # measures what the grammar could not read in one file: the share of its bytes inside an ERROR or a
    # missing node, and the number and text of the first line that holds one; (0.0, 0, "") for a clean file
    tree = row.parser.parse(source)
    found = []
    _errors(tree.root_node, found)
    if not found:
        return 0.0, 0, ""
    share = sum(node.end_byte - node.start_byte for node in found) / len(source)
    line = found[0].start_point[0]
    return share, line + 1, source.split(b"\n")[line].decode("utf-8", "replace").strip()


def _errors(node, found: list) -> None:
    # collects the outermost ERROR and missing nodes, in source order
    if node.type == "ERROR" or node.is_missing:
        found.append(node)
    elif node.has_error:
        for child in node.children:
            _errors(child, found)


def main() -> int:
    print("repository files failed files_after_M1 failed_after_M1 files_without_go_tests failed_without_go_tests")
    still = []
    for repository in clone_repos.repositories():
        counts = [0] * 6
        for row in repository.rows():
            for path, source in engine.read_commit(repository.path, repository.commit, row.extensions).items():
                error = engine.extract(row, source)["has_error"]
                # counts the file before M1, after it, and after it without Go's test files
                for at, kept in enumerate((True, not excluded(path), not excluded(path) and not go_test(path))):
                    counts[2 * at] += kept
                    counts[2 * at + 1] += kept and error
                if error and not excluded(path):
                    share, line, text = unreadable(row, source)
                    still.append(f"{repository.name} {path} {share:.1%} line {line}: {text[:100]}")
        print(repository.name, *counts)
    print()
    print("still failing after M1: repository, file, share of its bytes the grammar could not read, first such line")
    for line in sorted(still):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
