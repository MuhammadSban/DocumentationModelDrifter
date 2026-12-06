# E10: Give scope.json a schema

Status: ratified · Owner: Claude (Opus 5.5)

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
- `test_a_scope_level_of_3_0_is_invalid_models`: a verbosity of 3.0 gives INVALID_MODELS;
- `test_an_unknown_scope_key_is_accepted`: an unknown key is accepted;
- `test_init_on_a_scope_whose_include_is_not_a_list_is_invalid_models` and `test_update_on_a_scope_whose_include_is_not_a_list_is_invalid_models`: `drifter init --force` and `drifter update` on a committed scope.json whose `include` is not a list end with INVALID_MODELS and exit 2.

- Files: `Source/models/scope.schema.json` (new), `Source/drifter/check.py`, `tests/drifter/test_cli.py`
- Check: `python -m pytest tests/drifter/test_cli.py -q` → all pass, none skipped
- Trailer: `Step: 1/4`

### Step 2/4: Delete _ownership_rule

`ownership.schema.json` runs first in `read_sources` and refuses everything `_ownership_rule` refuses: a non-object, rules that are not a list, a rule without a string pattern and a list of string owners. The existing `ownership-*` cases of `test_a_bad_model_file_is_invalid_models_naming_it` keep holding through the schema.

Its stale comment goes with it: `tests/drifter/test_cli.py`'s OWNED fixture says it "passes the hand-written ownership rule".

- Files: `Source/drifter/check.py`, `tests/drifter/test_cli.py` (comment only)
- Check: `python -m pytest tests/drifter/test_cli.py -q -k "bad_model_file or ownership" && git grep -nw "_ownership_rule\|passes the hand-written ownership rule" -- Source tests` → all pass, and the grep prints nothing
- Trailer: `Step: 2/4`

### Step 3/4: Make a missing schema file an error

Delete the two lines in `_schema_rule` that skip a missing schema, so reading the file raises `FileNotFoundError`, a plain exception and not a `DriftError`. A new test runs `read_sources` with the `models` package's resources pointed at a copy that lacks one schema file: `test_a_missing_schema_file_is_an_error_not_invalid_models`.

- Files: `Source/drifter/check.py`, `tests/drifter/test_cli.py`
- Check: `python -m pytest tests/drifter/test_cli.py -q -k missing_schema` → 1 passed
- Trailer: `Step: 3/4`

### Step 4/4: Bring the docs and models in line (R2, R6)

- `docs/diagrams/models-folder.md:5`: the shared layout's `schema_version` is narrowed to the three models that have one (SCOPE-1).
- `docs/diagrams/models-folder.md:20`: names `scope.schema.json`, which checks shape only, with the levels in `PARAMETERS`.
- `docs/base/specifications.md`: at :298 the `schema_version` bullet is narrowed to the three models that have one (SCOPE-1); at :772-773 the settled list names all four schemas.
- `docs/diagrams/model-seam.md`: the core row names `scope.schema.json`.
- The comment of `_schema_rule`: no longer speaks of a model whose owner has written no schema.
- `docs/diagrams/data-flow.md`: `read_sources`'s row, and the `init` and `update` validation.
- `docs/diagrams/behavior.md`: the 500 `ANALYSIS_FAILED` row and the `Checking drift` edge.
- The W3-1 row of `docs/state/WORK-ITEMS.md`, in full: it says build order step 1.1, not 1.2. Its Item says `_scope_rule` shrinks to the level loop and `_ownership_rule` is deleted, rather than both being deleted, and it drops "The model loader trusts validated input". Its Touches drops `Frontend/model_loader.py`, which keeps its own checks until 2.2. Its Done when says `_ownership_rule` is gone and `_scope_rule` holds only the level loop.

