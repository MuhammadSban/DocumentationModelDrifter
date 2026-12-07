# Results of the measurements for O1 to O5

Question: what do the measurement scripts of this folder print, on which repositories, and what does each column count?

Every table below is the exact output of one command, run on 2026-12-06 with Python 3.13.13 on Windows 11 and the pins of `requirements.txt`, on the 29 repositories of `repos.txt` at their pinned commits. `python check_results.py` runs the six commands again and fails if one prints anything that is not in this file. To rerun them, build the environment and run `python clone_repos.py` as the [README](README.md) says. The reading of these numbers, with the options for each open question, is in [`DECISIONS-BRIEF.md`](DECISIONS-BRIEF.md).

A repository is named by its language and the last part of its URL: `php-framework` is `laravel/framework`, `typescript-core` is `vuejs/core`. All counts are on the files fix M1 keeps, except the first two number columns of the first table.

## O2: files the grammar cannot fully read

- `files`, `failed`: every file of the language, and those with a parse error.
- `files_after_M1`, `failed_after_M1`: the same after fix M1 of 04 leaves out test, fixture and vendored paths.
- `files_without_go_tests`, `failed_without_go_tests`: the same when `_test.go` files are left out too. M1's list does not cover them.
- The lines under the table name each file that still fails after M1: the share of its bytes inside an `ERROR` or a missing node, and the first line the grammar could not read.

`python m1.py`

```
repository files failed files_after_M1 failed_after_M1 files_without_go_tests failed_without_go_tests
go-prometheus 731 0 717 0 444 0
go-gin 98 0 97 0 57 0
go-cobra 36 0 36 0 19 0
go-caddy 389 0 389 0 224 0
php-framework 3170 1 1824 0 1824 0
php-guzzle 149 0 77 0 77 0
php-composer 653 0 323 0 323 0
php-WordPress 1900 2 1900 2 1900 2
ruby-sinatra 147 0 53 0 53 0
ruby-rails 3340 0 1519 0 1519 0
ruby-jekyll 160 0 107 0 107 0
ruby-rake 95 0 45 0 45 0
lua-kong 1260 1 595 0 595 0
lua-luarocks 162 0 103 0 103 0
lua-Penlight 114 0 40 0 40 0
lua-lazy.nvim 65 0 55 0 55 0
typescript-nest 2176 2 1549 0 1549 0
typescript-typeorm 3625 2 575 2 575 2
typescript-core 491 2 293 2 293 2
typescript-excalidraw 513 1 407 1 407 1
typescript-rxjs 759 2 514 1 514 1
scala-playframework 803 0 509 0 509 0
scala-cats 835 1 675 0 675 0
scala-gatling 786 0 621 0 621 0
scala-scalafmt 305 1 238 1 238 1
rust-tokio 811 0 487 0 487 0
rust-ripgrep 105 0 85 0 85 0
rust-serde 208 0 58 0 58 0
rust-axum 296 0 114 0 114 0

still failing after M1: repository, file, share of its bytes the grammar could not read, first such line
php-WordPress wp-includes/class-wp-block-processor.php 0.0% line 1946: const VOID = 'void';
php-WordPress wp-includes/php-compat/readonly.php 15.9% line 34: function readonly( $readonly_value, $current = true, $display = true ) {
scala-scalafmt scalafmt-benchmarks/src/resources/scala-js/OptimizerCore.scala 0.5% line 1169: inline(allocationSites, Some(treceiver), targs, target,
typescript-core packages/compiler-sfc/src/parse.ts 0.5% line 55: scriptAst?: import('@babel/types').Statement[]
typescript-core packages/runtime-dom/src/jsx.ts 0.1% line 1027: in2?: Numberish | undefined
typescript-excalidraw setupTests.ts 0.1% line 75: >();
typescript-rxjs spec-dtslint/observables/using-spec.ts 22.8% line 5: const o = using(() => {}, () => a$); // $ExpectType Observable<A>
typescript-typeorm packages/typeorm/src/data-source/index.ts 5.7% line 2: export type * from "./DataSourceOptions"
typescript-typeorm packages/typeorm/src/index.ts 1.6% line 10: export type * from "./common/EntityTarget"
```

