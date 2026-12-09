# E25: Cap what /models/view reads

Status: ratified · Owner: Kaan

W-row: W7-17 in `docs/state/WORK-ITEMS.md` · Branch: `E25-models-view-cap`

**Decided by the human, 2026-12-09:** Phase 6 build order step 7.17 is Epic work, not a small change, because it makes two lines of `docs/diagrams/data-flow.md` untrue (:105, :139). **Also decided by the human, 2026-12-09: no pull request.** Once the audit passes, CI is green on the branch's last commit and the human accepts, the branch goes to `main` directly on the human's word, instead of through the one PR that `docs/epics/README.md` and R7 describe. Every remote write (each push, and the move to `main`) still waits for the human's word.

## Goal

Close path 2 of threat T04 (High): the console's models page, `GET /models/view`, reads every file it needs at a commit with no size cap, so a 99 MB file of zeros, about 100 KB to push, is held in memory whole. When this Epic closes, the page refuses any file over the check's existing limit, `MAX_FILE_BYTES = 1024 * 1024` (`Source/drifter/check.py:40`), at the same edge as the check (`len > MAX_FILE_BYTES`, `check.py:488`: exactly 1 MiB passes, 1 byte over fails). The size is judged from git before the bytes are read into memory: after the one batch fetch, `git cat-file --batch-check` gives each blob's size, and only blobs within the limit are read with `cat-file --batch`. The download itself still happens (the clone is blobless and git has no size before it, `fetch.py:64-68`), so "not read" means not read into the process's memory. This covers all three reads of `Source/Frontend/model_drift.py`: the in-scope source files (`snapshot`, :60), the `/models` files (`committed`, :93) and `scope.json` (`_scope`, :109). A file over the limit shows as an error on the page that names it (ruling PAGE-1); the page never crashes, and the file is never left out silently: `committed` does not drop it and `_scope` does not fall back to `DEFAULT_SCOPE` for it. The check (`POST /system/analyze`), `Comparison.read` and `check._read_files` do not change; path 1 of T04 stays open for step 7.11. No contract change, no new number (so no D7.3 ruling), no new import exception.

Not in this Epic, flagged for the human: `committed` still leaves out a `/models` file that is within the limit but not valid JSON (`model_drift.py:96-99`), which PAGE-1 also forecloses ("Not: a broken file left out silently, as today"). This Epic's per-panel error makes that fix two lines; it is left out because the step does not ask for it.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written. Line numbers are at `21839c1`.

