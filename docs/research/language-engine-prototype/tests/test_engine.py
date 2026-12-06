# checks the engine's own rules, the ones no single query file shows

import tempfile
import unittest
from pathlib import Path

import engine


class Engine(unittest.TestCase):
    def test_a_definition_the_query_gives_no_name_is_not_an_element(self):
        with tempfile.TemporaryDirectory() as folder:
            query = Path(folder) / "python.scm"
            query.write_text("(class_definition) @def.class\n(function_definition name: (identifier) @name) @def.function\n")
            facts = engine.extract(engine.load("python", query), b"class A:\n    def go(self):\n        pass\n")
        self.assertEqual([d["name"] for d in facts["definitions"]], ["go"])

    def test_detail_adds_to_the_facts_and_changes_none(self):
        row = engine.load("go")
        source = b"package a\n\ntype Order struct{}\n\nfunc (o *Order) Cancel(code int) {}\n"
        plain = engine.extract(row, source)
        detailed = engine.extract(row, source, detail=True)
        added = {"node", "parent", "owner", "own", "types", "trait"}
        for before, after in zip(plain["definitions"], detailed["definitions"], strict=True):
            self.assertEqual(added, set(after) - set(before))
            self.assertEqual(before, {key: after[key] for key in before})
        method = detailed["definitions"][1]
        self.assertEqual(
            (method["node"].type, method["parent"], method["owner"], method["own"]),
            ("method_declaration", None, "Order", "Cancel"),
        )
        self.assertEqual({k: v for k, v in detailed.items() if k != "definitions"}, {k: v for k, v in plain.items() if k != "definitions"})
