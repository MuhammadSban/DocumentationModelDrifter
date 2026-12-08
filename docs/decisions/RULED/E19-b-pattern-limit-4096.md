# E19-b: What is the longest pattern scope.json and ownership.json accept?

ID: E19-b · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

4096 characters, Linux's longest path. A longer pattern in `scope.json` or `ownership.json` is `INVALID_MODELS`. On one condition: the timing test also runs worst cases at the limit, 4096-character patterns with wildcards against 4096-character paths, in its child process, each under 1 s of CPU. To meet it the matcher is the bit-row design in E19's `DESIGN.md`.

## Forecloses

Not: 256 characters with `propose_ownership` leaving long paths out (option b).
Not: 256 characters with the edge case accepted (option c).
Not: a per-cell loop matcher: it took up to 1224 ms at the limit.

## Context

`propose_ownership` writes `literal(path)` as a pattern, so a limit of 256 could refuse a file `drifter init` wrote itself. The limit is a second guard; the linear-time matcher is the fix. Detail: `docs/decisions/OPEN-DECISIONS.md`, row E19-b.
