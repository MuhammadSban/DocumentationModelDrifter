# Delegated ownership of the rules

Epic: `docs/epics/E12-delegated-rule-ownership/EPIC.md`

## Intended structure

Two checks judge the ownership list, both pure functions in `Source/drifter/check.py`, both called from `answer`:

- `check_ownership(rules, commits)`, as today, judges every path a non-merge commit changes against the rules at the base, except `models/ownership.json`, which it skips.
- `check_rules(base_rules, head_rules, commits)`, new, judges a change to `models/ownership.json`. Its inputs are already in `Sources`: `base_models["ownership.json"]` (E11's base read) and `models["ownership.json"]` (the head's copy). No reader changes and no new read: when the push left the file as it was, E11 puts the head's copy in `base_models`, the two are equal, and `check_rules` returns nothing.

`check_rules` in four parts:

| Part | What it does |
|---|---|
| The rules admins | The owners, at the base, of the first rule whose pattern is exactly `ADMIN_PATTERN = "models/ownership.json"`; none when there is no such rule. |
| Who is allowed | If the head's first N patterns are not the base's N patterns in order (N = the number of rules at the base), the change is structural: allowed = the rules admins. Otherwise each rule i whose owners differ, as lowercase sets, adds the condition "rule i's owners at the base"; allowed = the rules admins plus the people in every such set. With no owners change and only rules added at the end, anyone is allowed and nothing is judged. |
| Who is judged | The authors of the non-merge commits in the range whose changed paths include `models/ownership.json`; when there is none, the authors of the merge commits in the range (merges list no paths, `LOG_ARGS` has no `-m` or `-c`). |
| The answer | One contract `OwnershipViolation` per judged commit whose lowercase author is not allowed: `path` `models/ownership.json`, `owners` the sorted allowed set, possibly empty. |

`answer` sorts the two lists together by commit then path, as `check_ownership` sorts today.

`drifter init` (OWN-5): `generate_models(reader, verbosity, admin=None)` puts the admin rule first in `ownership.json` when `admin` is given; `propose_ownership` is unchanged and still writes no rule under `models/`. `cli._init` reads `git config user.email`, refuses with exit 1 before writing anything when it is unset, then writes `/models` and appends the CODEOWNERS line. `POST /system/generate` keeps calling `generate_models(cmp, verbosity=None)` and so returns what it returns today: its bytes, and every golden, stay as they are. Init's `ownership.json` and `/generate`'s now differ by exactly the admin rule.

Models that change: `model-seam.md` (the ownership half of "One check" gains the rules judge), `data-flow.md` (the ownership check's row and arrow, init's writer row, the init premise), `behavior.md` (the Drift row, :110, :111, the init premise), `models-folder.md` (init's writer row). `dependency.md` changes only its claim that committing /models is the only write into the repository (:10, :40): no import is added.

## Premises, verified

| Premise | How verified | Holds? |
|---|---|---|
| `answer` judges ownership with `base_models["ownership.json"]`; `models["ownership.json"]` holds the head's validated copy | `Source/drifter/check.py:98-113`, `:305-322` | yes |
| `_base_models` gives the head's own parsed copy when the base has none, for a root commit, or when the blob is unchanged, so base and head compare equal there | `Source/drifter/check.py:325-334` | yes |
| `check_ownership` skips merges and judges the first matching rule by glob; a path no rule matches is open | `Source/drifter/check.py:256-279`, `:288-296` | yes |
| A merge's commit record lists no paths: `LOG_ARGS` has `--name-status` without `-m`, `-c` or `--cc` | `Source/drifter/check.py:41`; a scratch run of `git log --name-status` on an evil merge printed no path | yes |
| `ownership.schema.json` allows duplicate patterns and an empty `owners` list | `Source/models/ownership.schema.json` | yes |
| The contract's `OwnershipViolation.owners` is an array of strings with no minimum length | `docs/contract/pod-contract.openapi.yml:354-364` | yes |
| `propose_ownership` writes no rule for a path under `models/`, so the admin rule cannot collide with a proposed one | `Source/models/ownership_model.py:29`, `:105-109` | yes |
| `init` and `POST /system/generate` share `generate_models`; the route passes `verbosity=None` and nothing else | `Source/drifter/check.py:375-395`; `Source/GitHub_Connector/analysis.py:156` | yes |
| `init` refuses an existing file with exit 1 | `Source/drifter/cli.py:72-80` | yes |
| A test of init byte-equality with the route exists and must change | `tests/connector/test_generate.py::test_the_four_texts_equal_drifter_init_byte_for_byte` | yes |
| Tests that run `drifter init`: `tests/drifter/test_cli.py`, `tests/connector/test_analyze_drift.py:172`, `tests/connector/test_generate.py:60`, `tests/connector/test_javascript_analysis.py:231`; none sets a local `user.email` today, so each passes only where a global one is set | `git grep -n "\"init\"" -- tests` | yes |
| The goldens do not run `drifter init`; the fixture never changes `ownership.json` after L0 | `tests/connector/test_model_golden.py`; `docs/base/specifications.md:433-434` (every commit L0 to L8 is judged under the ownership.json committed at L0); `tests/connector/test_model_golden.py` passing unchanged in Step 2 confirms it | yes |
| Baseline at 2bc0693: `python -m pytest -q` | 563 passed | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give byte-identical models and answers; the published goldens do not move. | `python -m pytest tests/connector/test_model_golden.py -q -rs` → passed, 0 skipped; `git diff --stat 2bc0693 HEAD -- docs/contract` → empty |
| INV-2 | A commit that changes a file its author does not own is a violation, and no author can change the ownership or scope rules to pass their own change. This Epic closes the two-push self-grant for `ownership.json` in the check; a change hidden in a merge beside an allowed author's change, and a forged email (D7.4), are S4's; `scope.json` is steps 8.6 and 8.4. The grade is the human's to approve in Step 3. | `python -m pytest tests/drifter tests/ownership -q` → all pass |
| E12-1 | Both ways in give the same answer: `POST /system/analyze` and `drifter check` print the same bytes. | `python -m pytest tests/connector/test_analyze_drift.py -q` → all pass |
| E12-2 | `POST /system/generate` returns what it returned before this Epic. | `python -m pytest tests/connector/test_generate.py tests/connector/test_model_golden.py -q -rs` → all pass, 0 skipped |
| INV-3 | Module boundaries unchanged. | `PYTHONPATH=Source lint-imports` → 5 kept, 0 broken |
