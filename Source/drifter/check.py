# runs one drifter check at a commit and returns the spec's four-field answer (REQ-02):
# regenerate the structural and behavioral models from the code and compare them with the
# committed /models by element id, and judge every non-merge commit between base and head
# against the ownership rules. Read-only: nothing here writes to the repository.
#
#   drifter check               # check HEAD of the checkout in the current folder
#   drifter check SHA --base X  # check a commit against a given base
#
# Ownership is checked, never regenerated and diffed: history grows with the push being checked
# (spec 3.2). `drifter init` proposes the first ownership.json, a person corrects it, and from
# then on each push is judged against it.

from __future__ import annotations

import json
import subprocess
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any, Callable, Protocol

from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from jsonschema.exceptions import best_match  # type: ignore[import-untyped]

from models.common import JAVASCRIPT_EXTENSIONS, ParseFailed, glob, write_model
from models.behavioral_model import generate_behavioral
from models.extraction import Facts, ParsedFile, assemble, extract_file
from models.ownership_model import CommitRecord, PathTouch, propose_ownership
from models.structural_model import FULL, KEPT_KINDS, generate_structural

# names the four files /models must hold, as the contract's ModelsFixture requires
MODEL_FILES = ("behavioral.json", "ownership.json", "scope.json", "structural.json")

# defaults drifter init writes into scope.json (spec 3.2). No verbosity key: an absent one means
# FULL, so init's bytes are what they were before the level existed, and only a repository that
# asks for another level carries it (docs/closed/E02-model-parameters/EPIC.md, step 4)
DEFAULT_SCOPE = {"exclude": ["tests/**"], "include": ["**/*.py"]}
SOURCE_EXCLUDE_FOLDERS = ("test", "tests", "spec", "fixtures", "examples", "testdata", "vendor", "deps", "third_party")


def _source_excludes(extension: str, *extra: str) -> list[str]:
    return [
        *(f"**/{folder}/**/*.{extension}" for folder in SOURCE_EXCLUDE_FOLDERS),
        *extra,
        f"**/*.spec.{extension}", f"**/*.spec.*.{extension}",
        f"**/*.test.{extension}", f"**/*.test.*.{extension}",
    ]


GO_EXCLUDE = _source_excludes("go", "**/*_test.go")
PHP_EXCLUDE = _source_excludes("php")
RUBY_EXCLUDE = _source_excludes("rb", "**/*_spec.rb", "**/*_test.rb")
LUA_EXCLUDE = _source_excludes("lua")

# caps one in-scope file, over this there is no verdict (spec 5.2)
MAX_FILE_BYTES = 1024 * 1024

# reads history for the ownership check, NUL-separated so no path comes back quoted
LOG_ARGS = ("log", "-z", "--topo-order", "--name-status", "-M", "--format=%x01%H%x1f%ae%x1f%P")

# names the regular file modes a check reads; symlinks and submodules are left out
REGULAR = {"100644", "100755"}

# maps git's status letters to the ownership model's change types
LETTERS = {"A": "ADDED", "M": "MODIFIED", "D": "DELETED", "R": "RENAMED", "C": "COPIED", "T": "TYPE_CHANGED"}


class DriftError(Exception):
    # carries one drift_error code from the contract, which the route reports without a verdict
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    def body(self) -> dict:
        # renders the contract's DriftError object
        return {"code": self.code, "message": self.message}


# holds the hosted check's deadline as a time.monotonic() value, set by the service for as long as it
# holds a slot; None, the default, means no deadline, so the CLI runs as it always has (spec 7.3)
DEADLINE: ContextVar[float | None] = ContextVar("DEADLINE", default=None)


class DeadlinePassed(Exception):
    # stops a check past its deadline. Not a DriftError, which the service would save as a 200 with
    # no verdict; the service words it, since only it knows the deadline's length
    pass


def stop_at_deadline() -> None:
    # raises DeadlinePassed when a deadline is set and has passed. Checked between units of CPU work,
    # each file parsed and each generator call: one that has started runs to its end (E23, a stated limit)
    deadline = DEADLINE.get()
    if deadline is not None and time.monotonic() >= deadline:
        raise DeadlinePassed()


