# The hosted deadline reaches the core

Epic: `docs/epics/E23-deadline-in-the-core/EPIC.md`

## Intended structure

The deadline stays owned by the hosted service: `GitHub_Connector.analysis` takes it at arrival (`arrival_deadline`) and holds a slot under it (`slot_until`). What changes is how far it reaches.

- **The core holds a place for it, empty by default.** `drifter.check` gains a `ContextVar` `DEADLINE` (a `time.monotonic()` value, default `None`), an exception `DeadlinePassed(Exception)` and a function `stop_at_deadline()` that raises it when a deadline is set and has passed. With no deadline set it does nothing, so the CLI, which never sets one, runs as before.
- **The core checks it between units of CPU work.** Before each file `_read_files` parses, and at the top of `generate_one`. Every generator call goes through `generate_one`, so one check there covers `_regenerate` (init, update, `POST /system/generate`), `model_differences` (up to 3 calls per model since E21) and the models page's `snapshot` in `Frontend/model_drift.py`. Nothing under `Source/models/` reads a clock (spec §7.1: generators are pure).
- **The service sets it and maps it.** `slot_until` sets `DEADLINE` right after it acquires a slot, so a failed wait leaves it unset, holds it for exactly as long as it holds the slot, in the route's worker thread, and resets it with the token after. It turns `DeadlinePassed` into `AnalysisError(ANALYSIS_FAILED, ...)` with the f-string of `fetch.py:_deadline_passed`, which reads the configured deadline; the core's exception carries no message, since `drifter` may not import the service's settings (R5). All three hosted routes run their work inside `slot_until`: `analyze`, `generate` and `models_view`. `_analyze` calls `stop_at_deadline()` once more just before `runs.save`.
- **`DeadlinePassed` is its own kind of failure.** It is not a `DriftError`, which `_drift` would turn into a saved 200 with no verdict, and not a `ParseFailed`, which `model_differences` would turn into a `DriftError` and `model_drift.snapshot` into a note on a 200 page. So it passes through every `except` between the core and `slot_until`.

Models: `behavior.md` changes (where the deadline is checked, what ends in 500, the stated limit); `dependency.md` changes only in its list of `check`'s public names (`DEADLINE`, `DeadlinePassed`, `stop_at_deadline`, used by `GitHub_Connector.analysis`); no import between packages changes, so `.importlinter` does not. `data-flow.md` and `model-seam.md` are read and stay as they are.

**Stated limit.** CPython cannot stop a running thread. One parse or one generator call that has started runs to its end; only the checks between files and between generator calls stop the check. So a check can overrun its deadline by at most one file's parse or one generator call, plus the CPU work after the last checked point while it holds the slot: in `/system/analyze`, `differences` after the last generator and the result's build before the save check; in `/system/generate`, `propose_ownership` over all history after the last git call (`reader.history()`) and the four `write_model` calls (`Source/drifter/check.py:502-508`, `:514`); in `/models/view`, `drifted` after the last snapshot. The page's `render` runs after the slot is released (`Source/GitHub_Connector/api.py:229`), so it holds no slot. A slow regex on outside input is already bounded by step 7.9 (INV-4). The complete solution, running the CPU part in a subprocess that is killed at the deadline, is out of scope.

## Premises, verified

Every fact the structure rests on, checked against the disk before it is written here. Line numbers are at `bbb4a94`.

