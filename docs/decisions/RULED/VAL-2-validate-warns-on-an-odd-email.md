# VAL-2: Is a malformed owner email an error of drifter validate, or a warning?

ID: VAL-2 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Only warn.

Option a, as it was put to the human: one simple rule: validate fails exactly when drifter check would refuse the files. A dead pattern, a hidden rule and an odd email are all advice, with exit 0.

## Forecloses

Not: drifter validate exiting 2 for a malformed owner email, a pattern that matches no file, or a rule hidden by an earlier one.
Not: drifter validate failing on files that drifter check accepts.
Not: any of these three checks inside drifter check, where they would change the answer.

## Context

Row W3-8 of docs/state/WORK-ITEMS.md lists a malformed owner email as an error, but git allows almost any author email and drifter init copies them as they are, so an error needs a definition that never rejects what init wrote. The options were a warning or an error. Detail: Phase 6 build order step 1.2.
