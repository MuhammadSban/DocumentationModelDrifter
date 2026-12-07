# Decision brief: the open language-engine questions O1 to O5

Question: what should the human rule on rows O1 to O5 of `docs/decisions/OPEN-DECISIONS.md`, and on what evidence?

Written 2026-12-06 for Phase 6 build order step 6.2 (Epic E15). **Nothing here is a ruling.** Each section ends with a draft in the form of `docs/templates/RULED.md`; a draft is not filed and no agent may cite it. Only the human rules, and the human may rule differently.

Every number comes from [`RESULTS.md`](RESULTS.md), the output of the scripts in this folder on 29 repositories, 3 to 5 for each of the seven languages (ruling LANG-1), at pinned release commits. Sums over a language are added from its rows. "Barshan" is whoever builds the engine after the release (ruling LANG-2).

What the numbers are not:

- 29 repositories are a sample, picked to differ in kind. A rate here is a measurement, not a guarantee for the next repository.
- The query files are E14's: each reads the common declarations of its language and lists what it misses in the [README](README.md). A fuller query file reads more definitions and can find more duplicate ids.
- The fix and the resolvers are measurement code beside the engine (`ids.py`, `compare_python_edges.py`). The engine itself is not changed.

## O1

**The question.** How does the engine keep ids unique when one file defines the same name twice?

**The numbers** (RESULTS, "O1: duplicate ids"). 2,350 duplicate ids in 1,211 of 14,005 files.

| Language | Files with a duplicate | Duplicate ids | Main causes | Left after the proposed fix |
|---|---|---|---|---|
| Go | 4 of 1,239, in 1 of 4 repositories | 4 | several `func init()` 4 | 4 |
| PHP | 6 of 4,124, in 2 of 4 | 11 | definitions in `if`/`else` branches 8 | 11 |
| Ruby | 67 of 1,724, in 4 of 4 | 101 | a class method beside an instance method 60, branches 20, unread blocks 15 | 0, by dropping 133 elements |
| Lua | 9 of 793, in 2 of 4 | 21 | branches 14, `do` blocks 6 | 21 |
| TypeScript | 91 of 3,338, in 5 of 5 | 292 | overloads 189, namespaces and other unread blocks 48, accessors 29 | 111 |
| Scala | 948 of 2,043, in 4 of 4 | 1,773 | class beside companion object 1,036, overloads 571 | 1,188 |
| Rust | 86 of 744, in 4 of 4 | 148 | trait methods 74, `#[cfg]` twins 51, several impl blocks 23 | 77 |

What the three proposed rules do:

- **Parameter types for an overloaded name** resolves most overloads: of 760 ids with that cause, 43 are left, where two signatures differ only in something that is not a parameter type. It also separates a getter from a setter: 3 of 29 are left.
- **The trait in the id** removes all 74 Rust trait ids, when the trait is written with its type arguments (`A.From<u8>::from`).
- **Keep-last for Ruby** leaves no duplicate, but 60 of Ruby's 101 ids are a class method beside an instance method of the same name (`def self.settings` and `def settings`). Both exist at runtime, and keep-last drops one. It also drops the first body of a module opened twice: 30 elements in rake alone.

What no rule reaches: 1,412 ids, 60 % of all. 1,036 are a Scala class and its companion object. The rest are definitions in the branches of a condition (77), in blocks the query file does not read (105), inside a type that is itself duplicated (93), in several Rust impl blocks (24), and Go's `init` (4).

Go, PHP and Lua, which 04 lists as "not affected", have duplicate ids in 5 of their 12 repositories.

Options measured for the two named gaps (RESULTS, third table):

| Case | Option | Ids left | Elements dropped |
|---|---|---|---|
| Scala companion | Keep the last | 66 | 5,273 of 25,351 (21 %) |
| Scala companion | A marker in the object's id (`Order$`) | 71 | 0 |
| Scala companion | One merged element | 90 | 1,038 |
| Go `init` | Keep the last | 0 | 4 |
| Go `init` | A counter in the id (`init#2`) | 0 | 0 |
| Go `init` | `init` is not an element | 0 | 194 |

