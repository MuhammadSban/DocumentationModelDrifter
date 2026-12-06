# checks the proposed duplicate-id fix of 04-one-template.md (open question O1) on small samples written here

import unittest

import engine
import ids


def resolved(language: str, source: str, **options) -> list[str]:
    # reads one sample and returns the ids the fix gives its elements, in source order
    definitions = engine.extract(engine.load(language), source.encode(), detail=True)["definitions"]
    return [element_id for element_id, _ in ids.resolve(language, definitions, **options)]


class Fix(unittest.TestCase):
    def test_an_overloaded_typescript_method_gets_its_parameter_types_and_a_single_name_stays_plain(self):
        source = """class A {
  go(a: string): void;
  go(a: number, b?: Map<string, number>): void;
  go(a: any, b?: any) {}
  stop(a: string) {}
}
"""
        self.assertEqual(
            resolved("typescript", source),
            ["A", "A.go(string)", "A.go(number,Map<string,number>)", "A.go(any,any)", "A.stop"],
        )

    def test_an_overloaded_scala_method_gets_the_types_of_every_parameter_list(self):
        source = "class A {\n  def go(a: Int): Int = 1\n  def go(a: Int, b: List[String])(implicit c: Ctx): Int = 2\n}\n"
        self.assertEqual(resolved("scala", source), ["A", "A.go(Int)", "A.go(Int,List[String],Ctx)"])

    def test_a_rust_trait_method_gets_the_trait_with_its_type_arguments(self):
        source = """struct A;
impl A { fn go(&self) {} }
impl Show for A { fn go(&self) {} }
impl From<u8> for A { fn from(x: u8) -> A { A } }
impl From<u16> for A { fn from(x: u16) -> A { A } }
"""
        self.assertEqual(resolved("rust", source), ["A", "A.go", "A.Show::go", "A.From<u8>::from", "A.From<u16>::from"])

    def test_a_ruby_redefinition_keeps_the_last_with_what_is_inside_it(self):
        source = """class A
  def x(a); end
  def x(a, b); end
end
module R
  def first; end
end
module R
  def second; end
end
"""
        self.assertEqual(resolved("ruby", source), ["A", "A.x", "R", "R.second"])
        kept = resolved("ruby", "def x(a); end\ndef x(a, b); end\n")
        self.assertEqual(kept, ["x"])

    def test_no_rule_reaches_a_scala_companion_object_or_two_go_inits(self):
        self.assertEqual(resolved("scala", "class A\nobject A { def make() = 1 }\n"), ["A", "A", "A.make"])
        self.assertEqual(resolved("go", "package a\nfunc init() {}\nfunc init() {}\n"), ["init", "init"])

    def test_the_options_for_a_scala_companion_object(self):
        source = "class A { def go() = 1 }\nobject A { def make() = 1 }\n"
        self.assertEqual(resolved("scala", source, companion="keep-last"), ["A", "A.make"])
        self.assertEqual(resolved("scala", source, companion="marker"), ["A", "A.go", "A$", "A$.make"])
        self.assertEqual(resolved("scala", source, companion="merge"), ["A", "A.go", "A.make"])

    def test_the_options_for_several_go_inits(self):
        source = "package a\nfunc init() {}\nfunc run() {}\nfunc init() {}\n"
        self.assertEqual(resolved("go", source, init="keep-last"), ["run", "init"])
        self.assertEqual(resolved("go", source, init="counter"), ["init", "run", "init#2"])
        self.assertEqual(resolved("go", source, init="drop"), ["run"])
