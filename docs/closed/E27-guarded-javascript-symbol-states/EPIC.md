# E27: Mine guarded JavaScript Symbol state transitions

Status: closed · Owner: Barshan

W-row: W5-3-JS follow-up in `docs/state/WORK-ITEMS.md` · Branch: `E27-guarded-javascript-symbol-states`

## Goal

Recover the p-cancelable workflow's three transitions from the pinned JavaScript benchmark while retaining the two Redux transitions and producing no extra transitions. Recognize calls that pass a known Symbol state into a private method that writes it after checking the current private field. Keep the existing model format and shared generator. The ws workflow requires separate analysis of state constants and effects across methods and callbacks.

## Relies on

- Epic E08, `docs/closed/E08-javascript-extraction/EPIC.md`, supplies the JavaScript adapter and shared miner.
- Models: `docs/diagrams/model-seam.md` (reads).
- Rulings: O4, keep the shared behavioral model for Python and JavaScript.
- Invariants: INV-1 (reads), deterministic IDs and output.

## Steps

### Step 1/1: Mine the private method's guarded writes

- Files: `Source/models/javascript_model.py`, `Source/models/behavioral_model.py`, `tests/behavioral/test_javascript_symbol_states.py`, `docs/base/behavioral.md`, `docs/research/javascript_behavioral_coverage.py`.
- Check: `python -m pytest -q tests/behavioral tests/languages tests/structural tests/common` passes, including offline tests for direct and lexical arrow calls and for unsupported calls and shadowed names.
- Trailer: `Step: 1/1`

## Done criteria

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` prints `success`.
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` is empty because the spec delegates mining rules to `docs/base/behavioral.md` and the model format stays the same.
3. No open row for this Epic: `git grep -n E27 -- docs/decisions/OPEN-DECISIONS.md` prints nothing.
4. The human accepts after the checks pass.
5. `python docs/research/javascript_behavioral_coverage.py` reports 5/9 transitions found, zero extra.

## Open questions

- How narrow is the recognition? Read a single strict equality guarding a single assignment in a private instance method. Resolve both states from the same module-level frozen table of Symbols with distinct literal values. Follow direct calls on the same receiver, including arrow functions that inherit that receiver. Skip unresolved arguments, shadowed names and nested scopes that rebind `this`. The benchmark isolates this pattern in `docs/research/javascript_behavioral_coverage.py:41`, and the element rule in `docs/diagrams/model-seam.md:20` keeps the analysis static.
- Which function owns the transition? Use the private method where the write occurs, following the trigger rule in `docs/base/behavioral.md:49`. The adapter already emits private methods as class members, and the shared miner derives the trigger ID from those members (`Source/models/javascript_model.py:341`, `Source/models/behavioral_model.py:141`).

## Review

RATIFY · design-reviewer at b968acf · 2026-12-11

- The pinned JavaScript benchmark scores two Redux edges, three guarded p-cancelable edges and four ws edges. The new rule targets the three p-cancelable edges and reuses the current state and transition representation (`docs/research/javascript_behavioral_coverage.py:29`, `docs/base/behavioral.md:44`).
- The model seam leaves mining rules to the generator, and the specification delegates those rules to the behavioral format document. The change requires no new boundary, invariant, diagram or schema. The shared generator remains in place, consistent with O4, and the broader choice in N2 remains open (`docs/diagrams/model-seam.md:5`, `docs/base/specifications.md:235`, `docs/invariants/INVARIANTS.md:16`).
- The work queue links the new Epic, the filled-copy check found no placeholders, and the planned step names the files, regression command and trailer (`docs/state/WORK-ITEMS.md:20`).

## Audit

The audit ran on a clean checkout of the implementation head `b168164`. CI passed at that commit. [PR #104](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/104) · [CI run 48899924841](https://github.com/MuhammadSban/DocumentationModelDrifter/actions/runs/48899924841)

- The specification diff was empty and the open decisions log had no E27 entry.
- The pinned JavaScript benchmark recovered 5 of 9 transitions with zero extras.

The closeout PR tracks human acceptance. [closeout PR #115](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/115)
