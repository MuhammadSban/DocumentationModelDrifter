# E21: scope.json is judged from the base: stricter volatility, wider scope, base verbosity

Status: draft · Owner: Kaan

W-row: W0-7 in `docs/state/WORK-ITEMS.md` · Branch: `E21-scope-judged-from-base`

## Goal

Close gap G4 for `scope.json` in the same push, as ruling W0-7 rules it per key (D8.2 = a, D8.3 = b, amended by E21-a), so the tagged release (4.3) and the reusable workflow (4.2) can follow. When this Epic closes, `drifter.check` reads `scope.json` at the base as it reads `ownership.json`, and a broken base copy gives no verdict (E21-b). `drifter check`'s `within_tolerance` uses the stricter volatility of base and head. A file in scope at the base or at the head is checked. A push that lowers `verbosity` is judged at the base's level against the base's committed structural model, so it is red only when the model at that level changes (E21-a). A push that only raises volatility, or only lowers verbosity, still exits 0. This is Phase 6 build order steps 8.6 and 8.4, built by Kaan (decided 2026-12-08).

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/data-flow.md` changes (scope.json at the base reaches the scope pick, the generators and within_tolerance); `docs/diagrams/dependency.md` reads (no import changes); `docs/diagrams/models-folder.md` reads (the verbosity ladder); `docs/diagrams/behavior.md` reads.
- Rulings: W0-7 (D8.2 = a, D8.3 = b), E21-a (amends D8.3 = b), E21-b, OWN-1, OWN-2, VOL-1, VOL-2, E02-c.
- Invariants: INV-2 changes (its Check column: the scope.json half is built; the grade stays DEFERRED, since the two-push case still rests on S4); INV-1 reads (no golden may move).

## Steps

One commit per step, made after the step's check passes.

### Step 1/5: Read scope.json at the base

- Files: `Source/drifter/check.py` (`BASE_FILES` gains `scope.json`; a base copy is validated with `_scope_rule` too, and a broken one raises `INVALID_MODELS` naming the base, E21-b), `tests/drifter/test_cli.py` (new tests `test_a_broken_scope_json_at_the_base_is_invalid_models_naming_the_base`, for text that is not JSON and for a volatility of 7, and `test_a_base_without_scope_json_judges_with_the_heads_scope`, a guard green before and after).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "scope_json_at_the_base or base_without_scope_json"` → 2 passed
- Trailer: `Step: 1/5`

### Step 2/5: Judge within_tolerance with the stricter volatility

- Files: `Source/drifter/check.py` (`within_tolerance` takes the smaller of `tolerance_of` at the base and at the head), `tests/drifter/test_cli.py` (new tests: `test_raising_volatility_in_the_same_push_as_the_drift_is_red`, two commits, the first sets `"volatility": 4` only, the second adds five functions, `--base` before both, exit 1 and `within_tolerance` false, seen failing first; `test_a_commit_that_only_raises_volatility_exits_0`, a guard green before and after).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "raising_volatility_in_the_same_push or only_raises_volatility"` → 2 passed
- Trailer: `Step: 2/5`

### Step 3/5: Check every file in scope at the base or at the head

- Files: `Source/drifter/check.py` (`read_sources` reads `in_scope` under the base's scope and under the head's, and checks their union), `tests/drifter/test_cli.py` (new test `test_excluding_a_folder_in_the_same_push_as_drift_there_is_red`: commit 1 adds the folder to `exclude` and runs `drifter update`, commit 2 adds a function there, `--base` before both, exit 1, seen failing first).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "excluding_a_folder_in_the_same_push"` → 1 passed
- Trailer: `Step: 3/5`

### Step 4/5: Judge a level drop at the base's level

- Files: `Source/drifter/check.py` (when the head's `verbosity` is below the base's, `model_differences` regenerates the head's code at the base's level and compares it with `structural.json` at the base, read only in that case), `Source/drifter/cli.py` (the help text of `update --verbosity` says to lower the level in its own pull request), `tests/drifter/test_cli.py` (new tests: `test_adding_a_function_and_lowering_the_level_in_one_commit_is_red`, structural exactly one ADDED for the function, exit 1, seen failing first; `test_lowering_the_level_alone_exits_0`, a guard green before and after; `test_lowering_the_level_with_a_body_only_change_exits_0`, E21-a).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "lowering_the_level"` → 3 passed
- Trailer: `Step: 4/5`

### Step 5/5: Make the docs say what the check now does

- Files: `docs/base/specifications.md` (the Scope paragraph, about lines 304-330: which commit's `scope.json` judges a range, per key, and what a broken base copy gives), `docs/diagrams/data-flow.md` (scope.json at the base reaches the scope pick, the structural generator and within_tolerance), `docs/invariants/INVARIANTS.md` (INV-2's Check column: "Still open for `scope.json`: steps 8.4 and 8.6" becomes the tests of steps 1 to 4; the grade stays DEFERRED; needs the human's approval), `docs/state/WORK-ITEMS.md` (the W0-7 row: steps 8.6 and 8.4 built, staged without the human's own uncommitted edit).
- Check: `git grep -n "Still open for .scope.json.: steps 8.4 and 8.6" -- docs/invariants/INVARIANTS.md` → prints nothing
- Trailer: `Step: 5/5`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → shows `docs/base/specifications.md`, whose Scope paragraph says the base's `scope.json` judges per key
3. No open row for this Epic: `git grep -n "E21" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The new tests pass: `python -m pytest -q tests/drifter/test_cli.py -k "scope_json_at_the_base or base_without_scope_json or raising_volatility_in_the_same_push or only_raises_volatility or excluding_a_folder_in_the_same_push or lowering_the_level"` → 8 passed
6. No golden moves: `python -m pytest -q tests/connector/test_golden.py tests/connector/test_model_golden.py tests/tester/test_pod_suite_in_process.py` → all passed, none skipped
7. The contract is untouched: `git diff --stat main...HEAD -- docs/contract/` → prints nothing
8. INV-2 names the built half: `git grep -n "Still open for .scope.json.: steps 8.4 and 8.6" -- docs/invariants/INVARIANTS.md` → prints nothing
9. Lint and imports: `ruff check` → `All checks passed!`; `PYTHONPATH=Source lint-imports` → every contract kept
10. The whole suite: `python -m pytest -q` → 0 failed, apart from `tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line` on Windows only (the open CLI-1 gap, failing on `main` too)

## Open questions

- Q1. Under the union rule of step 3, a push that only narrows `include` or widens `exclude` and runs `drifter update` exits 1: the dropped files are still in scope at the base, so the fresh model has elements the head's committed model lacks. W0-7 gives no re-baseline exception for these keys, as E21-a gives one for verbosity. Does W0-7 as written settle this (narrowing then needs one red run, or the advisory input of 4.2), or is it a new call?
- Q2. The models page (`Source/GitHub_Connector/api.py:208-212`, `Source/Frontend/model_drift.py:59`) reads the head's verbosity and volatility for its chip. Does it follow the base's values, or does the page say it previews the head's?
- Q3. The hosted `/analyze` shares `read_sources`, so step 3's union changes its lists, and so its `aligned`, for a range that changes `scope.json`; steps 2 and 4 change only `drifter check` (within_tolerance) or the structural list. Does any contract line, golden or pod test pin today's head-only scope?

## Review

Not reviewed yet: the design reviewer writes RATIFY or REVISE here.
