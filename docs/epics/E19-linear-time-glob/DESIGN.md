# A linear-time glob matcher

Epic: `docs/epics/E19-linear-time-glob/EPIC.md`

## Intended structure

`models.common.glob(pattern)` stays the one matcher that `scope.json`, `ownership.json` and `mapping-v1.1.yaml` share (spec 3.2). It keeps its name, its `lru_cache(maxsize=256)` and every meaning it has today. It stops building a regex. It returns a `Glob`, a small object `models.common` defines, whose `.match(path)` runs our own matcher and returns `True` or `None`, never `False`.

How the matcher works. `glob` cuts the pattern into tokens once, in today's order of precedence: a backslash followed by a character is that character, taken literally; a backslash at the end of the pattern is a literal backslash; then `**/`, then `**`, then `*`, then `?`, then any other character, taken literally. `Glob.match(path)` then fills a table of booleans, one per (token, path position) pair: "can the tokens from this one on match the path from this position to its end?". It works from the last token back to the first, one row per token. A literal or `?` answers from one cell of the row below. `**` answers from the row below at the same or any later position. `*` answers the same way, but only up to the next `/`. `**/` answers from the row below at the same position, or at any later position just after a `/`. Each of these is a running OR over the row, computed right to left, so each cell costs O(1). The time is O(tokens × (len(path) + 1)), which is at most len(pattern) × (len(path) + 1). There is no recursion, so a long path cannot raise `RecursionError`. The answer is anchored at both ends: the first row's cell at position 0. A newline is an ordinary character: `?`, `*` and `**` all match it, as `[^/]` and `.*` with `DOTALL` do today.

Callers. `drifter.check._matches` (`is not None`), `drifter.check._match` (truthiness), `Frontend.model_viewer._is_code` (truthiness through `any`) and `GitHub_Connector.rules` (truthiness) keep calling `glob(pattern).match(path)`. Only the type hint at `GitHub_Connector/rules.py:22` changes, from `re.Pattern` to `Glob`, imported from `models.common` as `glob` already is. That import goes down the layers, from services to generators, so it is allowed by `dependency.md` and `.importlinter`. `rules.py` then has no use of `re` and drops `import re`. `models/common.py` drops `import re` too.

