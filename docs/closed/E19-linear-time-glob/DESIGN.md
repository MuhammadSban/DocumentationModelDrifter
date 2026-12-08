# A linear-time glob matcher

Epic: `docs/closed/E19-linear-time-glob/EPIC.md`

## Intended structure

`models.common.glob(pattern)` stays the one matcher that `scope.json`, `ownership.json` and `mapping-v1.1.yaml` share (spec 3.2). It keeps its name, its `lru_cache(maxsize=256)` and every meaning it has today. It stops building a regex. It returns a `Glob`, a small object `models.common` defines, whose `.match(path)` runs our own matcher and returns `True` or `None`, never `False`.

### Tokens

`glob` cuts the pattern into tokens once, in today's order of precedence:

1. A backslash followed by a character is that character, taken literally. A backslash at the end of the pattern is a literal backslash.
2. `**/`
3. `**`
4. `*`
5. `?`
6. Any other character, taken literally.

### The literal fast path

When every token is a literal, `Glob` keeps the unescaped text. `match` then answers by string equality with the path. That is exactly what the anchored table below answers for such a pattern. The fast path is what `drifter init`'s `literal(path)` rules use, and it keeps a check with hundreds of them fast (the human's decision of 2026-12-08, with E19-d).

### The table, one row as one integer

Every other pattern fills a table of booleans, one per (token, path position) pair: "can the tokens from this one on match the path from this position to its end?" It works from the last token back to the first.

Each row is held as one Python integer of len(path) + 1 bits. Bit `i` stands for path position `len(path) - i`, so bit 0 is the end of the path.

For each path, `match` builds three masks once:

- a mask per character, with the bits where that character stands;
- the bits where a `/` stands;
- the bits where a non-`/` character stands.

The row below the last token is `1`: only the end of the path matches no tokens. Then each token makes its row from the row below:

- **A literal `c`:** the row below shifted one place, ANDed with `c`'s mask.
- **`?`:** the row below shifted one place, ANDed with the non-`/` mask.
- **`**`:** every bit from the row below's lowest set bit upward: any position at or before a match.
- **`*`:** each set bit of the row below, extended upward through the non-`/` bits. The code computes this as `row | ((((allowed + seeds) ^ allowed) | seeds) & allowed)`, where `seeds = (row << 1) & allowed`. The addition carries each seed up through its run of non-`/` bits and stops at a `/`.
- **`**/`:** the row below, ORed with every bit from the lowest set bit of `(row << 1) & slash` upward. These are the positions before a `/` that is followed by a match.

The answer is the top bit of the first token's row: position 0, so the match is anchored at both ends. A row that becomes 0 ends the match early with `None`.

Every bit operation in the code carries a comment in the house format, saying what it does to the table row. For example: `# shifts the row one place, a literal consumes one character of the path`.

There is no recursion, so a long path cannot raise `RecursionError`. A newline is an ordinary character: `?`, `*` and `**` all match it, as `[^/]` and `.*` with `DOTALL` do today.

### Cost

Each token costs a handful of integer operations on len(path) + 1 bits. The table is still answered one (token, position) question per cell, at most len(pattern) × (len(path) + 1) cells, but a whole row is computed at once.

Measured on a prototype (Windows, Python 3.13.13, CPU time per match), with a 4096-character pattern against a 4096-character path:

- the bit rows took 2.2 to 3.8 ms;
- a plain per-cell loop took 495 to 1224 ms, which is why the loop version was dropped.

On E19-d's inputs, below, the whole run took 0.19 s with the literal fast path, against 18.6 s without it.

### Callers

`drifter.check._matches` (`is not None`), `drifter.check._match` (truthiness), `Frontend.model_viewer._is_code` (truthiness through `any`) and `GitHub_Connector.rules` (truthiness) keep calling `glob(pattern).match(path)`.

Only the type hint at `GitHub_Connector/rules.py:22` changes, from `re.Pattern` to `Glob`. `Glob` is imported from `models.common`, as `glob` already is. That import goes down the layers, from services to generators, so `dependency.md` and `.importlinter` allow it.

`rules.py` then has no use of `re` and drops `import re`. `models/common.py` drops `import re` too.

### The second guard

