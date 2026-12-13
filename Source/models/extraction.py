# Prepares source once, sharing definition facts and legacy syntax between views.

from __future__ import annotations

import ast
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import import_module, resources
from pathlib import PurePosixPath
from typing import cast

from tree_sitter import Language, Node, Parser, Query, QueryCursor, Tree

from models.common import ParseFailed, lower_sources, parse_source
from models.go_statements import GoStatements


@dataclass(frozen=True)
class Definition:
    name: str
    kind: str
    params: tuple[str, ...] = ()
    bases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Flow:
    name: str
    owner: str
    body: tuple[ast.stmt, ...]


@dataclass(frozen=True)
class RegisteredFile:
    definitions: tuple[Definition, ...]
    flows: tuple[Flow, ...]
    imports: tuple[str, ...] = ()


ParsedFile = ast.Module | Tree | RegisteredFile


@dataclass(frozen=True)
class Facts:
    legacy: dict[str, ast.Module]
    registered: dict[str, RegisteredFile]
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
    bases: set[str] = field(default_factory=set)


VOCABULARY = {"def.class", "def.function", "name", "owner", "param", "base", "import", "_call"}


def extract(files: dict[str, str]) -> Facts:
    return assemble({path: extract_file(path, files[path]) for path in sorted(files)})


