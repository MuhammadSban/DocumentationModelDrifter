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
ORDER = (PROTOTYPE / "samples" / "order.rb").read_text(encoding="utf-8")
SCHEMA = json.loads((ROOT / "Source" / "models" / "structural.schema.json").read_text(encoding="utf-8"))
ORDER_PATH = "shop/order.rb"
BASE_PATH = "shop/base.rb"
BASE = "module Shop\n  class Entity\n  end\nend\n"


def test_ruby_order_conforms_to_the_structural_schema():
    files = {ORDER_PATH: ORDER, BASE_PATH: BASE}
    model = generate_structural(files)
    jsonschema.validate(model, SCHEMA)
    assert {node["id"]: (node["kind"], node.get("params")) for node in model["nodes"]} == {
        "./shop/base.rb": ("module", None),
        "./shop/base.rb:Shop": ("class", None),
        "./shop/base.rb:Shop.Entity": ("class", None),
        "./shop/order.rb": ("module", None),
        "./shop/order.rb:Shop": ("class", None),
        "./shop/order.rb:Shop.Order": ("class", None),
        "./shop/order.rb:Shop.Order.Line": ("class", None),
        "./shop/order.rb:Shop.Order.Line.qty": ("method", []),
        "./shop/order.rb:Shop.Order.cancel": ("method", ["reason", "code"]),
        "./shop/order.rb:Shop.Order.self.find": ("method", ["id"]),
        "./shop/order.rb:notify": ("function", ["order", "channel"]),
    }
    assert [(edge["kind"], edge["source"], edge["target"]) for edge in model["edges"]] == [
        ("imports", "./shop/order.rb", "./shop/base.rb"),
        ("inherits", "./shop/order.rb:Shop.Order", "./shop/base.rb:Shop.Entity"),
    ]
    assert generate_structural(dict(reversed(list(files.items())))) == model
    assert generate_behavioral(files) == {"schema_version": 1, "states": [], "transitions": []}


def test_ruby_distinguishes_class_and_instance_methods_across_reopenings():
    source = """
module Shop
  class Order
    def status(value)
    end

    def self.status(old_value)
    end
  end

  class Order
    class << self
      def status(value, limit = 2, *items, enabled: true, **options, &block)
      end
    end
  end
end
"""
    nodes = generate_structural({ORDER_PATH: source})["nodes"]
    assert {node["id"]: node["params"] for node in nodes if node["kind"] == "method"} == {
        "./shop/order.rb:Shop.Order.status": ["value"],
        "./shop/order.rb:Shop.Order.self.status": ["value", "limit", "items", "enabled", "options", "block"],
    }


def test_ruby_resolves_lexical_bases_and_ignores_unresolved_imports():
    source = """
require_relative "base.rb"
require_relative "other#{suffix}"
require_relative "../outside"
loader.require_relative "other"

module Shop
  class Order < Entity
  end

  class GlobalOrder < ::Entity
  end

  class Mistake < Missing
  end
end
"""
    files = {
        ORDER_PATH: source, BASE_PATH: BASE, "entity.rb": "class Entity; end",
        "shop/other.rb": "", "shop/other_a.rb": "",
    }
    model = generate_structural(files)
    assert [(edge["kind"], edge["source"], edge["target"]) for edge in model["edges"]] == [
        ("imports", "./shop/order.rb", "./shop/base.rb"),
        ("inherits", "./shop/order.rb:Shop.GlobalOrder", "./entity.rb:Entity"),
        ("inherits", "./shop/order.rb:Shop.Order", "./shop/base.rb:Shop.Entity"),
    ]
    model = generate_structural({**files, "duplicate.rb": BASE})
    assert all(edge["source"] != "./shop/order.rb:Shop.Order" for edge in model["edges"])


