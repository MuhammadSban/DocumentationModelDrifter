# The reporter: drifter report

Epic: `docs/epics/E13-reporter/EPIC.md`

"The card" below is the human's text for Phase 6 build order step 4.1, as edited on 2026-12-06. It is kept outside the repository, at `phase6-steps/live-2026-12-06/step-4.1.v2.md` in the folder that holds this checkout. Where this file gives a string as "the card's", it is copied from there; where it says "this design's", the card names the thing and leaves its wording to the design.

## Intended structure

One new module, `Source/drifter/report.py`, with one public function:

```
report(path: Path, advisory: bool = False) -> int
```

It reads the file at `path`, writes the annotations to stdout, writes the job summary, and returns the exit code. Everything else in the module is a private helper of that function. `Source/drifter/cli.py` gains the `report` subcommand (`drifter report ANSWER [--advisory]`), which calls it and returns its code. Nothing else in `cli.py` changes but the header comment. `Source/drifter/check.py` is not edited. `report.py` imports only the standard library: not `drifter.check`, not `models`.

| Part | Owns |
|---|---|
| `drifter.cli` | parsing `report ANSWER [--advisory]`; nothing about the output |
| `drifter.report` | reading the file, judging whether it is an answer, the annotations, the summary, both escapes, the caps, the exit code |
| `drifter.check` | the answer itself, unchanged; `drifter check` prints the same bytes as before |

### 1. Where the version comes from

The last line of the summary is `drifter ` followed by `importlib.metadata.version("drifter")`, read when `report` runs. That is the version of the installed package, so it is right from a wheel, from `pip install -e .` and from the Action's install (step 4.2), and step 4.3's bump of `pyproject.toml` (REL-1: 1.2.0) shows with no edit to `report.py`. `report.py` calls it as `metadata.version("drifter")` after `from importlib import metadata`, so the name is looked up on the module at each call.

Where the package is not installed (the tests and CI run from `Source/` on the import path and install only `requirements.txt`), `version` raises `PackageNotFoundError` and the line is `drifter (not installed)`, this design's wording.

The tests hard-code no real number: a fixture sets `importlib.metadata.version` to return `9.9.9` for the name `drifter`, so every golden summary ends `drifter 9.9.9`, and one test sets it to raise `PackageNotFoundError` and expects `drifter (not installed)`. No test depends on whether the machine has the package installed. That the real lookup gives the `pyproject.toml` number from an installed package is a premise below, checked by hand; no test installs the package.

### 2. The import contract and `dependency.md`

`.importlinter` changes one line. Line 3 of the `layers` contract becomes:

```
    drifter.check | drifter.report
```

`|` makes the two independent siblings of the core layer: neither may import the other, both sit under `drifter.cli` and above `models`. So CI checks that `report.py` does not import `check.py`, which the card requires. No new contract and no ignore line: the run still ends `Contracts: 5 kept, 0 broken.` The `core` contract (rule A6) already covers `drifter.report`, since its source is the whole `drifter` package.

`docs/diagrams/dependency.md` after the Epic:

- The diagram's CLI node reads `init, update, check, report`.
- Layer table, row 3 (Core): `drifter.check` stays; a second line, `drifter.report`, "turns a saved answer into GitHub annotations, a job summary and an exit code; imports neither `drifter.check` nor `models`".
- Public names, `drifter`: gains "`report`: `report`", after `check` and before `cli`.
- The contracts table, `layers`, line 3: `drifter.check \| drifter.report`.
- "Left out, on purpose", first bullet: "`drifter` holds only `check`, `cli` and `report`, all listed".
- Its Premises gain one dated row that quotes the new line, `drifter.check \| drifter.report`, and the three scratch runs below.

### 3. The fixed strings

The one place the tests and the code both read from. `{…}` is a value from the answer, escaped as section 4 says. Every line of output ends with one `\n`; nothing writes `\r`.

**What is an answer.** The file's bytes must decode as strict UTF-8 and parse as one JSON object of one of two shapes, with exactly these keys:

- a verdict: `aligned` (true or false), `structural` and `behavioral` (lists of differences), `ownership` (a list of violations). A difference has exactly `change` (one of `ADDED`, `REMOVED`, `MODIFIED`), `file`, `id`, `kind`, all strings. A violation has exactly `author`, `change` (the string `VIOLATION`), `commit`, `path`, all strings, and `owners`, a list of strings.
- no verdict: `drift` (null) and `drift_error`, an object with exactly `code` (one of `MODELS_NOT_FOUND`, `INVALID_MODELS`, `PARSE_FAILED`, `FILE_TOO_LARGE`) and `message` (a string).

