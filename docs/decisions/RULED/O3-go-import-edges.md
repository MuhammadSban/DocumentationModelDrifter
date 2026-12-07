# O3: Does Go get import edges?

ID: O3 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Go ships in language wave 1 without `imports` edges, and its documentation says so.

After wave 1, a `package` node kind is added for Go as a step of its own: one node per folder with Go files, and one `imports` edge per pair of packages inside one module, resolved through `go.mod`. That step changes the model schema and carries its own design.

## Forecloses

Not: holding Go back until it has import edges.
Not: edges from a file to every file of an imported package.
Not: a `package` kind in the model of any other language as part of this ruling.

## Context

Go imports a package, not a file, so 04 gave it no edges. Measured on four repositories (Epic E15), a `package` kind would add 508 and 201 edges for two applications and 11 and 1 for a framework and a library. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
