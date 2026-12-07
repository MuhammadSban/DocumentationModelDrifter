# counts, for each cloned repository, the ids that two or more definitions of one file share (open question O1),
# and gives each such id a cause, decided by the syntax around its definitions; then counts what the proposed fix
# of ids.py leaves, and what each option leaves for a Scala companion object and for several Go inits; all
# counted on the files M1 keeps

from __future__ import annotations

import collections
import sys
from pathlib import Path

import clone_repos
import engine
import ids
import m1

# names the causes in the order of the table's columns
CAUSES = (
    "overload", "constructor", "trait", "class_instance", "getter_setter", "companion", "init",
    "conditional", "container", "impl_blocks", "parent", "reopened", "redefinition", "other",
)  # fmt: skip

# names the query file of the TypeScript test: a method signature is read only inside an interface
NARROW = Path(__file__).resolve().parent / "queries" / "typescript-interfaces.scm"

# names the languages where one name may be defined twice with different parameters
OVERLOADING = {"typescript", "scala"}
# names the syntax nodes that are one branch of a condition, in any of the seven grammars
BRANCHES = {
    "if_statement", "else_clause", "else_if_clause", "else_statement", "elseif_statement",
    "if", "unless", "then", "else", "elsif", "when",
}  # fmt: skip


def groups(definitions: list[dict]) -> dict[str, list[dict]]:
    # returns the duplicate ids of one file: each name that two or more definitions outside a function body share
    found: dict[str, list[dict]] = {}
    for definition in definitions:
        if not definition["in_function"]:
            found.setdefault(definition["name"], []).append(definition)
    return {name: group for name, group in found.items() if len(group) > 1}


def cause(language: str, group: list[dict]) -> str:
    # says why the definitions of one group share an id, by the first rule that fits
    nodes = [definition["node"] for definition in group]
    kinds = {"class" if definition["kind"] == "class" else "function" for definition in group}
    if len(kinds) > 1:
        return "other"
    if len({definition["parent"] for definition in group}) > 1:
        # sits in two enclosing definitions that share an id themselves
        return "parent"
    types = {node.type for node in nodes}
    functions = kinds == {"function"}
    if functions and language == "go" and group[0]["name"] == "init":
        return "init"
    if not functions and "object_definition" in types and len(types) > 1:
        return "companion"
    if functions and len({_trait(node) for node in nodes}) > 1:
        return "trait"
    if functions and len({_of_the_class(node) for node in nodes}) > 1:
        return "class_instance"
    if functions and {"get", "set"} <= {child.type for node in nodes for child in node.children}:
        return "getter_setter"
    if len({_branch(node) for node in nodes}) > 1:
        return "conditional"
    if len({node.parent.start_byte for node in nodes}) > 1:
        # sits in two blocks, so something the query file does not read stands between them and their scope
        in_impl = all(node.parent.parent is not None and node.parent.parent.type == "impl_item" for node in nodes)
        return "impl_blocks" if in_impl else "container"
    if functions and language in OVERLOADING:
        if group[0]["own"] == "constructor":
            return "constructor"
        signatures = {_parameters(node) for node in nodes}
        if len(signatures) > 1 or any(node.type.endswith("_signature") for node in nodes):
            return "overload"
    if not functions and language == "ruby":
        return "reopened"
    return "redefinition"


def _trait(node) -> str | None:
    # reads the trait of the Rust impl a method sits in, with its type arguments; None outside one
    block = node.parent.parent if node.parent is not None else None
    if block is None or block.type != "impl_item":
        return None
    trait = block.child_by_field_name("trait")
    return "".join(trait.text.decode().split()) if trait is not None else None


def _of_the_class(node) -> bool:
    # says whether a method belongs to the class itself: Ruby's def self.x and class << self, TypeScript's static
    if node.type == "singleton_method" or any(child.type == "static" for child in node.children):
        return True
    return any(ancestor.type == "singleton_class" for ancestor in _ancestors(node))


def _branch(node) -> tuple | None:
    # names the branch of a condition a definition sits in: the nearest Rust #[cfg] attribute on it or
    # around it, or the nearest if or else around it; None when there is none
    for at in (node, *_ancestors(node)):
        before = at.prev_named_sibling
        while before is not None and before.type in ("attribute_item", "line_comment", "block_comment"):
            if before.type == "attribute_item" and b"cfg" in before.text:
                return ("cfg", b"".join(before.text.split()))
            before = before.prev_named_sibling
    for ancestor in _ancestors(node):
        if ancestor.type in BRANCHES:
            return (ancestor.type, ancestor.start_byte)
    return None


def _ancestors(node):
    # yields the nodes around a node, innermost first
    node = node.parent
    while node is not None:
        yield node
        node = node.parent


