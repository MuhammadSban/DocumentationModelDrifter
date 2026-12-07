# Language-engine prototype

Question: can the evidence behind the language-engine decisions be rerun by anyone, from a clean clone?

This folder is a working prototype of the one-template engine of [`04-one-template.md`](../../proposals/language-engine/04-one-template.md): one engine written once, and one query file per language. It backs decision D1 of [`05-decisions-log.md`](../../proposals/language-engine/05-decisions-log.md), "Python moves onto the template too", whose first evidence lived in a session folder that no longer exists. It was rebuilt on 2026-12-06 as Epic E14 (W5-1, Phase 6 build order step 6.1). It is research: no check, command or route of drifter reads it, CI does not run it, and the real engine is built later from it.

Since Epic E15 (Phase 6 build order step 6.2) it also holds the measurements for the open questions O1 to O5, on 29 repositories: [`RESULTS.md`](RESULTS.md) has every table and the command that prints it, [`DECISIONS-BRIEF.md`](DECISIONS-BRIEF.md) the options and a draft ruling for each question, and [`O4-behavioral-models.md`](O4-behavioral-models.md) the page on behavioral models.

## The result

| | 2026-11-02, lost | 2026-12-06, this folder |
| --- | --- | --- |
| Commit of this repository | branch `phase5-kk`, not recorded | `3d27a4f17aa867dae859441370b41714c67d7496` |
| Python files | 55 | 70 |
| Elements from `generate_structural` | 614 | 1,016 |
| Identical from the template | 614 of 614 | **1,016 of 1,016** |
| Extra elements from the template | 21 | 43 |
| What the extras are | functions defined inside functions | definitions inside a function body, all 43 |
| Edges | not compared | 154 of 154 identical when resolved through each module's bindings; 102 of 154 with the fixed menu of 04 (E15, `compare_python_edges.py`) |

"Identical" means: the same id, and the same `file`, `kind` and, for a function or a method, `async`, `decorators` and `params`. Today's generator leaves a definition inside a function body out on purpose, so those extras do not count against the result; any other extra fails the comparison. The count grew because the code grew, not because the comparison changed.

Recorded with Python 3.13.13 on Windows 11. The baseline is CPython's `ast`, so another Python version could in principle count differently.

## Run it again

From a clone that has the history of `main`, with Python 3.12 or newer and git:

```
cd docs/research/language-engine-prototype
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # Windows
.venv/bin/python -m pip install -r requirements.txt         # Linux, macOS
```

Then, with that environment's `python`:

| Command | What it does | Expected |
| --- | --- | --- |
| `python compare_python.py` | The comparison at the pinned commit | Exit 0; the last two lines are `commit: 3d27a4f17aa867dae859441370b41714c67d7496` and `1016 of 1016 elements identical` |
| `python -m unittest discover -s tests -t .` | Every query file reads its sample; a broken `python.scm` fails both comparisons; M1; `repos.txt`; the causes of a duplicate id; the proposed fix; Go's import paths | `OK` |
| `python clone_repos.py` | Fetches the 29 repositories of `repos.txt` into `repos/` (about 154 MB, needs the network) | One line per repository |
| `python m1.py` | O2: parse failures per repository, before and after fix M1, and without Go's `_test.go` files; then each file that still fails | One row per repository |
| `python duplicates.py` | O1: duplicate ids per repository and cause; the ids left after the proposed fix; the options for a Scala companion object and several Go `init` | Three tables |
| `python duplicates.py --typescript` | The TypeScript test: duplicate ids with `method_signature` read everywhere and only inside an interface | Two rows per TypeScript repository |
| `python go_imports.py` | O3: Go import paths inside and outside the module, and the package pairs, with and without `_test.go` files | One row per Go repository |
| `python compare_python_edges.py` | O5: the edge comparison at the pinned commit | Exit 0; the last line is `154 of 154 edges identical` |
| `python check_results.py` | Runs the six measurement commands again and checks `RESULTS.md` holds what they print | The last line is `RESULTS.md holds the output of 6 commands` |
| `python bench.py` | Timings per repository | One row per repository |

The comparison never reads the checkout. It takes the Python files of the pinned commit, and that commit's own `Source/models`, from git's objects, so it prints the same count whatever branch is checked out. It exits 1 and prints each mismatch when an element differs, and 2 when the commit is not in the clone.

The environment lives in `.venv/` and the clones in `repos/`; both are ignored by this folder's `.gitignore`. The root's `requirements.txt` and `pyproject.toml` know nothing of this folder. The tests use `unittest`, and `conftest.py` only keeps the root's `pytest` out, because CI installs none of the grammars.

## The parts