class Reader(Protocol):
    # reads a repository at its head and, for the rules at the base, at any other commit;
    # LocalReader reads a checkout, the connector's Comparison a fresh blobless clone, so every
    # entry point gathers its Sources the same way
    head: str
    base: str | None  # the full sha of the base, None for a root commit

    def tree(self, commit: str | None = None) -> dict[str, str]:
        # maps every regular file at the commit, the head by default, to its blob
        ...

    def sizes(self, paths: list[str], commit: str | None = None) -> dict[str, int]:
        # returns each path's size in bytes at the commit, the head by default, from git, without its bytes
        ...

    def read(self, paths: list[str], commit: str | None = None) -> dict[str, bytes]:
        # returns each path's bytes at the commit, the head by default
        ...

    def log(self) -> str:
        # returns the commits base..head as one LOG_ARGS log, newest first
        ...


# names the rule files a push is judged by as they were at the base, before the push: the
# ownership rules (W0-7, S1) and the scope, judged per key (W0-7, D8.2 and D8.3; E21)
BASE_FILES = ("ownership.json", "scope.json")

# names the admin rule's pattern: the owners of the first rule with exactly this pattern, at the
# base, are the rules admins, who may make any change to the rule list (OWN-4, OWN-6)
ADMIN_PATTERN = "models/ownership.json"


@dataclass(frozen=True)
class Sources:
    # everything one check reads at one commit, gathered before any model is built
    files: dict[str, str]  # in-scope path -> text at the commit
    models: dict[str, dict]  # the committed /models, parsed
    commits: list[CommitRecord]  # the commits between base and head, newest first
    base_models: dict[str, dict]  # each of BASE_FILES at the base, or the head's where the base has none
    # the files in scope at the base or at the head, read only when the base's and the head's include
    # or exclude differ, so a narrowed scope cannot hide drift in the same push (W0-7, D8.2 = a)
    wide_files: dict[str, str] | None = None
    # structural.json at the base, read only when the push lowers the level, so a lowered level
    # cannot hide drift in the same push (W0-7, D8.2 = a; E21-a)
    base_structural: dict | None = None
    # Caches the extraction, source equality depends on text.
    facts: Facts | None = field(default=None, compare=False, repr=False)
    wide_facts: Facts | None = field(default=None, compare=False, repr=False)


# ------------------------------------------------------------------------------- the pure check


def answer(sources: Sources) -> dict:
    # returns the contract's four-field answer. aligned is true only when all three lists are
    # empty, at every volatility level, as the contract says (VOL-1). The lists hold every
    # difference found; how many of them a repository accepts is within_tolerance's call, not this
    structural = model_differences("structural", sources)
    behavioral = model_differences("behavioral", sources)
    ownership = sorted(
        check_ownership(sources.base_models["ownership.json"], sources.commits)
        + check_rules(sources.base_models["ownership.json"], sources.models["ownership.json"], sources.commits),
        key=lambda v: (v["commit"], v["path"]),
    )
    return {
        "aligned": not (structural or behavioral or ownership),
        "behavioral": behavioral,
        "ownership": ownership,
        "structural": structural,
    }


# maps each regenerated model to its generator (model-seam.md). Callable[..., dict] rather than one
# signature: structural takes a verbosity level and behavioral does not, so call through
# generate_one instead of calling an entry directly.
GENERATORS: dict[str, Callable[..., dict]] = {
    "behavioral": generate_behavioral,
    "structural": generate_structural,
}


# the generation parameters scope.json may hold: a key, its default, and the values it allows.
# Verbosity is the only one. A second parameter is one row here plus the generator argument it
# feeds; nothing else in this module names a parameter by name.
# how strict the check is about drift, set by scope.json's volatility key. EXACT is the default and
# is what this check has always done: one changed element is drift. A higher level lets a model
# carry a few changes before within_tolerance turns false: the differences are still reported in
# full and aligned stays false, so nothing is hidden from a reader, only within_tolerance is
# softened. Ownership is never tolerated; a violation is not drift.
EXACT, LIGHT, MODERATE, LOOSE = 1, 2, 3, 4

# the most changed elements one model may carry and stay within tolerance, so the four levels read
# as "fewer than 1, 4, 10 and 30 changed elements". MODERATE is the ten the human asked for.
# Who chose 0/3/9/29 and why is unconfirmed (PR #61, ea3b270; asked 2026-12-08). What they judge
# is ruled: within_tolerance only, aligned stays strict (VOL-1).
TOLERATED = {EXACT: 0, LIGHT: 3, MODERATE: 9, LOOSE: 29}

PARAMETERS: dict[str, tuple[object, tuple]] = {
    "verbosity": (FULL, tuple(sorted(KEPT_KINDS))),
    "volatility": (EXACT, tuple(sorted(TOLERATED))),
}


def tolerance_of(scope: dict) -> int:
    # how many changed elements a model may carry and stay within tolerance. EXACT tolerates none,
    # which is what every repository gets unless it declares otherwise.
    level = parameters_of(scope)["volatility"]
    return TOLERATED.get(level if isinstance(level, int) else EXACT, 0)


