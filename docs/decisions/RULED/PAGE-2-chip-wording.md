# PAGE-2: What does the models page's chip say, now that "drift" may not be used for a comparison of a commit with the commit before it?

ID: PAGE-2 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

"changed since previous commit".

Option a, as it was put to the human: the four states read "changed since previous commit", "same as previous commit", "not compared", and "level changed" when the two commits declare different levels. No glossary term is added.

As shown to the human:

    Structural   [ changed since previous commit ]
    Behavioral   [ same as previous commit ]
    Ownership    [ not compared ]

    and, when the level differs between the two commits:
    Structural   [ level changed ]

## Forecloses

Not: the word "drift" or "drifted" on the models page for a comparison of two commits' generated models.
Not: a change to the glossary's meaning of Drift.
Not: a level change between the two commits shown as a change of the model.

## Context

The chip says "drifted from previous commit" (Source/Frontend/model_viewer.py), while GLOSSARY.md keeps Drift for a difference between the code and the models. The options were the new wording or keeping "drifted" and widening the glossary. Detail: Phase 6 build order step 2.2, and row W3-3 of docs/state/WORK-ITEMS.md.
