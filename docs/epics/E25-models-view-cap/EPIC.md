# E25: Cap what /models/view reads

Status: draft · Owner: Kaan

W-row: W7-17 in `docs/state/WORK-ITEMS.md` · Branch: `E25-models-view-cap`

**Decided by the human, 2026-12-09:** Phase 6 build order step 7.17 is Epic work, not a small change, because it makes two lines of `docs/diagrams/data-flow.md` untrue (:105, :139). **Also decided by the human, 2026-12-09: no pull request.** Once the audit passes, CI is green on the branch's last commit and the human accepts, the branch goes to `main` directly on the human's word, instead of through the one PR that `docs/epics/README.md` and R7 describe. Every remote write (each push, and the move to `main`) still waits for the human's word.

## Goal

Close path 2 of threat T04 (High): the console's models page, `GET /models/view`, reads every file it needs at a commit with no size cap, so a 99 MB file of zeros, about 100 KB to push, is held in memory whole. When this Epic closes, the page refuses any file over the check's existing limit, `MAX_FILE_BYTES = 1024 * 1024` (`Source/drifter/check.py:40`), at the same edge as the check (`len > MAX_FILE_BYTES`, `check.py:488`: exactly 1 MiB passes, 1 byte over fails). The size is judged from git before the bytes are read into memory: after the one batch fetch, `git cat-file --batch-check` gives each blob's size, and only blobs within the limit are read with `cat-file --batch`. The download itself still happens (the clone is blobless and git has no size before it, `fetch.py:64-68`), so "not read" means not read into the process's memory. This covers all three reads of `Source/Frontend/model_drift.py`: the in-scope source files (`snapshot`, :60), the `/models` files (`committed`, :93) and `scope.json` (`_scope`, :109). A file over the limit shows as an error on the page that names it (ruling PAGE-1); the page never crashes, and the file is never left out silently: `committed` does not drop it and `_scope` does not fall back to `DEFAULT_SCOPE` for it. The check (`POST /system/analyze`), `Comparison.read` and `check._read_files` do not change; path 1 of T04 stays open for step 7.11. No contract change, no new number (so no D7.3 ruling), no new import exception.

Not in this Epic, flagged for the human: `committed` still leaves out a `/models` file that is within the limit but not valid JSON (`model_drift.py:96-99`), which PAGE-1 also forecloses ("Not: a broken file left out silently, as today"). This Epic's per-panel error makes that fix two lines; it is left out because the step does not ask for it.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written. Line numbers are at `21839c1`.

