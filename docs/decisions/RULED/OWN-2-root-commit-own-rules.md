# OWN-2: Is a root commit, which has no base at all, judged with its own ownership.json, like a base that has none (G1)?

ID: OWN-2 · Date: 2026-11-26 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Yes, use its own copy.

The first commit of a repository has no earlier commit, so there is no "before" copy of ownership.json. The check judges that commit with the ownership.json inside it, as it does today.

## Forecloses

Not: no verdict for a root commit.
Not: any other source of rules for a root commit than its own ownership.json.

## Context

Ruling W0-7 uses the head's ownership.json when the base has none (G1) but does not name a root commit, which has no base at all. The options were its own copy, as today (`tests/drifter/test_cli.py::test_a_root_commit_judges_only_itself`), or no verdict. Detail: Phase 6 build order step 3.2, and docs/decisions/RULED/W0-7-self-grant-hole.md.