Anything else is "not an answer": a missing file, an empty one, a traceback, another JSON value, a `change` outside the enum. Two verdict shapes that `answer` cannot produce are also not an answer, this design's call: `aligned` true with a violation listed, and `aligned` false with all three lists empty. The reporter has no true sentence for either.

**Exit code.** 0 when `aligned` is true. When it is false: 1, or 0 with `--advisory`. 2 for no verdict and for "not an answer", with or without `--advisory`.

**Order.** Violations sorted by `commit` then `path`. Then structural differences, then behavioral, each sorted by `file` then `id`. The summary's tables use the same order.

**Annotation messages.**

| Finding | Message | Source |
|---|---|---|
| `ADDED` | `{kind} {id} is in the code but not in the models` | the card |
| `REMOVED` | `{kind} {id} is in the models but no longer in the code` | the card |
| `MODIFIED` | `{kind} {id} differs between the code and the models` | the card |
| a difference, when the answer also lists a violation | the sentence above, then ` (may be within scope.json's volatility)` | the card's phrase; the brackets are this design's |
| a violation | `commit {the first 7 characters of commit} by {author} changed {path}; owners: {owners, joined by ", "}`; with no owners, `owners: none` | the card; `none` is this design's |
| tolerated, 2 or more | `{n} differences tolerated by scope.json's volatility. Run drifter update and commit /models to clear them. See the job summary.` | the card |
| tolerated, exactly 1 | `1 difference tolerated by scope.json's volatility. Run drifter update and commit /models to clear it. See the job summary.` | this design's singular of the card's line |
| more than 10 at one level | `… and {N} more, see the job summary` | the card |
| no verdict | `No verdict: {code}: {message}` | this design's |
| not an answer | `No verdict: the answer file is missing, empty or not a drifter answer. See the log of the check step.` | this design's |

**Annotation lines.** `::{level} file={path}::{message}` with a file, `::{level}::{message}` without. No `line=`, no `title=`. A violation takes `file={path}`. An `ADDED` or `MODIFIED` difference takes `file={file}`. A `REMOVED` difference, the tolerated notice, the "… and N more" line and both no-verdict lines take no file.

**Levels.**

| The answer | Violations | Differences | Other |
|---|---|---|---|
| aligned, no differences | none | none | no annotation |
| aligned, n differences | none | none | one `::notice`, the tolerated line |
| not aligned, no violation | none | `::error`; `::warning` with `--advisory` | |
| not aligned, a violation | `::error`; `::warning` with `--advisory` | `::warning` in both modes, with the volatility phrase | |
| no verdict, or not an answer | none | none | one `::error` |

The last-but-one row is the human's answer of 2026-12-06 (EPIC, Open questions): the card's line 8 wins over its line 11. Lines are written level by level: every `::error`, then every `::warning`, then the `::notice`. A level with more than 10 findings shows its first 9 and, as its 10th line, the "… and N more" line, where N is the level's findings less 9.

**Summary.** Blocks joined by one blank line, ending with one `\n`. In order: the heading, the count line, then for each non-empty list its title, a blank line and its table, then its "… and N more" line if rows were cut, and last the version line.

| Block | Text | Source |
|---|---|---|
| heading, not aligned | `## ❌ Drift` | the card; `## ` is this design's |
| heading, not aligned, `--advisory` | `## ⚠️ Drift (advisory: not blocking)` | the card |
| heading, aligned | `## ✅ Aligned` | the card |
| heading, no verdict or not an answer | `## ⛔ No verdict` | the card |
| count line | `{v} violations, {d} differences`; `1 violation`, `1 difference` in the singular; when d is above 0, then ` ({s} structural, {b} behavioral)`; when aligned and d is above 0, then `, tolerated by scope.json's volatility` | the card; the comma is this design's |
| table titles | `### Ownership violations`, `### Structural differences`, `### Behavioral differences` | the card's names; `### ` is this design's |
| violations table header | `\| change \| commit \| author \| path \| owners \|` over `\|---\|---\|---\|---\|---\|` | the card's columns |
| differences table header | `\| change \| kind \| id \| file \|` over `\|---\|---\|---\|---\|` | the card's columns |
| change cell | `➕ ADDED`, `➖ REMOVED`, `✏️ MODIFIED`, `⛔ VIOLATION` | the card |
| commit cell | the first 7 characters | the card |
| owners cell | joined by `, `; empty when there are none | this design's |
| rows cut from a table | `… and {N} more, see answer.json` | the card |
| no verdict | `{code}: {message}` in place of the count line; no tables | the card |
| not an answer | `The answer file is missing, empty or not a drifter answer. See the log of the check step.` in place of the count line; no tables | this design's |
| version line | `drifter {version}`, or `drifter (not installed)` | the card; section 1 |

