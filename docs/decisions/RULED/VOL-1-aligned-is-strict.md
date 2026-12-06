# VOL-1: Does the pod contract describe volatility on the drift field?

ID: VOL-1 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Option 3, as a code change, with no contract change. `aligned` is true only when `structural`, `behavioral` and `ownership` are all empty, as contract 2.5.0 says, at every volatility level. Volatility no longer turns `aligned`. It decides a new boolean, `within_tolerance`: true when no model carries more differences than the level tolerates and `ownership` is empty. Only Team 15's own tools show it: `drifter check` prints it beside the four contract fields and takes its exit code from it, and `drifter report` reads it. The pod contract, `/analyze` and the golden outputs do not change.

## Forecloses

Not: option 1, a contract change describing volatility, for now (it needs Team 16 and a version bump; it can come later on top of this).
Not: option 2, keeping the Team 15 deviation in spec §5.1 (the human's "for now" of 2026-11-22 is replaced).
Not: `within_tolerance`, or any other new key, in `/analyze` or anything else the pod contract covers.
Not: dropping volatility.

## Context

Above volatility 1, `aligned` could be true while `structural` or `behavioral` listed differences, against the contract's "aligned is true only when all three lists are empty". The options were 1 a contract change, 2 keep the recorded deviation, 3 a code change so that volatility no longer turns the verdict. Detail: `docs/decisions/OPEN-DECISIONS.md`, row VOL-1, and Epic E15.