**The options.**

1. **The proposal as written**: the three rules. Cheapest to state. It leaves duplicate ids in every language but Ruby, so `INVALID_MODELS` on ordinary Go, PHP, Lua, TypeScript, Scala and Rust code, and it gives Ruby a model that silently lacks 133 elements.
2. **The proposal, plus one rule per named gap**: a marker for a Scala object, a counter for Go's `init`, and a marker for a Ruby class method in place of keep-last for that case. What is left is about 300 ids of the kinds branches, unread blocks and duplicated types (not measured as one combination: added from the tables above). Still `INVALID_MODELS` on those files.
3. **Option 2, plus keep-last as the last rule in every language.** Whatever the named rules leave, the last definition is the element, which is what Python does today (`_collect` in `structural_model.py`). Ids are always unique, so a duplicate can never cause `INVALID_MODELS`. The cost is that the model shows one branch of an `if`/`else` pair and one of two `#[cfg]` twins.
4. **Keep-last only, in every language, no types and no markers.** The least code, no new capture. It drops every overload but one, 5,273 Scala elements and the Ruby class methods: the model is unique and wrong in the places users look.

**What each costs.**

| | Barshan builds | Pod contract | Model schema |
|---|---|---|---|
| 1 | Two captures (`@param.type`, `@trait`), three rules | No change | No new key. Ids gain `(`, `,`, `)`, `::`, `<`, `>` for the affected names |
| 2 | Option 1, plus three small rules and one more capture or node test per rule | No change | As 1, plus `$` and `#` in an id |
| 3 | Option 2, plus one general rule | No change | As 2 |
| 4 | One general rule | No change | No change |

No option changes a Python id, so a Python-only repository's models stay byte-identical. In every option but 4, adding a second overload renames the first one's id (`A.go` becomes `A.go(int)`), which the check reports as one element removed and two added.

**Recommendation: option 3.** The measurements say the three rules are right where they apply and cover 40 % of the problem. The named gaps are few and each has an option that drops nothing. A last rule that can never fail is what lets a language ship with `on_error`-style confidence: no file can make the model invalid.

**Draft ruling (not filed).**

```markdown
# O1: How are duplicate ids resolved in the language engine?

ID: O1 · Date: <YYYY-MM-DD> · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

The engine resolves a duplicate id in this order, the same for every language. A method of a Rust trait impl carries the trait, with its type arguments, in its id. A name defined more than once in one scope carries its parameter types, in the languages whose query file captures them. A Scala object that shares its name with a class or trait carries a `$` after its name. A Ruby class method carries a marker that an instance method does not. The second and later `func init()` of a Go file carry a counter. Whatever still collides keeps its last definition, as Python does today.

A name defined once keeps its plain id. Python ids do not change.

## Forecloses

Not: `INVALID_MODELS` because two definitions of one file share an id.
Not: keep-last as the first or only rule.
Not: a change to any id that Python has today.

## Context

Row O1 proposed three rules. Measured on 29 repositories (Epic E15), they leave 1,412 of 2,350 duplicate ids, 1,036 of them a Scala class beside its companion object, and keep-last drops 133 Ruby elements that exist at runtime. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
```

### The TypeScript test

**The question.** Can TypeScript move to language wave 1 by reading `method_signature` only inside interfaces, without the O1 fix?

**The numbers** (RESULTS, "The TypeScript test"). No.

| | Duplicate ids, 5 repositories | Repositories with a duplicate |
|---|---|---|
| `method_signature` read everywhere (today) | 292 | 5 of 5 |
| Read only inside an interface | 119 | 5 of 5 |
| Read everywhere, with the proposed fix | 111 | 5 of 5 |

- The narrow query removes the overloads written in classes, and with them every constructor overload (9 to 0): a constructor overload is a `method_signature` in a class body, so it does not stand in the way.
- What stays: overloads inside interfaces (45), a getter beside a setter (26), a `static` method beside an instance method (12), and functions in several namespaces (33).
- It costs elements. 1,308 signatures outside an interface are no longer read, and for 904 of them no method with a body has that name: the methods of a `declare class` and of an object type disappear from the model (723 of the 904 in typeorm).

