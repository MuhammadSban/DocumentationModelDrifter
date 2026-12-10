# Bounded reads: sizes before contents

Epic: `docs/closed/E26-bounded-check-reads/EPIC.md`

## Intended structure

`drifter.check._read_files` asks the reader two questions instead of one: first `sizes(paths)`, then `read(paths before the first oversized one)`. The `Reader` Protocol (`Source/drifter/check.py:83-99`) names both. Two readers serve it: `drifter.check.LocalReader` (the CLI) gains `sizes`, a `git cat-file --batch-check`; `GitHub_Connector.fetch.Comparison` (the hosted service) already has it since E25 and is not edited. `drifter.check` still imports nothing from `GitHub_Connector`: the hosted reader is passed in by `GitHub_Connector.analysis`, as today. In `docs/diagrams/data-flow.md` the edge `Clone -- reader --> Read` and `Local -- reader --> Read` stay; the node "Read and parse every in-scope file" (:35) and its premise row (:124) say the size is git's, judged before the bytes are read. Ownership of files does not change. The `/models` files keep today's reads with no size check (the human's decision, 2026-12-09).

## Premises, verified

| Premise | How verified | Holds? |
|---|---|---|
| `_read_files` reads all paths, then judges size, then encoding, then syntax, in sorted order. | `Source/drifter/check.py:480-494` | yes |
| `_read_files` is the only place in-scope files are read, for a check and for generating. | `grep -n "_read_files" Source/drifter/check.py` → :425, :428, :524, :550 | yes |
| `Comparison.sizes(paths, commit=None)` returns git's size per path without `cat-file --batch`. | `Source/GitHub_Connector/fetch.py:89-126`; `tests/connector/test_fetch.py:115` | yes |
| `Comparison.read([])` returns `{}` without a git call, so reading nothing is safe. | `Source/GitHub_Connector/fetch.py:137-138` | yes |
| The fake `Reader` in the tests already has `sizes`. | `tests/connector/test_javascript_analysis.py:36-37` | yes |
| `drifter.check` imports nothing from `GitHub_Connector`, and the change adds no import. | `Source/drifter/check.py:13-29`; `.importlinter` `core` contract | yes |
| Identical file contents share one blob, so the 3 × 50 MB fixture needs distinct contents. | git stores objects by content hash | yes |
| The tests' hosted helper clones a local bare repository through `DRIFTER_REMOTE_BASE_URL`. | `tests/drift/test_drift.py:77-86`; `Source/GitHub_Connector/settings.py:24-27` | yes |
| No spec line says the size is judged after the read. | `docs/base/specifications.md:143`, `:569` | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same input gives byte-identical models and answer. | `python -m pytest -q tests/connector/test_golden.py tests/connector/test_model_golden.py` |
| INV-3 | Imports follow the module map. | `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.` |
| phase4.md Q2 | The first bad in-scope file in sorted path order is reported, by size, then encoding, then syntax. | `python -m pytest -q tests/drift/test_drift.py -k bad_encoding` |
