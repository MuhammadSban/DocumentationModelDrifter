# The models page reads within the check's limit

Epic: `docs/epics/E25-models-view-cap/EPIC.md`

## Intended structure

The limit stays owned by the core: `drifter.check.MAX_FILE_BYTES`, 1 MiB, judged as `len > MAX_FILE_BYTES`. No new number. What changes is who else applies it, and when.

- **The hosted reader can say how big a file is without reading it.** `GitHub_Connector.fetch.Comparison` gains `sizes(paths, commit)`, beside `read`. It downloads the blobs in the same one batch fetch, then asks `git cat-file --batch-check` for each size. `read` and `_blobs` are not edited, so `POST /system/analyze`, which reads through `read` and judges size in `check._read_files` after the read, behaves exactly as before (path 1 of T04 stays open for step 7.11).
- **The page asks for sizes first, through the reader it is given.** `Frontend.model_drift` never imports `GitHub_Connector` (rule A3): `api.py` passes it the `Comparison`, and it calls `reader.sizes` then `reader.read` on that object. Only paths within the limit reach `read`, so only their blobs reach `cat-file --batch`. `model_drift` reads `MAX_FILE_BYTES` through its one existing, ignored import of `drifter.check` (`.importlinter:47`), so no contract and no ignore line changes.
- **An over-limit file is an error the page names, never a crash and never a silent drop.**
  - In `snapshot` (the in-scope source files, at head and at the base) and `_scope` (`scope.json`, read inside `snapshot`), it raises `FileTooLarge`, a new subclass of `SnapshotFailed`, so `models_view`'s existing `except` still catches it and puts it in the page's note (`api.py:225-226`). When the head fails this way, the same message is the error of the structural and behavioral panels, where those models would be (PAGE-1); when only the base does, the head's models are drawn and the note is enough. `_scope` no longer reaches its `DEFAULT_SCOPE` fallback for it.
  - In `committed` (the `/models` files), it is returned beside the parsed models as an error naming the file. `models_view` keeps errors for the two files it uses, `ownership.json` and `scope.json`; an over-limit `ownership.json` is not replaced by a mined proposal, and `render` draws its panel as the error, where that model would be (PAGE-1). An over-limit `scope.json` is not replaced by the default scope in what is drawn, so ownership is drawn untrimmed, as the viewer does without a scope; the level and volatility the route needs are still read from the default scope.
- **The CLI and the check are untouched.** `LocalReader` gains nothing: only `models_view` calls `model_drift` with a real reader.

Models: `data-flow.md` changes, its paragraph on `/models/view` (:105) and the premise row (:139), which say the page applies no size limit; `dependency.md` changes only in its public names (`drifter.check` gains `MAX_FILE_BYTES` at :95, `Frontend.model_drift` gains `FileTooLarge` at :97); no import between packages is added, and `fetch`'s methods are not listed there; `behavior.md` is read and stays (it does not model the page's endings; its slot-wait line, :147, stays true). `threat-model.md`, level 8, changes T04.

## Premises, verified

Every fact the structure rests on, checked against the disk before it is written here. Line numbers are at `21839c1`.

| Premise | How verified | Holds? |
|---|---|---|
| The check's limit is `MAX_FILE_BYTES = 1024 * 1024`, judged as `len(raw[path]) > MAX_FILE_BYTES`, after the read. | `Source/drifter/check.py:40`, `:480-494` (`_read_files`, the test at `:488`) | yes |
| The check applies no size limit to `/models` files. | `Source/drifter/check.py:406-415`, `read_sources` reads the four files with `reader.read` and no size test | yes |
| The page reads in three places, all through the reader `api.py` passes in. | `Source/Frontend/model_drift.py:60` (`snapshot`), `:93` (`committed`), `:109` (`_scope`); `Source/GitHub_Connector/api.py:195`, `:219`, `:223` | yes |
| `committed` drops a file it cannot parse without a word, and `_scope` falls back to `DEFAULT_SCOPE`. | `Source/Frontend/model_drift.py:96-99`, `:110-112` | yes |
| `models_view` turns `SnapshotFailed` into the page's note, and draws a 200 page. | `Source/GitHub_Connector/api.py:215-228`; `Source/Frontend/model_viewer.py:144-151` (`_compared`) | yes |
| `models_view` uses only `ownership.json` and `scope.json` from `committed`, and mines ownership when `ownership.json` is absent from what `committed` returned. | `Source/GitHub_Connector/api.py:193-203` | yes |
| The clone is blobless, and git gives no size before the download. | `Source/GitHub_Connector/fetch.py:280-293` (`_clone`, `--filter=blob:none`), `:64-68` | yes |
| After the batch fetch, `git cat-file --batch-check` gives each blob's size without its bytes, and answers `missing` for an object the clone lacks. | Probe on git 2.50.0.windows.2, 2026-12-09, a blobless clone of a local bare repository: `c7116e0… blob 1048577`; `0000…0001 missing` | yes |
| A second batch fetch of blobs the clone already holds contacts the server for nothing. | The same probe, with `GIT_TRACE_PACKET=1` on the second fetch: 0 `fetch> want` lines | yes |
| `Frontend` may not import `GitHub_Connector`; `Frontend.model_drift -> drifter.check` is ignored by name, so another name from `drifter.check` adds no broken import. | `.importlinter:36-47` | yes |
| The graders and Team 16's tester never call `/models/view`. | `grep -rn "models/view" Source docs/contract` finds only `Source/GitHub_Connector/api.py:170` and `:235`, `Source/Frontend/index.html:750`, the console's server `Source/Frontend/ui.py` and `Source/Frontend/README.md:11`; none in `docs/contract/` | yes |
| A test's fake reader that the page reads through must answer `sizes`. | `tests/connector/test_javascript_analysis.py:21-37` (`Reader`, no `sizes`), used by `/models/view` at `:203-209` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-3 | Imports under `Source/` follow the module map, less the ignore lines in `.importlinter`. | `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`, with `.importlinter` unchanged |
| INV-1 | The same repository version, `/models` and tool version give a byte-identical answer. | the goldens pass unchanged: Done line 7 of the Epic |
| PAGE-1 | An over-limit file is a visible error naming it; the rest is still drawn; no failed request, no silent drop. | the six tests of step 2 |
