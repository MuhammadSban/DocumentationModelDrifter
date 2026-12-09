# checks drifter check on a local checkout: the contract's four fields and within_tolerance as
# canonical JSON, exit 0 within tolerance and 1 on drift, and the diff by id through a fake generator (issue #14); ownership
# violations on scripted-author repos (#16)

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from drifter import check, cli
from models.behavioral_model import generate_behavioral
from models.common import write_model
from models.structural_model import KEPT_KINDS, generate_structural

CODE = {"src/app.py": "def charge(amount):\n    return amount\n"}
SCOPE = {"exclude": ["tests/**"], "include": ["**/*.py"]}
NO_RULES = {"rules": [], "schema_version": 1}


def _repo(path, files, behavioral=None, ownership=NO_RULES):
    # commits files and four /models files that match them, so the check starts aligned
    models = {
        "models/behavioral.json": behavioral or {"schema_version": 1, "states": [], "transitions": []},
        "models/ownership.json": ownership,
        "models/scope.json": SCOPE,
        "models/structural.json": generate_structural(files),
    }
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    for name, text in {**files, **{k: write_model(v) for k, v in models.items()}}.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_bytes(text.encode())
    _commit(path, "first")
    return path


def _git(path, author):
    # builds a git command prefix that acts as one scripted author; turns off auto maintenance, whose
    # background run on macOS writes .git/objects/maintenance.lock while a test compares the tree
    return ["git", "-C", str(path), "-c", f"user.email={author}", "-c", f"user.name={author.split('@')[0]}",
            "-c", "maintenance.auto=false"]


def _commit(path, message, author="ana@x.com"):
    # commits everything in the work tree as one scripted author
    git = _git(path, author)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", message], check=True)


def _check(path, monkeypatch, capsysbinary, *args):
    # runs drifter check in path and returns its exit code and stdout bytes
    return _run(path, monkeypatch, capsysbinary, "check", *args)


def test_an_aligned_checkout_prints_the_answer_and_exits_0(tmp_path, monkeypatch, capsysbinary):
    repo = _repo(tmp_path, CODE)

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert code == 0
    assert out == (
        b'{\n  "aligned": true,\n  "behavioral": [],\n  "ownership": [],\n  "structural": [],\n'
        b'  "within_tolerance": true\n}\n'
    )


def test_new_code_is_drift_and_exits_1(tmp_path, monkeypatch, capsysbinary):
    repo = _repo(tmp_path, CODE)
    (repo / "src" / "app.py").write_text(CODE["src/app.py"] + "\n\ndef refund(amount):\n    return -amount\n")
    _commit(repo, "add refund")

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert code == 1
    assert json.loads(out)["structural"] == [
        {"change": "ADDED", "file": "src/app.py", "id": "app:refund", "kind": "function"},
    ]


# ------------------------------------------------- the diff by id, through a fake behavioral plugin

# commits a behavioral model valid against its schema, with short ids; schema_version is not an element
STATE = {"file": "src/app.py", "kind": "state", "machine": "app:Order", "variable": "self.status"}
COMMITTED = {
    "schema_version": 1,
    "states": [
        {**STATE, "id": "Order.open", "value": "open"},
        {**STATE, "id": "Order.paid", "value": "paid"},
    ],
    "transitions": [
        {"file": "src/app.py", "guard": "self.status == 'open'", "id": "Order.open->paid", "kind": "transition",
         "source": "Order.open", "target": "Order.paid", "trigger": "app:Order.pay"},
    ],
}


def _behavioral(tmp_path, monkeypatch, capsysbinary, fresh):
    # registers a fake behavioral generator returning fresh, then checks a repo committing COMMITTED
    monkeypatch.setitem(check.GENERATORS, "behavioral", lambda files: fresh)
    code, out = _check(_repo(tmp_path, CODE, COMMITTED), monkeypatch, capsysbinary)
    return code, json.loads(out)


def test_a_fake_plugin_matching_the_model_reports_no_change(tmp_path, monkeypatch, capsysbinary):
    code, answer = _behavioral(tmp_path, monkeypatch, capsysbinary, {**COMMITTED, "schema_version": 2})

    assert code == 0
    assert answer["behavioral"] == []


def test_an_element_only_in_the_code_is_added(tmp_path, monkeypatch, capsysbinary):
    shipped = {"file": "src/ship.py", "id": "Order.shipped", "kind": "state"}
    fresh = {**COMMITTED, "states": [*COMMITTED["states"], shipped]}

    code, answer = _behavioral(tmp_path, monkeypatch, capsysbinary, fresh)

    assert code == 1
    assert answer["behavioral"] == [
        {"change": "ADDED", "file": "src/ship.py", "id": "Order.shipped", "kind": "state"},
    ]


def test_an_element_only_in_the_model_is_removed(tmp_path, monkeypatch, capsysbinary):
    fresh = {**COMMITTED, "transitions": []}

    code, answer = _behavioral(tmp_path, monkeypatch, capsysbinary, fresh)

    assert code == 1
    assert answer["behavioral"] == [
        {"change": "REMOVED", "file": "src/app.py", "id": "Order.open->paid", "kind": "transition"},
    ]


def test_an_element_whose_fields_differ_is_modified_with_the_fresh_file_and_kind(tmp_path, monkeypatch, capsysbinary):
    moved = {"file": "src/pay.py", "id": "Order.open->paid", "kind": "event", "on": "charge"}
    fresh = {**COMMITTED, "transitions": [moved]}

    code, answer = _behavioral(tmp_path, monkeypatch, capsysbinary, fresh)

    assert code == 1
    assert answer["behavioral"] == [
        {"change": "MODIFIED", "file": "src/pay.py", "id": "Order.open->paid", "kind": "event"},
    ]


def test_differences_are_sorted_by_id_across_lists(tmp_path, monkeypatch, capsysbinary):
    fresh = {
        "schema_version": 1,
        "states": [{"file": "src/app.py", "id": "B", "kind": "state"}],
        "transitions": [{"file": "src/app.py", "id": "A", "kind": "transition"}],
    }

    _, answer = _behavioral(tmp_path, monkeypatch, capsysbinary, fresh)

    assert [d["id"] for d in answer["behavioral"]] == ["A", "B", "Order.open", "Order.open->paid", "Order.paid"]


def test_two_runs_print_the_same_bytes(tmp_path, monkeypatch, capsysbinary):
    repo = _repo(tmp_path, CODE)
    (repo / "src" / "app.py").write_text("class Order:\n    pass\n")
    _commit(repo, "replace charge")

    first = _check(repo, monkeypatch, capsysbinary)
    second = _check(repo, monkeypatch, capsysbinary)

    assert first[0] == 1
    assert first == second


def test_a_repeated_id_in_a_committed_model_gives_no_verdict(tmp_path, monkeypatch, capsysbinary):
    twice = {**COMMITTED, "transitions": [{**COMMITTED["transitions"][0], "id": "Order.open"}]}

    code, out = _check(_repo(tmp_path, CODE, twice), monkeypatch, capsysbinary)

    assert code == 2
    error = json.loads(out)["drift_error"]
    assert error["code"] == "INVALID_MODELS"
    assert "models/behavioral.json" in error["message"] and "Order.open" in error["message"]


def test_the_drifter_script_runs_check_without_fastapi(tmp_path):
    # runs pyproject's drifter target as its console script would, in a clean interpreter
    root = Path(__file__).resolve().parents[2]
    target = tomllib.loads((root / "pyproject.toml").read_text())["project"]["scripts"]["drifter"]
    module, function = target.split(":")
    script = (
        f"import sys; sys.path.insert(0, {str(root / 'Source')!r}); sys.modules['fastapi'] = None\n"
        f"sys.argv = ['drifter', 'check']\n"
        f"from {module} import {function}; sys.exit({function}())"
    )
    repo = _repo(tmp_path, CODE)

    proc = subprocess.run([sys.executable, "-I", "-c", script], cwd=repo, capture_output=True)

    assert proc.returncode == 0, proc.stderr.decode()
    assert json.loads(proc.stdout)["aligned"] is True


# ------------------------------------------- no verdict: the four drift_error codes, exit 2 (#15)

# holds exactly the size limit: a comment line padded to 1,048,576 bytes
LIMIT = b"#" * (1024 * 1024 - 1) + b"\n"


def _no_verdict(path, monkeypatch, capsysbinary, files, models=None):
    # commits files and the models CODE deserves, models overriding (None removes one), then
    # checks through the entry point and the CLI and returns the CLI's drift_error
    repo = _repo(path, CODE)
    for name, text in {**files, **(models or {})}.items():
        target = repo / name
        if text is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text if isinstance(text, bytes) else text.encode())
    _commit(repo, "break it")
    try:
        check.local_sources(repo)
        raised = None
    except check.DriftError as exc:
        raised = exc.body()
    code, out = _check(repo, monkeypatch, capsysbinary)
    body = json.loads(out)
    assert code == 2
    assert body["drift"] is None
    assert body["drift_error"] == raised
    return body["drift_error"]


def test_no_models_folder_is_models_not_found(tmp_path, monkeypatch, capsysbinary):
    gone = {f"models/{name}": None for name in check.MODEL_FILES}

    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {}, gone)

    assert error["code"] == "MODELS_NOT_FOUND"


def test_one_missing_model_file_is_models_not_found(tmp_path, monkeypatch, capsysbinary):
    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {}, {"models/ownership.json": None})

    assert error["code"] == "MODELS_NOT_FOUND"
    assert "models/ownership.json" in error["message"]


ELEMENT = {"file": "src/app.py", "id": "A", "kind": "state"}

# passes the element rule but breaks structural.schema.json: an edge kind structure.md does not have
STRUCTURAL = generate_structural(CODE)
UNKNOWN_EDGE = {**STRUCTURAL, "edges": [{"file": "src/app.py", "id": "calls:app->app", "kind": "calls",
                                         "source": "app", "target": "app"}]}

