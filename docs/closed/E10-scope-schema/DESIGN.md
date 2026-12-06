# Give scope.json a schema

Epic: `docs/epics/E10-scope-schema/EPIC.md`

## Intended structure

`_schema_rule(name, model)` in `Source/drifter/check.py` is the one shape check for every `/models` file. It loads `NAME.schema.json` from the `models` package. After this Epic all four files have a schema: `scope.schema.json` joins the three that exist. The core owns `scope.json` (`model-seam.md`, core row), so the core writes its schema, and the schema sits beside the other three so that `_schema_rule` and the wheel's `*.schema.json` glob (`pyproject.toml`) find it with no new code.

`scope.schema.json` checks shape only. The top level is an object, and `include` and `exclude`, when given, are arrays of strings. It allows unknown keys and asks for no `schema_version` (SCOPE-1). It does not list the levels: JSON Schema accepts 3.0 where it says integer 3, and `_allowed` refuses a float, so the levels stay in `PARAMETERS`. `_scope_rule` keeps only the loop over `PARAMETERS`.

The three callers of `_scope_rule` run the schema first:
- `read_sources` already runs `_schema_rule` on all four files before its other rules.
- `generate_models` (`drifter init` with a committed scope, and `/system/generate`) and `regenerate_models` (`drifter update`) each gain one `_schema_rule("scope.json", scope)` call before `_scope_rule`.

`_ownership_rule` is deleted. `ownership.schema.json` already runs before it in `read_sources` and refuses a superset of what it refuses.

A missing schema file is no longer skipped. Reading it raises `FileNotFoundError`, a plain exception, because a schema missing from the wheel is a packaging fault and not the repository's: the four `DriftError` codes blame the repository's files. The hosted service answers it with 500 `ANALYSIS_FAILED` through its catch-all handler, `_crash` in `GitHub_Connector/api.py`. The CLI catches only `DriftError`, so the exception propagates as any unexpected error does.

Models that change:
- `models-folder.md`: scope.json's line names the schema.
- `model-seam.md`: the core row names `scope.schema.json`.
- `data-flow.md`: the validation row, plus `init` and `update` validating the committed scope.
- `behavior.md`: a new cause for 500 `ANALYSIS_FAILED`.

`dependency.md` does not change: no import is added or removed.

`Frontend/model_loader.py` keeps its own checks until build order step 2.2. Its `_level` comment still points at `_scope_rule`, which stays.

## Premises, verified

| Premise | How verified | Holds? |
|---|---|---|
| `_schema_rule` skips a model whose schema file is missing | `Source/drifter/check.py`, `_schema_rule`: `if not schema.is_file(): return` | yes |
| `read_sources` runs `_schema_rule` on all four files before `_scope_rule` and `_ownership_rule` | `Source/drifter/check.py`, `read_sources` | yes |
| `generate_models` and `regenerate_models` call `_scope_rule` with no schema check | `Source/drifter/check.py`, both functions | yes |
| `_allowed` refuses a float level such as 3.0 | `Source/drifter/check.py`, `_allowed`: `isinstance(value, type(allowed[0]))` | yes |
| `ownership.schema.json` refuses everything `_ownership_rule` refuses: it requires an object with `rules` as an array of objects, each with a string `pattern` and an array of string `owners` | `Source/models/ownership.schema.json` | yes |
| `DEFAULT_SCOPE` has no `schema_version`, so the schema must not ask for one | `Source/drifter/check.py:35` | yes |
| The wheel ships every `*.schema.json` in `models` | `pyproject.toml`, `[tool.setuptools.package-data] models = ["*.schema.json"]` | yes |
| An exception that is not an `AnalysisError` becomes 500 `ANALYSIS_FAILED` on the hosted service | `Source/GitHub_Connector/api.py`, `_crash` | yes |
| The CLI turns only a `DriftError` into exit 2 | `Source/drifter/cli.py`, `main`: `except DriftError` | yes |
| The only direct test of `_scope_rule` is in `test_every_declared_parameter_is_read_validated_and_defaulted` | `git grep -n "_scope_rule" -- tests` → `tests/drifter/test_cli.py:783` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give byte-identical models and answers; the published goldens do not move. | `python -m pytest tests/connector/test_model_golden.py -q -rs` → passed, 0 skipped; `git diff --stat 87e34eb HEAD -- docs/contract` → empty |
| INV-2 | A commit that changes a file its author does not own is a violation, and no author can change the ownership or scope rules to pass their own change (`INVARIANTS.md:17`). This Epic leaves it as it is: it changes how the shape of `/models` is checked, not which commits are judged or against which rules, and the self-grant gap stays where W0-7 puts it, steps 3.2, 3.3, 8.4 and 8.6. | `python -m pytest tests/drifter tests/ownership -q` → all pass |
| E10-1 | A scope.json that passes today still passes, unknown keys included, and every malformed scope.json or ownership.json still gives INVALID_MODELS. | `python -m pytest tests/drifter/test_cli.py -q -k "bad_model_file or scope or level or volatility"` → all pass |
| INV-3 | Module boundaries unchanged. | `PYTHONPATH=Source lint-imports` → contracts kept |