def within_tolerance(drift: dict, sources: Sources) -> bool:
    # says whether an answer's differences fit scope.json's volatility: no violation, and no model
    # past the level's tolerance. Never part of the contract's answer, only drifter check shows it
    # (VOL-1). Takes the sources so that which scope decides stays here: the stricter of the base's
    # and the head's level, so a push cannot raise the tolerance it is judged by (W0-7, D8.2 = a).
    tolerance = min(tolerance_of(sources.models["scope.json"]), tolerance_of(sources.base_models["scope.json"]))
    return not drift["ownership"] and all(len(drift[name]) <= tolerance for name in ("structural", "behavioral"))


def parameters_of(scope: dict) -> dict:
    # reads every declared parameter from a committed scope.json, each falling back to its default
    # where the file omits it or holds a value PARAMETERS does not allow. Total on purpose: the
    # check validates with _scope_rule first and never reaches a fallback, while the console's page
    # reads a scope nothing has validated and must draw something rather than fail.
    return {key: _parameter(scope, key) for key in PARAMETERS}


def _parameter(scope: dict, key: str) -> object:
    # one parameter's value, or its default where the file's value is not one this build allows
    default, allowed = PARAMETERS[key]
    value = scope.get(key, default)
    return value if _allowed(value, allowed) else default


def _allowed(value: object, allowed: tuple) -> bool:
    # a bool is an int in Python, so True would otherwise pass as the level 1 it equals
    return not isinstance(value, bool) and isinstance(value, type(allowed[0])) and value in allowed


def verbosity_of(scope: dict) -> int:
    # how much of the code the structural model describes, from the committed scope
    level = parameters_of(scope)["verbosity"]
    return level if isinstance(level, int) else FULL


def generate_one(name: str, files: dict[str, str] | Facts, verbosity: int = FULL) -> dict:
    # runs one model's generator at the given level. Only structural has a ladder: behavioral keeps
    # every element at every level while N2 is unruled, so it is called with the files alone. This
    # is the one place that knows which generator takes a level; the three generation sites
    # (_regenerate, model_differences and the page's snapshot) all call through here, so the
    # deadline is checked here, and never inside a generator, which reads no clock (spec 7.1).
    stop_at_deadline()
    generate = GENERATORS[name]
    return generate(files, verbosity) if name == "structural" else generate(files)




def model_differences(name: str, sources: Sources) -> list[dict]:
    # regenerates one model and sets it against the committed one by element id
    try:
        # the level the commit itself declares, so the fresh model and the committed one are at the
        # same level and a level the repository lowered is not read as every element disappearing
        level = verbosity_of(sources.models["scope.json"])
        files = sources.facts if sources.facts is not None else sources.files
        wide = sources.wide_facts if sources.wide_facts is not None else sources.wide_files
        found = differences(generate_one(name, files, level), sources.models[f"{name}.json"])
        if wide is not None:
            # the code under the wider scope too, against the same models; the head's own scope
            # above still catches a scope narrowed without regenerating (E21-d)
            found += differences(generate_one(name, wide, level), sources.models[f"{name}.json"])
        if name == "structural" and sources.base_structural is not None:
            # the code at the base's higher level against the base's model; the head's level above
            # still catches a level lowered without regenerating (E21-c)
            base_level = verbosity_of(sources.base_models["scope.json"])
            found += differences(generate_one(name, files if wide is None else wide, base_level), sources.base_structural)
    except ParseFailed as exc:
        raise DriftError(exc.code, str(exc)) from None
    return merged(found)


def merged(found: list[dict]) -> list[dict]:
    # joins the differences of two comparisons: an identical one kept once, sorted by id, then
    # change, file and kind, so the answer stays byte-identical run to run (INV-1)
    unique = {(d["id"], d["change"], d["file"], d["kind"]): d for d in found}
    return [unique[key] for key in sorted(unique)]


def differences(fresh: dict, committed: dict) -> list[dict]:
    # reports from the code's side: ADDED is in the code but not the model, REMOVED is in the
    # model but not the code, MODIFIED is one id in both with different attributes
    fresh_by_id = _elements(fresh)
    committed_by_id = _elements(committed)
    found = []
    for element_id in sorted(set(fresh_by_id) | set(committed_by_id)):
        in_code, in_model = fresh_by_id.get(element_id), committed_by_id.get(element_id)
        if in_model is None:
            found.append(_difference("ADDED", fresh_by_id[element_id]))
        elif in_code is None:
            found.append(_difference("REMOVED", in_model))
        elif in_code != in_model:
            found.append(_difference("MODIFIED", in_code))
    return found


