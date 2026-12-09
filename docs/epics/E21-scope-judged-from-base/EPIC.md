# E21: scope.json is judged from the base: stricter volatility, wider scope, base verbosity

Status: draft · Owner: Kaan

W-row: W0-7 in `docs/state/WORK-ITEMS.md` · Branch: `E21-scope-judged-from-base`

## Goal

Close gap G4 for `scope.json` in the same push, as ruling W0-7 rules it per key (D8.2 = a, D8.3 = b, amended by E21-a and E21-c), so the reusable workflow (4.2) and the tagged release (4.3) can follow. When this Epic closes, `drifter.check` reads `scope.json` at the base as it reads `ownership.json`, and a broken base copy gives no verdict (E21-b). `drifter check`'s `within_tolerance` uses the stricter volatility of base and head. A file in scope at the base or at the head is checked. When a push lowers `verbosity`, the head's code is compared at the base's level with the base's committed structural model as well as at the head's level with the head's (E21-a, E21-c). A push that only raises volatility, or only lowers verbosity and regenerates, still exits 0. Both ways in share `drifter.check`, so `/system/analyze` changes too, but only for a range that changes `scope.json`: its lists, and with them `aligned`, may now name the drift a loosening hid; the contract, the goldens and the pod tests do not move (Q3). This is Phase 6 build order steps 8.6 and 8.4, built by Kaan (decided 2026-12-08).

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/data-flow.md` changes (scope.json and, for a level drop, structural.json at the base; the chip's tolerance line); `docs/diagrams/model-seam.md` changes (the chip's tolerance, and "the parameter is read from committed `/models` at the commit being judged"); `docs/diagrams/threat-model.md` changes (T03 says the check reads only the head's `scope.json`); `docs/diagrams/dependency.md` reads (no import changes); `docs/diagrams/models-folder.md` reads (the verbosity ladder); `docs/diagrams/behavior.md` reads.
- Rulings: W0-7 (D8.2 = a, D8.3 = b), E21-a (amends D8.3 = b), E21-b, E21-c, OWN-1, OWN-2, VOL-1, VOL-2, E02-c, ACT-3.
- Invariants: INV-2 changes (its Check column: the scope.json half is built, and its last sentence follows E21-a; the grade stays DEFERRED, since the two-push case still rests on S4); INV-1 reads (no golden may move).

## Steps

One commit per step, made after the step's check passes.

### Step 1/5: Read scope.json at the base

- Files: `Source/drifter/check.py` (`BASE_FILES` gains `scope.json`; a base copy is validated with `_scope_rule` too, and a broken one raises `INVALID_MODELS` naming the base, E21-b), `tests/drifter/test_cli.py` (two new tests: `test_a_broken_scope_json_at_the_base_is_invalid_models_naming_the_base`, one test looping over text that is not JSON and a volatility of 7, as `test_a_broken_ownership_json_at_the_base_is_invalid_models_naming_the_base` does; and `test_a_base_without_scope_json_judges_with_the_heads_scope`, a guard green before and after).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "scope_json_at_the_base or base_without_scope_json"` → 2 passed
- Trailer: `Step: 1/5`

### Step 2/5: Judge within_tolerance with the stricter volatility

- Files: `Source/drifter/check.py` (`within_tolerance` takes the smaller of `tolerance_of` at the base and at the head), `tests/drifter/test_cli.py` (new tests: `test_raising_volatility_in_the_same_push_as_the_drift_is_red`, two commits, the first sets `"volatility": 4` only, the second adds five functions, `--base` before both, exit 1 and `within_tolerance` false, seen failing first; `test_a_commit_that_only_raises_volatility_exits_0`, a guard green before and after).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "raising_volatility_in_the_same_push or only_raises_volatility"` → 2 passed
- Trailer: `Step: 2/5`

### Step 3/5: Check every file in scope at the base or at the head

- Files: `Source/drifter/check.py` (`read_sources` reads `in_scope` under the base's scope and under the head's, and checks their union), `tests/drifter/test_cli.py` (new test `test_excluding_a_folder_in_the_same_push_as_drift_there_is_red`: commit 1 adds the folder to `exclude` in `scope.json`, commit 2 runs `drifter update`, which regenerates with the now committed narrower scope, commit 3 adds a function in the folder; `--base` before all three exits 1, seen failing first, since today the head's scope hides the folder and the range exits 0).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "excluding_a_folder_in_the_same_push"` → 1 passed
- Trailer: `Step: 3/5`