| File | What it is |
| --- | --- |
| `engine.py` | The engine: loads a row, checks the query's capture names, parses, and turns matches into path-free facts. Also the one reader of a commit's files |
| `languages.toml` | One row per language: extensions, the pinned grammar, its loader and its query file |
| `queries/*.scm` | One query file per language, in the shared vocabulary |
| `samples/order.*` | One sample per language, written for this prototype: the `Order` program of 04 |
| `compare_python.py` | The comparison with `generate_structural` |
| `repos.txt`, `clone_repos.py` | The measured repositories, 3 to 5 per language, pinned by commit, and the script that fetches them |
| `m1.py`, `bench.py` | Fix M1 and the parse-failure count; the timings |
| `duplicates.py`, `ids.py` | The duplicate ids and their causes; the proposed fix of 04, as a measurement |
| `queries/typescript-interfaces.scm` | The query file of the TypeScript test |
| `go_imports.py` | Where Go's import paths point |
| `compare_python_edges.py` | The comparison of Python's edges with `generate_structural`'s |
| `RESULTS.md`, `check_results.py` | Every table, and the check that the file holds what the scripts print |
| `DECISIONS-BRIEF.md`, `O4-behavioral-models.md` | The options and draft rulings for O1 to O5; the page on behavioral models |
| `requirements.txt` | The prototype's own pins |

### The engine's rules

