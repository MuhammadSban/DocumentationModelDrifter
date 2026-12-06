# SCOPE-1: The spec says every model file carries a schema_version field; scope.json has none. Does it get one?

ID: SCOPE-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

No, fix the spec line.

Option a, as it was put to the human: the spec sentence is narrowed to the three models that have the field. Nothing drifter writes changes, and no test or golden moves.

## Forecloses

Not: a schema_version field in scope.json.
Not: scope.schema.json asking for that field.
Not: a change to the bytes drifter init writes for scope.json.

## Context

docs/base/specifications.md:291-298 lists a schema_version field in the layout of every model file, and structural.json, behavioral.json and ownership.json have one, but scope.json never has (DEFAULT_SCOPE in Source/drifter/check.py). Adding it would change bytes the contract compares in T-33. The options were to narrow the spec line or to add the field. Detail: Phase 6 build order step 1.1.