`"maxLength": 4096` goes on each `include` and `exclude` item in `scope.schema.json` and on `pattern` in `ownership.schema.json` (the human's decision on E19-b). 4096 is Linux's longest path, so the `literal(path)` rule `propose_ownership` writes fits for a real path.

`drifter.check._schema_rule` already validates every committed model file and the ownership.json at the base, and raises `INVALID_MODELS` (`Source/drifter/check.py:366`, `:392`, `:438`, `:465`, `:569-577`). So a longer pattern gets a no-verdict answer through an existing code, with no contract change.

The guard does not reach two places, which rely on the matcher alone, the fix:

- `/models/view`: `Source/drifter/check.py:165-169` says the console's page reads a scope nothing has validated.
- `mapping-v1.1.yaml`: our own file, not a model file.

### Changes per model

- `dependency.md`: the public names of `models.common` (`:93`) gain `Glob`. No import edge is added or removed.
- `behavior.md`: the "No verdict" row (`:80`) names the new way in: a pattern over 4096 characters in `scope.json` or `ownership.json`.
- `models-folder.md`: the `scope.json` and `ownership.json` classes (`:19`, `:49`) say a pattern is at most 4096 characters.
- `data-flow.md`: unchanged. `read_sources` already "reads and validates the 4 files in /models" (`:31`), and the length rule is part of that validation.
- `model-seam.md`: unchanged. The seam names the schemas, not their contents.

### Tests, all new

They live in `tests/drifter/`, next to `tests/drifter/test_patterns.py`, not in `tests/common/`: the /tester page runs `tests/common/` on the hosted server as its "Shared tests" group (`Source/Tester/unit_tests.py:15-20`). A test there, `tests/tester/test_unit_tests.py`, expects only `test_common` and `test_seam` in that group, and the heavy tests would run on the server at each click. `tests/test_regex_list.py` stays at the top of `tests/`.

`tests/drifter/test_glob_equivalence.py` is the side-by-side test.

- It holds a verbatim copy of today's regex `glob` as its oracle, so it can keep running after the old code is deleted. It lives outside `Source/`, so the regex-list test never sees it.
- It runs two deterministic batches over one alphabet: `a`, `b`, `/`, `.`, a newline, `*`, `?` and `\`.
  - Batch one: 50,000 pairs, patterns up to 8 characters, paths up to 12, seed 19.
  - Batch two: 10,000 pairs, patterns up to 64 characters, paths up to 256, seed 1964.
- Each pair must get the same answer from the oracle and from `Glob`, with zero disagreements in both batches.
- On the prototype, 3,000 pairs of batch two took the oracle 0.19 s in all, with no disagreement.
- While the old `glob` still exists (Step 1), one more test checks that the copy builds the same regex text as the live code for every generated pattern. That proves the copy is faithful. Step 2 deletes that one test with the code it compares against.

`tests/drifter/test_glob_cost.py` is the timing test.

- Each case runs in a child process started with `subprocess.run(..., timeout=5)`, with `PYTHONPATH` set to the `Source/` beside the test file.
- The child imports `models.common.glob`, matches, and prints `time.process_time()`. The parent asserts each time is under 1 s. A `TimeoutExpired` becomes a failure that names the 5 s limit.
- Case one, in one child:
  - T31's worst case, whose exact inputs live only in this file;
  - the worst cases at the limit: four 4096-character patterns built from `*`, `?`, `/`, `**/` and literals, each against a 4096-character path of the same shape that it matches.
- Case two, E19-d: the larger scope `default_scope()` returns (`Source/drifter/check.py:255-261`: the Python and JavaScript include patterns, plus `tests/**`, `**/node_modules/**`, `**/vendor/**` and `**/third_party/**`), taken in the child from `default_scope(["a.js"])` so the test uses the code's own patterns, plus 200 `literal()` rules, against 5,000 paths generated from a fixed seed. Paths have depth 1 to 8 and names up to 40 characters. Every pattern is matched against every path, path by path, as `in_scope` and `_match` loop. The total must be under 1 s.

`tests/test_regex_list.py` is the regex-list test.

- It parses every `.py` file under `Source/` with `ast`. It finds every name bound to the `re` module (`import re`, `import re as x`) and every name imported from it (`from re import ...`).
- Each call or attribute use counts as a use, except a type-only attribute (`Pattern`, `Match`).
- It fails on any use not on the reviewed list. The list is keyed by file and pattern text, and each entry gives one line on why it is safe. A use whose pattern is not a string literal is never on the list, so it always fails.
- It reports every unlisted use in one failure message. Line numbers are pointers only.
- The list starts with the five uses outside `glob`.

## Premises, verified

| Premise | How verified | Holds? |
|---|---|---|
| `glob` builds a backtracking regex: `**/` becomes `(?:.*/)?`, `**` becomes `.*`, `*` becomes `[^/]*`, `?` becomes `[^/]`, and a backslash escapes the next character. A trailing backslash falls through to `re.escape`. It is compiled with `DOTALL`, anchored by `.match` and `\Z`, and cached by `lru_cache(maxsize=256)`. | `Source/models/common.py:66-93` | yes |
| `literal` escapes `\`, `*` and `?` with a backslash, and is unchanged by this Epic. | `Source/models/common.py:61-63` | yes |
| The callers test the answer with `is not None` or by truthiness only, and none uses `.pattern`, `.search`, `.fullmatch` or `match`'s `pos` arguments. | `Source/drifter/check.py:252`, `:342`; `Source/Frontend/model_viewer.py:705-706`; `Source/GitHub_Connector/rules.py:66`; `grep -rn "\.pattern\b\|fullmatch\|\.search(" Source` finds only `OwnershipRule.pattern`, a string | yes |
| `in_scope`, `_match` and `rules.py` loop path by path, with patterns inside. | `Source/drifter/check.py:246-247`, `:280-283`, `:341-342`; `Source/GitHub_Connector/rules.py:65-66` | yes |
| `rules.py` uses `re` only for the type hint `re.Pattern`. | `Source/GitHub_Connector/rules.py:6`, `:22`; `grep -n "re\." Source/GitHub_Connector/rules.py` | yes |
| Outside `glob`, `Source/` has five uses of `re`: `REPOSITORY` and `SHA` (`GitHub_Connector/analysis.py:34-35`), `ANALYSIS_ID` (`GitHub_Connector/runs.py:14`), `TARGET_URL` (`Tester/api.py:22`) and the markdown escape `re.sub` (`drifter/report.py:228`). No file uses `from re import` or `import re as`. | `grep -rnE "^\s*(import re\b\|from re import\|import re as)\|\bre\.[a-zA-Z_]+" Source --include=*.py` | yes |
| `_schema_rule` validates all four model files at the head, the ownership.json at the base, and the scope in `generate_models` and `regenerate_models`, and raises `INVALID_MODELS`. | `Source/drifter/check.py:365-366`, `:388-395`, `:438`, `:465`, `:569-577`; `BASE_FILES = ("ownership.json",)` at `:83` | yes |
| `/models/view` matches a scope that no schema has checked. | `Source/drifter/check.py:165-169`; `Source/Frontend/model_viewer.py:699-707` | yes |
| Neither schema has a length limit today. | `Source/models/scope.schema.json`; `Source/models/ownership.schema.json:21` | yes |
| `mapping-v1.1.yaml`'s patterns are short: the longest pattern line is 30 characters. | `awk` over `docs/contract/mapping-v1.1.yaml` | yes |
| `propose_ownership` writes `literal(path)` as a rule's pattern. With the limit at 4096, Linux's longest path, a real path's rule fits. Only a path dense with `*`, `?` or `\` could pass 4096 once escaped. | `Source/models/ownership_model.py:115` | yes; settled by E19-b |
| The bit rows give the old regex's answer, and fit the limit's time bound. | A prototype outside the repository, run by the drafting session on 2026-12-08, so not on disk: 50,000 short pairs and 3,000 batch-two pairs, 0 disagreements; at 4096 × 4096, 2.2 to 3.8 ms per match | yes, on the prototype; Steps 1 and 2 make it a test |
| `pytest` runs with `addopts = "-rfEs"`. | `pyproject.toml:31` | yes |
| CI runs Python 3.12.16. T31 and the prototype were measured on 3.13.13. | `.github/workflows/ci.yml:25`; `docs/diagrams/threat-model.md`, T31's threat row | yes; the timing test must hold on both, and CI is where 3.12 is seen |
| The two golden files are `docs/contract/golden-outputs.json` and `docs/contract/model-golden-outputs.json`, and `docs/contract/` is out of this Epic's reach. | `git ls-files \| grep -i golden` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | Determinism: the same inputs give byte-identical models and answers. The matcher gives the same answer as the old one on every pair, so the goldens do not move. | `python -m pytest -q -p no:cacheprovider tests/connector/test_golden.py tests/connector/test_model_golden.py tests/drifter/test_glob_equivalence.py`, and `git diff --stat $(git merge-base origin/main HEAD) HEAD -- docs/contract/` prints nothing |
| INV-3 | Module boundaries: `rules.py`'s new import of `Glob` comes from `models.common`, which it already imports. | `PYTHONPATH=Source lint-imports` |
| INV-4 (new, E19-a answered: add at DEFERRED) | Outside input never reaches a backtracking regex. | DEFERRED: `tests/drifter/test_glob_cost.py` and `tests/test_regex_list.py`; ENFORCED-PROVEN once a scratch-branch CI run, pushed on the human's word, shows each red on a planted violation |
