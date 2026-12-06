# OWN-7: A change to ownership.json hidden in a merge commit can pass the check. Is that accepted and left to S4, or must the check close it?

ID: OWN-7 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Accept it and leave it to S4. A change hidden in a merge commit that shares a range with a change by an author allowed to make it passes the check. Required review of /models/ (S4, CODEOWNERS) is what covers it, as D7.4 makes a forged email S4's. Step 4.4 documents it, and says to keep the admin rule short, because the limit is as wide as the rights of the allowed author in the range.

INV-2 names this limit and S4. It does not claim the full promise from the check alone.

## Forecloses

Not: reading merge commits with git log -c, which flags a clean merge of two teams' rule changes.
Not: judging commit by commit in this step.
Not: an INV-2 row that claims no author can change the rules to pass their own change without naming this limit.

## Context

The rules judge of Epic E12 judges per range and reads no merge commit's own changes, so an evil merge beside an allowed author's change to the same rule is not judged. The options were git log -c (dropped for its false alert), judging commit by commit (not built), or accepting the limit under S4. Detail: docs/epics/E12-delegated-rule-ownership/EPIC.md, row E12-d.
