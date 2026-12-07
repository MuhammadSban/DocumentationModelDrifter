# Decisions log

Question: what was decided about taking drifter beyond Python, what is still open, and what was suggested but not yet written into 01 to 04?

Written 2026-11-02 on branch `phase5-kk`, from the working session that produced this folder. Nothing here is built: every item is a proposal until the team accepts it.

Revised 2026-12-06 (the user's decision): the language plan is cut to seven languages, Go, PHP, Ruby, Lua, TypeScript, Scala and Rust, and D6 is answered out. JavaScript stays outside the engine, as PR #66 delivered it. Dropped items are marked below, not deleted. Filed as rulings LANG-1 (supersedes D4), D6 and LANG-2 (the order) in `docs/decisions/RULED/`.

## Decided (by the user)

| # | Decision | Where it is written |
| --- | --- | --- |
| D1 | **Python moves onto the template too** (agreed), in four steps: **a** build the seven languages of D4 first, with Python still on `ast`. **b** Compare edges and check against the goldens. **c** Move Python structural. **d** Move Python behavioral and drop `ast`. Ids and committed models do not change. Replaces the earlier "keep Python on `ast`". Evidence: 614 of 614 elements identical on this repository. The pod contract names no parser, only the outputs | 04 "Python on the template" |
| D2 | Use **tree-sitter** (py-tree-sitter + pinned grammar wheels) for every other language. No Node.js, no compiler, never run the analysed code | 02, research-multi-language |
| D3 | **One template**: one engine written once. A language is only a `languages.toml` row plus a `.scm` query file using a fixed capture vocabulary | 04 |
| D4 | **In scope (7, cut 2026-12-06)**: Go, PHP, Ruby, Lua, TypeScript, Scala, Rust. Dropped: Java, Kotlin, C#, Swift, C, C++. JavaScript is not on the engine: it stays as PR #66 delivered it. Was 14 | 04; cut 2026-12-06 |
| D5 | **Out of scope**: CSS, HTML (not architecture, and their grammars reject valid code: Tailwind, `<p>` without `</p>`), MATLAB, Bash/sh, Objective-C, Dart, SQL, Perl, R, zsh, PowerShell, fish | 04 "Out of scope" |
| D6 | **Out (decided 2026-12-06)**: Elixir, Haskell, Julia, Zig. Was: not decided | 04 "Not decided yet"; decided 2026-12-06 |
| D7 | **Parse errors, option (b)**: each row sets `on_error = "fail"` or `"skip"`. `skip` drops captures inside `ERROR` regions, keeps the rest, and lists the file as partly read | 04 "Parse errors" |
| D8 | **Fixes M1 to M4** before parsing: M1 exclude test, fixture and vendored folders (scope, every language). M2 to M4 blank `#pragma`, macro-only lines and `#if`/`#endif` lines, per row, only for languages with a preprocessor | 04 "Parse errors" |
| D9 | **Coverage check**: every declaration kind in the grammar must be captured or listed in the row's `ignore` | 04 part 4 |
| D10 | **Upgrade procedure**: bump the pinned grammar, run the four guards (vocabulary, conformance, coverage, reference corpus), fix what they name | 04 "When a language changes" |
| D11 | **Engine efficiency rules**: compile each query once, parse each file once, drop trees, sort-and-stack nesting, blob-SHA facts cache, no threads | 04 "How the engine runs efficiently", research-template-engine |

## Open, needs the team

> **Ruled 2026-12-06:** all five are ruled: O1 to O5 in `docs/decisions/RULED/`. The table below is kept as the questions stood.

| # | Question | Why it matters |
| --- | --- | --- |
| O1 | **Duplicate ids** from overloading (Scala, TS; Java, C#, C++, Kotlin and Swift are dropped since 2026-12-06), Rust trait methods and Ruby redefinition. Proposed fix: parameter types in the id only for overloaded names (`A.go(int,int)`), keep-last for redefinition, trait in the id for Rust | Without it those languages give `INVALID_MODELS` on ordinary code |
| O2 | **The "partly read" list** that `skip` adds to the answer | A pod contract change: the other team must agree |
| O3 | **Imports for Go** give no edges (C# and Swift are dropped since 2026-12-06). Go could resolve through `go.mod` to a folder, but that needs a `package` node kind | A schema change. The dependency graph is half the structural value |
| O4 | **Behavioral model** for the new languages | Not prototyped. Suggested first language: TypeScript or Java |
| O5 | **Python edges on the template**: relative imports and base classes resolved through bindings | Not compared yet. The gate of step b, before step c moves Python structural |

## Suggested, not yet written into 01 to 04

### Rollout in waves, by prerequisite

| Wave | Languages | Needs |
| --- | --- | --- |
| 1 | Go, PHP, Ruby, Lua (JavaScript stays off the engine since 2026-12-06) | Only the engine (Ruby: keep the last definition). `on_error = "fail"`, so no contract change. **Measured 2026-12-06 (Epic E15, `docs/research/language-engine-prototype/DECISIONS-BRIEF.md`):** Go, PHP and Lua need a rule for duplicate ids too, and Ruby's keep-last needs the class-method case solved first (ruling O1) |
| 2 | TypeScript, Scala, Rust | + the duplicate-id fix (O1) |
| 3 | Dropped 2026-12-06 (was Java, C#, Kotlin, Swift) | — |
| 4 | Dropped 2026-12-06 (was C, C++) | — |

### Other suggestions

1. **TypeScript may avoid the duplicate-id fix**: its overloads are body-less signatures. Capturing `method_signature` only inside interfaces would likely remove the duplicates and move TS to wave 1. Not tested. **Measured 2026-12-06 (Epic E15, `docs/research/language-engine-prototype/DECISIONS-BRIEF.md`):** tested, and it does not: 119 duplicate ids stay in 5 of 5 repositories, and 904 methods leave the model. TypeScript stays in wave 2.
2. **Measure on 3 to 5 repositories per language** before choosing `fail` or `skip`. Every rate so far is from one repository.
3. **Close the coverage gaps already found**: TypeScript `abstract class`, `enum`. Rust `const`, macros. (Java and Kotlin are dropped since 2026-12-06.)
4. **Dropped 2026-12-06 with Kotlin (W5-6).** Was: **Kotlin**: report the grammar gap (`@Synchronized set(value)`) upstream. When it fails, 40.7 % of the file is unreadable on average.
5. **Dropped 2026-12-06 with Swift.** Was: **Swift** grammar is 0.7 and third party: recheck on every Swift release.
6. **Keep existing users unaffected**: a new `DEFAULT_SCOPE` only applies to a new `drifter init`. Committed `scope.json` files keep `**/*.py`.
7. **Design review of the end state** (codebase-design): one `extract(files) -> Facts` interface replaces `parse_files`, both models become views of one extraction, `check.py` stops probing syntax itself, `partly_read` is a `Facts` field, `module_id` becomes a row menu, the facts cache stays internal. See [final_templates.md](final_templates.md), "Design notes".

### C and C++: keep, ship last

**Dropped 2026-12-06: C and C++ are out of the language plan.** Kept below as the reasoning at the time.

Not removed: they are too widely used, and after M1 to M4 a failing file is still about 97 % readable (unreadable share 2.8 % for C, 2.6 % for C++). Their most valuable fact, the `#include` graph, almost never falls inside an error region. Not shipped first: they need `skip` (O2), all four fixes, and validation beyond one repository each. Running the real preprocessor is rejected, because its output depends on the machine and build flags, which breaks the byte-identical rule.

Middle ground, untested: a **"C/C++ lite" row** capturing only `#include` edges and top-level functions and structs.

## Evidence and prototypes

| What | Where |
| --- | --- |
| Tool comparison, determinism test | `research-multi-language.md` |
| Engine benchmarks, parse-failure rates, recommended architecture | `research-template-engine.md` |
| Prototype engine and query files | Rebuilt 2026-12-06 (Epic E14) in `docs/research/language-engine-prototype/`: `engine.py` and `queries/`, for Python and the seven languages of D4 only. The first copy, with every language tried, was in the session scratchpad `tmpl/` and is lost |
| Python `ast` vs template comparison and `python.scm` | Rebuilt in `docs/research/language-engine-prototype/`: `compare_python.py` finds 1,016 of 1,016 elements identical at commit `3d27a4f17aa867dae859441370b41714c67d7496`. The 614 of 614 of 2026-11-02 was counted on branch `phase5-kk` by scripts in the session scratchpad `pycmp/`, which is lost |
| Benchmark and M1 scripts, 7 repositories | Rebuilt in `docs/research/language-engine-prototype/`: `bench.py`, `m1.py`, and `repos.txt`, which pins one repository per language by commit; none is committed. M2 to M4 and the other 8 of the 15 repositories were in the session scratchpad `engbench/` and are not rebuilt |

The scratchpad was temporary and is gone. What is rebuilt can be rerun: see the README of `docs/research/language-engine-prototype/`.
