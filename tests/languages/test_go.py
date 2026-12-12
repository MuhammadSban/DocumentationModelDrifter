import json
import os
import subprocess
from pathlib import Path

import jsonschema
import pytest
import tree_sitter_go
from tree_sitter import Language

from drifter import check, cli
from models.behavioral_model import generate_behavioral
from models.common import ParseFailed
from models.extraction import _compile_query
from models.structural_model import generate_structural


ROOT = Path(__file__).resolve().parents[2]
PROTOTYPE = ROOT / "docs" / "research" / "language-engine-prototype"
ORDER = (PROTOTYPE / "samples" / "order.go").read_text(encoding="utf-8")
PATH = "shop/order.go"


def test_go_order_conforms_to_the_structural_schema():
    model = generate_structural({PATH: ORDER})
    schema = json.loads((ROOT / "Source" / "models" / "structural.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(model, schema)
    assert model["edges"] == []
    assert {node["id"]: (node["kind"], node.get("params")) for node in model["nodes"]} == {
        "./shop/order.go": ("module", None),
        "./shop/order.go:Entity": ("class", None),
        "./shop/order.go:Line": ("class", None),
        "./shop/order.go:Order": ("class", None),
        "./shop/order.go:Order.Cancel": ("method", ["reason", "code"]),
        "./shop/order.go:Order.Total": ("method", []),
        "./shop/order.go:Stack": ("class", None),
        "./shop/order.go:Stack.Push": ("method", ["item"]),
        "./shop/order.go:Notify": ("function", ["order", "channel"]),
    }
    assert generate_behavioral({PATH: ORDER}) == {"schema_version": 1, "states": [], "transitions": []}


def test_go_keeps_every_init_and_named_parameter():
    source = "package p\nfunc init() {}\nfunc init() {}\nfunc Send(a, b int, tail ...string) {}\n"
    nodes = generate_structural({"a.go": source})["nodes"]
    assert {node["id"]: node.get("params") for node in nodes} == {
        "./a.go": None, "./a.go:Send": ["a", "b", "tail"], "./a.go:init": [], "./a.go:init#2": [],
    }


@pytest.mark.parametrize(("source", "line"), [("package p\nfunc {", 2), ("\ud800", None)])
def test_go_syntax_error_names_the_file_and_scope(source, line):
    with pytest.raises(ParseFailed) as exc:
        generate_structural({"broken.go": source})
    assert exc.value.path == "broken.go"
    assert exc.value.line == line
    assert "scope.json" in str(exc.value)


def test_go_default_scope_keeps_existing_python_and_javascript_choices():
    paths = ["shop/order.go", "shop/order_test.go", "shop/testdata/input.go", "examples/demo.go",
             "pkg/vendor/pkg.go", "shop/order.test.extra.go", "main.py", "ui.js"]
    scope = check.default_scope(paths)
    assert check.in_scope(paths, scope) == ["main.py", "shop/order.go", "ui.js"]
    assert check.default_scope(["main.py", "shop/order_test.go"]) == check.DEFAULT_SCOPE
    assert check.in_scope(paths, {"include": ["**/*.py"]}) == ["main.py"]


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "core.autocrlf=false", *args],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()


def _commit(repo):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "fixture change")


def test_go_cli_reports_receiver_method_drift(tmp_path, capsysbinary, monkeypatch):
    repo = tmp_path / "shop"
    repo.mkdir()
    _git(repo, "init", "-qb", "main")
    _git(repo, "config", "user.name", "Go Fixture")
    _git(repo, "config", "user.email", "go@example.test")
    file = repo / "order.go"
    file.write_text(ORDER, encoding="utf-8")
    (repo / "order_test.go").write_text("intentionally invalid", encoding="utf-8")
    _commit(repo)

    assert cli.main(["init", "--repo", str(repo)]) == 0
    scope = json.loads((repo / "models" / "scope.json").read_text(encoding="utf-8"))
    assert check.in_scope(["order.go", "order_test.go"], scope) == ["order.go"]
    _commit(repo)
    assert cli.main(["check", "--repo", str(repo)]) == 0
    capsysbinary.readouterr()

    file.write_text(ORDER.replace("reason string, code int", "reason, note string, code int"), encoding="utf-8")
    _commit(repo)
    seen = []
    previous = check.extract_file

    def count(path, source):
        seen.append(path)
        return previous(path, source)

    monkeypatch.setattr(check, "extract_file", count)
    assert cli.main(["check", "--repo", str(repo)]) == 1
    answer = json.loads(capsysbinary.readouterr().out)
    assert answer["behavioral"] == answer["ownership"] == []
    assert answer["structural"] == [
        {"change": "MODIFIED", "file": "order.go", "id": "./order.go:Order.Cancel", "kind": "method"},
    ]
    assert seen == ["order.go"]


def test_go_declaration_coverage():
    grammar = Language(tree_sitter_go.language())
    declarations = {grammar.node_kind_for_id(i) for i in range(grammar.node_kind_count) if grammar.node_kind_is_named(i)}
    captured = {"package_clause", "function_declaration", "method_declaration", "type_declaration", "type_spec"}
    omitted = {"import_declaration", "const_declaration", "var_declaration", "type_parameter_declaration",
               "parameter_declaration", "variadic_parameter_declaration", "field_declaration",
               "field_declaration_list", "short_var_declaration"}
    assert {kind for kind in declarations if "declaration" in kind or kind in {"package_clause", "type_spec"}} == (
        captured | omitted
    )


def test_go_vocabulary_rejects_unknown_captures():
    grammar = Language(tree_sitter_go.language())
    with pytest.raises(ValueError, match="unknown structural query captures: invented"):
        _compile_query(grammar, "(function_declaration) @invented")


GO_REPOSITORIES = [
    (url.rsplit("/", 1)[-1], commit) for language, url, commit, _ in (
        line.split() for line in (PROTOTYPE / "repos.txt").read_text(encoding="utf-8").splitlines()
        if line.startswith("go ")
    )
]


@pytest.mark.parametrize("name,commit", GO_REPOSITORIES)
def test_go_reference_corpus_uses_production_extraction(name, commit):
    corpus = os.environ.get("DRIFTER_GO_CORPUS")
    if not corpus:
        pytest.skip("set DRIFTER_GO_CORPUS to the pinned Go checkouts")
    repo = Path(corpus) / name
    assert _git(repo, "rev-parse", "HEAD") == commit
    paths = _git(repo, "ls-files", "-z", "--", "*.go").split("\0")
    paths = check.in_scope(paths, check.default_scope(paths))
    assert paths
    model = generate_structural({path: (repo / path).read_text(encoding="utf-8") for path in paths})
    check._element_rule("structural.json", model)
    assert model["edges"] == []
    assert {node["file"] for node in model["nodes"] if node["kind"] == "module"} == set(paths)
