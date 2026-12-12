import json
import os
from pathlib import Path

import jsonschema
import pytest

from drifter import check, cli
from models.behavioral_model import generate_behavioral
from models.extraction import _compile_query, assemble
from models.structural_model import generate_structural
from tests.languages.test_go import _commit, _git


ROOT = Path(__file__).resolve().parents[2]
PROTOTYPE = ROOT / "docs" / "research" / "language-engine-prototype"
ORDER = (PROTOTYPE / "samples" / "order.php").read_text(encoding="utf-8")
SCHEMA = json.loads((ROOT / "Source" / "models" / "structural.schema.json").read_text(encoding="utf-8"))
ORDER_PATH = "shop/order.php"
BASE_PATH = "shop/base.php"
BASE = "<?php namespace Shop\\Base; class Entity {}"


def test_php_order_conforms_to_the_structural_schema():
    files = {ORDER_PATH: ORDER, BASE_PATH: BASE}
    model = generate_structural(files)
    jsonschema.validate(model, SCHEMA)
    assert {node["id"]: (node["kind"], node.get("params")) for node in model["nodes"]} == {
        "./shop/base.php": ("module", None),
        "./shop/base.php:Shop\\Base\\Entity": ("class", None),
        "./shop/order.php": ("module", None),
        "./shop/order.php:Shop\\Refundable": ("class", None),
        "./shop/order.php:Shop\\Refundable.refund": ("method", ["$amount"]),
        "./shop/order.php:Shop\\Order": ("class", None),
        "./shop/order.php:Shop\\Order.cancel": ("method", ["$reason", "$code"]),
        "./shop/order.php:Shop\\Order.find": ("method", ["$id"]),
        "./shop/order.php:Shop\\Order.refund": ("method", ["$amount"]),
        "./shop/order.php:Shop\\notify": ("function", ["$order", "$channel"]),
    }
    assert [(edge["kind"], edge["source"], edge["target"]) for edge in model["edges"]] == [
        ("imports", "./shop/order.php", "./shop/base.php"),
        ("inherits", "./shop/order.php:Shop\\Order", "./shop/base.php:Shop\\Base\\Entity"),
    ]
    assert generate_structural(dict(reversed(list(files.items())))) == model
    assert generate_behavioral(files) == {"schema_version": 1, "states": [], "transitions": []}


def test_php_scope_keeps_existing_language_choices():
    paths = ["app.php", "tests/broken.php", "src/vendor/broken.php", "app.js", "app.go", "app.py"]
    assert check.in_scope(paths, check.default_scope(paths)) == ["app.go", "app.js", "app.php", "app.py"]
    assert check.default_scope(["tests/broken.php"]) == check.DEFAULT_SCOPE
    assert check.in_scope(paths, {"include": ["**/*.py"]}) == ["app.py"]


def test_php_resolves_only_supported_and_unambiguous_references():
    source = r"""<?php
namespace Shop {
    use Shop\Base\Entity as ParentType;
    include '../common.php';
    require "base.php";
    require "other.php$name";
    require '../../escape.php';
    class Order extends parenttype {
        function cancel(int &$one, string ...$tail) {}
    }
    function outer() { function hidden() {} }
}
namespace Other {
    class Order extends \Shop\Order {}
}
"""
    files = {ORDER_PATH: source, BASE_PATH: BASE, "common.php": "<?php", "duplicate.php": BASE,
             "shop/other.php": "<?php"}
    model = generate_structural(files)
    nodes = {node["id"]: node for node in model["nodes"]}
    assert "./shop/order.php:Shop\\hidden" not in nodes
    assert nodes["./shop/order.php:Shop\\Order.cancel"]["params"] == ["$one", "$tail"]
    assert [(edge["kind"], edge["target"]) for edge in model["edges"]] == [
        ("imports", "./common.php"),
        ("imports", "./shop/base.php"),
        ("inherits", "./shop/order.php:Shop\\Order"),
    ]


