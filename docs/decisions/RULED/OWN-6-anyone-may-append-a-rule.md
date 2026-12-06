# OWN-6: May anyone add a rule to ownership.json after all the others, or does every new rule need a rules admin?

ID: OWN-6 · Date: 2026-12-06 · Supersedes: OWN-4, in part (only that a new rule needs someone on the admin list)

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Anyone may add a rule after all the others. Inserting a rule before another, removing a rule, moving a rule or rewriting a rule's pattern needs a rules admin. On a base with no admin rule, anyone may add the first one (OWN-5's stated limit).

The reason: the first matching rule wins, so a rule added after all the others can only claim paths that no rule owns, which are open to anyone already. A team can then name its own owners without waiting for a rules admin.

## Forecloses

Not: every new rule needing a rules admin.
Not: anyone inserting a rule before an existing one, removing one, moving one or rewriting its pattern.
Not: a second rule with the pattern models/ownership.json naming rules admins; only the first one does.

## Context

OWN-4 as filed says a new rule needs someone on the admin list, while the Phase 6 build order step 3.3 and the design of Epic E12 let anyone add a rule after all the others. The options were to keep OWN-4 as written or to allow the appended rule. Detail: docs/epics/E12-delegated-rule-ownership/EPIC.md, row E12-c.