| Premise | How verified | Holds? |
|---|---|---|
| Today the deadline is checked only when a git call starts, and caps that call. | `Source/GitHub_Connector/fetch.py:173-184`, `_Git.run` | yes |
| Today the only other check is the wait for a slot. | `Source/GitHub_Connector/analysis.py:70-82`, `slot_until`; `grep -n "deadline" Source/drifter/check.py` prints nothing | yes |
| All three hosted routes take their deadline at arrival and run their work inside `slot_until`, in the route's own function. | `Source/GitHub_Connector/analysis.py:87-90`, `:150-153`; `Source/GitHub_Connector/api.py:189-192`; all three routes are `def`, not `async def` (`api.py:107`, `:113`, `:171`), so FastAPI runs each in a worker thread | yes |
| `_drift` turns a `DriftError` into a saved 200 with `drift` null; it catches nothing else. | `Source/GitHub_Connector/analysis.py:163-170` | yes |
| `model_differences` catches only `ParseFailed`; `generate` catches only `DriftError`; `model_drift.snapshot` catches only `ParseFailed` and `UnicodeDecodeError`; `models_view` catches only `SnapshotFailed`. | `Source/drifter/check.py:229`; `Source/GitHub_Connector/analysis.py:157`; `Source/Frontend/model_drift.py:64`; `Source/GitHub_Connector/api.py:225` | yes |
| Every generator call goes through `generate_one`. | `grep -rn "GENERATORS\[\|generate_structural(\|generate_behavioral(" Source` finds, besides the two generators' own `def` lines, only `check.py:206`, inside `generate_one`; `generate_one` is called at `check.py:218`, `:223`, `:228`, `:541` and `Frontend/model_drift.py:63` | yes |
| `_read_files` parses one file at a time, in a loop, with `check.parse_files`; the generators call `models.common.parse_files` through their own import, so a test can slow the first alone. | `Source/drifter/check.py:24`, `:457-471`; `Source/models/structural_model.py:8`, `Source/models/behavioral_model.py:10` | yes |
| After `_read_files`, `read_sources` makes one more git call, `reader.log()`, so today a slow parse is stopped only there. | `Source/drifter/check.py:402-408` | yes |
| After the drift answer, `_analyze` makes no git call before `runs.save`. | `Source/GitHub_Connector/analysis.py:106-141` | yes |
| The catch-all handler would turn `DeadlinePassed` into 500 `ANALYSIS_FAILED` with "The analysis failed unexpectedly", the wrong message. | `Source/GitHub_Connector/api.py:77-82` | yes |
| `500 ANALYSIS_FAILED` already exists for a check past its deadline, so the contract does not change. | `docs/base/specifications.md:574`; `Source/GitHub_Connector/api.py:38` | yes |
| The CLI sets no deadline: nothing in `drifter/cli.py` names one. | `grep -n "deadline" Source/drifter/cli.py` prints nothing | yes |
| Nothing under `Source/models/` reads a clock. | `grep -rn "import time\|monotonic" Source/models/` prints nothing | yes |
| In a hosted check of 3,000 one-line files with small committed models, the first parse starts about 1 s after arrival, so the parse tests need a deadline of 3 s to reach the parse loop; with large committed models `_schema_rule` adds about 0.5 s more. | probes on 2026-12-08, not committed: `POST /system/analyze` through `TestClient` on a local bare repository, three runs, first parse at 0.84 s, 0.92 s and 0.99 s; the review of `a037839` measured 1.16 to 1.33 s with models that describe the code. Rechecked at every run: tests (2) and (3) assert the last git call ends before the deadline and the slowed parse runs at least once and fewer than 3,000 times, so a slower machine fails them instead of passing them on today's code | yes, at 3 s; no, at the 1 s first drafted |
| In `/system/analyze` on a few files, the first generator starts about 0.5 s after arrival, so with each generator sleeping 0.6 s and a 1 s deadline today's answer is 200 at about 1.7 s, and the fixed one is 500 by the check before the second generator or, on a faster machine, by the check before the save, at most 1 s + 0.6 s. | the reviews of `a037839` and `97ee761`, probes: today 200 at 1.68 s; with the change 500 at 1.09 s, and within the deadline + 0.67 s with the deadline moved to 1.3 s and 1.45 s to stand in for a faster runner; test (1) asserts the last git call ends before the deadline | yes |
| `/models/view` has no save check and nothing checked after the head's snapshot, so with generators shorter than the deadline a fast machine passes both checks and answers 200. Test (4) therefore sleeps each generator 1.2 s, longer than the 1 s deadline: once the first check passes, the second fails, whatever the machine's speed. | the review of `97ee761`, probe: with 0.6 s sleeps and the deadline moved to 1.3 s or 1.45 s the fixed route answered 200; `Source/GitHub_Connector/api.py:219-229` | yes, at 1.2 s; no, at the 0.6 s first drafted |
| Ruling D7.1 forbids calling T07 mitigated because one hold ends at 80 s. | `docs/decisions/RULED/D7.1-slot-hogging-is-accepted-for-now.md:21` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give byte-identical models and answer: a check in time answers as before. | `python -m pytest -q tests/connector/test_golden.py tests/connector/test_model_golden.py tests/tester/test_pod_suite_in_process.py`, unchanged files, all pass |
| INV-3 | Imports under `Source/` follow the module map. | `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.` |
| CLI-1 | The CLI's endings and exit codes do not change; with no deadline set, `stop_at_deadline()` does nothing. | `python -m pytest -q tests/drifter/test_cli.py` unchanged, and test (6) of step 1 |
