# VOL-2: May E15 reword INV-2's Check column now that aligned is false above volatility 1?

ID: VOL-2 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Approved. E15 rewords one sentence of INV-2's Check column: "raising `volatility` lets up to 29 changed elements per model through with `aligned` true" becomes "raising `volatility` lets up to 29 changed elements per model through with `within_tolerance` true, so `drifter check` exits 0; `aligned` stays false (VOL-1)". INV-2's grade and the rest of its row are unchanged.

## Forecloses

Not: leaving INV-2 saying `aligned` true after E15.
Not: any other change to INV-2, its grade included, under this ruling.

## Context

The design review of E15 at `88cfe21` found that INV-2 (`docs/invariants/INVARIANTS.md:17`) would become untrue once `aligned` is strict (VOL-1), and rewording an invariant needs the human (`INVARIANTS.md:5`). The options were to reword that sentence or to leave it and record the gap. Detail: `docs/epics/E15-strict-aligned/EPIC.md`, Review.