## O1: duplicate ids

A duplicate id is a name that two or more definitions outside a function body share in one file. An element is a definition outside a function body. The causes, decided by the syntax around the definitions (`duplicates.cause`):

| Column | Cause |
|---|---|
| `overload` | The same name with different parameters, or a signature beside its implementation (TypeScript, Scala) |
| `constructor` | A TypeScript constructor with overload signatures |
| `trait` | Rust methods of one type that sit in impls of different traits, or one in a trait impl and one not |
| `class_instance` | A method of the class beside an instance method: Ruby `def self.x` or `class << self`, TypeScript `static` |
| `getter_setter` | A TypeScript `get x()` beside a `set x()` |
| `companion` | A Scala class or trait beside an object of the same name |
| `init` | Several `func init()` in one Go file |
| `conditional` | Definitions in different branches of an `if`, or under different Rust `#[cfg]` attributes |
| `container` | Definitions in different blocks the query file does not read: a Rust `mod`, a TypeScript `namespace`, a Lua `do` block, an anonymous class |
| `impl_blocks` | Rust methods in several impl blocks: one type with different type arguments, or a type the query file does not read |
| `parent` | Definitions inside two definitions that share an id themselves |
| `reopened` | A Ruby class or module opened twice in one file |
| `redefinition` | The same name defined again in the same block |
| `other` | A class and a function with one id |

The first table counts the duplicate ids as the prototype of E14 reads them. The second applies the proposed fix (`ids.py`: parameter types in the id for a name defined more than once in TypeScript and Scala, the trait in the id for Rust, keep-last for Ruby) and counts the ids that still collide; `dropped_by_keep_last` is the number of elements Ruby's keep-last removes, each dropped definition with everything inside it. The third measures, on top of the fix, each option for the two cases no rule reaches: `elements_dropped` is how many elements the option removes.

`python duplicates.py`