- Models: `docs/diagrams/data-flow.md` changes (:105, "it applies no 1 MB limit"; :139, the premise row "with its own decoding and no size limit"); `docs/diagrams/dependency.md` reads (:97 lists `model_drift`'s public names `committed`, `snapshot`, `drifted`, `SnapshotFailed`, `Verdict` and `model_viewer`'s `render`; this Epic adds no public name and no import between packages, and `fetch`'s methods are not listed, :96); `docs/diagrams/behavior.md` reads (it draws `POST /system/analyze` and the CLI; `/models/view` appears only in the slot-wait limit at :147, which stays true; its endings are not modeled there); `docs/diagrams/threat-model.md` changes (level 8: T04 at :274, its response at :323, the threat profile at :369-370, and T04's stale path-1 citation `drifter/check.py:398-406`, which is `:480-494` today).
- Rulings: PAGE-1 (a broken or over-limit file shows as a visible error naming it, the models that are fine still drawn; not a failed request, not a silent leave-out, no error for a missing file); D7.3 reads (the numbers for step 7.11's caps; not needed here, since the limit already exists).
- Invariants: INV-3 reads (imports follow the module map; `lint-imports` stays at 5 kept, 0 broken, with no new ignore line; `Frontend.model_drift -> drifter.check` is already ignored, `.importlinter:47`, so reading `MAX_FILE_BYTES` uses that edge); INV-1 reads (determinism of the check's answer; the check is not touched).

## Steps

One commit per step, made after the step's check passes.

### Step 1/3: Give the hosted reader git's sizes, test first

- Files: `tests/connector/test_fetch.py` (one new test, written first and seen failing), `Source/GitHub_Connector/fetch.py`.
  - `Comparison.sizes(paths, commit=None) -> dict[str, int]`, a new method beside `read`, not inside it. It lists the tree at the commit and refuses an unknown path as `read` does, downloads the blobs with the same one batch fetch, then runs `git cat-file --batch-check` with `GIT_NO_LAZY_FETCH=1` and maps each path to git's size. A `missing` answer is the batch having failed: `AnalysisError(ANALYSIS_FAILED, ...)`, as in `_blobs`. `read` and `_blobs` are not edited, so `/system/analyze` reads exactly as before. A later `read` of the same blobs runs a second fetch command that sends nothing to the server, since git skips a fetch whose objects are all present (probe on git 2.50, 2026-12-09: 0 `want` lines).
  - Test `test_sizes_come_from_git_without_reading_the_bytes`: on the `served` fixture, `sizes` returns each blob's length, at head and at the base, and no `cat-file --batch` runs during the call (only `--batch-check`), counted by wrapping `_Git.run`.
- Check: `python -m pytest -q tests/connector/test_fetch.py` → all passed, one more test than on `main`
- Trailer: `Step: 1/3`

### Step 2/3: The page refuses a file over the limit and says so, test first

- Files: `tests/frontend/test_models_view.py` (six new tests, written first and seen failing), `tests/connector/test_javascript_analysis.py` (its fake `Reader` gains `sizes`, which the page now calls), `Source/Frontend/model_drift.py`, `Source/Frontend/model_viewer.py`, `Source/GitHub_Connector/api.py` (inside `models_view` only).
  - `model_drift.py`: reads `MAX_FILE_BYTES` from `drifter.check` (the existing ignored edge). A private `_read(reader, paths, commit)` asks `reader.sizes` first and raises `SnapshotFailed(f"{commit[:7]}: {path} is {size} bytes, over 1 MB")` for the first path in path order over the limit, before `reader.read` is called; `snapshot` and `_scope` read through it, so an over-limit source file or `scope.json` becomes the page's existing note (`api.py:225-226`), never a crash and never `DEFAULT_SCOPE`. `committed` asks `reader.sizes` for the files present, reads only those within the limit, and returns `(found, too_large)`, where `too_large` maps a file name to a message in the check's words, such as `models/ownership.json is 1048577 bytes, over 1 MB`.
  - `api.py`, `models_view`: takes `committed`'s two results, keeps both to `OWNERSHIP_FILE` and `SCOPE_FILE` as today; does not mine ownership when `ownership.json` is over the limit (it is present, so the page must not say it has none); passes the errors to `render`.
  - `model_viewer.py`: `render` and `fragment` take `errors: dict[str, str] | None = None`; a model whose file is in `errors` is drawn as a panel with the error naming the file, where that model would be (PAGE-1), instead of the model or the "No … in this folder" line.
  - Tests, each through the route on a bare repository, as the existing `view` fixture does, with a spy on `Comparison.read` and on the input of every `cat-file --batch` call: (1) a source file 1 byte over 1 MiB gives the page's error naming it, and neither `read` nor `cat-file --batch` is ever given that file; (2) a source file of exactly 1 MiB renders, with no error; (3) and (4) the same for `models/ownership.json`, whose error is in the Ownership panel, the structural model still drawn, and no mined proposal; (5) and (6) the same for `models/scope.json`, whose error names it and which is never read by `committed` or `_scope`. The padded files hold no newline, so the bytes committed on Windows are the bytes counted.
- Check: `python -m pytest -q tests/frontend/test_models_view.py tests/connector/test_javascript_analysis.py` → all passed
- Trailer: `Step: 2/3`

### Step 3/3: Make the docs say the page is capped

- Files: `docs/diagrams/data-flow.md` (:105 and the premise row at :139: `/models/view` refuses a file over the check's 1 MB limit, judged from git's size before the read, and shows it as an error; it still does none of the other validation; re-cited), `docs/diagrams/threat-model.md` (T04 at :274: path 2 mitigated, with the tests of step 2 as evidence, path 1 open for 7.11, and the path-1 citation re-cited to `drifter/check.py:480-494`; T04's response at :323: partly mitigated; the profile at :369-370: T04 moves from not mitigated to partly mitigated, 17 and 19), `docs/state/WORK-ITEMS.md` (the new row W7-17, the Next action line). `data-flow.md` is protected (ask): its edit goes through the permission prompt (R4). Any spec line found untrue is fixed in the same step (R2); none is known (`grep -n "models/view" docs/base/specifications.md` finds only the deadline line, :709).
- Check: `git grep -n -e "applies no 1 MB limit" -e "no size limit" -- docs/diagrams/data-flow.md docs/diagrams/threat-model.md` → prints nothing
- Trailer: `Step: 3/3`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E25" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The new tests pass: `python -m pytest -q tests/connector/test_fetch.py tests/frontend/test_models_view.py tests/connector/test_javascript_analysis.py` → all passed
6. The check's reading is untouched: `git diff --stat main...HEAD -- Source/drifter/` → prints nothing; and `bash -c 'diff <(git show main:Source/GitHub_Connector/fetch.py | sed -n "/    def read(/,/    def log(/p") <(sed -n "/    def read(/,/    def log(/p" Source/GitHub_Connector/fetch.py)'` → prints nothing (`read` and `_blobs` unchanged)
7. The graded routes are untouched: `git diff --stat main...HEAD -- Source/GitHub_Connector/analysis.py Source/GitHub_Connector/rules.py Source/GitHub_Connector/runs.py Source/GitHub_Connector/schemas.py` → prints nothing; and `python -m pytest -q -rs tests/connector/test_golden.py tests/connector/test_model_golden.py tests/connector/test_contract_errors.py tests/tester/test_pod_suite_in_process.py` → all passed, no `SKIPPED` line
8. The whole suite: `python -m pytest -q` → 0 failed, except the four that fail on `main` on Windows too: `test_a_closed_stdout_exits_2_with_one_line`, two `test_deadline` tests and `test_glob_cost`
9. Lint: `ruff check` → `All checks passed!`
10. Imports: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`; and `git diff --stat main...HEAD -- .importlinter` → prints nothing
11. No contract change: `git diff --stat main...HEAD -- docs/contract/` → prints nothing
12. T04 says path 2 is mitigated: `git grep -n "^| T04" -- docs/diagrams/threat-model.md` → the threat row names the step 2 tests as path 2's evidence and cites `drifter/check.py:480-494`; the response row says partly mitigated
13. The data-flow model is true: `git grep -n -e "applies no 1 MB limit" -e "no size limit" -- docs/diagrams/data-flow.md` → prints nothing

## Open questions

- Does the page's existing note (`Not checked for drift — …`, `api.py:225-226`, `model_viewer.py:149-151`) satisfy PAGE-1 for an over-limit source file or `scope.json`, given that the structural and behavioral panels then read "No … in this folder"? The draft keeps the note, the mechanism the 7.17 card names, and gives a per-panel error only to `ownership.json`, the one committed file the page draws.
- Should `committed` keep reading all four `/models` files? The route uses only `ownership.json` and `scope.json` (`api.py:193-197`); an over-limit committed `structural.json` or `behavioral.json` is then sized, not read, and its error dropped with the file, as the file itself is today. The draft does not narrow `committed`'s reads.

## Review

Not yet reviewed.
