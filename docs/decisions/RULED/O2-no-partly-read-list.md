# O2: Does the answer gain the "partly read" list, and which rows skip?

ID: O2 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

No. The answer keeps its four fields and gains no list. All seven languages are `fail` rows: a file the grammar cannot fully read ends the check with PARSE_FAILED, whose message names the file and says it can be excluded in scope.json.

Fix M1 also leaves out Go's `_test.go` files.

## Forecloses

Not: a fifth field in the answer, or any other pod contract change, for a file the grammar cannot fully read.
Not: a `skip` row for any of the seven languages.
Not: reading part of a file and naming it only in a log or a job summary.
Not: more names in M1's list without a measurement.

## Context

04 measured 0 failing files after M1 on one repository per language. On 29 repositories (Epic E15), 9 files in 6 repositories fail, 6 of them production files in WordPress, typeorm and vuejs/core, and none in Go, Ruby, Lua or Rust. The brief recommended `skip` with a list for TypeScript, PHP and Scala; the human chose `fail` for all seven, so the answer keeps its four fields. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
