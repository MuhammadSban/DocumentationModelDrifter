# E29: Add Go structural extraction

Status: closed · Owner: Barshan

W-rows: W5-2 and W5-3 in `docs/state/WORK-ITEMS.md` · Branch: `E29-go-structural-extraction`

## Goal

Make Go the first production language on the query-based extraction path. A Go repository can initialize models, check an aligned commit and report a changed receiver-method signature as structural drift. The check reads and parses each in-scope file once. Go ships with the current structural schema and defers package imports and behavioral parity to their planned follow-ups.

## Relies on

- E14 provides the proof-of-concept Go query and Order fixture. E15 measured the language rows.
- Models: `docs/diagrams/model-seam.md`, `docs/diagrams/data-flow.md` and `docs/diagrams/dependency.md` (changes).
- Rulings: LANG-1 and LANG-2 govern rollout. O1 governs repeated `init` definitions, O2 governs syntax failures and Go test files, O3 governs import edges, and O4 puts structural support first.
- Invariants: INV-1 and INV-3 (reads), deterministic output and package boundaries.

## Steps

### Step 1/1: Route Go from extraction through the CLI and service

- Files: `Source/models/common.py`, `Source/models/extraction.py`, `Source/models/languages.toml`, `Source/models/queries/go.scm`, `Source/models/structural_model.py`, `Source/models/behavioral_model.py`, `Source/drifter/check.py`, `Source/Frontend/model_drift.py`, `pyproject.toml`, `requirements.in`, `requirements.txt`, `requirements-cli.in`, `requirements-cli.txt`, `tests/languages/test_go.py`, `tests/connector/test_deadline.py`, and the spec and models named below.
- Check: `python -m pytest -q tests/languages tests/structural tests/common tests/behavioral tests/drifter tests/connector/test_javascript_analysis.py tests/connector/test_deadline.py` passes, including a real Git round trip and one parse per input file.
- Trailer: `Step: 1/1`

## Done criteria

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` prints `success`.
2. Spec lines updated: `git diff main...HEAD -- docs/base/specifications.md docs/base/structure.md docs/diagrams/model-seam.md docs/diagrams/data-flow.md docs/diagrams/dependency.md` covers the new language, scope and extraction boundary.
3. No open row for this Epic: `git grep -n E29 -- docs/decisions/OPEN-DECISIONS.md` prints nothing.
4. The human accepts after the checks pass and the team reviews the W5-2 seam change.
5. `python -m pytest -q tests/languages/test_go.py -k 'not corpus'` passes and checks vocabulary, grammar declaration coverage, conformance to the Go Order fixture, and a structural change through the CLI.
6. `python -m pytest -q tests/languages/test_go.py -k corpus` with `DRIFTER_GO_CORPUS` pointing to checkouts of the four Go repositories pinned in the E15 corpus passes without skips through production extraction.
7. `python -m pytest -q tests/common tests/structural tests/behavioral tests/connector/test_javascript_analysis.py tests/connector/test_model_golden.py` passes with existing model expectations, including the contract goldens.

## Open questions

- What does the first production slice extract? Use the existing struct, function and receiver-method captures and the schema's module, class, function and method kinds. The signature check changes the modeled parameter names or count. Use path-based Go IDs, number repeated `init` functions under O1, and defer package imports under O3. Sources are the prototype Go query, `docs/base/structure.md`, and rulings O1 and O3.
- How is parsing shared in the first slice? Validate file syntax during ordered reads and assemble a Facts snapshot for each effective scope. The Go query yields plain definition facts. The existing Python and JavaScript parsers provide normalized syntax to the legacy generators, and their direct callers can still pass text. Sources are W5-2, `docs/diagrams/model-seam.md`, and `Source/drifter/check.py:484`.
- How is an existing scope treated? Use its committed patterns. Apply the Go defaults when proposing a scope. A Go file explicitly in scope can fail with `PARSE_FAILED`, naming the file and how to exclude it. Sources are `docs/base/specifications.md` §3.2 and ruling O2.

## Review

RATIFY · design-reviewer at 9c7be8a · 2026-12-11

- Go is in the first rollout wave, and the release prerequisite has been met. The first slice supplies structural definitions and preserves the existing model schema. The applicable rulings cover duplicate IDs, syntax failure, import edges, and the later behavioral work (LANG-1, LANG-2, O1–O4, `docs/state/WORK-ITEMS.md:241`).
- The design preserves size, encoding and syntax failure order and resolves bindings for each effective scope while sharing the underlying parsed files. Both diagram updates and the team's review before merge are included (`Source/drifter/check.py:484`, `docs/state/WORK-ITEMS.md:262`, `DESIGN.md`).
- Done criteria 5–7 require vocabulary, declaration coverage, conformance, pinned reference checkouts and contract goldens. Run the golden check with `CI=true` so an unreachable fixture fails the check (`docs/state/WORK-ITEMS.md:263`, `tests/fixture_access.py:23`).

## Audit

The audit ran on a clean checkout of the implementation head `2afb96a`. CI passed at that commit. [PR #106](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/106) · [CI run 48921224014](https://github.com/MuhammadSban/DocumentationModelDrifter/actions/runs/48921224014)

- The spec, structural guide and three diagrams describe shared parsing and Go extraction. The open decisions log had no E29 entry.
- The 8 Go fixture tests, 4 pinned Go corpus tests and 221 regression tests passed. The regression run included the contract goldens with `CI=true`.

The closeout PR tracks human acceptance and the required W5-2 seam review. PR #106 has no submitted review. [closeout PR #115](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/115)