```
duplicate ids, per cause
repository files files_with_duplicates duplicate_ids overload constructor trait class_instance getter_setter companion init conditional container impl_blocks parent reopened redefinition other
go-prometheus 717 4 4 0 0 0 0 0 0 4 0 0 0 0 0 0 0
go-gin 97 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
go-cobra 36 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
go-caddy 389 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
php-framework 1824 1 2 0 0 0 0 0 0 0 1 0 0 1 0 0 0
php-guzzle 77 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
php-composer 323 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
php-WordPress 1900 5 9 0 0 0 0 0 0 0 7 0 0 2 0 0 0
ruby-sinatra 53 3 6 0 0 0 5 0 0 0 0 1 0 0 0 0 0
ruby-rails 1519 57 86 0 0 0 47 0 0 0 20 14 0 3 1 1 0
ruby-jekyll 107 3 5 0 0 0 5 0 0 0 0 0 0 0 0 0 0
ruby-rake 45 4 4 0 0 0 3 0 0 0 0 0 0 0 1 0 0
lua-kong 595 7 14 0 0 0 0 0 0 0 7 6 0 0 0 1 0
lua-luarocks 103 2 7 0 0 0 0 0 0 0 7 0 0 0 0 0 0
lua-Penlight 40 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
lua-lazy.nvim 55 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
typescript-nest 1549 37 110 81 3 0 6 12 0 0 0 8 0 0 0 0 0
typescript-typeorm 575 20 118 93 5 0 6 4 0 0 2 8 0 0 0 0 0
typescript-core 293 17 38 8 0 0 0 5 0 0 0 25 0 0 0 0 0
typescript-excalidraw 407 7 8 0 0 0 2 2 0 0 1 3 0 0 0 0 0
typescript-rxjs 514 10 18 7 1 0 0 6 0 0 0 4 0 0 0 0 0
scala-playframework 509 215 540 234 0 0 0 0 227 0 0 45 0 33 0 0 1
scala-cats 675 342 451 40 0 0 0 0 361 0 0 12 0 38 0 0 0
scala-gatling 621 250 412 159 0 0 0 0 238 0 0 1 0 14 0 0 0
scala-scalafmt 238 141 370 138 0 0 0 0 210 0 0 0 0 18 0 0 4
rust-tokio 487 46 84 0 0 38 0 0 0 0 31 0 15 0 0 0 0
rust-ripgrep 85 11 15 0 0 4 0 0 0 0 10 0 1 0 0 0 0
rust-serde 58 12 25 0 0 12 0 0 0 0 10 0 3 0 0 0 0
rust-axum 114 17 24 0 0 20 0 0 0 0 0 0 4 0 0 0 0

duplicate ids left after the proposed fix, per cause, and the elements keep-last drops
repository elements duplicate_ids left_after_fix overload constructor trait class_instance getter_setter companion init conditional container impl_blocks parent reopened redefinition other dropped_by_keep_last
go-prometheus 10990 4 4 0 0 0 0 0 0 4 0 0 0 0 0 0 0 0
go-gin 1399 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
go-cobra 598 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
go-caddy 3745 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
php-framework 15928 2 2 0 0 0 0 0 0 0 1 0 0 1 0 0 0 0
php-guzzle 806 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
php-composer 3123 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
php-WordPress 13272 9 9 0 0 0 0 0 0 0 7 0 0 2 0 0 0 0
ruby-sinatra 718 6 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 6
ruby-rails 18403 86 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 92
ruby-jekyll 1215 5 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 5
ruby-rake 388 4 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 30
lua-kong 2568 14 14 0 0 0 0 0 0 0 7 6 0 0 0 1 0 0
lua-luarocks 740 7 7 0 0 0 0 0 0 0 7 0 0 0 0 0 0 0
lua-Penlight 654 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
lua-lazy.nvim 404 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0
typescript-nest 5632 110 34 10 1 0 18 0 0 0 0 5 0 0 0 0 0 0
typescript-typeorm 4581 118 32 23 0 0 1 0 0 0 1 7 0 0 0 0 0 0
typescript-core 1804 38 32 2 0 0 0 3 0 0 0 27 0 0 0 0 0 0
typescript-excalidraw 804 8 5 0 0 0 1 0 0 0 1 3 0 0 0 0 0 0
typescript-rxjs 1045 18 8 4 0 0 0 0 0 0 0 4 0 0 0 0 0 0
scala-playframework 5857 540 301 1 0 0 0 0 227 0 0 45 0 27 0 0 1 0
scala-cats 9998 451 404 2 0 0 0 0 361 0 0 6 0 35 0 0 0 0
scala-gatling 5196 412 252 0 0 0 0 0 238 0 0 1 0 13 0 0 0 0
scala-scalafmt 4300 370 231 1 0 0 0 0 210 0 0 1 0 15 0 0 4 0
rust-tokio 5459 84 46 0 0 0 0 0 0 0 31 0 15 0 0 0 0 0
rust-ripgrep 3223 15 11 0 0 0 0 0 0 0 10 0 1 0 0 0 0 0
rust-serde 1295 25 16 0 0 0 0 0 0 0 12 0 4 0 0 0 0 0
rust-axum 1425 24 4 0 0 0 0 0 0 0 0 0 4 0 0 0 0 0

options for a Scala class beside its companion object and for several func init() of one Go file
repository option duplicate_ids_left elements elements_dropped
go-caddy init=counter 0 3745 0
go-caddy init=drop 0 3626 119
go-caddy init=keep-last 0 3745 0
go-caddy the-fix-alone 0 3745 0
go-cobra init=counter 0 598 0
go-cobra init=drop 0 597 1
go-cobra init=keep-last 0 598 0
go-cobra the-fix-alone 0 598 0
go-gin init=counter 0 1399 0
go-gin init=drop 0 1385 14
go-gin init=keep-last 0 1399 0
go-gin the-fix-alone 0 1399 0
go-prometheus init=counter 0 10990 0
go-prometheus init=drop 0 10930 60
go-prometheus init=keep-last 0 10986 4
go-prometheus the-fix-alone 4 10990 0
scala-cats companion=keep-last 8 7676 2322
scala-cats companion=marker 8 9998 0
scala-cats companion=merge 9 9637 361
scala-cats the-fix-alone 404 9998 0
scala-gatling companion=keep-last 2 4451 745
scala-gatling companion=marker 3 5196 0
scala-gatling companion=merge 4 4958 238
scala-gatling the-fix-alone 252 5196 0
scala-playframework companion=keep-last 54 4942 915
scala-playframework companion=marker 58 5857 0
scala-playframework companion=merge 62 5628 229
scala-playframework the-fix-alone 301 5857 0
scala-scalafmt companion=keep-last 2 3009 1291
scala-scalafmt companion=marker 2 4300 0
scala-scalafmt companion=merge 15 4090 210
scala-scalafmt the-fix-alone 231 4300 0
```

