# TM-2: The console reads a level message from any window without checking where it came from. Is that accepted?

ID: TM-2 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Accept it. It is partly mitigated: only two numbers are read, and they move a slider.

## Forecloses

Not: an origin check on the console's message listener.

## Context

Threat T26 of the threat model: any window can post a level message to the console (Source/Frontend/index.html, the message listener). The options were an origin check, or to accept it. Detail: docs/diagrams/threat-model.md, row T26.
