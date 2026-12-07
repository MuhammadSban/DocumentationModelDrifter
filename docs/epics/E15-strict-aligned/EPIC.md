# E15: Strict aligned, and the tolerance as within_tolerance

Status: draft · Owner: Enrique Serrano Cuadrado, with Claude (Opus 5.5)

W-row: W0-9 in `docs/state/WORK-ITEMS.md` · Branch: `E15-strict-aligned`

## Goal

When this Epic closes, `aligned` is true only when `structural`, `behavioral` and `ownership` are all empty, at every volatility level, as contract 2.5.0 says (`docs/contract/pod-contract.openapi.yml:244`). Volatility no longer turns `aligned`; it decides a new boolean, `within_tolerance`, which only Team 15's own tools show: `drifter check` prints it as a fifth key beside the contract's four and takes its exit code from it, and `drifter report` reads it to choose its heading and exit code. `/analyze`, the pod contract and both golden files are unchanged, so Team 16 sees no difference. It carries out rulings VOL-1 and VOL-2 and removes the Team 15 deviation from spec §5.1. Team 15 needs it because a contract field must mean one thing for every reader, and the pod's Phase 6 cross-test runs on the final contract.

Out of scope, each another item's: where the check reads volatility from. Today it is `scope.json` at the head (`Source/drifter/check.py:115`); ruling W0-7 (D8.2) says the stricter of the base's and the head's, and that is Phase 6 build order step 8.6 or 8.4 under row W0-7, not this Epic. `within_tolerance` takes the whole `Sources` so that this choice stays inside `drifter.check`, and W0-7's step changes only that function, not the CLI. The console's drift chips, which already count each model against the tolerance on their own (`Source/Frontend/model_drift.py:drifted`) and never read `aligned`. CLI-1, the exit code of a failed git call. Committing this repository's own `/models`, parked as W1-4.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/behavior.md` (changes: the Aligned and Drift rows of the `/analyze` endings (`:78-79`), the CLI endings table (`:100-101`), the `drifter report` paragraph and endings table (`:107`, `:111-114`) and the premises at `:150`, `:157`, `:162` and `:163`); `docs/diagrams/data-flow.md` (changes: the "a person" row `:79`, the `answer` row `:97` and the premise `:126`; the diagram is unchanged); `docs/diagrams/models-folder.md` (changes: the Volatility section `:80`, `:89` and the "a person" row `:99`); `docs/diagrams/model-seam.md` (changes: the check-parameter paragraph `:42`); `docs/diagrams/dependency.md` (reads: no import changes; `drifter.cli` already imports `drifter.check`, and the new name lives in that module).
- Rulings: VOL-1 (reads: the ruling this Epic carries out); VOL-2 (reads: the one sentence of INV-2 this Epic rewords, word for word); W0-7 (reads: D8.2 is why where volatility is read from is left out); ACT-3 (reads: advisory mode still turns drift green and no verdict never; unchanged); PAGE-2 (reads: the console chip's wording, untouched); CLI-1 (reads: an open row, not this Epic's).
- Invariants: INV-1 (reads: the CLI's output gains one key and stays deterministic; `/analyze` bytes are unchanged); INV-2 (changes, under VOL-2 only: the sentence of its Check column that says raising `volatility` lets changes through "with `aligned` true"; an ownership violation makes `within_tolerance` false as it makes `aligned` false; the volatility-at-head gap stays open under W0-7, with its grade DEFERRED unchanged).

## Steps

One commit per step, made after the step's check passes. `P` stands for `python -m pytest -q -p no:cacheprovider`, run in the environment of `CLAUDE.md`'s Commands (the service's install, `requirements-dev.txt` and `pip install -e .`). "Passes" means a last line that starts `N passed` (N at least 1) with no `failed` and no `error` in it. `G` stands for `git grep -n -E "count as aligned|aligned can be true|only .?aligned.? changes|departs from the pod contract|exits 0 when aligned|up to the level's tolerance|exit code from .aligned.|Red or green comes from .aligned.|aligned. is (true|false) only when (no|a) model|volatility \| the four fields|it is drift only once|drift is the same as the CLI's answer|with .aligned. true|four-field answer as canonical JSON|green from aligned|one .?aligned.? value|still read as aligned|true: all three models aligned|One exception is Team 15's own|the four-field answer, .aligned.|Aligned, differences listed" -- docs/base docs/diagrams docs/invariants GLOSSARY.md Source`; at `1d6402c` it matches 30 lines, every one a line this Epic changes. Lines that only gain a mention of `within_tolerance` cannot be caught by a grep for old wording, so Done 14 checks them the other way round. Every new or changed test is written first and seen red.

### Step 1/2: Make aligned strict, add within_tolerance to drifter check and drifter report

`Source/drifter/check.py`: `answer()` sets `aligned` to `not (structural or behavioral or ownership)` and no longer reads the tolerance; a new public `within_tolerance(drift, sources)` returns true when `drift["ownership"]` is empty and neither `drift["structural"]` nor `drift["behavioral"]` is longer than `tolerance_of(sources.models["scope.json"])`, the scope `answer()` reads the tolerance from today (`check.py:115`). The comments this makes untrue are rewritten: `answer` (`:102-107`), the volatility block (`:137-145`) and `tolerance_of` (`:155`).

`Source/drifter/cli.py`: `check` keeps the `Sources` it builds (today passed inline, `:73`), prints the answer with `within_tolerance` added, and exits 0 when it is true, 1 when it is false, 2 with no verdict as before; the header comment (`:1-2`) follows.

`Source/drifter/report.py`: an answer is the five keys. `_is_verdict` requires `aligned` and `within_tolerance` to be bools; `aligned` to equal "all three lists empty"; `within_tolerance` true to imply no violation; and `within_tolerance` false to imply something listed (with `aligned` equal to the empty lists, `aligned` true then implies `within_tolerance` true). Any other answer is no verdict. Green and the exit code come from `within_tolerance`; an answer with nothing listed is headed `## ✅ Aligned` as today, an answer with differences and `within_tolerance` true `## ✅ Within tolerance`, keeping today's notice and counts line. The "(may be within scope.json's volatility)" phrase on a difference beside a violation stays: the answer still carries one tolerance value, which a violation makes false. The comments at `:135` and `:147` follow.

