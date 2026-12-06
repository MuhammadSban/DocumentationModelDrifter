# E14: Rebuild the lost language-engine evidence

Status: ratified · Owner: Claude (Fable 5.2)

W-row: W5-1 in `docs/state/WORK-ITEMS.md` · Branch: `E14-language-engine-prototype`

## Goal

When this Epic closes, a new folder `docs/research/language-engine-prototype/`, beside the repository's other research files, holds a working prototype of the one-template engine of `docs/proposals/language-engine/04-one-template.md`: the engine, `python.scm`, a query file and a self-written sample file for each of Go, PHP, Ruby, Lua, TypeScript, Scala and Rust (ruling LANG-1), the comparison of the template against today's `generate_structural`, the M1 script, the benchmark scripts, `repos.txt` and its own pinned `requirements.txt`. Anyone can clone the repository, build one virtual environment from that `requirements.txt` and rerun the comparison at one pinned commit, getting the same element count. Decision D1 of `05-decisions-log.md` rests on a comparison whose scripts were lost with a session folder; Phase 6 build order step 6.2 needs the prototype and its query files for its measurements, and Barshan builds the real engine from this evidence after the release (ruling LANG-2). It is Phase 6 build order step 6.1.

The spec for this Epic is the card: the human's text for step 6.1, kept outside the repository at `phase6-steps/live-2026-12-06/step-6.1.v2.md` in the folder that holds this checkout. The human's brief for this session made the work an Epic (the Next action line of `docs/state/WORK-ITEMS.md` had called it a small change) and set its limits, repeated under "Out of scope". The card and the brief put the folder at `research/language-engine-prototype/`; the human moved it under `docs/research/` on 2026-12-06 (open question 2), which overrules the card and the wording of LANG-2 on the folder only.

No `DESIGN.md`. The test of `docs/epics/README.md` is "only when the Epic changes a boundary, an invariant or a model in `docs/diagrams/`". This Epic changes none: nothing under `Source/` is edited (LANG-2), no check, command or route reads `docs/research/`, the Dockerfile copies only `docs/contract/`, one file of `docs/base/`, `tests/` and `Source/`, `.dockerignore` drops the rest of `docs/`, and the card says of its own models "Data flow: not changed" and "Behavior: not changed". What a design doc would fix is decided below, under "Settled in the plan".

Out of scope, each the brief's limit: any language but Python and the seven; fixes M2 to M4; the edge comparison (O5); the duplicate-id fix (O1); the coverage check, the conformance test and the reference-corpus budget of 04; measurements across several repositories per language (step 6.2); any edit under `Source/`, to the root `requirements.txt`, `requirements.in`, `requirements-dev.txt` or `pyproject.toml`; the W5-3-JS lines of `WORK-ITEMS.md` and `docs/epics/E08-javascript-extraction/`.

## Settled in the plan

Facts below marked "measured" come from a throwaway run in the drafting session on 2026-12-06 (Windows 11, Python 3.13.13); its files are not kept, and the steps rebuild them test-first.

### The pinned commit, and how the comparison reads it

