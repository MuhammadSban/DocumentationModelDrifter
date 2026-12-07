# counts, for each cloned Go repository, where its import paths point (open question O3): inside the importing
# file's own module, found through go.mod, into another module of the repository, at the standard library, or
# outside; and the distinct pairs of packages inside one module, the edges a package node kind would add.
# Counted on the files M1 keeps, with and without _test.go files. No node kind is prototyped.

from __future__ import annotations

import posixpath
import sys

import clone_repos
import engine
import m1

COLUMNS = ("files", "packages", "imports", "inside", "sibling", "standard", "outside", "no_package", "pairs")


def module_path(go_mod: bytes) -> str | None:
    # reads the module path of one go.mod file
    for line in go_mod.decode("utf-8", "replace").splitlines():
        words = line.split("//")[0].split()
        if len(words) >= 2 and words[0] == "module":
            return words[1].strip('"')
    return None


def classify(file: str, path: str, modules: dict[str, str]) -> tuple[str, str | None]:
    # classes one import path of one file, given the repository's modules (folder of a go.mod -> its module
    # path): inside the nearest module above the file, with the folder it names; in a sibling module; in
    # the standard library, which has no dot in its first part; or outside
    folder = posixpath.dirname(file)
    above = [m for m in modules if m == "" or folder == m or folder.startswith(m + "/")]
    own = max(above, key=len) if above else None
    inside = [m for m, name in modules.items() if path == name or path.startswith(name + "/")]
    if inside:
        nearest = max(inside, key=lambda m: len(modules[m]))
        if nearest != own:
            return "sibling", None
        rest = path[len(modules[nearest]) :].lstrip("/")
        return "inside", posixpath.join(nearest, rest) if nearest and rest else nearest or rest
    return ("standard", None) if "." not in path.split("/")[0] else ("outside", None)


def count(files: dict[str, list[str]], modules: dict[str, str]) -> dict[str, int]:
    # counts the import paths of a repository's Go files (path -> its import paths) by class, the inside
    # paths that name a folder with no Go file among them, and the distinct pairs of importing and imported
    # folder, a package's import of itself by its own test package left out
    packages = {posixpath.dirname(file) for file in files}
    counts = dict.fromkeys(COLUMNS, 0)
    counts["files"] = len(files)
    counts["packages"] = len(packages)
    pairs = set()
    for file, paths in files.items():
        for path in paths:
            kind, target = classify(file, path, modules)
            counts["imports"] += 1
            counts[kind] += 1
            if kind != "inside":
                continue
            if target not in packages:
                counts["no_package"] += 1
            elif target != posixpath.dirname(file):
                pairs.add((posixpath.dirname(file), target))
    counts["pairs"] = len(pairs)
    return counts


def main() -> int:
    row = engine.load("go")
    # prints one row per repository: the counts with _test.go files, then the same counts without them
    print("repository go_mod_files", *COLUMNS, *(f"{column}_without_tests" for column in COLUMNS))
    for repository in clone_repos.repositories():
        if repository.language != "go":
            continue
        mods = engine.read_commit(repository.path, repository.commit, ("go.mod",))
        modules = {}
        for path, data in mods.items():
            if posixpath.basename(path) == "go.mod" and not m1.excluded(path) and module_path(data):
                modules[posixpath.dirname(path)] = module_path(data)
        files = {}
        for path, source in engine.read_commit(repository.path, repository.commit, row.extensions).items():
            if not m1.excluded(path):
                files[path] = engine.extract(row, source)["imports"]
        without = {path: paths for path, paths in files.items() if not m1.go_test(path)}
        print(repository.name, len(modules), *count(files, modules).values(), *count(without, modules).values())
    print()
    print("the modules: repository, folder of the go.mod file, module path")
    for repository in clone_repos.repositories():
        if repository.language == "go":
            for path, data in sorted(engine.read_commit(repository.path, repository.commit, ("go.mod",)).items()):
                if posixpath.basename(path) == "go.mod" and not m1.excluded(path):
                    print(repository.name, posixpath.dirname(path) or ".", module_path(data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
