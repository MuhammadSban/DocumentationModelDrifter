# E24-b: What base does drifter.yml use for a push that creates the default branch?

ID: E24-b · Date: 2026-12-09 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

For a push that creates the default branch: if the head is a root commit, no --base is passed, so the CLI judges it with its own ownership.json (OWN-2); otherwise the base is the head's root commit.

## Forecloses

Not: base = head, where no commit's ownership is judged on that push (option a).
Not: no verdict, a red run (option c).

## Context

On a new repository's first push `before` is all zeros and there is no split point; ACT-2 rules only a branch that split from the default branch. Options a, b and c were on the table; the human answered b on 2026-12-09, and Epic E24 built it (`Source/drifter/action.py`). Detail: `docs/closed/E24-reusable-workflow/EPIC.md`, Review.
