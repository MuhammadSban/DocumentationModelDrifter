# builds the behavioral model from supported source: literal states and transitions,
# with the function or method that changes each state; reads syntax without running the code
# models literal state checks and exit guards, not general control flow or reachability

from __future__ import annotations

import ast
import json
from collections import Counter

from models.extraction import Facts, extract
from models.javascript_lifecycle import lifecycle_transitions
from models.structural_model import _absolute, _imported, _package, module_id

SCHEMA_VERSION = 1
BOOLEAN_SCHEMA_VERSION = 2
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
CONTEXTS = (ast.With, ast.AsyncWith)
EXITS = (ast.Return, ast.Raise, ast.Break, ast.Continue)
LOG_METHODS = frozenset({"debug", "info", "warning", "warn", "error", "exception", "critical", "log"})


def generate_behavioral(files: dict[str, str] | Facts) -> dict:
    # returns the behavioral model of files (repo-relative path -> text), raises ParseFailed
    # if any file is not valid source; states and transitions are each sorted by id
    facts = files if isinstance(files, Facts) else extract(files)
    trees = facts.legacy
    enums = _enum_references(trees)
    states: dict[str, dict] = {}
    transitions: dict[str, dict] = {}
    for path, tree in trees.items():
        module = module_id(path)
        _collect(tree.body, module, "", path, states, transitions, enums.get(path, {}))
        javascript = getattr(tree, "javascript_root", None)
        if javascript is not None:
            for owner, trigger, variable, before, after in lifecycle_transitions(javascript):
                _record(variable, before, after, f"{module}:{trigger}", f"{module}:{owner}", path, states, transitions)
    for path, flows in facts.flows.items():
        module = module_id(path)
        for flow in flows:
            owner = f"{module}:{flow.owner}" if flow.owner else None
            _scan(flow.body, f"{module}:{flow.name}", owner, path, states, transitions)
    for edge in transitions.values():
        conditions = sorted(edge.pop("conditions", ()))
        if conditions:
            alternatives = " or ".join(conditions)
            if len(conditions) > 1:
                alternatives = f"({alternatives})"
            edge["guard"] += f" and {alternatives}"
    has_booleans = any(isinstance(state["value"], bool) for state in states.values())
    return {
        "schema_version": BOOLEAN_SCHEMA_VERSION if has_booleans else SCHEMA_VERSION,
        "states": sorted(states.values(), key=lambda item: item["id"]),
        "transitions": sorted(transitions.values(), key=lambda item: item["id"]),
    }


def _enum_references(trees):
    # resolves in-scope enum names, using the same module names and aliases as structural
    modules = {path: module_id(path) for path in trees if path.endswith(".py")}
    module_counts = Counter(modules.values())
    known = set(modules.values())
    imports = {}
    declarations = {}
    for path, mod in modules.items():
        if module_counts[mod] != 1:
            continue
        tree = trees[path]
        counts = Counter(name for stmt in tree.body for name in _bound_names(stmt))
        named, qualified = _enum_imports(tree.body, _package(path, mod), counts)
        imports[path] = named, qualified
        bases = {local for local, target in named.items() if target in {("enum", "Enum"), ("enum", "StrEnum")}}
        for local, target in qualified.items():
            if target == "enum":
                bases.update((f"{local}.Enum", f"{local}.StrEnum"))
        declarations[mod] = _enum_classes(tree.body, mod, bases, counts)

    references = {}
    for path, (named, qualified) in imports.items():
        visible = dict(declarations[modules[path]])
        for local, (module, name) in named.items():
            imported = declarations.get(_imported(module, known), {})
            if name in imported:
                visible[local] = imported[name]
            qualified[local] = f"{module}.{name}"
        for local, module in qualified.items():
            imported = declarations.get(_imported(module, known), {})
            visible.update((f"{local}.{name}", enum) for name, enum in imported.items())
        if visible:
            references[path] = visible
    return references


