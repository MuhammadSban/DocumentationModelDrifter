# ACT-2: What does drifter.yml do when a push has no usable base?

ID: ACT-2 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Split point, else no verdict.

Option a, as it was put to the human: a new branch is compared against the point where it split from the default branch. If the "before" commit cannot be fetched, the check gives no verdict (red) and never guesses.

## Forecloses

Not: falling back to the head's first parent when there is no usable base.
Not: a green or advisory result for a base that cannot be fetched; no verdict is exit 2.

## Context

A new branch has an all-zero github.event.before, and after a force-push the old commit may not be fetchable; under S1 (W0-7) the base picks the ownership.json that judges, so a silent default would reopen the self-grant hole. The options were the split point with no verdict for an unfetchable base, or the first parent. Detail: Phase 6 build order step 4.2.
