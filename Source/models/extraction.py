# Prepares source once, sharing definition facts and legacy syntax between views.

from __future__ import annotations

import ast
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import import_module, resources
from pathlib import PurePosixPath

from tree_sitter import Language, Node, Parser, Query, QueryCursor, Tree

from models.common import ParseFailed, lower_sources, parse_source
from models.go_statements import GoStatements


@dataclass(frozen=True)
class Definition:
    name: str
    kind: str
    params: tuple[str, ...] = ()


@dataclass(frozen=True)
class Flow:
    name: str
    owner: str
    body: tuple[ast.stmt, ...]


@dataclass(frozen=True)
class RegisteredFile:
    definitions: tuple[Definition, ...]
    flows: tuple[Flow, ...]


ParsedFile = ast.Module | Tree | RegisteredFile


@dataclass(frozen=True)
class Facts:
    legacy: dict[str, ast.Module]
    definitions: dict[str, tuple[Definition, ...]]
    flows: dict[str, tuple[Flow, ...]]


@dataclass(frozen=True)
class LanguageRow:
    name: str
    module: str
    loader: str
    query: str
    numbered_functions: tuple[str, ...]
    statement_syntax: str | None


@dataclass
class _Captures:
    kind: str
    node: Node
    name: str = ""
    owner: str = ""
    params: dict[int, str] = field(default_factory=dict)


VOCABULARY = {"def.class", "def.function", "name", "owner", "param"}


def extract(files: dict[str, str]) -> Facts:
    return assemble({path: extract_file(path, files[path]) for path in sorted(files)})


def assemble(files: dict[str, ParsedFile]) -> Facts:
    legacy = {path: parsed for path, parsed in files.items() if not isinstance(parsed, RegisteredFile)}
    registered = {path: parsed for path, parsed in files.items() if isinstance(parsed, RegisteredFile)}
    return Facts(
        lower_sources(legacy),
        {path: parsed.definitions for path, parsed in registered.items()},
        {path: parsed.flows for path, parsed in registered.items() if parsed.flows},
    )


@lru_cache(maxsize=1)
def _registry() -> dict[str, LanguageRow]:
    config = resources.files("models").joinpath("languages.toml").read_text(encoding="utf-8")
    extensions = {}
    for name, attrs in tomllib.loads(config).items():
        row = LanguageRow(
            name, attrs["module"], attrs["loader"], attrs["query"], tuple(attrs["numbered_functions"]),
            attrs.get("statement_syntax"),
        )
        extensions.update(dict.fromkeys(attrs["extensions"], row))
    return extensions


def _compile_query(language: Language, source: str) -> Query:
    query = Query(language, source)
    unknown = {query.capture_name(index) for index in range(query.capture_count)} - VOCABULARY
    if unknown:
        raise ValueError(f"unknown structural query captures: {', '.join(sorted(unknown))}")
    return query


@lru_cache
def _grammar(row: LanguageRow) -> tuple[Language, Query]:
    language = Language(getattr(import_module(row.module), row.loader)())
    source = resources.files("models").joinpath("queries", row.query).read_text(encoding="utf-8")
    return language, _compile_query(language, source)


def extract_file(path: str, source: str) -> ParsedFile:
    row = _registry().get(PurePosixPath(path).suffix)
    if row is None:
        return parse_source(path, source)
    language, query = _grammar(row)
    try:
        encoded = source.encode("utf-8")
    except UnicodeEncodeError:
        raise ParseFailed(path, None, "invalid UTF-8. Exclude this file in scope.json") from None
    # Parses once, retaining only declarations and normalized statements.
    tree = Parser(language).parse(encoded)
    if tree.root_node.has_error:
        line = _error_line(tree.root_node)
        raise ParseFailed(path, line, f"invalid {row.name} syntax; exclude this file in scope.json")
    return _definition_facts(tree.root_node, query, row)


def _error_line(root: Node) -> int:
    pending = [root]
    while pending:
        node = pending.pop()
        if node.is_error or node.is_missing:
            return node.start_point.row + 1
        pending.extend(child for child in reversed(node.children) if child.has_error or child.is_missing)
    return root.start_point.row + 1


def _text(node: Node) -> str:
    return (node.text or b"").decode("utf-8")


def _definition_facts(root: Node, query: Query, row: LanguageRow) -> RegisteredFile:
    captured: dict[tuple[int, int], _Captures] = {}
    for _, matches in QueryCursor(query).matches(root):
        kind = "class" if "def.class" in matches else "function"
        node, = matches[f"def.{kind}"]
        definition = captured.setdefault((node.start_byte, node.end_byte), _Captures(kind, node))
        if "name" in matches:
            definition.name = _text(matches["name"][0])
        if "owner" in matches:
            definition.owner = _text(matches["owner"][0])
        definition.params.update((param.start_byte, _text(param)) for param in matches.get("param", ()))
    result: dict[str, Definition] = {}
    functions: dict[str, _Captures] = {}
    counts: Counter[str] = Counter()
    for _, definition in sorted(captured.items()):
        if not definition.name:
            continue
        name, kind = definition.name, definition.kind
        if definition.owner:
            name, kind = f"{definition.owner}.{name}", "method"
        elif kind == "function" and name in row.numbered_functions:
            counts[name] += 1
            if counts[name] > 1:
                name = f"{name}#{counts[name]}"
        result[name] = Definition(name, kind, tuple(param for _, param in sorted(definition.params.items())))
        if kind in ("function", "method"):
            functions[name] = definition
    flows = []
    if row.statement_syntax == "go" and functions:
        normalizer = GoStatements(root)
        for name, definition in functions.items():
            if result[name].kind != "class" and (body := normalizer.body(definition.node)):
                flows.append(Flow(name, definition.owner, body))
    return RegisteredFile(tuple(result.values()), tuple(flows))
