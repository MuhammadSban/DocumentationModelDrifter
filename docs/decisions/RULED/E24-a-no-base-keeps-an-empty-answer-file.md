# E24-a: What does the run's artifact hold when drifter.yml cannot get a base?

ID: E24-a · Date: 2026-12-09 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

When drifter.yml cannot get a base, the run keeps an empty answer file, the same ending as a crash of drifter check: no verdict, exit 2, the reason in the log and the job summary.

## Forecloses

Not: no artifact in this ending (option b), which would narrow AC-06.
Not: a file in a new shape holding the reason (option c).
Not: a new `drift_error` code (CLI-1 already forbids one).

## Context

ACT-2 gives no verdict when the `before` commit cannot be fetched or the push deleted the branch, and the contract's four `drift_error` codes do not fit that ending. Options a, b and c were on the table; the human answered a on 2026-12-09, and Epic E24 built it (`Source/drifter/action.py`). Detail: `docs/closed/E24-reusable-workflow/EPIC.md`, Review.
