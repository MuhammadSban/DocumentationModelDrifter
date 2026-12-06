# reads source with one tree-sitter query per language and returns path-free facts, the prototype of 04-one-template.md

from __future__ import annotations

import importlib
import subprocess
import tomllib
from pathlib import Path

from tree_sitter import Language, Parser, Query, QueryCursor

HERE = Path(__file__).resolve().parent

# names the captures a query file may use (04, "The vocabulary"), plus @decorator, which Python needs, and the
# two the duplicate-id fix needs (open question O1): @param.type, which 04 names, and @trait, for a Rust impl;
# and the two the edge comparison needs (O5): @import.name and @import.alias, a name an import binds
VOCABULARY = {
    "def.class", "def.function", "name", "owner", "param", "async", "inherits", "import", "decorator",
    "param.type", "trait", "import.name", "import.alias",
}  # fmt: skip


class Row:
    # holds one row of languages.toml with its grammar loaded and its query compiled, once

    def __init__(self, name: str, row: dict, query: Path | None = None):
        self.name = name
        self.extensions = tuple(row["extensions"])
        self.grammar = row["grammar"]
        module = importlib.import_module(row["module"])
        self.language = Language(getattr(module, row["function"])())
        self.parser = Parser(self.language)
        path = query or HERE / "queries" / row["query"]
        self.query = Query(self.language, path.read_text(encoding="utf-8"))
        names = {self.query.capture_name(i) for i in range(self.query.capture_count)}
        # allows a helper capture such as @_call, which only feeds a predicate
        unknown = sorted(n for n in names - VOCABULARY if not n.startswith("_"))
        if unknown:
            raise ValueError(f"{path.name}: capture names outside the vocabulary: {', '.join(unknown)}")


def load_rows() -> dict[str, dict]:
    # reads languages.toml, one row per language
    return tomllib.loads((HERE / "languages.toml").read_text(encoding="utf-8"))


def load(name: str, query: Path | None = None) -> Row:
    # loads one language by its row name, with another query file when one is given
    return Row(name, load_rows()[name], query)


def extract(row: Row, source: bytes, detail: bool = False) -> dict:
    # parses one file and returns its facts
    return facts(row, row.parser.parse(source), source, detail)


def facts(row: Row, tree, source: bytes, detail: bool = False) -> dict:
    # turns a tree into facts: the definitions in source order, the import texts and whether the grammar hit an error;
    # detail adds what the measurements of step 6.2 read and changes none of the other facts
    defs: dict[tuple[int, int], dict] = {}
    loose = []
    imports = set()
    records = set()
    for _, captures in QueryCursor(row.query).matches(tree.root_node):
        if "import" in captures:
            # keeps one record per import and name it binds: where it stands, the module, the name, the alias
            module, name, alias = (captures.get(key, [None])[0] for key in ("import", "import.name", "import.alias"))
            text = [n.text.decode("utf-8", "replace") if n is not None else None for n in (module, name, alias)]
            records.add(((module.start_byte, (name or alias or module).start_byte), *text))
        found = None
        for kind in ("class", "function"):
            for node in captures.get("def." + kind, ()):
                # keeps one definition per syntax node, however many patterns match it
                found = defs.setdefault((node.start_byte, node.end_byte), _definition(kind, node))
        for capture, nodes in captures.items():
            if capture.startswith(("def.", "_", "import.")):
                continue
            # reads a capture that matched several nodes as one text, from the first node to the last
            start, end = nodes[0].start_byte, nodes[-1].end_byte
            item = (start, source[start:end].decode("utf-8", "replace"))
            if capture == "import":
                imports.add(item)
            elif found is not None:
                _attach(found, capture, item)
            else:
                loose.append((start, end, capture, item))
    # drops a definition no pattern named: an element needs a name
    ordered = _nest([d for d in defs.values() if d["name"]], loose)
    for index, definition in enumerate(ordered):
        definition["index"] = index
    found = {
        "definitions": [_fact(d, detail) for d in ordered],
        "has_error": tree.root_node.has_error,
        "imports": [text for _, text in sorted(imports)],
    }
    if detail:
        functions = [(d["start"], d["end"]) for d in ordered if d["kind"] == "function"]
        found["import_records"] = [
            {
                "module": module, "name": name, "alias": alias,
                "in_function": any(start <= at[0] < end for start, end in functions),
            }
            for at, module, name, alias in sorted(records, key=lambda record: record[0])
        ]  # fmt: skip
    return found