`Source/GitHub_Connector/api.py`: the comment at `:209`, comment only; the console route's own tolerance is unchanged. `Source/Frontend/index.html`: the comment at `:731` ("still read as aligned"), comment only. The header comments of `Source/drifter/report.py:99-100` (`_is_verdict`) and `tests/drifter/test_cli.py:1-2` follow; the rewritten `cli.py:1-2` does not keep the phrase "four-field answer as canonical JSON".

Tests, written first:

- `tests/drifter/test_cli.py::test_an_aligned_checkout_prints_the_answer_and_exits_0` (`:56-62`): the printed bytes gain `"within_tolerance": true` as the last key.
- `tests/drifter/test_cli.py::test_volatility_decides_how_many_changes_count_as_drift`: the parameter `aligned` becomes `tolerated`; `aligned` is always false, `within_tolerance` is `tolerated`, the exit code follows it, every difference is still listed.
- `tests/drifter/test_cli.py::test_a_tolerated_change_is_still_an_ownership_violation`: also `within_tolerance` false.
- `tests/connector/test_analyze_drift.py::test_a_tolerated_difference_is_not_aligned_through_the_route` (new): volatility 3 and two added functions: `/analyze` answers `aligned` false with both differences listed, and its `drift` has exactly the contract's four keys.
- `tests/connector/test_analyze_drift.py::_cli_check`: returns the CLI's stdout with `within_tolerance` taken out and the rest written canonically again, after checking that the key is present and a bool. So `test_drift_written_canonically_is_byte_identical_to_drifter_check` (`:156-167`) and the two self-grant tests keep asserting that `/analyze`'s `drift` is byte-identical to the CLI's answer without that key; the test is renamed `test_drift_written_canonically_is_byte_identical_to_drifter_checks_contract_fields`.
- `tests/connector/test_model_golden.py::test_drifter_check_answers_each_case_as_published`: compares the CLI's answer without `within_tolerance` with the published answer, and checks that `within_tolerance` equals `aligned` at the fixtures' level, 1.
- `tests/connector/test_javascript_analysis.py::test_direct_core_keeps_volatile_javascript_differences_visible`: `aligned` false, and `check.within_tolerance(answer, sources)` true at volatility 3.
- `tests/drifter/test_report.py`: `_answer(aligned, structural=(), behavioral=(), ownership=(), within_tolerance=None)` builds the five keys, `within_tolerance` defaulting to the value given for `aligned`, so the existing no-verdict cases and their ids (`:167-177`) keep describing what they test, "aligned not a boolean" included; `test_three_tolerated_differences_give_one_notice_without_a_file_and_exit_0` and `test_one_tolerated_difference_is_worded_in_the_singular` (`:97-122`) pass `aligned` false and `within_tolerance` true, and the first, the only one that checks a heading, and the golden summary expect `## ✅ Within tolerance`; `test_a_name_that_is_not_utf_8_is_written_with_backslashes` (`:428-442`) writes the five keys in its raw bytes; `test_a_missing_empty_or_broken_answer_file_is_no_verdict` gains five answers that are no verdict: the four contract keys alone, `aligned` true beside a difference, `within_tolerance` true beside a violation, `aligned` true with `within_tolerance` false, and `aligned` false with `within_tolerance` true and nothing listed.