# a valid ownership.json; the cases below each break ownership.schema.json
OWNED = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/**"}], "schema_version": 1}

# passes the element rule but breaks behavioral.schema.json: a transition without source
BEHAVIORAL = generate_behavioral({"src/app.py": "def step(s):\n    if s == 'a':\n        s = 'b'\n"})
NO_SOURCE = {**BEHAVIORAL, "transitions": [{k: v for k, v in t.items() if k != "source"}
                                           for t in BEHAVIORAL["transitions"]]}


@pytest.mark.parametrize(
    "name, text",
    [
        pytest.param("structural.json", "{not json", id="bad-json"),
        pytest.param("behavioral.json", write_model({**BEHAVIORAL, "states": [BEHAVIORAL["states"][0]] * 2}),
                     id="duplicate-id"),
        pytest.param("behavioral.json", write_model({"states": [{"id": "A", "kind": "state"}]}), id="missing-file"),
        pytest.param("behavioral.json", write_model({"states": ["A"]}), id="element-not-object"),
        pytest.param("structural.json", "[]\n", id="model-not-object"),
        pytest.param("scope.json", write_model({"include": "**/*.py"}), id="scope-not-list"),
        pytest.param("scope.json", "[]\n", id="scope-not-object"),
        pytest.param("ownership.json", "[]\n", id="ownership-not-object"),
        pytest.param("ownership.json", write_model({"rules": "src/**"}), id="rules-not-list"),
        pytest.param("ownership.json", write_model({"rules": ["src/**"]}), id="rule-not-object"),
        pytest.param("ownership.json", write_model({"rules": [{"pattern": "src/**"}]}), id="rule-without-owners"),
        pytest.param("ownership.json", write_model({"rules": [{"owners": ["ana@x.com"]}]}), id="rule-without-pattern"),
        pytest.param("structural.json", write_model(UNKNOWN_EDGE), id="structural-schema-unknown-edge-kind"),
        pytest.param("structural.json", write_model({**STRUCTURAL, "schema_version": 2}), id="structural-schema-version"),
        pytest.param("structural.json", write_model({**STRUCTURAL, "calls": []}), id="structural-schema-unknown-key"),
        pytest.param("behavioral.json", write_model(NO_SOURCE), id="behavioral-schema-transition-without-source"),
        pytest.param("behavioral.json", write_model({**BEHAVIORAL, "schema_version": 2}), id="behavioral-schema-version"),
        pytest.param("behavioral.json", write_model({**BEHAVIORAL, "events": []}), id="behavioral-schema-unknown-key"),
        pytest.param("ownership.json", write_model({**OWNED, "default": ["ana@x.com"]}), id="ownership-schema-unknown-key"),
        pytest.param("ownership.json", write_model({**OWNED, "rules": [{**OWNED["rules"][0], "reviewers": []}]}),
                     id="ownership-schema-unknown-rule-key"),
        pytest.param("ownership.json", write_model({**OWNED, "rules": [{**OWNED["rules"][0], "owners": [1]}]}),
                     id="ownership-schema-owner-not-string"),
        pytest.param("ownership.json", write_model({**OWNED, "schema_version": 2}), id="ownership-schema-version"),
    ],
)
def test_a_bad_model_file_is_invalid_models_naming_it(tmp_path, monkeypatch, capsysbinary, name, text):
    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {}, {f"models/{name}": text})

    assert error["code"] == "INVALID_MODELS"
    assert f"models/{name}" in error["message"]


def test_one_byte_over_1_mb_is_file_too_large(tmp_path, monkeypatch, capsysbinary):
    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {"src/big.py": LIMIT + b"\n"})

    assert error == {"code": "FILE_TOO_LARGE", "message": "src/big.py is 1048577 bytes, over 1 MB"}


def test_exactly_1_mb_passes(tmp_path, monkeypatch, capsysbinary):
    repo = _repo(tmp_path, {**CODE, "src/big.py": LIMIT.decode()})

    code, _ = _check(repo, monkeypatch, capsysbinary)

    assert code == 0


@pytest.mark.parametrize(
    "data, words",
    [
        pytest.param(b"def f(:\n", ["src/bad.py", "line 1"], id="syntax"),
        pytest.param("name = 'café'\n".encode("latin-1"), ["src/bad.py", "UTF-8"], id="latin-1"),
        pytest.param(b"x = 1\x00\n", ["src/bad.py", "null byte"], id="null-byte"),
    ],
)
def test_an_unreadable_file_is_parse_failed_naming_it(tmp_path, monkeypatch, capsysbinary, data, words):
    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {"src/bad.py": data})

    assert error["code"] == "PARSE_FAILED"
    assert all(word in error["message"] for word in words)


def test_of_two_bad_files_the_first_in_path_order_wins_every_run(tmp_path, monkeypatch, capsysbinary):
    # a syntax error in src/a.py comes before a too-large src/b.py, though size is judged first
    bad = {"src/a.py": b"def f(:\n", "src/b.py": LIMIT + b"\n"}

    first = _no_verdict(tmp_path / "one", monkeypatch, capsysbinary, bad)
    second = _no_verdict(tmp_path / "two", monkeypatch, capsysbinary, bad)

    assert first["code"] == "PARSE_FAILED" and "src/a.py" in first["message"]
    assert first == second



def test_a_schema_error_wins_over_an_element_rule_error_in_an_earlier_file(tmp_path, monkeypatch, capsysbinary):
    # checks every schema before any element rule, so models are judged rule by rule, each in path order
    twice = BEHAVIORAL["states"][0]
    broken = {"models/behavioral.json": write_model({**BEHAVIORAL, "states": [twice, twice]}),
              "models/structural.json": write_model(UNKNOWN_EDGE)}

    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {}, broken)

    assert error["code"] == "INVALID_MODELS" and "models/structural.json" in error["message"]

# ------------------------------------------ ownership: each non-merge commit judged by its author (#16)


def _owned(path, *rules):
    # commits CODE with ownership rules given as (pattern, owners) pairs, as ana
    return _repo(path, CODE, ownership={"rules": [{"owners": o, "pattern": p} for p, o in rules], "schema_version": 1})


def _append(repo, name, line):
    # appends one line to a file, creating it and its folders when missing
    target = repo / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a") as f:
        f.write(f"{line}\n")


def _edit(repo, name, author, line="edit"):
    # appends a line to one file and commits it as author, returning the new commit's sha
    _append(repo, name, line)
    _commit(repo, "edit", author)
    return _sha(repo)


def _sha(repo, rev="HEAD"):
    # returns the full sha of one revision
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", rev], capture_output=True, check=True, text=True)
    return proc.stdout.strip()


def _ownership(repo, monkeypatch, capsysbinary, *args):
    # runs drifter check and returns its exit code and the ownership list
    code, out = _check(repo, monkeypatch, capsysbinary, *args)
    return code, json.loads(out)["ownership"]


def test_a_non_owners_commit_is_one_violation_naming_them_in_lowercase(tmp_path, monkeypatch, capsysbinary):
    repo = _owned(tmp_path, ("docs/guide.md", ["bea@x.com"]))
    sha = _edit(repo, "docs/guide.md", "Zed@X.com")

    code, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert code == 1
    assert ownership == [
        {
            "author": "zed@x.com", "change": "VIOLATION", "commit": sha,
            "owners": ["bea@x.com"], "path": "docs/guide.md",
        },
    ]


def test_an_owners_commit_is_no_violation(tmp_path, monkeypatch, capsysbinary):
    repo = _owned(tmp_path, ("docs/guide.md", ["bea@x.com"]))
    _edit(repo, "docs/guide.md", "bea@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_a_merge_commit_is_not_judged(tmp_path, monkeypatch, capsysbinary):
    # judges only the side branch's own commit, not zed's merge of it into main
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    git = _git(repo, "zed@x.com")
    subprocess.run([*git, "checkout", "-q", "-b", "side"], check=True)
    side = _edit(repo, "docs/side.md", "zed@x.com")
    subprocess.run([*git, "checkout", "-q", "main"], check=True)
    _edit(repo, "docs/main.md", "bea@x.com")
    subprocess.run([*git, "merge", "-q", "--no-ff", "-m", "merge", "side"], check=True)

    _, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert [(v["commit"], v["path"]) for v in ownership] == [(side, "docs/side.md")]


def test_a_rename_is_judged_under_its_old_path_only(tmp_path, monkeypatch, capsysbinary):
    # gives one violation under the old name only, though bea owns both names
    repo = _owned(tmp_path, ("docs/old.md", ["bea@x.com"]), ("docs/new.md", ["bea@x.com"]))
    _edit(repo, "docs/old.md", "bea@x.com", "a line long enough for git to see the same file after the move")
    subprocess.run(["git", "-C", str(repo), "mv", "docs/old.md", "docs/new.md"], check=True)
    _commit(repo, "move", "zed@x.com")

    _, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert [(v["path"], v["author"]) for v in ownership] == [("docs/old.md", "zed@x.com")]


def test_a_path_with_no_rule_is_open_to_anyone(tmp_path, monkeypatch, capsysbinary):
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    _edit(repo, "notes.txt", "zed@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_of_two_matching_rules_the_first_wins(tmp_path, monkeypatch, capsysbinary):
    # applies bea's first rule, so zed's ownership by the second rule never counts
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]), ("docs/a.md", ["zed@x.com"]))
    _edit(repo, "docs/a.md", "zed@x.com")

    _, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert [(v["path"], v["owners"]) for v in ownership] == [("docs/a.md", ["bea@x.com"])]