TypeScript stays in wave 2. It needs the O1 rules, and it is also the language with the most files that fail to parse (O2).

## O2

**The question.** When the grammar cannot fully read a file, does the check stop, or does it read the rest and say which files it read in part?

**The numbers** (RESULTS, "O2: files the grammar cannot fully read"). After fix M1, 9 files in 6 of the 29 repositories still fail. 04 states 0 for all seven languages, from one repository each.

| Language | Files failing after M1 | Repositories with one |
|---|---|---|
| Go, Ruby, Lua, Rust | 0 of 4,500 | 0 of 16 |
| PHP | 2 of 4,124 | 1 of 4 (WordPress) |
| TypeScript | 6 of 3,338 | 4 of 5 (typeorm, vuejs/core, excalidraw, rxjs) |
| Scala | 1 of 2,043 | 1 of 4 (scalafmt) |

- 6 of the 9 are production files: 2 in WordPress, 2 in typeorm, 2 in vuejs/core. The grammar is behind the language: `export type * from "…"` (TypeScript 5.0) and a PHP function named `readonly`.
- The other 3 are a test set-up file, a type-test file and a benchmark resource, in places M1's list does not name.
- The unreadable share of a failing file is small: 0.0 % to 5.7 % for 5 of the 6 production files, 15.9 % for the sixth. The largest is 22.8 %, in a test file.
- With `fail`, each of these 6 repositories gets `PARSE_FAILED` and no verdict at all, on code that compiles.
- Newer grammars exist for PHP (0.25.2) and Scala (0.26.14); whether they read these files was not measured. For TypeScript the pin is the newest release.

Go's test files: 495 of the 1,239 Go files M1 keeps are `_test.go` (40 %; 273 of 717 in prometheus). None fails to parse, so leaving them out changes no failure count. It changes what the model holds: they are test code, which M1 exists to leave out, and they add 122 of prometheus's 630 package pairs (O3).

What I would add to M1's list: `_test.go`. It is a naming rule of the Go toolchain, not a habit. I would not add names for the other 3 files: each is one file in one repository, and a longer list of guesses hides production code sooner or later.

**The options.**

1. **`fail` for all seven rows, no list.** The plan of 04. No contract change. 3 of the 29 repositories get no verdict because of production files, 6 of 29 counting test files.
2. **`skip` for all seven rows, with the "partly read" list in the answer.** No repository loses its verdict. A change inside an unreadable region is not seen, and the answer says which files.
3. **`skip` with the list for TypeScript, PHP and Scala; `fail` for Go, Ruby, Lua and Rust.** The rows that measured 0 on 16 repositories keep today's strictness. The list is in the contract once, and is empty for those four.
4. **`skip` for the three rows, and the list only in drifter's own output** (the log and the job summary), not in the answer. No contract change and no wait for Team 16. Whoever reads only the answer cannot tell a full read from a partial one.

**What each costs.**

| | Barshan builds | Pod contract | Model schema |
|---|---|---|---|
| 1 | Nothing beyond the engine | No change | No change |
| 2 | Dropping captures inside an `ERROR` subtree; the list; tests on the 9 files | **Changes**: one new field in the answer; Team 16 must agree | No change |
| 3 | As 2, per row | **Changes**, as 2 | No change |
| 4 | As 2, without the answer field | No change | No change |

In 2 and 3 the field can be optional and left out when the list is empty, so every answer for a Python-only repository stays byte-identical. PHP is in language wave 1, so with option 2 or 3 wave 1 is no longer free of a contract change, unless PHP ships as `fail` first and moves to `skip` with wave 2.

**Recommendation: option 3**, with `_test.go` added to M1, PHP shipped as `fail` in wave 1 and moved to `skip` together with TypeScript and Scala in wave 2, when the contract change is agreed. A `fail` row keeps its budget of 0 on its reference corpus, as 04 says.

