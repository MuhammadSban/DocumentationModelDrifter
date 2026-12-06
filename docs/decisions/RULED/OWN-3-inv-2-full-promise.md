# OWN-3: What does INV-2 promise once S1 is built, and what closes its two-push case?

ID: OWN-3 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

"I would like to keep the full promise however I would not want to make this a very complex task."

A hand-added rule.

Option a, as it was put to the human: keep INV-2's wording. A rule in ownership.json, added by hand, owns models/ownership.json and models/scope.json; after step 3.2 the Monday push is then a violation. No new code, no runtime cost. INV-2 names S4 for forged emails.

On timing: "whatever fortifies the finsihness of the gap of the 2 push case should be done before the tag".

## Forecloses

Not: narrowing INV-2's promise to one range, base..head.
Not: drifter init writing the rule that owns the two rule files (W0-7 already forecloses it).
Not: the first release shipping before the guidance that closes the two-push case exists.
Not: a check that walks history or keeps state between checks to close the two-push case.

## Context

After S1 a self-grant inside one range is a violation, but a grant in one push and the edit in the next still passes, so INV-2's second half does not hold across two pushes. The options were a hand-added rule that owns the two rule files, the same rule written by drifter init, or narrowing the promise. Detail: Phase 6 build order step 3.2, docs/invariants/INVARIANTS.md row INV-2, and docs/decisions/RULED/W0-7-self-grant-hole.md.