def test_a_mixed_case_author_matches_a_lowercase_owner(tmp_path, monkeypatch, capsysbinary):
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    _edit(repo, "docs/a.md", "Bea@X.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_violations_sort_by_commit_then_path_and_ignore_scope(tmp_path, monkeypatch, capsysbinary):
    # judges tests/ and docs/ though scope.json excludes the one and never includes the other
    repo = _owned(tmp_path, ("**", ["cal@x.com", "bea@x.com"]))
    base = _sha(repo)
    for message in ("one", "two"):
        for name in ("tests/test_z.py", "docs/a.md"):
            _append(repo, name, f"{message} = 1")
        _commit(repo, message, "zed@x.com")
    one, two = _sha(repo, "HEAD~1"), _sha(repo)

    _, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    first, second = sorted([one, two])
    assert [(v["commit"], v["path"]) for v in ownership] == [
        (first, "docs/a.md"), (first, "tests/test_z.py"), (second, "docs/a.md"), (second, "tests/test_z.py"),
    ]
    assert all(v["owners"] == ["bea@x.com", "cal@x.com"] for v in ownership)


def test_the_default_base_judges_the_head_commit_only(tmp_path, monkeypatch, capsysbinary):
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    _edit(repo, "docs/a.md", "zed@x.com", "earlier")
    head = _edit(repo, "docs/b.md", "zed@x.com", "later")

    _, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert [(v["commit"], v["path"]) for v in ownership] == [(head, "docs/b.md")]


def test_a_root_commit_judges_only_itself(tmp_path, monkeypatch, capsysbinary):
    # judges ana's root commit, which adds bea's src/app.py, and not zed's later commit
    repo = _owned(tmp_path, ("src/app.py", ["bea@x.com"]), ("docs/**", ["bea@x.com"]))
    root = _sha(repo)
    _edit(repo, "docs/a.md", "zed@x.com")

    _, ownership = _ownership(repo, monkeypatch, capsysbinary, root)

    assert ownership == [
        {"author": "ana@x.com", "change": "VIOLATION", "commit": root, "owners": ["bea@x.com"], "path": "src/app.py"},
    ]


# ------------------------------------------ ownership judged with the rules at the base (W0-7, S1)


def _rules(repo, *rules):
    # writes ownership.json with rules given as (pattern, owners) pairs, without committing
    body = {"rules": [{"owners": o, "pattern": p} for p, o in rules], "schema_version": 1}
    (repo / "models/ownership.json").write_bytes(write_model(body).encode())


def test_a_non_owner_who_grants_themselves_ownership_in_the_same_push_is_a_violation(
    tmp_path, monkeypatch, capsysbinary
):
    # judges zed's one commit by bea's rule at the base, not by the grant the commit makes, and
    # the grant itself is a change to the rules only bea may make (OWN-4)
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    _rules(repo, ("docs/**", ["bea@x.com", "zed@x.com"]))
    head = _edit(repo, "docs/a.md", "zed@x.com")

    code, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert code == 1
    assert ownership == [
        {"author": "zed@x.com", "change": "VIOLATION", "commit": head, "owners": ["bea@x.com"], "path": "docs/a.md"},
        _rules_violation("zed@x.com", head, ["bea@x.com"]),
    ]


def test_a_grant_in_one_commit_and_an_edit_in_the_next_are_a_violation_with_the_push_base(
    tmp_path, monkeypatch, capsysbinary
):
    # judges the edit by the rules before the push, not by its parent's, which already holds the
    # grant: this is what tells S1 from S2
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    _rules(repo, ("docs/**", ["bea@x.com", "zed@x.com"]))
    _commit(repo, "grant", "zed@x.com")
    grant = _sha(repo)
    edit = _edit(repo, "docs/a.md", "zed@x.com")

    code, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 1
    assert [(v["commit"], v["path"], v["owners"]) for v in ownership] == sorted(
        [(edit, "docs/a.md", ["bea@x.com"]), (grant, "models/ownership.json", ["bea@x.com"])]
    )


def test_an_owner_the_push_removes_from_the_rule_may_still_edit_in_it(tmp_path, monkeypatch, capsysbinary):
    # judges bea's commit by the rule at the base, which she owns, not by the hand-over it makes to cal
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    _rules(repo, ("docs/**", ["cal@x.com"]))
    _edit(repo, "docs/a.md", "bea@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_a_non_owner_who_removes_the_rule_owning_ownership_json_is_a_violation(
    tmp_path, monkeypatch, capsysbinary
):
    # judges zed's edit of ownership.json by the base's rule giving that file to bea, which the edit deletes
    repo = _owned(tmp_path, ("models/ownership.json", ["bea@x.com"]), ("docs/**", ["bea@x.com"]))
    _rules(repo, ("docs/**", ["bea@x.com"]))
    _commit(repo, "drop the rule", "zed@x.com")
    head = _sha(repo)

    code, ownership = _ownership(repo, monkeypatch, capsysbinary)

    assert code == 1
    assert ownership == [
        {"author": "zed@x.com", "change": "VIOLATION", "commit": head, "owners": ["bea@x.com"],
         "path": "models/ownership.json"},
    ]


def test_a_handover_inside_one_push_is_a_violation(tmp_path, monkeypatch, capsysbinary):
    # flags cal's edit, though bea handed docs/ to cal earlier in the same push: the false alert G2,
    # which step 4.4 documents
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    _rules(repo, ("docs/**", ["bea@x.com", "cal@x.com"]))
    _commit(repo, "hand over", "bea@x.com")
    edit = _edit(repo, "docs/a.md", "cal@x.com")

    code, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 1
    assert [(v["commit"], v["author"], v["path"]) for v in ownership] == [(edit, "cal@x.com", "docs/a.md")]


def test_a_base_without_ownership_json_judges_with_the_heads_rules(tmp_path, monkeypatch, capsysbinary):
    # the L0 bootstrap (G1): the push that first adds /models is judged by the rules it adds, so
    # ana's commit of them passes and zed's edit of bea's docs does not. A guard: green before and after.
    repo = _code_repo(tmp_path, CODE)
    base = _sha(repo)
    rules = {"rules": [{"owners": ["bea@x.com"], "pattern": "docs/**"}], "schema_version": 1}
    (repo / "models").mkdir()
    for name, model in {"behavioral.json": {"schema_version": 1, "states": [], "transitions": []},
                        "ownership.json": rules, "scope.json": SCOPE,
                        "structural.json": generate_structural(CODE)}.items():
        (repo / "models" / name).write_bytes(write_model(model).encode())
    _commit(repo, "models", "ana@x.com")
    edit = _edit(repo, "docs/a.md", "zed@x.com")

    code, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 1
    assert [(v["commit"], v["path"]) for v in ownership] == [(edit, "docs/a.md")]


def test_a_broken_ownership_json_at_the_base_is_invalid_models_naming_the_base(
    tmp_path, monkeypatch, capsysbinary
):
    # gives no verdict for the push that repairs ownership.json, once, naming the broken base
    # commit: neither text that is not JSON nor JSON that breaks the schema falls back to the
    # head's rules (OWN-1)
    for name, broken in (("text", "{not json"), ("schema", '{"rules": "src/**", "schema_version": 1}')):
        repo = _owned(tmp_path / name, ("docs/**", ["bea@x.com"]))
        (repo / "models/ownership.json").write_bytes(broken.encode())
        _commit(repo, "break the rules")
        base = _sha(repo)
        _rules(repo, ("docs/**", ["bea@x.com"]))
        _commit(repo, "repair the rules")

        code, out = _check(repo, monkeypatch, capsysbinary)

        error = json.loads(out)["drift_error"]
        assert (code, error["code"]) == (2, "INVALID_MODELS")
        assert error["message"].startswith(f"models/ownership.json at the base {base}: models/ownership.json ")


# ------------------------------------------------------- scope.json judged from the base (W0-7, E21)


def test_a_broken_scope_json_at_the_base_is_invalid_models_naming_the_base(tmp_path, monkeypatch, capsysbinary):
    # gives no verdict for the push that repairs scope.json, naming the broken base commit, as OWN-1
    # rules for ownership.json: neither text that is not JSON nor a value the build does not allow
    # falls back to the head's scope (E21-b)
    for name, broken in (("text", "{not json"), ("value", write_model({**SCOPE, "volatility": 7}))):
        repo = _repo(tmp_path / name, CODE)
        (repo / "models/scope.json").write_bytes(broken.encode())
        _commit(repo, "break the scope")
        base = _sha(repo)
        (repo / "models/scope.json").write_bytes(write_model(SCOPE).encode())
        _commit(repo, "repair the scope")

        code, out = _check(repo, monkeypatch, capsysbinary)

        error = json.loads(out)["drift_error"]
        assert (code, error["code"]) == (2, "INVALID_MODELS")
        assert error["message"].startswith(f"models/scope.json at the base {base}: models/scope.json")


def test_a_base_without_scope_json_judges_with_the_heads_scope(tmp_path, monkeypatch, capsysbinary):
    # the L0 bootstrap (G1): the push that first adds /models is judged by the scope it adds. A guard:
    # green before and after.
    repo = _code_repo(tmp_path, CODE)
    base = _sha(repo)
    for name, model in {"behavioral.json": {"schema_version": 1, "states": [], "transitions": []},
                        "ownership.json": NO_RULES, "scope.json": SCOPE,
                        "structural.json": generate_structural(CODE)}.items():
        (repo / "models").mkdir(exist_ok=True)
        (repo / "models" / name).write_bytes(write_model(model).encode())
    _commit(repo, "models")

    code, out = _check(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 0
    assert json.loads(out)["aligned"] is True


FIVE_MORE = "".join(f"\n\ndef extra_{i}():\n    return {i}\n" for i in range(5))


def test_raising_volatility_in_the_same_push_as_the_drift_is_red(tmp_path, monkeypatch, capsysbinary):
    # gap G4 for volatility: commit 1 raises the tolerance, commit 2 drifts under it. Judged from the
    # push's base, the stricter of the two levels decides (W0-7, D8.2 = a)
    repo = _repo(tmp_path, CODE)
    base = _sha(repo)
    (repo / "models/scope.json").write_bytes(write_model({**SCOPE, "volatility": 4}).encode())
    _commit(repo, "raise volatility")
    (repo / "src/app.py").write_bytes((CODE["src/app.py"] + FIVE_MORE).encode())
    _commit(repo, "drift")

    code, out = _check(repo, monkeypatch, capsysbinary, "--base", base)

    answer = json.loads(out)
    assert code == 1
    assert answer["within_tolerance"] is False
    assert len(answer["structural"]) == 5


def test_a_commit_that_only_raises_volatility_exits_0(tmp_path, monkeypatch, capsysbinary):
    # raising the tolerance hides nothing on its own: no model changes. A guard: green before and after.
    repo = _repo(tmp_path, CODE)
    (repo / "models/scope.json").write_bytes(write_model({**SCOPE, "volatility": 4}).encode())
    _commit(repo, "raise volatility")

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert code == 0
    assert json.loads(out)["within_tolerance"] is True


VENDORED = {**CODE, "vendor/lib.py": "def helper():\n    return 1\n"}
NARROWED = {**SCOPE, "exclude": ["tests/**", "vendor/**"]}


def test_narrowing_the_scope_without_update_is_red(tmp_path, monkeypatch, capsysbinary):
    # editing the scope without regenerating the models is drift by itself (spec, Scope): the head's
    # code under the head's own scope is still compared with the head's models (E21-d). A guard:
    # green before and after.
    repo = _repo(tmp_path, VENDORED)
    (repo / "models/scope.json").write_bytes(write_model(NARROWED).encode())
    _commit(repo, "exclude vendor")

    code, out = _check(repo, monkeypatch, capsysbinary)

    structural = json.loads(out)["structural"]
    assert code == 1
    assert structural and all(d["change"] == "REMOVED" and d["file"] == "vendor/lib.py" for d in structural)


def test_excluding_a_folder_in_the_same_push_as_drift_there_is_red(tmp_path, monkeypatch, capsysbinary):
    # gap G4 for exclude: the push excludes a folder, regenerates, then drifts in it. Judged from the
    # push's base, every file in scope at the base or at the head is checked (W0-7, D8.2 = a)
    repo = _repo(tmp_path, VENDORED)
    base = _sha(repo)
    (repo / "models/scope.json").write_bytes(write_model(NARROWED).encode())
    _commit(repo, "exclude vendor")
    _run(repo, monkeypatch, capsysbinary, "update")
    _commit(repo, "regenerate")
    (repo / "vendor/lib.py").write_bytes((VENDORED["vendor/lib.py"] + "\n\ndef hidden():\n    return 2\n").encode())
    _commit(repo, "drift where the check no longer looks")

    code, out = _check(repo, monkeypatch, capsysbinary, "--base", base)

    structural = json.loads(out)["structural"]
    assert code == 1
    assert any(d["change"] == "ADDED" and d["file"] == "vendor/lib.py" for d in structural)


def test_excluding_an_unparseable_file_in_the_push_is_no_verdict(tmp_path, monkeypatch, capsysbinary):
    # a file the push adds and excludes is still in scope at the base, so it must parse: no verdict
    # otherwise, as for any in-scope file (spec 3.2; W0-7, D8.2 = a)
    repo = _repo(tmp_path, CODE)
    base = _sha(repo)
    (repo / "vendor").mkdir()
    (repo / "vendor/bad.py").write_bytes(b"def (:\n")
    (repo / "models/scope.json").write_bytes(write_model(NARROWED).encode())
    _commit(repo, "add and exclude vendor")
    _run(repo, monkeypatch, capsysbinary, "update")
    _commit(repo, "regenerate")

    code, out = _check(repo, monkeypatch, capsysbinary, "--base", base)

    assert (code, json.loads(out)["drift_error"]["code"]) == (2, "PARSE_FAILED")


# ------------------------------------------------- who may change ownership.json (OWN-4, OWN-6, OWN-7)

# the base rules most tests below start from: the admin rule names ana as the rules admin, and
# models/** before it gives cal the path models/ownership.json under the old, ordinary-path check
RULES = (
    ("models/**", ["cal@x.com"]),
    ("models/ownership.json", ["ana@x.com"]),
    ("src/**", ["bea@x.com"]),
    ("docs/**", ["bea@x.com"]),
)

# changes to RULES that only a rules admin may make (OWN-6)
STRUCTURAL = {
    "insert": (*RULES[:3], ("lib/**", ["bea@x.com"]), RULES[3]),
    "remove": RULES[:3],
    "reorder": (*RULES[:2], RULES[3], RULES[2]),
}


def _rules_violation(author, commit, owners):
    # builds the one violation a change to the rules gives
    return {"author": author, "change": "VIOLATION", "commit": commit, "owners": owners, "path": "models/ownership.json"}


def _merge(repo, author, branch):
    # starts a merge of branch as author and stops before committing it, so the test can change the result
    subprocess.run([*_git(repo, author), "merge", "-q", "--no-ff", "--no-commit", branch], capture_output=True)


def test_a_non_owner_who_adds_themselves_to_a_rule_in_a_push_of_its_own_is_a_violation(
    tmp_path, monkeypatch, capsysbinary
):
    # closes the two-push self-grant: zed's grant alone is a violation, and checked from the base
    # before it, as a pull request's check sees it, so is the edit he pushes next (OWN-4)
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    _rules(repo, ("docs/**", ["bea@x.com", "zed@x.com"]))
    _commit(repo, "grant", "zed@x.com")
    grant = _sha(repo)

    assert _ownership(repo, monkeypatch, capsysbinary) == (1, [_rules_violation("zed@x.com", grant, ["bea@x.com"])])

    edit = _edit(repo, "docs/a.md", "zed@x.com")
    code, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 1
    assert [(v["commit"], v["path"]) for v in ownership] == sorted([(grant, "models/ownership.json"), (edit, "docs/a.md")])


def test_an_owner_of_a_rule_may_add_a_teammate_to_it(tmp_path, monkeypatch, capsysbinary):
    # lets bea change the owners of her own rule with no rules admin (OWN-4), though models/** gives
    # the file to cal: the rules judge, not the ordinary-path check, judges ownership.json
    repo = _owned(tmp_path, *RULES)
    _rules(repo, *RULES[:3], ("docs/**", ["bea@x.com", "dan@x.com"]))
    _commit(repo, "add dan", "bea@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


@pytest.mark.parametrize("change", sorted(STRUCTURAL))
def test_a_non_rules_admin_who_inserts_removes_or_reorders_rules_is_a_violation(
    tmp_path, monkeypatch, capsysbinary, change
):
    # flags cal, who owns models/** but is no rules admin: the change names ana, the admin rule's owner
    repo = _owned(tmp_path, *RULES)
    _rules(repo, *STRUCTURAL[change])
    _commit(repo, change, "cal@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (1, [_rules_violation("cal@x.com", _sha(repo), ["ana@x.com"])])


@pytest.mark.parametrize("change", sorted(STRUCTURAL))
def test_a_rules_admin_may_insert_remove_or_reorder_rules(tmp_path, monkeypatch, capsysbinary, change):
    # lets ana, the admin rule's owner, make any change to the rule list (OWN-4, OWN-6)
    repo = _owned(tmp_path, *RULES)
    _rules(repo, *STRUCTURAL[change])
    _commit(repo, change, "ana@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_anyone_may_add_a_rule_after_all_the_others(tmp_path, monkeypatch, capsysbinary):
    # lets zed add a last rule: the first matching rule wins, so it claims only paths no rule owns (OWN-6)
    repo = _owned(tmp_path, *RULES)
    _rules(repo, *RULES, ("lib/**", ["zed@x.com"]))
    _commit(repo, "add lib", "zed@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_on_a_base_with_no_admin_rule_anyone_may_add_the_first_one_a_stated_limit(
    tmp_path, monkeypatch, capsysbinary
):
    # the stated limit of OWN-5 and OWN-6: a repository set up before step 3.3 has no admin rule, and
    # anyone may add the first one after all the others. A guard: green before and after.
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    _rules(repo, ("docs/**", ["bea@x.com"]), ("models/ownership.json", ["zed@x.com"]))
    _commit(repo, "make zed the rules admin", "zed@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (0, [])


def test_a_structural_change_on_a_base_with_no_admin_rule_is_a_violation_naming_nobody(
    tmp_path, monkeypatch, capsysbinary
):
    # flags bea's removal of her own rule: with no admin rule nobody may make it, so owners is empty
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]), ("src/**", ["bea@x.com"]))
    _rules(repo, ("docs/**", ["bea@x.com"]))
    _commit(repo, "drop src", "bea@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary) == (1, [_rules_violation("bea@x.com", _sha(repo), [])])


def test_a_rules_change_made_only_in_a_merge_commit_is_judged_on_the_merges_author(
    tmp_path, monkeypatch, capsysbinary
):
    # judges zed's merge, which adds zed to bea's rule while no non-merge commit in the range touches
    # ownership.json: otherwise the change would have no judged author
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "-b", "side"], check=True)
    _edit(repo, "notes/zed.md", "zed@x.com")
    subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "main"], check=True)
    _edit(repo, "notes/ana.md", "ana@x.com")
    subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "side"], check=True)
    _merge(repo, "zed@x.com", "main")
    _rules(repo, ("docs/**", ["bea@x.com", "zed@x.com"]))
    _commit(repo, "merge main", "zed@x.com")
    merge = _sha(repo)

    code, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    assert (code, ownership) == (1, [_rules_violation("zed@x.com", merge, ["bea@x.com"])])