- **The commit is `3d27a4f17aa867dae859441370b41714c67d7496`**, the head of `origin/main` when this branch was cut. It is on `main`, so every clone has it, and it is older than every file this Epic adds, so the prototype's own Python never counts itself.
- **The files.** `compare_python.py` holds the commit as a constant. It lists the commit's tree with `git ls-tree -r -z` on that commit and reads every blob whose path ends in `.py` with `git cat-file`, as `Source/drifter/check.py` reads a commit. It never reads the working tree, so the checkout does not matter. Measured: 70 files.
- **The baseline.** The same reader takes the commit's `Source/models/*.py` blobs, writes them into a temporary folder as a package `models`, puts that folder first on `sys.path` and imports `models.structural_model` from it. The baseline is `generate_structural(files)["nodes"]` at the default level (FULL), where `files` are the 70 Python files decoded as UTF-8. The working tree's `Source/` is never imported. The baseline needs only the standard library: `models/common.py` imports the JavaScript reader only for a `.js` path, and none is passed.
- **The template side.** `engine.py` reads each of the same blobs with `python.scm` and gives path-free facts. The comparison adds one `module` element per file and builds each id as the module id, a colon and the qualified name, with its own copy of the Python module-id rule (strip `.py`, a leading `src/`, a trailing `/__init__`, then slashes to dots). A wrong copy fails the comparison, so it is not taken from the baseline.
- **Passing.** Exit 0 only when all three hold: every baseline element has exactly one template element of the same id; that element is equal in every key (`file`, `id`, `kind`, and for a function or method `async`, `decorators`, `params`); and every template element with no baseline element is a definition inside a function body, the one class of extras 04 names ("Python on the template", the 21 extras of 2026-11-02). Otherwise exit 1, with each mismatch printed. The last lines always name the commit, the number of files, the baseline count, the identical count and the extras count.
- **The count.** Measured: 1,016 baseline elements, 1,016 identical, 43 extras, all inside functions, no duplicated id. Step 2 records what the committed scripts print; if it differs from 1,016, the step's check, Done lines 14 and 15 and the README carry the printed number, and the builder says so in the commit message.
- **Interpreter.** The baseline is CPython's `ast`, so the count can in principle move with the interpreter. The README names the Python version of the recorded run.
- **Edges are not compared** (O5, step 6.2). The engine records `@import` and `@inherits` texts as facts and resolves nothing.

### The grammar packages

Looked up on PyPI on 2026-12-06 with `pip index versions`, then installed together in a fresh virtual environment (Python 3.13.13) and loaded with `tree_sitter.Language`; tree-sitter 0.25.2 accepts grammar ABI 13 to 15.

| Language | Pin | Loader | ABI | Newest on PyPI |
|---|---|---|---|---|
| core | `tree-sitter==0.25.2` | | | 0.27.0; 0.25.2 is production's pin (`requirements.in:11`) |
| Python | `tree-sitter-python==0.25.0` | `language()` | 15 | the same |
| Go | `tree-sitter-go==0.25.0` | `language()` | 15 | the same |
| PHP | `tree-sitter-php==0.25.1` | `language_php()` | 15 | 0.25.2 |
| Ruby | `tree-sitter-ruby==0.23.1` | `language()` | 14 | the same |
| Lua | `tree-sitter-lua==0.5.0` | `language()` | 15 | the same |
| TypeScript | `tree-sitter-typescript==0.23.2` | `language_typescript()`, and `language_tsx()` for `.tsx` | 14 | the same |
| Scala | `tree-sitter-scala==0.26.4` | `language()` | 15 | 0.26.14 |
| Rust | `tree-sitter-rust==0.24.2` | `language()` | 15 | the same |

Each pin is the version `04-one-template.md` names for that language (its table "Proven, not assumed", and "Evidence" for Python), so the rebuilt numbers sit beside the numbers of 2026-11-02. PHP and Scala have newer releases; the prototype keeps 04's pins, and choosing the pins the language waves ship is Barshan's.

`requirements.txt` holds these nine lines and nothing else. No hashes: the root file's hashes come from `uv pip compile`, and adding a second lock tool to a research folder is more than the card asks.

### The repositories in repos.txt

One per language, each the repository and tag `research-template-engine.md` section 2 names for it. The commits were resolved with `git ls-remote --tags` on 2026-12-06 (the peeled commit for an annotated tag).

| Language | Repository | Tag | Commit |
|---|---|---|---|
| Go | `https://github.com/prometheus/prometheus` | `v3.15.1` | `bae3eced0a5369e050e83ea73bc381d7c4b1a719` |
| PHP | `https://github.com/laravel/framework` | `v13.39.0` | `d52c3b3129e4c8e213c97cdc68f94b0b7d27f181` |
| Ruby | `https://github.com/sinatra/sinatra` | `v4.2.1` | `599a007a779dc9940e49f34e9077220f4c209f4b` |
| Lua | `https://github.com/Kong/kong` | `3.9.4` | `ddc85be461165c9eb4506669343aa0d0c627e687` |
| TypeScript | `https://github.com/nestjs/nest` | `v12.3.2` | `a415cff0cf26da0b3e2f317255934d926d8f634f` |
| Scala | `https://github.com/playframework/playframework` | `3.0.12` | `316f494b2d1292c250c19685f21189ab077d7229` |
| Rust | `https://github.com/tokio-rs/tokio` | `tokio-1.54.1` | `b53b2001ed2ccfd9b87e32a0c6da1a1eebdc80b8` |

