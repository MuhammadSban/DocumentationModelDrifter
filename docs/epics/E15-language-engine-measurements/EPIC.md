# E15: Measure the open language-engine questions O1 to O5

Status: ratified · Owner: Claude (Fable 5.2)

W-row: none, the card says "no W-row" (Phase 6 build order step 6.2; `docs/state/WORK-ITEMS.md` names the step in its Next action list) · Branch: `E15-language-engine-measurements`

## Goal

When this Epic closes, `docs/research/language-engine-prototype/` holds the evidence the human needs to rule on rows O1 to O5 of `docs/decisions/OPEN-DECISIONS.md`: 29 repositories pinned in `repos.txt` (3 to 5 for each of Go, PHP, Ruby, Lua, TypeScript, Scala and Rust), one measurement script per question, a `RESULTS.md` that holds every table with the command that prints it, and a `DECISIONS-BRIEF.md` with one section per question: the numbers, two to four options, what each option costs Barshan, whether it changes the pod contract or the model schema, a recommendation, and the draft text of the ruling. Barshan builds the engine after the release (ruling LANG-2), and every number so far comes from one repository per language. It is Phase 6 build order step 6.2, as far as an agent goes: the human files the rulings, and this Epic files none.

The spec for this Epic is the card, the human's text for step 6.2, kept outside the repository at `phase6-steps/live-2026-12-06/step-6.2.v2.md` in the folder that holds this checkout, and the human's brief for this session, which made the work an Epic, named the evidence and set the limits repeated under "Out of scope". Where the card says `research/`, the folder is `docs/research/` (LANG-2, as reworded on 2026-12-06).

No `DESIGN.md`. The test of `docs/epics/README.md` is "only when the Epic changes a boundary, an invariant or a model in `docs/diagrams/`". This Epic changes none: nothing under `Source/` is edited (LANG-2), no check, command or route reads `docs/research/`, and the card says of its own models "Data flow: not changed" and "Behavior: not changed".

Out of scope, each the brief's limit:

- Any file outside `docs/research/language-engine-prototype/` and this Epic's folder. That leaves out `Source/`, the root `requirements.txt` and `pyproject.toml`, `docs/state/WORK-ITEMS.md`, `docs/proposals/language-engine/` and `docs/README.md`. Where a measurement differs from a proposal file, the brief says so and the proposal file stays as it is.
- Any write under `docs/decisions/RULED/`, and any change to `docs/decisions/OPEN-DECISIONS.md`: only the human rules. D6 is filed and stays.
- Another project's code in a commit: the repositories are cloned into the git-ignored `repos/`.
- Any language but Go, PHP, Ruby, Lua, TypeScript, Scala and Rust, plus Python for O5 (LANG-1, D6).
- A prototype of the `package` node kind (O3), of the "partly read" list (O2) or of a behavioral vocabulary (O4).
- The W5-3-JS lines of `WORK-ITEMS.md` and `docs/epics/E08-javascript-extraction/`.
- The closing commit, the merge and the rulings: the session stops after the audit.

## Settled in the plan