def test_an_evil_merge_beside_an_allowed_change_to_the_same_rule_passes_a_stated_limit(
    tmp_path, monkeypatch, capsysbinary
):
    # the stated limit of OWN-7, left to S4: bea may change her own rule, and the range holds her
    # commit, so zed's addition hidden in his merge of her branch is not judged. A guard: green
    # before and after.
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    subprocess.run([*_git(repo, "bea@x.com"), "checkout", "-q", "-b", "bea"], check=True)
    _rules(repo, ("docs/**", ["bea@x.com", "cal@x.com"]))
    _commit(repo, "add cal", "bea@x.com")
    subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "-b", "side", base], check=True)
    _edit(repo, "notes/zed.md", "zed@x.com")
    _merge(repo, "zed@x.com", "bea")
    _rules(repo, ("docs/**", ["bea@x.com", "cal@x.com", "zed@x.com"]))
    _commit(repo, "merge bea", "zed@x.com")

    assert _ownership(repo, monkeypatch, capsysbinary, "--base", base) == (0, [])


def test_a_base_older_than_the_target_tip_can_flag_an_accepted_rule_change_a_stated_limit(
    tmp_path, monkeypatch, capsysbinary
):
    # the cost of judging per range: bea's change, accepted on main, and cal's change on his branch
    # share a range from the old base, and each author must be allowed every change in it
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]), ("src/**", ["cal@x.com"]))
    base = _sha(repo)
    _rules(repo, ("docs/**", ["bea@x.com", "dan@x.com"]), ("src/**", ["cal@x.com"]))
    _commit(repo, "add dan", "bea@x.com")
    beas = _sha(repo)
    subprocess.run([*_git(repo, "cal@x.com"), "checkout", "-q", "-b", "cal", base], check=True)
    _rules(repo, ("docs/**", ["bea@x.com"]), ("src/**", ["cal@x.com", "eve@x.com"]))
    _commit(repo, "add eve", "cal@x.com")
    cals = _sha(repo)
    _merge(repo, "cal@x.com", "main")
    _rules(repo, ("docs/**", ["bea@x.com", "dan@x.com"]), ("src/**", ["cal@x.com", "eve@x.com"]))
    _commit(repo, "merge main", "cal@x.com")

    code, ownership = _ownership(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 1
    assert ownership == sorted(
        [_rules_violation("bea@x.com", beas, []), _rules_violation("cal@x.com", cals, [])], key=lambda v: v["commit"]
    )


def test_local_reader_reads_a_file_at_a_given_commit(tmp_path):
    # lists and reads ownership.json at the base, which the head has changed, and resolves --base
    repo = _owned(tmp_path, ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    before = (repo / "models/ownership.json").read_bytes()
    (repo / "models/ownership.json").write_bytes(write_model(NO_RULES).encode())
    _commit(repo, "drop the rules")

    reader = check.LocalReader(repo, "HEAD", "HEAD~1")

    assert reader.base == base
    assert reader.tree(base)["models/ownership.json"] != reader.tree()["models/ownership.json"]
    assert reader.read(["models/ownership.json"], base) == {"models/ownership.json": before}
    assert reader.read(["models/ownership.json"]) == {"models/ownership.json": write_model(NO_RULES).encode()}


# ---------------------------------------------------------------- drifter init and update (#17)


def _code_repo(path, files):
    # commits only code, no /models, as a repository looks before init; ana runs init, so her email
    # is set in the repository's own config, whatever the machine's global config holds
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "ana@x.com"], check=True)
    for name, text in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_bytes(text.encode())
    _commit(path, "first")
    return path


