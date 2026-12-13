# E32: Check behavioral parity in Python, JavaScript and Go

Status: closed · Owner: Barshan

W-row: W5-3 behavioral parity in `docs/state/WORK-ITEMS.md` · Branch: `E32-three-language-behavioral-parity`

## Goal

Mine the same nine expected state transitions from equivalent small workflows written in Python, JavaScript and Go. The cases cover Boolean loading, cancellation and a connection lifecycle. Each language must yield all nine with zero extra pairs. The separate real-world JavaScript benchmark must still yield 9/9 with zero extras.

## Relies on

- E08, E27 and E28 provide the existing Python and JavaScript behavior. E29 provides the shared parse-once path and structural Go identities.
- Models: `docs/diagrams/model-seam.md` and `docs/diagrams/dependency.md` (changes).
- Rulings: O4 gives the new languages the shared behavioral model. O1 preserves structural IDs, including repeated Go init functions.
- Invariants: INV-1 and INV-3 (reads), deterministic model output and package boundaries.

## Steps

### Step 1/1: Normalize guarded Go statements and check the shared workflows

- Files: `Source/models/extraction.py`, `Source/models/go_statements.py`, `Source/models/languages.toml`, `Source/models/structural_model.py`, `Source/models/behavioral_model.py`, `docs/base/behavioral.md`, `docs/base/specifications.md`, `docs/diagrams/model-seam.md`, `docs/diagrams/dependency.md`, and `tests/behavioral/test_language_parity.py`.
- Check: `python -m pytest -q tests/behavioral/test_language_parity.py` passes, including exact paired expectations, state types, and cases with shadowed or unresolved values.
- Trailer: `Step: 1/1`

## Done criteria

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` prints `success`.
2. Spec and model lines updated: `git diff main...HEAD -- docs/base/specifications.md docs/base/behavioral.md docs/diagrams/model-seam.md docs/diagrams/dependency.md` describes the supported patterns and existing model format.
3. No open row for this Epic: `git grep -n E32 -- docs/decisions/OPEN-DECISIONS.md` prints nothing.
4. The human accepts after the checks pass.
5. `python -m pytest -q tests/behavioral tests/languages tests/common tests/structural tests/connector/test_model_golden.py` passes, keeping the existing structure and contract goldens.
6. `python docs/research/javascript_behavioral_coverage.py` reports 9/9 found and zero extra.

## Open questions

- What must be common across languages? The expected typed state values and directed pairs are shared. Each fixture uses its own native syntax. Each case also checks trigger scope and field identity (`docs/base/behavioral.md:46` and `:51`). The separate JavaScript benchmark remains a regression check.
- How is Go connected? Normalize ordered Go statements while the E29 parser already has the tree (`Source/models/extraction.py:89`). The existing miner records the pairs (`Source/models/behavioral_model.py:383`), using the structural method qualified name for the trigger and the receiver type for the machine. O4 calls for an inherited behavioral model after structural support (`docs/decisions/RULED/O4-behavioral-models-are-inherited.md:9`).
- How far does this reach? The new support covers direct string and Boolean writes through a recognized guard or early return (`DESIGN.md:9`–`:11`). A Go method can use an unambiguous same-file literal constant. The design treats unknown effects and shadowing conservatively. The long-term choice for N2 remains open (`docs/decisions/OPEN-DECISIONS.md:26`).

## Review

RATIFY · design-reviewer at `62d9b21` · 2026-12-12

- The shared parse and miner satisfy O4, with Go structural support already merged. This slice leaves N2 open and uses the existing version 2 Boolean state type (`Source/models/behavioral.schema.json:37`).
- O1 applies to the reused structural identities. The normalizer stays in the models layer under INV-3, and the exact parity cases and deterministic contract goldens cover INV-1 (`docs/diagrams/dependency.md:76`, `docs/invariants/INVARIANTS.md:16` and `:18`).
- The Go grammar check selects an existing conformance test (`tests/languages/test_go.py:24`). The proposed parity test checks the expected pairs and excludes extra output. The independent JavaScript benchmark covers its original inputs, and no E32 row is pending in the decision log.

## Audit

The audit ran on a clean checkout of the implementation head `0c5e4f4`. CI passed at that commit. [PR #110](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/110) · [CI run 48941004864](https://github.com/MuhammadSban/DocumentationModelDrifter/actions/runs/48941004864)

- The spec, behavioral guide and two diagrams describe the new Go patterns and existing schema. The open decisions log had no E32 entry.
- All 251 regression tests passed with the pinned Go corpus. The separate JavaScript benchmark recovered all 9 transitions with zero extras.

The closeout PR tracks human acceptance. [closeout PR #115](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/115)