The card's two example count lines put the words in different orders ("37 differences, 2 violations" and "1 violation, 12 differences (9 structural, 3 behavioral)"). This design uses the second, which is the one in the card's Summary format and matches the annotations' order.

**The four golden summaries.** Each is the whole summary, byte for byte, with the version fixture at `9.9.9`. The answer D holds one violation (commit `abc1234def`, repeated to 40 characters, author `zed@x.com`, path `docs/a.md`, owners `bea@x.com` and `cal@x.com`), two structural differences (`ADDED` function `app:refund` in `src/app.py`, `REMOVED` class `old:Legacy` in `src/old.py`) and one behavioral (`MODIFIED` state `Order.open` in `src/order.py`), with `aligned` false. The answer T is D without the violation and with `aligned` true.

D, blocking:

```
## ❌ Drift

1 violation, 3 differences (2 structural, 1 behavioral)

### Ownership violations

| change | commit | author | path | owners |
|---|---|---|---|---|
| ⛔ VIOLATION | abc1234 | zed@x.com | docs/a.md | bea@x.com, cal@x.com |

### Structural differences

| change | kind | id | file |
|---|---|---|---|
| ➕ ADDED | function | app:refund | src/app.py |
| ➖ REMOVED | class | old:Legacy | src/old.py |

### Behavioral differences

| change | kind | id | file |
|---|---|---|---|
| ✏️ MODIFIED | state | Order.open | src/order.py |

drifter 9.9.9
```

D with `--advisory`: the same, with the first line `## ⚠️ Drift (advisory: not blocking)`.

T, aligned with tolerated differences:

```
## ✅ Aligned

0 violations, 3 differences (2 structural, 1 behavioral), tolerated by scope.json's volatility

### Structural differences

| change | kind | id | file |
|---|---|---|---|
| ➕ ADDED | function | app:refund | src/app.py |
| ➖ REMOVED | class | old:Legacy | src/old.py |

### Behavioral differences

| change | kind | id | file |
|---|---|---|---|
| ✏️ MODIFIED | state | Order.open | src/order.py |

drifter 9.9.9
```

No verdict, for `{"drift": null, "drift_error": {"code": "MODELS_NOT_FOUND", "message": "models/scope.json is missing"}}`:

```
## ⛔ No verdict

MODELS_NOT_FOUND: models/scope.json is missing

drifter 9.9.9
```

### 4. The two escapes

- **A workflow command**, as `escapeData` and `escapeProperty` of the Actions toolkit do, in this order: `%` to `%25`, CR to `%0D`, LF to `%0A`; in the value of `file=` also `:` to `%3A` and `,` to `%2C`.
- **The summary.** Every value from the answer but one, and nothing else. The one is a no-verdict `code`: it is only ever one of the contract's four names, checked before anything is written, so it is written as it is (`MODELS_NOT_FOUND`, not `MODELS\_NOT\_FOUND`); its `message` is escaped. The escape: first `&` to `&amp;`, the less-than sign to `&lt;` and the greater-than sign to `&gt;`; then a backslash before each of backslash, backtick, `*`, `_`, `[`, `]` and the pipe; then LF to the three characters backslash, backslash, `n` and CR to backslash, backslash, `r`, which GitHub draws as `\n` and `\r`. So a table row stays one row and no value starts a line.

Both stdout and the summary file are written as bytes, UTF-8 with `errors="backslashreplace"`, so a name that is not UTF-8 (a lone surrogate from a JSON escape) is written as `\udc80` and never raises.

### 5. The caps

| Cap | Value | What is cut |
|---|---|---|
| annotations at one level | 10 | findings past the 9th, replaced by the "… and N more" line |
| rows of one table | 200 | later rows, counted in that table's "… and N more, see answer.json" |
| the finished summary | 512 KiB (524,288 bytes of UTF-8) | see below |

Table rows share one budget of 524,288 less 4,096 bytes. A row that would take the rows past the budget is left out and counted in its table's "… and N more" line, and the rows after it are still tried, so one over-long row hides only itself. The 4,096 bytes kept back hold everything that is not a row: the heading, the count line, three titles and headers, three "… and N more" lines and the version line, which together stay under 1,024 bytes. A no-verdict line longer than the budget is cut at the budget, on a character boundary, and ends `…`.