def _run(path, monkeypatch, capsysbinary, *args):
    # runs one drifter command in path and returns its exit code and stdout bytes
    monkeypatch.chdir(path)
    code = cli.main(list(args))
    return code, capsysbinary.readouterr().out


def test_init_writes_four_canonical_files(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)

    code, _ = _run(repo, monkeypatch, capsysbinary, "init")

    assert code == 0
    written = {p.name: p.read_bytes() for p in (repo / "models").iterdir()}
    assert written == {
        "behavioral.json": b'{\n  "schema_version": 1,\n  "states": [],\n  "transitions": []\n}\n',
        "ownership.json": b'{\n  "rules": [\n    {\n      "owners": [\n        "ana@x.com"\n      ],\n'
        b'      "pattern": "models/ownership.json"\n    },\n    {\n      "owners": [\n        "ana@x.com"\n      ],\n'
        b'      "pattern": "src/app.py"\n    }\n  ],\n  "schema_version": 1\n}\n',
        "scope.json": b'{\n  "exclude": [\n    "tests/**"\n  ],\n  "include": [\n    "**/*.py"\n  ]\n}\n',
        "structural.json": write_model(generate_structural(CODE)).encode(),
    }


def test_init_then_commit_checks_aligned(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, {**CODE, "tests/test_app.py": "def test_x():\n    pass\n"})
    _run(repo, monkeypatch, capsysbinary, "init")
    _commit(repo, "add models")

    code, _ = _run(repo, monkeypatch, capsysbinary, "check")

    assert code == 0


def test_init_refuses_existing_models_unless_forced(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)
    (repo / "models").mkdir()
    (repo / "models" / "scope.json").write_bytes(b"hand made\n")

    refused, _ = _run(repo, monkeypatch, capsysbinary, "init")
    kept = (repo / "models" / "scope.json").read_bytes()
    forced, _ = _run(repo, monkeypatch, capsysbinary, "init", "--force")

    assert (refused, kept) == (1, b"hand made\n")
    assert forced == 0
    assert (repo / "models" / "scope.json").read_bytes() == write_model(SCOPE).encode()


def test_two_inits_give_identical_bytes(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)
    _run(repo, monkeypatch, capsysbinary, "init")
    first = {p.name: p.read_bytes() for p in (repo / "models").iterdir()}

    _run(repo, monkeypatch, capsysbinary, "init", "--force")

    assert {p.name: p.read_bytes() for p in (repo / "models").iterdir()} == first


def test_init_from_a_subfolder_writes_the_top_level_models(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)

    code, _ = _run(repo / "src", monkeypatch, capsysbinary, "init")

    assert code == 0
    assert sorted(p.name for p in (repo / "models").iterdir()) == list(check.MODEL_FILES)
    assert not (repo / "src" / "models").exists()


NOTICE = (
    'drifter: wrote "/models/ ana@x.com" to {file}; GitHub accepts an email there only if it belongs to a '
    "GitHub account, and not for managed users\n"
)


def _init(repo, monkeypatch, capsysbinary, *args):
    # runs drifter init in repo and returns its exit code and stderr text
    monkeypatch.chdir(repo)
    code = cli.main(["init", *args])
    return code, capsysbinary.readouterr().err.decode()


def test_init_writes_the_admin_rule_first_for_its_runner(tmp_path, monkeypatch, capsysbinary):
    # names the person who runs init, lowercased, as the first rules admin, in the admin rule
    # written before the proposed rules (OWN-5)
    repo = _code_repo(tmp_path, CODE)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "Ana@X.com"], check=True)

    code, _ = _init(repo, monkeypatch, capsysbinary)

    assert code == 0
    assert json.loads((repo / "models/ownership.json").read_bytes())["rules"] == [
        {"owners": ["ana@x.com"], "pattern": "models/ownership.json"},
        {"owners": ["ana@x.com"], "pattern": "src/app.py"},
    ]


def test_init_writes_the_models_line_in_a_new_github_codeowners_and_says_what_github_accepts(
    tmp_path, monkeypatch, capsysbinary
):
    # protects /models on GitHub from the first commit, and says when GitHub accepts the email (OWN-5)
    repo = _code_repo(tmp_path, CODE)

    code, err = _init(repo, monkeypatch, capsysbinary)

    assert code == 0
    assert (repo / ".github/CODEOWNERS").read_bytes() == b"/models/ ana@x.com\n"
    assert err == NOTICE.format(file=".github/CODEOWNERS")


def test_init_appends_to_an_existing_codeowners_keeping_every_line(tmp_path, monkeypatch, capsysbinary):
    # adds the line to the CODEOWNERS file GitHub already reads, rather than a new one that would hide it
    repo = _code_repo(tmp_path, CODE)
    (repo / "CODEOWNERS").write_bytes(b"* @team\n/docs/ @writers")

    code, err = _init(repo, monkeypatch, capsysbinary)

    assert code == 0
    assert (repo / "CODEOWNERS").read_bytes() == b"* @team\n/docs/ @writers\n/models/ ana@x.com\n"
    assert not (repo / ".github").exists()
    assert err == NOTICE.format(file="CODEOWNERS")


def test_init_force_adds_no_second_models_line(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)
    _init(repo, monkeypatch, capsysbinary)

    code, err = _init(repo, monkeypatch, capsysbinary, "--force")

    assert code == 0
    assert (repo / ".github/CODEOWNERS").read_bytes() == b"/models/ ana@x.com\n"
    assert err == ""


def test_init_leaves_a_codeowners_with_a_models_line_alone(tmp_path, monkeypatch, capsysbinary):
    # keeps an owner of /models a team already named. A guard: green before and after.
    repo = _code_repo(tmp_path, CODE)
    (repo / ".github").mkdir()
    (repo / ".github/CODEOWNERS").write_bytes(b"/models/  @leads\n")

    code, _ = _init(repo, monkeypatch, capsysbinary)

    assert code == 0
    assert (repo / ".github/CODEOWNERS").read_bytes() == b"/models/  @leads\n"


def test_init_without_a_git_email_refuses_with_exit_1_and_writes_nothing(tmp_path, monkeypatch, capsysbinary):
    # refuses with the code of init's other refusal: with no email there is no first rules admin (OWN-5)
    repo = _code_repo(tmp_path, CODE)
    subprocess.run(["git", "-C", str(repo), "config", "--unset", "user.email"], check=True)
    (tmp_path / "empty.gitconfig").write_bytes(b"")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "empty.gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")

    code, err = _init(repo, monkeypatch, capsysbinary)

    assert code == 1
    assert err == "drifter: set git user.email; init names you as the first rules admin\n"
    assert not (repo / "models").exists()
    assert not (repo / ".github").exists()


def test_update_accepts_drift_and_keeps_hand_edits(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)
    _run(repo, monkeypatch, capsysbinary, "init")
    ownership = b'{"rules": [{"pattern": "src/**", "owners": ["ana@x.com", "bo@x.com"]}], "schema_version": 1}'
    scope = b'{"include": ["**/*.py"], "exclude": ["tests/**", "docs/**"]}'
    (repo / "models" / "ownership.json").write_bytes(ownership)
    (repo / "models" / "scope.json").write_bytes(scope)
    (repo / "src" / "app.py").write_text(CODE["src/app.py"] + "\n\ndef refund(amount):\n    return -amount\n")
    _commit(repo, "add refund and hand-edit models")
    drifted, _ = _run(repo, monkeypatch, capsysbinary, "check")

    code, _ = _run(repo, monkeypatch, capsysbinary, "update")
    _commit(repo, "accept refund")
    aligned, _ = _run(repo, monkeypatch, capsysbinary, "check")

    assert (drifted, code, aligned) == (1, 0, 0)
    assert (repo / "models" / "ownership.json").read_bytes() == ownership
    assert (repo / "models" / "scope.json").read_bytes() == scope


# --------------------------------------------------------------- the behavioral model (#31)

MACHINE = {"src/order.py": (
    "class Order:\n"
    "    def advance(self):\n"
    "        if self.status == 'open':\n"
    "            self.status = 'paid'\n"
)}

# adds one elif moving self.status to a new string state, with no structural change
NEW_STATE = MACHINE["src/order.py"] + (
    "        elif self.status == 'paid':\n"
    "            self.status = 'shipped'\n"
)


def test_a_new_elif_state_is_one_added_state_and_one_added_transition(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, MACHINE)
    _run(repo, monkeypatch, capsysbinary, "init")
    _commit(repo, "add models")
    (repo / "src" / "order.py").write_text(NEW_STATE)
    _commit(repo, "ship paid orders")

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert code == 1
    answer = json.loads(out)
    assert (answer["structural"], answer["ownership"]) == ([], [])
    assert answer["behavioral"] == [
        {"change": "ADDED", "file": "src/order.py", "kind": "state",
         "id": 'state:["src/order.py","order:Order","self.status","shipped"]'},
        {"change": "ADDED", "file": "src/order.py", "kind": "transition",
         "id": 'transition:["src/order.py","order:Order.advance",'
               '"state:[\\"src/order.py\\",\\"order:Order\\",\\"self.status\\",\\"paid\\"]",'
               '"state:[\\"src/order.py\\",\\"order:Order\\",\\"self.status\\",\\"shipped\\"]"]'},
    ]


