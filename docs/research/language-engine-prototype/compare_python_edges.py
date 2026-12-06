# compares the template's imports and inherits edges with generate_structural's, edge by edge, at the pinned
# commit of compare_python.py (open question O5). Two resolvers read the template's facts: the fixed menu of
# 04-one-template.md, and one that resolves through each module's bindings, as generate_structural does,
# written again here. Exits 0 only when the second gives every baseline edge and no other.

from __future__ import annotations

import argparse
import collections
import subprocess
import sys
from pathlib import Path

import compare_python
import engine

HERE = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", type=Path, help="another python.scm, to show that the comparison can fail")
    arguments = parser.parse_args()

    repo = subprocess.run(
        ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True
    ).stdout.strip()
    pinned = compare_python.PINNED
    if subprocess.run(["git", "-C", repo, "cat-file", "-e", pinned + "^{commit}"], capture_output=True).returncode:
        print(f"commit {pinned} is not in this clone: fetch the full history of main", file=sys.stderr)
        return 2

    files = engine.read_commit(repo, pinned, (".py",))
    expected = {edge["id"]: edge for edge in compare_python.baseline_model(files)["edges"]}
    row = engine.load("python", arguments.query)
    facts = {path: engine.extract(row, source, detail=True) for path, source in sorted(files.items())}

    kinds = collections.Counter(edge["kind"] for edge in expected.values())
    print(f"baseline edges: {len(expected)} ({kinds['imports']} imports, {kinds['inherits']} inherits)")
    through, why = bindings(facts)
    report("menu", expected, menu(facts), why)
    identical = report("bindings", expected, through, why)
    print(f"commit: {pinned}")
    if identical != len(expected) or len(through) != len(expected):
        print(f"{identical} of {len(expected)} edges identical, {len(through) - identical} other edges")
        return 1
    print(f"{len(expected)} of {len(expected)} edges identical")
    return 0


def report(name: str, expected: dict[str, dict], found: dict[str, dict], why: dict[str, str]) -> int:
    # prints one resolver's result per edge kind and each unmatched edge with its cause; returns the
    # number of baseline edges it gives identically
    identical = 0
    for kind in ("imports", "inherits"):
        wanted = {i: e for i, e in expected.items() if e["kind"] == kind}
        given = {i: e for i, e in found.items() if e["kind"] == kind}
        same = [i for i in wanted if given.get(i) == wanted[i]]
        identical += len(same)
        print(f"{name}: {kind}: {len(same)} of {len(wanted)} identical, {len(wanted) - len(same)} missing, "
              f"{len(given) - len(same)} that the baseline does not have")  # fmt: skip
        missing = {i: why.get(i, "the facts do not hold it") for i in sorted(set(wanted) - set(same))}
        other = {i: given[i]["why"] for i in sorted(set(given) - set(same))}
        for label, edges in (("missing", missing), ("not in the baseline", other)):
            for cause, count in sorted(collections.Counter(edges.values()).items()):
                print(f"{name}: {kind}: {count} {label}: {cause}")
            for edge_id, cause in edges.items():
                print(f"{name}: {label} {edge_id} ({cause})")
    return identical


def edge(edges: dict, kind: str, source: str, target: str, path: str, why: str = "") -> None:
    # adds one edge in the baseline's shape; why is kept beside it and is not compared
    edge_id = f"{kind}:{source}->{target}"
    edges[edge_id] = Edge({"file": path, "id": edge_id, "kind": kind, "source": source, "target": target}, why=why)


class Edge(dict):
    # holds an edge that compares as its five keys, with the reason it was drawn beside it
    def __init__(self, keys: dict, why: str):
        super().__init__(keys)
        self.why = why

    def __getitem__(self, key):
        return self.why if key == "why" else super().__getitem__(key)


def menu(facts: dict[str, dict]) -> dict[str, dict]:
    # resolves with the fixed menu of 04: an import text by the dotted style (dots become folders;
    # exactly one matching file, or no edge), a base class only if exactly one class has that name
    paths = {path: compare_python.module_id(path) for path in facts}
    classes = collections.defaultdict(list)
    for path, found in facts.items():
        for definition in found["definitions"]:
            if definition["kind"] == "class" and not definition["in_function"]:
                classes[definition["own"]].append(f"{paths[path]}:{definition['name']}")
    edges: dict[str, dict] = {}
    for path, found in facts.items():
        for text in found["imports"]:
            folders = "/" + text.replace(".", "/")
            matches = [p for p in paths if ("/" + p).endswith((folders + ".py", folders + "/__init__.py"))]
            if len(matches) == 1 and not text.startswith("."):
                why = "one file matches a name without a dot" if "." not in text else "one file matches the dotted text"
                edge(edges, "imports", paths[path], paths[matches[0]], path, why)
        for definition in found["definitions"]:
            if definition["kind"] != "class" or definition["in_function"]:
                continue
            for base in definition["inherits"]:
                named = classes[base.rsplit(".", 1)[-1]]
                if len(named) == 1:
                    edge(edges, "inherits", f"{paths[path]}:{definition['name']}", named[0], path, "one class has that name")
    return edges