def _elements(model: dict) -> dict[str, dict]:
    # indexes every element of every top-level list by id; a value that is not a list, such as
    # schema_version, is not an element (model-seam.md)
    return {e["id"]: e for value in model.values() if isinstance(value, list) for e in value}


def _difference(change: str, element: dict) -> dict:
    # renders the contract's ModelDifference, whose keys are fixed
    return {"change": change, "file": element["file"], "id": element["id"], "kind": element["kind"]}


def in_scope(paths: list[str], scope: dict) -> list[str]:
    # keeps the paths scope.json includes and does not exclude, matched with the one glob that
    # mapping-v1.1.yaml also uses, so a pattern means the same everywhere (phase4.md Q3)
    include = scope.get("include", DEFAULT_SCOPE["include"])
    exclude = scope.get("exclude", DEFAULT_SCOPE["exclude"])
    kept = [p for p in paths if any(_matches(p, pattern) for pattern in include)]
    return sorted(p for p in kept if not any(_matches(p, pattern) for pattern in exclude))


def _matches(path: str, pattern: str) -> bool:
    # matches one scope pattern against a repo-relative path
    return glob(pattern).match(path) is not None


def default_scope(paths) -> dict:
    # Enables additional languages for new scopes, preserving the Python defaults.
    paths = list(paths)
    include, exclude = list(DEFAULT_SCOPE["include"]), list(DEFAULT_SCOPE["exclude"])
    javascript = [f"**/*{ext}" for ext in JAVASCRIPT_EXTENSIONS]
    vendored = ["**/node_modules/**", "**/vendor/**", "**/third_party/**"]
    if in_scope(paths, {"include": javascript, "exclude": [*exclude, *vendored]}):
        include.extend(javascript)
        exclude.extend(vendored)
    if in_scope(paths, {"include": ["**/*.go"], "exclude": GO_EXCLUDE}):
        include.append("**/*.go")
        exclude.extend(GO_EXCLUDE)
    if in_scope(paths, {"include": ["**/*.php"], "exclude": PHP_EXCLUDE}):
        include.append("**/*.php")
        exclude.extend(PHP_EXCLUDE)
    if in_scope(paths, {"include": ["**/*.rb"], "exclude": RUBY_EXCLUDE}):
        include.append("**/*.rb")
        exclude.extend(RUBY_EXCLUDE)
    if in_scope(paths, {"include": ["**/*.lua"], "exclude": LUA_EXCLUDE}):
        include.append("**/*.lua")
        exclude.extend(LUA_EXCLUDE)
    return {"include": include, "exclude": exclude}


# ------------------------------------------------------------- the ownership check, per push


def check_ownership(rules: dict, commits: list[CommitRecord]) -> list[dict]:
    # judges every non-merge commit: each file it changes must have its git author among the
    # owners of the first rule matching that path. A path no rule matches is open to anyone.
    # ownership.json itself is check_rules' to judge, never an ordinary path here.
    # Returns the contract's OwnershipViolation objects, sorted by commit then path.
    patterns = [
        (rule["pattern"], tuple(owner.lower() for owner in rule["owners"])) for rule in rules.get("rules", ())
    ]
    violations: list[dict] = []
    for commit in commits:
        if len(commit.parents) > 1:
            # a merge is never judged, it carries no change of its own (spec 3.2)
            continue
        for path in _changed(commit):
            if path == ADMIN_PATTERN:
                continue
            owners = _match(path, patterns)
            author = commit.author_email.lower()
            if owners is not None and author not in owners:
                violations.append({
                    "author": author,
                    "change": "VIOLATION",
                    "commit": commit.sha,
                    "owners": sorted(owners),
                    "path": path,
                })
    return sorted(violations, key=lambda v: (v["commit"], v["path"]))


def check_rules(base: dict, head: dict, commits: list[CommitRecord]) -> list[dict]:
    # judges a change to ownership.json between base and head by who may make it, per range: each
    # author of a non-merge commit that touches the file must be allowed every change, or, when no
    # such commit exists, each merge commit's author (a change made only in a merge). Returns the
    # contract's OwnershipViolation objects on the path ownership.json.
    allowed = _who_may(base.get("rules", []), head.get("rules", []))
    if allowed is None:
        return []
    touching = [c for c in commits if len(c.parents) <= 1 and ADMIN_PATTERN in _changed(c)]
    judged = touching or [c for c in commits if len(c.parents) > 1]
    return [
        {"author": c.author_email.lower(), "change": "VIOLATION", "commit": c.sha, "owners": sorted(allowed),
         "path": ADMIN_PATTERN}
        for c in judged
        if c.author_email.lower() not in allowed
    ]


