# E21-a: Is a push that lowers verbosity and changes only a function body red?

ID: E21-a · Date: 2026-12-08 · Supersedes: W0-7, in part (the verbosity line, D8.3 = b)

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

No. A push that lowers verbosity is red only when it also changes the model at the base's level: the head's code, regenerated at the base's level, differs from the base's committed structural model. A push that lowers verbosity and changes only what no model shows, such as a function body, is a re-baseline and passes.

## Forecloses

Not: red for any in-scope file change in the same push as a level drop.
Not: an answer with `aligned` false and three empty lists.

## Context

W0-7's D8.3 = b says a push that lowers verbosity and changes code is red; a probe of 2026-11-26 found that a body-only change shows in no model at any level, so the level drop hides nothing there. The options were to amend the ruling to "changes the model at the base's level" or to keep "changes code" and give the reporter a reason for an answer with empty lists. Detail: the Phase 6 build order, step 8.4, and Epic E21.