## The TypeScript test

Two rows per repository, without the fix: `typescript.scm` reads a `method_signature` wherever it stands, `typescript-interfaces.scm` only inside an interface. `signatures_unread` counts the method signatures outside an interface, which the narrow query no longer reads; `methods_lost` counts those among them whose name has no method with a body in the same scope, so the method itself disappears from the model (a `declare class`, an object type).

`python duplicates.py --typescript`

```
the TypeScript test: duplicate ids without the fix, per cause, by query file
repository query elements duplicate_ids overload constructor trait class_instance getter_setter companion init conditional container impl_blocks parent reopened redefinition other signatures_unread methods_lost
typescript-nest typescript.scm 5632 110 81 3 0 6 12 0 0 0 8 0 0 0 0 0 292 142
typescript-nest typescript-interfaces.scm 5340 48 28 0 0 6 12 0 0 0 2 0 0 0 0 0 - -
typescript-typeorm typescript.scm 4581 118 93 5 0 6 4 0 0 2 8 0 0 0 0 0 949 723
typescript-typeorm typescript-interfaces.scm 3632 19 11 0 0 4 1 0 0 2 1 0 0 0 0 0 - -
typescript-core typescript.scm 1804 38 8 0 0 0 5 0 0 0 25 0 0 0 0 0 23 23
typescript-core typescript-interfaces.scm 1781 35 5 0 0 0 5 0 0 0 25 0 0 0 0 0 - -
typescript-excalidraw typescript.scm 804 8 0 0 0 2 2 0 0 1 3 0 0 0 0 0 16 16
typescript-excalidraw typescript-interfaces.scm 788 6 0 0 0 2 2 0 0 1 1 0 0 0 0 0 - -
typescript-rxjs typescript.scm 1045 18 7 1 0 0 6 0 0 0 4 0 0 0 0 0 28 0
typescript-rxjs typescript-interfaces.scm 1017 11 1 0 0 0 6 0 0 0 4 0 0 0 0 0 - -
```

## O3: Go import paths

One row per repository: the counts with `_test.go` files, then the same counts without them, in the columns that end in `_without_tests`. `go_mod_files` is the number of modules in the repository. An import path is `inside` when it starts with the module path of the nearest `go.mod` above the importing file, `sibling` when it names another module of the same repository, `standard` when its first part has no dot, and `outside` otherwise. `no_package` counts the inside paths that name a folder with no Go file among the counted files. `pairs` is the number of distinct pairs of importing folder and imported folder inside one module, a package's own test package left out: the `imports` edges a `package` node kind would add. `packages` is the number of folders with a Go file: the nodes it would add.

`python go_imports.py`

