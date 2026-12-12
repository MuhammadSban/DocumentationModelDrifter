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
ORDER = (PROTOTYPE / "samples" / "order.lua").read_text(encoding="utf-8")
SCHEMA = json.loads((ROOT / "Source" / "models" / "structural.schema.json").read_text(encoding="utf-8"))
ORDER_PATH = "shop/order.lua"


def test_lua_order_conforms_to_the_structural_schema():
    files = {ORDER_PATH: ORDER, "shop/base.lua": "return {}\n"}
    model = generate_structural(files)
    jsonschema.validate(model, SCHEMA)
    assert {node["id"]: (node["kind"], node.get("params")) for node in model["nodes"]} == {
        "./shop/base.lua": ("module", None),
        "./shop/order.lua": ("module", None),
        "./shop/order.lua:Order.cancel": ("method", ["reason", "code"]),
        "./shop/order.lua:Order.refund": ("method", ["amount"]),
        "./shop/order.lua:helper": ("function", ["value"]),
        "./shop/order.lua:notify": ("function", ["order", "channel"]),
    }
    assert [(edge["kind"], edge["source"], edge["target"]) for edge in model["edges"]] == [
        ("imports", "./shop/order.lua", "./shop/base.lua"),
    ]
    assert generate_structural(dict(reversed(list(files.items())))) == model
    assert generate_behavioral(files) == {"schema_version": 1, "states": [], "transitions": []}


def test_lua_keeps_static_table_owners_and_the_last_definition():
    source = """
local Shop = {Order = {}}

function Shop.Order.cancel(reason)
end

function Shop.Order:cancel(reason, code, ...)
end

Shop.Order.lookup = function(id)
end

local helper = function(value)
end

local function outer()
  function hidden(value)
  end
end
"""
    model = generate_structural({ORDER_PATH: source})
    assert {
        node["id"]: (node["kind"], node["params"]) for node in model["nodes"] if node["kind"] != "module"
    } == {
        "./shop/order.lua:Shop.Order.cancel": ("method", ["reason", "code", "..."]),
        "./shop/order.lua:Shop.Order.lookup": ("method", ["id"]),
        "./shop/order.lua:helper": ("function", ["value"]),
        "./shop/order.lua:outer": ("function", []),
    }


def test_lua_requires_a_unique_literal_module_path():
    source = """
local base = require "shop.base"
local count = require("shop.count")
local missing = require("shop.missing")
local receiver = loader.require("shop.extra")
local dynamic = require("shop.extra" .. suffix)
"""
    files = {
        ORDER_PATH: source,
        "lua/shop/base.lua": "return {}",
        "lib/shop/count/init.lua": "return {}",
        "lua/shop/extra.lua": "return {}",
    }
    model = generate_structural(files)
    assert [edge["target"] for edge in model["edges"]] == ["./lib/shop/count/init.lua", "./lua/shop/base.lua"]
    model = generate_structural({**files, "other/shop/base/init.lua": "return {}"})
    assert [edge["target"] for edge in model["edges"]] == ["./lib/shop/count/init.lua"]


def test_lua_scope_keeps_other_language_choices():
    paths = [
        "app.lua", "tests/broken.lua", "src/vendor/vendor.lua", "app.test.lua",
        "app.php", "app.rb", "app.js", "app.go", "app.py",
    ]
    assert check.in_scope(paths, check.default_scope(paths)) == [
        "app.go", "app.js", "app.lua", "app.php", "app.py", "app.rb",
    ]
    assert check.default_scope(["tests/broken.lua", "app.test.lua"]) == check.DEFAULT_SCOPE
    assert check.in_scope(paths, {"include": ["**/*.py"]}) == ["app.py"]


def test_lua_cli_init_check_drift_and_parse_failure(tmp_path, capsysbinary):
    repo = tmp_path / "shop"
    repo.mkdir()
    _git(repo, "init", "-qb", "main")
    _git(repo, "config", "user.name", "Lua Fixture")
    _git(repo, "config", "user.email", "lua@example.test")
    source = "local Order = {}\nfunction Order:cancel(reason)\nend\n"
    file = repo / "order.lua"
    file.write_text(source, encoding="utf-8")
    _commit(repo)

    assert cli.main(["init", "--repo", str(repo)]) == 0
    scope = json.loads((repo / "models" / "scope.json").read_text(encoding="utf-8"))
    assert check.in_scope(["order.lua"], scope) == ["order.lua"]
    _commit(repo)
    baseline = _git(repo, "rev-parse", "HEAD")
    assert cli.main(["check", "--repo", str(repo)]) == 0
    assert json.loads(capsysbinary.readouterr().out)["aligned"] is True

    file.write_text(source.replace("reason", "reason, code"), encoding="utf-8")
    _commit(repo)
    assert cli.main(["check", "--repo", str(repo), "--base", baseline]) == 1
    answer = json.loads(capsysbinary.readouterr().out)
    assert answer["behavioral"] == answer["ownership"] == []
    assert answer["structural"] == [
        {"change": "MODIFIED", "file": "order.lua", "id": "./order.lua:Order.cancel", "kind": "method"},
    ]

    file.write_text("function cancel(\n", encoding="utf-8")
    _commit(repo)
    assert cli.main(["check", "--repo", str(repo), "--base", baseline]) == 2
    answer = json.loads(capsysbinary.readouterr().out)
    assert answer["drift"] is None
    assert answer["drift_error"]["code"] == "PARSE_FAILED"
    assert "order.lua, line 1" in answer["drift_error"]["message"]
    assert "scope.json" in answer["drift_error"]["message"]


def test_lua_query_guards():
    import tree_sitter_lua
    from tree_sitter import Language

    grammar = Language(tree_sitter_lua.language())
    query = (ROOT / "Source" / "models" / "queries" / "lua.scm").read_text(encoding="utf-8")
    _compile_query(grammar, query)
    with pytest.raises(ValueError, match="unknown structural query captures: invented"):
        _compile_query(grammar, "(function_declaration) @invented")
    modeled = {"function_declaration", "function_definition"}
    bindings = {"variable_declaration", "implicit_variable_declaration"}
    declarations = {grammar.node_kind_for_id(i) for i in range(grammar.node_kind_count) if grammar.node_kind_is_named(i)}
    assert {kind for kind in declarations if kind.endswith(("_declaration", "_definition"))} == modeled | bindings
    assert all(f"({kind}" in query for kind in modeled)


LUA_REPOSITORIES = [
    (f"lua-{url.rsplit('/', 1)[-1]}.git", commit) for language, url, commit, _ in (
        line.split() for line in (PROTOTYPE / "repos.txt").read_text(encoding="utf-8").splitlines()
        if line.startswith("lua ")
    )
]


@pytest.mark.parametrize("name,commit", LUA_REPOSITORIES)
def test_lua_reference_corpus_uses_production_extraction(name, commit):
    corpus = os.environ.get("DRIFTER_LANGUAGE_CORPUS")
    if not corpus:
        pytest.skip("set DRIFTER_LANGUAGE_CORPUS to the pinned reference repositories")
    repo = Path(corpus) / name
    assert repo.is_dir(), f"Missing pinned Lua repository {repo}"
    reader = check.LocalReader(repo, commit)
    paths = [path for path in reader.tree() if path.endswith(".lua")]
    paths = check.in_scope(paths, check.default_scope(paths))
    assert paths
    _, parsed = check._read_files(reader, paths)
    model = generate_structural(assemble(parsed))
    jsonschema.validate(model, SCHEMA)
    check._element_rule("structural.json", model)
    assert {node["file"] for node in model["nodes"] if node["kind"] == "module"} == set(paths)