def _who_may(old: list[dict], new: list[dict]) -> set[str] | None:
    # returns who may make every change from old to new, None when anyone may: rules are matched by
    # position over the base's patterns. Changing a rule's owners is for that rule's owners at the
    # base, a rule added after all the others is for anyone, and anything else is for the rules admins.
    admins = next((_owners(rule) for rule in old if rule["pattern"] == ADMIN_PATTERN), set())
    if [rule["pattern"] for rule in new[:len(old)]] != [rule["pattern"] for rule in old]:
        return admins
    changed = [_owners(o) for o, n in zip(old, new) if _owners(o) != _owners(n)]
    if not changed:
        return None
    return set.intersection(*changed) | admins


def _owners(rule: dict) -> set[str]:
    # reads one rule's owners as a set of lowercase emails
    return {owner.lower() for owner in rule["owners"]}


def _changed(commit: CommitRecord) -> list[str]:
    # lists the paths one commit changes, each once and in path order; a rename counts under its
    # old path, so the owners travel with the file (spec 3.2)
    return sorted({touch.old_path if touch.change_type == "RENAMED" and touch.old_path else touch.path for touch in commit.paths})


def _match(path: str, patterns: list[tuple[str, tuple[str, ...]]]) -> tuple[str, ...] | None:
    # returns the owners of the first rule matching path, None where no rule does; patterns use
    # the mapping-v1.1.yaml glob (spec 3.2)
    for pattern, owners in patterns:
        if glob(pattern).match(path):
            return owners
    return None


# ------------------------------------------------------------- reading one commit, locally or not


def local_sources(repo: Path, head: str = "HEAD", base: str | None = None) -> Sources:
    # reads one commit of a local checkout
    return read_sources(LocalReader(repo, head, base))


def read_sources(reader: Reader) -> Sources:
    # reads the three things one check needs: the committed /models at the commit, the in-scope
    # files, and the commits the ownership check judges. All four no-verdict codes are raised
    # here, before any generator runs (phase4.md Q2).
    tree = reader.tree()
    missing = [name for name in MODEL_FILES if f"models/{name}" not in tree]
    if missing:
        raise DriftError("MODELS_NOT_FOUND", f"models/{missing[0]} is missing at {reader.head}")
    committed = reader.read([f"models/{name}" for name in MODEL_FILES])
    models = {name: _model(f"models/{name}", committed[f"models/{name}"]) for name in MODEL_FILES}
    for name in MODEL_FILES:
        _schema_rule(name, models[name])
    for name in ("behavioral.json", "structural.json"):
        _element_rule(f"models/{name}", models[name])
    _scope_rule(models["scope.json"])
    base_models = _base_models(reader, tree, models)
    paths = in_scope(sorted(tree), models["scope.json"])
    wide = sorted(set(paths) | set(in_scope(sorted(tree), base_models["scope.json"])))
    if _patterns(base_models["scope.json"]) == _patterns(models["scope.json"]) or wide == paths:
        files, parsed = _read_files(reader, paths)
        facts, wide_files, wide_facts = assemble(parsed), None, None
    else:
        # one read of the wider set: a file only the base's scope keeps must parse too (spec 3.2)
        wide_files, parsed = _read_files(reader, wide)
        files = {path: wide_files[path] for path in paths}
        facts = assemble({path: parsed[path] for path in paths})
        stop_at_deadline()
        wide_facts = assemble(parsed)
    return Sources(
        files=files, models=models, commits=_parse_history(reader.log()), base_models=base_models,
        wide_files=wide_files, base_structural=_base_structural(reader, tree, models, base_models),
        facts=facts, wide_facts=wide_facts,
    )


def _base_structural(reader: Reader, tree: dict[str, str], models: dict, base_models: dict) -> dict | None:
    # reads structural.json at the base when the push lowers the level, None otherwise. A base
    # without it, or with the head's own copy, uses the head's: a stated limit (E21, Scope).
    if verbosity_of(models["scope.json"]) >= verbosity_of(base_models["scope.json"]):
        return None
    path = "models/structural.json"
    blob = (reader.tree(reader.base) if reader.base else {}).get(path, tree[path])
    if blob == tree[path]:
        return models["structural.json"]
    return _base_model("structural.json", reader.read([path], reader.base)[path], reader.base)