def _parameters(node) -> str:
    # reads a definition's parameter lists as written, without white space
    lists = node.children_by_field_name("parameters")
    return "".join(b"".join(child.text.split()).decode("utf-8", "replace") for child in lists)


def read(repository: clone_repos.Repository, query=None):
    # yields the path, the language and the detailed definitions of each file M1 keeps in one repository
    for row in repository.rows(query):
        for path, source in engine.read_commit(repository.path, repository.commit, row.extensions).items():
            if not m1.excluded(path):
                yield path, repository.language, engine.extract(row, source, detail=True)["definitions"]


def left(language: str, definitions: list[dict], **options) -> tuple[collections.Counter, int]:
    # applies the proposed fix to one file, with the options given, and returns the ids that still collide,
    # counted per cause, and the number of elements
    found: dict[str, list[dict]] = {}
    elements = ids.resolve(language, definitions, **options)
    for element_id, definition in elements:
        found.setdefault(element_id, []).append(definition)
    return collections.Counter(cause(language, group) for group in found.values() if len(group) > 1), len(elements)


def unread_by_the_narrow_query(definitions: list[dict]) -> tuple[int, int]:
    # counts what the narrow query no longer reads in one file: the method signatures outside an interface,
    # and those among them whose name has no method with a body, so the method is lost and not only an overload
    by_name: dict[str, list] = {}
    for definition in definitions:
        if not definition["in_function"]:
            by_name.setdefault(definition["name"], []).append(definition["node"])
    unread = lost = 0
    for nodes in by_name.values():
        outside = [n for n in nodes if n.type == "method_signature" and n.parent.type != "interface_body"]
        unread += len(outside)
        if not any(node.type == "method_definition" for node in nodes):
            lost += len(outside)
    return unread, lost


def typescript() -> int:
    # prints the TypeScript test: the duplicate ids with a method signature read everywhere and only in an interface
    print("the TypeScript test: duplicate ids without the fix, per cause, by query file")
    print("repository query elements duplicate_ids", *CAUSES, "signatures_unread methods_lost")
    for repository in clone_repos.repositories():
        if repository.language != "typescript":
            continue
        for query in (None, NARROW):
            elements = unread = lost = 0
            counts: collections.Counter = collections.Counter()
            for _, language, definitions in read(repository, query):
                elements += sum(not definition["in_function"] for definition in definitions)
                counts.update(cause(language, group) for group in groups(definitions).values())
                if query is None:
                    signatures, methods = unread_by_the_narrow_query(definitions)
                    unread += signatures
                    lost += methods
            name = query.name if query else "typescript.scm"
            tail = (unread, lost) if query is None else ("-", "-")
            print(repository.name, name, elements, sum(counts.values()), *(counts[n] for n in CAUSES), *tail)
    return 0


def main() -> int:
    if sys.argv[1:] == ["--typescript"]:
        return typescript()
    before, after, choices = [], [], []
    for repository in clone_repos.repositories():
        files = with_duplicates = elements = kept = 0
        counts: collections.Counter = collections.Counter()
        still: collections.Counter = collections.Counter()
        options = {"scala": [("companion", o) for o in ids.COMPANION], "go": [("init", o) for o in ids.INIT]}
        measured = {option: [0, 0] for option in options.get(repository.language, [])}
        for _, language, definitions in read(repository):
            found = groups(definitions)
            files += 1
            with_duplicates += bool(found)
            elements += sum(not definition["in_function"] for definition in definitions)
            counts.update(cause(language, group) for group in found.values())
            causes, count = left(language, definitions)
            still.update(causes)
            kept += count
            for (name, option), totals in measured.items():
                causes, count = left(language, definitions, **{name: option})
                totals[0] += sum(causes.values())
                totals[1] += count
        total = sum(counts.values())
        before.append((repository.name, files, with_duplicates, total, *(counts[name] for name in CAUSES)))
        after.append((repository.name, elements, total, sum(still.values()), *(still[n] for n in CAUSES), elements - kept))
        for (name, option), (ids_left, count) in measured.items():
            choices.append((repository.name, f"{name}={option}", ids_left, count, elements - count))
        if measured:
            choices.append((repository.name, "the-fix-alone", sum(still.values()), kept, elements - kept))

    print("duplicate ids, per cause")
    print("repository files files_with_duplicates duplicate_ids", *CAUSES)
    for row in before:
        print(*row)
    print()
    print("duplicate ids left after the proposed fix, per cause, and the elements keep-last drops")
    print("repository elements duplicate_ids left_after_fix", *CAUSES, "dropped_by_keep_last")
    for row in after:
        print(*row)
    print()
    print("options for a Scala class beside its companion object and for several func init() of one Go file")
    print("repository option duplicate_ids_left elements elements_dropped")
    for row in sorted(choices):
        print(*row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
