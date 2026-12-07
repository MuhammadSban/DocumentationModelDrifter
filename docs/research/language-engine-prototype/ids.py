# gives the definitions of one file their ids under the duplicate-id fix proposed in 04-one-template.md
# (open question O1), so duplicates.py can count the ids that still collide; a measurement, not the engine's rule

from __future__ import annotations

import collections

# names the languages whose query file captures @param.type, where one name may be defined with several signatures
TYPED = {"typescript", "scala"}
# names the languages where a later definition replaces an earlier one at runtime (04 names Ruby)
KEEP_LAST = {"ruby"}

# names the options measured for what the three rules do not reach
COMPANION = ("keep-last", "marker", "merge")
INIT = ("keep-last", "counter", "drop")


def resolve(
    language: str, definitions: list[dict], companion: str | None = None, init: str | None = None
) -> list[tuple[str, dict]]:
    # returns the elements of one file as (id, definition) in source order, from the detailed facts of
    # engine.extract; a definition inside a function body is no element. companion and init each pick one
    # option for a Scala class beside its companion object and for several func init() of one Go file
    children: dict[int | None, list[tuple[int, dict]]] = collections.defaultdict(list)
    for index, definition in enumerate(definitions):
        if not definition["in_function"]:
            children[definition["parent"]].append((index, definition))
    out: list[tuple[str, dict]] = []
    _place("", children[None], (language, companion, init), children, out)
    return sorted(out, key=lambda item: item[1]["node"].start_byte)


def _place(prefix: str, members: list, rules: tuple, children: dict, out: list) -> None:
    # names the definitions of one scope, then the definitions inside each; an entry is a label, the
    # definition that carries it and every definition whose inside it holds
    language, companion, init = rules
    entries = [[_label(language, definition), definition, [index]] for index, definition in members]
    if language in TYPED:
        # rule 1: a name defined more than once in its scope gets its parameter types
        counts = collections.Counter(label for label, d, _ in entries if d["kind"] != "class")
        for entry in entries:
            if entry[1]["kind"] != "class" and counts[entry[0]] > 1:
                entry[0] += "(" + ",".join(_squash(text) for text in entry[1]["types"]) + ")"
    if language == "scala" and companion:
        entries = _companions(entries, companion)
    if language == "go" and init:
        entries = _inits(entries, init)
    if language in KEEP_LAST:
        # rule 2: of several definitions with one name, the last is the element
        entries = list({label: entry for entry in entries for label in [entry[0]]}.values())
    for label, definition, inside in entries:
        out.append((prefix + label, definition))
        _place(prefix + label + ".", [m for index in inside for m in children[index]], rules, children, out)


def _label(language: str, definition: dict) -> str:
    # names a definition inside its scope: its own name, after its owner when it is written outside its
    # type, and after its trait when it sits in a Rust impl of one (rule 3)
    own = definition["own"]
    if definition["trait"]:
        own = f"{_squash(definition['trait'])}::{own}"
    return f"{definition['owner']}.{own}" if definition["owner"] else own


def _companions(entries: list, option: str) -> list:
    # applies one option to each class or trait that shares its name with an object
    by_label = collections.defaultdict(list)
    for entry in entries:
        if entry[1]["kind"] == "class":
            by_label[entry[0]].append(entry)
    dropped = []
    for group in by_label.values():
        objects = [entry for entry in group if entry[1]["node"].type == "object_definition"]
        if not objects or len(objects) == len(group):
            continue
        if option == "marker":
            # names the object as the JVM does
            for entry in objects:
                entry[0] += "$"
        elif option == "merge":
            # keeps the first as the one element, holding what is inside all of them
            for entry in group[1:]:
                group[0][2] += entry[2]
                dropped.append(id(entry))
        else:
            dropped += [id(entry) for entry in group[:-1]]
    return [entry for entry in entries if id(entry) not in dropped]


def _inits(entries: list, option: str) -> list:
    # applies one option to the functions named init of one Go file
    inits = [entry for entry in entries if entry[0] == "init" and entry[1]["kind"] == "function"]
    if option == "drop":
        return [entry for entry in entries if entry not in inits]
    if option == "counter":
        for number, entry in enumerate(inits[1:], 2):
            entry[0] = f"init#{number}"
        return entries
    return [entry for entry in entries if entry not in inits[:-1]]


def _squash(text: str) -> str:
    # writes a type without white space
    return "".join(text.split())
