# E20: The pod suite and the contract errors run in CI

Status: draft · Owner: Kaan

W-row: W9-1 in `docs/state/WORK-ITEMS.md` · Branch: `E20-pod-suite-in-ci`

## Goal

When this Epic closes, CI runs the whole pod suite (T-01 to T-33, `Tester.pod_tests.run_suite`) against our own service started in process on 127.0.0.1, and fails unless it ends 30 pass, 3 skip (T-18 to T-20, by feature) and 0 fail. CI also runs the contract's error cases that today pass only in the live run (a short SHA, 400 for a malformed id, 404 for an unknown run id), and `tests/connector/test_golden.py` fails in CI when GitHub cannot be reached instead of skipping. The human needs it so that every later change to the hosted service (9.7, 5.1, 7.11) is checked against the routes the course autograder calls before Railway deploys it (Phase 6 build order step 9.1, first by the human's decision of 2026-12-08). No code under `Source/` changes: this Epic adds tests and corrects the evidence lines that called these criteria live-only.

## Relies on

- Models: `docs/diagrams/data-flow.md` reads (unchanged: the suite drives the existing routes, the same data moves); `docs/diagrams/dependency.md` reads (tests are outside the module map; nothing under `Source/` changes); `docs/diagrams/behavior.md`, `models-folder.md`, `model-seam.md`: not touched.
- Rulings: D9.4 (CI clones the fixtures live from GitHub, fails when unreachable with `CI` set, skips offline with `CI` unset); VOL-1 (strict `aligned`, which T-24 to T-31 compare); CLI-1 not touched.
- Invariants: INV-1 changes (evidence column only: `test_golden.py` no longer stays green in CI when the fixture is unreachable; the status stays DEFERRED because nothing compares two operating systems); INV-2, INV-3, INV-4 read, unchanged.
- Code read, not changed: `Source/Tester/pod_tests.py:310-399` (TESTS, `run_suite`), `Source/Tester/client.py:40-57` (the address guard applies only when `RAILWAY_PROJECT_ID` is set, so 127.0.0.1 is called in CI), `Source/GitHub_Connector/api.py:85-91` (the `RequestValidationError` handler), `Source/GitHub_Connector/analysis.py:33-48` (the 7-40 hex format checks), `Source/GitHub_Connector/fetch.py:297-310` (short SHA expansion and its 404 message), `Source/GitHub_Connector/runs.py:14` (`ANALYSIS_ID`), `Source/GitHub_Connector/settings.py:27` (`remote_base_url`, env `DRIFTER_REMOTE_BASE_URL`).
- Tests read: `tests/connector/test_model_golden.py:30-52` (how a fixture is built with `scripts/model_fixture.py`, mirrored with `uploadpack.allowFilter` and `allowAnySHA1InWant`, and served through `DRIFTER_REMOTE_BASE_URL`), `tests/connector/test_golden.py:18-27` (the silent skip).
- Contract read, not changed: `docs/contract/pod-contract.md` §4 (the test list), §5 (coverage), §6 (limits: a tester run is 600 s), §7 (error codes); `docs/contract/golden-outputs.json`, `model-golden-outputs.json`.
- Not taken: Team 16's tests suggested the in-process idea; no code is copied (their repository has no LICENSE).

## Steps

One commit per step, made after the step's check passes.

### Step 1/4: Fail the golden cases in CI when GitHub is unreachable