- Files: `Source/drifter/check.py`, `Source/drifter/cli.py`, `Source/drifter/report.py`, `Source/GitHub_Connector/api.py`, `Source/Frontend/index.html`, `tests/drifter/test_cli.py`, `tests/drifter/test_report.py`, `tests/connector/test_analyze_drift.py`, `tests/connector/test_model_golden.py`, `tests/connector/test_javascript_analysis.py`
- Check: `P` → passes
- Trailer: `Step: 1/2`

### Step 2/2: Bring the spec, the models, the glossary and INV-2 in line

Spec (R2): §2.1's out-line (`:91-92`) and §2.2's four-field bullet (`:105-107`) say the CLI adds `within_tolerance`; §3.2's volatility paragraph (`:308-313`) says volatility decides `within_tolerance`, never `aligned`, and the "Editing the scope" sentence (`:319-321`) follows; §5.1's Team 15 exception paragraph (`:507-512`) is deleted; §5.1's line `:552` says `drift` is the CLI's answer without `within_tolerance`; §5.2's exit-code table (`:568`) gives 0 as aligned or within tolerance. Models (R6): every line listed under Relies on. `GLOSSARY.md`: the Volatility entry (`:44`), and a new entry, Within tolerance. `docs/invariants/INVARIANTS.md`: the one sentence of INV-2 that VOL-2 rewords, word for word, and nothing else. `docs/state/WORK-ITEMS.md`: the G4 row of "W0-7 in detail" and the N7 row each say "with `aligned` true" or "still count as aligned" as a record of when they were written; each gains one closing sentence, "Since E15 (VOL-1), `aligned` stays false and `within_tolerance` is true instead.", and keeps its text, so the queue's history is not rewritten.

