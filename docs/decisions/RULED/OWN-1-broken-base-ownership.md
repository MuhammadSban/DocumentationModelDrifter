# OWN-1: What does a check give when ownership.json at the base is present but is not readable JSON or breaks its schema?

ID: OWN-1 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

a.

Option a, as it was put to the human: no verdict (INVALID_MODELS, exit 2), with a message saying the file at the base is broken. The push that repairs the file also gets no verdict, once; checks work again from the next push.

## Forecloses

Not: b, judging with the head's ownership.json when the base's copy is broken.
Not: treating a broken ownership.json at the base as a base that has none (G1 of W0-7).
Not: a quiet fallback of any kind; the message names the base commit.

## Context

Ruling W0-7 judges every commit in base..head against ownership.json at the base and covers a base that has none (G1), but not a base whose copy is present and broken. The options were a, no verdict, and b, the head's file. Detail: Phase 6 build order step 3.2, "Think about", and docs/decisions/RULED/W0-7-self-grant-hole.md.
