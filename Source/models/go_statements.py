# Normalizes supported Go statements for the shared behavioral miner.

from __future__ import annotations

import ast
import json
from collections.abc import Iterator

from tree_sitter import Node


MAX_DEPTH = 64


def _text(node: Node | None) -> str:
    return (node.text or b"").decode("utf-8") if node is not None else ""


def _children(node: Node | None) -> list[Node]:
    return [child for child in node.named_children if child.type != "comment"] if node is not None else []


def _single(node: Node | None) -> Node | None:
    parts = _children(node)
    return parts[0] if len(parts) == 1 else None


def _walk(node: Node) -> Iterator[Node]:
    pending = [node]
    while pending:
        item = pending.pop()
        yield item
        pending.extend(reversed(item.named_children))


def _statements(block: Node | None) -> list[Node]:
    return _children(_single(block))


def _identifier_names(nodes: list[Node]) -> set[str]:
    return {_text(node) for node in nodes if node.type == "identifier"}


def _binds(node: Node) -> set[str]:
    if node.type in ("short_var_declaration", "range_clause"):
        return _identifier_names(_children(node.child_by_field_name("left")))
    if node.type in (
        "parameter_declaration", "variadic_parameter_declaration", "type_parameter_declaration",
        "const_spec", "var_spec", "type_spec", "type_alias",
    ):
        return _identifier_names(node.children_by_field_name("name"))
    return set()


def _literal(node: Node, shadowed: set[str]) -> str | bool | None:
    if node.type in ("true", "false") and node.type not in shadowed:
        return node.type == "true"
    if node.type == "raw_string_literal":
        return _text(node)[1:-1].replace("\r", "")
    if node.type == "interpreted_string_literal":
        try:
            value = json.loads(_text(node))
            value.encode("utf-8")
            return value
        except ValueError:
            return None
    return None


def _unknown() -> ast.Call:
    # Keeps unresolved effects, stopping inference before a guarded write.
    return ast.Call(func=ast.Name(id="__go_unknown__", ctx=ast.Load()), args=[], keywords=[])


class GoStatements:
    def __init__(self, root: Node):
        declarations = _children(root)
        package_bindings = set()
        for node in declarations:
            if node.type in ("const_declaration", "var_declaration", "type_declaration", "import_declaration"):
                for spec in _walk(node):
                    package_bindings.update(_binds(spec))
                    if spec.type == "import_spec":
                        name = spec.child_by_field_name("name")
                        if name is not None:
                            package_bindings.add(_text(name))
            elif node.type == "function_declaration":
                package_bindings.add(_text(node.child_by_field_name("name")))
        self.shadowed = package_bindings
        self.constants: dict[str, str | bool] = {}
        for declaration in declarations:
            if declaration.type != "const_declaration":
                continue
            for spec in _children(declaration):
                names = spec.children_by_field_name("name")
                values = _children(spec.child_by_field_name("value"))
                if len(names) != len(values):
                    continue
                for name, value in zip(names, values, strict=True):
                    literal = _literal(value, package_bindings)
                    if literal is not None:
                        self.constants[_text(name)] = literal

    def body(self, declaration: Node) -> tuple[ast.stmt, ...]:
        body = declaration.child_by_field_name("body")
        statements = _statements(body)
        if body is None or not any(node.type == "if_statement" for node in statements):
            return ()
        parameters = _children(declaration.child_by_field_name("parameters"))
        names = set().union(*(_binds(param) for param in parameters))
        rebound = set()
        result = declaration.child_by_field_name("result")
        result_parameters = _children(result) if result is not None and result.type == "parameter_list" else []
        shadowed = set().union(*(_binds(param) for param in result_parameters))
        for node in _walk(body):
            shadowed.update(_binds(node))
            if node.type == "assignment_statement":
                rebound.update(_identifier_names(_children(node.child_by_field_name("left"))))

        receiver = _single(declaration.child_by_field_name("receiver"))
        receiver_name = _text(receiver.child_by_field_name("name")) if receiver is not None else ""
        # Resolves only stable names in the function's lexical scope.
        local_bindings = names | shadowed | {receiver_name}
        receiver_type = receiver.child_by_field_name("type") if receiver is not None else None
        if (receiver_type is None or receiver_type.type != "pointer_type"
                or receiver_name in shadowed or receiver_name in rebound):
            receiver_name = ""
        constants = {name: value for name, value in self.constants.items() if name not in local_bindings}
        scope = _Scope(receiver_name, names - shadowed, constants, self.shadowed | local_bindings)
        return tuple(scope.statement(node) for node in statements)


