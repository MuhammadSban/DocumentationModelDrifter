# REF-2: When do the refactors of build order group 2 run?

ID: REF-2 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

2.1 and 2.2 after the tag.

Option a, as it was put to the human: the two larger refactors wait for the release, so they do not collide with the release steps. 2.3 is tiny and can go at any time.

## Forecloses

Not: steps 2.1 and 2.2 before the tag.
Not: step 2.3 waiting for the tag or for step 2.2.

## Context

None of group 2 is a release gate, but the build order's map drew all three steps before the tag, and steps 2.1 and 2.2 change the readers and the check while the gate steps 3.2, 3.3, 8.4 and 8.6 change the same files. The options were 2.1 and 2.2 after the tag with 2.3 at any time, all three before, or all three after. Detail: Phase 6 build order group 2, and rows W3-2 to W3-4 of docs/state/WORK-ITEMS.md.