def _patterns(scope: dict) -> tuple:
    # the include and exclude a scope declares, each falling back to the default as in_scope does
    return (scope.get("include", DEFAULT_SCOPE["include"]), scope.get("exclude", DEFAULT_SCOPE["exclude"]))


def _base_models(reader: Reader, tree: dict[str, str], models: dict[str, dict]) -> dict[str, dict]:
    # reads each of BASE_FILES as it was at the base, so a push cannot change the rules it is judged
    # by. The head's copy stands in for a root commit (OWN-2), a base without the file (G1) and a
    # file the push left as it was, which costs one tree listing and no download.
    base_tree = reader.tree(reader.base) if reader.base else {}
    head_blobs = {name: tree[f"models/{name}"] for name in BASE_FILES}
    changed = [name for name in BASE_FILES if base_tree.get(f"models/{name}", head_blobs[name]) != head_blobs[name]]
    raw = reader.read([f"models/{name}" for name in changed], reader.base) if changed else {}
    based = {name: _base_model(name, raw[f"models/{name}"], reader.base) for name in changed}
    return {name: based.get(name, models[name]) for name in BASE_FILES}


def _base_model(name: str, raw: bytes, base: str | None) -> dict:
    # parses and validates one file at the base as the head's copy is, naming the base commit
    # when it is broken: no verdict, never a quiet fall back to the head's rules (OWN-1)
    try:
        model = _model(f"models/{name}", raw)
        _schema_rule(name, model)
        if name == "scope.json":
            _scope_rule(model)
        if name == "structural.json":
            _element_rule(f"models/{name}", model)
    except DriftError as exc:
        raise DriftError(exc.code, f"models/{name} at the base {base}: {exc.message}") from None
    return model


def _read_files(reader: Reader, paths: list[str]) -> tuple[dict[str, str], dict[str, ParsedFile]]:
    # judges each file in path order by size, then encoding, then syntax, so the first bad file
    # is the one reported (phase4.md Q2). Size comes from git before any bytes are read, so the
    # first file over the limit, and every file after it, never reaches memory (T04). Parsing
    # every file here lets a generator assume each one parses (spec 3.2).
    sizes = reader.sizes(paths)
    order = sorted(paths)
    over = next((path for path in order if sizes[path] > MAX_FILE_BYTES), None)
    wanted = order[:order.index(over)] if over else order
    raw = reader.read(wanted)
    files: dict[str, str] = {}
    parsed: dict[str, ParsedFile] = {}
    for path in wanted:
        stop_at_deadline()
        source = _decode(path, raw[path])
        try:
            parsed[path] = extract_file(path, source)
        except ParseFailed as exc:
            raise DriftError(exc.code, str(exc)) from None
        files[path] = source
    stop_at_deadline()
    if over:
        raise DriftError("FILE_TOO_LARGE", f"{over} is {sizes[over]} bytes, over 1 MB")
    return files, parsed


# ------------------------------------------------------------ the first models, for drifter init


class HistoryReader(Reader, Protocol):
    # adds every commit reachable from head to a Reader, for proposing ownership
    def history(self) -> str:
        # returns every commit reachable from head as one LOG_ARGS log, newest first
        ...


def generate_models(reader: HistoryReader, verbosity: int | None = FULL, admin: str | None = None) -> dict[str, str]:
    # returns the four /models files' text at the commit, as drifter init writes them: the
    # default scope, the regenerated models and ownership proposed from all history (spec 3.2).
    # The level is set here, before the first model exists, so the first baseline is already at it.
    # It is written into scope.json only when it is not FULL, which keeps init's bytes what they
    # were for a repository that asks for no level. The parameter is keyword with a default because
    # POST /system/generate calls this with the reader alone (GitHub_Connector/analysis.py).
    # admin, given by drifter init alone, writes the admin rule first, naming that person the
    # first rules admin (OWN-5); the route has nobody to name, so its bytes stay as they were.
    tree = reader.tree()
    scope = default_scope(tree)
    if "models/scope.json" in tree:
        scope = _model("models/scope.json", reader.read(["models/scope.json"])["models/scope.json"])
        _schema_rule("scope.json", scope)
        _scope_rule(scope)
    level = verbosity_of(scope) if verbosity is None else verbosity
    _, parsed = _read_files(reader, in_scope(sorted(tree), scope))
    models = _regenerate(assemble(parsed), level)
    models["ownership.json"] = proposed_ownership(reader)
    if admin is not None:
        models["ownership.json"]["rules"].insert(0, {"owners": [admin], "pattern": ADMIN_PATTERN})
    if verbosity is not None and (verbosity != FULL or "verbosity" in scope):
        scope = {**scope, "verbosity": verbosity}
    models["scope.json"] = scope
    return {name: write_model(models[name]) for name in MODEL_FILES}