**Draft ruling (not filed).**

```markdown
# O2: Does the answer gain the "partly read" list, and which rows skip?

ID: O2 · Date: <YYYY-MM-DD> · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Yes. The answer gains an optional list of the files that were read in part, left out when it is empty. The change is put to Team 16 before language wave 2 is built.

Go, Ruby, Lua and Rust are `fail` rows. TypeScript and Scala are `skip` rows. PHP is a `fail` row in language wave 1 and becomes a `skip` row with wave 2.

Fix M1 also leaves out Go's `_test.go` files.

## Forecloses

Not: a `skip` row before the pod contract carries the list.
Not: a list that appears in the answer of a repository where every file was read in full.
Not: more names in M1's list without a measurement.

## Context

04 measured 0 failing files after M1 on one repository per language. On 29 repositories (Epic E15), 9 files in 6 repositories fail, 6 of them production files in WordPress, typeorm and vuejs/core, and none in Go, Ruby, Lua or Rust. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
```

## O3

**The question.** Does Go get `imports` edges, which need a node for a package?

**The numbers** (RESULTS, "O3: Go import paths"), without `_test.go` files; with them in brackets.

| Repository | Kind | Packages | Import paths | Inside the module | Package pairs |
|---|---|---|---|---|---|
| prometheus | Application | 114 | 3,518 | 955 (27 %) | 508 (630) |
| caddy | Application | 48 | 1,923 | 419 (22 %) | 201 (214) |
| gin | Framework | 7 | 214 | 20 (9 %) | 11 (12) |
| cobra | Library | 2 | 105 | 5 (5 %) | 1 (1) |

- A pair is one importing folder and one imported folder inside the same module: one `imports` edge between two `package` nodes. Today Go gets none.
- Every inside path named a folder that has Go files (`no_package` is 0 without tests), so resolution through `go.mod` did not fail once.
- prometheus has 4 `go.mod` files, and 1 import crosses from one module to another. The other three repositories have one module.
- Half to four fifths of all import paths are the standard library, and a tenth to a quarter point outside the repository. Neither gives an edge in any option, as `import json` gives none in Python.
- For scale: this repository's Python model has 152 `imports` edges over 70 files.

**The options.**

1. **No import edges for Go**, as the first version of 04 says. An application's model then has no dependency graph: 508 edges are missing for prometheus, 201 for caddy. A library loses almost nothing.
2. **A `package` node kind**: one node per folder with Go files, and an `imports` edge per pair. The schema gains a kind, and the engine gains one import style that reads `go.mod`.
3. **Edges between files, no new kind**: an edge from the importing file to every file of the imported folder. No schema change, and several times as many edges as pairs, most of them saying nothing a pair does not.

**What each costs.**

| | Barshan builds | Pod contract | Model schema |
|---|---|---|---|
| 1 | Nothing | No change | No change |
| 2 | Reading `go.mod` (also several per repository), a folder node, one import style | No change to the routes; the models it returns hold a new kind | **Changes**: a new node kind, `package`. Only Go models contain it |
| 3 | Reading `go.mod`, the same import style | No change | No change |

**Recommendation: option 1 for language wave 1, and option 2 as its own step after it.** Go can ship without edges and say so; nothing later breaks, because adding nodes and edges is a change every Go repository sees once, like a grammar upgrade. Option 2 is worth building: for the two applications measured, the pairs are the larger half of what a structural model is for. It was not prototyped here, on the brief's word.

**Draft ruling (not filed).**

```markdown
# O3: Does Go get import edges?

ID: O3 · Date: <YYYY-MM-DD> · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Go ships in language wave 1 without `imports` edges, and its documentation says so.

After wave 1, a `package` node kind is added for Go as a step of its own: one node per folder with Go files, and one `imports` edge per pair of packages inside one module, resolved through `go.mod`. That step changes the model schema and carries its own design.

## Forecloses

Not: holding Go back until it has import edges.
Not: edges from a file to every file of an imported package.
Not: a `package` kind in the model of any other language as part of this ruling.

## Context

Go imports a package, not a file, so 04 gave it no edges. Measured on four repositories (Epic E15), a `package` kind would add 508 and 201 edges for two applications and 11 and 1 for a framework and a library. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
```

