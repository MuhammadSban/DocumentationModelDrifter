# REF-3: When do the steps of build order group 1 run?

ID: REF-3 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

1.1 before 3.2, 1.2 after the tag.

Option a, as it was put to the human: 1.1 is small and makes validating a file one call, which step 3.2 needs for your OWN-1 ruling. 1.2 rewrites part of read_sources, so it waits until the release steps are done with that code.

## Forecloses

Not: step 1.2 before the tag.
Not: step 1.1 after step 3.2 or after the tag.

## Context

Neither step of group 1 is a release gate, and the build order's map drew both before the tag. Step 1.1 leaves one schema check per file, which the base read of step 3.2 uses (OWN-1); step 1.2 pulls the validation out of read_sources while the gate steps change that function. The options were this order, both before the tag, or both after. Detail: Phase 6 build order group 1, and rows W3-1 and W3-8 of docs/state/WORK-ITEMS.md.
