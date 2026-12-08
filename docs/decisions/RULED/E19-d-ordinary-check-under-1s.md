# E19-d: What shows an ordinary check is not noticeably slower?

ID: E19-d · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

An absolute bound on fixed inputs: the scope `default_scope()` returns, JavaScript included (`Source/drifter/check.py`), plus 200 `literal()` rules, against 5,000 generated paths of depth 1 to 8 with names up to 40 characters, take under 1 s of CPU in a child process. A pattern with no wildcard matches by string equality (the literal fast path), approved to meet the bound.

## Forecloses

Not: a ratio against the old regex (option b): it flakes with the runner's speed.
Not: no speed check (option c).

## Context

Step 7.9's card asks that an ordinary check not be noticeably slower. Without the fast path the inputs took 18.6 s on a prototype; with it, 0.19 s. Detail: `docs/decisions/OPEN-DECISIONS.md`, row E19-d.