def _enum_imports(body, package, counts):
    # reads unshadowed module imports, retaining the qualified spelling used in source
    named, qualified = {}, {}
    for stmt in body:
        if isinstance(stmt, ast.ImportFrom):
            module = _absolute(stmt, package)
            for alias in stmt.names:
                local = alias.asname or alias.name
                if module and local != "*" and counts[local] == 1:
                    named[local] = module, alias.name
        elif isinstance(stmt, ast.Import):
            for alias in stmt.names:
                local = alias.asname or alias.name
                if counts[local.split(".")[0]] == 1:
                    qualified[local] = alias.name
    return named, qualified


def _enum_classes(body, mod, enum_bases, counts):
    # indexes direct string-valued members of plain Enum and StrEnum classes
    classes = {}
    for stmt in body:
        if not isinstance(stmt, ast.ClassDef) or counts[stmt.name] != 1 or stmt.keywords or stmt.decorator_list:
            continue
        bases = [ast.unparse(base) for base in stmt.bases]
        if len(bases) == 2 and bases[0] == "str" and not counts["str"]:
            bases = bases[1:]
        if len(bases) != 1 or bases[0] not in enum_bases:
            continue
        members = {}
        for item in stmt.body:
            target, value = _assignment(item)
            if isinstance(target, ast.Name) and not target.id.startswith("_"):
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    members[target.id] = value.value
        if members:
            classes[stmt.name] = f"{mod}:{stmt.name}", members
    return classes


def _bound_names(node):
    # lists names bound in this scope, stopping at child definitions
    if isinstance(node, (ast.ClassDef, *FUNCTIONS)):
        yield node.name
        return
    if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
        yield node.id
    elif isinstance(node, ast.arg):
        yield node.arg
    elif isinstance(node, ast.alias):
        yield node.asname or node.name.split(".")[0]
    elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name is not None:
        yield node.name
    elif isinstance(node, ast.MatchMapping) and node.rest is not None:
        yield node.rest
    for child in ast.iter_child_nodes(node):
        yield from _bound_names(child)


def _collect(body, mod, prefix, path, states, transitions, enum_types) -> None:
    # finds functions and methods defined directly in a module or class, recursing into classes
    # only; a name defined twice keeps its last definition, as in the structural model
    definitions = {}
    for stmt in body:
        if isinstance(stmt, (ast.ClassDef, *FUNCTIONS)):
            definitions[stmt.name] = stmt
    for name, stmt in definitions.items():
        qual = prefix + name
        if isinstance(stmt, ast.ClassDef):
            _collect(stmt.body, mod, qual + ".", path, states, transitions, enum_types)
            continue
        trigger = f"{mod}:{qual}"
        owner = f"{mod}:{prefix[:-1]}" if prefix else None
        # skips functions containing global or nonlocal, since those names belong to another scope
        if any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in ast.walk(stmt)):
            continue
        visible = enum_types
        if visible:
            shadowed = set(_bound_names(stmt.args))
            shadowed.update(local for item in stmt.body for local in _bound_names(item))
            visible = {name: enum for name, enum in visible.items() if name.split(".")[0] not in shadowed}
        _scan(stmt.body, trigger, owner, path, states, transitions, enum_types=visible)
        for variable, before, after in getattr(stmt, "javascript_symbol_transitions", ()):
            _record(variable, before, after, trigger, owner, path, states, transitions)
        reducer = getattr(stmt, "javascript_reducer", None)
        if reducer is not None:
            _reducer_transitions(reducer, trigger, path, states, transitions)


def _reducer_transitions(reducer, trigger, path, states, transitions) -> None:
    state, action, initial, cases = reducer
    writes_by_field: dict = {field: {} for field in initial}
    for label, fields in sorted(cases.items()):
        for field, value in fields.items():
            if field in writes_by_field:
                writes_by_field[field][label] = value
    for field, start in initial.items():
        writes = writes_by_field[field]
        if None in writes.values() or (not start) not in writes.values():
            continue
        # Either value is reachable, group the actions that give each destination.
        variable = f"{state}[{field!r}]"
        for end in (False, True):
            guards = [f"{action}.type === {label}" for label, value in writes.items() if value == end]
            if guards:
                _record(variable, not end, end, trigger, None, path, states, transitions,
                        guard=" || ".join(guards), machine=trigger)


