# Reads finite class states and follows known local writes without executing source.

from collections import Counter

from models.javascript_model import FUNCTIONS, _call_arguments, _children, _string, _text, _walk


def _property(node):
    if node is not None and node.type == "member_expression":
        parts = _children(node)
        if len(parts) == 2 and parts[0].type in ("identifier", "this") and parts[1].type == "property_identifier":
            return _text(parts[0]), _text(parts[1])
    return None, None


def _written_property(node):
    if node is not None and node.type == "subscript_expression":
        receiver = node.child_by_field_name("object")
        if receiver is not None and receiver.type in ("identifier", "this"):
            return _text(receiver), _string(node.child_by_field_name("index"))
    return _property(node)


def _unwrap(node):
    while node is not None and node.type == "parenthesized_expression":
        parts = _children(node)
        node = parts[0] if len(parts) == 1 else None
    return node


def _array_values(node):
    parts = [child for child in node.children[1:-1] if child.type != "comment"]
    values = [_string(item) for item in parts[::2]]
    if (len(values) < 2 or None in values or len(set(values)) != len(values)
            or any(item.type != "," for item in parts[1::2])):
        return None
    return frozenset(values)


def _read_only_array_use(node):
    parent = node.parent
    if parent.child_by_field_name("object") != node:
        return False
    outer = parent.parent
    if parent.type == "member_expression":
        _, method = _property(parent)
        return method == "indexOf" and outer.child_by_field_name("function") == parent and bool(_call_arguments(outer))
    return (
        parent.type == "subscript_expression"
        and outer.type not in ("update_expression", "unary_expression")
        and outer.child_by_field_name("left") != parent
        and outer.child_by_field_name("function") != parent
    )


def _state_arrays(root, statements):
    arrays, bindings = {}, {}
    for declaration in statements:
        if declaration.type != "lexical_declaration" or declaration.children[0].type != "const":
            continue
        for item in _children(declaration):
            value = item.child_by_field_name("value")
            binding = item.child_by_field_name("name")
            if value is None or value.type != "array" or binding is None or binding.type != "identifier":
                continue
            labels = _array_values(value)
            if labels:
                arrays[_text(binding)], bindings[_text(binding)] = labels, binding
    if not arrays:
        return {}
    for node in _walk(root):
        if node.type == "with_statement":
            return {}
        if node.type not in ("identifier", "shorthand_property_identifier", "shorthand_property_identifier_pattern"):
            continue
        name = _text(node)
        if "\\" in name or (name == "Object" and _property(node.parent)[0] != "Object"):
            return {}
        if name in arrays and node != bindings[name] and not _read_only_array_use(node):
            arrays.pop(name)
    return arrays


def _enum_entry(statement, arrays, classes):
    if statement.type != "expression_statement":
        return None
    call = _children(statement)[0]
    args = _call_arguments(call)
    if len(args) != 3 or _property(call.child_by_field_name("function")) != ("Object", "defineProperty"):
        return None
    owner, key, descriptor = args
    name, label = _text(owner), _string(key)
    if owner.type != "identifier" or name not in classes or label is None or descriptor.type != "object":
        return None
    fields = {}
    for pair in _children(descriptor):
        key, value = pair.child_by_field_name("key"), pair.child_by_field_name("value")
        field = _text(key)
        if pair.type != "pair" or field not in {"value", "enumerable"} or field in fields:
            return None
        fields[field] = value
    value = fields.get("value")
    if value is None:
        return None
    table, method = _property(value.child_by_field_name("function"))
    indexes = _call_arguments(value)
    if method != "indexOf" or table not in arrays or len(indexes) != 1:
        return None
    state = _string(indexes[0])
    return (name, table, label, state) if state in arrays[table] else None


def _definitions(statements, kind):
    nodes = [node for node in statements if node.type == kind]
    names = [_text(node.child_by_field_name("name")) for node in nodes]
    counts = Counter(names)
    return {name: node for name, node in zip(names, nodes) if counts[name] == 1}


def _bindings(node):
    if node.type in ("class_declaration", "function_declaration", "variable_declarator"):
        yield node.child_by_field_name("name")
    if node.type in FUNCTIONS or node.type == "method_definition":
        yield node.child_by_field_name("parameters") or node.child_by_field_name("parameter")
    if node.type == "catch_clause":
        yield node.child_by_field_name("parameter")
    if node.type in ("assignment_expression", "augmented_assignment_expression"):
        target = node.child_by_field_name("left")
        if target is not None and target.type == "identifier":
            yield target


def _unique_module_definitions(root, definitions):
    bindings = {node.child_by_field_name("name") for node in definitions.values()}
    names = set(definitions)
    for node in _walk(root):
        for binding in _bindings(node):
            if binding is not None and binding not in bindings:
                names.difference_update(
                    _text(part) for part in _walk(binding)
                    if part.type in ("identifier", "shorthand_property_identifier_pattern")
                )
    return {name: definition for name, definition in definitions.items() if name in names}


