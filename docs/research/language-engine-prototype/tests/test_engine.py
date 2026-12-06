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
