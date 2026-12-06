# ACT-3: What is the default of the advisory input of drifter.yml?

ID: ACT-3 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Warn only by default.

Option a, as it was put to the human: drift is shown but does not block until the customer switches blocking on. Matches the spec: a repository adopts the check as advisory first. A check that could not run is still red.

## Forecloses

Not: drift failing the check for an adopter who set nothing.
Not: a green check for no verdict, in advisory mode or out of it.

## Context

Step 4.2 gives drifter.yml an advisory input but named no default, and REQ-03 says a repository adopts the check as advisory first. The options were on by default or off by default. Detail: Phase 6 build order step 4.2, and docs/base/specifications.md, REQ-03.
