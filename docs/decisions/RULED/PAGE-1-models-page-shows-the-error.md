# PAGE-1: What does the console's models page show when a model file is present but broken, or an in-scope source file is over the core's 1 MB limit?

ID: PAGE-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Page with a clear error.

Option a, as it was put to the human: the page still draws the models that are fine, and shows a visible error naming the broken file where that model would be. A missing file stays no error.

As shown to the human:

    Models  owner/repo @ a1b2c3d

    [ Structural ]   drawn as usual

    [ Behavioral ]   ERROR: models/behavioral.json
                     is not valid JSON (line 14)

    [ Ownership  ]   drawn as usual

## Forecloses

Not: the whole request failing with an error page and nothing drawn.
Not: a broken file left out silently, as today.
Not: an error for a model file that is simply missing.

## Context

/models/view reads /models through its own reader, which leaves out a file it cannot parse, and step 2.2 moves that reading behind the core with its limits, saying only that the page should fail loudly. The options were the page drawn with a visible error, or the request failing. Detail: Phase 6 build order step 2.2, and Source/Frontend/model_drift.py.