```
repository go_mod_files files packages imports inside sibling standard outside no_package pairs files_without_tests packages_without_tests imports_without_tests inside_without_tests sibling_without_tests standard_without_tests outside_without_tests no_package_without_tests pairs_without_tests
go-prometheus 4 717 116 6459 1728 1 3149 1581 0 630 444 114 3518 955 1 1734 828 0 508
go-gin 1 97 7 511 31 0 388 92 3 12 57 7 214 20 0 175 19 0 11
go-cobra 1 36 2 190 12 0 167 11 0 1 19 2 105 5 0 90 10 0 1
go-caddy 1 389 50 3123 601 0 2095 427 0 214 224 48 1923 419 0 1177 327 0 201

the modules: repository, folder of the go.mod file, module path
go-prometheus compliance compliance
go-prometheus . github.com/prometheus/prometheus
go-prometheus internal/tools github.com/prometheus/prometheus/internal/tools
go-prometheus web/ui/mantine-ui/src/promql/tools github.com/prometheus/prometheus/web/ui/mantine-ui/src/promql/tools
go-gin . github.com/gin-gonic/gin
go-cobra . github.com/spf13/cobra
go-caddy . github.com/caddyserver/caddy/v2
```

## O5: Python edges on the template

The baseline is `generate_structural` at commit `3d27a4f17aa867dae859441370b41714c67d7496` of this repository, the commit of the element comparison. Two resolvers read the template's facts:

- `menu`: the fixed menu of 04. An import text resolves by the `dotted` style, "exactly one matching file, or no edge"; a base class gives an edge only if exactly one class has that name.
- `bindings`: `python.scm` extended with `@import.name` and `@import.alias`, and imports and base classes resolved as `generate_structural` resolves them, written again in `compare_python_edges.py`.

An edge is identical when its `id`, `kind`, `source`, `target` and `file` are. Each unmatched edge is printed with the kind of import or base behind it.

`python compare_python_edges.py`