def test_a_hand_edit_to_behavioral_json_is_drift(tmp_path, monkeypatch, capsysbinary):
    # guards the "a person" row of "Who writes /models": at the default volatility, 1 (Exact),
    # a hand edit that removes a state the code still makes is drift
    repo = _code_repo(tmp_path, MACHINE)
    _run(repo, monkeypatch, capsysbinary, "init")
    _commit(repo, "add models")
    path = repo / "models" / "behavioral.json"
    model = json.loads(path.read_bytes())
    model["states"] = [s for s in model["states"] if s["value"] != "paid"]
    path.write_bytes(write_model(model).encode())
    _commit(repo, "hand-edit behavioral.json")

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert code == 1
    answer = json.loads(out)
    assert answer["aligned"] is False
    assert (answer["structural"], answer["ownership"]) == ([], [])
    assert answer["behavioral"] == [
        {"change": "ADDED", "file": "src/order.py", "kind": "state",
         "id": 'state:["src/order.py","order:Order","self.status","paid"]'},
    ]


def test_update_regenerates_behavioral_as_init_writes_it(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, MACHINE)
    _run(repo, monkeypatch, capsysbinary, "init")
    _commit(repo, "add models")
    (repo / "src" / "order.py").write_text(NEW_STATE)
    _commit(repo, "ship paid orders")
    _run(repo, monkeypatch, capsysbinary, "init", "--force")
    initialised = (repo / "models" / "behavioral.json").read_bytes()
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "--", "models"], check=True)

    code, _ = _run(repo, monkeypatch, capsysbinary, "update")

    assert code == 0
    assert (repo / "models" / "behavioral.json").read_bytes() == initialised
    assert b'"shipped"' in initialised


def test_update_replaces_a_broken_structural_model(tmp_path, monkeypatch, capsysbinary):
    repo = _code_repo(tmp_path, CODE)
    _run(repo, monkeypatch, capsysbinary, "init")
    (repo / "models" / "structural.json").write_bytes(b"not json")
    _commit(repo, "break structural.json")

    code, _ = _run(repo, monkeypatch, capsysbinary, "update")

    assert code == 0
    assert (repo / "models" / "structural.json").read_bytes() == write_model(generate_structural(CODE)).encode()


def test_the_package_installs_the_schema_validator_and_ships_the_schemas():
    # pins what pip install -e . gives the CLI, so it validates as the service does
    pyproject = tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text())

    assert "jsonschema" in pyproject["project"]["dependencies"]
    assert "*.schema.json" in pyproject["tool"]["setuptools"]["package-data"]["models"]


# ------------------------------------------------------------- scope.json's verbosity level (E02)

# two modules, one importing the other, so a level below MEMBERS has something to drop
LADDER_CODE = {
    "src/shop/models.py": "class Base:\n    def save(self):\n        pass\n",
    "src/shop/orders.py": "from shop.models import Base\n\n\nclass Order(Base):\n    pass\n",
}


def _level_repo(path, level, code=None):
    # commits code and a /models generated at one level, with that level declared in scope.json,
    # which is what a repository looks like after init or update at that level
    files = code or LADDER_CODE
    scope = {**SCOPE, "verbosity": level}
    models = {
        "models/behavioral.json": {"schema_version": 1, "states": [], "transitions": []},
        "models/ownership.json": NO_RULES,
        "models/scope.json": scope,
        "models/structural.json": generate_structural(files, level),
    }
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    for name, text in {**files, **{k: write_model(v) for k, v in models.items()}}.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_bytes(text.encode())
    _commit(path, "first")
    return path


def test_a_check_at_a_lowered_level_is_aligned(tmp_path, monkeypatch, capsysbinary):
    # the level the commit declares is the level the check regenerates at. Without that, the fresh
    # model comes back at level 4 and every class and method the level dropped reads as REMOVED.
    repo = _level_repo(tmp_path, 1)

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert json.loads(out)["aligned"] is True
    assert code == 0


@pytest.mark.parametrize("level", [1, 2, 3, 4])
def test_every_level_checks_aligned_against_its_own_models(tmp_path, monkeypatch, capsysbinary, level):
    repo = _level_repo(tmp_path / str(level), level)

    code, _ = _check(repo, monkeypatch, capsysbinary)

    assert code == 0


def test_a_lowered_level_still_sees_drift_in_what_it_keeps(tmp_path, monkeypatch, capsysbinary):
    # the level trims what is described, it does not stop the check: a new module is still drift
    repo = _level_repo(tmp_path, 1)
    (repo / "src" / "shop" / "billing.py").write_bytes(b"from shop.models import Base\n")
    _commit(repo, "add a module")

    code, out = _check(repo, monkeypatch, capsysbinary)

    added = [d["id"] for d in json.loads(out)["structural"] if d["change"] == "ADDED"]
    assert "shop.billing" in added
    assert code == 1


@pytest.mark.parametrize("bad", [0, 5, True, "high", [1], {"level": 1}, None])
def test_a_level_outside_the_ladder_gives_no_verdict(tmp_path, monkeypatch, capsysbinary, bad):
    # an unreadable level is INVALID_MODELS, like any other unreadable scope.json, and never a pass
    repo = _level_repo(tmp_path / str(hash(str(bad))), 1)
    (repo / "models" / "scope.json").write_bytes(write_model({**SCOPE, "verbosity": bad}).encode())
    _commit(repo, "break the level")

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert json.loads(out)["drift_error"]["code"] == "INVALID_MODELS"
    assert code == 2


def test_a_scope_level_of_3_0_is_invalid_models(tmp_path, monkeypatch, capsysbinary):
    # JSON Schema would take 3.0 for the integer 3, so the level must still be refused, never defaulted
    scope = write_model({**SCOPE, "verbosity": 3.0})

    error = _no_verdict(tmp_path, monkeypatch, capsysbinary, {}, {"models/scope.json": scope})

    assert error["code"] == "INVALID_MODELS"
    assert "models/scope.json" in error["message"] and "verbosity" in error["message"]


def test_an_unknown_scope_key_is_accepted(tmp_path, monkeypatch, capsysbinary):
    # a key this build does not know is left alone, as it always was, so no scope.json that passes today fails
    repo = _repo(tmp_path, CODE)
    (repo / "models" / "scope.json").write_bytes(write_model({**SCOPE, "note": "kept"}).encode())
    _commit(repo, "add a key")

    check.local_sources(repo)
    code, _ = _check(repo, monkeypatch, capsysbinary)

    assert code == 0


def test_init_on_a_scope_whose_include_is_not_a_list_is_invalid_models(tmp_path, monkeypatch, capsysbinary):
    # init reads a committed scope.json and checks its shape against scope.schema.json, as a check does
    repo = _code_repo(tmp_path, CODE)
    (repo / "models").mkdir()
    (repo / "models" / "scope.json").write_bytes(write_model({"include": "**/*.py"}).encode())
    _commit(repo, "a scope by hand")

    code, out = _run(repo, monkeypatch, capsysbinary, "init", "--force")

    assert json.loads(out)["drift_error"]["code"] == "INVALID_MODELS"
    assert code == 2


def test_update_on_a_scope_whose_include_is_not_a_list_is_invalid_models(tmp_path, monkeypatch, capsysbinary):
    # update reads only the committed scope.json and checks its shape against scope.schema.json too
    repo = _repo(tmp_path, CODE)
    (repo / "models" / "scope.json").write_bytes(write_model({"include": "**/*.py"}).encode())
    _commit(repo, "break the scope")

    code, out = _run(repo, monkeypatch, capsysbinary, "update")

    assert json.loads(out)["drift_error"]["code"] == "INVALID_MODELS"
    assert code == 2


def test_a_missing_schema_file_is_an_error_not_invalid_models(tmp_path, monkeypatch):
    # a schema missing from the installed package is our packaging fault, not the repository's, so it
    # fails loudly as an unexpected error instead of skipping the check or blaming /models
    repo = _repo(tmp_path / "repo", CODE)
    package = tmp_path / "models"
    package.mkdir()
    for schema in (Path(check.__file__).parents[1] / "models").glob("*.schema.json"):
        if schema.name != "scope.schema.json":
            (package / schema.name).write_bytes(schema.read_bytes())
    monkeypatch.setattr(check.resources, "files", lambda _: package)

    with pytest.raises(Exception) as raised:
        check.local_sources(repo)

    assert not isinstance(raised.value, check.DriftError)


def test_every_declared_parameter_is_read_validated_and_defaulted(tmp_path, monkeypatch, capsysbinary):
    # the seam a second parameter plugs into: one declaration decides what scope.json may hold, and
    # the reader and the check both work from it, so a parameter cannot be half-added
    for key, (default, allowed) in check.PARAMETERS.items():
        assert allowed, f"{key} allows no value"
        assert default in allowed, f"{key}'s default is not one of its allowed values"
        # the reader answers for a scope that declares nothing, and for each allowed value
        assert check.parameters_of({})[key] == default
        for value in allowed:
            assert check.parameters_of({key: value})[key] == value
        # a value outside the declaration is no verdict through the check, and the default
        # through the reader, which the page relies on
        scope = write_model({**SCOPE, key: "not a value this build allows"})
        error = _no_verdict(tmp_path / key, monkeypatch, capsysbinary, {}, {"models/scope.json": scope})
        assert error["code"] == "INVALID_MODELS"
        assert check.parameters_of({key: "not a value this build allows"})[key] == default


def test_the_declaration_covers_both_parameters_and_their_owners_agree():
    # verbosity's allowed values are the generator's own ladder, volatility's are the tolerance
    # table's, so neither can name a level its owner does not hold
    assert set(check.PARAMETERS) == {"verbosity", "volatility"}
    assert check.PARAMETERS["verbosity"] == (4, (1, 2, 3, 4))
    assert sorted(KEPT_KINDS) == list(check.PARAMETERS["verbosity"][1])
    assert check.PARAMETERS["volatility"] == (check.EXACT, (1, 2, 3, 4))
    assert sorted(check.TOLERATED) == list(check.PARAMETERS["volatility"][1])
    # the default tolerates nothing, which is what keeps every committed answer where it was
    assert check.TOLERATED[check.EXACT] == 0


# ------------------------------------------------- scope.json's volatility: how strict drift is

# five functions, so a commit can add a known number of elements and cross a tolerance
VOLATILE_CODE = {"src/app.py": "".join(f"def f{n}(x):\n    return x\n\n\n" for n in range(5))}


def _volatility_repo(path, level=None):
    # a repository aligned at its own level, with volatility declared where one is given
    scope = dict(SCOPE) if level is None else {**SCOPE, "volatility": level}
    models = {
        "models/behavioral.json": {"schema_version": 1, "states": [], "transitions": []},
        "models/ownership.json": NO_RULES,
        "models/scope.json": scope,
        "models/structural.json": generate_structural(VOLATILE_CODE),
    }
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    for name, text in {**VOLATILE_CODE, **{k: write_model(v) for k, v in models.items()}}.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_bytes(text.encode())
    _commit(path, "first")
    return path