The second guard. `"maxLength": 256` goes on each `include` and `exclude` item in `scope.schema.json` and on `pattern` in `ownership.schema.json`. `drifter.check._schema_rule` already validates every committed model file, and the ownership.json at the base, and raises `INVALID_MODELS` (`Source/drifter/check.py:366`, `:392`, `:438`, `:465`, `:569-577`). So a longer pattern is a no-verdict answer through an existing code, with no contract change. The guard does not reach `/models/view` (`Source/drifter/check.py:165-169`: the console's page reads a scope nothing has validated) or `mapping-v1.1.yaml` (our own file, not a model file). Those rely on the matcher alone, which is the fix.

Changes per model:

- `dependency.md`: the public names of `models.common` (`:93`) gain `Glob`. No import edge is added or removed.
- `behavior.md`: the "No verdict" row (`:80`) names the new way in: a pattern over 256 characters in `scope.json` or `ownership.json`.
- `models-folder.md`: the `scope.json` and `ownership.json` classes (`:19`, `:49`) say a pattern is at most 256 characters.
- `data-flow.md`: unchanged. `read_sources` already "reads and validates the 4 files in /models" (`:31`), and the length rule is part of that validation.
- `model-seam.md`: unchanged. The seam names the schemas, not their contents.

Tests, all new:

- `tests/common/test_glob_equivalence.py`, the side-by-side test. It holds a verbatim copy of today's regex `glob` as its oracle, so it can keep running after the old code is deleted, and it lives outside `Source/`, so the regex-list test never sees it. It generates thousands of pattern and path pairs from a fixed seed, over an alphabet that holds every special token (`*`, `?`, `\`, `/`), a newline and two letters, and requires the same answer from both every time. Lengths stay short, so the oracle cannot backtrack for long. While the old `glob` still exists (Step 1), one more test checks that the copy builds the same regex text as the live code for every generated pattern. That proves the copy is faithful. Step 2 deletes that one test together with the code it compares against.
- `tests/common/test_glob_cost.py`, the timing test. Each case runs in a child process started with `subprocess.run(..., timeout=5)`. The child imports `models.common.glob`, matches, and prints `time.process_time()`. The parent asserts that the time is under 1 s. A `TimeoutExpired` is turned into a failure with a clear message. Case one is T31's worst case, whose exact inputs live only in this file. Case two is the ordinary case from the card's speed bullet: the default scope's patterns against a few thousand realistic paths.
- `tests/test_regex_list.py`, the regex-list test. It parses every `.py` file under `Source/` with `ast` and finds every name bound to the `re` module (`import re`, `import re as x`) and every name imported from it (`from re import ...`). It counts each call or attribute use as a use, except a type-only attribute (`Pattern`, `Match`). It fails on any use not on the reviewed list, keyed by file and pattern text, where each entry also gives one line on why it is safe. A use whose pattern is not a string literal is never on the list, so it always fails. Line numbers are pointers only. The list starts with the five uses outside `glob`.

## Premises, verified

| Premise | How verified | Holds? |
|---|---|---|
| `glob` builds a backtracking regex: `**/` becomes `(?:.*/)?`, `**` becomes `.*`, `*` becomes `[^/]*`, `?` becomes `[^/]`, and a backslash escapes the next character. A trailing backslash falls through to `re.escape`. It is compiled with `DOTALL`, anchored by `.match` and `\Z`, and cached by `lru_cache(maxsize=256)`. | `Source/models/common.py:66-93` | yes |
| `literal` escapes `\`, `*` and `?` with a backslash, and is unchanged by this Epic. | `Source/models/common.py:61-63` | yes |
| The callers test the answer with `is not None` or by truthiness only, and none uses `.pattern`, `.search`, `.fullmatch` or `match`'s `pos` arguments. | `Source/drifter/check.py:252`, `:342`; `Source/Frontend/model_viewer.py:705-706`; `Source/GitHub_Connector/rules.py:66`; `grep -rn "\.pattern\b\|fullmatch\|\.search(" Source` finds only `OwnershipRule.pattern`, a string | yes |
| `rules.py` uses `re` only for the type hint `re.Pattern`. | `Source/GitHub_Connector/rules.py:6`, `:22`; `grep -n "re\." Source/GitHub_Connector/rules.py` | yes |
| Outside `glob`, `Source/` has five uses of `re`: `REPOSITORY` and `SHA` (`GitHub_Connector/analysis.py:34-35`), `ANALYSIS_ID` (`GitHub_Connector/runs.py:14`), `TARGET_URL` (`Tester/api.py:22`) and the markdown escape `re.sub` (`drifter/report.py:228`). No file uses `from re import` or `import re as`. | `grep -rnE "^\s*(import re\b\|from re import\|import re as)\|\bre\.[a-zA-Z_]+" Source --include=*.py` | yes |
| `_schema_rule` validates all four model files at the head, the ownership.json at the base, and the scope in `generate_models` and `regenerate_models`, and raises `INVALID_MODELS`. | `Source/drifter/check.py:365-366`, `:388-395`, `:438`, `:465`, `:569-577`; `BASE_FILES = ("ownership.json",)` at `:83` | yes |
| `/models/view` matches a scope that no schema has checked. | `Source/drifter/check.py:165-169`; `Source/Frontend/model_viewer.py:699-707` | yes |
| Neither schema has a length limit today. | `Source/models/scope.schema.json`; `Source/models/ownership.schema.json:21` | yes |
| `mapping-v1.1.yaml`'s patterns are short: the longest pattern line is 30 characters. | `awk` over `docs/contract/mapping-v1.1.yaml` | yes |
| `propose_ownership` writes `literal(path)` as a rule's pattern, so a path whose escaped form is longer than 256 characters gives a proposed rule that the new schema refuses. | `Source/models/ownership_model.py:115` | yes; this is Open question 1 |
| `pytest` runs with `addopts = "-rfEs"`. | `pyproject.toml:31` | yes |
| CI runs Python 3.12.16. T31 was measured on 3.13.13. | `.github/workflows/ci.yml:25`; `docs/diagrams/threat-model.md`, T31's threat row | yes; the timing test must hold on both |
| The two golden files are `docs/contract/golden-outputs.json` and `docs/contract/model-golden-outputs.json`, and `docs/contract/` is out of this Epic's reach. | `git ls-files \| grep -i golden` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | Determinism: the same inputs give byte-identical models and answers. The matcher gives the same answer as the old one on every pair, so the goldens do not move. | `python -m pytest -q -p no:cacheprovider tests/connector/test_golden.py tests/connector/test_model_golden.py tests/common/test_glob_equivalence.py`, and `git diff --stat $(git merge-base origin/main HEAD) HEAD -- docs/contract/` prints nothing |
| INV-3 | Module boundaries: `rules.py`'s new import of `Glob` comes from `models.common`, which it already imports. | `PYTHONPATH=Source lint-imports` |
| INV-4 (proposed, the human's call, row E19-a in `docs/decisions/OPEN-DECISIONS.md`) | Outside input never reaches a backtracking regex. | DEFERRED: `tests/common/test_glob_cost.py` and `tests/test_regex_list.py`, once the row is ruled |
