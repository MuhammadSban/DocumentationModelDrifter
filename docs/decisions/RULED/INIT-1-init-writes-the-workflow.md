# INIT-1: Is build order step 4.5 accepted, and does drifter init write the adopter's caller workflow by default or behind a flag?

ID: INIT-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Yes, by default.

Option a, as it was put to the human: drifter init writes it without any flag, pinned to the installed version and warn-only. Same idea as OWN-5, where init writes the CODEOWNERS line. It lands in the release after the first tag.

## Forecloses

Not: writing the caller workflow only behind a flag.
Not: leaving the caller workflow for the adopter to copy from the docs, once step 4.5 has landed.
Not: step 4.5 as a gate of the first tag.

## Context

Step 4.5 was a proposal of 2026-11-26 with no row in WORK-ITEMS.md: after steps 4.2 and 4.3 an adopter still writes the caller workflow by hand. The options were init writing it by default, behind a flag, or not at all. Detail: Phase 6 build order step 4.5, and docs/decisions/RULED/OWN-5-init-writes-admin-rule.md.