def _add_functions(repo, count, start=100):
    # adds count functions, which is count ADDED elements and nothing else
    extra = "".join(f"def g{n}(x):\n    return x\n\n\n" for n in range(start, start + count))
    (repo / "src" / "app.py").write_bytes((VOLATILE_CODE["src/app.py"] + extra).encode())
    _commit(repo, f"add {count}")


@pytest.mark.parametrize("level, added, tolerated", [
    (None, 1, False),   # no level declared is EXACT, so one change is drift, as it always was
    (1, 1, False),      # EXACT tolerates nothing
    (2, 3, True),       # LIGHT tolerates three
    (2, 4, False),      # and not a fourth
    (3, 9, True),       # MODERATE is the human's "fewer than ten"
    (3, 10, False),     # ten is not fewer than ten
    (4, 29, True),      # LOOSE tolerates twenty-nine
])
def test_volatility_decides_how_many_changes_count_as_drift(
    tmp_path, monkeypatch, capsysbinary, level, added, tolerated
):
    repo = _volatility_repo(tmp_path / f"v{level}-{added}", level)
    _add_functions(repo, added)

    code, out = _check(repo, monkeypatch, capsysbinary)

    body = json.loads(out)
    # aligned is the contract's fact and is false with any difference listed (VOL-1); the level
    # decides only within_tolerance, and the exit code follows it
    assert body["aligned"] is False
    assert body["within_tolerance"] is tolerated
    assert code == (0 if tolerated else 1)
    # tolerated or not, every difference is still reported
    assert len(body["structural"]) == added


def test_a_tolerated_change_is_still_an_ownership_violation(tmp_path, monkeypatch, capsysbinary):
    # volatility is about drift, not about who may change what, so it never excuses a violation
    owned = {"rules": [{"owners": ["ana@x.com"], "pattern": "src/app.py"}], "schema_version": 1}
    repo = _volatility_repo(tmp_path, 4)
    (repo / "models" / "ownership.json").write_bytes(write_model(owned).encode())
    _commit(repo, "own it")
    extra = VOLATILE_CODE["src/app.py"] + "def late(x):\n    return x\n"
    (repo / "src" / "app.py").write_bytes(extra.encode())
    _commit(repo, "a stranger edits", author="bob@x.com")

    code, out = _check(repo, monkeypatch, capsysbinary)

    body = json.loads(out)
    assert body["ownership"], "the violation must still be reported"
    assert body["aligned"] is False
    assert body["within_tolerance"] is False
    assert code == 1


@pytest.mark.parametrize("bad", [0, 5, True, "loose", None])
def test_a_volatility_outside_the_ladder_gives_no_verdict(tmp_path, monkeypatch, capsysbinary, bad):
    repo = _volatility_repo(tmp_path / str(hash(str(bad))))
    (repo / "models" / "scope.json").write_bytes(write_model({**SCOPE, "volatility": bad}).encode())
    _commit(repo, "break the level")

    code, out = _check(repo, monkeypatch, capsysbinary)

    assert json.loads(out)["drift_error"]["code"] == "INVALID_MODELS"
    assert code == 2


@pytest.mark.parametrize("level", [1, 2, 3])
def test_init_sets_the_level_before_the_first_model_and_checks_aligned(
    tmp_path, monkeypatch, capsysbinary, level
):
    # the human's semantic of 2026-11-22: the level is chosen before the initial model is
    # generated, so the first baseline is already at it and needs no lowering afterwards
    repo = _code_repo(tmp_path / str(level), LADDER_CODE)

    written, _ = _run(repo, monkeypatch, capsysbinary, "init", "--verbosity", str(level))
    _commit(repo, "commit the models")
    checked, out = _check(repo, monkeypatch, capsysbinary)

    scope = json.loads((repo / "models" / "scope.json").read_bytes())
    assert (written, checked) == (0, 0)
    assert scope["verbosity"] == level
    assert json.loads(out)["aligned"] is True


def test_init_at_the_default_level_writes_the_bytes_it_always_wrote(
    tmp_path, monkeypatch, capsysbinary
):
    # the Epic's own promise: a repository that asks for no level sees no change at all, scope.json
    # included, so no verbosity key is written and nothing a golden holds moves
    plain = _code_repo(tmp_path / "plain", CODE)
    asked = _code_repo(tmp_path / "asked", CODE)

    _run(plain, monkeypatch, capsysbinary, "init")
    _run(asked, monkeypatch, capsysbinary, "init", "--verbosity", "4")

    for name in check.MODEL_FILES:
        assert (plain / "models" / name).read_bytes() == (asked / "models" / name).read_bytes()
    assert json.loads((plain / "models" / "scope.json").read_bytes()) == SCOPE


def test_init_refuses_a_level_outside_the_ladder(tmp_path, monkeypatch, capsysbinary):
    # argparse refuses it before any model is generated, so the folder is left untouched
    repo = _code_repo(tmp_path, CODE)

    with pytest.raises(SystemExit) as exit_code:
        _run(repo, monkeypatch, capsysbinary, "init", "--verbosity", "5")

    assert exit_code.value.code == 2
    assert not (repo / "models").exists()


def test_update_with_a_level_changes_it_and_rebaselines_in_one_commit(
    tmp_path, monkeypatch, capsysbinary
):
    # update reads the scope committed at the commit, so a level edited only in the working tree
    # would regenerate at the old one. The flag changes the level and the models together, which is
    # one commit instead of two, the first of them deliberately red.
    repo = _level_repo(tmp_path, 4)

    code, _ = _run(repo, monkeypatch, capsysbinary, "update", "--verbosity", "1")
    _commit(repo, "down to level 1")
    checked, out = _check(repo, monkeypatch, capsysbinary)

    scope = json.loads((repo / "models" / "scope.json").read_bytes())
    kinds = {n["kind"] for n in json.loads((repo / "models" / "structural.json").read_bytes())["nodes"]}
    assert (code, checked) == (0, 0)
    assert scope["verbosity"] == 1
    assert kinds == {"module"}
    assert json.loads(out)["aligned"] is True


def test_update_without_a_level_leaves_the_scope_alone(tmp_path, monkeypatch, capsysbinary):
    # the flag alone decides whether the level changes: without it update writes the two models and
    # nothing else, as it always has
    repo = _level_repo(tmp_path, 2)
    before = (repo / "models" / "scope.json").read_bytes()

    code, _ = _run(repo, monkeypatch, capsysbinary, "update")

    assert code == 0
    assert (repo / "models" / "scope.json").read_bytes() == before


def test_update_at_a_changed_level_redefines_the_baseline(tmp_path, monkeypatch, capsysbinary):
    # the human's semantic of 2026-11-22: a person edits the level and runs update, and what update
    # writes is the new baseline, so the check straight after it reports nothing
    repo = _level_repo(tmp_path, 4)
    (repo / "models" / "scope.json").write_bytes(write_model({**SCOPE, "verbosity": 1}).encode())
    _commit(repo, "lower the level")

    drifted, _ = _check(repo, monkeypatch, capsysbinary)
    updated, _ = _run(repo, monkeypatch, capsysbinary, "update")
    _commit(repo, "regenerate at the new level")
    aligned, out = _check(repo, monkeypatch, capsysbinary)

    # before the update the models are still at level 4, which is drift by itself (spec 263-264)
    assert drifted == 1
    assert (updated, aligned) == (0, 0)
    assert json.loads(out)["aligned"] is True
    kinds = {n["kind"] for n in json.loads((repo / "models" / "structural.json").read_bytes())["nodes"]}
    assert kinds == {"module"}


def _lower_and_update(repo, monkeypatch, capsysbinary, code=None):
    # pushes an optional change to the code, the level lowered to 1 and the models update writes
    # from them, and returns the push's base: update reads the committed tree, so two commits
    base = _sha(repo)
    for name, text in (code or {}).items():
        (repo / name).write_bytes(text.encode())
    (repo / "models" / "scope.json").write_bytes(write_model({**SCOPE, "verbosity": 1}).encode())
    _commit(repo, "lower the level")
    _run(repo, monkeypatch, capsysbinary, "update")
    _commit(repo, "regenerate at the new level")
    return base


def test_adding_a_function_and_lowering_the_level_in_one_commit_is_red(tmp_path, monkeypatch, capsysbinary):
    # gap G4 for verbosity: the push is also judged at the base's level, so the level it lowers does
    # not hide the function it adds (W0-7, D8.2 = a; E21-a)
    repo = _level_repo(tmp_path, 4)
    models_py = LADDER_CODE["src/shop/models.py"] + "\n\ndef helper():\n    return 1\n"
    base = _lower_and_update(repo, monkeypatch, capsysbinary, {"src/shop/models.py": models_py})

    code, out = _check(repo, monkeypatch, capsysbinary, "--base", base)

    structural = json.loads(out)["structural"]
    assert code == 1
    assert [d["change"] for d in structural] == ["ADDED"]
    assert structural[0]["file"] == "src/shop/models.py"