def _scan(body, trigger, owner, path, states, transitions, known=None, *, enum_types=None):
    # visits scoped checks, carrying a known state along a guard's fall-through path
    initialized = {}
    for index, stmt in enumerate(body):
        if isinstance(stmt, EXITS):
            return None
        if isinstance(stmt, CONTEXTS):
            initialized.clear()
            known = _scan(stmt.body, trigger, owner, path, states, transitions, known, enum_types=enum_types)
            if _exits(stmt.body, raises=False):
                return None
        elif isinstance(stmt, ast.If):
            known = None
            if initialized:
                for variable, before, after in _enum_transitions(stmt, initialized, enum_types):
                    _record(variable, before, after, trigger, owner, path, states, transitions,
                            guard=ast.unparse(stmt.test))
                initialized.clear()
            _conditional(stmt, trigger, owner, path, states, transitions)
            if _exits(stmt.body):
                if stmt.orelse and _exits(stmt.orelse):
                    return None
                # reads `if state != 'open': return` as an equality on the fall-through path
                if not stmt.orelse:
                    match = _guard(stmt.test, negate=True)
                    if match and _destination(body[index + 1:], match[0]) is not None:
                        known = match
        else:
            if enum_types:
                _remember_enum(stmt, initialized, enum_types)
            if known is not None:
                known = _follow(stmt, known, trigger, owner, path, states, transitions)
    return known


def _enum_member(value, enum_types):
    # resolves one member reference, returning both its enum identity and its string value
    if isinstance(value, ast.Attribute):
        enum = enum_types.get(ast.unparse(value.value))
        if enum is not None and value.attr in enum[1]:
            return enum[0], enum[1][value.attr]
    return None


def _remember_enum(stmt, initialized, enum_types) -> None:
    # keeps local enum initializers through straight-line assignments, clearing unknown writes
    if isinstance(stmt, ast.Pass) or (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)):
        return
    if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
        initialized.clear()
        return
    if isinstance(stmt, ast.AnnAssign) and stmt.value is None:
        return
    for name in _bound_names(stmt):
        initialized.pop(name, None)
    target, value = _assignment(stmt)
    if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts):
        pairs = list(zip(target.elts, value.elts))
    else:
        pairs = [(target, value)]
    for item, expression in pairs:
        if isinstance(item, ast.Name):
            state = _enum_member(expression, enum_types)
            if state is not None:
                initialized[item.id] = state


def _enum_transitions(stmt, initialized, enum_types):
    # adds direct enum writes from local initializers when the guard tests another value
    if isinstance(stmt.test, ast.Constant) and not stmt.test.value:
        return
    guard_names = {node.id for node in ast.walk(stmt.test) if isinstance(node, ast.Name)}
    for variable, (enum, before) in initialized.items():
        if variable in guard_names:
            continue
        target = _enum_member(_destination_value(stmt.body, variable), enum_types)
        if target is not None and target[0] == enum and target[1] != before:
            yield variable, before, target[1]


def _follow(stmt, known, trigger, owner, path, states, transitions):
    # follows explicit writes, dropping the known state at an unrecognized effect
    variable, before = known
    if isinstance(stmt, ast.Try) and _preserves_key(stmt, variable):
        for handler in stmt.handlers:
            _scan(handler.body, trigger, owner, path, states, transitions, known)
        return known
    after = _destination([stmt], variable)
    if after is None:
        after = _updated_key(stmt, variable)
    if after is not None:
        _record(variable, before, after, trigger, owner, path, states, transitions)
        return variable, after
    return known if _observational(stmt, variable) else None


def _preserves_key(stmt, variable) -> bool:
    # follows simple try paths, a local dictionary and its state key stay outside the try body
    root, bracket, _ = variable.partition("[")
    return bool(
        bracket and root.isidentifier() and stmt.handlers and not stmt.orelse and not stmt.finalbody
        and all(_exits(handler.body) for handler in stmt.handlers)
        and not any(_exposes_key(item, root, variable) for item in stmt.body)
    )