def lifecycle_transitions(root):
    statements = [
        node.child_by_field_name("declaration") if node.type == "export_statement" else node
        for node in _children(root)
    ]
    statements = [node for node in statements if node is not None]
    classes = _definitions(statements, "class_declaration")
    if not classes:
        return []
    arrays = _state_arrays(root, statements)
    if not arrays:
        return []
    functions = _definitions(statements, "function_declaration")
    definitions = _unique_module_definitions(root, {**classes, **functions})
    classes = {name: cls for name, cls in classes.items() if definitions.get(name) == cls}
    functions = {name: func for name, func in functions.items() if definitions.get(name) == func}
    entries: dict = {}
    for statement in statements:
        entry = _enum_entry(statement, arrays, classes)
        if entry is not None:
            owner, table, key, state = entry
            entries.setdefault(owner, []).append((table, key, state))
    result = set()
    for owner, properties in entries.items():
        tables = {table for table, _, _ in properties}
        constants = {key: state for _, key, state in properties}
        if (len(tables) == 1 and len(constants) == len(properties)
                and len(set(constants.values())) == len(constants)
                and set(constants.values()) == arrays[next(iter(tables))]):
            result.update(_Lifecycle(owner, constants, functions).scan_class(classes[owner], root))
    return sorted(result)


def _method_kind(node):
    return next((child.type for child in node.children if child.type in ("static", "get", "set", "*", "async")), "")


def _rebinds(node, name):
    return any(
        _text(part) == name for binding in _bindings(node) if binding is not None for part in _walk(binding)
        if part.type in ("identifier", "shorthand_property_identifier_pattern")
    )