### Step 4/5: Judge a level drop at the base's level as well as the head's

- Files: `Source/drifter/check.py` (when the head's `verbosity` is below the base's, `read_sources` also reads `structural.json` at the base, validated as the head's is: a base without it uses the head's copy, a broken one is `INVALID_MODELS` naming the base, as OWN-1 and E21-b; `model_differences` for structural then lists the differences of the head's code at the base's level against the base's model and at the head's level against the head's model, each element once, E21-a and E21-c), `Source/drifter/cli.py` (the help text of `update --verbosity` says to lower the level in its own pull request), `tests/drifter/test_cli.py` (four new tests: `test_adding_a_function_and_lowering_the_level_in_one_commit_is_red`, structural exactly one ADDED for the function, exit 1, seen failing first; `test_lowering_the_level_alone_exits_0`, a guard green before and after; `test_lowering_the_level_with_a_body_only_change_exits_0`, E21-a; `test_a_broken_structural_json_at_the_base_when_lowering_the_level_is_invalid_models`). `test_update_at_a_changed_level_redefines_the_baseline` (`test_cli.py:1456`) stays as it is and passes (E21-c).
- Check: `python -m pytest -q tests/drifter/test_cli.py -k "lowering_the_level or redefines_the_baseline"` → 5 passed
- Trailer: `Step: 4/5`

### Step 5/5: Make the docs say what the check now does

- Files: `docs/base/specifications.md` (the Scope paragraph, about lines 304-330: the phrase "scope.json at the base" and which commit's value judges a range, per key; what a broken base copy gives; a level drop compared at both levels), `docs/diagrams/data-flow.md` (the "ownership.json at the base" arrow also carries scope.json, and structural.json for a level drop; the chip's line on the tolerance), `docs/diagrams/model-seam.md` (the chip's tolerance line, and the line that the parameter is read only at the commit being judged), `docs/diagrams/threat-model.md` (row T03: what the check reads at the base now, and its stale line references), `Source/Frontend/model_drift.py` (comment only, at "the chip and `drifter check` can disagree about nothing": the chip previews one commit against the one before with that commit's own tolerance, while the check judges a range with the stricter of base and head), `docs/invariants/INVARIANTS.md` (INV-2's Check column: "Still open for `scope.json`: steps 8.4 and 8.6" becomes the tests of steps 1 to 4, and the last sentence follows E21-a and E21-c; the grade stays DEFERRED; needs the human's approval), `docs/state/WORK-ITEMS.md` (the W0-7 row: steps 8.6 and 8.4 built, staged without the human's own uncommitted edit).
- Check: `git grep -n "Still open for .scope.json.: steps 8.4 and 8.6" -- docs/invariants/INVARIANTS.md` → prints nothing
- Trailer: `Step: 5/5`

The chip itself is not changed (Q2): the models page keeps previewing each commit against the one before; step 5 makes the models and the comment say so instead of claiming the chip and the check always agree.

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git grep -n "scope.json at the base" -- docs/base/specifications.md` → at least one line, in the Scope paragraph
3. No open row for this Epic: `git grep -n "E21" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The new tests pass: `python -m pytest -q tests/drifter/test_cli.py -k "scope_json_at_the_base or base_without_scope_json or raising_volatility_in_the_same_push or only_raises_volatility or excluding_a_folder_in_the_same_push or lowering_the_level"` → 9 passed
6. No golden moves: `python -m pytest -q tests/connector/test_golden.py tests/connector/test_model_golden.py tests/tester/test_pod_suite_in_process.py` → all passed, none skipped
7. The contract is untouched: `git diff --stat main...HEAD -- docs/contract/` → prints nothing
8. INV-2 names the built half: `git grep -n "Still open for .scope.json.: steps 8.4 and 8.6" -- docs/invariants/INVARIANTS.md` → prints nothing
9. Lint and imports: `ruff check` → `All checks passed!`; `PYTHONPATH=Source lint-imports` → every contract kept
10. The whole suite: `python -m pytest -q` → 0 failed, apart from `tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line` on Windows only (the open CLI-1 gap, failing on `main` too)

## Open questions

- Q1. Under the union rule of step 3, a push that only narrows `include` or widens `exclude` and runs `drifter update` exits 1: the dropped files are still in scope at the base, so the fresh model has elements the head's committed model lacks. W0-7 gives no re-baseline exception for these keys, as E21-a gives one for verbosity. Does W0-7 as written settle this (narrowing then needs one red run, or the advisory input of 4.2), or is it a new call? **Settled: W0-7 settles it, red over the push's range, not permanently.** W0-7 rules `include` and `exclude` by the stricter value with no re-baseline exception; its only carve-out is verbosity (D8.3, now E21-a). The G4 row names exactly this case as the hole ("adds a noisy folder to `exclude` and runs `drifter update`", `docs/state/WORK-ITEMS.md:134`) and asks for the test "a non-owner narrows `scope.json` and runs `update` in one push" (`:149`). Probe of steps 2 to 4 in a scratch worktree: scope commit, then update commit, `--base` before both exits 1 with the dropped files ADDED; `drifter check` with the default base on the update commit exits 0, so the red lasts only while the range spans the narrowing. ACT-3 (advisory by default) covers 4.2. (RULED/W0-7; WORK-ITEMS.md:134, :149)
- Q2. The models page (`Source/GitHub_Connector/api.py:208-212`, `Source/Frontend/model_drift.py:59`) reads the head's verbosity and volatility for its chip. Does it follow the base's values, or does the page say it previews the head's? **Settled for volatility by the models: the chip uses the check's tolerance.** `docs/diagrams/data-flow.md:101` ("under the same tolerance as the check") and `docs/diagrams/model-seam.md:42` ("The models page's drift chip applies the same tolerance"), and `Source/Frontend/model_drift.py:73-74` ("the chip and `drifter check` can disagree about nothing"). So when no preview is given the chip takes the smaller tolerance of the base's and the head's `scope.json`, or the Epic rewrites those two model lines; it must do one of them in a step. Verbosity needs nothing: the chip compares a commit with the one before at one drawn level (`api.py:214-221`), and `snapshot` already reads each commit's own scope (`model_drift.py:49-57`). (data-flow.md:101; model-seam.md:42)
- Q3. The hosted `/analyze` shares `read_sources`, so step 3's union changes its lists, and so its `aligned`, for a range that changes `scope.json`; steps 2 and 4 change only `drifter check` (within_tolerance) or the structural list. Does any contract line, golden or pod test pin today's head-only scope? **Settled: no.** The contract names `scope.json` only for T-33's bytes (`docs/contract/pod-contract.md:118`, `:201`); in the built model fixture `models/scope.json` changes only at L0 (`git log -- models/scope.json` on the output of `scripts/model_fixture.py` lists only 9f79b3a), whose base L-pre has no `/models`, so the head's copy stands in (G1, E21-b); `Source/Tester/pod_tests.py` names no scope. With steps 2 to 4 prototyped, `tests/connector/test_golden.py`, `test_model_golden.py` and `tests/tester/test_pod_suite_in_process.py` all pass. Note that step 4 also changes `/analyze`'s structural list and `aligned` for a level-drop range (`model_differences` feeds `answer`, `check.py:106`), which VOL-1 allows. (pod-contract.md:118, :201; scripts/model_fixture.py)
- Q4 (added by the design reviewer). A push that lowers `verbosity` in `scope.json` without regenerating the models: is it green, as E21-a's "red only when the head's code, regenerated at the base's level, differs from the base's committed structural model" reads literally, or red, as `docs/base/specifications.md:326-327` ("Editing the scope without regenerating the models shows up as differences by itself") and `tests/drifter/test_cli.py:1456` (`drifted == 1`) say today? Step 4 as written gives green and breaks that test (probe below); comparing also the head's code at the head's level with the head's committed model keeps it red and still passes E21-a's three named cases. **Settled by the human: red (ruling E21-c, 2026-12-08).** Step 4 makes both comparisons; test 1456 and `specifications.md:326-327` stay as they are. (RULED/E21-c)

## Review

Not reviewed again yet: the revision answers every finding below; a new design reviewer writes RATIFY or REVISE here.

Earlier review:

REVISE · design-reviewer at fbcf600 · 2026-12-08

Method: every cited path and line read at `fbcf600`; steps 2 to 4 prototyped in a scratch worktree (`BASE_FILES` with `scope.json` and `structural.json`, `within_tolerance` on the smaller tolerance, `read_sources` on the union, `model_differences` at the base's level against the base's `structural.json` when the head's level is lower), then `python -m pytest -q` there: 681 passed, 6 skipped, 2 failed (`test_update_at_a_changed_level_redefines_the_baseline` and the known CLI-1 test). The filled-copy check prints nothing for both files. Every DESIGN.md premise holds (`check.py:83`, `:159-164`, `:204-212`, `:373`, `:377-397`, `:102-117`; `cli.py:46-48`; `test_cli.py:590`, `:610`, `:1424`).

- Step 4 as written breaks `tests/drifter/test_cli.py:1456` (`test_update_at_a_changed_level_redefines_the_baseline`, its first check asserts `drifted == 1`) and makes `docs/base/specifications.md:326-327` untrue: with the head's level below the base's, the head's committed `structural.json` is never compared, so a level lowered in `scope.json` without `drifter update` exits 0. Whether that is wanted is Q4, the human's call; once ruled, step 4 must say which comparison it makes and name test 1456 and the spec line as changed or kept (prototype run above; E21-a).
- Step 4 also stops checking the head's own structural model in a level-drop push, so a hand edit to `structural.json` (the L7 shape) in that push passes and turns up red on the next, innocent push. The design must state this as a limit or avoid it (the same answer as Q4 covers it) (`check.py:204-212`; `docs/contract/pod-contract.md` row L7).
- Step 4 must say what a missing or broken `structural.json` at the base gives; by OWN-1 and E21-b, never a quiet fall back, so `INVALID_MODELS` naming the base, with a test (RULED/OWN-1, RULED/E21-b).
- Step 3's test cannot be seen failing first as written: "commit 1 adds the folder to `exclude` and runs `drifter update`" regenerates with the committed, still wide scope (`docs/diagrams/data-flow.md:77`; `check.py:460-469`), so the head's models keep the folder and today's code already exits 1 (REMOVED). The scope edit and the update must be two commits, as in the Q1 probe (scratch probe at `fbcf600`).
- Q2's answer needs a step: `Source/GitHub_Connector/api.py` (the chip takes the smaller tolerance of base and head when no preview is given) with a test in `tests/frontend/test_models_view.py`, or step 5 rewrites `docs/diagrams/data-flow.md:101` and `docs/diagrams/model-seam.md:42` (data-flow.md:101; model-seam.md:42).
- Relies on and step 5 miss `docs/diagrams/model-seam.md` (a level 6 model): line 42 (the chip's tolerance) and line 46 ("the parameter is read from committed `/models` at the commit being judged") become untrue once verbosity and volatility are also read at the base. DESIGN.md's "`models-folder.md` and `dependency.md` are unchanged" must name it (R6; model-seam.md:42, :46).
- Step 5 misses `docs/diagrams/threat-model.md:269` (T03), which says `within_tolerance` and `in_scope` read the head's `scope.json` and cites `check.py:157-162`, `:83`, `:207`, `:371`; all untrue after steps 1 to 4 (R2/R6; threat-model.md:269).
- Step 5's INV-2 change must also replace the cell's last sentence, "a push that lowers `verbosity` and also changes code is red", which is W0-7's D8.3 before E21-a amended it (`docs/invariants/INVARIANTS.md:17`; RULED/E21-a). Still needs the human's approval, as the step says.
- Step 1's broken-base test covers two cases ("text that is not JSON and for a volatility of 7"): say whether it is one test or parametrized, since a parametrized test makes the Check `3 passed` and Done 5 `9 passed` (step 1 Check; Done 5).
- Done 2's expected output ("whose Scope paragraph says the base's `scope.json` judges per key") is a reading, not a command output; give a `git grep` on a phrase the new paragraph will hold (`.claude/agents/design-reviewer.md`, Judge, third line).
- Q3's text says steps 2 and 4 change only `drifter check`; step 4 changes `/analyze`'s structural list and `aligned` for a level-drop range too. Harmless to the contract (Q3 answer), but the Goal or DESIGN.md should say so (`check.py:106`).
- Holds, no change needed: no golden or pod test moves with steps 2 to 4 (Q3); `test_cli.py:1424` and the volatility tests (`:1330`, `:1348`, `:1368`) pass under the prototype; the `-k` expressions of steps 1 to 4 and Done 5 match no existing test today (`pytest --collect-only`: 0 selected); Done 6 passes at `fbcf600` with none skipped (43 passed).

Needs a row in `docs/decisions/OPEN-DECISIONS.md`: Q4.
