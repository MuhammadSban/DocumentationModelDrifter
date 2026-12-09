# E21-c: Is a push that lowers verbosity without running drifter update red?

ID: E21-c · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Red. When the head's verbosity is below the base's, the check makes both comparisons: the head's code at the base's level against the base's committed structural model (E21-a), and the head's code at the head's own level against the head's committed structural model, as for every push. Either one differing is red. A level lowered in `scope.json` without regenerating the models stays drift by itself, and a hand edit to `structural.json` in the same push is caught.

## Forecloses

Not: running only the base-level comparison when the level drops.
Not: changing `specifications.md:326-327` or `tests/drifter/test_cli.py:1456` to call a level drop without an update green.

## Context

The design review of E21 at `fbcf600` found that the base-level comparison alone would let a push that lowers the level without `drifter update` exit 0, against the spec line and test 1456, and would let a hand edit to `structural.json` through. The options were red, with both comparisons, or green, with only the base-level one. Detail: `docs/epics/E21-scope-judged-from-base/EPIC.md`, Review, Q4.