def bindings(facts: dict[str, dict]) -> tuple[dict[str, dict], dict[str, str]]:
    # resolves as generate_structural does: an import against the known modules, a from-import of a
    # submodule to that submodule, a relative import against the package, and a base class through the names
    # the module binds. Returns the edges, and for each the kind of import or base that gave it
    paths = {path: compare_python.module_id(path) for path in facts}
    known = set(paths.values())
    kinds = {}
    for path, found in facts.items():
        for definition in found["definitions"]:
            if not definition["in_function"]:
                kinds[f"{paths[path]}:{definition['name']}"] = definition["kind"]
    edges: dict[str, dict] = {}
    why: dict[str, str] = {}
    names: dict[str, dict[str, str]] = {}
    for path, found in facts.items():
        mod = paths[path]
        package = mod if path.endswith("__init__.py") else mod.rpartition(".")[0]
        bound = names[mod] = {}
        for record in found["import_records"]:
            module, name, alias = record["module"], record["name"], record["alias"]
            if name is None:
                target = imported(module, known)
                if target:
                    note(edges, why, "imports", mod, target, path, "import of a dotted module" if "." in module else "import of a module")
                if not record["in_function"]:
                    local = alias or module.split(".")[0]
                    bound[local] = module if alias else local
                continue
            base = absolute(module, package)
            if base is None:
                continue
            submodule = imported(f"{base}.{name}", known)
            whole = imported(base, known)
            if submodule or whole:
                kind = "a relative import" if module.startswith(".") else "a from-import"
                kind += " that names a submodule" if submodule else ""
                note(edges, why, "imports", mod, submodule or whole, path, kind)
            if not record["in_function"] and name != "*":
                bound[alias or name] = submodule or f"{whole or base}:{name}"
        # binds the module's own top-level definitions, after its imports
        for definition in found["definitions"]:
            around = definition["node"].parent
            if around.type == "decorated_definition":
                around = around.parent
            if around.type == "module":
                bound[definition["own"]] = f"{mod}:{definition['own']}"
    for path, found in facts.items():
        mod = paths[path]
        for definition in found["definitions"]:
            if definition["kind"] != "class" or definition["in_function"]:
                continue
            for base in definition["inherits"]:
                target = resolve(base, names[mod], known)
                if kinds.get(target) == "class":
                    kind = "a base named through a module" if "." in base else "a base bound in the module"
                    note(edges, why, "inherits", f"{mod}:{definition['name']}", target, path, kind)
    return edges, why


def note(edges: dict, why: dict, kind: str, source: str, target: str, path: str, reason: str) -> None:
    # adds one edge and remembers the first kind of import or base that gave it
    edge(edges, kind, source, target, path, reason)
    why.setdefault(f"{kind}:{source}->{target}", reason)


def imported(name: str, known: set[str]) -> str | None:
    # finds the module an import names: the id itself, or the one id that ends in it when it has a dot
    if name in known:
        return name
    if "." not in name:
        return None
    matches = [module for module in known if module.endswith("." + name)]
    return matches[0] if len(matches) == 1 else None


def absolute(module: str, package: str) -> str | None:
    # resolves the module text of a from-import, a relative one against the package; None above the top
    level = len(module) - len(module.lstrip("."))
    rest = module[level:]
    if level == 0:
        return rest
    parts = package.split(".") if package else []
    if level - 1 > len(parts):
        return None
    parts = parts[: len(parts) - (level - 1)]
    if rest:
        parts.append(rest)
    return ".".join(parts) or None


def resolve(base: str, bound: dict[str, str], known: set[str]) -> str | None:
    # finds the id a base such as Base or models.Base refers to, through the module's bindings
    first, *parts = base.split(".")
    if first not in bound:
        return None
    target = bound[first]
    if ":" in target:
        return ".".join([target, *parts])
    while parts and f"{target}.{parts[0]}" in known:
        target = f"{target}.{parts.pop(0)}"
    return f"{target}:{'.'.join(parts)}" if parts else None


if __name__ == "__main__":
    sys.exit(main())