Facts below marked "measured" come from a throwaway run in the drafting session on 2026-12-06 (Windows 11, Python 3.13.13, the prototype's pins), on a copy of the prototype in a scratch folder. Its files are not kept; the steps rebuild them test-first, and `RESULTS.md` carries what the committed scripts print. Where a step's printed number differs from one below, the step's commit message says so.

### The repositories

29 lines in `repos.txt`. The first of each language is E14's. The others were picked to differ in kind from it and from each other, to be well known, and to carry a release tag. Each commit is what `git ls-remote --tags` gave for the tag on 2026-12-06 (the peeled commit for an annotated tag); each tag is the newest release tag that is not a pre-release.

| Language | Repository | Tag | Commit | Kind, and why |
|---|---|---|---|---|
| Go | `prometheus/prometheus` | `v3.15.1` | `bae3eced0a5369e050e83ea73bc381d7c4b1a719` | Application (a server). E14's |
| Go | `gin-gonic/gin` | `v1.12.0` | `73726dc606796a025971fe451f0aa6f1b9b847f6` | Web framework, few packages |
| Go | `spf13/cobra` | `v1.10.2` | `88b30ab89da2d0d0abb153818746c5a2d30eccec` | Library, almost one package: the low end for O3 |
| Go | `caddyserver/caddy` | `v2.11.9` | `0d98caea58f794f88e709b1bef2880996a471bca` | Application built from plug-in packages: many imports inside the module |
| PHP | `laravel/framework` | `v13.39.0` | `d52c3b3129e4c8e213c97cdc68f94b0b7d27f181` | Framework. E14's |
| PHP | `guzzle/guzzle` | `8.6.2` | `d55f64afcb060d98a911f6c078e87059092f2aea` | Library |
| PHP | `composer/composer` | `2.11.3` | `e4a580d4d41edb0eb5a470f441c9780ba49df75f` | Application (a command-line tool) |
| PHP | `WordPress/WordPress` | `7.1.5` | `7be93a9688cfcac7ea1c3ff00ad970ed8a47849b` | Application in the older, procedural style, with bundled third-party code |
| Ruby | `sinatra/sinatra` | `v4.2.1` | `599a007a779dc9940e49f34e9077220f4c209f4b` | Small framework. E14's |
| Ruby | `rails/rails` | `v8.1.4.1` | `3f290b759c8e2ffe7c257951b1255740751355e4` | Large framework, heavy metaprogramming |
| Ruby | `jekyll/jekyll` | `v4.4.1` | `1f319fb273b6cdf876bc6edd38d7477935cdda8c` | Application |
| Ruby | `ruby/rake` | `v13.4.2` | `503b8ec593c51289c09cc2a69a34af99d6198c6a` | Library |
| Lua | `Kong/kong` | `3.9.4` | `ddc85be461165c9eb4506669343aa0d0c627e687` | Application (a server). E14's |
| Lua | `luarocks/luarocks` | `v3.13.0` | `3421bedc2ce2b64e79530bb97497531b014899a8` | Application (a command-line tool) |
| Lua | `lunarmodules/Penlight` | `1.15.0` | `e0bc8f7fce3b6a4fdef3660066f5006bf8456b32` | Library |
| Lua | `folke/lazy.nvim` | `v11.17.5` | `85c7ff3711b730b4030d03144f6db6375044ae82` | Editor plug-in, the commonest kind of Lua project |
| TypeScript | `nestjs/nest` | `v12.3.2` | `a415cff0cf26da0b3e2f317255934d926d8f634f` | Framework. E14's |
| TypeScript | `typeorm/typeorm` | `1.1.4` | `a68efbacdfceca3f2b76ffcbdf7de7c1ab8b09a5` | Library with many overloaded methods and constructors |
| TypeScript | `vuejs/core` | `v3.5.47` | `4d464dc86a2861b6bc2aff36c3a5850ccb2d3f7c` | Library, mostly functions and types |
| TypeScript | `excalidraw/excalidraw` | `v0.18.1` | `a2ec2889babf7d2295469c6d90ebe77fae57df84` | Application with `.tsx` files |
| TypeScript | `ReactiveX/rxjs` | `7.8.2` | `e5351d02e225e275ac0e497c7b66eaa5f0c88791` | Library known for its overloads |
| Scala | `playframework/playframework` | `3.0.12` | `316f494b2d1292c250c19685f21189ab077d7229` | Framework. E14's |
| Scala | `typelevel/cats` | `v2.13.0` | `32a50dcfad9d897459bb755c4b5a22b4c7bc745c` | Library in the functional style |
| Scala | `gatling/gatling` | `v3.16.1` | `d01ba93e4da2f9534f5a2152117bf881ab0c53dd` | Application |
| Scala | `scalameta/scalafmt` | `v3.11.5` | `e248ea17628c6b9feaa53c7306abf262c788899c` | Tool |
| Rust | `tokio-rs/tokio` | `tokio-1.54.1` | `b53b2001ed2ccfd9b87e32a0c6da1a1eebdc80b8` | Library (a runtime). E14's |
| Rust | `BurntSushi/ripgrep` | `16.0.0` | `669cb4c755db20b26c3af3d923c042ae224c7496` | Application |
| Rust | `serde-rs/serde` | `v1.0.229` | `7fc3b4c30c94f73a96ebd1553f2b090d928fc3a8` | Library, heavy on traits and macros |
| Rust | `tokio-rs/axum` | `axum-v0.8.9` | `c59208c86fded335cd85e388030ad59347b0e5ae` | Web framework |

Every URL is `https://github.com/` and the name above. Measured: the 29 clones take 154 MB together, the largest being WordPress (56 MB) and excalidraw (33 MB).

`clone_repos.py` names each clone by its language and the last part of its URL, `repos/go-gin.git` for example, so one language can have several. E14's clones, named by the language alone (`repos/go.git`), are no longer read. Every script prints one row per repository, named the same way (`go-gin`).

### What each measurement is

All counts are on the files M1 keeps, unless a column says "before M1".

- **O2, `m1.py`.** Per repository: files and files with a parse error, before M1, after M1, and after M1 with Go's `_test.go` files also left out. Below the table, each file that still fails after M1, with the share of its bytes inside an `ERROR` or missing node and the first line the grammar could not read. Measured: after M1, 9 files in 6 repositories still fail (WordPress 2, typeorm 2, vuejs/core 2, excalidraw 1, rxjs 1, scalafmt 1), where 04 states 0 for all seven languages; two of them are production files that use `export type * from`, which the pinned TypeScript grammar does not know. `_test.go` is 273 of prometheus's 717 kept files.
- **O1, `duplicates.py`.** A duplicate id is one name that two or more definitions outside a function body share in one file. Per repository: files with a duplicate, duplicate ids, and the ids per cause. The causes are decided by the syntax around the definitions, by rules written in the script and tested on small samples: an overload (the same name with different parameter types, or a signature beside its implementation); a Rust trait method; a class method beside an instance method (Ruby `def self.x` or `class << self`, a TypeScript `static`); a getter beside a setter; a class beside its companion object (Scala); several `func init()` (Go); definitions in different branches of a condition (`if`/`else`, Rust `#[cfg]`); definitions inside containers the query file does not read (a Rust `mod`, a TypeScript `namespace`, a Lua `do` block, an anonymous class); a type opened twice (Ruby); and plain redefinition. A group that fits none is counted as "other". Measured: every language has duplicates, also Go (4 ids, all `init`), PHP (11) and Lua (21), which 04 lists as not affected.
- **The proposed fix, `ids.py`.** The three rules of 04 as one function over a file's definitions: the trait in the id for a method of a Rust `impl Trait for Type`; parameter types in the id for a name still defined more than once in its scope; keep-last for Ruby. It needs two new capture names, `@param.type` (04 names it) and `@trait` (04 names none for Rust), added to the vocabulary and to `typescript.scm`, `scala.scm` and `rust.scm`. `duplicates.py` prints, per repository, the duplicate ids left after the fix, per cause, and for Ruby how many definitions keep-last drops that are not redefinitions (a class method dropped for an instance method of the same name, or the reverse).
- **Scala's companion object and Go's `init`.** Neither is covered by the three rules. `duplicates.py` measures each option on top of the fix. For a class and an object of one name: keep-last; a marker in the object's id (`Order$`, the name the JVM gives it); one merged class element. For several `func init()` in a file: keep-last; a counter in the id (`init#2`); `init` is not an element.
- **The TypeScript test, `duplicates.py --typescript`.** For each TypeScript repository, the duplicate ids with `method_signature` captured everywhere (the baseline, `typescript.scm`) and captured only inside an interface (`queries/typescript-interfaces.scm`), per cause, and the number of elements the narrower query no longer reads that were not overloads (the methods of a `declare class`). Constructor overloads are `method_signature` nodes named `constructor` in a class body, so they are counted as their own cause.
- **O3, `go_imports.py`.** For each Go repository: the `go.mod` files and their module paths, the import statements, and how many import paths point inside the same module, into another module of the same repository, at the standard library (no dot in the first part of the path) and outside. Then the distinct pairs of importing package and imported package inside one module, which is the number of edges a `package` node kind would add. Counted with and without `_test.go` files. No schema change is prototyped.
- **O5, `compare_python_edges.py`.** At E14's pinned commit, the baseline's edges (measured: 152 `imports` and 2 `inherits`) against two resolvers on the template side. The first is 04's fixed menu: the `dotted` style ("exactly one matching file, or no edge") on the `@import` texts `python.scm` gives today, and an `inherits` edge only if exactly one class of that name exists. The second reads an extended `python.scm` (two new capture names, `@import.name` and `@import.alias`, so a `from` import gives each name it binds) and resolves imports and base classes as `generate_structural` does, written again in the script and never taken from the baseline. Each is compared edge by edge on `id`, `kind`, `source`, `target` and `file`; each unmatched edge is printed with its cause. The script exits 0 only when the second resolver gives every baseline edge and no other. `compare_python.py` keeps its output: its one change is that the function that builds the baseline also returns the edges.
- **O4, `O4-behavioral-models.md`.** One page, no engine work: what `generate_behavioral` (`Source/models/behavioral_model.py`) needs from a parse, which of those facts a query file can give for TypeScript, and what is missing.

### The engine stays E14's for E14's callers

`engine.extract` and `engine.facts` return the same facts as before for the same query, so E14's tests and `compare_python.py` do not change their expectations. The measurements ask for more with a keyword argument, `detail=True`: each definition then also carries its syntax node, its parameter types, its trait and the scope it is defined in, and the file's facts carry one record per import. New capture names are ignored when `detail` is off.

### The results file is checked by a script

`RESULTS.md` holds the exact output of each measurement command in a fenced block under the command. `check_results.py` runs each command again and exits 0 only when every output is in `RESULTS.md` word for word; its last line is `RESULTS.md holds the output of 6 commands`. The six: `m1.py`, `duplicates.py`, `duplicates.py --typescript`, `go_imports.py`, `compare_python_edges.py` and `compare_python.py`. `bench.py` is left out, because its timings differ on every run. The numbers in `DECISIONS-BRIEF.md` are copied from `RESULTS.md` by hand and name the table they come from.

### CI

CI installs none of the grammars. `ruff check` lints the new Python and must pass. The root `pytest` collects nothing from the folder, as E14's `conftest.py` arranged.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: none is changed, and none is read: the baselines are the prototype of E14 and the code at E14's pinned commit, not a diagram.
- Rulings: LANG-1 (reads: the seven languages), LANG-2 (reads: research before the tag, only `docs/research/`, never `Source/`), D6 (reads: filed, and no query file for the four languages).
- Invariants: none is read or changed: no check, command or route reads `docs/research/`.

It builds on the closed Epic `docs/closed/E14-language-engine-prototype/EPIC.md`, which built the prototype and lists what it leaves out.

## Steps

One commit per step, made after the step's check passes. `py` is the prototype environment's interpreter, `.venv/Scripts/python` on Windows and `.venv/bin/python` elsewhere, and every `py` command runs in `docs/research/language-engine-prototype/`. `P/` abbreviates that folder in the Files lines. Each test is written first and seen red.

### Step 1/9: Bring every language to 3 to 5 pinned repositories

`tests/test_repos.py` changes first: every language has 3 to 5 lines, every line a full commit and a tag, and no two repositories share a clone path. `m1.py` and `bench.py` print one row per repository.

- Files: `P/repos.txt`, `P/clone_repos.py`, `P/m1.py`, `P/bench.py`, `P/tests/test_repos.py`
- Check: `py -m unittest tests.test_repos && py clone_repos.py` → the tests end `OK`, then 29 lines, one per repository, exit 0
- Trailer: `Step: 1/9`

### Step 2/9: Measure parse failures per repository, with and without Go's test files (O2)

`tests/test_m1.py` gets `test_go_test_files_are_a_separate_filter` and `test_the_unreadable_share_counts_bytes_inside_error_nodes` (a small Go sample with one broken function).

- Files: `P/m1.py`, `P/tests/test_m1.py`
- Check: `py -m unittest tests.test_m1 && py m1.py` → the tests end `OK`, then one row for each of the 29 repositories and one line for each file that still fails after M1
- Trailer: `Step: 2/9`

### Step 3/9: Count duplicate ids per repository and per cause (O1)

`tests/test_duplicates.py`: one small sample per cause, written in the test, and the cause the script must give it. `tests/test_engine.py` gets `test_detail_adds_to_the_facts_and_changes_none`.

- Files: `P/engine.py`, `P/duplicates.py` (new), `P/tests/test_duplicates.py` (new), `P/tests/test_engine.py`
- Check: `py -m unittest tests.test_duplicates tests.test_engine tests.test_queries && py duplicates.py` → the tests end `OK`, then one row for each of the 29 repositories
- Trailer: `Step: 3/9`

### Step 4/9: Apply the proposed fix and count what is left (O1)

Built with the tdd skill. `tests/test_ids.py`, on samples written in the test: an overloaded TypeScript method and an overloaded Scala method get their parameter types in the id, and a name defined once keeps its plain id; a Rust trait method gets the trait in its id; a Ruby redefinition keeps the last; a Scala class and its companion object still share an id after the fix; each option for the companion object and for Go's `init` gives the ids its name says.

- Files: `P/ids.py` (new), `P/engine.py`, `P/queries/typescript.scm`, `P/queries/scala.scm`, `P/queries/rust.scm`, `P/duplicates.py`, `P/tests/test_ids.py` (new), `P/tests/test_duplicates.py`
- Check: `py -m unittest discover -s tests -t . && py duplicates.py` → the tests end `OK`, then the table of step 3 followed by a table of the ids left after the fix and a table of the options for Scala and Go
- Trailer: `Step: 4/9`

### Step 5/9: Run the TypeScript test

`tests/test_duplicates.py` gets `test_the_narrow_query_reads_a_method_signature_only_inside_an_interface`: a sample with an overloaded class method, an overloaded interface method and a `declare class`.

- Files: `P/queries/typescript-interfaces.scm` (new), `P/duplicates.py`, `P/tests/test_duplicates.py`
- Check: `py -m unittest tests.test_duplicates && py duplicates.py --typescript` → the tests end `OK`, then two rows for each of the 5 TypeScript repositories, one per query file
- Trailer: `Step: 5/9`

### Step 6/9: Count Go's import paths inside and outside the module (O3)

`tests/test_go_imports.py`: a path is classed by the nearest `go.mod` above the importing file; a path with no dot in its first part is the standard library; two files of one package importing one package are one pair.

- Files: `P/go_imports.py` (new), `P/tests/test_go_imports.py` (new)
- Check: `py -m unittest tests.test_go_imports && py go_imports.py` → the tests end `OK`, then one row for each of the 4 Go repositories
- Trailer: `Step: 6/9`

### Step 7/9: Compare Python's edges with generate_structural's (O5)

Built with the tdd skill. `tests/test_compare_edges.py` gets `test_the_edge_comparison_passes_at_the_pinned_commit` and `test_a_broken_python_scm_is_reported_as_an_unmatched_edge`: a copy of `python.scm` without its `@inherits` capture, passed with `--query`, gives exit 1 and names a missing `inherits` edge. The sample test of `python.scm` in `tests/test_queries.py` and `compare_python.py` must still pass.

- Files: `P/queries/python.scm`, `P/engine.py`, `P/compare_python.py`, `P/compare_python_edges.py` (new), `P/tests/test_compare_edges.py` (new)
- Check: `py -m unittest tests.test_compare_edges tests.test_compare tests.test_queries && py compare_python_edges.py` → the tests end `OK`, then exit 0 and a last line `154 of 154 edges identical`
- Trailer: `Step: 7/9`

### Step 8/9: Write the results file and its check

`RESULTS.md` holds each command and its output, with a sentence on what each column counts. `check_results.py` is written first and seen failing on an empty file. The README's commands table, parts table and "Not rebuilt" list are brought up to date.

- Files: `P/RESULTS.md` (new), `P/check_results.py` (new), `P/README.md`
- Check: `py check_results.py` → exit 0, last line `RESULTS.md holds the output of 6 commands`
- Trailer: `Step: 8/9`

### Step 9/9: Write the O4 page and the decision brief

`O4-behavioral-models.md` is the one page on behavioral models. `DECISIONS-BRIEF.md` has one section per question, headed `## O1` to `## O5`. Each has the question in one sentence, the numbers with the table of `RESULTS.md` they come from, two to four options, what each costs Barshan and whether it changes the pod contract or the model schema, a recommendation, and the draft ruling in the form of `docs/templates/RULED.md`. It ends with what was measured differently from the proposal files.

- Files: `P/O4-behavioral-models.md` (new), `P/DECISIONS-BRIEF.md` (new), `P/README.md`
- Check: `grep -c "^## O[1-5]" DECISIONS-BRIEF.md && grep -c "^## Ruling" DECISIONS-BRIEF.md` → `5`, then `5`
- Trailer: `Step: 9/9`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. Lines 5 to 16 run in `docs/research/language-engine-prototype/`, in a virtual environment the auditor builds fresh; `py` is its interpreter, as under Steps. Lines 17 to 21 run at the root; line 17 needs `ruff` from the root's `requirements-dev.txt` and line 18 `pytest` from the root's `requirements.txt`. Read `main` as `origin/main`, fetched first.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat origin/main...HEAD -- docs/base/specifications.md` → prints nothing: the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E15" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. A clean environment installs: `python -m venv .venv` then `py -m pip install -r requirements.txt` → exit 0
6. Every language has 3 to 5 repositories, each pinned to a full commit: `grep -cE "^[a-z]+ https://github\.com/[^ ]+ [0-9a-f]{40} [^ ]+$" repos.txt` → `29`, and `cut -d" " -f1 repos.txt | grep -v "^#" | sort | uniq -c` → seven lines, each count from 3 to 5
7. The repositories are cloned into a folder git ignores: `py clone_repos.py` → exit 0 and 29 lines, then `git status --porcelain` → prints nothing
8. The tests pass: `py -m unittest discover -s tests -t .` → ends `OK`
9. O2 is measured: `py m1.py` → exit 0, one row for each of the 29 repositories, with columns for before M1, after M1 and after M1 without `_test.go`
10. O1 is measured, before and after the fix: `py duplicates.py` → exit 0, three tables: duplicate ids per repository and cause, the ids left after the fix, and the options for Scala's companion object and Go's `init`
11. The TypeScript test: `py duplicates.py --typescript` → exit 0, two rows for each of the 5 TypeScript repositories
12. O3 is measured: `py go_imports.py` → exit 0, one row for each of the 4 Go repositories
13. O5 is measured: `py compare_python_edges.py` → exit 0, and the last line is `154 of 154 edges identical`
14. The results file holds the same numbers: `py check_results.py` → exit 0, and the last line is `RESULTS.md holds the output of 6 commands`
15. The E14 comparison still passes: `py compare_python.py` → exit 0, and the last two lines are `commit: 3d27a4f17aa867dae859441370b41714c67d7496` and `1016 of 1016 elements identical`
16. The brief has a section and a draft ruling per question, and the O4 page exists: `grep -c "^## O[1-5]" DECISIONS-BRIEF.md` → `5`, `grep -c "^## Ruling" DECISIONS-BRIEF.md` → `5`, and `ls O4-behavioral-models.md RESULTS.md` → both names
17. Lint: `ruff check` → `All checks passed!`
18. The root's pytest collects nothing from the prototype: `python -m pytest --collect-only -q docs/research/language-engine-prototype` → `no tests collected`
19. Nothing outside the limits changed: `git diff --name-only origin/main...HEAD | grep -v -e "^docs/research/language-engine-prototype/" -e "^docs/epics/E15-language-engine-measurements/"` → prints nothing
20. No file of another project is committed: `git ls-files docs/research/language-engine-prototype/repos docs/research/language-engine-prototype/.venv` → prints nothing
21. No ruling is written and no row is closed: `git diff --stat origin/main...HEAD -- docs/decisions` → prints nothing

## Open questions

None. The brief names the folder, the limits, the evidence and the lifecycle, and it leaves the choice of repositories to the drafter, who lists them above with the reason for each.

## Review

RATIFY · design-reviewer at 71c10ea · 2026-12-06

- The filled-copy check of `docs/templates/README.md` prints nothing for this file. No `DESIGN.md` is right: nothing under `Source/`, `docs/invariants/` or `docs/diagrams/` changes, and no diagram mentions `docs/research/` (`grep -rn research docs/diagrams/*.md` prints nothing) (`docs/epics/README.md:12`).
- All 29 tag-to-commit pairs hold: `git ls-remote --tags` on each URL, tag and peeled tag gives the listed commit (peeled where annotated) for every row. Spot-check of "newest non-pre-release tag" holds for rxjs, typeorm, excalidraw and ripgrep. Clone names (language, a hyphen, the last part of the URL) do not collide across the 29.
- O5 baseline holds: the pinned commit's `generate_structural`, run as `compare_python.baseline` does, gives 1016 nodes and 154 edges (152 `imports`, 2 `inherits`), each edge keyed `file`, `id`, `kind`, `source`, `target`; `baseline()` today returns nodes only (`docs/research/language-engine-prototype/compare_python.py:72`).
- Prototype premises hold: `_test.go` is 273 of prometheus's 717 kept files (`m1.excluded` over `repos/go.git`); the pinned TypeScript grammar marks `export type * from "./a";` as an error and `export * from` not; `compare_python.py` ends `commit: 3d27a4f…` and `1016 of 1016 elements identical`; `unittest discover` ends `OK`; root `ruff check` prints `All checks passed!`; root pytest prints `no tests collected in 0.01s` (`conftest.py:3`); `.gitignore` ignores `.venv/` and `repos/`; `VOCABULARY` has neither `param.type`, `trait` nor `import.name` today (`engine.py:16`), so steps 4 and 7 rightly list `engine.py`.
- 04 claims hold: Go, PHP and Lua "not affected" (`docs/proposals/language-engine/04-one-template.md:84`); the three rules and the one new capture `@param.type`, none for the trait (`04-one-template.md:88-90`); 0 failures after M1 for all seven (`04-one-template.md:241`); the `dotted` rule "exactly one matching file, or no edge" (`04-one-template.md:327`) and the one-class `inherits` rule (`04-one-template.md:330`). `generate_behavioral` is at `Source/models/behavioral_model.py:20`.
- Rulings: LANG-1, LANG-2 and D6 exist in `docs/decisions/RULED/` and the Epic follows them; the card's "Done when O1 to O5 and D6 each have a filed ruling" is left to the human, as R1 requires. W-row: none, and `docs/state/WORK-ITEMS.md:11` names step 6.2 as next.
- Not re-run here (throwaway figures, not load-bearing for any Done line): 9 files failing after M1 in 6 repositories, the duplicate counts for Go (4), PHP (11) and Lua (21), and 154 MB of clones. The steps re-measure them and the Epic requires a commit message to name any difference.
- Note for the build, not a condition: a draft ruling in the form of `docs/templates/RULED.md` carries the line "Filed by the human. Agents cite this ruling…"; mark each draft in `DECISIONS-BRIEF.md` as a draft not filed, so no agent cites it as a ruling (R1).
- Note: `docs/README.md:140` describes the prototype folder as a whole and stays true; the brief keeps it out of scope, so the new `RESULTS.md` and `DECISIONS-BRIEF.md` are reached through the folder's own README (step 8, step 9).
- Open questions: none; none needs a row in `docs/decisions/OPEN-DECISIONS.md`.
