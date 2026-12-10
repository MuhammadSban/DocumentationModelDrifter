# T6-1: How is the tester's deviation from contract §6 at its run limit closed?

ID: T6-1 · Date: 2026-12-10 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

The tester follows pod-contract.md section 6 in full at its run limit: it stops at 570 s, still reads the system's GET /test/report, and answers POST /test/run with 500. Built as a small change, not an Epic. The contract is not edited.

## Forecloses

Not: keeping the code and recording the deviation (option A).
Not: only reading the system's report after the limit, with the stop at 600 s and the 200 answer kept (option B).
Not: an Epic for this change.

## Context

The tester stopped at 600 s, sent no `GET /test/report` after the limit and answered `POST /test/run` with 200. Options A, B and C were on the table; the human chose C on 2026-12-10, and pull request #90 built it (`5eff222`). Detail: `docs/contract/pod-contract.md` §6, "Run limit", and `Source/Tester/pod_tests.py`.