The count line is built from the full lists before anything is cut.

### 6. Where the summary goes

When the environment variable `GITHUB_STEP_SUMMARY` is set and not empty, the summary is appended to the file it names and stdout carries only the annotations. Otherwise the summary is written to stdout after the annotations and no file is written.

### Models that change

`docs/diagrams/dependency.md` as section 2 says. `docs/diagrams/behavior.md`: "The same check from the CLI" gains a table of the endings of `drifter report` (the Levels table above, with exit codes and headings) and its premises. `docs/diagrams/data-flow.md`: one cell, the consumers of `answer`, gains "saved to a file, the input of `drifter report`"; its diagram is unchanged, since the reporter reads a file and takes no part in a check. `model-seam.md` and `models-folder.md` are untouched.

## Premises, verified

Checked on 2026-12-06 at `fbab320`, from the repository root, Python 3.13 on Windows.

| Premise | How verified | Holds? |
|---|---|---|
| The answer has exactly four keys, and `aligned` is `not (drifted or ownership)`: true implies no violation, false implies a non-empty list | `Source/drifter/check.py:102-122` | yes |
| A difference is exactly `change`, `file`, `id`, `kind`, and `change` is one of three values | `Source/drifter/check.py:210-235`; `docs/contract/pod-contract.openapi.yml:339-352` | yes |
| A violation is exactly `author`, `change`, `commit`, `owners`, `path`; `owners` may be empty | `docs/contract/pod-contract.openapi.yml:354-364`; `docs/closed/E12-delegated-rule-ownership/EPIC.md`, Goal | yes |
| The no-verdict body is `drift` null and `drift_error` with `code` and `message`; four codes | `Source/drifter/cli.py:67-69`; `docs/contract/pod-contract.openapi.yml:366-379` | yes |
| `drifter check` prints through `_print`, which `report` does not call or change | `Source/drifter/cli.py:133-136` | yes |
| `drifter` is not installed where the tests run: CI installs only the two requirements files | `.github/workflows/ci.yml:21`; `python -c "from importlib import metadata; metadata.version('drifter')"` raised `PackageNotFoundError` | yes |
| From an installed package the lookup gives the `pyproject.toml` version | `python -m pip install -q --no-deps --target SCRATCH .`, then with `PYTHONPATH=SCRATCH` the same lookup printed `0.1.0`; `pyproject.toml:9` | yes |
| With line 3 of `layers` as `drifter.check \| drifter.report`, and `cli` importing `report`, all contracts pass | on a scratch copy of `Source/` with a stub `report.py`: `lint-imports --no-cache` printed `Contracts: 5 kept, 0 broken.` | yes |
| With that line, `report` importing `check`, `check` importing `report`, or `report` importing `cli` each fails the run | on the same copy, three planted imports, each: `Entry points, services, core, generators BROKEN`, `Contracts: 4 kept, 1 broken.` | yes |
| Baseline at `fbab320` | `python -m pytest -q` printed `583 passed`; `ruff check` printed `All checks passed!`; `PYTHONPATH=Source lint-imports` ended `Contracts: 5 kept, 0 broken.` | yes |
| ACT-3 allows green on drift in advisory mode and never on no verdict | `docs/decisions/RULED/ACT-3-advisory-by-default.md`, Ruling and Forecloses | yes |
| GitHub's limits (10 annotations per level per step, a step summary of at most 1 MiB) and the toolkit's two escapes are as the card says | the card, Evidence line: read by the human on 2026-11-26; not re-read here | not re-checked |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give a byte-identical answer; `drifter check` prints the bytes it printed before this Epic, and the same answer file gives byte-identical annotations and summary on every run. | `git diff --stat fbab320 HEAD -- Source/drifter/check.py` prints nothing; `python -m pytest tests/drifter -q -k "prints_the_answer_and_exits_0 or two_runs_print_the_same_bytes or twice_gives_identical_bytes"` passes |
| INV-3 | Imports under `Source/` follow the module map; `drifter.report` and `drifter.check` do not import each other. | `PYTHONPATH=Source lint-imports` ends `Contracts: 5 kept, 0 broken.` |
| The baseline only shrinks | `.importlinter` still holds two ignored imports. | `PYTHONPATH=Source lint-imports --no-cache \| grep -c "KEPT (1 ignored import)"` prints `2` |
| No green without a verdict (ACT-3) | No verdict, and a file that is not an answer, exit 2 with or without `--advisory`. | `python -m pytest tests/drifter/test_report.py -q -k "advisory_exits_0_on_drift_and_2_on_no_verdict or is_no_verdict"` passes |