```
baseline edges: 154 (152 imports, 2 inherits)
menu: imports: 101 of 152 identical, 51 missing, 35 that the baseline does not have
menu: imports: 51 missing: a from-import that names a submodule
menu: missing imports:Source.GitHub_Connector.analysis->Source.GitHub_Connector.rules (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.analysis->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.analysis->Source.drifter.check (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.api->Source.Frontend.model_drift (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.api->Source.GitHub_Connector.course (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.api->Source.GitHub_Connector.rules (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.api->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.api->Source.Tester.api (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.api->Source.drifter.check (a from-import that names a submodule)
menu: missing imports:Source.GitHub_Connector.fetch->Source.GitHub_Connector.rules (a from-import that names a submodule)
menu: missing imports:Source.Tester.api->Source.Tester.own_system (a from-import that names a submodule)
menu: missing imports:Source.Tester.api->Source.Tester.pod_tests (a from-import that names a submodule)
menu: missing imports:Source.Tester.api->Source.Tester.unit_tests (a from-import that names a submodule)
menu: missing imports:tests.connector.test_analysis->Source.GitHub_Connector.analysis (a from-import that names a submodule)
menu: missing imports:tests.connector.test_analysis->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:tests.connector.test_analyze_drift->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_analyze_drift->Source.GitHub_Connector.rules (a from-import that names a submodule)
menu: missing imports:tests.connector.test_analyze_drift->Source.drifter.cli (a from-import that names a submodule)
menu: missing imports:tests.connector.test_errors->Source.GitHub_Connector.analysis (a from-import that names a submodule)
menu: missing imports:tests.connector.test_errors->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_errors->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:tests.connector.test_generate->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_generate->Source.drifter.cli (a from-import that names a submodule)
menu: missing imports:tests.connector.test_golden->Source.GitHub_Connector.analysis (a from-import that names a submodule)
menu: missing imports:tests.connector.test_golden->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:tests.connector.test_health->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_health->Source.GitHub_Connector.rules (a from-import that names a submodule)
menu: missing imports:tests.connector.test_index->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_javascript_analysis->Source.Frontend.model_drift (a from-import that names a submodule)
menu: missing imports:tests.connector.test_javascript_analysis->Source.GitHub_Connector.analysis (a from-import that names a submodule)
menu: missing imports:tests.connector.test_javascript_analysis->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_javascript_analysis->Source.drifter.check (a from-import that names a submodule)
menu: missing imports:tests.connector.test_javascript_analysis->Source.drifter.cli (a from-import that names a submodule)
menu: missing imports:tests.connector.test_model_golden->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_model_golden->Source.drifter.cli (a from-import that names a submodule)
menu: missing imports:tests.connector.test_sessions->Source.GitHub_Connector.course (a from-import that names a submodule)
menu: missing imports:tests.connector.test_slots->Source.GitHub_Connector.analysis (a from-import that names a submodule)
menu: missing imports:tests.connector.test_slots->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_slots->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:tests.connector.test_storage->Source.GitHub_Connector.api (a from-import that names a submodule)
menu: missing imports:tests.connector.test_storage->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:tests.drift.test_drift->Source.GitHub_Connector.analysis (a from-import that names a submodule)
menu: missing imports:tests.drift.test_drift->Source.GitHub_Connector.runs (a from-import that names a submodule)
menu: missing imports:tests.drifter.test_cli->Source.drifter.check (a from-import that names a submodule)
menu: missing imports:tests.drifter.test_cli->Source.drifter.cli (a from-import that names a submodule)
menu: missing imports:tests.drifter.test_report->Source.drifter.cli (a from-import that names a submodule)
menu: missing imports:tests.frontend.test_models_view->Source.Frontend.ui (a from-import that names a submodule)
menu: missing imports:tests.tester.test_api->Source.Tester.api (a from-import that names a submodule)
menu: missing imports:tests.tester.test_api->Source.Tester.client (a from-import that names a submodule)
menu: missing imports:tests.tester.test_api->Source.Tester.unit_tests (a from-import that names a submodule)
menu: missing imports:tests.tester.test_client->Source.Tester.client (a from-import that names a submodule)
menu: imports: 35 not in the baseline: one file matches a name without a dot
menu: not in the baseline imports:Source.GitHub_Connector.analysis->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:Source.GitHub_Connector.analysis->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:Source.GitHub_Connector.api->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:Source.GitHub_Connector.api->Source.Tester (one file matches a name without a dot)
menu: not in the baseline imports:Source.GitHub_Connector.api->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:Source.GitHub_Connector.fetch->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:Source.Tester.api->Source.Tester (one file matches a name without a dot)
menu: not in the baseline imports:Source.Tester.pod_tests->Source.Tester (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_analysis->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_analyze_drift->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_analyze_drift->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_errors->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_errors->tests.connector.test_analysis (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_fetch->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_generate->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_generate->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_golden->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_health->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_index->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_javascript_analysis->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_javascript_analysis->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_model_golden->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_model_golden->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_sessions->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_slots->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_slots->tests.connector.test_analysis (one file matches a name without a dot)
menu: not in the baseline imports:tests.connector.test_storage->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.drift.test_drift->Source.GitHub_Connector (one file matches a name without a dot)
menu: not in the baseline imports:tests.drifter.test_cli->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:tests.drifter.test_report->Source.drifter (one file matches a name without a dot)
menu: not in the baseline imports:tests.drifter.test_report->tests.drifter.test_cli (one file matches a name without a dot)
menu: not in the baseline imports:tests.tester.test_api->Source.Tester (one file matches a name without a dot)
menu: not in the baseline imports:tests.tester.test_client->Source.Tester (one file matches a name without a dot)
menu: not in the baseline imports:tests.tester.test_pod_tests->Source.Tester (one file matches a name without a dot)
menu: not in the baseline imports:tests.tester.test_unit_tests->Source.Tester (one file matches a name without a dot)
menu: inherits: 1 of 2 identical, 1 missing, 0 that the baseline does not have
menu: inherits: 1 missing: a base bound in the module
menu: missing inherits:Source.drifter.check:HistoryReader->Source.drifter.check:Reader (a base bound in the module)
bindings: imports: 152 of 152 identical, 0 missing, 0 that the baseline does not have
bindings: inherits: 2 of 2 identical, 0 missing, 0 that the baseline does not have
commit: 3d27a4f17aa867dae859441370b41714c67d7496
154 of 154 edges identical
```

## The element comparison of E14, unchanged

`python compare_python.py`

```
files: 70
extras, each a definition inside a function body: 43
commit: 3d27a4f17aa867dae859441370b41714c67d7496
1016 of 1016 elements identical
```