class _Scope:
    def __init__(self, receiver: str, names: set[str], constants: dict[str, str | bool], shadowed: set[str]):
        self.receiver = receiver
        self.names = names
        self.constants = constants
        self.shadowed = shadowed

    def statement(self, node: Node, depth: int = 0) -> ast.stmt:
        if depth >= MAX_DEPTH:
            return ast.Expr(value=_unknown())
        if node.type == "return_statement":
            return ast.Return(value=None)
        if node.type == "if_statement" and node.child_by_field_name("initializer") is None:
            alternative = node.child_by_field_name("alternative")
            otherwise = (
                [self.statement(alternative, depth + 1)] if alternative is not None and alternative.type == "if_statement"
                else [self.statement(stmt, depth + 1) for stmt in _statements(alternative)]
            )
            return ast.If(
                test=self.expression(node.child_by_field_name("condition")),
                body=[self.statement(stmt, depth + 1) for stmt in _statements(node.child_by_field_name("consequence"))],
                orelse=otherwise,
            )
        if node.type == "assignment_statement" and any(child.type == "=" for child in node.children):
            left = _single(node.child_by_field_name("left"))
            right = _single(node.child_by_field_name("right"))
            target = self.expression(left)
            if isinstance(target, (ast.Name, ast.Attribute, ast.Subscript)) and right is not None:
                return ast.Assign(targets=[target], value=self.expression(right))
        return ast.Expr(value=_unknown())

    def expression(self, node: Node | None, depth: int = 0) -> ast.expr:
        if node is None or depth >= MAX_DEPTH:
            return _unknown()
        literal = _literal(node, self.shadowed)
        if literal is not None:
            return ast.Constant(value=literal)
        if node.type in ("identifier", "true", "false"):
            name = _text(node)
            if name in self.constants:
                return ast.Constant(value=self.constants[name])
            if name in self.names:
                return ast.Name(id=name, ctx=ast.Load())
        if node.type == "selector_expression":
            receiver = node.child_by_field_name("operand")
            field = node.child_by_field_name("field")
            if receiver is not None and receiver.type == "identifier" and _text(receiver) == self.receiver:
                return ast.Attribute(value=ast.Name(id="self", ctx=ast.Load()), attr=_text(field), ctx=ast.Load())
        if node.type == "index_expression":
            return ast.Subscript(
                value=self.expression(node.child_by_field_name("operand"), depth + 1),
                slice=self.expression(node.child_by_field_name("index"), depth + 1),
                ctx=ast.Load(),
            )
        if node.type == "parenthesized_expression":
            return self.expression(_single(node), depth + 1)
        if node.type == "unary_expression" and _text(node.child_by_field_name("operator")) == "!":
            return ast.UnaryOp(op=ast.Not(), operand=self.expression(node.child_by_field_name("operand"), depth + 1))
        if node.type == "binary_expression":
            operator = _text(node.child_by_field_name("operator"))
            if operator in ("==", "!=", "&&"):
                left = self.expression(node.child_by_field_name("left"), depth + 1)
                right = self.expression(node.child_by_field_name("right"), depth + 1)
                if operator == "&&":
                    return ast.BoolOp(op=ast.And(), values=[left, right])
                return ast.Compare(left=left, ops=[ast.Eq() if operator == "==" else ast.NotEq()], comparators=[right])
        return _unknown()