def assemble(files: dict[str, ParsedFile]) -> Facts:
    legacy = {path: parsed for path, parsed in files.items() if not isinstance(parsed, RegisteredFile)}
    registered = {path: parsed for path, parsed in files.items() if isinstance(parsed, RegisteredFile)}
    return Facts(
        lower_sources(legacy),
        registered,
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
    # Read the integer property exposed by the pinned Tree-sitter runtime.
    capture_count = cast(int, query.capture_count)
    unknown = {query.capture_name(index) for index in range(capture_count)} - VOCABULARY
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
    # Parses once, retaining structural facts and normalized statements.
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


def _text(node: Node | None) -> str:
    return (node.text or b"").decode("utf-8") if node is not None else ""


@dataclass(frozen=True)
class _PhpScope:
    namespace: str
    aliases: dict[str, str] = field(default_factory=dict)

    def qualify(self, name: str) -> str:
        return f"{self.namespace}\\{name}" if self.namespace else name

    def resolve(self, name: str) -> str:
        if name.startswith("\\"):
            return name[1:]
        first, _, rest = name.partition("\\")
        if first.casefold() == "namespace":
            return self.qualify(rest)
        alias = self.aliases.get(first.casefold())
        return alias + name[len(first):] if alias else self.qualify(name)


def _php_aliases(node: Node) -> dict[str, str]:
    # Reads class aliases, including grouped imports.
    if any(child.type in ("function", "const") for child in node.children):
        return {}
    group = node.child_by_field_name("body")
    prefix = ""
    if group is not None:
        namespace = next((child for child in node.named_children if child.type == "namespace_name"), None)
        prefix = _text(namespace).strip("\\") + "\\"
    aliases = {}
    for clause in (group or node).named_children:
        if clause.type != "namespace_use_clause" or any(c.type in ("function", "const") for c in clause.children):
            continue
        name = next(child for child in clause.named_children if child.type in ("name", "qualified_name"))
        target = prefix + _text(name).lstrip("\\")
        alias = _text(clause.child_by_field_name("alias")) or target.rsplit("\\", 1)[-1]
        aliases[alias.casefold()] = target
    return aliases


def _php_scopes(root: Node) -> dict[int, _PhpScope]:
    # Associates direct declarations with their namespace and previously bound aliases.
    scopes = {}
    pending = [(root, _PhpScope(""))]
    while pending:
        block, scope = pending.pop()
        for node in block.named_children:
            if node.type == "namespace_definition":
                namespace = _PhpScope(_text(node.child_by_field_name("name")))
                body = node.child_by_field_name("body")
                if body is None:
                    scope = namespace
                else:
                    pending.append((body, namespace))
            elif node.type == "namespace_use_declaration":
                scope = _PhpScope(scope.namespace, scope.aliases | _php_aliases(node))
            elif node.type in ("class_declaration", "interface_declaration", "function_definition"):
                scopes[node.start_byte] = scope
    return scopes


@dataclass(frozen=True)
class _RubyScope:
    owners: tuple[str, ...] = ()
    singleton: bool = False

    def qualify(self, name: str) -> str:
        if name.startswith("."):
            return name[1:]
        return f"{self.owners[0]}.{name}" if self.owners else name

    def candidates(self, name: str) -> tuple[str, ...]:
        if name.startswith("."):
            return (name[1:],)
        return (*(f"{owner}.{name}" for owner in self.owners), name)


def _ruby_constant(node: Node | None) -> str:
    # Reads a constant path without carrying whitespace or comments into the model ID.
    parts = []
    while node is not None and node.type == "scope_resolution":
        parts.append(_text(node.child_by_field_name("name")))
        node = node.child_by_field_name("scope")
    if node is not None and node.type != "constant":
        return ""
    parts.append(_text(node))
    return ".".join(reversed(parts))


def _ruby_scopes(root: Node) -> dict[int, _RubyScope]:
    # Visits direct declarations and the singleton body of a named lexical owner.
    scopes = {}
    pending = [(root, _RubyScope())]
    while pending:
        block, scope = pending.pop()
        for node in block.named_children:
            if node.type in ("class", "module") and not scope.singleton:
                name = _ruby_constant(node.child_by_field_name("name"))
                if not name or (scope.owners and "." in name and not name.startswith(".")):
                    continue
                scopes[node.start_byte] = scope
                body = node.child_by_field_name("body")
                if body is not None:
                    pending.append((body, _RubyScope((scope.qualify(name), *scope.owners))))
            elif node.type == "method":
                scopes[node.start_byte] = scope
            elif node.type in ("singleton_class", "singleton_method") and scope.owners and not scope.singleton:
                receiver = node.child_by_field_name("value" if node.type == "singleton_class" else "object")
                if receiver is None or receiver.type != "self":
                    continue
                singleton = _RubyScope(scope.owners, singleton=True)
                if node.type == "singleton_method":
                    scopes[node.start_byte] = singleton
                else:
                    body = node.child_by_field_name("body")
                    if body is not None:
                        pending.append((body, singleton))
    return scopes


def _ruby_params(node: Node) -> tuple[str, ...]:
    parameters = node.child_by_field_name("parameters")
    if parameters is None:
        return ()
    names = (
        _text(param if param.type == "identifier" else param.child_by_field_name("name"))
        for param in parameters.named_children
    )
    return tuple(name for name in names if name)


def _lua_name(node: Node | None) -> str:
    # Reads a named table path, using the same ID for dot and colon declarations.
    parts = []
    while node is not None and node.type in ("dot_index_expression", "method_index_expression"):
        field = "field" if node.type == "dot_index_expression" else "method"
        parts.append(_text(node.child_by_field_name(field)))
        node = node.child_by_field_name("table")
    if node is None or node.type != "identifier":
        return ""
    parts.append(_text(node))
    return ".".join(reversed(parts))


def _lua_at_file_level(node: Node) -> bool:
    scope = node.parent
    if node.type == "function_definition" and scope is not None:
        assignment = scope.parent
        scope = assignment.parent if assignment is not None else None
    if scope is not None and scope.type == "variable_declaration":
        scope = scope.parent
    return scope is not None and scope.type == "chunk"


def _definition_facts(root: Node, query: Query, row: LanguageRow) -> RegisteredFile:
    captured: dict[tuple[int, int], _Captures] = {}
    imports: set[str] = set()
    base_name = _ruby_constant if row.name == "Ruby" else _text
    declaration_name = _lua_name if row.name == "Lua" else _text
    for _, matches in QueryCursor(query).matches(root):
        if "import" in matches:
            imports.update(_text(node) for node in matches["import"])
            continue
        kind = "class" if "def.class" in matches else "function"
        node, = matches[f"def.{kind}"]
        definition = captured.setdefault((node.start_byte, node.end_byte), _Captures(kind, node))
        if "name" in matches:
            definition.name = declaration_name(matches["name"][0])
        if "owner" in matches:
            definition.owner = _text(matches["owner"][0])
        definition.params.update((param.start_byte, _text(param)) for param in matches.get("param", ()))
        definition.bases.update(base_name(node) for node in matches.get("base", ()))
    result: dict[str, Definition] = {}
    functions: dict[str, _Captures] = {}
    counts: Counter[str] = Counter()
    php_scopes = _php_scopes(root) if row.name == "PHP" else None
    ruby_scopes = _ruby_scopes(root) if row.name == "Ruby" else None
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
        bases: tuple[str, ...] = ()
        if php_scopes is not None:
            declaration = definition.node
            if kind == "method":
                declaration_list = declaration.parent
                owner = declaration_list.parent if declaration_list is not None else None
                if owner is None:
                    continue
                declaration = owner
            php_scope = php_scopes.get(declaration.start_byte)
            if php_scope is None:
                continue
            name = php_scope.qualify(name)
            bases = tuple(sorted({php_scope.resolve(base) for base in definition.bases}))
        params = tuple(param for _, param in sorted(definition.params.items()))
        if ruby_scopes is not None:
            ruby_scope = ruby_scopes.get(definition.node.start_byte)
            if ruby_scope is None:
                continue
            if kind == "class":
                name = _ruby_constant(definition.node.child_by_field_name("name"))
                bases = tuple(
                    candidate for base in sorted(definition.bases) if base for candidate in ruby_scope.candidates(base)
                )
            else:
                kind = "method" if ruby_scope.owners else "function"
                if ruby_scope.singleton:
                    name = f"self.{name}"
                params = _ruby_params(definition.node)
            name = ruby_scope.qualify(name)
        if row.name == "Lua":
            if not _lua_at_file_level(definition.node):
                continue
            kind = "method" if "." in name else "function"
            parameters = definition.node.child_by_field_name("parameters")
            if parameters is not None:
                params = tuple(
                    _text(param) for param in parameters.named_children if param.type in ("identifier", "vararg_expression")
                )
        result[name] = Definition(name, kind, params, bases)
        if kind in ("function", "method"):
            functions[name] = definition
    flows = []
    if row.statement_syntax == "go" and functions:
        normalizer = GoStatements(root)
        for name, definition in functions.items():
            if result[name].kind != "class" and (body := normalizer.body(definition.node)):
                flows.append(Flow(name, definition.owner, body))
    return RegisteredFile(tuple(result.values()), tuple(flows), tuple(sorted(imports)))
