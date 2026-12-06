# E15: Strict aligned, and the tolerance as within_tolerance

Status: draft · Owner: Enrique Serrano Cuadrado, with Claude (Opus 5.5)

W-row: W0-9 in `docs/state/WORK-ITEMS.md` · Branch: `E15-strict-aligned`

## Goal

When this Epic closes, `aligned` is true only when `structural`, `behavioral` and `ownership` are all empty, at every volatility level, as contract 2.5.0 says (`docs/contract/pod-contract.openapi.yml:244`). Volatility no longer turns `aligned`; it decides a new boolean, `within_tolerance`, which only Team 15's own tools show: `drifter check` prints it as a fifth key beside the contract's four and takes its exit code from it, and `drifter report` reads it to choose its heading and exit code. `/analyze`, the pod contract and both golden files are unchanged, so Team 16 sees no difference. It carries out ruling VOL-1 and removes the Team 15 deviation from spec §5.1. Team 15 needs it because a contract field must mean one thing for every reader, and the pod's Phase 6 cross-test runs on the final contract.

Out of scope, each another item's: where the check reads volatility from. Today it is `scope.json` at the head (`Source/drifter/check.py:115`); ruling W0-7 (D8.2) says the stricter of the base's and the head's, and that is Phase 6 build order step 8.6 or 8.4 under row W0-7, not this Epic. The console's drift chips, which already count each model against the tolerance on their own (`Source/Frontend/model_drift.py:drifted`) and never read `aligned`. CLI-1, the exit code of a failed git call. Committing this repository's own `/models`, parked as W1-4.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/behavior.md` (changes: the Aligned and Drift rows of the `/analyze` endings, the CLI endings table, the `drifter report` endings table and the premises that name `aligned` or the CLI's exit code); `docs/diagrams/data-flow.md` (changes: the `answer` row's consumers and one premise; the diagram is unchanged); `docs/diagrams/models-folder.md` (changes: the Volatility section and the "a person" row of "Who writes /models"); `docs/diagrams/model-seam.md` (changes: the paragraph on `volatility` as a check parameter); `docs/diagrams/dependency.md` (reads: no import changes; `drifter.cli` already imports `drifter.check`).
- Rulings: VOL-1 (reads: the ruling this Epic carries out; the human files it before review); W0-7 (reads: D8.2 is why where volatility is read from is left out); ACT-3 (reads: advisory mode still turns drift green and no verdict never; unchanged); CLI-1 (reads: an open row, not this Epic's).
- Invariants: INV-1 (reads: the CLI's output gains one key and stays deterministic; `/analyze` bytes are unchanged); INV-2 (reads: an ownership violation makes `within_tolerance` false as it makes `aligned` false; the volatility-at-head gap stays as INV-2 records it, under W0-7).

## Steps

One commit per step, made after the step's check passes. `P` stands for `python -m pytest -q -p no:cacheprovider`, run in the environment of `CLAUDE.md`'s Commands (the service's install, `requirements-dev.txt` and `pip install -e .`). Every new or changed test is written first and seen red.

### Step 1/2: Make aligned strict, add within_tolerance to drifter check and drifter report

`Source/drifter/check.py`: `answer()` sets `aligned` to `not (structural or behavioral or ownership)` and no longer reads the tolerance; a new public `within_tolerance(drift, scope)` returns true when `ownership` is empty and neither list is longer than `tolerance_of(scope)`. `Source/drifter/cli.py`: `check` prints the answer with `within_tolerance` added (computed from `sources.models["scope.json"]`, the same scope `answer` read before) and exits 0 when it is true, 1 when it is false, 2 with no verdict as before. `Source/drifter/report.py`: an answer is the five keys; `_is_verdict` also requires `within_tolerance` to be a bool, `aligned` to imply empty lists and `within_tolerance`, `within_tolerance` to imply no violation, and not `within_tolerance` to imply something listed; green and the exit code come from `within_tolerance`; an answer with differences inside the tolerance is headed `## ✅ Within tolerance` (it keeps today's notice and counts line), an answer with nothing listed `## ✅ Aligned`. The "(may be within scope.json's volatility)" phrase on a difference beside a violation stays: the answer still carries one tolerance value, which a violation makes false.

Tests, written first:

- `tests/drifter/test_cli.py::test_volatility_decides_how_many_changes_count_as_drift`: the parameter `aligned` becomes `tolerated`; `aligned` is always false, `within_tolerance` is `tolerated`, the exit code follows it, every difference is still listed.
- `tests/drifter/test_cli.py::test_a_tolerated_change_is_still_an_ownership_violation`: also `within_tolerance` false.
- `tests/drifter/test_cli.py::test_an_aligned_checkout_prints_within_tolerance_true_and_exits_0` (new): a checkout with nothing changed prints `aligned` true and `within_tolerance` true, exit 0.
- `tests/connector/test_analyze_drift.py::test_a_tolerated_difference_is_not_aligned_through_the_route` (new): volatility 3 and two added functions: `/analyze` answers `aligned` false, both differences listed, the four contract keys and no fifth.
- `tests/connector/test_analyze_drift.py::_cli_check` and `tests/connector/test_model_golden.py::test_drifter_check_answers_each_case_as_published`: compare the CLI's answer without `within_tolerance` with `/analyze`'s `drift` and the published answer, and check that `within_tolerance` equals `aligned` at the fixtures' level, 1.
- `tests/connector/test_javascript_analysis.py::test_direct_core_keeps_volatile_javascript_differences_visible`: `aligned` false, `check.within_tolerance` true at volatility 3.
- `tests/drifter/test_report.py`: `_answer` builds the five keys; the two tolerated tests and the golden summary expect `## ✅ Within tolerance`; `test_a_missing_empty_or_broken_answer_file_is_no_verdict` gains four answers that are no verdict: the four contract keys alone, `aligned` true beside a difference, `within_tolerance` true beside a violation, and `aligned` true with `within_tolerance` false.

- Files: `Source/drifter/check.py`, `Source/drifter/cli.py`, `Source/drifter/report.py`, `tests/drifter/test_cli.py`, `tests/drifter/test_report.py`, `tests/connector/test_analyze_drift.py`, `tests/connector/test_model_golden.py`, `tests/connector/test_javascript_analysis.py`
- Check: `P` → a last line `N passed` with no `failed` and no `error`
- Trailer: `Step: 1/2`

### Step 2/2: Bring the spec, the models and the glossary in line

Spec (R2): §2.1's out-line and §2.2's four-field bullet name `within_tolerance` as the CLI's fifth key; §3.2's volatility paragraph says volatility decides `within_tolerance`, never `aligned`, and the "Editing the scope" sentence follows; §5.1's Team 15 exception paragraph is deleted; §5.2's exit-code table gives 0 as aligned or within tolerance. Models (R6): `behavior.md`, `data-flow.md`, `models-folder.md` and `model-seam.md` as listed under Relies on. `GLOSSARY.md`: the Volatility entry, and a new entry, Within tolerance.

- Files: `docs/base/specifications.md`, `docs/diagrams/behavior.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/models-folder.md`, `docs/diagrams/model-seam.md`, `GLOSSARY.md`
- Check: `git grep -n -E "count as aligned|aligned can be true|only .?aligned.? changes|departs from the pod contract|exits 0 when aligned" -- docs/base docs/diagrams GLOSSARY.md Source` → prints nothing
- Trailer: `Step: 2/2`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. `1d6402c` is this Epic's base.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat 1d6402c...HEAD -- docs/base/specifications.md` → one line naming the file, and a summary line
3. No open row for this Epic: `git grep -n "E15" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The whole suite passes: `P` → a last line `N passed` with no `failed` and no `error`
6. Lint: `ruff check` → `All checks passed!`
7. Imports: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`
8. The pod contract and its golden files are untouched: `git diff --stat 1d6402c...HEAD -- docs/contract` → prints nothing
9. A tolerated difference is not aligned through the route: `P "tests/connector/test_analyze_drift.py::test_a_tolerated_difference_is_not_aligned_through_the_route"` → `1 passed`
10. The CLI's exit code follows within_tolerance at every level: `P tests/drifter/test_cli.py -k test_volatility_decides_how_many_changes_count_as_drift` → `7 passed`
11. VOL-1 is ruled and its row is gone: `ls docs/decisions/RULED/ | grep -c "^VOL-1-"` → `1`, and `git grep -n "^| VOL-1 " -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
12. No doc still says volatility turns aligned: step 2/2's check → prints nothing

## Open questions

- Should `within_tolerance` also go into `/analyze` (contract option 1)? Not in this Epic: VOL-1 forecloses it for now.
- Should the console's chips say "within tolerance" instead of "drift"/"aligned"? Not in this Epic: they never read `aligned` (`Source/Frontend/model_drift.py:drifted`), and their wording is ruled by PAGE-2.

## Review

Not yet reviewed: the design reviewer writes RATIFY or REVISE here.