def _exposes_key(node, root, variable) -> bool:
    # treats literal sibling keys as separate, while direct or computed access can affect the state
    if isinstance(node, ast.Call) and getattr(node.func, "javascript_member", False):
        # passes the object as the receiver of a JavaScript method call
        receiver = getattr(node.func, "value", None)
        if isinstance(receiver, ast.Name) and receiver.id == root:
            return True
    if isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.value, ast.Name) and node.value.id == root:
        key = _variable(node)
        if key is not None and key.startswith(root + "["):
            return key == variable or variable.startswith(key + "[")
    if isinstance(node, ast.Name) and node.id == root:
        return True
    return any(_exposes_key(child, root, variable) for child in ast.iter_child_nodes(node))


def _updated_key(stmt, variable) -> str | None:
    # reads direct local dict updates, keyword values must be plain names or literals
    if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
        return None
    call = stmt.value
    if call.args or not isinstance(call.func, ast.Attribute) or call.func.attr != "update":
        return None
    receiver = call.func.value
    if not isinstance(receiver, ast.Name) or any(
        kw.arg is None or not isinstance(kw.value, (ast.Name, ast.Constant)) for kw in call.keywords
    ):
        return None
    for kw in call.keywords:
        if variable == f"{receiver.id}[{kw.arg!r}]" and isinstance(kw.value, ast.Constant):
            return kw.value.value if isinstance(kw.value.value, str) else None
    return None


def _exits(body, raises=True) -> bool:
    # follows simple exits, allowing a context manager to suppress a raise but never a return
    for stmt in body:
        if isinstance(stmt, EXITS):
            return raises or not isinstance(stmt, ast.Raise)
        if isinstance(stmt, CONTEXTS) and _exits(stmt.body, raises=False):
            return True
        if isinstance(stmt, ast.If) and stmt.orelse and _exits(stmt.body, raises) and _exits(stmt.orelse, raises):
            return True
    return False


def _conditional(stmt, trigger, owner, path, states, transitions) -> None:
    # adds transitions from direct if/elif checks, leaving nested checks out
    while True:
        match, condition = _branch_guard(stmt.test)
        if match:
            _transition(match, stmt.body, trigger, owner, path, states, transitions, condition=condition)
        if len(stmt.orelse) != 1 or not isinstance(stmt.orelse[0], ast.If):
            return
        stmt = stmt.orelse[0]


def _branch_guard(expr):
    # reads a state equality with at most one additional named condition
    if not isinstance(expr, ast.BoolOp):
        return _guard(expr), None
    if not isinstance(expr.op, ast.And) or len(expr.values) != 2:
        return None, None
    comparison, condition = expr.values
    if isinstance(comparison, ast.Name):
        comparison, condition = condition, comparison
    if isinstance(condition, ast.Name):
        return _guard(comparison), condition.id
    return None, None


def _transition(match, body, trigger, owner, path, states, transitions, *, condition=None) -> None:
    # reads the first write in an equality branch, preserving the existing branch rule
    variable, before = match
    after = _destination(body, variable)
    if after is not None:
        _record(variable, before, after, trigger, owner, path, states, transitions, condition=condition)


def _record(variable, before, after, trigger, owner, path, states, transitions, *, guard=None, condition=None,
            machine=None) -> None:
    # records one transition, equivalent paths share the same edge
    if machine is None:
        machine = owner if variable.startswith(("self.", "self[")) else trigger
    if machine is None:
        return
    source = _state(states, path, machine, variable, before)
    target = _state(states, path, machine, variable, after)
    key = _identity("transition", path, trigger, source, target)
    plain_guard = f"{variable} == {before!r}"
    edge = {
        "file": path,
        "guard": guard if guard is not None else plain_guard,
        "id": key,
        "kind": "transition",
        "source": source,
        "target": target,
        "trigger": trigger,
    }
    if condition is not None:
        previous = transitions.get(key, {})
        # keeps a plain equality, which already covers the additional condition
        if previous.get("guard") == plain_guard and "conditions" not in previous:
            return
        edge["conditions"] = {condition, *previous.get("conditions", ())}
    transitions[key] = edge


