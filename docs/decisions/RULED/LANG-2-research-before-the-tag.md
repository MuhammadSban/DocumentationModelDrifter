# LANG-2: When does the language-engine work run, and who builds it?

ID: LANG-2 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

The research runs before the tag: W5-1 (Phase 6 build order step 6.1), then step 6.2, the rulings on O1 to O5. It touches only docs/research/ and the rulings, never Source/. (Folder reworded by the human on 2026-12-06: the prototype of W5-1 was built under docs/research/, not a root research/.)

The code is handed off to Barshan and runs after the tag: W5-2 (parse once) and W5-3 (the language waves, and Python steps a to d). W5-2 does not wait on W5-1.

## Forecloses

Not: waiting for the tag to start W5-1 or step 6.2.
Not: W5-2 or W5-3 before the tag.
Not: W5-2 waiting on W5-1; parse once never uses the prototype.

## Context

WORK-ITEMS.md put the whole language engine in the last phase, after the release, and its Do not yet blocked Wave 5 until then. The human split the research, which changes no product code, from the engine work, so the evidence and the rulings are ready when Barshan starts. Detail: Phase 6 build order group 6, and the Wave 5 rows of docs/state/WORK-ITEMS.md.
