# VAL-1: What does drifter validate read: the files in /models as they are on disk, or /models at the last commit?

ID: VAL-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

The files on disk.

Option a, as it was put to the human: it catches a mistake before you commit it. It only needs the four files in /models and a list of file names, so it is cheap to build.

As shown to the human:

    edit ownership.json   (missing comma)

    $ drifter validate
    models/ownership.json: not valid JSON (line 14)
    exit 2

    -> found before the commit

## Forecloses

Not: drifter validate reading /models at the last commit.
Not: a new Reader adapter for the working tree; the command reads the four files and a list of file names.
Not: output that could be taken for a check of a commit; it says it read the working tree.

## Context

The card of build order step 1.2 left open what the command reads and recommended the last commit, which reuses LocalReader but sees an edit only once it is committed, when drifter check on that commit already reports a broken shape. The options were the files on disk or the last commit. Detail: Phase 6 build order step 1.2, and row W3-8 of docs/state/WORK-ITEMS.md.
