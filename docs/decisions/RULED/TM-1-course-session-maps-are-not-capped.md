# TM-1: course.py's two session maps grow by one entry per session until a restart. Are they capped, or is that accepted?

ID: TM-1 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Accept it. No cap on the two maps.

A cap would let a very old session id be set up again and would drop old reports, and I do not want to move away from the course PDF's session rules. A restart is the recovery: "a restart clears sessions and tester reports" (docs/contract/pod-contract.md, section 2).

## Forecloses

Not: a cap on course.py's _opened and _frozen maps.
Not: dropping a session's report before a restart.
Not: step 7.12 building that cap; its card drops it.

## Context

Threat T09 of the threat model: setup-then-report loops on POST /system/test/setup and GET /system/test/report add one entry per session to two in-memory maps, without end. The options were a cap in step 7.12, or to accept the growth. Detail: docs/diagrams/threat-model.md, row T09.