## O4

**The question.** Do the new languages get a behavioral model?

**The numbers.** None: the brief asked for a reading, not a measurement. [`O4-behavioral-models.md`](O4-behavioral-models.md) lists the seven kinds of fact today's Python model reads. Three are local shapes a query file gives for TypeScript (functions, the guard, the variable). Four depend on the order of statements and on every other statement in a body, which the four capture names of 04 cannot say. Row N2 of `OPEN-DECISIONS.md` records that the Python miner finds 0 states on this repository.

**The options.**

1. **No behavioral model for the new languages for now.** They ship with a structural model. The question returns with step d of 04, which moves Python's behavioral model onto the template and needs a statement-level vocabulary anyway.
2. **A reduced behavioral model for TypeScript** from the four names of 04: a guard with an assignment in its body. It is not the Python model: no exit guards, and it accepts assignments Python refuses.
3. **Design the statement-level vocabulary now**, for Python and TypeScript together, before any language wave.

**What each costs.**

| | Barshan builds | Pod contract | Model schema |
|---|---|---|---|
| 1 | Nothing now | No change | No change. `behavioral.json` for a repository without Python holds no states, as it does today |
| 2 | Four captures and a second, weaker miner | No change | No change, but two languages mean different things by one model |
| 3 | A second vocabulary and a rule that walks a block in order, before wave 1 | No change | No change |

**Recommendation: option 1.** The model's worth is itself open (N1, N2), and the one design that would serve both Python and TypeScript is the work of step d. Building a weaker miner first means maintaining two.

**Draft ruling (not filed).**

```markdown
# O4: Is there a behavioral model for the new languages?

ID: O4 · Date: <YYYY-MM-DD> · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Not in the language waves. The seven languages ship with a structural model only.

A behavioral model for another language is decided again when step d moves Python's behavioral model onto the template, and after N2 is answered. TypeScript is the first candidate.

## Forecloses

Not: a behavioral vocabulary as part of language wave 1 or 2.
Not: a second, weaker behavioral miner for one language.

## Context

Row O4 was not prototyped. A reading of `behavioral_model.py` (Epic E15) shows four of the seven kinds of fact it needs depend on statement order, which the four capture names of 04 do not give. Detail: docs/research/language-engine-prototype/O4-behavioral-models.md.
```

## O5

**The question.** Do Python's edges come out the same from the template as from today's generator, which is the gate of step b?

**The numbers** (RESULTS, "O5: Python edges on the template"), at commit `3d27a4f` of this repository: 152 `imports` and 2 `inherits` edges.

| Resolver | `imports` identical | `imports` the baseline does not have | `inherits` identical |
|---|---|---|---|
| The fixed menu of 04 (`dotted`; one class of that name) | 101 of 152 | 35 | 1 of 2 |
| Through each module's bindings, with `python.scm` extended | 152 of 152 | 0 | 2 of 2 |

- **The menu misses 51 imports**, all of one kind: `from drifter import check`, where the name after `import` is itself a module. The `@import` text is `drifter`, and the edge belongs to `drifter.check`.
- **The menu adds 35 imports**, all of one kind: a text without a dot (`drifter`) matches exactly one file, the package's `__init__.py`. Today's rule matches by suffix only a name with a dot, so that `import json` can never reach a `utils/json.py`.
- **The menu misses 1 of 2 `inherits` edges**: two classes are named `Reader`, one in `Source/drifter/check.py` and one in a test. Today's rule finds the right one through the names the module binds.
- **154 of 154** needs two more capture names (`@import.name`, `@import.alias`), one record per name an import binds, and today's three rules written over those records: the suffix match, the submodule first, and base classes through bindings. `compare_python_edges.py` holds them in about 90 lines.

What this does not show: the pinned commit has 563 import records and none is relative, and it has 2 `inherits` edges. The relative-import rule is written and compared, but on no real relative import. The goldens (`model-golden-outputs.json`) and a Python reference corpus were not compared.