def _guard(expr, negate=False):
    # Reads a single comparison between a variable and a literal state.
    if negate and isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        return _guard(expr.operand)
    if not isinstance(expr, ast.Compare) or len(expr.ops) != 1:
        return None
    if not isinstance(expr.ops[0], ast.NotEq if negate else ast.Eq):
        return None
    left, right = expr.left, expr.comparators[0]
    for variable, value in ((left, right), (right, left)):
        name = _variable(variable)
        if name and isinstance(value, ast.Constant) and isinstance(value.value, (str, bool)):
            return name, value.value
    return None


def _variable(expr) -> str | None:
    # names a local, direct self attribute or literal dictionary key, without resolving aliases
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name):
        if expr.value.id == "self":
            return f"self.{expr.attr}"
        if getattr(expr, "javascript_member", False):
            return f"{expr.value.id}[{expr.attr!r}]"
    if isinstance(expr, ast.Subscript) and isinstance(expr.slice, ast.Constant):
        base = _variable(expr.value)
        key = expr.slice.value
        if base and isinstance(key, str):
            return f"{base}[{key!r}]"
    return None


def _destination(body, variable) -> str | bool | None:
    # Reads a literal destination for the equality and exit-guard rules.
    value = _destination_value(body, variable)
    return value.value if isinstance(value, ast.Constant) and isinstance(value.value, (str, bool)) else None


def _destination_value(body, variable):
    # finds the first direct write to the checked variable, stopping at an unknown effect
    for stmt in body:
        if isinstance(stmt, CONTEXTS):
            return _destination_value(stmt.body, variable)
        target, value = _assignment(stmt)
        if value is not None and _variable(target) == variable:
            return value
        if not _observational(stmt, variable):
            return None
    return None


def _assignment(stmt):
    # reads simple writes and annotated writes
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        return stmt.targets[0], stmt.value
    if isinstance(stmt, ast.AnnAssign):
        return stmt.target, stmt.value
    return None, None


def _observational(stmt, variable) -> bool:
    # permits inert statements and unrelated local literal writes, stopping at a rebind
    if isinstance(stmt, ast.Pass) or (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)):
        return True
    if isinstance(stmt, ast.AnnAssign) and stmt.value is None:
        return True
    if _logging(stmt):
        return True
    target, value = _assignment(stmt)
    return (
        isinstance(target, ast.Name) and isinstance(value, ast.Constant) and target.id != variable
        and not variable.startswith((target.id + "[", target.id + "."))
    )


def _logging(stmt) -> bool:
    # permits recognizable logging statements, but not calls or assignments hidden in their args
    if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
        return False
    call = stmt.value
    if isinstance(call.func, ast.Name):
        known = call.func.id in ("print", "log")
    elif isinstance(call.func, ast.Attribute):
        known = call.func.attr in LOG_METHODS and ast.unparse(call.func.value) in (
            "logging", "logger", "log", "self.logger", "self.log",
        )
    else:
        return False
    if not known:
        return False
    effects = (ast.Call, ast.NamedExpr, ast.Await, ast.Yield, ast.YieldFrom)
    args = [*call.args, *(keyword.value for keyword in call.keywords)]
    return not any(isinstance(node, effects) for arg in args for node in ast.walk(arg))


def _identity(kind, *parts) -> str:
    # joins identity parts as a JSON array, so punctuation inside a state cannot cause an id clash;
    # ids contain no line numbers, and function names follow the structural model
    return kind + ":" + json.dumps(parts, ensure_ascii=False, separators=(",", ":"))


def _state(states, path, machine, variable, value) -> str:
    # adds one state, keyed by id so transitions in the same machine share it; states without
    # a recognized transition are left out
    key = _identity("state", path, machine, variable, value)
    states[key] = {
        "file": path,
        "id": key,
        "kind": "state",
        "machine": machine,
        "value": value,
        "variable": variable,
    }
    return key