- **Vocabulary.** A query file may use `@def.class`, `@def.function`, `@name`, `@owner`, `@param`, `@async`, `@inherits` and `@import` (04, "The vocabulary"), plus `@decorator`. 04's table has no capture for decorators, but `generate_structural` writes them, so Python needs one. E15 added four names for its measurements: `@param.type` and `@trait` for the duplicate-id fix, `@import.name` and `@import.alias` for the edge comparison. They reach only the detailed facts. A name that starts with `_` is a helper for a predicate (`#eq?`) and carries no fact. Any other name is refused when the file loads.
- **One element per syntax node.** Several patterns may match one definition; their captures are merged.
- **Which definition a capture belongs to.** The definition captured in the same match, or else the innermost definition around it.
- **Nesting** by one sort on (start, −end) and a stack. A function inside a class is a method. `@owner` makes `Owner.name` a method when it is written outside its type.
- **A capture that matched several nodes** in one match is one text, from the first node to the last (Scala's `shop.base.Entity`).
- **A definition no pattern named** is not an element.
- **A definition inside a function body is kept and marked** (`in_function`), as the lost prototype kept its 21 extras. The rule "it is not an element" belongs to the real engine.
- **Facts are path-free.** The caller adds the path or the module id. `@import` and `@inherits` are kept as text; nothing is resolved into an edge.
- **Detail on request.** `engine.extract(row, source, detail=True)` adds to each definition its syntax node, its enclosing definition, its owner and own name, its parameter types and its trait, and to the file one record per name an import binds. Without `detail` the facts are those of E14.

Not in the engine: the duplicate-id fix (O1), so two definitions with one id both come out (`ids.py` applies the proposed fix outside the engine, to count what it leaves); `on_error` and the "partly read" list (O2); `blank` and fixes M2 to M4; import resolution; the cache; the behavioral vocabulary.

## The pins

`tree-sitter==0.25.2`, production's pin, and one grammar per language. Each is the version 04 names; all were installed together and loaded on 2026-12-06.

| Language | Package | Version | Newest on PyPI, 2026-12-06 |
| --- | --- | --- | --- |
| Python | `tree-sitter-python` | 0.25.0 | the same |
| Go | `tree-sitter-go` | 0.25.0 | the same |
| PHP | `tree-sitter-php` | 0.25.1 | 0.25.2 |
| Ruby | `tree-sitter-ruby` | 0.23.1 | the same |
| Lua | `tree-sitter-lua` | 0.5.0 | the same |
| TypeScript | `tree-sitter-typescript` | 0.23.2 | the same |
| Scala | `tree-sitter-scala` | 0.26.4 | 0.26.14 |
| Rust | `tree-sitter-rust` | 0.24.2 | the same |

## What each query file reads, and what it misses

"Declaration kinds not read" lists the grammar's node kinds ending in `declaration`, `definition` or `_item` that the query file does not name: the input of 04's coverage check, which is not built here. Many are left out on purpose (fields, variables).

| File | Lines | Reads | Known to miss | Declaration kinds not read |
| --- | --- | --- | --- | --- |
| `python.scm` | 8 | Classes, base classes, functions, methods, `async`, parameters with `/`, `*`, `*args`, `**kwargs`, decorators, imports | A decorator that is not a name, an attribute or a call of one | `with_item` |
| `go.scm` | 5 | Structs, functions, methods by their receiver (also generic), parameters, imports | Interfaces and their methods; type aliases; variadic parameters | `const_declaration`, `field_declaration`, `short_var_declaration`, `type_parameter_declaration`, `var_declaration`, `variadic_parameter_declaration` |
| `php.scm` | 8 | Classes, interfaces, functions, methods, parameters (`$a`), base classes, `require_once` | Traits and enums; `require`, `include`, `use`; variadic and promoted constructor parameters; interfaces a class implements | `const_declaration`, `enum_declaration`, `function_static_declaration`, `global_declaration`, `namespace_definition`, `namespace_use_declaration`, `property_declaration`, `static_variable_declaration`, `trait_declaration`, `use_declaration` |
| `ruby.scm` | 6 | Classes, modules, methods, `def self.x`, plain parameters, superclasses, `require_relative` | `class A::B`; optional, keyword, splat and block parameters; `require`; `attr_accessor` and `define_method` | none: the grammar has no kind with those endings |
| `lua.scm` | 5 | Functions; `Order.x` and `Order:x` as methods of `Order`; parameters; `require("…")` | A function assigned to a name (`M.x = function`); a deeper owner (`a.b.c`); the `...` parameter. Lua has no classes | `function_definition`, `implicit_variable_declaration`, `variable_declaration` |
| `typescript.scm` | 9 | Classes, interfaces, functions, methods, method signatures wherever they stand, `async`, parameters, `extends`, imports. The `tsx` row shares it | Abstract classes, enums, type aliases; arrow functions bound to a name; destructured and rest parameters; `implements`; generators | `abstract_class_declaration`, `ambient_declaration`, `enum_declaration`, `generator_function_declaration`, `lexical_declaration`, `public_field_definition`, `type_alias_declaration`, `variable_declaration` |
| `scala.scm` | 9 | Classes, objects, traits, functions (defined and declared), parameters, extended types, imports | Enums, givens, extensions; class parameters; import selectors (`{A, B}`, `_`) stop at the path before them; an extended type with type arguments | `enum_definition`, `export_declaration`, `extension_definition`, `given_definition`, `type_definition`, `val_declaration`, `val_definition`, `var_declaration`, `var_definition` |
| `rust.scm` | 10 | Structs, traits, functions, methods by their `impl` (also generic), `async`, parameters with `self`, `use` | Enums, unions, modules, macros; an `impl` on a reference or a path type; pattern parameters | `attribute_item`, `const_item`, `enum_item`, `extern_crate_declaration`, `field_declaration`, `foreign_mod_item`, `inner_attribute_item`, `let_declaration`, `macro_definition`, `mod_item`, `static_item`, `type_item`, `union_item` |

## The repositories and the scripts

`repos.txt` lists 3 to 5 repositories per language, 29 in all, each pinned to the commit its release tag pointed at on 2026-12-06. The first of each language is the one `research-template-engine.md` section 2 measured; Epic E15 added the others and says why each was picked (`docs/closed/E15-language-engine-measurements/EPIC.md`, "The repositories"). `clone_repos.py` fetches that one commit into a bare clone under `repos/`, named by the language and the last part of the URL (`repos/go-gin.git`). The code is only ever read from git's objects: nothing is checked out, built or run, and nothing of it is committed here.

- **`m1.py`** applies fix M1 of 04: a path is left out when a folder above it is `test`, `tests`, `spec`, `fixtures`, `examples`, `testdata`, `vendor`, `deps` or `third_party`, or when its name is like `x.spec.y` or `x.test.y`. It prints, per repository, the files and the files with a parse error (`root_node.has_error`), before and after M1. Go's `_test.go` files are not in 04's list, so they stay; a third pair of columns leaves them out too.
- **`bench.py`** prints, per repository, the files, the thousands of lines, and the seconds for loading the grammar and compiling the query, for parsing, and for turning trees into facts. One process, one run.

E14's one run of `m1.py` on 2026-12-06, one repository per language. The 29 repositories of step 6.2 are in [`RESULTS.md`](RESULTS.md): the same seven rows are there, and 9 files in 6 of the other repositories still fail after M1.

| Language | Repository at tag | Files | Fail | Files after M1 | Fail after M1 |
| --- | --- | --- | --- | --- | --- |
| Go | prometheus `v3.15.1` | 731 | 0 | 717 | 0 |
| PHP | laravel/framework `v13.39.0` | 3,170 | 1 | 1,824 | 0 |
| Ruby | sinatra `v4.2.1` | 147 | 0 | 53 | 0 |
| Lua | kong `3.9.4` | 1,260 | 1 | 595 | 0 |
| TypeScript | nestjs/nest `v12.3.2` | 2,176 | 2 | 1,549 | 0 |
| Scala | playframework `3.0.12` | 803 | 0 | 509 | 0 |
| Rust | tokio `tokio-1.54.1` | 811 | 0 | 487 | 0 |

The file and failure counts are those of `research-template-engine.md` sections 2 and 3.

## Not rebuilt

- Fixes M2 to M4, and every language outside the seven (rulings LANG-1 and D6).
- The duplicate-id fix (O1) and import resolution inside the engine: E15 measures both outside it, in `ids.py` and `compare_python_edges.py`.
- The conformance test, the coverage check and the reference-corpus budget of 04.
- The benchmarks of the prototype's pairwise nesting, threads, the process pool, the facts cache and peak memory.
- Hashes in `requirements.txt`: the pins are exact versions only.