**The options.**

1. **The menu as 04 has it.** Python's edges change: 51 lost and 35 new on this repository alone. Step b's gate, byte-identical, fails.
2. **Add the binding rules to the menu**, as one more import style and one more `inherits` rule, open to every language, as 04 already says for this case. Step b's gate is then reachable, and measured as met on this repository.
3. **Keep Python's edges on `ast`** and take only its elements from the template. Two parsers for one language, for good: decision D1 ("drop `ast`") is given up in part.

**What each costs.**

| | Barshan builds | Pod contract | Model schema |
|---|---|---|---|
| 1 | Nothing | **Breaks** the byte-identical output it requires | No change |
| 2 | Two captures, the import records, one import style, binding-based `inherits`; about 90 lines here | No change | No change |
| 3 | A second parse of every Python file | No change | No change |

**Recommendation: option 2**, and step b's gate widened before step c: 154 of 154 here, the goldens byte-identical, and at least one Python repository that uses relative imports.

**Draft ruling (not filed).**

```markdown
# O5: How do Python's edges move onto the template?

ID: O5 · Date: <YYYY-MM-DD> · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Python's `imports` and `inherits` edges are resolved on the template as `generate_structural` resolves them today: an import by the module id or the one id that ends in a dotted name, a `from` import of a submodule to that submodule, a relative import against the package, and a base class through the names its module binds. These rules join the engine's menu and are open to every language.

Step c does not start until step b shows, with the engine's own code, every edge identical on this repository, on `model-golden-outputs.json`, and on one Python repository that uses relative imports.

## Forecloses

Not: the `dotted` style and the "one class of that name" rule for Python.
Not: Python's edges staying on `ast` after step d.
Not: step c on the evidence of this repository alone.

## Context

Row O5 was not compared. At commit 3d27a4f (Epic E15), the fixed menu of 04 gives 101 of 152 `imports` edges, 35 the baseline does not have, and 1 of 2 `inherits` edges; resolving through each module's bindings gives 154 of 154. The commit has no relative import. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
```

## Measured differently from the proposal files

The proposal files are not edited by Epic E15. These are the places where a measurement and a proposal file disagree.

| Proposal file says | Measured |
|---|---|
| 04, "Left over after M1 to M4": Go, Rust, Ruby, Scala, PHP, Lua and TS have 0 files still failing, so each row is `fail` | 9 files in 6 of 29 repositories fail after M1: PHP 2, TypeScript 6, Scala 1. Go, Ruby, Lua and Rust are 0 on 16 repositories |
| 04, "duplicate ids": "Not affected: C, Go, JavaScript, PHP and Lua, which have no overloading" | Go 4, PHP 11 and Lua 21 duplicate ids, from `init`, from definitions in `if`/`else` branches and from `do` blocks |
| 04 and 05, O1: three rules resolve the duplicates | They leave 1,412 of 2,350. The largest single cause, a Scala class beside its companion object (1,036), is named in neither file |
| 04: "Redefinition (Ruby): keep the last, the same rule as Python today" | 60 of Ruby's 101 duplicate ids are a class method beside an instance method, where both exist and keep-last drops one |
| 05, suggestion 1: capturing `method_signature` only inside interfaces "would likely remove the duplicates and move TS to wave 1" | 119 duplicate ids stay, in 5 of 5 repositories, and 904 methods leave the model |
| 05, waves: wave 1 (Go, PHP, Ruby, Lua) needs "only the engine (Ruby: keep the last definition)" | Go, PHP and Lua need a rule for duplicates too, and Ruby's keep-last needs the class-method case solved first |
| 04, "The one part that does not fit a template": Python uses the `dotted` style and "one class of that name" | That gives 101 of 152 `imports` and 1 of 2 `inherits` edges on this repository, and 35 edges today's generator does not draw |
| 04, limit 4: the behavioral model is "a second, small vocabulary" of four names | Four of the seven kinds of fact the Python model reads depend on statement order (a reading, not a measurement) |
