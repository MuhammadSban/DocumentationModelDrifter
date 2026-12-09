# E21-b: What does the check do when scope.json at the base is broken?

ID: E21-b · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

No verdict, as OWN-1 rules for `ownership.json`: a `scope.json` at the base that does not parse or holds a value the build does not allow gives `INVALID_MODELS`, and the message names the base commit. A base with no `scope.json` uses the head's copy, as a base without `ownership.json` does (G1).

## Forecloses

Not: judging a range at Exact, or with the head's include and exclude, when the base's `scope.json` is broken.
Not: a quiet fall back to the head's `scope.json` when the base's copy is broken.

## Context

Steps 8.6 and 8.4 make the check read `scope.json` at the base, to take the stricter volatility, the wider scope and the base's verbosity (W0-7, D8.2 = a and D8.3 = b). The options for a broken base copy were no verdict, as OWN-1, or judging at Exact. Detail: the Phase 6 build order, step 8.6, and Epic E21.
