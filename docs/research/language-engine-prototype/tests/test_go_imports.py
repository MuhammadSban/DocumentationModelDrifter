# checks how go_imports.py classes a Go import path and counts the package pairs, on a made-up repository

import unittest

import go_imports

MODULES = {"": "example.com/shop", "tools": "example.com/shop/tools"}


class GoImports(unittest.TestCase):
    def test_the_module_path_is_read_from_go_mod(self):
        self.assertEqual(go_imports.module_path(b"// a comment\nmodule example.com/shop // v2\n\ngo 1.24\n"), "example.com/shop")
        self.assertIsNone(go_imports.module_path(b"go 1.24\n"))

    def test_a_path_is_classed_by_the_nearest_go_mod_above_the_importing_file(self):
        for file, path, expected in (
            ("orders/order.go", "example.com/shop/base", ("inside", "base")),
            ("orders/order.go", "example.com/shop", ("inside", "")),
            ("orders/order.go", "example.com/shop/tools/gen", ("sibling", None)),
            ("tools/gen/main.go", "example.com/shop/tools/lint", ("inside", "tools/lint")),
            ("tools/gen/main.go", "example.com/shop/base", ("sibling", None)),
            ("orders/order.go", "example.com/shopping/base", ("outside", None)),
            ("orders/order.go", "github.com/x/y", ("outside", None)),
        ):
            self.assertEqual(go_imports.classify(file, path, MODULES), expected, (file, path))

    def test_a_path_with_no_dot_in_its_first_part_is_the_standard_library(self):
        for path in ("fmt", "net/http", "C"):
            self.assertEqual(go_imports.classify("orders/order.go", path, MODULES), ("standard", None))

    def test_two_files_of_one_package_importing_one_package_are_one_pair(self):
        files = {
            "orders/order.go": ["fmt", "example.com/shop/base"],
            "orders/line.go": ["example.com/shop/base", "github.com/x/y"],
            "orders/order_test.go": ["example.com/shop/orders", "example.com/shop/gone"],
            "base/entity.go": [],
            "tools/gen/main.go": ["example.com/shop/base"],
        }
        self.assertEqual(
            go_imports.count(files, MODULES),
            {"files": 5, "packages": 3, "imports": 7, "inside": 4, "sibling": 1, "standard": 1, "outside": 1,
             "no_package": 1, "pairs": 1},
        )  # fmt: skip