- Files: `docs/base/specifications.md`, `docs/diagrams/behavior.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/models-folder.md`, `docs/diagrams/model-seam.md`, `GLOSSARY.md`, `docs/invariants/INVARIANTS.md`, `docs/state/WORK-ITEMS.md`
- Check: `G` → prints nothing
- Trailer: `Step: 2/2`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. `1d6402c` is this Epic's base.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat 1d6402c...HEAD -- docs/base/specifications.md` → one line naming the file, and a summary line
3. No open row for this Epic: `git grep -n "E15" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The whole suite passes: `P` → passes
6. Lint: `ruff check` → `All checks passed!`
7. Imports: `PYTHONPATH=Source lint-imports` → a line `Contracts: 5 kept, 0 broken.`
8. The pod contract and its golden files are untouched: `git diff --stat 1d6402c...HEAD -- docs/contract` → prints nothing
9. A tolerated difference is not aligned through the route: `P "tests/connector/test_analyze_drift.py::test_a_tolerated_difference_is_not_aligned_through_the_route"` → a last line starting `1 passed`, with no `failed`
10. The CLI's exit code follows within_tolerance at every level: `P tests/drifter/test_cli.py -k test_volatility_decides_how_many_changes_count_as_drift` → a last line starting `7 passed`, with no `failed`
11. VOL-1 and VOL-2 are ruled and no VOL row is open: `ls docs/decisions/RULED/ | grep -c "^VOL-[12]-"` → `2`, and `git grep -n "^| VOL-" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
12. No doc or comment still says volatility turns aligned: `G` → prints nothing
13. INV-2 says what VOL-2 rules: `git grep -c "with .within_tolerance. true, so .drifter check. exits 0; .aligned. stays false (VOL-1)" -- docs/invariants/INVARIANTS.md` → `docs/invariants/INVARIANTS.md:1`
14. Every doc this Epic gives the new value names it: `git grep -l -i "within.tolerance" -- docs/base/specifications.md docs/diagrams/behavior.md docs/diagrams/data-flow.md docs/diagrams/models-folder.md docs/diagrams/model-seam.md GLOSSARY.md` → those six paths, one per line (at `1d6402c` it prints nothing)
15. INV-2 changed only by VOL-2's sentence: `` git show 1d6402c:docs/invariants/INVARIANTS.md | sed 's/with \`aligned\` true\. W0-7/with \`within_tolerance\` true, so \`drifter check\` exits 0; \`aligned\` stays false (VOL-1). W0-7/' | diff - docs/invariants/INVARIANTS.md `` → prints nothing
16. The queue's two old rows carry the note: `git grep -c "Since E15 (VOL-1), .aligned. stays false and .within_tolerance. is true instead." -- docs/state/WORK-ITEMS.md` → `docs/state/WORK-ITEMS.md:2`

## Open questions

- Should `within_tolerance` also go into `/analyze` (contract option 1)? Settled: no (RULED/VOL-1, Forecloses: "Not: `within_tolerance`, or any other new key, in `/analyze`").
- Should the console's chips say "within tolerance" instead of "drift"/"aligned"? Settled: no (`Source/Frontend/model_drift.py:68-82`, `drifted`, counts against the tolerance itself; `git grep -n aligned -- 'Source/Frontend/*.py'` prints nothing; RULED/PAGE-2 fixes the chip wording).
- May E15 reword INV-2's Check column now that `aligned` is false above volatility 1? Settled: yes, that one sentence, word for word (RULED/VOL-2).

## Review

REVISE · design-reviewer at 88cfe21 · 2026-12-06

What holds: the filled-copy check prints nothing for both files. Every `file:line` in the Goal and every premise row of `DESIGN.md` holds on disk (`check.py:115-118`, `cli.py:78`, `cli.py:140-143`, `common.py:55-58`, `report.py:1-3`, `:98-116`, `pod_tests.py:200`, contract `:244`; the golden one-liner prints `[]`; `ls models` fails; no release tag exists). `ruff check`, `lint-imports` (5 kept) and Done 3, 8 and 11 already give their stated output. The course PDF and the contract say nothing about the CLI's exit code or volatility, so nothing above the spec is contradicted. `cli.py` computing `within_tolerance` from `sources.models["scope.json"]` reads the same value `answer()` reads today (`check.py:115`); `cli.py:73` must keep the `Sources` it now passes inline. A simulation of step 1's code alone, in a scratch copy, fails 43 tests; the step's list covers all but the two in the second finding.

Each finding says what must change for RATIFY.

- The report's validation rules leave a hole. With step 1's four rules, an answer with `aligned` false, `within_tolerance` true and nothing listed is accepted, though `answer()` can never give it, and the step's two headings do not say which one it gets. Today's rule "not aligned implies something listed" (`report.py:115`) is dropped. State that `aligned` equals "all three lists empty", and add that answer to the no-verdict cases of `test_a_missing_empty_or_broken_answer_file_is_no_verdict` (`Source/drifter/report.py:115`; EPIC.md step 1/2).
- Step 1's test list misses two tests that break. `tests/drifter/test_cli.py::test_an_aligned_checkout_prints_the_answer_and_exits_0` pins the four-key bytes (`tests/drifter/test_cli.py:55-62`). `tests/drifter/test_report.py::test_a_name_that_is_not_utf_8_is_written_with_backslashes` writes a four-key answer as raw bytes, not through `_answer` (`tests/drifter/test_report.py:428-445`). Name both. The proposed new `test_an_aligned_checkout_prints_within_tolerance_true_and_exits_0` duplicates the first; change that test instead.
- Step 2's check cannot pass as the steps are written. It matches `Source/GitHub_Connector/api.py:209` ("count as aligned"), a file in neither step's Files; add it to a step as a comment-only change. Step 1 should also say that it rewrites the comments its change makes false, three of which the same grep matches: `Source/drifter/check.py:102-107` (`answer`), `:137-145` and `:155` (`tolerance_of`), and `Source/drifter/cli.py:1-2` (`git grep -n -E "count as aligned|exits 0 when aligned" -- Source`).
- Step 2's check passes with most of the step undone: left unchanged, `behavior.md:78`, `:107`, `:150`, `:162`, `data-flow.md:97` and `model-seam.md:42` all pass the grep. Extend the pattern until it matches every line the step changes, at today's text. For example, add `up to the level's tolerance|exit code from .aligned.|Red or green comes from .aligned.|aligned. is (true|false) only when (no|a) model|volatility \| the four fields|it is drift only once|drift is the same as the CLI's answer`; each of these matches a line today (`git grep` over `docs/base docs/diagrams Source`).
- No step lists three places the change makes untrue:
  - `docs/base/specifications.md:552`: "drift is the same as the CLI's answer for that commit" (R2).
  - `docs/diagrams/data-flow.md:79`: the "a person" row, twin of the `models-folder.md:99` row the Epic does change (R6).
  - `docs/invariants/INVARIANTS.md:17`: INV-2 says raising `volatility` lets up to 29 changed elements per model through "with `aligned` true". This Epic makes that false, while Relies on says the gap "stays as INV-2 records it". Rewording an invariant needs the human (`INVARIANTS.md:5`), so it needs a row (below).

  Also say what `tests/connector/test_analyze_drift.py::test_drift_written_canonically_is_byte_identical_to_drifter_check` (`:156-167`) asserts once the CLI's bytes carry a fifth key, and rename it if its name stops being true.
- Done 9 and 10 expect an output that is not the whole last line: `P tests/drifter/test_cli.py -k test_volatility_decides_how_many_changes_count_as_drift` ends `7 passed, 124 deselected in 0.86s` at HEAD. Write "a last line starting `7 passed`, with no `failed`". Do the same for `1 passed` in Done 9 and in the INV-2 and VOL-1 rows of `DESIGN.md`.
- `DESIGN.md`'s second premise names `DriftAnswer`, but the contract's schema is `Drift` (`docs/contract/pod-contract.openapi.yml:319`, with `additionalProperties: false` at `:326`; `AnalysisResult` at `:201`). Fix the name.
- Not required for RATIFY: because `cli.py` calls `within_tolerance(drift, scope)`, the entry point chooses which scope the tolerance comes from. When W0-7 (D8.2) makes volatility the stricter of the base's and the head's, `cli.py` will have to change too, and `Sources.base_models` holds only `ownership.json` (`check.py:83`, `BASE_FILES`). Consider passing `sources`, so that the choice stays in `drifter.check`, or say this in the Out of scope paragraph (RULED/W0-7).

Needs a row in `docs/decisions/OPEN-DECISIONS.md` (R1): may E15 reword INV-2's Check column to say that raising `volatility` lets up to 29 changed elements per model through with `within_tolerance` true (exit 0 from `drifter check`), now that `aligned` is false? (`docs/invariants/INVARIANTS.md:5`, `:17`).

REVISE · design-reviewer at bfb3ff7 · 2026-12-06

What holds: every finding of the review at `88cfe21` is answered on disk, and VOL-2 (`59521ad`) settles its open row. The filled-copy check prints nothing for both files. Every premise row of `DESIGN.md` holds (`check.py:115-118`; contract `:201`, `:244`, `Drift` at `:319` with `:326`; `pod_tests.py:200`; `cli.py:78`, `:140-143`; `common.py:55-58`; `report.py:1-3`, `:98-116`; the golden one-liner prints `[]`; `ls models` fails; `pyproject.toml` is at 0.1.0 and no release tag exists). The course PDF says nothing about `aligned`, exit codes or volatility; the contract and `/analyze` are untouched; the Epic follows VOL-1 and VOL-2 as written and leaves the scope choice inside `drifter.check` (W0-7). At HEAD, `ruff check`, `lint-imports` (`Contracts: 5 kept, 0 broken.`) and Done 3, 8 and 11 give their stated output. `G` at `1d6402c` matches 24 lines, each one a line the Epic lists, and VOL-2's new sentence does not match it: applied to a copy of `INVARIANTS.md`, `G` prints nothing there and Done 13 prints `docs/invariants/INVARIANTS.md:1`. The report's rules are complete: they accept exactly nothing listed with both true, differences alone with `aligned` false and either `within_tolerance`, and a violation with both false. Step 1 simulated in a scratch copy: the code change alone fails 43 tests; with the listed test changes and the new route test the whole suite passes (631, plus the new test), the new test fails against today's code, Done 9 ends `1 passed, 1 warning`, and Done 10 ends `7 passed, 124 deselected`.

Each finding says what must change for RATIFY.

- A comment the change makes false is in no step and not matched by `G`: `Source/Frontend/index.html:731`, "how many changed elements a model may carry and still read as aligned" (the console's volatility slider). Add it to step 1 as a comment-only change, with the file in step 1's Files, and add `still read as aligned` to `G` (`git grep -n "read as aligned" -- Source`).
- Step 2's check, and Done 12, still pass with lines left untrue that a grep can catch. Unchanged, these all pass `G`: `docs/base/specifications.md:568` ("| 0 | true: all three models aligned |", R2), `:507` (the first line of the §5.1 paragraph the step deletes; `G` matches only `:509` of it), `docs/diagrams/behavior.md:100-101` (the CLI prints "the four-field answer, `aligned` `true`"; it will print five keys) and `:112` ("Aligned, differences listed … ✅ Aligned"; that answer gets `## ✅ Within tolerance` and `aligned` false). Add `true: all three models aligned|One exception is Team 15's own|the four-field answer, .aligned.|Aligned, differences listed` to `G`; with the pattern of the first finding, `G` matches 30 lines at `1d6402c`, each a line the Epic changes, so update the count. The changed lines that only gain a mention of `within_tolerance` (spec `:91-92`, `:105-107`, `data-flow.md:126`, the new GLOSSARY entry) need a positive Done line, for example `git grep -l -i "within.tolerance" -- docs/base/specifications.md docs/diagrams/behavior.md docs/diagrams/data-flow.md docs/diagrams/models-folder.md docs/diagrams/model-seam.md GLOSSARY.md` → those six paths, one per line (it prints nothing at `1d6402c`).
- Cited lines that do not say what is claimed:
  - Step 2 deletes §5.1's exception paragraph as `:507-511`; it runs `:507-512` ("contract should describe it." is `:512`), and deleting the cited range leaves that line stranded (`docs/base/specifications.md:507-512`).
  - `tests/drifter/test_cli.py:55-62`: the test is `:56-62` (`:55` is blank).
  - `tests/drifter/test_report.py:428-445`: the test is `:428-442` (`:445` is the "the caps" divider).
  - The second open question cited `Source/Frontend/model_drift.py:67-80`; `drifted` is `:68-82`. Fixed above by this review.