def proposed_ownership(reader: HistoryReader) -> dict:
    # proposes ownership from all of history, for a caller that wants that one model: drifter init
    # writing the first /models, or a page showing a repository that has committed none
    return propose_ownership(reader.head, _parse_history(reader.history()))


def regenerate_models(reader: Reader, verbosity: int | None = None) -> dict[str, str]:
    # returns structural.json and behavioral.json's text at the commit, as drifter update writes
    # them, and scope.json too where verbosity sets a new level. Only the committed scope.json is
    # read, so a broken model being replaced cannot block it.
    if "models/scope.json" not in reader.tree():
        raise DriftError("MODELS_NOT_FOUND", f"models/scope.json is missing at {reader.head}")
    scope = _model("models/scope.json", reader.read(["models/scope.json"])["models/scope.json"])
    _schema_rule("scope.json", scope)
    _scope_rule(scope)
    _, parsed = _read_files(reader, in_scope(sorted(reader.tree()), scope))
    # a level given here overrides the committed one and is written back beside the models, so
    # changing the level is one commit; without it the committed level decides, and scope.json is
    # left exactly as the person left it
    if verbosity is not None:
        scope = {**scope, "verbosity": verbosity}
    regenerated = _regenerate(assemble(parsed), verbosity_of(scope))
    written = {name: write_model(model) for name, model in regenerated.items()}
    if verbosity is not None:
        written["scope.json"] = write_model(scope)
    return written


def _regenerate(files: Facts, verbosity: int = FULL) -> dict[str, dict]:
    # regenerates each model in GENERATORS from in-scope files, at the given level
    return {f"{name}.json": generate_one(name, files, verbosity) for name in GENERATORS}


class LocalReader:
    # reads one commit of a local checkout with git. The base defaults to the head's first parent
    # and is excluded; for a root commit only the head itself is judged (spec 3.1).
    def __init__(self, repo: Path, head: str = "HEAD", base: str | None = None) -> None:
        self.repo = repo
        self.head = _git(repo, "rev-parse", "--verify", f"{head}^{{commit}}").strip()
        if base is None:
            parents = _git(repo, "rev-parse", f"{self.head}^@").split()
            base = parents[0] if parents else None
        else:
            # resolves a given base to its full sha, as the hosted reader does, so a message can name it
            base = _git(repo, "rev-parse", "--verify", f"{base}^{{commit}}").strip()
        self.base = base
        self._tree: dict[str, str] | None = None

    def tree(self, commit: str | None = None) -> dict[str, str]:
        # lists the whole tree at the commit, whichever folder of the checkout the command runs in;
        # only the head's listing is cached, being the one read twice
        if commit is not None and commit != self.head:
            return self._list(commit)
        if self._tree is None:
            self._tree = self._list(self.head)
        return self._tree

    def _list(self, commit: str) -> dict[str, str]:
        # maps every regular file at one commit to its blob
        tree = {}
        for entry in _git(self.repo, "ls-tree", "-r", "-z", "--full-tree", commit).split("\0"):
            meta, _, path = entry.partition("\t")
            if meta:
                mode, _, sha = meta.split()
                if mode in REGULAR:
                    tree[path] = sha
        return tree

    def sizes(self, paths: list[str], commit: str | None = None) -> dict[str, int]:
        # gives each path's size at the commit, the head by default, from git without its bytes
        tree = self.tree(commit)
        shas = sorted({tree[path] for path in paths})
        raw = _run(self.repo, "cat-file", "--batch-check", input="".join(f"{sha}\n" for sha in shas).encode())
        sizes = {}
        for line in raw.decode().splitlines():
            # reads "<sha> blob <size>"
            sha, _, size = line.split(" ")
            sizes[sha] = int(size)
        return {path: sizes[tree[path]] for path in paths}

    def read(self, paths: list[str], commit: str | None = None) -> dict[str, bytes]:
        # reads each path's blob at the commit, the head by default, in one git call, so a large
        # checkout starts one process, not one per file
        tree = self.tree(commit)
        shas = sorted({tree[path] for path in paths})
        raw = _run(self.repo, "cat-file", "--batch", input="".join(f"{sha}\n" for sha in shas).encode())
        blobs, at = {}, 0
        while at < len(raw):
            # reads "<sha> blob <size>", then that many bytes and the newline after them
            end = raw.index(b"\n", at)
            sha, _, size = raw[at:end].decode().split(" ")
            blobs[sha] = raw[end + 1:end + 1 + int(size)]
            at = end + 1 + int(size) + 1
        return {path: blobs[tree[path]] for path in paths}

    def log(self) -> str:
        # reads the commits base..head, or the head alone for a root commit
        span = f"{self.base}..{self.head}" if self.base else self.head
        return _git(self.repo, *LOG_ARGS, span)

    def history(self) -> str:
        # reads every commit reachable from the head
        return _git(self.repo, *LOG_ARGS, self.head)


