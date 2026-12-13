# E28: Mine JavaScript connection lifecycle transitions

Status: closed · Owner: Barshan

W-row: W5-3-JS connection lifecycle in `docs/state/WORK-ITEMS.md` · Branch: `E28-javascript-connection-lifecycle`

## Goal

Recover the four missing connection transitions in the pinned ws source and retain the five already found by E27. The benchmark should report 9/9 with zero extras. Recognize the source patterns by their syntax without using repository, class, method or state names from the fixture as rules.

## Relies on

- E08 and E27 supply the JavaScript adapter, shared generator and the current five scored transitions.
- Models: `docs/diagrams/model-seam.md` (reads, no format or generator boundary change).
- Rulings: O4 (the existing shared behavioral model).
- Invariants: INV-1 (reads, static and deterministic output).

## Steps

### Step 1/1: Resolve finite state constants and read local transition paths

- Files: `Source/models/javascript_model.py`, `Source/models/javascript_lifecycle.py`, `Source/models/behavioral_model.py`, `tests/behavioral/test_javascript_lifecycle.py`, `docs/base/behavioral.md`, `docs/research/javascript_behavioral_coverage.py`.
- Check: `python -m pytest -q tests/behavioral tests/languages tests/structural tests/common tests/connector/test_javascript_analysis.py` passes, including offline checks for all four paths and unsupported patterns.
- Trailer: `Step: 1/1`

## Done criteria

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` prints `success`.
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` is empty because the spec delegates mining rules to `docs/base/behavioral.md`.
3. No open row for this Epic: `git grep -n E28 -- docs/decisions/OPEN-DECISIONS.md` prints nothing.
4. The human accepts after the checks pass.
5. `python docs/research/javascript_behavioral_coverage.py` reports 9/9 found and zero extra.

## Open questions

- What establishes state? A constructor write identifies the class field, a direct getter reads that field, and statically resolved numeric properties identify a finite set of named states. Resolve only distinct labels from a list with no unaccounted mutations or escapes. The constructor write itself is initialization. Publish an edge only where the source is a single known state. The benchmark excludes initialization and shows where the ws constants and lifecycle are used (`docs/research/javascript_behavioral_coverage.py:4`, `docs/research/javascript_behavioral_coverage.py:53`).
- How far can a state be carried? Through direct branches and early exits, into uniquely resolved same-file calls that receive the same instance, and into explicitly registered callbacks. Re-evaluate guards inside an arrow callback. A directly bound callback can use the registration state as a possible input, and its writes have no synchronous effect on the registering code. Bound call and branch exploration. Drop state certainty on unresolved effects that directly expose the instance. These restrictions keep the analysis static and extend the existing early-exit and unknown-effect rules (`docs/diagrams/model-seam.md:20`, `docs/base/behavioral.md:67`).
- What owns the result? The class groups states for the same instance field, including changes written by a free function. Use the structural ID of the method or function containing the write as the trigger and the existing string IDs and schema (`docs/base/behavioral.md:44`, `docs/base/behavioral.md:47`, `Source/models/behavioral_model.py:376`).

## Review

RATIFY · design-reviewer at b168164 · 2026-12-11

- The pinned benchmark names four ws transitions alongside the five covered by the reducer and guarded private-method rules. The queue records E28 as a follow-up to E27. The step adds offline checks for those four paths and the Done criteria keep the pinned score and zero-extra requirement (`docs/research/javascript_behavioral_coverage.py:11`, `docs/research/javascript_behavioral_coverage.py:53`, `docs/state/WORK-ITEMS.md:21`).
- The mining stays inside the behavioral generator. Its inputs, element IDs, schema and the part boundaries in the model seam still apply, so this Epic needs no separate design file. O4 and INV-1 remain in force (`docs/diagrams/model-seam.md:5`, `docs/base/specifications.md:238`, `docs/invariants/INVARIANTS.md:16`, ruling O4).
- The filled-copy check found no placeholders. No open question requires a human ruling.

## Audit

The audit ran on a clean checkout of the implementation head `a894828`. CI passed at that commit. [PR #105](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/105) · [CI run 48901497124](https://github.com/MuhammadSban/DocumentationModelDrifter/actions/runs/48901497124)

- The specification diff was empty and the open decisions log had no E28 entry.
- The pinned JavaScript benchmark recovered all 9 transitions with zero extras.

The closeout PR tracks human acceptance. [closeout PR #115](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/115)
