# checks that each query file loads and reads the sample file of its language into the expected facts

import tempfile
import unittest
from pathlib import Path

import engine

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def read(language: str, sample: str) -> dict:
    # loads one row and extracts the facts of one sample file
    return engine.extract(engine.load(language), (SAMPLES / sample).read_bytes())


def function(name, params, kind="function", is_async=False, decorators=(), in_function=False):
    # writes one expected function or method fact
    return {
        "async": is_async,
        "decorators": list(decorators),
        "in_function": in_function,
        "kind": kind,
        "name": name,
        "params": params,
    }


def a_class(name, inherits=()):
    # writes one expected class fact
    return {"in_function": False, "inherits": list(inherits), "kind": "class", "name": name}


class QueryFiles(unittest.TestCase):
    maxDiff = None

    def test_python_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("python", "order.py"),
            {
                "definitions": [
                    a_class("Order", ["Entity"]),
                    a_class("Order.Line"),
                    function("Order.Line.qty", ["self"], "method"),
                    function("Order.cancel", ["self", "reason", "code"], "method"),
                    function("Order.total", ["self", "*", "tax", "**extra"], "method", decorators=["functools.cache"]),
                    function("notify", ["order", "channel", "/", "*targets"], is_async=True),
                ],
                "has_error": False,
                "imports": ["functools", "shop.base"],
            },
        )

    def test_a_query_with_an_unknown_capture_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            query = Path(folder) / "python.scm"
            query.write_text("(class_definition name: (identifier) @title) @def.class\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "title"):
                engine.load("python", query)