def test_ruby_scope_keeps_other_language_choices():
    paths = [
        "app.rb", "tests/broken.rb", "src/vendor/vendor.rb", "app_spec.rb", "app_test.rb",
        "app.php", "app.js", "app.go", "app.py",
    ]
    assert check.in_scope(paths, check.default_scope(paths)) == [
        "app.go", "app.js", "app.php", "app.py", "app.rb",
    ]
    assert check.default_scope(["tests/broken.rb", "app_spec.rb"]) == check.DEFAULT_SCOPE
    assert check.in_scope(paths, {"include": ["**/*.py"]}) == ["app.py"]


def test_ruby_cli_init_check_drift_and_parse_failure(tmp_path, capsysbinary):
    repo = tmp_path / "shop"
    repo.mkdir()
    _git(repo, "init", "-qb", "main")
    _git(repo, "config", "user.name", "Ruby Fixture")
    _git(repo, "config", "user.email", "ruby@example.test")
    source = "class Order\n  def cancel(reason)\n  end\nend\n"
    file = repo / "order.rb"
    file.write_text(source, encoding="utf-8")
    _commit(repo)

    assert cli.main(["init", "--repo", str(repo)]) == 0
    scope = json.loads((repo / "models" / "scope.json").read_text(encoding="utf-8"))
    assert check.in_scope(["order.rb"], scope) == ["order.rb"]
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
        {"change": "MODIFIED", "file": "order.rb", "id": "./order.rb:Order.cancel", "kind": "method"},
    ]

    file.write_text("def cancel(\n", encoding="utf-8")
    _commit(repo)
    assert cli.main(["check", "--repo", str(repo), "--base", baseline]) == 2
    answer = json.loads(capsysbinary.readouterr().out)
    assert answer["drift"] is None
    assert answer["drift_error"]["code"] == "PARSE_FAILED"
    assert "order.rb, line 1" in answer["drift_error"]["message"]
    assert "scope.json" in answer["drift_error"]["message"]


def test_ruby_query_guards():
    import tree_sitter_ruby
    from tree_sitter import Language

    grammar = Language(tree_sitter_ruby.language())
    query = (ROOT / "Source" / "models" / "queries" / "ruby.scm").read_text(encoding="utf-8")
    _compile_query(grammar, query)
    with pytest.raises(ValueError, match="unknown structural query captures: invented"):
        _compile_query(grammar, "(method) @invented")
    declarations = {"class", "module", "method", "singleton_method", "singleton_class"}
    named = {grammar.node_kind_for_id(i) for i in range(grammar.node_kind_count) if grammar.node_kind_is_named(i)}
    assert declarations <= named
    assert all(f"({kind}" in query for kind in declarations - {"singleton_class"})


RUBY_REPOSITORIES = [
    (f"ruby-{url.rsplit('/', 1)[-1]}.git", commit) for language, url, commit, _ in (
        line.split() for line in (PROTOTYPE / "repos.txt").read_text(encoding="utf-8").splitlines()
        if line.startswith("ruby ")
    )
]


@pytest.mark.parametrize("name,commit", RUBY_REPOSITORIES)
def test_ruby_reference_corpus_uses_production_extraction(name, commit):
    corpus = os.environ.get("DRIFTER_LANGUAGE_CORPUS")
    if not corpus:
        pytest.skip("set DRIFTER_LANGUAGE_CORPUS to the pinned reference repositories")
    repo = Path(corpus) / name
    assert repo.is_dir(), f"Missing pinned Ruby repository {repo}"
    reader = check.LocalReader(repo, commit)
    paths = [path for path in reader.tree() if path.endswith(".rb")]
    paths = check.in_scope(paths, check.default_scope(paths))
    assert paths
    _, parsed = check._read_files(reader, paths)
    model = generate_structural(assemble(parsed))
    jsonschema.validate(model, SCHEMA)
    check._element_rule("structural.json", model)
    assert {node["file"] for node in model["nodes"] if node["kind"] == "module"} == set(paths)
