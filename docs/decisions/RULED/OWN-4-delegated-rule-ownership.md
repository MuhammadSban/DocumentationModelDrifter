# OWN-4: Who may change ownership.json, so that INV-2 keeps its full promise without one person becoming the gatekeeper?

ID: OWN-4 · Date: 2026-11-26 · Supersedes: OWN-3, in part (the hand-added rule as what closes the two-push case), and of W0-7 only the line "Not: S3, flagging every change to the rule files"

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

"yes go with B"

"1. B before the tag. 3.3 becomes "delegated ownership of the rules", and the release waits for it"

Option B, as it was put to the human: delegated, the Google model. Whoever already owns a rule may change the owners of that rule. A small admin list handles everything else. In its smallest form: when a commit changes ownership.json, compare its rules with the previous copy; a change to the owners of an existing rule is allowed if the author is one of that rule's owners at the base; anything else (a new rule, a removed rule, a changed order) needs someone on the admin list, because the first matching rule wins and order changes who owns what.

The human's reason, in their words: "I feel like if we only allow one person to chnage the .json files then the bottlneck becomes the owner of the init and he has to amnage it to give it to each leader of the tema that work for it."

What stands from the superseded rulings: INV-2 keeps its full promise and what closes the two-push case lands before the tag (OWN-3); S1 + S4 and the per-key rules for scope.json (W0-7).

## Forecloses

Not: A, one admin list as the only people who may change ownership.json.
Not: C, leaving the rule files to GitHub review alone, with no check in the tool.
Not: a hand-added rule as the only thing that closes the two-push case (OWN-3).
Not: shipping the first release before delegated ownership of the rules is built.
Not: a check that asks GitHub who approved a change; the check stays without the network.

## Context

After S1 a grant in one push and the edit in the next still passed, and OWN-3 closed that with one hand-added rule, which makes the people on that rule a bottleneck for every team. The options were A, an admin list; B, delegated ownership as in Google's and Chromium's OWNERS files; and C, approval on GitHub only. Detail: Phase 6 build order step 3.3, and docs/decisions/RULED/OWN-3-inv-2-full-promise.md.