def _definition(kind: str, node) -> dict:
    return {
        "node": node, "kind": kind, "start": node.start_byte, "end": node.end_byte, "parent": None, "name": None,
        "owner": None, "async": False, "param": set(), "decorator": set(), "inherits": set(),
        "param.type": set(), "trait": None,
    }  # fmt: skip


def _attach(definition: dict, capture: str, item: tuple[int, str]) -> None:
    # adds one captured text to its definition
    if capture in ("name", "owner", "trait"):
        definition[capture] = item[1]
    elif capture == "async":
        definition["async"] = True
    else:
        definition[capture].add(item)


def _nest(defs: list[dict], loose: list) -> list[dict]:
    # finds each definition's enclosing definition with one sort by (start, -end) and a stack, and gives a
    # capture matched outside any definition pattern to the innermost definition around it
    ordered = sorted(defs, key=lambda d: (d["start"], -d["end"]))
    events = [(d["start"], -d["end"], 0, d) for d in ordered] + [(s, -e, 1, (c, i)) for s, e, c, i in loose]
    stack: list[dict] = []
    for start, _, is_loose, payload in sorted(events, key=lambda e: e[:3]):
        while stack and stack[-1]["end"] <= start:
            stack.pop()
        if is_loose:
            if stack:
                _attach(stack[-1], *payload)
        else:
            payload["parent"] = stack[-1] if stack else None
            stack.append(payload)
    return ordered


def _fact(definition: dict, detail: bool) -> dict:
    # names a definition by its enclosing definitions and its owner, and says what kind of element it is
    names = []
    in_function = False
    parent = definition["parent"]
    while parent:
        names.append(parent["name"])
        in_function = in_function or parent["kind"] == "function"
        parent = parent["parent"]
    names.reverse()
    if definition["owner"]:
        names.append(definition["owner"])
    names.append(definition["name"])
    fact = {"in_function": in_function, "name": ".".join(str(n) for n in names)}
    if definition["kind"] == "class":
        fact["kind"] = "class"
        fact["inherits"] = _texts(definition["inherits"])
    else:
        inside_class = definition["parent"] is not None and definition["parent"]["kind"] == "class"
        fact["kind"] = "method" if inside_class or definition["owner"] else "function"
        fact["async"] = definition["async"]
        fact["decorators"] = _texts(definition["decorator"])
        fact["params"] = _texts(definition["param"])
    if detail:
        # adds the syntax node, the enclosing definition's place in the list, and the two parts of the name
        parent = definition["parent"]
        fact["node"] = definition["node"]
        fact["parent"] = parent["index"] if parent else None
        fact["owner"] = definition["owner"]
        fact["own"] = definition["name"]
        fact["types"] = _texts(definition["param.type"])
        fact["trait"] = definition["trait"]
    return fact


def _texts(items: set) -> list[str]:
    # lists captured texts in source order
    return [text for _, text in sorted(items)]


def read_commit(repo: Path | str, commit: str, extensions: tuple[str, ...]) -> dict[str, bytes]:
    # reads every regular file of one commit whose path ends in one of the extensions, from git's objects,
    # never from the working tree: repository path -> bytes
    listing = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "-z", commit], capture_output=True, check=True
    ).stdout
    wanted = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, blob = meta.split()
        name = path.decode("utf-8", "surrogateescape")
        if kind == b"blob" and mode != b"120000" and name.endswith(extensions):
            wanted.append((name, blob))
    batch = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input=b"".join(blob + b"\n" for _, blob in wanted), capture_output=True, check=True,
    ).stdout  # fmt: skip
    files = {}
    at = 0
    for name, _ in wanted:
        line_end = batch.index(b"\n", at)
        size = int(batch[at:line_end].split()[2])
        files[name] = batch[line_end + 1 : line_end + 1 + size]
        at = line_end + 1 + size + 1
    return files