- Files: `docs/diagrams/models-folder.md`, `docs/base/specifications.md`, `docs/diagrams/model-seam.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/behavior.md`, `docs/state/WORK-ITEMS.md`, `Source/drifter/check.py` (comment only)
- Check: `git grep -n "W3-1 adds it\|no schema yet\|written no schema\|shares one layout: a .schema_version\|E (build order step 1.2)\|the two hand-written rules are gone\|The model loader trusts validated input\|A schema_version field; a schema change bumps\|JSON Schemas of structural, behavioral and ownership" -- docs/diagrams docs/base docs/state Source` → prints nothing
- Trailer: `Step: 4/4`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat 87e34eb...HEAD -- docs/base/specifications.md` (87e34eb is this Epic's base; the local `main` is behind it) → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E10" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. `_ownership_rule` is gone: `git grep -nw "_ownership_rule" -- Source tests` → prints nothing
6. `_scope_rule` holds only the level loop: `git grep -n -A10 "def _scope_rule" -- Source/drifter/check.py` → the body is a comment and the `for key, (_, allowed) in PARAMETERS.items()` loop, with no `isinstance(scope, dict)` and no `include` or `exclude`
7. The direct test of `_scope_rule` is replaced: `git grep -nw "_scope_rule" -- tests` → prints nothing
8. The new tests pass through `read_sources` and the CLI: `python -m pytest tests/drifter/test_cli.py -q -k "scope_level_of_3_0 or unknown_scope_key or init_on_a_scope or update_on_a_scope or missing_schema"` → 5 passed
9. pytest is green: `python -m pytest -q` → 0 failed (`tests/connector/test_golden.py` may skip only when the fixture repository cannot be reached)
10. The goldens are byte-identical, and their test runs: `python -m pytest tests/connector/test_model_golden.py -q -rs` → all passed, 0 skipped; and `git diff --stat 87e34eb HEAD -- docs/contract` → prints nothing
11. scope.schema.json has no `schema_version` (SCOPE-1): `git grep -n "schema_version" -- Source/models/scope.schema.json` → prints nothing
12. The wheel ships all four schemas: `python -m pip wheel . --no-deps --no-build-isolation -q -w "$TEMP/e10-wheel" && python -m zipfile -l "$TEMP"/e10-wheel/drifter-*.whl | grep -c "models/.*schema.json"` → `4`

## Open questions

none: the card's open points were ruled before this draft (SCOPE-1, REF-3), and the card itself settles the rest (shape only, unknown keys allowed, a plain exception for a missing schema).

## Review

RATIFY · design-reviewer at 48f9775 · 2026-12-05

- The f8f6d56 finding is answered on disk. Step 2's check and Done 5 now use `-w`, and run today they print only `check.py:313`, `check.py:504` and `test_cli.py:250`, the three lines the Epic removes. `test_javascript_analysis.py:108` no longer matches. Done 7's `git grep -nw "_scope_rule" -- tests` prints only `test_cli.py:783`, the direct test Step 1 replaces. (EPIC.md, Step 2 check, Done 5 and Done 7)
- Each premise holds, re-checked at 48f9775:
  - `_schema_rule` skips a missing schema (`check.py:476-477`).
  - `read_sources` runs the four schemas before `_scope_rule` and `_ownership_rule` (`check.py:308-313`).
  - `generate_models` (`:356`) and `regenerate_models` (`:380`) call `_scope_rule` with no schema.
  - `_allowed` refuses a float (`:162-164`).
  - `ownership.schema.json` requires an object, `rules` as an array, and each rule with a string `pattern` and string `owners`, so it refuses a superset of `_ownership_rule` (`:504-515`).
  - The package-data glob ships `*.schema.json` (`pyproject.toml:21-22`).
  - A `FileNotFoundError` reaches `_crash` (`api.py:77-82`). `analysis.py`'s only `except OSError` wraps `runs.save` (`:142`), and `_drift` and `generate` catch only `DriftError` (`:157`, `:169`).
  - The CLI catches only `DriftError` (`cli.py:65`).
- Every check and Done line that can run before the build ran:
  - `test_cli.py` gives 98 passed. Step 2's `-k` gives 23 passed.
  - Step 3's and Done 8's `-k` select 0 today, so no new test name collides with an existing one.
  - Step 4's grep matches each line that the step names: `check.py:474`, `specifications.md:298` and `:772`, `models-folder.md:5` and `:20`, and `WORK-ITEMS.md:197`.
  - Done 3 and Done 11 print nothing. Done 2 and Done 10's contract diff are empty.
  - `test_model_golden.py` gives 32 passed and 0 skipped. E10-1's `-k` gives 57 passed. `tests/drifter tests/ownership` gives 123 passed. `lint-imports` keeps 5 contracts with 0 broken.
  - Done 12 prints 3 today, and 4 is expected once the schema is added.
  - Done 1 runs and prints nothing, because no CI run exists yet for this commit.
- Nothing contradicts SCOPE-1, REF-3, OWN-1, W0-7 or `INVARIANTS.md:17`. The INV-2 row quotes the invariant as written. DESIGN.md exists, because the Epic changes four models.
- The filled-copy check prints nothing for EPIC.md or DESIGN.md.
- Open questions: none is open. SCOPE-1 and REF-3 rule the card's open points, and the step card settles the rest.
- Not blocking: Done 11 also prints nothing before `scope.schema.json` exists. Done 12's count of 4 is what proves the file is there.

Earlier run:

REVISE · design-reviewer at f8f6d56 · 2026-12-05

- Step 2's check and Done 5 must use a pattern that cannot match another name. Today `git grep -n "_ownership_rule" -- Source tests` also prints `tests/connector/test_javascript_analysis.py:108`, `test_javascript_changes_are_judged_by_existing_ownership_rules`, which contains `_ownership_rule` and stays. Neither line can ever print nothing, so Step 2 can never pass and Done 5 can never hold. Add `-w`: `git grep -nw "_ownership_rule\|passes the hand-written ownership rule" -- Source tests` in Step 2 and `git grep -nw "_ownership_rule" -- Source tests` in Done 5. Run today, `-w` prints only `check.py:313`, `check.py:504` and `test_cli.py:250`, the three lines the Epic removes. (`tests/connector/test_javascript_analysis.py:108`; EPIC.md, Step 2 check and Done 5)
- Both findings of the c0212c2 run are answered on disk:
  - Step 4's check has an alternative for each line the step names, and each matches today: `W3-1 adds it` (`models-folder.md:20`), `written no schema` (`check.py:474`), `shares one layout: a .schema_version` (`models-folder.md:5`), `E (build order step 1.2)`, `the two hand-written rules are gone` and `The model loader trusts validated input` (`WORK-ITEMS.md:197`), `A schema_version field; a schema change bumps` (`specifications.md:298`) and `JSON Schemas of structural, behavioral and ownership` (`specifications.md:772`).
  - Step 2 now names `tests/drifter/test_cli.py` and its check covers `passes the hand-written ownership rule` (`test_cli.py:250`) over `Source tests` only.
- Holds, re-checked at f8f6d56: `_schema_rule` skips a missing schema (`check.py:476-477`); `read_sources` runs the schemas before `_scope_rule` and `_ownership_rule` (`check.py:308-313`); `generate_models` (`:356`) and `regenerate_models` (`:380`) call `_scope_rule` with no schema; `_allowed` refuses a float (`:162-164`); `_ownership_rule` (`:504-515`); the only direct test of `_scope_rule` (`test_cli.py:783`); `test_cli.py` gives 98 passed; Done 8's `-k` selects 0 today, so no new name collides; `git grep -n "E10" -- docs/decisions/OPEN-DECISIONS.md` prints nothing. Nothing contradicts SCOPE-1, REF-3, OWN-1 or `INVARIANTS.md:17`. DESIGN.md exists, as the Epic changes four models.
- The filled-copy check prints nothing for EPIC.md or DESIGN.md once the c0212c2 text below reads `models/NAME`.
- Open questions: none is open. SCOPE-1 and REF-3 rule the card's open points, and the card settles the rest.

Earlier run:

REVISE · design-reviewer at c0212c2 · 2026-12-05

- Step 4's check must catch each line the step says it fixes. Today the alternative `build order step 1.2): add .scope.schema` matches nothing. The row reads `**E (build order step 1.2)**: add`, with `**` between `)` and `:`, so `git grep -n "build order step 1.2): add .scope.schema" -- docs/state` prints nothing already. The check would pass with "step 1.2" left in the row. Replace that alternative with one that matches today, such as `E (build order step 1.2)`. Also add alternatives for the other lines that the step names and the check does not cover. Each must match today and print nothing once fixed: `The model loader trusts validated input` (`WORK-ITEMS.md:197`); `A schema_version field; a schema change bumps` (`specifications.md:298`, RULED/SCOPE-1); and `JSON Schemas of structural, behavioral and ownership` (`specifications.md:772`; do not use the bare `all three exist`, which also matches the closed W0-4 row at `WORK-ITEMS.md:101`). (EPIC.md, Step 4 check)
- Step 2 must also fix the comment at `tests/drifter/test_cli.py:250`, "passes the hand-written ownership rule", which goes stale when `_ownership_rule` is deleted. Add `tests/drifter/test_cli.py` to Step 2's Files, and add `passes the hand-written ownership rule` to a check that runs over `tests` only. The bare `hand-written ownership rule` also matches `specifications.md:285`, which means something else and stays. (`tests/drifter/test_cli.py:250`)
- All five findings of the earlier run are answered on disk:
  - Step 4 rewrites the whole W3-1 row.
  - Step 4 now covers `models-folder.md:5`, and its check matches it.
  - Done 2 diffs from `87e34eb...HEAD`.
  - The INV-2 row quotes `INVARIANTS.md:17`, and the old property is now E10-1.
  - Steps 1 and 3 name the five tests that Done 8 selects. Today Done 8's `-k` selects 0 of 98, so none of the new names collides with an existing test.
- Holds, re-checked at c0212c2:
  - `_schema_rule` skips a missing schema (`check.py:476-477`).
  - `read_sources` runs the schemas before the two rules (`check.py:308-313`).
  - Neither `generate_models` (`:356`) nor `regenerate_models` (`:380`) runs a schema.
  - `_allowed` refuses a float (`:162-164`).
  - `ownership.schema.json` is a superset of `_ownership_rule` (`check.py:504-515`).
  - `DEFAULT_SCOPE` (`:35`).
  - The package-data glob (`pyproject.toml:21-22`).
  - `_crash` (`api.py:77-82`).
  - `init` and `update` both sit inside `except DriftError` (`cli.py:57-67`).
  - The only direct test is at `test_cli.py:783`.
  - Today's messages stay compatible: `test_a_bad_model_file_is_invalid_models_naming_it` asserts only the code and `models/NAME` (`test_cli.py:288-292`), and the schema message keeps both. No contract text quotes the old messages (`git grep "list of patterns\|not a JSON object" -- docs/contract`).
  - The baselines run green: `test_cli.py` gives 98 passed; Step 2's `-k` gives 23 passed; E10-1's `-k` gives 57 passed; `tests/drifter tests/ownership` gives 123 passed; `test_model_golden.py` gives 32 passed and 0 skipped; `lint-imports` gives 5 kept, 0 broken; and Done 12 prints 3 today.
  - The filled-copy check prints nothing for EPIC.md or DESIGN.md.
- Open questions: none is open. SCOPE-1 and REF-3 rule the card's open points, and the card settles the rest.

Earlier run:

REVISE · design-reviewer at 40bbae3 · 2026-12-05

- Step 4 must bring the whole W3-1 row in line, not only its Touches. The row still says "build order step 1.2", "delete the hand-written `_scope_rule` and `_ownership_rule` checks", "The model loader trusts validated input" and, as Done, "the two hand-written rules are gone". The Epic keeps `_scope_rule`'s level loop and leaves the loader alone, so the lower doc must be fixed in the same change (CLAUDE.md, authority order). (`docs/state/WORK-ITEMS.md:197`)
- Step 4 must also narrow `docs/diagrams/models-folder.md:5`, "Every model file shares one layout: a `schema_version`". That is the same claim SCOPE-1 narrows at `specifications.md:298`, and it sits in a level-6 model that the Epic already edits. Extend Step 4's check so that it catches this line. (RULED/SCOPE-1; `docs/diagrams/models-folder.md:5`)
- Done 2 must diff from the base, `87e34eb...HEAD`, not from `main...HEAD`. The local `main` and `origin/main` (0407ac8) are both behind 87e34eb, so `git diff --stat main...87e34eb -- docs/base/specifications.md` already shows 44 changed lines from 896d40f and 87e34eb before E10 does anything. As written, the line cannot show which spec lines this Epic changed. (EPIC.md, Done 2)
- DESIGN.md's INV-2 row must state INV-2 as `INVARIANTS.md:17` gives it ("no author can change the ownership or scope rules to pass their own change") and say why the Epic leaves it as it is. As drafted, the row paraphrases INV-2 into a different property ("a scope.json that passes today still passes ... every malformed file still gives INVALID_MODELS"). Keep that property, but as this Epic's own must-stay-true row, not under the INV-2 id. (`docs/invariants/INVARIANTS.md:17`; DESIGN.md, Must stay true)
- Steps 1 and 3 must give the new tests the names that Done 8 selects with `-k` (`scope_level_of_3_0`, `unknown_scope_key`, `init_on_a_scope`, `update_on_a_scope`, `missing_schema`). The steps do not name them today, so "5 passed" depends on names the builder may not choose. (EPIC.md, Steps 1 and 3; Done 8)
- Holds: every other premise and cited location was checked against the disk, and each holds:
  - `_schema_rule` skips a missing schema (`check.py:476-477`).
  - `read_sources` runs the schemas before `_scope_rule` and `_ownership_rule` (`check.py:308-313`).
  - `generate_models` and `regenerate_models` call `_scope_rule` with no schema check (`check.py:356`, `:380`).
  - `_allowed` refuses a float (`check.py:162-164`).
  - `ownership.schema.json` refuses everything `_ownership_rule` refuses.
  - `DEFAULT_SCOPE` (`check.py:35`).
  - The package-data glob (`pyproject.toml:21-22`).
  - `_crash` (`api.py:78-82`) and `except DriftError` (`cli.py:65`).
  - The one direct test (`test_cli.py:783`), `models-folder.md:20` and `specifications.md:298` and `:772-773`.
  - The baselines run green: `test_cli.py` gives 98 passed; `test_model_golden.py` gives 32 passed and 0 skipped; the Step 2 `-k` selects 23; `lint-imports` keeps 5 contracts; and the Done 12 wheel check runs and prints 3 today.
  - The filled-copy check prints nothing for EPIC.md or DESIGN.md.
- Open questions: none is open. The draft's "none" holds, because SCOPE-1 and REF-3 rule the card's open points and the card settles the rest.
