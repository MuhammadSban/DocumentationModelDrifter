# E23: Stop the CPU part of a hosted check at its deadline

Status: draft · Owner: Kaan

W-row: W6-1 in `docs/state/WORK-ITEMS.md` · Branch: `E23-deadline-in-the-core`

## Goal

Make spec §7.3's "stops each check at its deadline" true for the work after the last git call. Today a hosted check's 80 s deadline, which starts at arrival, is checked only when a git call starts (`Source/GitHub_Connector/fetch.py:174-183`) and while it waits for a slot (`Source/GitHub_Connector/analysis.py:74`). Parsing, generating, diffing and saving run with no limit, so a slow check holds one of the 2 slots past its deadline and can still save and answer a late 200. When this Epic closes, the hosted routes `POST /system/analyze`, `POST /system/generate` and `GET /models/view` hand their deadline to `drifter.check` through a context variable; the core checks it before each file it parses and before each generator call, and `/system/analyze` checks it once more just before it saves. A check past its deadline answers 500 `ANALYSIS_FAILED`, saves nothing and frees its slot. The CLI sets no deadline and behaves exactly as before. One stated limit stays: CPython cannot stop a thread, so one long parse or generator call that has started runs to its end; only the checks between files and between generator calls stop the check. The complete fix, a subprocess with a hard kill, is out of scope. This is Phase 6 build order step 5.1; its measured timings are the evidence for the report's Q5.3 and Q7.3. It does not mitigate T07 (ruling D7.1).

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/behavior.md` changes (the `Drift --> E500` edge at :54 and the `accDescr` at :12 if needed, the Failed row at :85, the limits paragraph at :90, the premises at :148 and :149, the last of which says nothing checks the deadline outside a git call); `docs/diagrams/dependency.md` changes (the public names of `drifter.check` at :94 gain `DEADLINE`, `DeadlinePassed` and `stop_at_deadline`, which `GitHub_Connector.analysis` uses; no import between packages changes); `docs/diagrams/data-flow.md` reads (its premises at :110 and :136 say where the deadline is taken and that the three routes wait under it; it draws no path for the deadline itself, so it stays as it is unless review finds a line it makes untrue); `docs/diagrams/model-seam.md` reads (`generate_one` at :40 stays the one place each generator is called; the generators' seam does not change); `docs/diagrams/threat-model.md` reads, unchanged (level 8; T06 and T07 already say "80 s in all" and "one hold does end at 80 s"; Epic E22 edits this file in parallel, and D7.1 forbids calling T07 mitigated by this).
- Rulings: D7.1 (T07 stays not mitigated; "Not: calling T07 mitigated because one hold ends at 80 s"); CLI-1 (the CLI's exit codes, which must not change).
- Invariants: INV-1 reads (determinism: no golden may move); INV-3 reads (imports follow the module map; `lint-imports` must stay green).

## Steps

One commit per step, made after the step's check passes.

### Step 1/2: Stop the core at the hosted deadline, test first

- Files: `tests/connector/test_deadline.py` (new; written first and seen failing on unchanged code, its output kept for the W-row), `Source/drifter/check.py`, `Source/GitHub_Connector/analysis.py`.
  - `check.py`: a `ContextVar` `DEADLINE` holding a `time.monotonic()` deadline, default `None`; an exception `DeadlinePassed(Exception)`, not a `DriftError` (`analysis.py:_drift` turns a `DriftError` into a saved 200 with no verdict) and not a `ParseFailed`; `stop_at_deadline()`, which raises `DeadlinePassed` when a deadline is set and has passed. It is called in the per-file loop of `_read_files` (`check.py:463-470`) and at the top of `generate_one` (`check.py:201-207`), through which every generation site goes: `_regenerate` (init, update, `POST /system/generate`), `model_differences` (up to 3 calls per model since E21) and `Frontend/model_drift.py:snapshot`. Nothing under `Source/models/` reads a clock (spec §7.1).
  - `analysis.py`: `slot_until` sets `DEADLINE` for as long as it holds the slot and resets it after, and turns `DeadlinePassed` into `AnalysisError(ANALYSIS_FAILED, "The analysis took longer than 80 s")`, the words `fetch.py:_deadline_passed` already uses. All three hosted routes run their work inside `slot_until` in the route's worker thread (`analysis.py:89`, `:152`; `api.py:192`), so all three get the deadline. `_analyze` calls `check.stop_at_deadline()` just before `runs.save`, so a run whose last generator overran is not saved as a late 200.
  - Tests, each with its numbers: (1) `test_a_check_whose_generators_overrun_stops_at_the_deadline`: each generator in `check.GENERATORS` sleeps 0.6 s, deadline 1 s; the last git call ends before the deadline; `/system/analyze` answers 500 `ANALYSIS_FAILED` within 1.5 s of arrival and no run file is saved (today: 200 after about 1.3 s). (2) `test_a_check_whose_parsing_overruns_stops_at_the_deadline`: `check.parse_files` sleeps 0.01 s per file over a local fixture of 3,000 small in-scope files, deadline 1 s; the last git call ends before the deadline; 500 within 1.5 s (today: 500 only after about 30 s, at the next git call, `reader.log()` in `read_sources`). (3) `test_generate_stops_at_the_deadline` and (4) `test_the_models_view_stops_at_the_deadline`: slow generators as in (1); 500 `ANALYSIS_FAILED` within 1.5 s. (5) Guard `test_a_check_in_time_still_answers_200`: slow generators, the default 80 s deadline; 200 and one run file saved. (6) Guard `test_no_deadline_is_set_outside_a_slot`: `check.DEADLINE.get()` is `None` before and after `slot_until`, holds the deadline inside it, and `stop_at_deadline()` with no deadline set does nothing, as in the CLI.
- Check: `python -m pytest -q tests/connector/test_deadline.py` → `6 passed`
- Trailer: `Step: 1/2`

### Step 2/2: Make the docs say what the deadline now stops

- Files: `docs/diagrams/behavior.md` (the `Drift --> E500` edge and, if it names the cases, `accDescr`; the Failed row: the deadline passing between files, between generator calls or before the save; the limits paragraph: what is checked where, and the stated limit of one call in progress; the premises at :148 and :149, re-cited, the second rewritten to say where the deadline is now checked), `docs/diagrams/dependency.md` (:94, the three new public names of `check`), `docs/base/specifications.md` (§7.3 at about :704: one sentence for the stated limit, that a single parse or generator call in progress is not interrupted; R2), `docs/state/WORK-ITEMS.md` (the W6-1 row: the measured before and after timings of tests 1 and 2, and the Next action line), and `docs/diagrams/data-flow.md` only if review or the build finds a line this Epic makes untrue. All but `WORK-ITEMS.md` are protected (ask): each edit goes through the permission prompt (R4).
- Check: `git grep -n "nothing checks the deadline outside a git call" -- docs/diagrams/behavior.md` → prints nothing
- Trailer: `Step: 2/2`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E23" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The deadline tests pass: `python -m pytest -q tests/connector/test_deadline.py` → `6 passed`
6. The goldens and the pod suite are untouched and pass, none skipped: `python -m pytest -q -rs tests/connector/test_golden.py tests/connector/test_model_golden.py tests/tester/test_pod_suite_in_process.py` → all passed, no `SKIPPED` line; and `git diff --stat main...HEAD -- tests/connector/test_golden.py tests/connector/test_model_golden.py tests/tester/test_pod_suite_in_process.py` → prints nothing
7. The whole suite: `python -m pytest -q` → 0 failed, except `tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line` on Windows (CLI-1's known gap, failing on `main` too)
8. Lint: `ruff check` → `All checks passed!`
9. Imports: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`
10. No contract change: `git diff --stat main...HEAD -- docs/contract/` → prints nothing
11. No clock in a generator: `git diff --stat main...HEAD -- Source/models/` → prints nothing
12. The CLI is untouched: `git diff --stat main...HEAD -- Source/drifter/cli.py tests/drifter/test_cli.py` → prints nothing
13. The timings are recorded: `git grep -n "W6-1" -- docs/state/WORK-ITEMS.md` → the row quotes the before and after timings of tests 1 and 2

## Open questions

- Does `docs/diagrams/data-flow.md` need a change? It names where the deadline is taken (:110) and that the three routes wait under it (:136), and draws no arrow for the deadline.
- Must the core's `DeadlinePassed` carry the same message as `fetch.py:_deadline_passed`, and is it right that `analysis.py` writes that message rather than importing the private helper?
- Is `slot_until` the right place to set the deadline and map `DeadlinePassed`, rather than each of `analyze`, `generate` and `models_view`? It is the one function all three routes already run their work inside.
- `/system/generate` and `/models/view` do CPU work after their last checked point (`write_model` of the four files; the page's `render`). Is leaving those unchecked within this Epic's stated limit?

## Review

Not reviewed yet: the design reviewer writes RATIFY or REVISE here.
