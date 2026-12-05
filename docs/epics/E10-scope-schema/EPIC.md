# E10: Give scope.json a schema

Status: draft · Owner: Claude (Opus 5.5)

W-row: W3-1 in `docs/state/WORK-ITEMS.md` · Branch: `E10-scope-schema`

## Goal

When this Epic closes, all four `/models` files have their shape checked the same way: `_schema_rule` against a `Source/models/NAME.schema.json`. The new `scope.schema.json` checks shape only: an object, and `include` and `exclude` given as lists of strings. Unknown keys stay allowed and there is no `schema_version` (SCOPE-1). The 1 to 4 levels stay in `PARAMETERS`, checked by the level loop that `_scope_rule` keeps. `_ownership_rule` is deleted, because `ownership.schema.json` already makes its checks and is stricter. A schema file missing from the installed package becomes a plain exception, not a silent skip and not a `DriftError`: the hosted service answers 500 `ANALYSIS_FAILED`, and the CLI ends as on any unexpected error. Build order step 1.1 (REF-3: before step 3.2) needs this because validating a file then takes one call, which is what step 3.2's base read of `ownership.json` runs (OWN-1). `drifter validate` (W3-8) builds on it too.

## Relies on

- Models: `docs/diagrams/models-folder.md` (changes: scope.json's schema line); `docs/diagrams/model-seam.md` (changes: the core row names `scope.schema.json`); `docs/diagrams/data-flow.md` (changes: `read_sources`'s validation row, and `init` and `update` now validate the committed scope against its schema); `docs/diagrams/behavior.md` (changes: a missing schema file is a new 500 `ANALYSIS_FAILED` cause); `docs/diagrams/dependency.md` (reads: no import changes).
- Rulings: SCOPE-1 (no `schema_version` in scope.json or its schema), REF-3 (this step lands before step 3.2), OWN-1 (reads: why step 3.2 needs one schema call per file).
- Invariants: INV-1 (reads: the goldens stay byte-identical), INV-2 (reads: no change to how ownership or scope rules are judged).

## Steps

One commit per step, made after the step's check passes.

### Step 1/4: Check scope.json's shape with scope.schema.json

Add `Source/models/scope.schema.json`, with shape only and no `schema_version`. `_scope_rule` keeps only the `PARAMETERS` level loop. `generate_models` and `regenerate_models` call `_schema_rule("scope.json", …)` before `_scope_rule`. `read_sources` already runs `_schema_rule` on every file. The direct test of `_scope_rule` in `test_every_declared_parameter_is_read_validated_and_defaulted` is replaced by tests through `read_sources` and the CLI:
- a verbosity of 3.0 gives INVALID_MODELS;
- an unknown key is accepted;
- `drifter init --force` and `drifter update` on a committed scope.json whose `include` is not a list end with INVALID_MODELS and exit 2.

- Files: `Source/models/scope.schema.json` (new), `Source/drifter/check.py`, `tests/drifter/test_cli.py`
- Check: `python -m pytest tests/drifter/test_cli.py -q` → all pass, none skipped
- Trailer: `Step: 1/4`

### Step 2/4: Delete _ownership_rule

`ownership.schema.json` runs first in `read_sources` and refuses everything `_ownership_rule` refuses: a non-object, rules that are not a list, a rule without a string pattern and a list of string owners. The existing `ownership-*` cases of `test_a_bad_model_file_is_invalid_models_naming_it` keep holding through the schema.

- Files: `Source/drifter/check.py`
- Check: `python -m pytest tests/drifter/test_cli.py -q -k "bad_model_file or ownership"` → all pass
- Trailer: `Step: 2/4`

### Step 3/4: Make a missing schema file an error

Delete the two lines in `_schema_rule` that skip a missing schema, so reading the file raises `FileNotFoundError`, a plain exception and not a `DriftError`. A new test runs `read_sources` with the `models` package's resources pointed at a copy that lacks one schema file.

- Files: `Source/drifter/check.py`, `tests/drifter/test_cli.py`
- Check: `python -m pytest tests/drifter/test_cli.py -q -k missing_schema` → 1 passed
- Trailer: `Step: 3/4`

### Step 4/4: Bring the docs and models in line (R2, R6)

- `docs/diagrams/models-folder.md:20`: names `scope.schema.json`, which checks shape only, with the levels in `PARAMETERS`.
- `docs/base/specifications.md`: at :298 the `schema_version` bullet is narrowed to the three models that have one (SCOPE-1); at :772-773 the settled list names all four schemas.
- `docs/diagrams/model-seam.md`: the core row names `scope.schema.json`.
- The comment of `_schema_rule`: no longer speaks of a model whose owner has written no schema.
- `docs/diagrams/data-flow.md`: `read_sources`'s row, and the `init` and `update` validation.
- `docs/diagrams/behavior.md`: the 500 `ANALYSIS_FAILED` row and the `Checking drift` edge.
- The W3-1 row of `docs/state/WORK-ITEMS.md`: its Touches drops `Frontend/model_loader.py`, which keeps its own checks until 2.2.

- Files: `docs/diagrams/models-folder.md`, `docs/base/specifications.md`, `docs/diagrams/model-seam.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/behavior.md`, `docs/state/WORK-ITEMS.md`, `Source/drifter/check.py` (comment only)
- Check: `git grep -n "W3-1 adds it\|no schema yet\|written no schema" -- docs/diagrams docs/base Source` → prints nothing
- Trailer: `Step: 4/4`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E10" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. `_ownership_rule` is gone: `git grep -n "_ownership_rule" -- Source tests` → prints nothing
6. `_scope_rule` holds only the level loop: `git grep -n -A10 "def _scope_rule" -- Source/drifter/check.py` → the body is a comment and the `for key, (_, allowed) in PARAMETERS.items()` loop, with no `isinstance(scope, dict)` and no `include` or `exclude`
7. The direct test of `_scope_rule` is replaced: `git grep -n "_scope_rule" -- tests` → prints nothing
8. The new tests pass through `read_sources` and the CLI: `python -m pytest tests/drifter/test_cli.py -q -k "scope_level_of_3_0 or unknown_scope_key or init_on_a_scope or update_on_a_scope or missing_schema"` → 5 passed
9. pytest is green: `python -m pytest -q` → 0 failed (`tests/connector/test_golden.py` may skip only when the fixture repository cannot be reached)
10. The goldens are byte-identical, and their test runs: `python -m pytest tests/connector/test_model_golden.py -q -rs` → all passed, 0 skipped; and `git diff --stat 87e34eb HEAD -- docs/contract` → prints nothing
11. scope.schema.json has no `schema_version` (SCOPE-1): `git grep -n "schema_version" -- Source/models/scope.schema.json` → prints nothing
12. The wheel ships all four schemas: `python -m pip wheel . --no-deps --no-build-isolation -q -w "$TEMP/e10-wheel" && python -m zipfile -l "$TEMP"/e10-wheel/drifter-*.whl | grep -c "models/.*schema.json"` → `4`

## Open questions

none: the card's open points were ruled before this draft (SCOPE-1, REF-3), and the card itself settles the rest (shape only, unknown keys allowed, a plain exception for a missing schema).

## Review

pending: the design reviewer writes its verdict here.