def test_lowering_the_level_alone_exits_0(tmp_path, monkeypatch, capsysbinary):
    # lowering the level in its own push hides nothing: the code matches the base's model at the
    # base's level. A guard: green before and after.
    repo = _level_repo(tmp_path, 4)
    base = _lower_and_update(repo, monkeypatch, capsysbinary)

    code, out = _check(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 0
    assert json.loads(out)["aligned"] is True


def test_lowering_the_level_with_a_body_only_change_exits_0(tmp_path, monkeypatch, capsysbinary):
    # a level drop is red only when a model changes, never for a body the models do not describe
    # (E21-a). A guard: green before and after.
    repo = _level_repo(tmp_path, 4)
    models_py = LADDER_CODE["src/shop/models.py"].replace("pass", "return 1")
    base = _lower_and_update(repo, monkeypatch, capsysbinary, {"src/shop/models.py": models_py})

    code, _ = _check(repo, monkeypatch, capsysbinary, "--base", base)

    assert code == 0


def test_a_broken_structural_json_at_the_base_when_lowering_the_level_is_invalid_models(
    tmp_path, monkeypatch, capsysbinary,
):
    # the base's structural model is read only when the level drops, and a broken one gives no
    # verdict naming the base, as OWN-1 and E21-b rule for the other base files
    repo = _level_repo(tmp_path, 4)
    (repo / "models" / "structural.json").write_bytes(b"{not json")
    _commit(repo, "break the model")
    base = _sha(repo)
    (repo / "models" / "structural.json").write_bytes(write_model(generate_structural(LADDER_CODE, 1)).encode())
    (repo / "models" / "scope.json").write_bytes(write_model({**SCOPE, "verbosity": 1}).encode())
    _commit(repo, "lower the level and repair the model")

    code, out = _check(repo, monkeypatch, capsysbinary)

    error = json.loads(out)["drift_error"]
    assert (code, error["code"]) == (2, "INVALID_MODELS")
    assert error["message"].startswith(f"models/structural.json at the base {base}: models/structural.json")


def _crash(path, monkeypatch, capsysbinary, *args):
    # runs one drifter command in path and returns its exit code, stdout and stderr bytes
    monkeypatch.chdir(path)
    code = cli.main(list(args))
    captured = capsysbinary.readouterr()
    return code, captured.out, captured.err


def test_an_unknown_commit_exits_2_with_one_line_and_no_traceback(tmp_path, monkeypatch, capsysbinary):
    # a git failure is no verdict, never drift: one line naming git's error, nothing on stdout (CLI-1)
    repo = _repo(tmp_path / "repo", CODE)

    code, out, err = _crash(repo, monkeypatch, capsysbinary, "check", "nosuchcommit")

    assert (code, out) == (2, b"")
    assert err.startswith(b"drifter: git failed: ") and err.count(b"\n") == 1
    assert b"Traceback" not in err


@pytest.mark.parametrize("command", ["check", "init", "update"])
def test_a_folder_that_is_no_checkout_exits_2_with_one_line(tmp_path, monkeypatch, capsysbinary, command):
    # check, init and update on a plain folder end the same way, and none writes a models folder (CLI-1)
    plain = tmp_path / "plain"
    plain.mkdir()

    code, out, err = _crash(tmp_path, monkeypatch, capsysbinary, command, "--repo", str(plain))

    assert (code, out) == (2, b"")
    assert err.startswith(b"drifter: git failed: ") and err.count(b"\n") == 1
    assert not (plain / "models").exists()


def test_a_path_that_is_not_utf8_exits_2_with_one_line(tmp_path, monkeypatch, capsysbinary):
    # a committed path that is not UTF-8 reaches the answer as a lone surrogate, which cannot be printed;
    # the blob goes in through git's index, so no file system has to hold the name
    repo = _code_repo(tmp_path, CODE)
    assert _run(repo, monkeypatch, capsysbinary, "init")[0] == 0
    _commit(repo, "models")
    blob = subprocess.run(
        ["git", "-C", str(repo), "hash-object", "-w", "--stdin"], input=b"x = 1\n", capture_output=True, check=True
    ).stdout.strip()
    entry = b"100644 " + blob + b"\tsrc/bad\xff.py\n"
    subprocess.run(["git", "-C", str(repo), "update-index", "--index-info"], input=entry, check=True)
    subprocess.run([*_git(repo, "ana@x.com"), "commit", "-q", "-m", "bad path"], check=True)

    code, out, err = _crash(repo, monkeypatch, capsysbinary, "check")

    assert (code, out) == (2, b"")
    assert err.startswith(b"drifter: UnicodeEncodeError: ") and err.count(b"\n") == 1


def test_a_closed_stdout_exits_2_with_one_line(tmp_path):
    # a reader that closed stdout before the answer is written still gets exit 2 and one line, and
    # Python's shutdown does not report the failed flush again
    repo = _repo(tmp_path / "repo", CODE)
    read, write = os.pipe()
    os.close(read)
    env = {**os.environ, "PYTHONPATH": str(Path(cli.__file__).parents[1])}
    try:
        done = subprocess.run(
            [sys.executable, "-m", "drifter.cli", "check"], cwd=repo, stdout=write, stderr=subprocess.PIPE, env=env
        )
    finally:
        os.close(write)

    assert done.returncode == 2
    assert done.stderr.startswith(b"drifter: BrokenPipeError") and done.stderr.count(b"\n") == 1


def test_a_git_failure_names_git_s_error_line_not_its_hint():
    # git prints advice after its error; the line names the error, not the command it suggests
    stderr = (
        b"fatal: detected dubious ownership in repository at '/r'\n"
        b"To add an exception for this directory, call:\n"
        b"\n"
        b"\tgit config --global --add safe.directory /r\n"
    )
    failed = subprocess.CalledProcessError(128, ["git", "-C", "/r", "rev-parse"], stderr=stderr)

    assert cli._failure(failed) == "git failed: fatal: detected dubious ownership in repository at '/r'"


def test_any_other_error_exits_2_with_one_line_naming_its_type(tmp_path, monkeypatch, capsysbinary):
    # the error of T05, or any other exception, is no verdict too: its type and text on one line
    repo = _repo(tmp_path / "repo", CODE)

    def recurse(_sources):
        raise RecursionError("maximum recursion depth exceeded")

    monkeypatch.setattr(cli, "answer", recurse)

    code, out, err = _crash(repo, monkeypatch, capsysbinary, "check")

    assert (code, out, err) == (2, b"", b"drifter: RecursionError: maximum recursion depth exceeded\n")


# ------------------------------------------------- init and update write nothing through a link (T20)

# skips the symlink tests where an ordinary user cannot make a symlink; CI runs them
SYMLINK_TEST = pytest.mark.skipif(sys.platform == "win32", reason="a symlink test: not on Windows, proven in CI")
# gives the line init and update print to stderr when they refuse a link
REFUSED = "drifter: {} is a link; init and update write nothing through a link\n"


def _tree(root):
    # maps each path under root to a link's target, a file's bytes or None for a folder, following no link
    tree = {}
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            path = Path(folder, name)
            if path.is_symlink() or path.is_junction():
                tree[path] = os.readlink(path)
            else:
                tree[path] = None if path.is_dir() else path.read_bytes()
    return tree


def _refused(tmp_path, monkeypatch, capsysbinary, repo, *args):
    # runs one drifter command in repo and returns its exit code, its stderr and whether nothing
    # under tmp_path, the checkout and the outside folder alike, changed
    before = _tree(tmp_path)
    monkeypatch.chdir(repo)
    code = cli.main(list(args))
    return code, capsysbinary.readouterr().err.decode(), _tree(tmp_path) == before


@SYMLINK_TEST
def test_update_refuses_a_model_file_linked_outside_the_checkout(tmp_path, monkeypatch, capsysbinary):
    # a repository commits models/structural.json as a link to a file outside the checkout
    repo = _code_repo(tmp_path / "repo", CODE)
    _run(repo, monkeypatch, capsysbinary, "init")
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"not yours\n")
    (repo / "models" / "structural.json").unlink()
    (repo / "models" / "structural.json").symlink_to(outside)
    _commit(repo, "models with a link")

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "update")

    assert (code, err, unchanged) == (1, REFUSED.format("models/structural.json"), True)


@SYMLINK_TEST
def test_init_force_refuses_a_model_file_linked_outside_the_checkout(tmp_path, monkeypatch, capsysbinary):
    # --force lifts the "exists" guard, which a link to an existing file trips, but never the link check
    repo = _code_repo(tmp_path / "repo", CODE)
    _run(repo, monkeypatch, capsysbinary, "init")
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"not yours\n")
    (repo / "models" / "structural.json").unlink()
    (repo / "models" / "structural.json").symlink_to(outside)

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "init", "--force")

    assert (code, err, unchanged) == (1, REFUSED.format("models/structural.json"), True)


@SYMLINK_TEST
def test_init_refuses_models_linked_to_an_empty_outside_folder(tmp_path, monkeypatch, capsysbinary):
    # no model file exists through the link, so the "exists" guard passes and only the link check stops it
    repo = _code_repo(tmp_path / "repo", CODE)
    (tmp_path / "outside").mkdir()
    (repo / "models").symlink_to(tmp_path / "outside", target_is_directory=True)

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "init")

    assert (code, err, unchanged) == (1, REFUSED.format("models"), True)


@SYMLINK_TEST
def test_init_refuses_a_dangling_link_and_creates_nothing(tmp_path, monkeypatch, capsysbinary):
    # exists() is false for a link whose target does not exist yet; is_symlink() is not
    repo = _code_repo(tmp_path / "repo", CODE)
    (repo / "models").mkdir()
    (repo / "models" / "structural.json").symlink_to(tmp_path / "outside.txt")

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "init")

    assert (code, err, unchanged) == (1, REFUSED.format("models/structural.json"), True)
    assert not (tmp_path / "outside.txt").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="a junction test: Windows only")
def test_init_refuses_models_as_a_junction_to_an_empty_outside_folder(tmp_path, monkeypatch, capsysbinary):
    # an ordinary Windows user can make a junction, so a cloned repository's tools can too
    repo = _code_repo(tmp_path / "repo", CODE)
    (tmp_path / "outside").mkdir()
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(repo / "models"), str(tmp_path / "outside")], check=True, capture_output=True
    )

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "init")

    assert (code, err, unchanged) == (1, REFUSED.format("models"), True)


@SYMLINK_TEST
def test_init_refuses_a_codeowners_linked_outside_the_checkout(tmp_path, monkeypatch, capsysbinary):
    # init appends its /models/ line to the CODEOWNERS file GitHub reads (OWN-5), so that path is checked too,
    # before /models is written, and a refusal leaves nothing half-written
    repo = _code_repo(tmp_path / "repo", CODE)
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"* @someone\n")
    (repo / ".github").mkdir()
    (repo / ".github" / "CODEOWNERS").symlink_to(outside)

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "init")

    assert (code, err, unchanged) == (1, REFUSED.format(".github/CODEOWNERS"), True)
    assert not (repo / "models").exists()


@SYMLINK_TEST
def test_init_refuses_a_github_folder_linked_outside_the_checkout(tmp_path, monkeypatch, capsysbinary):
    # with no CODEOWNERS file init would create .github/CODEOWNERS, inside whatever .github points to
    repo = _code_repo(tmp_path / "repo", CODE)
    (tmp_path / "outside").mkdir()
    (repo / ".github").symlink_to(tmp_path / "outside", target_is_directory=True)

    code, err, unchanged = _refused(tmp_path, monkeypatch, capsysbinary, repo, "init")

    assert (code, err, unchanged) == (1, REFUSED.format(".github"), True)
    assert not (repo / "models").exists()