`test_golden.py` skips only when `CI` is unset and the fixture cannot be reached; with `CI` set (GitHub Actions sets `CI=true`) the reachability check is skipped and the cases run and fail on their own (D9.4). The skip logic moves into one helper, `tests/fixture_access.py`, that step 3 reuses. A new test runs `pytest tests/connector/test_golden.py` as a subprocess twice with GitHub made unreachable (git's `url.BAD.insteadOf` rule through `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0`, `GIT_CONFIG_VALUE_0`, so no network setting of the runner changes): with `CI=true` it must exit non-zero; with `CI` removed it must exit 0 with every case skipped.

- Files: `tests/connector/test_golden.py`, `tests/fixture_access.py` (new), `tests/connector/test_golden_in_ci.py` (new)
- Check: `pytest tests/connector/test_golden_in_ci.py -q` → `2 passed`
- Trailer: `Step: 1/4`

### Step 2/4: Add the contract error cases that pass only live today

A new test file, on the model fixture built and mirrored locally as `test_model_golden.py` does, with `DRIFTER_RUNS_DIR` in a temporary folder. Cases: the L2 commit's 7-hex short SHA answers `/system/analyze` with 200 and the same `head_commit` and `drift` as the full SHA; an unknown 7-hex SHA answers 404 `COMMIT_NOT_FOUND` with a message that asks for the full SHA; `base_commit` `"nothex!"` and `commit_id` `"xyz"` answer 400 `INVALID_REQUEST`; a missing `commit_id`, malformed JSON and an integer `commit_id` answer 400 `INVALID_REQUEST`, never 422; `GET /system/analysis/` with `an-` plus 32 zeros, `an-xyz` and `../../etc/passwd` (URL-encoded) answers 404 `ANALYSIS_NOT_FOUND`. After every error case the runs folder holds no file.

- Files: `tests/connector/test_contract_errors.py` (new)
- Check: `pytest tests/connector/test_contract_errors.py -q -rs` → every test passed, none skipped
- Trailer: `Step: 2/4`

### Step 3/4: Run the pod suite in process

A new test starts uvicorn with `GitHub_Connector.api:app` on 127.0.0.1 and a free port in a daemon thread, after mirroring `ParthGupta06/doc-tracker-fixtures` from GitHub once per module (`git clone --mirror`, with `uploadpack.allowFilter` and `uploadpack.allowAnySHA1InWant`) and building `kaan-kanadasi/doc-tracker-model-fixtures` with `scripts/model_fixture.py`, both under one remotes folder that `DRIFTER_REMOTE_BASE_URL` names. It calls `Tester.pod_tests.run_suite("http://127.0.0.1:PORT/system", a fresh UUID)` and asserts: 30 `pass`, 3 `skip` whose ids are T-18, T-19 and T-20, 0 `fail`, 0 `error`; `coverage.component` 7 of 7 and `coverage.system` 10 of 10; a code-coverage entry that is a valid measure. On a failure the message lists each test that did not pass with its message. The mirror of Team 16's fixture uses the step 1 helper: it fails with `CI` set and skips offline with `CI` unset (D9.4). The server is stopped at module end; the whole test must end well inside the suite's 600 s limit.

- Files: `tests/tester/test_pod_suite_in_process.py` (new)
- Check: `pytest tests/tester/test_pod_suite_in_process.py -q -rs` → `1 passed`, no skip, in under 300 s
- Trailer: `Step: 3/4`

### Step 4/4: Prove the guards bite and correct the evidence

Two local red runs, recorded in the W9-1 row with their commands and outputs, then undone: (a) with the `RequestValidationError` handler of `api.py:85-91` commented out, step 2's 400 cases for a missing, malformed and integer `commit_id` and step 3's T-08, T-09 and T-11 fail; (b) the unreachable-fixture run of step 1 exits non-zero with `CI=true`. Then the evidence that called these criteria live-only is corrected: INV-1's evidence column (`test_golden.py` fails in CI when the fixture is unreachable; the pod suite runs in CI; still no cross-OS check, so DEFERRED stays); `docs/base/specifications.md`, only where a line says AC-06, AC-07, AC-08 or AC-10 is checked live only (none found in the draft: R2 applies only if the build finds one); the W9-1 row marked built.

- Files: `docs/invariants/INVARIANTS.md` (approval file), `docs/state/WORK-ITEMS.md`, `docs/base/specifications.md` only if a line is found untrue (approval file)
- Check: `git grep -n "stays green, when the runner cannot reach" -- docs/invariants/INVARIANTS.md` → prints nothing
- Trailer: `Step: 4/4`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E20" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. Nothing under `Source/` changed: `git diff --stat main...HEAD -- Source/` → prints nothing
6. The golden cases fail in CI when GitHub is unreachable and skip offline otherwise: `pytest tests/connector/test_golden_in_ci.py -q` → `2 passed`
7. The contract error cases pass with nothing skipped: `pytest tests/connector/test_contract_errors.py -q -rs` → all passed, no `SKIPPED` line
8. The pod suite passes in process: `pytest tests/tester/test_pod_suite_in_process.py -q -rs` → `1 passed`, no `SKIPPED` line
9. CI ran the pod suite and the golden cases, not skipped: `gh run view $(gh run list --commit $(git rev-parse HEAD) --limit 1 --json databaseId --jq ".[0].databaseId") --log` → contains `test_pod_suite_in_process` and `test_golden`, and no `SKIPPED` line naming either file
10. The red runs of step 4 are recorded: `git grep -n "RequestValidationError" -- docs/state/WORK-ITEMS.md` → the W9-1 row names the handler, the failing tests and the date
11. Lint and imports: `ruff check` → `All checks passed!`; `PYTHONPATH=Source lint-imports` → every contract kept
12. The whole suite: `pytest -q` → 0 failed

## Open questions

1. Is a DESIGN.md needed? The Epic changes INV-1's evidence column, not the invariant's statement or status, and no boundary or model. Draft answer: no.
2. Does the in-process suite's 600 s limit hold on a GitHub runner? T-17 alone is ten analyses of a small fixture. Draft answer: measure in step 3; the check asks for under 300 s.
3. Does T-12 (nonexistent repository) answer `REPOSITORY_NOT_FOUND` when the remote is a local folder (`file://`)? `test_model_golden.py` serves only existing repositories. Draft answer: to be shown by step 3's run; if it does not, the suite fails and the Epic stops for a decision, since fixing it would touch `Source/`.
4. Should CI's `pytest` step set any variable? GitHub Actions sets `CI=true` by default, so `.github/workflows/ci.yml` needs no change. Draft answer: no change.

## Review

Not yet reviewed.