def _decode(path: str, data: bytes) -> str:
    # turns one in-scope file's bytes into text; one that is not UTF-8 ends the check (spec 5.2)
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise DriftError("PARSE_FAILED", f"{path} is not UTF-8 text") from None


def _element_rule(path: str, model: object) -> None:
    # rejects a model that breaks the element rule (model-seam.md): an object whose top-level
    # lists hold objects with a string id, kind and file, no id repeated, since the diff by id
    # would silently collapse a repeat
    if not isinstance(model, dict):
        raise DriftError("INVALID_MODELS", f"{path} is not a JSON object")
    seen: set[str] = set()
    for value in model.values():
        for element in value if isinstance(value, list) else ():
            if not (isinstance(element, dict) and all(isinstance(element.get(k), str) for k in ("id", "kind", "file"))):
                raise DriftError("INVALID_MODELS", f"{path} has an element without a string id, kind and file")
            if element["id"] in seen:
                raise DriftError("INVALID_MODELS", f"{path} repeats the id {element['id']}")
            seen.add(element["id"])


def _schema_rule(name: str, model: Any) -> None:
    # rejects a model that breaks its <name>.schema.json in the models package. All four files have
    # one, so a missing schema raises as a packaging fault, never INVALID_MODELS (model-seam.md)
    schema = resources.files("models") / name.replace(".json", ".schema.json")
    validator = Draft202012Validator(json.loads(schema.read_text("utf-8")))
    error = best_match(validator.iter_errors(model))
    if error is not None:
        where = "/".join(str(p) for p in error.absolute_path) or "top level"
        raise DriftError("INVALID_MODELS", f"models/{name} breaks its schema at {where}: {error.message}")


def _scope_rule(scope: dict) -> None:
    # rejects a declared parameter the build does not allow, after scope.schema.json has checked the
    # shape: a value outside PARAMETERS is no more readable than a malformed pattern, so it is
    # INVALID_MODELS and never a quiet default
    for key, (_, allowed) in PARAMETERS.items():
        if key in scope and not _allowed(scope[key], allowed):
            raise DriftError(
                "INVALID_MODELS",
                f"models/scope.json: {key} is {scope[key]!r}, not one of {list(allowed)}",
            )


def _model(path: str, raw: bytes | str) -> dict:
    # parses one committed model file, a file that is not readable JSON ending the check
    try:
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        return json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DriftError("INVALID_MODELS", f"{path} is not valid JSON: {exc}") from None


def _parse_history(raw: str) -> list[CommitRecord]:
    # reads the commit records out of one LOG_ARGS log: \x01 opens a header, then each change
    # is a status and one path, or two for a rename or copy
    tokens = raw.split("\x00")
    records: list[CommitRecord] = []
    touches: list[PathTouch] = []
    header: str | None = None
    i = 0
    while i < len(tokens):
        token = tokens[i].lstrip("\n")
        i += 1
        if token.startswith("\x01"):
            if header:
                records.append(_record(header, touches))
            header, touches = token[1:], []
        elif token[:1] in ("R", "C"):
            old, new = tokens[i], tokens[i + 1]
            i += 2
            touches.append(PathTouch(new, "RENAMED", old) if token[0] == "R" else PathTouch(new, "COPIED"))
        elif token:
            touches.append(PathTouch(tokens[i], LETTERS[token[0]]))
            i += 1
    if header:
        records.append(_record(header, touches))
    return records


def _record(header: str, touches: list[PathTouch]) -> CommitRecord:
    # builds one commit record from its sha, author email and parents
    sha, email, parent_list = header.split("\x1f")
    return CommitRecord(sha, email.lower(), tuple(parent_list.split()), tuple(touches))


def _git(repo: Path, *args: str) -> str:
    # runs one git command in repo and returns its text, decoded as git hands paths over
    return _run(repo, *args).decode("utf-8", "surrogateescape")


def _run(repo: Path, *args: str, input: bytes | None = None) -> bytes:
    # runs one git command in repo, feeding it input, and returns its bytes
    return subprocess.run(["git", "-C", str(repo), *args], input=input, capture_output=True, check=True).stdout
