# W0-7: How is the ownership and scope self-grant hole closed, including gaps G1 to G4 and scope.json's verbosity and volatility?

ID: W0-7 · Date: 2026-11-24 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

S1 + S4.

Ownership: every commit in base..head is judged against ownership.json at the base. When the base has none, the head's ownership.json is used (G1).

scope.json, per key:
- include, exclude and volatility: the check uses whichever of the base's and the head's value is stricter (D8.2 = a).
- verbosity: a push that lowers verbosity is a re-baseline and passes, unless the same push also changes code; then it is red (D8.3 = b).

S4: on GitHub, CODEOWNERS for /models/ plus branch protection requiring their review.

## Forecloses

Not: S2, rules from each commit's parent.
Not: S3, flagging every change to the rule files.
Not: drifter init writing a rule that owns ownership.json and scope.json.
Not: S4 alone, with no check in the CLI or the hosted service.
Not: a push that lowers verbosity and changes code passing green (this revises the 2026-11-22 "no warning" answer for that mixed case only).

## Context

The check judged each commit against the rules in that same commit, so a non-owner could grant themselves ownership and edit in one commit, and scope.json could be loosened in the push it hid drift in (G4). The options were S1 rules from the base, S2 from each commit's parent, S3 flag every rules change, and S4 GitHub enforcement. Detail: docs/state/WORK-ITEMS.md, "W0-7 in detail".