class _Lifecycle:
    def __init__(self, owner, constants, functions):
        self.owner = owner
        self.constants = constants
        self.domain = frozenset(constants.values())
        self.unknown = self.domain | {None}
        self.functions = functions
        self.methods = {}
        self.readers = set()
        self.edges = set()

    def _constant(self, node):
        root, key = _property(node)
        return self.constants.get(key) if root == self.owner else None

    def scan_class(self, cls, root):
        body = _children(cls.child_by_field_name("body"))
        names = Counter(_text(node.child_by_field_name("name") or node.child_by_field_name("property")) for node in body)
        methods = _definitions(body, "method_definition")
        self.methods = {name: node for name, node in methods.items() if names[name] == 1 and not _method_kind(node)}
        constructor = self.methods.get("constructor")
        if constructor is None:
            return self.edges
        fields = set()
        for statement in _children(constructor.child_by_field_name("body")):
            parts = _children(statement)
            if statement.type == "expression_statement" and parts[0].type == "assignment_expression":
                left, right = (parts[0].child_by_field_name(side) for side in ("left", "right"))
                receiver, key = _property(left)
                if receiver == "this" and self._constant(right) is not None:
                    fields.add(key)
        if len(fields) != 1:
            return self.edges
        self.field = fields.pop()
        self.readers = {self.field}
        for name, method in methods.items():
            if names[name] != 1 or _method_kind(method) != "get":
                continue
            statements = _children(method.child_by_field_name("body"))
            if [stmt.type for stmt in statements] == ["return_statement"]:
                parts = _children(statements[0])
                if len(parts) == 1 and _property(parts[0]) == ("this", self.field):
                    self.readers.add(name)
        entry = self.domain if self._closed_domain(root) else self.unknown
        for name, method in self.methods.items():
            incoming = self.unknown if name == "constructor" else entry
            self._body(method.child_by_field_name("body"), "this", incoming, (f"{self.owner}.{name}",))
        return self.edges

    def _closed_domain(self, root):
        # Keep an unknown alternative when a visible write can put another value in the field.
        for node in _walk(root):
            if node.type in ("assignment_expression", "augmented_assignment_expression"):
                _, key = _written_property(node.child_by_field_name("left"))
                if key in self.readers and (
                    key != self.field or node.type != "assignment_expression"
                    or self._constant(node.child_by_field_name("right")) is None
                ):
                    return False
            if node.type == "update_expression" or (
                node.type == "unary_expression" and _text(node.child_by_field_name("operator")) == "delete"
            ):
                if _written_property(node.child_by_field_name("argument"))[1] in self.readers:
                    return False
        return True

    def _body(self, node, root, states, stack):
        if node is None:
            return states
        statements = _children(node) if node.type in ("statement_block", "else_clause") else [node]
        if root != "this" and any(
            _rebinds(part, root) for statement in statements for part in _walk(statement, FUNCTIONS)
        ):
            return self.unknown
        for statement in statements:
            if not states:
                break
            states = self._statement(statement, root, states, stack)
        return states

    def _statement(self, node, root, states, stack):
        kind = node.type
        if kind in ("return_statement", "throw_statement"):
            for expression in _children(node):
                self._expression(expression, root, states, stack)
            return frozenset()
        if kind == "if_statement":
            condition = _unwrap(node.child_by_field_name("condition"))
            if self._may_change(condition, root):
                states = self.unknown
            yes, no = self._branch(condition, root, states)
            if yes:
                yes = self._body(node.child_by_field_name("consequence"), root, yes, stack)
            if no:
                no = self._body(node.child_by_field_name("alternative"), root, no, stack)
            return yes | no
        if kind == "try_statement" and node.child_by_field_name("finalizer") is None:
            normal = self._body(node.child_by_field_name("body"), root, states, stack)
            handler = node.child_by_field_name("handler")
            if handler is not None:
                normal |= self._body(handler.child_by_field_name("body"), root, self.unknown, stack)
            return normal
        if kind == "expression_statement":
            return self._expression(_children(node)[0], root, states, stack)
        if kind == "statement_block":
            return self._body(node, root, states, stack)
        return self.unknown if self._may_change(node, root) else states

    def _branch(self, node, root, states):
        if node is not None and node.type in ("true", "false"):
            return (states, frozenset()) if node.type == "true" else (frozenset(), states)
        if node is not None and node.type == "binary_expression":
            left, right = (_unwrap(node.child_by_field_name(side)) for side in ("left", "right"))
            operator = _text(node.child_by_field_name("operator"))
            for member, constant in ((left, right), (right, left)):
                receiver, key = _property(member)
                value = self._constant(constant)
                if receiver == root and key in self.readers and value is not None:
                    equal, different = states & {value}, states - {value}
                    if operator == "===":
                        return equal, different
                    if operator == "!==":
                        return different, equal
        return states, states

    def _expression(self, node, root, states, stack):
        node = _unwrap(node)
        if node is None:
            return self.unknown
        if node.type == "assignment_expression":
            left, right = (node.child_by_field_name(side) for side in ("left", "right"))
            if _written_property(left) == (root, self.field):
                after = self._constant(right)
                if after is None:
                    return self.unknown
                if len(states) == 1:
                    before = next(iter(states))
                    if before is not None and before != after and stack[-1] != f"{self.owner}.constructor":
                        self.edges.add((self.owner, stack[-1], f"self.{self.field}", before, after))
                return frozenset({after})
        if node.type == "call_expression" and self._call(node, root, states, stack):
            return states
        return self.unknown if self._may_change(node, root) else states

    def _visit(self, name, function, root, states, stack):
        # Bound local calls and stop recursive call chains.
        if len(stack) < 4 and name not in stack and name != f"{self.owner}.constructor":
            self._body(function.child_by_field_name("body"), root, states, (*stack, name))

    def _call(self, node, root, states, stack):
        target = node.child_by_field_name("function")
        receiver, method = _property(target)
        args = _call_arguments(node)
        if any(child.type == "optional_chain" for child in node.children):
            return False
        if receiver == root and method in self.methods:
            self._visit(f"{self.owner}.{method}", self.methods[method], "this", states, stack)
        elif target.type == "identifier" and _text(target) in self.functions and args and _text(args[0]) == root:
            name = _text(target)
            function = self.functions[name]
            params = _children(function.child_by_field_name("parameters"))
            if params and params[0].type == "identifier":
                self._visit(name, function, _text(params[0]), states, stack)
        elif receiver != root and method in ("on", "once") and len(args) == 2 and _string(args[0]) is not None:
            return self._callback(args[1], root, states, stack)
        return False

    def _callback(self, node, root, states, stack):
        if node.type == "arrow_function":
            params = node.child_by_field_name("parameters") or node.child_by_field_name("parameter")
            shadowed = root != "this" and params is not None and any(_text(part) == root for part in _walk(params))
            if not shadowed:
                self._body(node.child_by_field_name("body"), root, self.unknown, stack)
            return True
        if node.type != "call_expression":
            return False
        target = node.child_by_field_name("function")
        args = _call_arguments(node)
        if (not args or _text(args[0]) != root or target.type != "member_expression"
                or _text(target.child_by_field_name("property")) != "bind"):
            return False
        receiver, method = _property(target.child_by_field_name("object"))
        if receiver != root or any(self._may_change(arg, root) for arg in args[1:]):
            return False
        if method in self.methods:
            self._visit(f"{self.owner}.{method}", self.methods[method], "this", states, stack)
        return True

    def _may_change(self, node, root):
        if node is None:
            return False
        for part in _walk(node, FUNCTIONS):
            if part.type in ("assignment_expression", "augmented_assignment_expression"):
                left = part.child_by_field_name("left")
                receiver, key = _written_property(left)
                if (receiver == root and key in self.readers) or _text(left) == root:
                    return True
            if part.type == "update_expression" or (
                part.type == "unary_expression" and _text(part.child_by_field_name("operator")) == "delete"
            ):
                receiver, key = _written_property(part.child_by_field_name("argument"))
                if receiver == root and key in self.readers:
                    return True
            if part.type in ("call_expression", "new_expression"):
                receiver, _ = _property(part.child_by_field_name("function"))
                args = _children(part.child_by_field_name("arguments"))
                if receiver == root or any(_text(_unwrap(arg)) == root for arg in args):
                    return True
        return False
