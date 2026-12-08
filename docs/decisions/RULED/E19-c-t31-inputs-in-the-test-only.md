# E19-c: Does T31's threat row keep the attack's exact inputs?

ID: E19-c · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

No. E19's Step 5 replaces the exact inputs in T31's row of `diagrams/threat-model.md` with a pointer to `tests/drifter/test_glob_cost.py`, and keeps the measured times. The inputs live in that test only; no file under `docs/` carries them.

## Forecloses

Not: leaving the row as it was (option b).

## Context

The row gave a working attack in prose. Git history keeps the old text; this ruling governs the current docs only. Detail: `docs/decisions/OPEN-DECISIONS.md`, row E19-c.