- Models: `docs/diagrams/data-flow.md` changes (:105, "it applies no 1 MB limit"; :139, the premise row "with its own decoding and no size limit"); `docs/diagrams/dependency.md` changes (:95, `drifter.check`'s public names gain `MAX_FILE_BYTES`, which `Frontend.model_drift` now reads; :97, `model_drift`'s public names gain `FileTooLarge`, which `GitHub_Connector.api` now catches; no import between packages is added, and `fetch`'s methods are not listed, :96); `docs/diagrams/behavior.md` reads (it draws `POST /system/analyze` and the CLI; `/models/view` appears only in the slot-wait limit at :147, which stays true; its endings are not modeled there); `docs/diagrams/threat-model.md` changes (level 8: T04 at :274, its response at :323, the threat profile at :369-370, and T04's stale path-1 citation `drifter/check.py:398-406`, which is `:480-494` today).
- Rulings: PAGE-1 (a broken or over-limit file shows as a visible error naming it, the models that are fine still drawn; not a failed request, not a silent leave-out, no error for a missing file). Open decision not needed: D7.3 (`docs/decisions/OPEN-DECISIONS.md:17`, the numbers for step 7.11's caps), since this Epic adds no number.
- Invariants: INV-3 reads (imports follow the module map; `lint-imports` stays at 5 kept, 0 broken, with no new ignore line; `Frontend.model_drift -> drifter.check` is already ignored, `.importlinter:47`, so reading `MAX_FILE_BYTES` uses that edge); INV-1 reads (determinism of the check's answer; the check is not touched).

## Steps

One commit per step, made after the step's check passes.

### Step 1/3: Give the hosted reader git's sizes, test first

- Files: `tests/connector/test_fetch.py` (one new test, written first and seen failing), `Source/GitHub_Connector/fetch.py`.
  - `Comparison.sizes(paths, commit=None) -> dict[str, int]`, a new method placed directly above `def read(`, so that `read` and `_blobs`, from `def read(` to `def log(`, stay byte-identical (Done 6). It lists the tree at the commit and refuses an unknown path as `read` does, downloads the blobs with the same one batch fetch, then runs `git cat-file --batch-check` with `GIT_NO_LAZY_FETCH=1` and maps each path to git's size. A `missing` answer is the batch having failed: `AnalysisError(ANALYSIS_FAILED, ...)`, as in `_blobs`. `read` and `_blobs` are not edited, so `/system/analyze` reads exactly as before. A later `read` of the same blobs runs a second fetch command that sends nothing to the server, since git skips a fetch whose objects are all present (probe on git 2.50, 2026-12-09: 0 `want` lines).
  - Test `test_sizes_come_from_git_without_reading_the_bytes`: on the `served` fixture, `sizes` returns each blob's length, at head and at the base, and no `cat-file --batch` runs during the call (only `--batch-check`), counted by wrapping `_Git.run`.
- Check: `python -m pytest -q tests/connector/test_fetch.py` → all passed, one more test than on `main`
- Trailer: `Step: 1/3`

### Step 2/3: The page refuses a file over the limit and says so, test first

- Files: `tests/frontend/test_models_view.py` (six new tests, written first and seen failing), `tests/connector/test_javascript_analysis.py` (its fake `Reader` gains `sizes`, which the page now calls), `Source/Frontend/model_drift.py`, `Source/Frontend/model_viewer.py`, `Source/GitHub_Connector/api.py` (inside `models_view` only).
  - `model_drift.py`: reads `MAX_FILE_BYTES` from `drifter.check` (the existing ignored edge). A new `FileTooLarge(SnapshotFailed)`, so every existing `except SnapshotFailed` still catches it. A private `_read(reader, paths, commit)` asks `reader.sizes` first and raises `FileTooLarge(f"{commit[:7]}: {path} is {size} bytes, over 1 MB")` for the first path in path order over the limit, before `reader.read` is called; `snapshot` and `_scope` read through it, so an over-limit source file or `scope.json` is never read, never crashes the route and never takes `_scope`'s `DEFAULT_SCOPE` fallback. `committed` asks `reader.sizes` for the files present, reads only those within the limit, and returns `(found, too_large)`, where `too_large` maps a file name to a message in the check's words, such as `models/ownership.json is 1048577 bytes, over 1 MB`.
  - `api.py`, `models_view`: takes `committed`'s two results and keeps both to `OWNERSHIP_FILE` and `SCOPE_FILE`, as today. An over-limit `ownership.json` is not replaced by a mined proposal (it is present, so the page must not say it has none). An over-limit `scope.json` is not replaced by `check.default_scope` in what the page draws, so the Ownership panel is drawn untrimmed, as the viewer does for any page without a scope (`model_viewer.py:699-706`: "the viewer never guesses what counts as code"); the page's level and volatility are still read from the default scope (`api.py:208-211`), since the route needs a number, and the panels' error says why the models are missing. When the head's snapshot raises `FileTooLarge`, its message is the error of the structural and behavioral panels (PAGE-1, where that model would be) as well as the note; when only the base's does, the head's models are drawn and the note alone says why the chips are not checked (`model_viewer.py:144-151`). Any other `SnapshotFailed` (no files in scope, a parse failure) is drawn as today. The errors are passed to `render`.
  - `model_viewer.py`: `render` and `fragment` take `errors: dict[str, str] | None = None`; a model whose file is in `errors` is drawn as a panel with the error naming the file, where that model would be (PAGE-1), instead of the model or the "No … in this folder" line.
  - Tests, each through the route on a bare repository, as the existing `view` fixture does, with a spy on `Comparison.read` and on the input of every `cat-file --batch` call: (1) a source file 1 byte over 1 MiB gives the error naming it in the Structural and the Behavioral panel, no "No … in this folder" line, and neither `read` nor `cat-file --batch` is ever given that file; (2) a source file of exactly 1 MiB renders, with no error; (3) and (4) the same for `models/ownership.json`, whose error is in the Ownership panel, the structural model still drawn, and no mined proposal; (5) and (6) the same for `models/scope.json`: over the limit, its error names it in the Structural and the Behavioral panel, the Ownership panel is still drawn and untrimmed (a committed ownership rule for `README.md`, a path the default scope would trim, shows in it), the levels note names the default scope's level (`check.verbosity_of(check.default_scope(...))`), and it is never read by `committed` or `_scope`. The padded files hold no newline, so the bytes committed on Windows are the bytes counted.
- Check: `python -m pytest -q tests/frontend/test_models_view.py tests/connector/test_javascript_analysis.py` → all passed
- Trailer: `Step: 2/3`

### Step 3/3: Make the docs say the page is capped

- Files: `docs/diagrams/data-flow.md` (:105 and the premise row at :139: `/models/view` refuses a file over the check's 1 MB limit, judged from git's size before the read, and shows it as an error; it still does none of the other validation; re-cited), `docs/diagrams/threat-model.md` (T04 at :274: path 2 mitigated, with the tests of step 2 as evidence, path 1 open for 7.11, and the path-1 citation re-cited to `drifter/check.py:480-494`; T04's response at :323: partly mitigated; the profile at :369-370: T04 moves from not mitigated to partly mitigated, 17 and 19; the note for step 7.11 at :400 keeps its text, which is the human's, and gains one sentence: since E25 `/models/view` has the per-file cap, so 7.11 adds to it only what D7.3 adds beyond a per-file cap, the total under option b), `docs/diagrams/dependency.md` (:95 gains `MAX_FILE_BYTES`, :97 gains `FileTooLarge`), `docs/state/WORK-ITEMS.md` (update the row W7-17, added by the draft, adding `dependency.md` to its Touches, and the Next action line). `data-flow.md` and `dependency.md` are protected (ask): their edits go through the permission prompt (R4). Any spec line found untrue is fixed in the same step (R2); none is known (`grep -n "models/view" docs/base/specifications.md` finds only the deadline line, :709).
- Check: `git grep -n -e "applies no 1 MB limit" -e "with its own decoding and no size limit" -e "has no size limit at all" -- docs/diagrams/data-flow.md docs/diagrams/threat-model.md` → prints nothing (T12's "with no size limit", `threat-model.md:282`, is another threat and stays)
- Trailer: `Step: 3/3`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD, after `git fetch origin`. The lines compare with `origin/main`, since the local `main` ref lags it.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat origin/main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E25" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The new tests pass: `python -m pytest -q tests/connector/test_fetch.py tests/frontend/test_models_view.py tests/connector/test_javascript_analysis.py` → all passed
6. The check's reading is untouched: `git diff --stat origin/main...HEAD -- Source/drifter/` → prints nothing; and `bash -c 'diff <(git show origin/main:Source/GitHub_Connector/fetch.py | sed -n "/    def read(/,/    def log(/p") <(sed -n "/    def read(/,/    def log(/p" Source/GitHub_Connector/fetch.py)'` → prints nothing (`read` and `_blobs` unchanged)
7. The graded routes are untouched: `git diff --stat origin/main...HEAD -- Source/GitHub_Connector/analysis.py Source/GitHub_Connector/rules.py Source/GitHub_Connector/runs.py Source/GitHub_Connector/schemas.py` → prints nothing; and `python -m pytest -q -rs tests/connector/test_golden.py tests/connector/test_model_golden.py tests/connector/test_contract_errors.py tests/tester/test_pod_suite_in_process.py` → all passed, no `SKIPPED` line
8. The whole suite: `python -m pytest -q` → 0 failed, except `test_a_closed_stdout_exits_2_with_one_line` (fails on `origin/main` on Windows, CLI-1's known gap). `test_the_models_view_stops_at_the_deadline` must pass. The timing-dependent `test_glob_cost` and the other five tests of `tests/connector/test_deadline.py` are excused only if the same test also fails at `origin/main` in a run on the same machine (at ffe60b8 all of them passed locally)
9. Lint: `ruff check` → `All checks passed!`
10. Imports: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`; and `git diff --stat origin/main...HEAD -- .importlinter` → prints nothing
11. No contract change: `git diff --stat origin/main...HEAD -- docs/contract/` → prints nothing
12. T04 says path 2 is mitigated: `git grep -n "^| T04" -- docs/diagrams/threat-model.md` → the threat row names the step 2 tests as path 2's evidence and cites `drifter/check.py:480-494`; the response row says partly mitigated
13. The data-flow model is true: `git grep -n -e "applies no 1 MB limit" -e "no size limit" -- docs/diagrams/data-flow.md` → prints nothing
14. The module map names the two new public names: `git grep -n -e "MAX_FILE_BYTES" -e "FileTooLarge" -- docs/diagrams/dependency.md` → the `drifter` row and the `Frontend` row

## Open questions

- Does the page's existing note (`Not checked for drift — …`, `api.py:225-226`, `model_viewer.py:149-151`) satisfy PAGE-1 for an over-limit source file or `scope.json`, given that the structural and behavioral panels then read "No … in this folder"? The draft keeps the note, the mechanism the 7.17 card names, and gives a per-panel error only to `ownership.json`, the one committed file the page draws. **Answer: no.** PAGE-1 names this case in its question ("an in-scope source file is over the core's 1 MB limit") and rules "a visible error naming the broken file where that model would be"; when the head's snapshot fails, the structural and behavioral models are the ones not drawn, so their panels must carry the error naming the file instead of "No … in this folder" (`model_viewer.py:838-842`), which is untrue for a file that is present. A failure at the base only leaves the head's models drawn, and the note (`model_viewer.py:144-151`) is enough there. (RULED PAGE-1)
- Should `committed` keep reading all four `/models` files? The route uses only `ownership.json` and `scope.json` (`api.py:193-197`); an over-limit committed `structural.json` or `behavioral.json` is then sized, not read, and its error dropped with the file, as the file itself is today. The draft does not narrow `committed`'s reads. **Answer: keep the four reads as drafted.** The page never draws a committed `structural.json` or `behavioral.json`: the route keeps only `ownership.json` and `scope.json` (`api.py:193-197`) and draws the regenerated models (`api.py:219-220`), so no panel of theirs exists for PAGE-1 to put an error in, and narrowing `committed` is a change the step does not need (CLAUDE.md, house rule "Surgical changes"). (`Source/GitHub_Connector/api.py:193-197`, `:219-220`)

## Review

REVISE · design-reviewer at 10ce82d · 2026-12-09

- Step 3's check can never print nothing: `git grep -n -e "applies no 1 MB limit" -e "no size limit" -- … docs/diagrams/threat-model.md` at 10ce82d also matches T12, `threat-model.md:282` ("`resp.read()`, with no size limit"), a different threat that must stay. Narrow the check (e.g. grep only `data-flow.md` for both phrases, and `threat-model.md` only for "applies no 1 MB limit" or for the T04 row's "has no size limit at all"), with the output that means done. (`EPIC.md:48`; `docs/diagrams/threat-model.md:282`)
- Done line 6 compares everything from `    def read(` to `    def log(` in `fetch.py`, which today spans `read` and `_blobs` (`fetch.py:89-137`); Step 1 places `sizes` only "beside `read`". If `sizes` is written after `read` or after `_blobs`, Done 6 fails though `read` and `_blobs` are untouched. Step 1 must name the place outside that span (e.g. directly above `def read(`). (`EPIC.md:30`, `:65`; `Source/GitHub_Connector/fetch.py:89`, `:113`, `:137`)
- Failing claim: "this Epic adds no public name" (`EPIC.md:19`; `DESIGN.md:16`, "no public name … is added"). Step 2 makes `Frontend.model_drift` import `MAX_FILE_BYTES` from `drifter.check`, and that name is not in `drifter`'s public-name row (`docs/diagrams/dependency.md:95`); today only `check.py` uses it (`grep -rn MAX_FILE_BYTES Source tests`). Either add `MAX_FILE_BYTES` to that row in Step 3 and list `dependency.md` as changed (R6), or correct the claim. (`docs/diagrams/dependency.md:95`)
- Open question 1, settled by PAGE-1: the note alone does not satisfy it. Step 2 must draw the error naming the file in the structural and behavioral panels when the head's snapshot fails over the limit (a source file or `scope.json`), instead of the "No … in this folder" line, and tests (1) and (5) must assert the error in those panels. (RULED PAGE-1; `Source/Frontend/model_viewer.py:838-842`)
- Over-limit `scope.json` is not fully specified: `committed` leaves it out of what it found, so `api.py:206` falls back to `check.default_scope(cmp.tree())`, and the page then names a committed level and volatility (`api.py:208-211`) and trims ownership (`model_viewer.py:699-706`) by a scope the repository did not declare. Step 2 must say what `models_view` does in that case (keep the fallback and say so, or not) and test (5) must assert it. (`Source/GitHub_Connector/api.py:206-211`)
- "Rulings: … D7.3 reads": D7.3 is not a ruling; it is an open row with no file in `RULED/`. List it as an open decision this Epic does not need. (`EPIC.md:20`; `docs/decisions/OPEN-DECISIONS.md:17`)
- DESIGN premise "`grep -rn "models/view" Source docs/contract` finds only `api.py:170`, `index.html` and `ui.py`" fails: it also finds `Source/Frontend/README.md:11`. The conclusion (no grader or tester calls the route) still holds; correct the premise row. (`DESIGN.md:34`; `Source/Frontend/README.md:11`)

Holding, checked at 10ce82d against `origin/main` 21839c1: filled-copy check prints nothing for both files; `check.py:40` (`MAX_FILE_BYTES = 1024 * 1024`), `:488` (`len > MAX_FILE_BYTES`), `:480-494` (`_read_files`), `:406-415` (`read_sources`, no size test on `/models`); `model_drift.py:60`, `:93`, `:96-99`, `:109`, `:110-112`; `api.py:193-203`, `:215-228`; `model_viewer.py:144-151`; `fetch.py:64-68`, `:89-111`, `:113-135`, `_clone` with `--filter=blob:none` at `:282-286`; `.importlinter:36-47` (ignore at `:47`); `data-flow.md:105`, `:139`; `behavior.md:147`; `threat-model.md:274`, `:323`, profile `:369-370` (18 not, 18 partly, so 17 and 19 after); `specifications.md:709` is the only `models/view` line; `test_javascript_analysis.py:20-37` (`Reader`, no `sizes`) and `:203-209`; `served` and `view` fixtures exist. Git premises re-probed on git 2.50.0.windows.2 in a blobless clone of a local bare repository: before the batch fetch `--batch-check` answers `missing`; after it, `blob 1048577` and `blob 2`, and `missing` for an absent id; a repeated batch fetch sends 0 `fetch> want` lines. The two decisions of 2026-12-09 (Epic work; no PR, the human waiving R7's PR) are the human's word and contradict no higher level.

Revised at the next `Step: plan` commit for every finding above: Step 3's check narrowed; `sizes` placed above `def read(`; `MAX_FILE_BYTES` and `FileTooLarge` added to `dependency.md` in Step 3 and Done 14; the head's over-limit error drawn in the structural and behavioral panels; the over-limit `scope.json` case specified; D7.3 moved out of the rulings; the DESIGN premise corrected; the Done lines compare with `origin/main`. A new reviewer runs.

Not blocking: the local `main` ref is `8bbe3ca`, 15 commits behind `origin/main`; the Done lines' `origin/main...HEAD` need `main` fast-forwarded first or `origin/main` read for `main`. Step 3 says "the new row W7-17", which the draft commit already added (`docs/state/WORK-ITEMS.md:285`); "update" is meant. `test_the_models_view_stops_at_the_deadline` (`tests/connector/test_deadline.py:183-194`) gives git 1 s on a real clone and the page now runs more git calls; CI (Done 1, 8) covers it.

REVISE · design-reviewer at ffe60b8 · 2026-12-09

- The first review's over-limit `scope.json` finding is only half resolved. Step 2 now specifies the behavior: ownership is drawn untrimmed, and the level and volatility come from the default scope. Test (5) still asserts only the panel errors, that the Ownership panel is drawn, and that the file is never read. Test (5) must also assert the chosen behavior: a path that the default scope would trim still shows in the Ownership panel, and the levels note names the level from the default scope. (`EPIC.md:39`, `:41`; `Source/GitHub_Connector/api.py:206-211`; `Source/Frontend/model_viewer.py:699-706`)
- Step 3 records T04's path 2 as mitigated, but it leaves out `threat-model.md:400`, which says "step 7.11 must cover both readers, the check's and `/models/view`'s". After this Epic, that line is stale under D7.3 option a (the per-file cap on `/models/view` is already done) and only partly true under option b (only the total cap is left for `/models/view`). Step 3 must name `:400` and either reword it (for example: the per-file cap on `/models/view` is done by 7.17, and a total cap under D7.3 b still covers both readers) or say why it stays true. (`docs/diagrams/threat-model.md:400`; `docs/decisions/OPEN-DECISIONS.md:17`)
- Done 8 excuses "two `test_deadline` tests" without naming them. The test this Epic is most likely to break is one of that file's tests: `test_the_models_view_stops_at_the_deadline` (`tests/connector/test_deadline.py:185-196`) assumes all git work finishes within 1 s, and the page now runs more git calls. At ffe60b8, `python -m pytest -q tests/connector/test_deadline.py` gave `6 passed` on this machine, so as written the excuse could hide a new failure. Done 8 must name the two tests by function name, so an auditor can tell a known failure from a regression. (`EPIC.md:67`)

Holding, checked at ffe60b8 against `origin/main` 21839c1:
- **Earlier findings resolved:** (1) Step 3's check (`EPIC.md:48`) now matches data-flow `:105`, `:139` and threat-model `:274` and not T12 `:282`. (2) `sizes` is placed above `def read(`; Done 6's `diff` prints nothing at HEAD, and `def read(` (`fetch.py:89`) and `def log(` (`:137`) each occur once. (3) `MAX_FILE_BYTES` and `FileTooLarge` are added to `dependency.md` `:95` and `:97` in Step 3 and Done 14; neither is there today. (4) The head's over-limit error is drawn in the panels, as PAGE-1 requires. (6) D7.3 is listed as an open decision. (7) The DESIGN premise now names `Source/Frontend/README.md:11`, and the grep confirms it.
- **Filled-copy check:** prints nothing for `EPIC.md` or `DESIGN.md`.
- **Cited lines in `Source/`:**
  - `check.py:40`, `:488`, `:480-494`, `:406-415`
  - `model_drift.py:60`, `:93`, `:96-99`, `:109`, `:110-112`
  - `api.py:193-203`, `:206-211`, `:215-228`
  - `model_viewer.py:144-151`, `:699-706`, `:838-842`
  - `fetch.py:64-68`, `:89-135`, `_clone` `--filter=blob:none` at `:285`
  - `.importlinter:47`
- **Cited lines in `docs/`:**
  - `data-flow.md:105`, `:139`
  - `dependency.md:95-97`
  - `behavior.md:147`
  - `threat-model.md:274`, `:323`, profile `:369-370` (18 not mitigated and 18 partly, so 17 and 19 after)
  - `specifications.md:709`, the only `models/view` line
  - `OPEN-DECISIONS.md:17`
- **The three reads:** `model_drift` is called only by `api.py:195`, `:219`, `:223` and `tests/connector/test_javascript_analysis.py:205`. `proposed_ownership` reads history only (`check.py:535-538`), so the page reads blobs in three places, as claimed. `render`'s other callers (`model_viewer.py:858`, `tests/frontend/test_models_view.py:409`) are unaffected by an optional `errors`.
- **Git premises, re-probed** on git 2.50.0.windows.2 in a blobless clone under the jobs tmp dir:
  - before the batch fetch, `--batch-check` answers `missing`
  - after it, `blob 1048577` and `blob 2`, and `missing` for an absent id
  - a repeated batch fetch sends 0 `fetch> want` lines
- **Baseline at HEAD:**
  - `ruff check`: `All checks passed!`
  - `lint-imports`: `Contracts: 5 kept, 0 broken.`
  - Done 3: `git grep` prints nothing
  - Done 6, 7, 10, 11: each `git diff --stat` prints nothing
  - Done 7's pytest: 53 passed, no SKIPPED
  - Done 5's files: 65 passed
- **Open questions:** both end with a sourced answer (RULED PAGE-1; `api.py:193-197`, `:219-220`), and I checked both sources. No question needs a row in `OPEN-DECISIONS.md`.
- **The human's two decisions of 2026-12-09:** Epic work, and no PR in place of R7's single PR. Both are the human's word.

Not blocking: DESIGN premise row 7 cites `fetch.py:280-286` for `_clone`, but `_clone` is `:282-293` (the filter is at `:285`). The W7-17 row's file list leaves out `docs/diagrams/dependency.md`; Step 3's update of the row can add it.

Revised at the next `Step: plan` commit for the second review's findings: test (5) asserts the untrimmed Ownership panel and the default scope's level; Step 3 adds a sentence to the 7.11 note at `threat-model.md:400`; Done 8 names the deadline test that must pass and excuses the others only against `origin/main`; the `_clone` citation and the W7-17 Touches are fixed. A new reviewer runs.

RATIFY · design-reviewer at 1c35289 · 2026-12-09

- No blocking finding. All three findings of the second review are resolved. (1) Test (5) now asserts the chosen behavior. The Ownership panel is untrimmed, shown by a rule for `README.md`: the default scope trims that path, since with no JavaScript in the tree `default_scope` is `DEFAULT_SCOPE`, `include` `**/*.py` (`check.py:37`, `:306-312`; `model_viewer.py:699-706`). The levels note names `verbosity_of` of the default scope (`api.py:206-211`). (`EPIC.md:41`) (2) Step 3 names `threat-model.md:400` and adds one sentence there that holds under both D7.3 options (`OPEN-DECISIONS.md:17`). (`EPIC.md:47`) (3) Done 8 names `test_the_models_view_stops_at_the_deadline` (`test_deadline.py:185`), which must pass. It excuses the file's other five tests and `test_glob_cost` only against a failing `origin/main` run on the same machine. The file has six tests (`grep -n "^def test_" tests/connector/test_deadline.py`). (`EPIC.md:67`)

Holding, checked at 1c35289 against `origin/main` 21839c1 (`git diff --stat` shows only the two Epic files, `docs/README.md` and `docs/state/WORK-ITEMS.md`):
- **Filled-copy check:** `git grep --untracked -n "<[^>]*>"` prints nothing for `EPIC.md` or `DESIGN.md`.
- **Cited lines in `Source/`:**
  - `check.py:37`, `:40`, `:216-219`, `:306-312`
  - `model_drift.py:17-26`, `:33-35`, `:49-65`, `:86-100`, `:103-112`
  - `api.py:193-228`
  - `model_viewer.py:144-151`, `:699-706`, `:838-842`
  - `fetch.py:89-135`; `_clone` at `:282-293`, filter at `:285`
- **Cited lines in `docs/`:**
  - `data-flow.md:105`, `:139`
  - `dependency.md:95`, `:97`; neither `MAX_FILE_BYTES` nor `FileTooLarge` is there today
  - `behavior.md:147`
  - `threat-model.md:274`, `:323`, `:369-370`, `:400`
  - `specifications.md:143`, `:569`, `:709`: none is made untrue, since they describe the check or the deadline
- **Other readers and fakes:** `committed`'s new return shape has one caller, `api.py:195`. The only fake reader that reaches the page is `test_javascript_analysis.py:20-37`, which Step 2 lists. `test_slots.py` replaces `api.fetch` with fakes that never yield a reader, so it needs no `sizes`.
- **Step 3's check and Done 13:** at HEAD they print exactly `data-flow.md:105` and `:139`, plus `threat-model.md:274` for Step 3. They do not match T12 at `:282`.
- **Other Done lines:** Done 3 prints nothing today. In Done 12, `^| T04` matches only `:274` and `:323`.
- **Git premises, re-probed** on git 2.50.0.windows.2, in a blobless clone of a local bare repository:
  - before the batch fetch, `--batch-check` answers `missing`
  - after it, `blob 1048577` and `blob 2`, and `missing` for an absent id
  - a repeated batch fetch sends 0 `fetch> want` lines
- **Checks run at HEAD:**
  - Done 6's `diff` prints nothing
  - `ruff check`: `All checks passed!`
  - `lint-imports`: `Contracts: 5 kept, 0 broken.`
  - `git diff --stat origin/main...HEAD -- Source/ .importlinter docs/contract/ docs/base/` prints nothing
  - `pytest -q` on `test_fetch.py`, `test_models_view.py`, `test_javascript_analysis.py` and `test_deadline.py`: 71 passed
- **Steps:** each names its files, one check with its done output, and its trailer.
- **Done lines:** each is a command with its expected output, except line 4, the human's acceptance.
- **`DESIGN.md`:** it exists, as needed, because the Epic changes `data-flow.md` and `dependency.md`.
- **Open questions:** both end with a sourced answer (RULED PAGE-1; `api.py:193-197`, `:219-220`), and I checked both again. No question needs a row in `OPEN-DECISIONS.md`.
- **The human's two decisions of 2026-12-09:** Epic work, and no PR in place of R7's one PR. Both are the human's word and contradict no higher level.

Not blocking:
- **Deadline margin.** `test_the_models_view_stops_at_the_deadline` passed at HEAD in 1.75 s, against a 2.6 s bound. Its premise is that all git work ends within 1 s. The page will add a fetch and a `--batch-check` before each of its five reads (three at head, two at the base), so Step 2 should run this test on Windows before committing. Done 8 then holds it.
- **W7-17 Touches.** The last revision note says the Touches are fixed, but `WORK-ITEMS.md:285` still leaves out `dependency.md`. Step 3 adds it, as planned.
- **Earlier PAGE-1 note.** As the Epic itself flags (`EPIC.md:13`), the silent drop of a committed `/models` file that is invalid JSON (`model_drift.py:96-99`) is still foreclosed by PAGE-1 and is left for the human.
- **`test_glob_cost`.** Done 8 calls it a test, but it is the file `tests/drifter/test_glob_cost.py`.