The other eight repositories of that table belong to dropped languages (LANG-1). Step 6.2 adds its further repositories to the same file.

`clone_repos.py` fetches each commit with `git fetch --depth 1` of that URL and commit into a bare repository under `repos/`, named by its language, and the scripts read blobs from it with the comparison's reader. No file of another project is checked out, built or run, and `repos/` is ignored by a `.gitignore` inside the prototype folder.

### Installing and running without touching the root environment

One virtual environment inside the folder, `docs/research/language-engine-prototype/.venv/`, ignored by the same `.gitignore`, built from the prototype's `requirements.txt` alone. The tests use the standard library's `unittest`, so nothing but tree-sitter and the eight grammars is installed. The root `requirements.txt`, `requirements.in`, `requirements-dev.txt` and `pyproject.toml` do not change.

CI does not install the grammars, and its two commands that walk the whole repository must stay green:

- `ruff check` lints the prototype's Python, the samples included; it must pass.
- `pytest` at the root has no `testpaths`, so it would collect the prototype's `tests/test_*.py` and fail on the first `import tree_sitter_go`. A three-line `docs/research/language-engine-prototype/conftest.py` sets `collect_ignore_glob = ["*"]`, so the root `pytest` collects nothing there.

### What the prototype is

- `languages.toml`: one row per language: `extensions`, `grammar` (the pin), `module` and `function` (the loader), `query`. Nine rows: Python, the seven languages, and `tsx`, which shares `typescript.scm`. The fields `imports`, `on_error`, `blank` and `ignore` of 04 belong to parts that are out of scope.
- `engine.py`: loads a row (grammar and query compiled once), refuses a query file with a capture name outside the vocabulary, parses bytes, and turns matches into path-free facts with one sort by (start, −end) and a stack (`research-template-engine.md` section 6). The vocabulary is 04's seven captures, `@def.class`, `@def.function`, `@name`, `@owner`, `@param`, `@async`, `@inherits`, `@import`, plus `@decorator`: 04's table has no capture for decorators, yet its comparison matched them, and `generate_structural` writes them. The engine keeps a definition inside a function body and marks it, as the lost prototype did (the 21 extras); it does not keep the last of two definitions with one id (O1). It also holds the one reader of a commit's blobs that the comparison, the M1 script and the benchmark share.
- `m1.py`: the M1 filter of 04 ("Four fixes", row M1) as one function, and a run that prints, for each cloned repository, the files and the files with a parse error (`root_node.has_error`), before and after M1.
- `bench.py`: for each cloned repository, the files, the thousands of lines, and the seconds spent loading the grammar and compiling the query, parsing, and turning trees into facts. One process, one run. The threads, process-pool, cache and peak-memory measurements of `research-template-engine.md` are not rebuilt.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: none is changed, and none is read: the baseline of the comparison is the code at the pinned commit, not a diagram.
- Rulings: LANG-1 (reads: the seven languages), LANG-2 (reads: research before the tag, never `Source/`; its "only research/" is read as `docs/research/` on the human's word of 2026-12-06, and the human files that change), D6 (reads: no query file for Elixir, Haskell, Julia or Zig).
- Invariants: none is read or changed: no check, command or route reads `docs/research/`.

## Steps

One commit per step, made after the step's check passes. `py` is the prototype environment's interpreter, `.venv/Scripts/python` on Windows and `.venv/bin/python` elsewhere, and every `py` command runs in `docs/research/language-engine-prototype/`. `P/` abbreviates that folder in the Files lines. Each test is written first and seen red.

### Step 1/5: Build the engine, python.scm and the pinned environment

`tests/test_queries.py` gets `test_python_query_loads_and_reads_its_sample`: the row loads, `samples/order.py` parses with no error, and the facts equal a literal written in the test (a base class and a class that inherits it, a nested class, a method with two parameters, an async function, a decorated function, one import). And `test_a_query_with_an_unknown_capture_is_refused`.

- Files: `P/requirements.txt`, `P/.gitignore`, `P/conftest.py`, `P/languages.toml` (the Python row), `P/engine.py`, `P/queries/python.scm`, `P/samples/order.py`, `P/tests/__init__.py`, `P/tests/test_queries.py` (all new)
- Check: `py -m unittest tests.test_queries` → ends `OK`, 2 tests run
- Trailer: `Step: 1/5`

### Step 2/5: Compare the template with generate_structural at the pinned commit

`tests/test_compare.py` gets `test_the_comparison_passes_at_the_pinned_commit` (exit 0, and the output names the commit and the count) and `test_a_broken_python_scm_is_reported_as_a_mismatch`: a copy of `python.scm` without its `@async` capture, passed with `--query`, gives exit 1 and at least one printed mismatch. The second test is the proof that the comparison can fail.

- Files: `P/compare_python.py`, `P/tests/test_compare.py` (new)
- Check: `py compare_python.py` → exit 0, and the output ends with the commit `3d27a4f17aa867dae859441370b41714c67d7496` and `1016 of 1016 elements identical`
- Trailer: `Step: 2/5`

### Step 3/5: Write the seven query files and their sample files

One `samples/order` file per language, with its own extension, written for this Epic: the `Order` program of 04 ("The conformance test"), as far as the language can express it. One test per language in `tests/test_queries.py`, named as the Python test of step 1 is: the row loads, the sample parses with no error, and the facts equal a literal in the test. `test_tsx_row_loads` covers the ninth row. `typescript.scm` captures `method_signature` wherever it stands, as the lost prototype must have (suggestion 1 of `05-decisions-log.md` proposes narrowing it, which is step 6.2's test).

- Files: `P/languages.toml`, `P/queries/go.scm`, `php.scm`, `ruby.scm`, `lua.scm`, `typescript.scm`, `scala.scm`, `rust.scm`, `P/samples/order.go`, `order.php`, `order.rb`, `order.lua`, `order.ts`, `order.scala`, `order.rs`, `P/tests/test_queries.py`
- Check: `py -m unittest tests.test_queries` → ends `OK`, 10 tests run
- Trailer: `Step: 3/5`

### Step 4/5: List the repositories, clone them, and add the M1 and benchmark scripts

`tests/test_m1.py` gets `test_m1_leaves_out_test_fixture_and_vendored_paths` (each folder name and both file patterns of row M1, at any depth) and `test_m1_keeps_a_path_that_only_resembles_one` (`src/contest/a.go`, `latest/x.rb`). `tests/test_repos.py` gets `test_every_line_of_repos_txt_names_a_language_a_url_and_a_full_commit`.

- Files: `P/repos.txt`, `P/clone_repos.py`, `P/m1.py`, `P/bench.py`, `P/tests/test_m1.py`, `P/tests/test_repos.py` (new)
- Check: `py clone_repos.py && py m1.py && py bench.py` → exit 0; `m1.py` and `bench.py` each print one row for each of the seven languages
- Trailer: `Step: 4/5`

### Step 5/5: Write the README, and point the queue at the result

The README gives: what the folder is and which decision it backs; the commands to install and rerun from a clean clone; the pinned commit, the element count, the extras and the Python version of the recorded run; the 614 of 2026-11-02 beside it; the pins; what each query file captures and what it is known to miss; what each script measures; the repositories; and what is not rebuilt. The W5-1 row of `WORK-ITEMS.md` gains the count. The same commit updates the three rows of "Evidence and prototypes" in `05-decisions-log.md` and adds one line for the folder to the `research/` section of `docs/README.md` (open question 1).

- Files: `P/README.md` (new), `docs/state/WORK-ITEMS.md`, `docs/proposals/language-engine/05-decisions-log.md`, `docs/README.md`
- Check: `py -m unittest discover -s tests -t . && ruff check ../../..` → the tests end `OK`, then ruff prints `All checks passed!`
- Trailer: `Step: 5/5`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. Lines 5 to 16 run in `docs/research/language-engine-prototype/`, in a virtual environment the auditor builds fresh; `py` is its interpreter, as under Steps. Lines 17 to 21 run at the root; line 17 needs `ruff` from the root's `requirements-dev.txt` and line 18 `pytest` from the root's `requirements.txt`.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat origin/main...HEAD -- docs/base/specifications.md` → prints nothing: the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E14" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own, lines 5 to 15 being the card's "Done when" sentence, one item per line:

5. Its own pinned `requirements.txt` installs into a clean environment: `python -m venv .venv` then `py -m pip install -r requirements.txt` → exit 0, and `py -m pip freeze` → exactly the nine lines of `requirements.txt`
6. Every requirement is an exact pin, and the core is production's: `grep -vcE "^[a-z-]+==[0-9.]+$" requirements.txt` → `0`, and `grep -c "^tree-sitter==0.25.2$" requirements.txt` → `1`
7. The engine and `python.scm`: `py -m unittest tests.test_queries -k python -k unknown_capture` → ends `OK`, 2 tests run
8. A query file for each of Go, PHP, Ruby, Lua, TypeScript, Scala and Rust loads and parses a sample file of its language: `py -m unittest -v tests.test_queries` → ends `OK`, 10 tests run, among them `test_go_`, `test_php_`, `test_ruby_`, `test_lua_`, `test_typescript_`, `test_scala_` and `test_rust_query_loads_and_reads_its_sample`
9. The M1 script: `py -m unittest tests.test_m1` → ends `OK`, 2 tests run
10. `repos.txt` has a pinned commit per repository: `grep -cE "^[a-z]+ https://github\.com/[^ ]+ [0-9a-f]{40} [^ ]+$" repos.txt` → `7`
11. The repositories are cloned by a script into a folder git ignores: `py clone_repos.py` → exit 0, then `git status --porcelain` → prints nothing, and `git check-ignore repos .venv` → both names
12. The M1 and benchmark scripts run on them: `py m1.py` → exit 0, one row for each of the seven languages; `py bench.py` → the same
13. The root's dependency files and `Source/` are unchanged: `git diff --stat origin/main...HEAD -- :/requirements.txt :/requirements.in :/requirements-dev.txt :/requirements-dev.in :/pyproject.toml :/Source` → prints nothing (the `:/` prefix reads each path from the root, so the prototype's own `requirements.txt` does not match)
14. The comparison at the pinned commit finds every element identical: `py compare_python.py` → exit 0, and the output ends with `3d27a4f17aa867dae859441370b41714c67d7496` and `1016 of 1016 elements identical`
15. The README names the pinned commit and the element count: `grep -c "3d27a4f17aa867dae859441370b41714c67d7496" README.md` → 1 or more, and `grep -c "1,016" README.md` → 1 or more
16. The comparison can fail: `py -m unittest tests.test_compare` → ends `OK`, 2 tests run
17. Lint: `ruff check` → `All checks passed!`
18. The root's pytest collects nothing from the prototype: `python -m pytest --collect-only -q docs/research/language-engine-prototype` → `no tests collected`
19. Nothing else changed: `git diff --name-only origin/main...HEAD` → only paths under `docs/research/language-engine-prototype/` and `docs/epics/E14-language-engine-prototype/`, and `docs/state/WORK-ITEMS.md`, `docs/proposals/language-engine/05-decisions-log.md` and `docs/README.md`
20. No file of another project is committed: `git ls-files docs/research/language-engine-prototype/repos docs/research/language-engine-prototype/.venv` → prints nothing
21. The W-row names this Epic: `git grep -n "E14-language-engine-prototype/EPIC.md" -- docs/state/WORK-ITEMS.md` → the W5-1 row

## Open questions

None is open. Both were put to the human after the review at 0edead8 and answered on 2026-12-06.

1. Is the "Evidence and prototypes" table of `docs/proposals/language-engine/05-decisions-log.md` updated to point at the new folder? Its last three rows name the lost scratchpad folders `tmpl/`, `pycmp/` and `engbench/`, and the card's dependency diagram says the file "is not edited". Answer: yes, both files. In step 5 the three rows point at `docs/research/language-engine-prototype/`, the 614 row gains the new commit and count beside the old one, and `docs/README.md` gains one line for the folder. Source: the human's answer in the drafting session, 2026-12-06 ("Update both").
2. Is the folder a `research/` folder at the root, as the card and the brief write it, or under `docs/research/`, where the repository's research files are? Answer: `docs/research/language-engine-prototype/`. Source: the human's answer in the drafting session, 2026-12-06: "My decision, 2026-12-06; it overrules the card and the wording of LANG-2 on the folder only." The human also said: the W5-1 row and every path in this file follow; the agent does not edit LANG-2 but drafts the one-sentence change, which the human files; the cloned repositories and the virtual environment stay git-ignored under the new folder, which Done lines 11 and 20 check. The review at 0edead8 had answered "the root" from LANG-2 and the card; the human's answer replaces it.

## Review

RATIFY · design-reviewer at 437a206 · 2026-12-06

- The five findings of 0edead8 are fixed. The Done preamble now names `pytest` from the root's `requirements.txt` (`requirements.txt:363`) and `ruff` from `requirements-dev.txt` (`requirements-dev.txt:125`) (EPIC.md:140). EPIC.md:28 names Done lines 14 and 15. Done lines 13 and 19 diff `main...HEAD`. Step 5's check is one command line (EPIC.md:135). Both open questions carry the human's answer of 2026-12-06, so neither needs a row in `OPEN-DECISIONS.md`, and `git grep -n "E14" -- docs/decisions/OPEN-DECISIONS.md` prints nothing.
- The folder move holds: every path in the Epic names `docs/research/language-engine-prototype/`, and so does the W5-1 row (`docs/state/WORK-ITEMS.md:242`). Step 5's "`research/` section of `docs/README.md`" exists (`docs/README.md:130`). `.dockerignore` drops `docs` except `docs/contract` and one `docs/base/` file, and the `Dockerfile` copies only `requirements.txt`, those two paths, `tests/` and `Source/` (`Dockerfile:22-29`). Nothing in `.github/`, `scripts/`, `tests/`, `Source/` or `.claude/hooks/` names `research`. I tested this in a scratch clone with `P/conftest.py` (`collect_ignore_glob = ["*"]`), a `P/tests/test_queries.py` that imports `tree_sitter_go`, a `.venv/` file that fails F401, a `repos/` folder and the `.gitignore` the Epic describes. `pytest --collect-only -q docs/research/language-engine-prototype` printed `no tests collected` (exit 5). The root `pytest --collect-only` raised no error from the folder: its 25 errors were the scratch environment's missing root packages. `ruff check` printed `All checks passed!` both at the root and as `ruff check ../../..` from `P/`. `git check-ignore` listed `repos` and `.venv`.
- The other claims also hold. The filled-copy check prints nothing. `requirements.in:11` is `tree-sitter==0.25.2`. `3d27a4f` is on `origin/main`, and its tree has 70 `.py` files. Run with the standard library only (Python 3.13.13), its own `models` package gives `generate_structural` 1,016 nodes, 1,016 unique ids and 5 async ones. The module-id rule matches `Source/models/structural_model.py:131-141`. `check.py` reads blobs with `ls-tree -r -z` and `cat-file --batch` (`Source/drifter/check.py:509`, `:522`). `models/common.py` imports the JavaScript reader only for a `.js` path. The pins match 04's table and `tree-sitter-python` 0.25.0 (`04-one-template.md:24-35`, `:293`). The seven repositories and tags match `research-template-engine.md` section 2. `git ls-remote` confirms the Go, Lua and Rust commits, and the 0edead8 review confirmed all seven. The "Evidence and prototypes" rows that step 5 edits exist (`05-decisions-log.md:70-72`). LANG-1, LANG-2 and D6 are respected. LANG-2's "only research/" is read as `docs/research/` on the human's word of 2026-12-06. The same answer means no `DESIGN.md` is needed: no boundary, invariant or `docs/diagrams/` model changes.
- For the auditor, not a blocker: this checkout's local `main` is `ff79932`, 137 commits behind `origin/main`. As written, Done lines 2, 13 and 19 diff from that stale base: `git diff --name-only origin/main...HEAD` lists 102 paths, and line 13 shows `requirements.txt` and `Source` changes that are `origin/main`'s, not this Epic's. Fast-forward `main` to `origin/main` (or read `main` as `origin/main`) before running those lines. Against `origin/main...HEAD` today, the branch changes only `EPIC.md` and `WORK-ITEMS.md`.
- For the builder, not blockers:
  - Step 5's `ruff check ../../..` needs the root's `ruff` on PATH. The prototype's `.venv` does not have it.
  - Done lines 14 and 15 say the output "ends with" the commit and `1016 of 1016 elements identical`, while EPIC.md:27 also prints the files and extras counts last. Put the commit and the identical count in the last lines, or the literal check reads as failing.
  - If the human files the LANG-2 wording change on this branch, Done line 19 must also allow that `docs/decisions/RULED/` file.
  - The 05-decisions-log row for `engbench/` names "M1 to M4" and 15 repositories. The rebuilt folder has M1 and seven, so the edited row should say so.

Superseded, REVISE · design-reviewer at 0edead8 · 2026-12-06

- Failing claim: the Done preamble says lines 17 and 18 need "`ruff` and `pytest` from the root's `requirements-dev.txt`", but `pytest==9.2.0` is in the root `requirements.txt` (`requirements.txt:363`) and only `ruff` is in `requirements-dev.txt` (`requirements-dev.txt:125`). Say "the root's `requirements.txt` and `requirements-dev.txt`" (EPIC.md:140).
- Done line 15 hardcodes `1,016`, but the plan lets the printed count differ and names only "Done line 14 and the README" as carrying the new number (EPIC.md:28). Add line 15 to that list (EPIC.md:28, :161).
- Done lines 13 and 19 diff from `3d27a4f` to HEAD. If `main` is merged into the branch before the audit, as E13 was (`996888a`), these lines list `main`'s own changes and fail although the Epic changed nothing there. Diff from the merge base, `main...HEAD`, as baseline line 2 does (EPIC.md:159, :165).
- Step 5's check is two commands run in two folders. Write it as one command line, e.g. the unittest run `&&` `ruff check` at the root with its folder named, and give the output of each part (EPIC.md:135).
- Open question 1 is the human's call (R1): the card's dependency diagram says `05-decisions-log.md` "is not edited" (card `step-6.1.v2.md:23`). It needs a row in `docs/decisions/OPEN-DECISIONS.md`, with the draft's recommendation, before RATIFY. Open question 2 is answered: the root's `research/` (LANG-2; card `step-6.1.v2.md:41`).
- Claims that hold: the filled-copy check prints nothing. `requirements.in:11` is `tree-sitter==0.25.2`. At `3d27a4f`, `git ls-tree` lists 70 `.py` files. Run with stdlib only, `generate_structural` on them gives 1,016 nodes with unique ids and keys `async, decorators, file, id, kind, params`, 5 of them async, so the broken-`@async` test of step 2 can fail. `models/common.py` imports the JavaScript reader only for a `.js` path (`Source/models/common.py:33-34`, `:48-49`). The module-id rule matches `Source/models/structural_model.py:131-141`. `check.py` reads blobs with `ls-tree -r -z` and `cat-file --batch` (`Source/drifter/check.py:509`, `:522`). Every "Newest on PyPI" entry matches `pip index versions`. In a fresh 3.13 venv the nine pins install, `pip freeze` prints exactly those nine, and each loader loads with ABI as tabled (Ruby and TypeScript/tsx 14, the rest 15). All seven tags `git ls-remote` to the commits listed. Line 6's greps give `0` and `1` even on a CRLF checkout (`core.autocrlf=true`). In a clone with a `conftest.py` holding `collect_ignore_glob = ["*"]` and a test that imports `tree_sitter_go`, `pytest --collect-only -q research` prints `no tests collected` (exit 5), and the root `pytest --collect-only` collects 631 tests without error. `Dockerfile` copies only `requirements.txt`, `docs/contract/`, one `docs/base/` file, `tests/` and `Source/`. Nothing in `Source/`, `tests/`, `scripts/` or `.github/` names `research/`. Done line 21 already holds (`docs/state/WORK-ITEMS.md:242`).
- No `DESIGN.md` is needed: no boundary, invariant or `docs/diagrams/` model changes.
- The pass rule allows extras that are definitions inside a function body. That matches the evidence D1 rests on: 614 identical plus 21 such extras, and "a definition inside a function body is not an element" (`docs/proposals/language-engine/04-one-template.md:300-303`). The README should say so beside the count. It is not a blocker.
- For the builder, not a blocker: `ruff`'s `F` rules (`pyproject.toml` `[tool.ruff.lint]`) cover `samples/order.py`, so the sample's one import must be used, or the sample fails Done line 17 with F401.
