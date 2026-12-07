# O5: How do Python's edges move onto the template?

ID: O5 · Date: 2026-12-06 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Python's `imports` and `inherits` edges are resolved on the template as `generate_structural` resolves them today: an import by the module id or the one id that ends in a dotted name, a `from` import of a submodule to that submodule, a relative import against the package, and a base class through the names its module binds. These rules join the engine's menu and are open to every language.

Step c does not start until step b shows, with the engine's own code, every edge identical on this repository, on `model-golden-outputs.json`, and on one Python repository that uses relative imports.

## Forecloses

Not: the `dotted` style and the "one class of that name" rule for Python.
Not: Python's edges staying on `ast` after step d.
Not: step c on the evidence of this repository alone.

## Context

Row O5 was not compared. At commit 3d27a4f (Epic E15), the fixed menu of 04 gives 101 of 152 `imports` edges, 35 the baseline does not have, and 1 of 2 `inherits` edges; resolving through each module's bindings gives 154 of 154. The commit has no relative import. Detail: docs/research/language-engine-prototype/DECISIONS-BRIEF.md and RESULTS.md.
