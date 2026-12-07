# checks the cause duplicates.py gives a duplicate id, on one small sample per cause, each written here

import unittest

import duplicates
import engine


def causes(language: str, source: str) -> list[tuple[str, str]]:
    # reads one sample and returns each duplicate id with its cause
    definitions = engine.extract(engine.load(language), source.encode(), detail=True)["definitions"]
    return sorted((name, duplicates.cause(language, group)) for name, group in duplicates.groups(definitions).items())


class Causes(unittest.TestCase):
    def test_a_name_defined_once_is_no_duplicate(self):
        self.assertEqual(causes("go", "package a\nfunc one() {}\nfunc two() {}\n"), [])

    def test_a_definition_inside_a_function_body_is_not_counted(self):
        source = "function a() { function f() {} }\nfunction b() { function f() {} }\n"
        self.assertEqual(causes("typescript", source), [])

    def test_typescript_overloads_and_constructor_overloads(self):
        source = """class A {
  constructor(a: string);
  constructor(a: number);
  constructor(a: any) {}
  go(a: string): void;
  go(a: number): void;
  go(a: any) {}
}
interface I { go(a: string): void; go(a: number): void }
"""
        self.assertEqual(causes("typescript", source), [("A.constructor", "constructor"), ("A.go", "overload"), ("I.go", "overload")])

    def test_typescript_accessors_statics_and_namespaces(self):
        source = """class A {
  get x() { return 1 }
  set x(v) {}
  static make() {}
  make() {}
}
namespace N { export function f() {} }
namespace M { export function f() {} }
"""
        self.assertEqual(causes("typescript", source), [("A.make", "class_instance"), ("A.x", "getter_setter"), ("f", "container")])

    def test_the_narrow_query_reads_a_method_signature_only_inside_an_interface(self):
        source = b"""class A {
  go(a: string): void;
  go(a: number): void;
  go(a: any) {}
}
interface I { go(a: string): void; go(a: number): void }
declare class D { run(a: string): void }
"""
        names = {}
        for query in (None, duplicates.NARROW):
            definitions = engine.extract(engine.load("typescript", query), source, detail=True)["definitions"]
            names[query] = [definition["name"] for definition in definitions]
        self.assertEqual(names[None], ["A", "A.go", "A.go", "A.go", "I", "I.go", "I.go", "D", "D.run"])
        self.assertEqual(names[duplicates.NARROW], ["A", "A.go", "I", "I.go", "I.go", "D"])
        wide = engine.extract(engine.load("typescript"), source, detail=True)["definitions"]
        self.assertEqual(duplicates.unread_by_the_narrow_query(wide), (3, 1))

    def test_scala_overload_and_companion_object(self):
        source = "class A { def go(a: Int) = 1; def go(a: String) = 2 }\nobject A { def make() = 1 }\n"
        self.assertEqual(causes("scala", source), [("A", "companion"), ("A.go", "overload")])

    def test_rust_trait_methods(self):
        source = """struct A;
impl A { fn go(&self) {} }
impl Show for A { fn go(&self) {} }
impl From<u8> for A { fn from(x: u8) -> A { A } }
impl From<u16> for A { fn from(x: u16) -> A { A } }
"""
        self.assertEqual(causes("rust", source), [("A.from", "trait"), ("A.go", "trait")])

    def test_rust_cfg_modules_and_impl_blocks(self):
        source = """#[cfg(unix)]
fn f() {}
#[cfg(windows)]
fn f() {}
mod a { fn g() {} }
mod b { fn g() {} }
impl W<u8> { fn h(&self) {} }
impl W<u16> { fn h(&self) {} }
"""
        self.assertEqual(causes("rust", source), [("W.h", "impl_blocks"), ("f", "conditional"), ("g", "container")])

    def test_ruby_causes(self):
        source = """class A
  def self.x; end
  def x; end
  def y; end
  def y; end
  class << self
    def z; end
  end
  def z; end
  if RUBY_VERSION > "3"
    def w; end
  else
    def w; end
  end
end
module R
  def m; end
end
module R
  def m; end
end
"""
        self.assertEqual(
            causes("ruby", source),
            [("A.w", "conditional"), ("A.x", "class_instance"), ("A.y", "redefinition"), ("A.z", "class_instance"),
             ("R", "reopened"), ("R.m", "parent")],
        )  # fmt: skip

    def test_go_init(self):
        self.assertEqual(causes("go", "package a\nfunc init() {}\nfunc init() {}\n"), [("init", "init")])

    def test_php_conditional(self):
        source = "<?php\nif (PHP_VERSION_ID > 80000) { function f($a) {} } else { function f($a) {} }\n"
        self.assertEqual(causes("php", source), [("f", "conditional")])

    def test_lua_causes(self):
        source = """if jit then
  function M.f() end
else
  function M.f() end
end
do
  local function g() end
end
do
  local function g() end
end
function h() end
function h() end
"""
        self.assertEqual(causes("lua", source), [("M.f", "conditional"), ("g", "container"), ("h", "redefinition")])
