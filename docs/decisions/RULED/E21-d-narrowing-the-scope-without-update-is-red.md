# E21-d: Is a push that narrows include or exclude without running drifter update red?

ID: E21-d · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Red, in its own push. When the base's and the head's `include` or `exclude` differ, the check makes both comparisons: the code in scope at the base or at the head against the committed models (D8.2 = a), and the code in scope under the head's own `scope.json` against the head's committed models, as for every push. Either one differing is red, as E21-c rules for verbosity.

## Forecloses

Not: the union of scopes alone, which lets a narrowing without `drifter update` pass and turns the next, unrelated push red.
Not: changing `specifications.md:326-327` to call such a push green.

## Context

The second design review of E21 at `8796d6c` found that with the union only, a push that adds a folder to `exclude` without regenerating exits 0 and the next push exits 1 with that folder's elements REMOVED, against `specifications.md:326-327`. The options were red, with both comparisons, or green until the next push with a stated limit. Detail: `docs/epics/E21-scope-judged-from-base/EPIC.md`, Review, Q5.