- Not required for RATIFY:
  - VOL-2 forecloses "any other change to INV-2", and no Done line checks it. This command prints nothing exactly when only that sentence changed (tried on a copy): `` git show 1d6402c:docs/invariants/INVARIANTS.md | sed 's/with `aligned` true\. W0-7/with `within_tolerance` true, so `drifter check` exits 0; `aligned` stays false (VOL-1). W0-7/' | diff - docs/invariants/INVARIANTS.md `` (RULED/VOL-2).
  - Say how `_answer` takes its arguments. If it derives `aligned` from the lists and takes `within_tolerance` as its first argument, the existing no-verdict ids "aligned not a boolean", "aligned beside a violation" and "not aligned and nothing listed" stop describing their cases, and no case keeps a non-bool `aligned` (`tests/drifter/test_report.py:167-177`).
  - Of "the two tolerated tests", only `test_three_tolerated_differences_give_one_notice_without_a_file_and_exit_0` checks a heading; `test_one_tolerated_difference_is_worded_in_the_singular` checks only the notice (`tests/drifter/test_report.py:97-122`).
  - Comments that go stale and that `G` does not cover: `tests/drifter/test_cli.py:1-2` ("the four-field answer as canonical JSON, exit 0 on no drift"), `Source/drifter/report.py:99-100` ("checks the contract's four-field answer"). A natural rewrite of `cli.py:2` that keeps "four-field answer as canonical JSON" would still match `G`. `docs/state/WORK-ITEMS.md:129` (G4) still says "with `aligned` true" (level 8).
