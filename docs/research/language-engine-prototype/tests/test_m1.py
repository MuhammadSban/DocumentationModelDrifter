# checks fix M1 of 04-one-template.md: test, fixture and vendored paths are left out, and nothing else

import unittest

import m1


class M1(unittest.TestCase):
    def test_m1_leaves_out_test_fixture_and_vendored_paths(self):
        for path in (
            "test/a.go",
            "pkg/tests/a.php",
            "spec/order_spec.rb",
            "spec/fixtures/invalid-module.lua",
            "docs/examples/a.ts",
            "pkg/testdata/a.go",
            "vendor/lib/a.php",
            "deps/hiredis/a.rs",
            "third_party/a.scala",
            "src/app.spec.ts",
            "src/app.test.ts",
        ):
            self.assertTrue(m1.excluded(path), path)

    def test_m1_keeps_a_path_that_only_resembles_one(self):
        for path in ("src/contest/a.go", "latest/x.rb", "src/inspect.rs", "lib/tests.lua", "src/spec.ts", "a_test.go"):
            self.assertFalse(m1.excluded(path), path)
