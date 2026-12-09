# scope.json is judged from the base

Epic: `docs/closed/E21-scope-judged-from-base/EPIC.md`

## Intended structure

No part, module or import changes: everything stays inside `drifter.check`, which both ways in share (`docs/diagrams/data-flow.md`). `read_sources` reads `scope.json` at the base the way step 3.2 reads `ownership.json` there: one tree listing, and a blob only when the push changed the file (`_base_models`). The base copy is validated as the head's is, and a broken one is no verdict, naming the base (E21-b, as OWN-1). The base's scope then reaches three places, one per key of W0-7:

- `include` and `exclude`: when they differ, `read_sources` also reads every file in scope at the base, and the code under the union of both scopes is compared with the head's models as well as the code under the head's own scope (D8.2 = a; E21-d). Where two comparisons run, their differences are merged, an identical one kept once, sorted by id then change (INV-1).
- `volatility`: `within_tolerance` judges with the smaller tolerance of base and head (D8.2 = a). It decides only `drifter check`'s exit code; `aligned` stays strict (VOL-1).
- `verbosity`: when the head's level is below the base's, the structural model is regenerated at the base's level and compared with `structural.json` at the base, read only then, as well as at the head's level against the head's (D8.3 = b as amended by E21-a; E21-c).

`data-flow.md` changes: its "ownership.json at the base" arrow also carries scope.json, and structural.json for a level drop, and its chip line no longer claims the check's tolerance. `model-seam.md` changes on the chip's tolerance and on where a parameter is read. `threat-model.md` row T03 changes. `models-folder.md` and `dependency.md` are unchanged. Both ways in share `drifter.check`, so `/system/analyze` gives the new lists too, for a range that changes `scope.json` only; the models page's chip keeps previewing one commit against the one before. Two consequences are stated, not avoided: a file a push newly excludes that does not parse is no verdict over that push's range (it is in scope at the base, spec §3.2); and a base with `scope.json` at a higher level but no `structural.json` compares the base's level with the head's lower-level model, so that push is red. `behavior.md`'s No verdict row and `GLOSSARY.md`'s line on where the check reads a parameter change with them.

## Premises, verified

Every fact the structure rests on, checked against the disk before it is written here.

| Premise | How verified | Holds? |
|---|---|---|
| Only `ownership.json` is read at the base today | `Source/drifter/check.py:83`, `BASE_FILES = ("ownership.json",)` | yes |
| A base without the file uses the head's copy, and a broken base copy is no verdict naming the base | `check.py:377-397` (`_base_models`, `_base_model`); `tests/drifter/test_cli.py:590`, `:610` | yes |
| `within_tolerance` reads the head's scope only | `check.py:159-164` | yes |
| The in-scope files are picked with the head's scope only | `check.py:373` (`in_scope(sorted(tree), models["scope.json"])`) | yes |
| The structural model is regenerated at the head's level | `check.py:204-212` (`verbosity_of(sources.models["scope.json"])`) | yes |
| `aligned` never depends on volatility | `check.py:102-117`; RULED/VOL-1 | yes |
| `drifter check` defaults `--base` to the first parent | `Source/drifter/cli.py:48` | yes |
| `update --verbosity 1` in one commit is aligned today, with a code change too | `tests/drifter/test_cli.py:1424`; Phase 6 build order card 8.4, probe of 2026-11-23 | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-2 | No author can change the ownership or scope rules to pass their own change. This Epic closes the scope half for a single push; the two-push case still rests on S4. | DEFERRED; the tests of Epic steps 1 to 4 (Done 5) |
| INV-1 | The same repository version gives a byte-identical answer: no golden moves. | `python -m pytest -q tests/connector/test_golden.py tests/connector/test_model_golden.py` (Done 6) |
| OWN-1 | A broken rule file at the base is no verdict, never a quiet fall back. | the step 1 tests, beside `test_a_broken_ownership_json_at_the_base_is_invalid_models_naming_the_base` |
