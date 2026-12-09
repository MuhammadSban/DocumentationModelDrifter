# The hosted deadline reaches the core

Epic: `docs/epics/E23-deadline-in-the-core/EPIC.md`

## Intended structure

The deadline stays owned by the hosted service: `GitHub_Connector.analysis` takes it at arrival (`arrival_deadline`) and holds a slot under it (`slot_until`). What changes is how far it reaches.

- **The core holds a place for it, empty by default.** `drifter.check` gains a `ContextVar` `DEADLINE` (a `time.monotonic()` value, default `None`), an exception `DeadlinePassed(Exception)` and a function `stop_at_deadline()` that raises it when a deadline is set and has passed. With no deadline set it does nothing, so the CLI, which never sets one, runs as before.
- **The core checks it between units of CPU work.** Before each file `_read_files` parses, and at the top of `generate_one`. Every generator call goes through `generate_one`, so one check there covers `_regenerate` (init, update, `POST /system/generate`), `model_differences` (up to 3 calls per model since E21) and the models page's `snapshot` in `Frontend/model_drift.py`. Nothing under `Source/models/` reads a clock (spec §7.1: generators are pure).
- **The service sets it and maps it.** `slot_until` sets `DEADLINE` for exactly as long as it holds a slot, in the route's worker thread, and resets it with the token after. It turns `DeadlinePassed` into `AnalysisError(ANALYSIS_FAILED, ...)` with the words of `fetch.py:_deadline_passed`. All three hosted routes run their work inside `slot_until`: `analyze`, `generate` and `models_view`. `_analyze` calls `stop_at_deadline()` once more just before `runs.save`.
- **`DeadlinePassed` is its own kind of failure.** It is not a `DriftError`, which `_drift` would turn into a saved 200 with no verdict, and not a `ParseFailed`, which `model_differences` would turn into a `DriftError` and `model_drift.snapshot` into a note on a 200 page. So it passes through every `except` between the core and `slot_until`.

Models: `behavior.md` changes (where the deadline is checked, what ends in 500, the stated limit); `dependency.md` changes only in its list of `check`'s public names (`DEADLINE`, `DeadlinePassed`, `stop_at_deadline`, used by `GitHub_Connector.analysis`); no import between packages changes, so `.importlinter` does not. `data-flow.md` and `model-seam.md` are read and stay as they are.

**Stated limit.** CPython cannot stop a running thread. One parse or one generator call that has started runs to its end; only the checks between files and between generator calls stop the check. So a check can overrun its deadline by at most one file's parse or one generator call, plus the CPU work after the last checked point (the result's build before the save; `write_model` in `/system/generate`; `render` in `/models/view`). A slow regex on outside input is already bounded by step 7.9 (INV-4). The complete solution, running the CPU part in a subprocess that is killed at the deadline, is out of scope.

## Premises, verified

Every fact the structure rests on, checked against the disk before it is written here. Line numbers are at `bbb4a94`.

| Premise | How verified | Holds? |
|---|---|---|
| Today the deadline is checked only when a git call starts, and caps that call. | `Source/GitHub_Connector/fetch.py:173-184`, `_Git.run` | yes |
| Today the only other check is the wait for a slot. | `Source/GitHub_Connector/analysis.py:70-82`, `slot_until`; `grep -n "deadline" Source/drifter/check.py` prints nothing | yes |
| All three hosted routes take their deadline at arrival and run their work inside `slot_until`, in the route's own function. | `Source/GitHub_Connector/analysis.py:87-90`, `:150-153`; `Source/GitHub_Connector/api.py:189-192`; all three routes are `def`, not `async def` (`api.py:107`, `:113`, `:171`), so FastAPI runs each in a worker thread | yes |
| `_drift` turns a `DriftError` into a saved 200 with `drift` null; it catches nothing else. | `Source/GitHub_Connector/analysis.py:163-170` | yes |
| `model_differences` catches only `ParseFailed`; `generate` catches only `DriftError`; `model_drift.snapshot` catches only `ParseFailed` and `UnicodeDecodeError`; `models_view` catches only `SnapshotFailed`. | `Source/drifter/check.py:229`; `Source/GitHub_Connector/analysis.py:157`; `Source/Frontend/model_drift.py:64`; `Source/GitHub_Connector/api.py:225` | yes |
| Every generator call goes through `generate_one`. | `grep -rn "GENERATORS\[\|generate_structural(\|generate_behavioral(" Source` finds only `check.py:206`, inside `generate_one`; `generate_one` is called at `check.py:218`, `:223`, `:228`, `:541` and `Frontend/model_drift.py:63` | yes |
| `_read_files` parses one file at a time, in a loop, with `check.parse_files`; the generators call `models.common.parse_files` through their own import, so a test can slow the first alone. | `Source/drifter/check.py:24`, `:457-471`; `Source/models/structural_model.py:8`, `Source/models/behavioral_model.py:10` | yes |
| After `_read_files`, `read_sources` makes one more git call, `reader.log()`, so today a slow parse is stopped only there. | `Source/drifter/check.py:402-408` | yes |
| After the drift answer, `_analyze` makes no git call before `runs.save`. | `Source/GitHub_Connector/analysis.py:106-141` | yes |
| The catch-all handler would turn `DeadlinePassed` into 500 `ANALYSIS_FAILED` with "The analysis failed unexpectedly", the wrong message. | `Source/GitHub_Connector/api.py:77-82` | yes |
| `500 ANALYSIS_FAILED` already exists for a check past its deadline, so the contract does not change. | `docs/base/specifications.md:574`; `Source/GitHub_Connector/api.py:38` | yes |
| The CLI sets no deadline: nothing in `drifter/cli.py` names one. | `grep -n "deadline" Source/drifter/cli.py` prints nothing | yes |
| Nothing under `Source/models/` reads a clock. | `grep -rn "import time\|monotonic" Source/models/` prints nothing | yes |
| The git part of a hosted check of 3,000 small files on a local bare repository takes about 0.45 s on the build machine, so a 1 s deadline leaves the CPU part to be stopped by the new checks. | a probe run on 2026-12-08 (not committed): clone and diff 0.22 s, batched read 0.19 s, log 0.03 s | yes |
| Ruling D7.1 forbids calling T07 mitigated because one hold ends at 80 s. | `docs/decisions/RULED/D7.1-slot-hogging-is-accepted-for-now.md:21` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give byte-identical models and answer: a check in time answers as before. | `python -m pytest -q tests/connector/test_golden.py tests/connector/test_model_golden.py tests/tester/test_pod_suite_in_process.py`, unchanged files, all pass |
| INV-3 | Imports under `Source/` follow the module map. | `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.` |
| CLI-1 | The CLI's endings and exit codes do not change; with no deadline set, `stop_at_deadline()` does nothing. | `python -m pytest -q tests/drifter/test_cli.py` unchanged, and test (6) of step 1 |
