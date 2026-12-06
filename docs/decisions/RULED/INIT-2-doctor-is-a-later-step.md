# INIT-2: Is drifter doctor built with build order step 4.5?

ID: INIT-2 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Separate, later step.

Option a, as it was put to the human: step 4.5 does one thing. doctor becomes its own step, built only if customers turn out to need it; checking CODEOWNERS coverage means re-implementing GitHub's pattern matching.

## Forecloses

Not: drifter doctor inside step 4.5.
Not: dropping drifter doctor for good; it stays a later step, waiting for its signal.

## Context

The card of step 4.5 held two things: drifter init writing the caller workflow, and drifter doctor, a read-only command that reports a wrong trigger, a wrong pin and a CODEOWNERS file that does not cover /models/. The options were a separate later step, building it with 4.5, or not building it. Detail: Phase 6 build order step 4.5.
