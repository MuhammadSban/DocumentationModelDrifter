# CON-1: Epic E12 makes two sentences of the pod contract untrue. Are they recorded as deviations now, or is the contract changed first?

ID: CON-1 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Record both as Team 15 deviations in spec 5.1 now, and amend the contract's wording with Team 16 afterwards. No contract file changes in Epic E12.

1. POST /system/generate: the contract says it returns each file exactly as drifter init writes it. After OWN-5 that no longer holds for ownership.json: init adds the admin rule for its runner, and /generate does not. T-33 compares only structural.json, behavioral.json and scope.json, so no tester result changes.
2. OwnershipViolation: the contract describes a non-merge commit and the matching rule's owners. A violation on models/ownership.json can name a merge commit, and its owners are the people allowed the change: the rules admins, the changed rule's owners, or nobody. The schema is unchanged and every answer still validates.

Talking to Team 16 and changing the contract's wording is the human's.

## Forecloses

Not: editing docs/contract in Epic E12.
Not: a change to the answer's schema.
Not: holding Epic E12 until Team 16 has agreed to new wording.

## Context

The design review of Epic E12 found that OWN-5 and the rules judge make two contract descriptions untrue, while no schema and no tester result changes. The options were a deviation now with the wording amended later, or a contract change first. Detail: docs/epics/E12-delegated-rule-ownership/EPIC.md, rows E12-a and E12-b.
