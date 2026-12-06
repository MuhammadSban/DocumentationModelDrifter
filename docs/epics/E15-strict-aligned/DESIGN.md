# Strict aligned, and the tolerance as within_tolerance

Epic: `docs/epics/E15-strict-aligned/EPIC.md`

## Intended structure

One fact and one policy, kept apart.

- **The fact, `aligned`:** `drifter.check.answer` returns the contract's four-field answer, with `aligned` true only when the three lists are empty. It no longer reads volatility. Everything that already consumes `answer` gets the strict value with no change of its own: `GitHub_Connector.analysis` puts it in the `drift` key of `/analyze` and the saved run, and every tester compares it as before (`data-flow.md`, the `answer` row).
- **The policy, `within_tolerance`:** a new public function beside `tolerance_of` in `drifter.check`, `within_tolerance(drift, scope) -> bool`: true when `drift["ownership"]` is empty and neither `drift["structural"]` nor `drift["behavioral"]` is longer than `tolerance_of(scope)`. It reads only the answer and a scope; it never changes the lists. `aligned` true implies it true, and at volatility 1 the two are equal.
- **Who shows the policy:** only Team 15's own entry points. `drifter.cli`'s `check` calls `answer`, then `within_tolerance` with `sources.models["scope.json"]`, prints the answer with `within_tolerance` added (canonical JSON sorts it last) and takes its exit code from it. `drifter.report` reads the five keys from the saved file, as it reads today's four; it still imports neither `drifter.check` nor `models`. `/analyze` does not call `within_tolerance`, and nothing the pod contract covers gains a key.
- **The console:** `Frontend.model_drift.drifted` keeps its own per-model count against the tolerance; it never read `aligned` and is unchanged.

Models that change: `behavior.md` (the endings of `/analyze`, of `drifter check` and of `drifter report`), `data-flow.md` (the `answer` row: its inputs lose volatility, its consumers name `within_tolerance` for the CLI), `models-folder.md` (Volatility: it decides `within_tolerance`, never `aligned`; the "a person" row), `model-seam.md` (the check-parameter paragraph). `dependency.md` does not change: `drifter.cli` already imports `drifter.check` and the new name is in the same module.

## Premises, verified

Every fact the structure rests on, checked against the disk before it is written here, at `1d6402c`.

| Premise | How verified | Holds? |
|---|---|---|
| `answer` turns `aligned` with the tolerance today | `Source/drifter/check.py:115-118` (`tolerance = tolerance_of(...)`, `drifted = ...`, `"aligned": not (drifted or ownership)`) | yes |
| The contract says `aligned` is true only when all three lists are empty, and allows no extra key in `drift` or in the result | `docs/contract/pod-contract.openapi.yml:244`; `additionalProperties: false` on `DriftAnswer` and `AnalysisResult` (`grep -n "additionalProperties: false" docs/contract/pod-contract.openapi.yml`) | yes |
| Our tester compares the whole `drift` object with the published answer, so a fifth key in `/analyze` would fail T-22 to T-31 | `Source/Tester/pod_tests.py:200` (`body.get("drift", MISSING) != want["drift"]`) | yes |
| The contract's fixtures do not depend on volatility: every published model-drift answer that is aligned has three empty lists | `python -c "import json;d=json.load(open('docs/contract/model-golden-outputs.json'));print([c['case'] for c in d['cases'] if (c['expected'].get('drift') or {}).get('aligned') and any(c['expected']['drift'][k] for k in ('structural','behavioral','ownership'))])"` → `[]`; `tests/connector/test_model_golden.py` keeps passing through step 1/2 | yes |
| The CLI prints canonical JSON with sorted keys, so a fifth key lands last and the output stays deterministic | `Source/drifter/cli.py:140-143`; `Source/models/common.py:55-58` (`sort_keys=True`) | yes |
| The CLI's exit code comes from `aligned` today | `Source/drifter/cli.py:78` | yes |
| `drifter report` reads only the saved file and accepts exactly the four keys | `Source/drifter/report.py:1-3`, `:98-116` (`_has(answer, (), ("aligned", "behavioral", "ownership", "structural"))`) | yes |
| The console's chips count each model against the tolerance themselves and never read `aligned` | `Source/Frontend/model_drift.py:drifted`; `git grep -n "aligned" -- Source/Frontend/*.py` prints nothing | yes |
| This repository commits no `/models` of its own, so nothing here needs regenerating | `ls models` → no such file (W1-4 parked) | yes |
| No released version of `drifter` exists whose answer files `drifter report` must still read | REL-1: the first release, 1.2.0, is set by step 4.3, still open (`docs/state/WORK-ITEMS.md`, Next action) | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give a byte-identical answer: `/analyze`'s bytes do not change, and the CLI's output gains one key and stays deterministic | `python -m pytest -q tests/connector/test_model_golden.py tests/connector/test_golden.py` → passed; `tests/drifter/test_report.py::test_the_same_answer_twice_gives_identical_bytes` passes |
| INV-2 | An ownership violation is never tolerated: it makes `aligned` and `within_tolerance` both false | `python -m pytest -q tests/drifter/test_cli.py -k test_a_tolerated_change_is_still_an_ownership_violation` → `1 passed`. The volatility-at-head gap stays DEFERRED under W0-7 (D8.2), as INV-2's row says |
| VOL-1 | `aligned` is true only with three empty lists, at every level, and `drift` has the contract's four keys | `python -m pytest -q "tests/connector/test_analyze_drift.py::test_a_tolerated_difference_is_not_aligned_through_the_route"` → `1 passed` |
