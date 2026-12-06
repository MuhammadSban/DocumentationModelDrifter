# compares the template's elements with generate_structural's, element by element, at one pinned commit
# of this repository; exits 0 only when every element is identical (decision D1 of 05-decisions-log.md)

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import engine

# pins the commit both sides read, so a rerun counts the same elements whatever is checked out
PINNED = "3d27a4f17aa867dae859441370b41714c67d7496"
HERE = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", type=Path, help="another python.scm, to show that the comparison can fail")
    arguments = parser.parse_args()

    repo = subprocess.run(
        ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True
    ).stdout.strip()
    present = subprocess.run(["git", "-C", repo, "cat-file", "-e", PINNED + "^{commit}"], capture_output=True)
    if present.returncode:
        print(f"commit {PINNED} is not in this clone: fetch the full history of main", file=sys.stderr)
        return 2

    files = engine.read_commit(repo, PINNED, (".py",))
    expected = baseline(files)
    found = template(files, engine.load("python", arguments.query))

    mismatches = 0
    for element_id, element in expected.items():
        candidates = found.get(element_id, [])
        if len(candidates) != 1 or candidates[0][0] != element:
            mismatches += 1
            print(f"mismatch: {element_id}")
            print(f"  ast:      {json.dumps(element, sort_keys=True)}")
            print(f"  template: {json.dumps([c[0] for c in candidates], sort_keys=True)}")
    extras = [(i, inside) for i, group in found.items() if i not in expected for _, inside in group]
    unexpected = sorted(i for i, inside in extras if not inside)
    for element_id in unexpected:
        print(f"unexpected extra, not inside a function: {element_id}")

    print(f"files: {len(files)}")
    print(f"extras, each a definition inside a function body: {len(extras) - len(unexpected)}")
    print(f"commit: {PINNED}")
    if mismatches or unexpected:
        print(f"{len(expected) - mismatches} of {len(expected)} elements identical, {len(unexpected)} unexpected extras")
        return 1
    print(f"{len(expected)} of {len(expected)} elements identical")
    return 0


def baseline(files: dict[str, bytes]) -> dict[str, dict]:
    # returns the pinned commit's own generate_structural nodes by id
    return {node["id"]: node for node in baseline_model(files)["nodes"]}


def baseline_model(files: dict[str, bytes]) -> dict:
    # returns the pinned commit's own generate_structural model, nodes and edges, importing that commit's
    # Source/models from a temporary folder and never the working tree's
    with tempfile.TemporaryDirectory() as folder:
        for path, data in files.items():
            if path.startswith("Source/models/"):
                target = Path(folder, path.removeprefix("Source/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        sys.dont_write_bytecode = True
        sys.path.insert(0, folder)
        try:
            from models.structural_model import generate_structural

            model = generate_structural({path: data.decode("utf-8") for path, data in files.items()})
        finally:
            sys.path.remove(folder)
    return model


def template(files: dict[str, bytes], row: engine.Row) -> dict[str, list[tuple[dict, bool]]]:
    # returns the template's elements by id, each with whether it sits inside a function body; an id
    # holds every element that claims it, so a duplicated id shows as a mismatch
    found: dict[str, list[tuple[dict, bool]]] = {}
    for path in sorted(files):
        module = module_id(path)
        found.setdefault(module, []).append(({"file": path, "id": module, "kind": "module"}, False))
        for fact in engine.extract(row, files[path])["definitions"]:
            element = {"file": path, "id": f"{module}:{fact['name']}", "kind": fact["kind"]}
            if fact["kind"] != "class":
                element.update({key: fact[key] for key in ("async", "decorators", "params")})
            found.setdefault(element["id"], []).append((element, fact["in_function"]))
    return found


def module_id(path: str) -> str:
    # names a Python file as its dotted module, the prototype's own copy of the rule (04, limit 3)
    path = path.removesuffix(".py")
    if path != "src/__init__":
        path = path.removeprefix("src/")
    return path.removesuffix("/__init__").replace("/", ".")


if __name__ == "__main__":
    sys.exit(main())
