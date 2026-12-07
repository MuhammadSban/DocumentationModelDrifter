# O4: Is there a behavioral model for the new languages?

ID: O4 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Yes. The seven languages get a behavioral model. Barshan first fixes the behavioral model so it works for Python and JavaScript; the seven languages inherit that model and are not given a separate or weaker one. Each language ships its structural model first.

## Forecloses

Not: a structural model only as the end state of any of the seven languages.
Not: a separate or weaker behavioral miner for one language.
Not: dropping the behavioral model, one of the options of row N2.

## Context

Row O4 was not prototyped. A reading of `behavioral_model.py` (Epic E15) shows four of the seven kinds of fact it needs depend on statement order, and the brief recommended no behavioral model for now. The human ruled that the seven languages inherit the model Barshan fixes for Python and JavaScript; how it is fixed is still open (row N2). Detail: docs/research/language-engine-prototype/O4-behavioral-models.md.