def test_php_cli_init_check_drift_and_parse_failure(tmp_path, capsysbinary):
    repo = tmp_path / "shop"
    repo.mkdir()
    _git(repo, "init", "-qb", "main")
    _git(repo, "config", "user.name", "PHP Fixture")
    _git(repo, "config", "user.email", "php@example.test")
    source = "<?php class Order { public function cancel($reason) {} }\n"
    file = repo / "order.php"
    file.write_text(source, encoding="utf-8")
    _commit(repo)

    assert cli.main(["init", "--repo", str(repo)]) == 0
    scope = json.loads((repo / "models" / "scope.json").read_text(encoding="utf-8"))
    assert check.in_scope(["order.php"], scope) == ["order.php"]
    _commit(repo)
    baseline = _git(repo, "rev-parse", "HEAD")
    assert cli.main(["check", "--repo", str(repo)]) == 0
    assert json.loads(capsysbinary.readouterr().out)["aligned"] is True

    file.write_text(source.replace("$reason", "$reason, $code"), encoding="utf-8")
    _commit(repo)
    assert cli.main(["check", "--repo", str(repo), "--base", baseline]) == 1
    answer = json.loads(capsysbinary.readouterr().out)
    assert answer["behavioral"] == answer["ownership"] == []
    assert answer["structural"] == [
        {"change": "MODIFIED", "file": "order.php", "id": "./order.php:Order.cancel", "kind": "method"},
    ]

    file.write_text("<?php\nfunction cancel( {\n", encoding="utf-8")
    _commit(repo)
    assert cli.main(["check", "--repo", str(repo), "--base", baseline]) == 2
    answer = json.loads(capsysbinary.readouterr().out)
    assert answer["drift"] is None
    assert answer["drift_error"]["code"] == "PARSE_FAILED"
    assert "order.php, line 2" in answer["drift_error"]["message"]
    assert "scope.json" in answer["drift_error"]["message"]


def test_php_query_guards():
    import tree_sitter_php
    from tree_sitter import Language

    grammar = Language(tree_sitter_php.language_php())
    query_path = ROOT / "Source" / "models" / "queries" / "php.scm"
    query = query_path.read_text(encoding="utf-8")
    _compile_query(grammar, query)
    with pytest.raises(ValueError, match="unknown structural query captures: invented"):
        _compile_query(grammar, "(function_definition) @invented")
    modeled = {"class_declaration", "interface_declaration", "function_definition", "method_declaration"}
    omitted = {
        "const_declaration", "enum_declaration", "function_static_declaration", "global_declaration",
        "namespace_definition", "namespace_use_declaration", "property_declaration", "static_variable_declaration",
        "trait_declaration", "use_declaration",
    }
    declarations = {grammar.node_kind_for_id(i) for i in range(grammar.node_kind_count) if grammar.node_kind_is_named(i)}
    assert {kind for kind in declarations if kind.endswith(("_declaration", "_definition"))} == modeled | omitted
    assert all(f"({kind}" in query for kind in modeled)


PHP_REPOSITORIES = [
    (f"php-{url.rsplit('/', 1)[-1]}.git", commit) for language, url, commit, _ in (
        line.split() for line in (PROTOTYPE / "repos.txt").read_text(encoding="utf-8").splitlines()
        if line.startswith("php ")
    )
]


@pytest.mark.parametrize("name,commit", PHP_REPOSITORIES)
def test_php_reference_corpus_uses_production_extraction(name, commit):
    corpus = os.environ.get("DRIFTER_LANGUAGE_CORPUS")
    if not corpus:
        pytest.skip("set DRIFTER_LANGUAGE_CORPUS to the pinned reference repositories")
    repo = Path(corpus) / name
    assert repo.is_dir(), f"Missing pinned PHP repository {repo}"
    reader = check.LocalReader(repo, commit)
    paths = [path for path in reader.tree() if path.endswith(".php")]
    scope = check.default_scope(paths)
    if name == "php-WordPress.git":
        # Keeps O2 enforced while testing the rest of this pin's PHP files.
        unreadable = "wp-includes/php-compat/readonly.php"
        assert check.in_scope([unreadable], scope) == [unreadable]
        with pytest.raises(check.DriftError, match=unreadable) as error:
            check._read_files(reader, [unreadable])
        assert error.value.code == "PARSE_FAILED"
        scope["exclude"].append(unreadable)
    paths = check.in_scope(paths, scope)
    assert paths
    _, parsed = check._read_files(reader, paths)
    model = generate_structural(assemble(parsed))
    jsonschema.validate(model, SCHEMA)
    check._element_rule("structural.json", model)
    assert {node["file"] for node in model["nodes"] if node["kind"] == "module"} == set(paths)
