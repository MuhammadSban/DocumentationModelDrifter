# E33: Add wave-one structural support for PHP, Ruby and Lua

Status: closed · Owner: Barshan

W-row: W5-3 wave one in `docs/state/WORK-ITEMS.md` · Branch: `E33-wave-one-structural-parity`

## Goal

Add production structural adapters for PHP, Ruby and Lua. A repository using any of the three can initialize its models, check an aligned commit and see a supported declaration or dependency change reported as structural drift. Go remains covered by its existing checks. This release supplies the structural support that O4 requires before the three languages join the shared behavioral miner. TypeScript, Scala and Rust belong to wave two.

## Relies on

- E14 and E15 provide prototype queries, sample files and the pinned reference corpus. E29 supplies the parse-once extraction path. E32 supplies the nine-transition behavioral regression and must land before E33 is published for review.
- Models changed in the implementation are `docs/diagrams/model-seam.md`, `docs/diagrams/data-flow.md` and `docs/diagrams/dependency.md`.
- LANG-1 and LANG-2 govern the rollout. O1 governs declaration IDs. O2 governs syntax failures. O3 schedules Go package imports in their own Epic after wave one. O4 governs the order of structural and behavioral support.
- INV-1 and INV-3 apply to determinism and package boundaries.

## Steps

Each step starts with failing tests, implements the adapter and then runs its checks before committing. Shared paths for these steps are `Source/models/extraction.py`, `Source/models/languages.toml`, `Source/models/structural_model.py`, `Source/drifter/check.py`, `pyproject.toml`, `requirements.in`, `requirements.txt`, `requirements-cli.in`, `requirements-cli.txt`, `docs/base/specifications.md`, `docs/base/structure.md` and the three diagrams listed above. Set `DRIFTER_LANGUAGE_CORPUS` to the absolute path to the `repos` directory populated by `docs/research/language-engine-prototype/clone_repos.py`. The corpus tests take their repository and commit pairs from `repos.txt` and fail if a requested checkout or commit is absent when the variable is set.

Each language test includes a real Git fixture. Run `drifter init`, commit the generated models, check for alignment, then commit a source-only change and check for structural drift. A separate malformed-source case expects `PARSE_FAILED` with the file name and guidance on excluding it through `scope.json`.

### Step 1/3: Ship the PHP structural adapter

- Files include the shared paths, `Source/models/queries/php.scm` and `tests/languages/test_php.py`.
- Check `python -m pytest -q tests/languages/test_php.py`. The vocabulary, declaration coverage, conformance, four reference corpus cases and golden checks pass with zero skips. A malformed in-scope file produces `PARSE_FAILED`.
- Trailer `Step: 1/3`

### Step 2/3: Ship the Ruby structural adapter

- Files include the shared paths, `Source/models/queries/ruby.scm` and `tests/languages/test_ruby.py`.
- Check `python -m pytest -q tests/languages/test_ruby.py`. The five guards pass with four reference corpus cases and zero skips, and class and instance methods with the same name have distinct IDs.
- Trailer `Step: 2/3`

### Step 3/3: Ship the Lua structural adapter

- Files include the shared paths, `Source/models/queries/lua.scm` and `tests/languages/test_lua.py`.
- Check `python -m pytest -q tests/languages/test_lua.py`. The five guards pass with four reference corpus cases and zero skips, stable IDs for table methods and deterministic in-repository `require` edges.
- Trailer `Step: 3/3`

## Done criteria

1. `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` reports `success`.
2. `git diff main...HEAD -- docs/base/specifications.md docs/base/structure.md docs/diagrams/model-seam.md docs/diagrams/data-flow.md docs/diagrams/dependency.md` describes the new structural adapters and their supported syntax and scope.
3. `git grep -n E33 -- docs/decisions/OPEN-DECISIONS.md` prints nothing.
4. The human accepts after the checks pass.
5. `python -m pytest -q tests/languages tests/structural tests/behavioral tests/drifter/test_scope.py tests/connector/test_model_golden.py` passes. The existing nine-transition fixtures and contract goldens still pass.
6. `python -m pytest -q tests/languages/test_php.py tests/languages/test_ruby.py tests/languages/test_lua.py -k reference_corpus` reports `12 passed` with `DRIFTER_LANGUAGE_CORPUS` set as above.

## Local verification

At `32f5eea`, the regression command in criterion 5 passed 260 tests. The separate corpus run in criterion 6 passed all 12 cases with zero skips. The PHP corpus explicitly excludes the pinned WordPress `wp-includes/php-compat/readonly.php` file, which the pinned grammar rejects under O2. This records the local checks for all three adapters. CI and human acceptance are tracked in the Done criteria.

## Open questions

- Which Go work remains when these three structural adapters land? Add the `package` node and Go import edges in their own Epic after wave one. E33 runs the existing nine-transition regression from E32 (O3, `tests/behavioral/test_language_parity.py:117`).
- Which behavior work belongs after this release? PHP, Ruby and Lua each inherit the shared behavioral miner after their structural release. The follow-up uses the existing exact-transition fixture as its starting point (O4, `DESIGN.md`, `tests/behavioral/test_language_parity.py:137`).
- How are known parser gaps handled? Recheck the two pinned WordPress files with the selected PHP grammar. Each in-scope syntax error ends the check with `PARSE_FAILED`, names the file and tells the reader how to exclude it in `scope.json`. Record the path and reason for any explicit fixture exclusion (O2, `docs/research/language-engine-prototype/RESULTS.md:50`).

## Review

RATIFY · design-reviewer at `0c5e4f4` · 2026-12-12

- PHP, Ruby and Lua complete wave-one structural support on the existing extraction path. The design follows the release order and keeps the new adapters within the models layer. E32 must land before E33 is published for review (LANG-1, LANG-2, O4, INV-3, `Source/models/extraction.py:113`, `docs/diagrams/model-seam.md:20`).
- Both template checks printed nothing. The W5-3 row links E33. Each adapter step checks initialize, aligned and structural drift in a real Git repository, plus O1 IDs and O2 syntax failure behavior. The corpus check requires all 12 pinned repositories, four per language (O1, O2, `docs/state/WORK-ITEMS.md:266`, `docs/research/language-engine-prototype/repos.txt:7`, `tests/languages/test_go.py:81`).
- The shared facts preserve one parse per file and committed scope rules. The planned regression checks cover deterministic output, the nine existing transition pairs and the published model goldens (INV-1, `Source/drifter/check.py:443`, `Source/drifter/check.py:550`, `tests/behavioral/test_language_parity.py:117`, `tests/connector/test_model_golden.py:65`). No E33 question needs a decision row.

## Audit

The audit ran on a clean checkout of the implementation head `875841f`. CI passed at that commit. [PR #111](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/111) · [CI run 48976204377](https://github.com/MuhammadSban/DocumentationModelDrifter/actions/runs/48976204377)

- The spec, structural guide and three diagrams describe the new adapters and scope. The original decision log mentioned E33 as evidence for N2, which had no assigned epic. The updated log in PR #115 has no E33 match and still carries N2.
- All 260 regression tests passed with both pinned corpora enabled. All 12 PHP, Ruby and Lua corpus cases passed in a separate run.

The closeout PR tracks human acceptance. [closeout PR #115](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/115)
