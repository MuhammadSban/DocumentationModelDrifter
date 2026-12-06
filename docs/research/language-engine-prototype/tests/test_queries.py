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

    def test_go_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("go", "order.go"),
            {
                "definitions": [
                    a_class("Entity"),
                    a_class("Order"),
                    a_class("Line"),
                    function("Order.Cancel", ["reason", "code"], "method"),
                    function("Order.Total", [], "method"),
                    a_class("Stack"),
                    function("Stack.Push", ["item"], "method"),
                    function("Notify", ["order", "channel"]),
                ],
                "has_error": False,
                "imports": ["fmt", "example.com/shop/base"],
            },
        )

    def test_php_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("php", "order.php"),
            {
                "definitions": [
                    a_class("Refundable"),
                    function("Refundable.refund", ["$amount"], "method"),
                    a_class("Order", ["Entity"]),
                    function("Order.cancel", ["$reason", "$code"], "method"),
                    function("Order.refund", ["$amount"], "method"),
                    function("Order.find", ["$id"], "method"),
                    function("notify", ["$order", "$channel"]),
                ],
                "has_error": False,
                "imports": ["base.php"],
            },
        )

    def test_ruby_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("ruby", "order.rb"),
            {
                "definitions": [
                    a_class("Shop"),
                    a_class("Shop.Order", ["Entity"]),
                    a_class("Shop.Order.Line"),
                    function("Shop.Order.Line.qty", [], "method"),
                    function("Shop.Order.cancel", ["reason", "code"], "method"),
                    function("Shop.Order.find", ["id"], "method"),
                    function("notify", ["order", "channel"]),
                ],
                "has_error": False,
                "imports": ["base"],
            },
        )

    def test_lua_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("lua", "order.lua"),
            {
                "definitions": [
                    function("Order.cancel", ["reason", "code"], "method"),
                    function("Order.refund", ["amount"], "method"),
                    function("helper", ["value"]),
                    function("notify", ["order", "channel"]),
                ],
                "has_error": False,
                "imports": ["shop.base"],
            },
        )

    def test_typescript_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("typescript", "order.ts"),
            {
                "definitions": [
                    a_class("Refundable"),
                    function("Refundable.refund", ["amount"], "method"),
                    a_class("Order", ["Entity"]),
                    function("Order.cancel", ["reason", "code"], "method"),
                    function("Order.refund", ["amount"], "method"),
                    function("Order.save", [], "method", is_async=True),
                    function("notify", ["order", "channel"], is_async=True),
                ],
                "has_error": False,
                "imports": ["./base"],
            },
        )

    def test_tsx_row_loads(self):
        facts = engine.extract(engine.load("tsx"), b"export function View(props) {\n  return <div />;\n}\n")
        self.assertEqual(facts, {"definitions": [function("View", ["props"])], "has_error": False, "imports": []})

    def test_scala_query_loads_and_reads_its_sample(self):
        # reads the class Order and its companion object as two classes of one name, the duplicate id of O1
        self.assertEqual(
            read("scala", "order.scala"),
            {
                "definitions": [
                    a_class("Refundable"),
                    function("Refundable.refund", ["amount"], "method"),
                    a_class("Order", ["Entity", "Refundable"]),
                    a_class("Order.Line"),
                    function("Order.cancel", ["reason", "code"], "method"),
                    function("Order.refund", ["amount"], "method"),
                    a_class("Order"),
                    function("Order.find", ["id"], "method"),
                ],
                "has_error": False,
                "imports": ["shop.base.Entity"],
            },
        )

    def test_rust_query_loads_and_reads_its_sample(self):
        self.assertEqual(
            read("rust", "order.rs"),
            {
                "definitions": [
                    a_class("Order"),
                    a_class("Refundable"),
                    function("Refundable.refund", ["self", "amount"], "method"),
                    function("Order.cancel", ["self", "reason", "code"], "method"),
                    function("Order.save", ["self"], "method", is_async=True),
                    function("Order.refund", ["self", "amount"], "method"),
                    a_class("Stack"),
                    function("Stack.push", ["self", "item"], "method"),
                    function("notify", ["order", "channel"], is_async=True),
                ],
                "has_error": False,
                "imports": ["crate::base::Entity"],
            },
        )

    def test_a_query_with_an_unknown_capture_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            query = Path(folder) / "python.scm"
            query.write_text("(class_definition name: (identifier) @title) @def.class\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "title"):
                engine.load("python", query)
